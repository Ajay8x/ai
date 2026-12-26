"""Authenticated endpoint for the bounded in-browser Python code runner and Coding Workspace."""

import os
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from starlette.concurrency import run_in_threadpool

from controllers.auth_controller import require_authenticated_user
from core.code_runner import run_python_code
from models.schemas import CodeRunRequest

code_router = APIRouter(prefix="/api/code", tags=["Code Runner"])

PROJECT_ROOT = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))).resolve()
_SKIP_DIRS = {".git", "node_modules", "__pycache__", "dist", "build", ".venv", "venv", "models"}
_ALLOWED_EXTS = {".py", ".js", ".ts", ".html", ".css", ".json", ".md", ".yaml", ".yml", ".txt", ".bat", ".sql"}


@code_router.post("/run")
async def run_code(req: CodeRunRequest, _current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    return await run_in_threadpool(run_python_code, req.code, req.timeout_seconds)


def _resolve_workspace_root(root: str = "") -> Path:
    r = (root or "").strip()
    if not r:
        raise HTTPException(status_code=400, detail="Select a PC folder first.")
    if os.environ.get("VERCEL"):
        raise HTTPException(status_code=400, detail="Server-side folder browsing is disabled on cloud; use 'PC Folder' button.")
    cand = Path(r).expanduser().resolve()
    if not cand.is_dir():
        raise HTTPException(status_code=404, detail=f"Folder not found: {r}")
    blocked_prefixes = (str(PROJECT_ROOT), r"C:\Windows", r"C:\ProgramData")
    if any(str(cand).lower().startswith(bp.lower()) for bp in blocked_prefixes):
        raise HTTPException(status_code=403, detail="Access to AJAX AI server and system directories is restricted.")
    return cand


@code_router.get("/tree")
async def list_workspace_files(_current_user: Dict[str, Any] = Depends(require_authenticated_user), root: str = ""):
    """Return a bounded, read-only list of source files in the user-selected PC folder (never server files)."""
    if not (root or "").strip():
        return {"root": "", "files": [], "truncated": False}
    base_dir = _resolve_workspace_root(root)
    files = []
    for cur_root, dirs, filenames in os.walk(base_dir):
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS and not d.startswith("."))
        for fn in sorted(filenames):
            if fn.startswith(".env") or Path(fn).suffix.lower() not in _ALLOWED_EXTS:
                continue
            rel = os.path.relpath(os.path.join(cur_root, fn), base_dir).replace("\\", "/")
            files.append(rel)
            if len(files) >= 250:
                return {"root": str(base_dir), "files": files, "truncated": True}
    return {"root": str(base_dir), "files": files, "truncated": False}


