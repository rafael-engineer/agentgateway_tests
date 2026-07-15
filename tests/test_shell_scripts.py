"""
Tests for shell scripts under scripts/.

Covers two concerns:
- Presence: every expected script exists on disk, is non-empty, and starts with a shebang.
- Execution: each script runs without error and produces the expected output tokens.

All tests are marked ``shell`` so they can be skipped in environments without bash
(e.g. minimal CI images that lack Git for Windows or WSL).
"""

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).parent.parent / "scripts"


def _bash() -> str:
    """
    Locate a real bash executable, skipping the WindowsApps WSL stub.

    Checks a prioritised list of Git for Windows paths first, then falls back
    to ``shutil.which``. Calls ``pytest.skip`` if no usable bash is found so
    that shell tests are silently skipped rather than erroring on Windows
    machines without Git for Windows or a WSL installation.

    Returns
    -------
    str
        Absolute path to a bash executable.
    """
    candidates = [
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files\Git\usr\bin\bash.exe",
        r"C:\Program Files (x86)\Git\bin\bash.exe",
        "/usr/bin/bash",
        "/bin/bash",
    ]
    for path in candidates:
        if Path(path).exists():
            return path

    found = shutil.which("bash")
    if found and "WindowsApps" not in found:
        return found

    pytest.skip("No real bash found (install Git for Windows or run on Linux CI)")


def run_script(name: str, *args: str, env: dict | None = None, timeout: int = 30):
    """
    Execute a shell script through a real bash and return the completed process.

    Converts the script path to POSIX notation so Git Bash can resolve it on
    Windows, then delegates to ``subprocess.run`` with stdout/stderr captured.

    Parameters
    ----------
    name:
        Filename of the script relative to ``scripts/`` (e.g. ``"smoke-test.sh"``).
    *args:
        Positional arguments forwarded to the script.
    env:
        Optional environment mapping passed to the subprocess. When ``None``
        the current process environment is inherited.
    timeout:
        Seconds before the subprocess is killed and ``TimeoutExpired`` is raised.

    Returns
    -------
    subprocess.CompletedProcess
        Contains ``returncode``, ``stdout``, and ``stderr``.
    """
    script_path = SCRIPTS_DIR / name
    assert script_path.exists(), f"Script not found: {script_path}"

    # Convert Windows path to POSIX so Git Bash resolves it correctly.
    posix_path = script_path.as_posix()

    cmd = [_bash(), posix_path, *args]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


@pytest.mark.shell
class TestScriptsPresence:
    """Verify that every expected script file exists, is non-empty, and has a shebang.

    These checks are intentionally lightweight: they assert that the scripts were
    committed and are structurally valid shell files before any execution is attempted.
    """

    EXPECTED = [
        "check-prereqs.sh",
        "validate-backend-name.sh",
        "smoke-test.sh",
    ]

    @pytest.mark.parametrize("script", EXPECTED)
    def test_script_exists_and_non_empty(self, script):
        """Assert the script file exists on disk and contains at least one byte."""
        path = SCRIPTS_DIR / script
        assert path.exists()
        assert path.stat().st_size > 0

    @pytest.mark.parametrize("script", EXPECTED)
    def test_script_has_shebang(self, script):
        """Assert the first line starts with ``#!`` so bash can execute the script directly."""
        first_line = (SCRIPTS_DIR / script).read_text().splitlines()[0]
        assert first_line.startswith("#!")


@pytest.mark.shell
class TestScriptsExecute:
    """Run each script and verify its exit code and output tokens.

    These are reference-level smoke tests: they confirm that the script can be
    invoked end-to-end and emits the minimum expected output, even if the script
    body is a stub.
    """

    def test_smoke_echoes_and_exits_zero(self):
        """``smoke-test.sh`` must exit 0 and print ``SMOKE PASS`` to stdout."""
        result = run_script("smoke-test.sh")
        assert result.returncode == 0
        assert "SMOKE PASS" in result.stdout

    def test_check_prereqs_mentions_tools(self):
        """``check-prereqs.sh`` must exit 0 and mention ``kubectl`` in its output."""
        result = run_script("check-prereqs.sh")
        assert result.returncode == 0
        assert "kubectl" in result.stdout

    def test_validate_accepts_name(self):
        """``validate-backend-name.sh`` must exit 0 and print ``VALIDATED`` for a valid name."""
        result = run_script("validate-backend-name.sh", "openai")
        assert result.returncode == 0
        assert "VALIDATED" in result.stdout

    def test_validate_missing_arg_exits_three(self):
        """``validate-backend-name.sh`` must exit 3 when called without arguments."""
        result = run_script("validate-backend-name.sh")
        assert result.returncode == 3