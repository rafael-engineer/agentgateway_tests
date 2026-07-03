"""
pytest suite for the llm backend exposed via agentgateway.

covers:
- successful chat completion
- response schema (openai-compatible)
- token usage metrics
- parameter forwarding (temperature, max_tokens)
- error handling (malformed payloads)
"""
import httpx
import pytest

chat_path = "/v1/chat/completions"

# ------- happy path -------

@pytest.mark.chat_completion
class TestChatCompletionHappyPath:
    def test_returns_assistant_message(self, client, model, system_user_messages):
        """gateway must return an assistant message with non-empty content."""
        response = client.post(
            chat_path,
            json={"model": model, "messages": system_user_messages},
        )
        assert response.status_code == 200

        choice = response.json()["choices"][0]
        assert choice["message"]["role"] == "assistant"
        assert isinstance(choice["message"]["content"], str)
        assert choice["message"]["content"].strip() != ""

    def test_response_has_openai_compatible_schema(self, client, model, minimal_messages):
        """the response must match the openai chat completion schema."""
        response = client.post(
            chat_path,
            json={"model": model, "messages": minimal_messages},
        )
        body = response.json()

        required_fields = {"id", "object", "created", "model", "choices", "usage"}
        missing = required_fields - body.keys()
        assert not missing, f"missing fields in response: {missing}"

        assert body["object"] == "chat.completion"
        assert isinstance(body["choices"], list) and len(body["choices"]) > 0
        assert body["choices"][0].get("finish_reason") in {"stop", "length"}

    def test_usage_metrics_are_consistent(self, client, model, minimal_messages):
        """token usage totals must equal prompt + completion tokens."""
        response = client.post(
            chat_path,
            json={"model": model, "messages": minimal_messages},
        )
        usage = response.json()["usage"]

        assert usage["prompt_tokens"] > 0
        assert usage["completion_tokens"] > 0
        assert usage["total_tokens"] == (
            usage["prompt_tokens"] + usage["completion_tokens"]
        )

# ------- parameter forwarding -------

@pytest.mark.chat_completion
class TestParameterForwarding:
    @pytest.mark.parametrize("temperature", [0.0, 0.7, 1.0])
    def test_temperature_is_accepted(self, client, model, minimal_messages, temperature):
        """the gateway must forward 'temperature' to the backend."""
        response = client.post(
            chat_path,
            json={
                "model": model,
                "messages": minimal_messages,
                "temperature": temperature,
                "max_tokens": 20,
            }
        )
        assert response.status_code == 200

    def test_max_tokens_caps_response(self, client, model, system_user_messages):
        """setting max_tokens must constrain completion length."""
        response = client.post(
            chat_path,
            json={
                "model": model,
                "messages": system_user_messages,
                "max_tokens": 5,
            }
        )
        body = response.json()
        assert body["choices"][0]["finish_reason"] in {"length", "stop"}
        assert body["usage"]["completion_tokens"] <= 5

# ------- error handling -------

@pytest.mark.chat_completion
class TestErrorHandling:
    @pytest.mark.parametrize("missing", ["messages"])
    def test_rejects_payload_missing_required_fields(
            self, client, model, minimal_messages, missing
    ):
        """malformed payloads mist not return 200"""
        payload = {"model": model, "messages": minimal_messages}
        payload.pop(missing)

        response = client.post(chat_path, json=payload)
        assert response.status_code >= 400

    def test_empty_messages_is_rejected(self, client, model):
        """an empty messages array is invalid"""
        response = client.post(
            chat_path,
            json={"model": model, "messages": []},
        )
        assert response.status_code >= 400
