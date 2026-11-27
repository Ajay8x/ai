"""Authenticated endpoint for the bounded in-browser Python code runner."""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from starlette.concurrency import run_in_threadpool

from controllers.auth_controller import require_authenticated_user
from core.code_runner import run_python_code
from models.schemas import CodeRunRequest

code_router = APIRouter(prefix="/api/code", tags=["Code Runner"])


@code_router.post("/run")
async def run_code(req: CodeRunRequest, _current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    return await run_in_threadpool(run_python_code, req.code, req.timeout_seconds)
