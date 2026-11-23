"""Offline tests for the automatic thinking strip (AGENT_STRIP_REASONING_AT). With twice the time, two tasks in
full-moretime-v1 grew past the 250K context window (old thinking was 57-70% of each request) and crashed.
No endpoint."""

import litellm
import pytest

from badger_mini.harbor_agent import DEFAULT_STRIP_REASONING_AT, BadgerLitellmModel, _strip_reasoning_at

HISTORY = [
    {"role": "user", "content": "task"},
    {"role": "assistant", "content": None, "tool_calls": [], "reasoning_content": "thinking"},
]


def response(prompt_tokens: int) -> litellm.ModelResponse:
    return litellm.ModelResponse(
        choices=[{"finish_reason": "tool_calls", "message": {"role": "assistant", "content": "x"}}],
        usage={"prompt_tokens": prompt_tokens, "completion_tokens": 10, "total_tokens": prompt_tokens + 10},
    )


@pytest.fixture
def replies(monkeypatch):
    script = []
    monkeypatch.setattr(litellm, "completion", lambda **kwargs: response(script.pop(0)))
    return script


def make_model(at: int) -> BadgerLitellmModel:
    model = BadgerLitellmModel(model_name="openai/test", model_kwargs={"max_tokens": 1000})
    model.strip_reasoning_at = at
    return model


def sends_thinking(model: BadgerLitellmModel) -> bool:
    return "reasoning_content" in model._prepare_messages_for_api(HISTORY)[1]


def test_thinking_is_sent_below_the_threshold(replies):
    replies += [100, 179_999]
    model = make_model(at=180_000)
    for _ in range(2):
        assert sends_thinking(model)
        model._query([])
    assert sends_thinking(model)
    assert model.reasoning_stripped_at_tokens is None


def test_thinking_is_dropped_from_the_threshold_on_and_stays_dropped(replies):
    replies += [180_000, 60_000]
    model = make_model(at=180_000)
    model._query([])
    assert not sends_thinking(model)
    assert model.reasoning_stripped_at_tokens == 180_000
    model._query([])  # the next request is much smaller, but the switch stays on
    assert not sends_thinking(model)
    assert model.reasoning_stripped_at_tokens == 180_000


def test_zero_turns_it_off(replies):
    replies += [240_000]
    model = make_model(at=0)
    model._query([])
    assert sends_thinking(model)


def test_threshold_from_env(monkeypatch):
    monkeypatch.delenv("AGENT_STRIP_REASONING_AT", raising=False)
    assert _strip_reasoning_at() == DEFAULT_STRIP_REASONING_AT == 180_000
    monkeypatch.setenv("AGENT_STRIP_REASONING_AT", "0")
    assert _strip_reasoning_at() == 0
    monkeypatch.setenv("AGENT_STRIP_REASONING_AT", "lots")
    with pytest.raises(ValueError):
        _strip_reasoning_at()
