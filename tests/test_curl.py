"""
Integration tests for the chat completion endpoint (`/v1/chat/completions`).

These tests validate the basic behavior of the chat API, ensuring:
- Successful responses (HTTP 200) for valid requests
- Proper JSON response structure (presence of `choices`)
- Correct `Content-Type` header in responses
- Graceful handling of invalid endpoints (returning 4xx errors)

Markers:
- curl: Indicates tests that simulate raw HTTP (cURL-like) interactions
- smoke: Basic health checks to verify the API is up and responding

Fixtures:
- client (httpx.Client): Pre-configured HTTP client for making requests
- model (str): Model identifier to be used in the request payload
- minimal_messages (list): Minimal valid chat message structure
"""
import httpx
import pytest

CHAT_PATH = "/v1/chat/completions"

@pytest.mark.curl
@pytest.mark.smoke
def test_curl_chat_completion_returns_200(client: httpx.Client, model, minimal_messages):
    """
    Validate that a valid chat completion request returns HTTP 200
    and includes a non-empty 'choices' field in the response body.
    """
    payload = {"model": model, "messages": minimal_messages}

    response = client.post(
        CHAT_PATH,
        json=payload,
        headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 200, (
        f"Expected 200 but got {response.status_code}: {response.text}"
    )

    body = response.json()
    assert "choices" in body, f"Missing 'choices' in response: {body}"
    assert len(body["choices"]) > 0


@pytest.mark.curl
def test_curl_response_content_type_is_json(client: httpx.Client, model, minimal_messages):
    """
    Ensure that the chat completion endpoint responds with
    'application/json' as the Content-Type header.
    """
    response = client.post(
        CHAT_PATH,
        json={"model": model, "messages": minimal_messages},
    )
    assert response.status_code == 200
    assert "application/json" in response.headers.get("content-type", "")


def test_curl_invalid_path_returns_4xx(client: httpx.Client):
    """
    Verify that requests to an invalid endpoint return a 4xx status code,
    indicating proper error handling for unknown routes.
    """
    response = client.post("/v1/this-does-not-exist", json={})
    assert response.status_code >= 400, (
        f"Expected 4XX but got {response.status_code}: {response.text}"
    )
