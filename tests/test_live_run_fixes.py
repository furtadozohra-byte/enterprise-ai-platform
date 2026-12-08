"""Fixes from the real-model run of 8 Dec 2026 (Actions run 48088573117): three agent calls and the answer check
failed with ServiceUnavailableError (the model was busy) and were not tried again, and the value agent's yearly
values were rejected twice, so the value case never reached the reviewer."""
import litellm
import pytest

import src.llm_gateway as gateway
from src.diligence import value


class _Reply:
    def __init__(self, text):
        self.choices = [type("C", (), {"message": type("M", (), {"content": text})()})()]


def _busy():
    return litellm.exceptions.ServiceUnavailableError("model overloaded", "gemini", "gemini-3.6-flash")


def test_a_busy_model_is_tried_again_and_still_fails_closed(monkeypatch):
    calls = []

    def flaky(**kwargs):
        calls.append(1)
        if len(calls) < 3:
            raise _busy()
        return _Reply("ok")
    monkeypatch.setattr(gateway, "completion", flaky)
    monkeypatch.setattr(gateway, "RETRY_WAITS", (0, 0, 0))
    monkeypatch.setattr(gateway, "_GAVE_UP", set())
    assert gateway.chat([{"role": "user", "content": "hi"}], model="gemini/x") == "ok" and len(calls) == 3

    calls.clear()
    monkeypatch.setattr(gateway, "completion", lambda **k: (calls.append(1), (_ for _ in ()).throw(_busy()))[1])
    with pytest.raises(litellm.exceptions.ServiceUnavailableError):  # still unreachable: the run flags it
        gateway.chat([{"role": "user", "content": "hi"}], model="gemini/x")
    assert len(calls) == 4  # the first try and three more


def test_a_rate_limit_is_not_hammered(monkeypatch):
    calls = []

    def limited(**kwargs):
        calls.append(1)
        raise litellm.exceptions.RateLimitError("quota", "gemini", "gemini-3.6-flash")
    monkeypatch.setattr(gateway, "completion", limited)
    monkeypatch.setattr(gateway, "RETRY_WAITS", (0, 0, 0))
    with pytest.raises(litellm.exceptions.RateLimitError):
        gateway.chat([{"role": "user", "content": "hi"}], model="gemini/x")
    assert len(calls) == 1  # a daily quota does not come back in seconds; retrying only spends it


def test_a_yearly_value_written_with_its_words_is_read_and_still_checked_against_the_quote():
    docs = {"value/deal_value_case.txt": "Target: save £400,000 a year by moving cloud hosting onto the buyer's "
                                         "contract by 30 September 2027."}
    item = {"kind": "target", "benefit": "Cloud hosting saving", "target": "Save money on cloud hosting.",
            "due": "30 September 2027", "yearly_value": "£400,000 a year",
            "document": "value/deal_value_case.txt",
            "quote": "save £400,000 a year by moving cloud hosting onto the buyer's contract by 30 September 2027"}
    assert value.verify_item(item, docs, {}) is None
    assert value.verify_item(dict(item, yearly_value="£900,000 a year"), docs, {}) == "the yearly value is not in the quote"
    assert value.verify_item(dict(item, yearly_value="£400,000 or £500,000"), docs, {}).startswith("yearly value is not")
    reason = value.verify_item(dict(item, yearly_value="four hundred thousand"), docs, {})
    assert reason.startswith("yearly value is not") and "four hundred" not in reason  # no agent text in the log


def test_words_that_change_a_sum_are_not_dropped():
    """Hostile check, 8 Dec 2026: '£500,000 over three years' or 'up to £500,000' were read as £500,000 a year."""
    for written in ("£500,000 over three years", "up to £500,000", "400,000 or £500,000", "£200,000 short of target"):
        assert value.amount_text(written) is None, written
    for written in ("£400,000", "£400,000 a year", "£1.2m per annum", "£770,000 so far", "£400,000 each year."):
        assert value.amount_text(written) is not None, written
    assert value.money(value.amount_text("£400,000 a year")) == 400_000
    assert value.amount_text("£400,000 more a year") is None  # not read as £400,000m


def test_after_the_model_gives_up_the_next_call_does_not_wait_again(monkeypatch):
    """Hostile check, 8 Dec 2026: with the model fully down, every call waiting 100 s would outlast the job's
    time limit and lose the report. After one give-up, calls to that model get one try until one succeeds."""
    calls = []

    def down(**kwargs):
        calls.append(1)
        raise _busy()
    monkeypatch.setattr(gateway, "completion", down)
    monkeypatch.setattr(gateway, "RETRY_WAITS", (0, 0, 0))
    monkeypatch.setattr(gateway, "_GAVE_UP", set())
    for _ in range(2):
        with pytest.raises(litellm.exceptions.ServiceUnavailableError):
            gateway.chat([{"role": "user", "content": "hi"}], model="gemini/x")
    assert len(calls) == 5  # four tries, then one
    monkeypatch.setattr(gateway, "completion", lambda **k: _Reply("back"))
    assert gateway.chat([{"role": "user", "content": "hi"}], model="gemini/x") == "back"
    assert "gemini/x" not in gateway._GAVE_UP
