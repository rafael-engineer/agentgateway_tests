import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

CHAT_PATH = "/v1/chat/completions"

RATE_LIMIT_REQUESTS = 3
RATE_LIMIT_UNIT_SECONDS = 1
RATE_LIMIT_BURST = 3
BUCKET_CAPACITY = RATE_LIMIT_REQUESTS + RATE_LIMIT_BURST  # 6


@pytest.fixture
def light_payload(model):
    """Minimal request payload that still reaches the model."""
    return {
        "model": model,
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 5,
    }


def _fire_request(base_url, payload, timeout=30):
    """Send one request and return its HTTP status code."""
    with httpx.Client(base_url=base_url, timeout=timeout) as c:
        try:
            r = c.post(CHAT_PATH, json=payload)
            return r.status_code
        except httpx.HTTPError:
            return 0


@pytest.mark.chat_completion
@pytest.mark.rate_limit
class TestRateLimitingFunctional:
    """Concurrency-based checks for the rate-limit policy."""

    def test_single_request_within_limit_succeeds(self, client, light_payload):
        """A single request should pass."""
        response = client.post(CHAT_PATH, json=light_payload)
        assert response.status_code == 200

    def test_parallel_burst_returns_429(self, base_url, light_payload):
        """Concurrent requests should trigger at least one 429."""
        attempts = BUCKET_CAPACITY * 2

        with ThreadPoolExecutor(max_workers=attempts) as pool:
            futures = [
                pool.submit(_fire_request, base_url, light_payload)
                for _ in range(attempts)
            ]
            statuses = [f.result() for f in futures]

        ok_count = sum(1 for s in statuses if s == 200)
        throttled_count = sum(1 for s in statuses if s == 429)

        assert throttled_count > 0, (
            f"Expected at least one 429 with {attempts} parallel requests, "
            f"got: {statuses}"
        )
        assert ok_count <= BUCKET_CAPACITY + 2, (
            f"Expected at most ~{BUCKET_CAPACITY} successes, got {ok_count}"
        )

    def test_429_response_shape(self, base_url, light_payload):
        """A throttled response should still be well formed."""
        attempts = BUCKET_CAPACITY * 3

        with ThreadPoolExecutor(max_workers=attempts) as pool:
            futures = [
                pool.submit(_fire_request_full, base_url, light_payload)
                for _ in range(attempts)
            ]
            responses = [f.result() for f in futures]

        throttled = [r for r in responses if r is not None and r["status"] == 429]
        assert throttled, "Never got a 429"
        assert "content-type" in throttled[0]["headers"]

    def test_bucket_refills(self, base_url, light_payload):
        """After the window resets, requests should succeed again."""
        with ThreadPoolExecutor(max_workers=BUCKET_CAPACITY * 2) as pool:
            list(pool.map(
                lambda _: _fire_request(base_url, light_payload),
                range(BUCKET_CAPACITY * 2),
            ))

        time.sleep(RATE_LIMIT_UNIT_SECONDS + 2)

        status = _fire_request(base_url, light_payload)
        assert status == 200, f"Expected 200 after refill, got {status}"


def _fire_request_full(base_url, payload, timeout=30):
    """Return status code and headers for response-shape checks."""
    with httpx.Client(base_url=base_url, timeout=timeout) as c:
        try:
            r = c.post(CHAT_PATH, json=payload)
            return {"status": r.status_code, "headers": dict(r.headers)}
        except httpx.HTTPError:
            return None