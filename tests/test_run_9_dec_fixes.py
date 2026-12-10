"""Fixes from the real-model run of 9 Dec 2026 (Actions run 48320562541). Written before the code.

1. The legal agent's reply was "empty or not a list of findings", and the log could not say which or why: the gateway
   returned text only. Now the gateway keeps the model's finish reason, the flag says what came back (an empty reply
   and its finish reason, or a reply of N characters that is not a list), a JSON list wrapped in a sentence is still
   read, and the agent is asked once more before its work is flagged as missing.
2. The answer check and the improvement proposals ran out of the model's free daily requests. They now run on a
   second model (ANSWER_CHECK_MODEL), so one model does the work and a different one checks it, each with its own
   daily allowance.
"""
import yaml

import src.llm_gateway as gateway
from src.diligence import agents

FINDING = {"issue": "Change of control lets the customer leave", "severity": "HIGH", "document": "legal/a.txt",
           "quote": "either party may terminate on a change of control"}
DOCS = {"legal/a.txt": "Either party may terminate on a change of control of the supplier."}


def _response(content, finish="stop"):
    choice = type("C", (), {"message": type("M", (), {"content": content})(), "finish_reason": finish})()
    return type("R", (), {"choices": [choice]})()


def test_the_gateway_keeps_the_finish_reason_and_turns_no_content_into_an_empty_reply(monkeypatch):
    monkeypatch.setattr(gateway, "completion", lambda **k: _response(None, "content_filter"))
    reply = gateway.chat([{"role": "user", "content": "x"}], model="gemini/x")
    assert reply == "" and reply.finish_reason == "content_filter"


def test_a_list_wrapped_in_a_sentence_is_still_read():
    import json
    reply = "Here are the findings:\n```json\n" + json.dumps([FINDING]) + "\n```\nLet me know if you need more."
    assert agents.parse_findings(reply) == [FINDING]
    assert agents.parse_findings("No list here [at all") is None


def test_an_empty_reply_is_asked_once_more_and_the_flag_says_why(monkeypatch):
    import json
    replies = [gateway.Reply("", finish_reason="content_filter"), gateway.Reply(json.dumps([FINDING]), "stop")]
    out = agents.run_department("legal", DOCS, lambda m: replies.pop(0))
    assert len(out["findings"]) == 1 and out["meter"]["model_calls"] == 2
    assert any("empty reply" in f and "content_filter" in f and "asked once more" in f for f in out["flags"])


def test_two_unreadable_replies_are_flagged_with_what_came_back_and_never_read_as_no_issues():
    replies = [gateway.Reply("I could not review these documents.", "stop"), gateway.Reply("", "stop")]
    out = agents.run_department("legal", DOCS, lambda m: replies.pop(0))
    assert out["findings"] == [] and out["meter"]["model_calls"] == 2
    flag = next(f for f in out["flags"] if "not a list of findings" in f)
    assert "35 characters" in flag and "empty reply" in flag


def test_the_live_run_checks_on_a_different_model():
    wf = yaml.safe_load(open(".github/workflows/diligence.yml", encoding="utf-8"))
    inputs = wf[True]["workflow_dispatch"]["inputs"]  # PyYAML reads the key "on" as True
    assert inputs["check_model"]["default"] != inputs["model"]["default"]
    env = next(s for s in wf["jobs"]["diligence"]["steps"] if s.get("name") == "Run the deal workflow on the sample data room")["env"]
    assert env["ANSWER_CHECK_MODEL"] == "gemini/${{ inputs.check_model }}"


def test_improvement_proposals_use_the_checking_model(monkeypatch):
    from src.diligence import demo
    seen = []
    monkeypatch.setattr(demo, "chat", lambda messages, model=None: seen.append(model) or "[]")
    monkeypatch.setenv("ANSWER_CHECK_MODEL", "gemini/gemini-3.1-flash-lite")
    demo.review_chat([{"role": "user", "content": "x"}])
    assert seen == ["gemini/gemini-3.1-flash-lite"]


# --- From the independent check, 10 Dec 2026: each case failed before its fix ---------------------------------------

def _finding_json():
    import json
    return json.dumps(FINDING)


def test_check_2_3_a_reply_cut_off_mid_list_is_never_read_as_no_issues():
    cut = '[{"issue": "x", "severity": "HIGH", "also_relevant_to": [], "document": "legal/a.txt", "quote": "the buyer may'
    assert agents.parse_findings(cut) is None
    assert agents.parse_findings(gateway.Reply("[" + _finding_json() + "]", "length")) is None


def test_check_4_prose_ending_in_an_empty_list_is_not_no_issues():
    assert agents.parse_findings("I could not review the contract, it was cut off, so: []") is None
    assert agents.parse_findings("[]") == []


def test_check_5_6_only_a_list_of_findings_is_taken_from_surrounding_text():
    real = "[" + _finding_json() + "]"
    assert agents.parse_findings('I read ["legal/a.txt"] and found: ' + real) == [FINDING]
    assert agents.parse_findings("As noted [1], findings: " + real) == [FINDING]
    assert agents.parse_findings('The document says "Schedule: [1, 2, 3]". Findings: ' + real) == [FINDING]


def test_check_9_a_deeply_nested_reply_never_crashes_the_run():
    assert agents.parse_findings("x" + "[" * 100000) is None
    assert agents.parse_findings("[" * 100000) is None


def test_check_11_an_unreachable_model_is_not_asked_again():
    calls = []
    out = agents.run_department("legal", DOCS, lambda m: calls.append(1) or "")  # ask() returns "" when unreachable
    assert len(calls) == 1 and out["meter"]["model_calls"] == 1
    assert any("not a list of findings" in f for f in out["flags"])


def test_check_12_retries_are_capped_per_run():
    replies = [gateway.Reply("", "stop")]
    out = agents.run_department("legal", DOCS, lambda m: replies[0], retry=False)
    assert out["meter"]["model_calls"] == 1


def test_check_13_an_agent_choosing_its_route_never_goes_over_its_call_budget():
    from src.diligence import route
    calls = []

    def ask(messages):
        calls.append(1)
        text = messages[0]["content"]
        if "Reply with only a JSON list of document names" in text or "which documents" in text.lower():
            return gateway.Reply('["legal/a.txt"]', "stop")
        return gateway.Reply("not a list", "stop")
    out = route.run_routed("legal", DOCS, ask, budget=route.Budget(max_model_calls=2))
    assert len(calls) <= 2


def test_check_17_a_check_on_the_same_model_as_the_work_is_flagged(monkeypatch):
    from src.diligence import demo
    monkeypatch.delenv("ANSWER_CHECK_MODEL", raising=False)
    monkeypatch.setenv("LLM_MODEL", "gemini/gemini-3.6-flash")
    assert demo.same_model_flag()
    monkeypatch.setenv("ANSWER_CHECK_MODEL", "gemini/gemini-3.6-flash")
    assert demo.same_model_flag()
    monkeypatch.setenv("ANSWER_CHECK_MODEL", "gemini/gemini-3.1-flash-lite")
    assert demo.same_model_flag() == []
