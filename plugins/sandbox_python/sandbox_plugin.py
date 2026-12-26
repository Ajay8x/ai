"""
AJAX AI - Sandboxed Python Runner Plugin (Jarvis-inspired)
Executes pure math/data-analysis Python snippets in an isolated subprocess with blocked OS/network imports.
"""

import ast
import os
import subprocess
import sys
from typing import List
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory

import tempfile
SANDBOX_DIR = (
    os.path.join(tempfile.gettempdir(), "ajax_sandbox")
    if os.environ.get("VERCEL")
    else os.path.join("data", "sandbox")
)
BLOCKED_MODULES = {
    "os", "sys", "subprocess", "socket", "shutil", "ctypes", "pathlib",
    "urllib", "requests", "httpx", "http", "ftplib", "smtplib", "multiprocessing",
    "threading", "importlib", "builtins", "pickle", "pty", "winreg",
}
BLOCKED_CALLS = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint"}


def _validate_safe_ast(code: str) -> str:
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in BLOCKED_MODULES:
                    return f"Blocked module import: {root}"
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in BLOCKED_MODULES:
                return f"Blocked module import: {root}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in BLOCKED_CALLS:
                return f"Blocked builtin call: {node.func.id}"
    return ""


class RunSandboxedPythonTool(BaseTool):
    name = "run_sandboxed_python"
    description = "Run safe math or data-analysis Python code in an isolated sandbox (no network or OS access)."
    category = ToolCategory.CUSTOM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python code to run (print() output is returned)"}
        },
        "required": ["code"],
    }

    def execute(self, code: str, **kwargs) -> ToolResult:
        try:
            err = _validate_safe_ast(code)
            if err:
                return ToolResult(success=False, output=None, error=f"Sandbox security policy: {err}")

            os.makedirs(SANDBOX_DIR, exist_ok=True)
            proc = subprocess.run(
                [sys.executable, "-I", "-c", code],
                cwd=SANDBOX_DIR,
                capture_output=True,
                text=True,
                timeout=5,
            )
            out = (proc.stdout or "").strip()
            err_out = (proc.stderr or "").strip()
            if proc.returncode != 0:
                return ToolResult(success=False, output=out or None, error=err_out or f"Exited with {proc.returncode}")
            return ToolResult(success=True, output=out or "(Executed with no stdout output)")
        except subprocess.TimeoutExpired:
            return ToolResult(success=False, output=None, error="Sandbox execution timed out (5s limit).")
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Sandbox error: {exc}")


class SandboxPythonPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [RunSandboxedPythonTool()]
