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


@code_router.get("/tree")
async def list_workspace_files(_current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Return a bounded, read-only list of source files in the project workspace."""
    files = []
    for root, dirs, filenames in os.walk(PROJECT_ROOT):
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS and not d.startswith("."))
        for fn in sorted(filenames):
            if fn.startswith(".env") or Path(fn).suffix.lower() not in _ALLOWED_EXTS:
                continue
            rel = os.path.relpath(os.path.join(root, fn), PROJECT_ROOT).replace("\\", "/")
            files.append(rel)
            if len(files) >= 250:
                return {"files": files, "truncated": True}
    return {"files": files, "truncated": False}


@code_router.get("/file")
async def read_workspace_file(path: str, _current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Read a workspace source file safely (path-traversal and secret protected)."""
    rel = (path or "").strip().lstrip("/\\")
    if not rel or ".." in rel or os.path.basename(rel).startswith(".env"):
        raise HTTPException(status_code=400, detail="Invalid or restricted file path.")
    target = (PROJECT_ROOT / rel).resolve()
    if not str(target).startswith(str(PROJECT_ROOT)) or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    if target.stat().st_size > 200 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 200 KB preview limit.")
    return {"path": rel.replace("\\", "/"), "content": target.read_text(encoding="utf-8", errors="replace")}
