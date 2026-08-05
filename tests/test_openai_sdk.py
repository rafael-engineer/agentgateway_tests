"""Integration tests using the official OpenAI Python SDK against agentgateway."""

import os

import pytest
from openai import APIStatusError, OpenAI


def _openai_client(base_url: str) -> OpenAI:
    """Create an OpenAI SDK client pointed at the local gateway."""
    return OpenAI(
        api_key=os.getenv("OPENAI_API_KEY", "local-test-key"),
        base_url=f"{base_url}/v1",
    )


@pytest.mark.sdk
@pytest.mark.openai_sdk
@pytest.mark.chat_completion
def test_openai_sdk_chat_completion(base_url: str, model: str):
    """OpenAI SDK should complete a chat request through the gateway."""
    client = _openai_client(base_url)

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Reply with exactly: pong"}],
        max_tokens=10,
    )

    assert response.id
    assert response.choices
    assert response.choices[0].message is not None
    content = response.choices[0].message.content
    assert isinstance(content, str)
    assert content.strip() != ""


@pytest.mark.sdk
@pytest.mark.openai_sdk
@pytest.mark.chat_completion
def test_openai_sdk_returns_usage_metrics(base_url: str, model: str):
    """OpenAI SDK responses should expose usage totals from the gateway."""
    client = _openai_client(base_url)

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Reply with exactly: pong"}],
        max_tokens=10,
    )

    assert response.usage is not None
    assert response.usage.prompt_tokens > 0
    assert response.usage.completion_tokens > 0
    assert response.usage.total_tokens == (
        response.usage.prompt_tokens + response.usage.completion_tokens
    )


@pytest.mark.sdk
@pytest.mark.openai_sdk
@pytest.mark.chat_completion
def test_openai_sdk_accepts_system_and_user_messages(base_url: str, model: str):
    """OpenAI SDK should forward a multi-turn prompt correctly."""
    client = _openai_client(base_url)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a concise assistant."},
            {"role": "user", "content": "Say hello in one word."},
        ],
        temperature=0,
        max_tokens=10,
    )

    assert response.choices
    assert response.choices[0].finish_reason in {"stop", "length"}
    assert response.choices[0].message.role == "assistant"


@pytest.mark.sdk
@pytest.mark.openai_sdk
@pytest.mark.chat_completion
def test_openai_sdk_accepts_multiturn_conversation(base_url: str, model: str):
    """OpenAI SDK should preserve prior assistant turns in the forwarded history."""
    client = _openai_client(base_url)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a concise assistant."},
            {"role": "user", "content": "Answer with one word: blue"},
            {"role": "assistant", "content": "blue"},
            {"role": "user", "content": "Repeat your previous answer in one word."},
        ],
        temperature=0,
        max_tokens=10,
    )

    assert response.choices
    assert response.choices[0].message is not None
    assert response.choices[0].message.role == "assistant"
    assert isinstance(response.choices[0].message.content, str)
    assert response.choices[0].message.content.strip() != ""


@pytest.mark.sdk
@pytest.mark.openai_sdk
@pytest.mark.chat_completion
def test_openai_sdk_agent_action_returns_tool_call(base_url: str, model: str):
    """OpenAI SDK should surface structured tool calls for agent-like actions."""
    client = _openai_client(base_url)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": "Use the weather tool to get the forecast for Porto Alegre.",
            },
        ],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "description": "Get the weather for a city.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "city": {"type": "string"},
                        },
                        "required": ["city"],
                    },
                },
            }
        ],
        tool_choice={
            "type": "function",
            "function": {"name": "get_weather"},
        },
        max_tokens=50,
    )

    assert response.choices
    message = response.choices[0].message
    assert message.tool_calls, "Expected the model to trigger a tool call"
    tool_call = message.tool_calls[0]
    assert tool_call.function.name == "get_weather"
    assert "Porto Alegre" in tool_call.function.arguments


@pytest.mark.sdk
@pytest.mark.openai_sdk
@pytest.mark.chat_completion
def test_openai_sdk_rejects_empty_messages(base_url: str, model: str):
    """OpenAI SDK should surface gateway validation errors for empty messages."""
    client = _openai_client(base_url)

    with pytest.raises(APIStatusError) as exc_info:
        client.chat.completions.create(
            model=model,
            messages=[],
        )

    assert exc_info.value.status_code >= 400
