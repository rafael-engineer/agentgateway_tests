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
    return os.getenv("AGENTGATEWAY_BASE_URL", "http://localhost:8080")


@pytest.fixture(scope="session")
def model() -> str:
    return os.getenv("LLM_MODEL", "gtp-4o")


@pytest.fixture(scope="session")
def request_timeout() -> int:
    return int(os.getenv("REQUEST_TIMEOUT", "30"))


# ------- HTTP Client -------

def client(base_url: str, request_timeout: int) -> Iterator[httpx.Client]:
    """Reusable HTTP client pointing to the local agentgateway server."""
    with httpx.Client(base_url=base_url, timeout=request_timeout) as client:
        yield client
