#!/usr/bin/env python3
"""Check if agentgateway handles concurrent load-balancer traffic correctly.

This script validates that the gateway can serve concurrent requests to the
OpenAI-compatible chat completion endpoint and returns enough successful 200
responses for the configured backend expectation.

Exit codes:
- 0: check passed
- 1: connectivity/network failure
- 2: check executed but LB criterion not met
- 3: invalid CLI usage
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

import httpx


DEFAULT_PATH = "/v1/chat/completions"


@dataclass
class CheckResult:
    total_requests: int
    concurrency: int
    expected_backends: int
    ok_200: int
    non_200: int
    network_errors: int
    statuses: list[int]
    passed: bool


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return parsed


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check agentgateway LB behavior with concurrent requests."
    )
    parser.add_argument(
        "--base-url",
        default="http://localhost:8080",
        help="Agentgateway base URL (default: http://localhost:8080)",
    )
    parser.add_argument(
        "--model",
        default="gpt-4o",
        help="Model name to send in requests (default: gpt-4o)",
    )
    parser.add_argument(
        "--expected-backends",
        required=True,
        type=_positive_int,
        help="Expected number of backends behind load balancer (must be > 0)",
    )
    parser.add_argument(
        "--requests",
        type=_positive_int,
        default=10,
        help="Total number of requests to send (default: 10)",
    )
    parser.add_argument(
        "--concurrency",
        type=_positive_int,
        default=5,
        help="Number of parallel workers (default: 5)",
    )
    parser.add_argument(
        "--timeout",
        type=_positive_int,
        default=30,
        help="HTTP timeout in seconds (default: 30)",
    )
    parser.add_argument(
        "--path",
        default=DEFAULT_PATH,
        help=f"Completions path (default: {DEFAULT_PATH})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print result as JSON",
    )
    return parser


def _fire_request(base_url: str, path: str, timeout: int, payload: dict[str, Any]) -> int:
    try:
        with httpx.Client(base_url=base_url, timeout=timeout) as client:
            response = client.post(path, json=payload)
            return response.status_code
    except httpx.HTTPError:
        return 0


def run_check(
    *,
    base_url: str,
    model: str,
    expected_backends: int,
    requests: int,
    concurrency: int,
    timeout: int,
    path: str,
) -> CheckResult:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 5,
    }

    with httpx.Client(base_url=base_url, timeout=timeout) as client:
        client.get("/", timeout=min(5, timeout))

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [
            pool.submit(_fire_request, base_url, path, timeout, payload)
            for _ in range(requests)
        ]
        statuses = [future.result() for future in futures]

    ok_200 = sum(1 for status in statuses if status == 200)
    network_errors = sum(1 for status in statuses if status == 0)
    non_200 = len(statuses) - ok_200 - network_errors

    # "Load balancer funcionando" per current contract: multiple 200 responses
    # in parallel and minimum successes that matches expected backends.
    passed = ok_200 >= 2 and ok_200 >= expected_backends

    return CheckResult(
        total_requests=requests,
        concurrency=concurrency,
        expected_backends=expected_backends,
        ok_200=ok_200,
        non_200=non_200,
        network_errors=network_errors,
        statuses=statuses,
        passed=passed,
    )


def _print_result(result: CheckResult, as_json: bool) -> None:
    if as_json:
        print(
            json.dumps(
                {
                    "passed": result.passed,
                    "expected_backends": result.expected_backends,
                    "total_requests": result.total_requests,
                    "concurrency": result.concurrency,
                    "ok_200": result.ok_200,
                    "non_200": result.non_200,
                    "network_errors": result.network_errors,
                    "statuses": result.statuses,
                }
            )
        )
        return

    if result.passed:
        print(
            "LB CHECK PASS: "
            f"ok_200={result.ok_200}, "
            f"expected_backends={result.expected_backends}, "
            f"total={result.total_requests}, "
            f"concurrency={result.concurrency}"
        )
        return

    print(
        "LB CHECK FAIL: "
        f"ok_200={result.ok_200}, "
        f"expected_backends={result.expected_backends}, "
        f"non_200={result.non_200}, "
        f"network_errors={result.network_errors}, "
        f"total={result.total_requests}, "
        f"concurrency={result.concurrency}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 3

    try:
        result = run_check(
            base_url=args.base_url,
            model=args.model,
            expected_backends=args.expected_backends,
            requests=args.requests,
            concurrency=args.concurrency,
            timeout=args.timeout,
            path=args.path,
        )
    except httpx.HTTPError as exc:
        if args.json:
            print(json.dumps({"passed": False, "error": str(exc), "exit_code": 1}))
        else:
            print(f"LB CHECK ERROR: gateway unavailable or network failure: {exc}")
        return 1

    _print_result(result, args.json)
    return 0 if result.passed else 2


if __name__ == "__main__":
    sys.exit(main())