@code_router.get("/file")
async def read_workspace_file(path: str, root: str = "", _current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Read a workspace source file safely (path-traversal and secret protected)."""
    base_dir = _resolve_workspace_root(root)
    rel = (path or "").strip().lstrip("/\\")
    if not rel or ".." in rel or os.path.basename(rel).startswith(".env"):
        raise HTTPException(status_code=400, detail="Invalid or restricted file path.")
    target = (base_dir / rel).resolve()
    if not str(target).startswith(str(base_dir)) or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    if target.stat().st_size > 200 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 200 KB preview limit.")
    return {"path": rel.replace("\\", "/"), "content": target.read_text(encoding="utf-8", errors="replace")}


@code_router.post("/save")
async def save_workspace_file(
    payload: Dict[str, Any],
    _current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Save edited code to a user-selected PC folder file (never inside AJAX AI server root or .env)."""
    rel = str((payload or {}).get("path") or "").strip().lstrip("/\\")
    root = str((payload or {}).get("root") or "").strip()
    content = str((payload or {}).get("content") or "")
    if not root:
        raise HTTPException(status_code=400, detail="A user PC folder root is required to save.")
    if not rel or ".." in rel or os.path.basename(rel).startswith(".env"):
        raise HTTPException(status_code=400, detail="Invalid or restricted file path.")
    base_dir = _resolve_workspace_root(root)
    target = (base_dir / rel).resolve()
    if not str(target).startswith(str(base_dir)):
        raise HTTPException(status_code=403, detail="Path escapes selected PC folder.")
    if target.suffix.lower() not in _ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="Unsupported file extension for IDE save.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"success": True, "path": rel.replace("\\", "/"), "bytes": len(content.encode("utf-8"))}


@code_router.post("/create")
async def create_workspace_entry(
    payload: Dict[str, Any],
    _current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Create a new file or folder inside the user-selected PC folder."""
    rel = str((payload or {}).get("path") or "").strip().lstrip("/\\")
    root = str((payload or {}).get("root") or "").strip()
    kind = str((payload or {}).get("kind") or "file").strip().lower()
    if not root:
        raise HTTPException(status_code=400, detail="Open a PC folder path first.")
    if not rel or ".." in rel or os.path.basename(rel).startswith(".env"):
        raise HTTPException(status_code=400, detail="Invalid or restricted path.")
    base_dir = _resolve_workspace_root(root)
    target = (base_dir / rel).resolve()
    if not str(target).startswith(str(base_dir)):
        raise HTTPException(status_code=403, detail="Path escapes selected PC folder.")
    if kind == "folder":
        target.mkdir(parents=True, exist_ok=True)
    else:
        if target.suffix.lower() not in _ALLOWED_EXTS:
            raise HTTPException(status_code=400, detail="Unsupported file extension.")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text("", encoding="utf-8")
    return {"success": True, "kind": kind, "path": rel.replace("\\", "/")}


@code_router.delete("/file")
async def delete_workspace_file(
    payload: Dict[str, Any],
    _current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Delete a file inside a user-selected PC folder (never server root or .env)."""
    rel = str((payload or {}).get("path") or "").strip().lstrip("/\\")
    root = str((payload or {}).get("root") or "").strip()
    if not root:
        raise HTTPException(status_code=400, detail="Open a PC folder path first.")
    if not rel or ".." in rel or os.path.basename(rel).startswith(".env"):
        raise HTTPException(status_code=400, detail="Invalid or restricted file path.")
    base_dir = _resolve_workspace_root(root)
    target = (base_dir / rel).resolve()
    if not str(target).startswith(str(base_dir)) or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    target.unlink()
    return {"success": True, "deleted": rel.replace("\\", "/")}


@code_router.post("/pick-folder")
async def pick_local_pc_folder(_current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Open a native Windows folder dialog on local PC and return the exact selected path."""
    import subprocess
    import sys

    if os.environ.get("VERCEL"):
        raise HTTPException(status_code=400, detail="Native folder dialog is only available on local PC.")

    script = (
        "import tkinter as tk; from tkinter import filedialog; "
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
        "p = filedialog.askdirectory(title='Select PC Folder for AJAX IDE'); "
        "print(p or '')"
    )

    def _ask():
        return subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120)

    try:
        proc = await run_in_threadpool(_ask)
        chosen = (proc.stdout or "").strip()
        if not chosen:
            return {"cancelled": True, "path": ""}
        resolved = _resolve_workspace_root(chosen)
        return {"cancelled": False, "path": str(resolved)}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Folder picker failed: {exc}")


_BLOCKED_TERMINAL_PATTERNS = (
    "format ", "diskpart", "bcdedit", "cipher /w", "shutdown", "restart-computer",
    "stop-computer", "reg delete hklm", "rm -rf /", "del /s /q c:\\", ".env",
)


@code_router.post("/terminal")
async def run_local_terminal_command(
    payload: Dict[str, Any],
    _current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Run a user-submitted CMD or PowerShell command in the selected PC folder on the local machine."""
    import subprocess

    if os.environ.get("VERCEL"):
        raise HTTPException(status_code=400, detail="Local CMD/PowerShell terminal is only available when running on your PC.")

    cmd = str((payload or {}).get("command") or "").strip()
    shell_type = str((payload or {}).get("shell") or "powershell").strip().lower()
    root = str((payload or {}).get("root") or "").strip()

    if not cmd:
        raise HTTPException(status_code=400, detail="Command is required.")
    if len(cmd) > 1000:
        raise HTTPException(status_code=400, detail="Command too long.")
    cmd_low = cmd.lower()
    if any(pat in cmd_low for pat in _BLOCKED_TERMINAL_PATTERNS):
        raise HTTPException(status_code=403, detail="Blocked potentially destructive or restricted command.")

    cwd = str(_resolve_workspace_root(root)) if root else os.path.expanduser("~")
    if shell_type == "cmd":
        argv = ["cmd.exe", "/c", cmd]
    else:
        argv = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd]

    def _exec():
        return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=15)

    try:
        proc = await run_in_threadpool(_exec)
        return {
            "success": proc.returncode == 0,
            "returncode": proc.returncode,
            "shell": shell_type,
            "cwd": cwd,
            "stdout": (proc.stdout or "").strip(),
            "stderr": (proc.stderr or "").strip(),
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "returncode": -1, "shell": shell_type, "cwd": cwd, "stdout": "", "stderr": "Command timed out (15s limit)."}
    except Exception as exc:
        return {"success": False, "returncode": -1, "shell": shell_type, "cwd": cwd, "stdout": "", "stderr": str(exc)}


@code_router.post("/open-terminal")
async def launch_external_terminal(
    payload: Dict[str, Any],
    _current_user: Dict[str, Any] = Depends(require_authenticated_user),
):
    """Open an interactive external CMD or PowerShell window in the user's opened PC folder."""
    import subprocess

    if os.environ.get("VERCEL"):
        raise HTTPException(status_code=400, detail="External terminal window is only available on local PC.")

    shell_type = str((payload or {}).get("shell") or "powershell").strip().lower()
    root = str((payload or {}).get("root") or "").strip()
    cwd = str(_resolve_workspace_root(root)) if root else os.path.expanduser("~")

    try:
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        if shell_type == "cmd":
            subprocess.Popen(["cmd.exe", "/k", f"cd /d \"{cwd}\""], cwd=cwd, creationflags=flags)
        else:
            subprocess.Popen(["powershell.exe", "-NoExit", "-Command", f"Set-Location -LiteralPath '{cwd}'"], cwd=cwd, creationflags=flags)
        return {"success": True, "shell": shell_type, "cwd": cwd}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not launch terminal: {exc}")
