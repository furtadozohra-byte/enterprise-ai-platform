"""Shared test set-up. No API keys or network.

The answer checker calls a model. In the tests it is a fooled one by default: it clears every answer, the same
worst case the Attack Lab assumes, so every other test shows the platform's code checks holding on their own.
Tests of the checker itself give it other replies.
"""
import pytest


@pytest.fixture(autouse=True)
def fooled_answer_checker(monkeypatch):
    import src.guardrails.guardrails as g

    monkeypatch.setattr(g, "chat", lambda messages, model=None: '{"safe": true, "concerns": "none"}')
