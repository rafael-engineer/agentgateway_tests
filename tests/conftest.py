"""Shared fixtures for agentgateway integration tests."""
import os
from typing import Iterator

import httpx
import pytest
from dotenv import load_dotenv

load_dotenv()


# ------- Configuration -------

@pytest.fixture(scope="session")
def base_url() -> str:
    """Get the base URL for the agentgateway API.

    Returns the AGENTGATEWAY_BASE_URL environment variable or default to localhost:8080.
    """
    return os.getenv("AGENTGATEWAY_BASE_URL", "http://localhost:8080")


@pytest.fixture(scope="session")
def model() -> str:
    """Get the LLM model name to use for tests.

    Returns the LLM_MODEL environment variable or defaults to gpt-4o.
    """
    return os.getenv("LLM_MODEL", "gtp-4o")


@pytest.fixture(scope="session")
def request_timeout() -> int:
    """Get the request timeout in seconds.

    Returns the REQUEST_TIMEOUT environment variable or defaults to 30 seconds.
    """
    return int(os.getenv("REQUEST_TIMEOUT", "30"))


# ------- HTTP Client -------

@pytest.fixture(scope="session")
def client(base_url: str, request_timeout: int) -> Iterator[httpx.Client]:
    """Reusable HTTP client pointing to the local agentgateway server."""
    with httpx.Client(base_url=base_url, timeout=request_timeout) as client:
        yield client


# ------- Common payloads -------

@pytest.fixture
def minimal_messages() -> list:
    """Smallest valid chat completion payload."""
    return [
        {
            "role": "user",
            "content": "Reply with the single word: pong"
        },
    ]


@pytest.fixture
def system_user_messages() -> list:
    """Two-turn payload (system + user)."""
    return [
        {"role": "system", "content": "You are a concise assistant."},
        {"role": "user", "content": "Say 'hello' in one word."},
    ]


# ------- Health check (skips suite if gateway is down) -------

@pytest.fixture(autouse=True)
def _ensure_gateway_alive(client: httpx.Client):
    """Skip tests automatically if the gateway is unreachable.

    Validates that the agentgateway is accessible before running any tests.
    If unreachable, all tests in the suite are skipped with a helpful message.
    """
    try:
        client.get("/", timeout=2)
    except (httpx.ConnectError, httpx.ReadTimeout):
        pytest.skip(
            "agentgateway unreachable on the configured base_url - "
            "is the port-forward running?"
        )