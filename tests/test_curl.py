import httpx
import pytest

CHAT_PATH = "/v1/chat/completions"

@pytest.mark.curl
@pytest.mark.smoke
def test_curl_chat_completion_returns_200(client: httpx.Client, model, minimal_messages):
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
    response = client.post(
        CHAT_PATH,
        json={"model": model, "messages": minimal_messages},
    )
    assert response.status_code == 200
    assert "application/json" in response.headers.get("content-type", "")


def test_curl_invalid_path_returns_4xx(client: httpx.Client):
    response = client.post("/v1/this-does-not-exist", json={})
    assert response.status_code >= 400, (
        f"Expected 4XX but got {response.status_code}: {response.text}"
    )
