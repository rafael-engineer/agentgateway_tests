"""Integration tests using the official Anthropic SDK against agentgateway."""

import os

import pytest
from anthropic import APIStatusError, Anthropic


def _anthropic_client(base_url: str) -> Anthropic:
    """Create an Anthropic SDK client pointed at the local gateway."""
    return Anthropic(
        api_key=os.getenv("ANTHROPIC_API_KEY", "local-test-key"),
        base_url=base_url,
    )


@pytest.mark.sdk
@pytest.mark.anthropic_sdk
def test_anthropic_sdk_messages_endpoint(base_url: str, model: str):
    """Anthropic SDK should reach the gateway messages endpoint successfully."""
    client = _anthropic_client(base_url)

    response = client.messages.create(
        model=model,
        max_tokens=20,
        messages=[{"role": "user", "content": "Reply with exactly: pong"}],
    )

    assert response.id
    assert response.content
    first_block = response.content[0]
    assert hasattr(first_block, "type")


@pytest.mark.sdk
@pytest.mark.anthropic_sdk
def test_anthropic_sdk_returns_text_content(base_url: str, model: str):
    """Anthropic SDK should return at least one text content block."""
    client = _anthropic_client(base_url)

    response = client.messages.create(
        model=model,
        max_tokens=20,
        messages=[{"role": "user", "content": "Reply with exactly: pong"}],
    )

    assert response.content
    text_blocks = [block for block in response.content if getattr(block, "type", None) == "text"]
    assert text_blocks, f"Expected at least one text block, got: {response.content}"
    assert text_blocks[0].text.strip() != ""


@pytest.mark.sdk
@pytest.mark.anthropic_sdk
def test_anthropic_sdk_accepts_system_prompt(base_url: str, model: str):
    """Anthropic SDK should forward system instructions through the gateway."""
    client = _anthropic_client(base_url)

    response = client.messages.create(
        model=model,
        system="You are a concise assistant.",
        max_tokens=20,
        messages=[{"role": "user", "content": "Say hello in one word."}],
    )

    assert response.id
    assert response.stop_reason in {"end_turn", "max_tokens", None}


@pytest.mark.sdk
@pytest.mark.anthropic_sdk
def test_anthropic_sdk_accepts_multiturn_conversation(base_url: str, model: str):
    """Anthropic SDK should preserve prior assistant turns in the forwarded history."""
    client = _anthropic_client(base_url)

    response = client.messages.create(
        model=model,
        system="You are a concise assistant.",
        max_tokens=20,
        messages=[
            {"role": "user", "content": "Answer with one word: blue"},
            {"role": "assistant", "content": "blue"},
            {"role": "user", "content": "Repeat your previous answer in one word."},
        ],
    )

    assert response.id
    assert response.content
    text_blocks = [block for block in response.content if getattr(block, "type", None) == "text"]
    assert text_blocks, f"Expected at least one text block, got: {response.content}"
    assert text_blocks[0].text.strip() != ""


@pytest.mark.sdk
@pytest.mark.anthropic_sdk
def test_anthropic_sdk_agent_action_returns_tool_use(base_url: str, model: str):
    """Anthropic SDK should surface structured tool use blocks for agent-like actions."""
    client = _anthropic_client(base_url)

    response = client.messages.create(
        model=model,
        max_tokens=128,
        messages=[
            {
                "role": "user",
                "content": "Use the weather tool to get the forecast for Porto Alegre.",
            }
        ],
        tools=[
            {
                "name": "get_weather",
                "description": "Get the weather for a city.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string"},
                    },
                    "required": ["city"],
                },
            }
        ],
        tool_choice={"type": "tool", "name": "get_weather"},
    )

    tool_uses = [block for block in response.content if getattr(block, "type", None) == "tool_use"]
    assert tool_uses, f"Expected at least one tool_use block, got: {response.content}"
    assert tool_uses[0].name == "get_weather"
    assert tool_uses[0].input.get("city") == "Porto Alegre"


@pytest.mark.sdk
@pytest.mark.anthropic_sdk
def test_anthropic_sdk_rejects_empty_messages(base_url: str, model: str):
    """Anthropic SDK should surface gateway validation errors for empty messages."""
    client = _anthropic_client(base_url)

    with pytest.raises(APIStatusError) as exc_info:
        client.messages.create(
            model=model,
            max_tokens=20,
            messages=[],
        )

    assert exc_info.value.status_code >= 400
