"""Small, bounded local runner for user-visible Python code checks."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict

MAX_CODE_CHARS = 30_000
MAX_OUTPUT_CHARS = 20_000
MAX_TIMEOUT_SECONDS = 15

BLOCKED_PATTERNS = (
    r"(?:^|\n)\s*(?:import\s+os|from\s+os\s+import)",
    r"\b(?:subprocess|socket|shutil|ctypes|winreg)\b",
    r"\b(?:requests|httpx|urllib|ftplib)\b",
    r"\b(?:eval|exec|compile|__import__)\s*\(",
    r"\bopen\s*\(",
    r"(?:os\.system|os\.popen|os\.remove|os\.unlink|os\.rmdir)",
)


def _clip(value: str) -> str:
    value = value or ""
    return value if len(value) <= MAX_OUTPUT_CHARS else value[:MAX_OUTPUT_CHARS] + "\n... output truncated ..."


def _blocked_reason(code: str) -> str | None:
    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, code, flags=re.IGNORECASE):
            return "This runner blocks filesystem, network, process, and dynamic-code operations."
    return None


def run_python_code(code: str, timeout_seconds: int = 10) -> Dict[str, Any]:
    """Run a bounded Python snippet and return safe, display-ready results."""
    code = str(code or "")
    if not code.strip():
        return {"success": False, "status": "invalid", "error": "Python code is empty."}
    if len(code) > MAX_CODE_CHARS:
        return {"success": False, "status": "invalid", "error": f"Code is limited to {MAX_CODE_CHARS} characters."}

    reason = _blocked_reason(code)
    if reason:
        return {"success": False, "status": "blocked", "error": reason}

    try:
        timeout = max(1, min(int(timeout_seconds), MAX_TIMEOUT_SECONDS))
    except (TypeError, ValueError):
        timeout = 10

    started = time.perf_counter()
    try:
        with tempfile.TemporaryDirectory(prefix="ajax_code_") as temp_dir:
            script_path = Path(temp_dir) / "main.py"
            script_path.write_text(code, encoding="utf-8")
            env = {"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
            completed = subprocess.run(
                [sys.executable, "-I", str(script_path)],
                cwd=temp_dir,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                shell=False,
                creationflags=creationflags,
            )
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            stdout = _clip(completed.stdout.strip())
            stderr = _clip(completed.stderr.strip())
            return {
                "success": completed.returncode == 0,
                "status": "passed" if completed.returncode == 0 else "failed",
                "stdout": stdout,
                "stderr": stderr,
                "exit_code": completed.returncode,
                "duration_ms": duration_ms,
            }
    except subprocess.TimeoutExpired as exc:
        return {
            "success": False,
            "status": "timeout",
            "stdout": _clip((exc.stdout or "").strip() if isinstance(exc.stdout, str) else ""),
            "stderr": _clip((exc.stderr or "").strip() if isinstance(exc.stderr, str) else ""),
            "error": f"Code exceeded the {timeout}-second limit. GUI mainloops may need to be closed.",
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }
    except Exception as exc:
        return {"success": False, "status": "runner_error", "error": f"Runner error: {exc}"}
