"""Tests for the Python load-balancer check script."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).parent.parent / "scripts" / "check_lb_gateway.py"


def run_lb_script(*args: str, timeout: int = 60) -> subprocess.CompletedProcess:
    """Run the LB check script and capture outputs."""
    command = [sys.executable, str(SCRIPT_PATH), *args]
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout)


@pytest.mark.chat_completion
class TestLoadBalancerCheckScript:
    def test_script_requires_expected_backends(self):
        """CLI must fail with exit code 3 when required arg is missing."""
        result = run_lb_script()
        assert result.returncode == 3

    @pytest.mark.slow
    def test_script_runs_and_returns_known_exit_codes(self):
        """Script should return pass/fail codes based on runtime behavior.

        Allowed outputs:
        - 0: check passed
        - 1: connectivity/network failure
        - 2: criterion not met
        """
        base_url = os.getenv("AGENTGATEWAY_BASE_URL", "http://localhost:8080")
        model = os.getenv("LLM_MODEL", "gpt-4o")

        result = run_lb_script(
            "--base-url",
            base_url,
            "--model",
            model,
            "--expected-backends",
            "2",
            "--requests",
            "6",
            "--concurrency",
            "3",
            "--timeout",
            "30",
            "--json",
        )

        assert result.returncode in {0, 1, 2}, (
            f"Unexpected exit code: {result.returncode}\n"
            f"stdout={result.stdout}\n"
            f"stderr={result.stderr}"
        )
        assert result.stdout.strip() != "", "Expected JSON output in stdout"
