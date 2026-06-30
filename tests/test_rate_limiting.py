import time
from idlelib import window

import httpx
import pytest

CHAT_PATH = "v1/chat/completions"

RATE_LIMIT_REQUESTS = 3
RATE_LIMIT_UNIT_SECONDS = 1
RATE_LIMIT_BURST = 3
BUCKET_CAPACITY = RATE_LIMIT_REQUESTS + RATE_LIMIT_BURST


@pytest.fixture
def light_payload(model):
    """Smallest payload that still triggers a real LLM call."""
    return {
        "model": model,
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 5
    }


@pytest.mark.rate_limit
class TestRateLimitingFunctional:
    """Validate that the policy enforces the documented limits."""

    def test_single_request_within_limit_succeeds(self, client, light_payload):
        """A single request must always succeed."""
        response = client.post(CHAT_PATH, json=light_payload)
        assert response.status_code == 200

    def test_burst_eventually_returns_429(self, client, light_payload):
        """
        Sending more than the bucket capacity in rapid succession must trigger at least one 429.
        """
        attempts = BUCKET_CAPACITY * 2
        statuses = []

        for _ in range(attempts):
            response = client.post(CHAT_PATH, json=light_payload)
            statuses.append(response.status_code)

        ok_count = sum(1 for s in statuses if s == 200)
        throttled_count = sum(1 for s in statuses if s == 429)

        assert throttled_count > 0, (
            f"Expected at least one 429 after {attempts} rapid requests,"
            f"got statuses: {statuses}"
        )
        assert ok_count <= BUCKET_CAPACITY +1, (
            f"Expected at most ~{BUCKET_CAPACITY} successes, got {ok_count}"
        )

    def test_429_response_is_well_formed(self, client, light_payload):
        """When throttled, the gateway must return a proper 429 with body."""
        throttled_response = None

        for _ in range(BUCKET_CAPACITY * 3):
            response =  client.post(CHAT_PATH, json=light_payload)
            if response.status_code == 429:
                throttled_response = response
                break

        assert throttled_response is not None, "Never got a 429"
        assert "content-type" in throttled_response.headers


@pytest.mark.rate_limit
@pytest.mark.slow
def test_rate_limit_steady_state(client, light_payload):
    """
    Over a windows of N seconds, the number of successful requests
    must be approximately N * requests_per_second + initial_burst.
    """
    window_seconds = 5
    deadline = time.monotonic() + window_seconds

    ok = 0
    throttled = 0

    while time.monotonic() < deadline:
        response = client.post(CHAT_PATH, json=light_payload)
        if response.status_code == 200:
            ok += 1
        elif response.status_code == 429:
            throttled += 1

    expected_ok = RATE_LIMIT_REQUESTS * window_seconds + RATE_LIMIT_BURST

    assert ok <= expected_ok + 3, (
        f"Got {ok} successes in {window_seconds}"
        f"expected {expected_ok}. Throttled {throttled}"
    )
    assert throttled > 0, "Expected some throttling in steady-state run"
