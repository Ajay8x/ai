"""Standalone local code-runner service for AJAX AI.

Runs separately from the main AJAX server so runner failures cannot affect the
chat/RAG service. Bind only to localhost when started by the launcher.
"""

from __future__ import annotations

import argparse

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from core.code_runner import run_python_code
from models.schemas import CodeRunRequest
from config.config_loader import config


app = FastAPI(title="AJAX Local Code Runner", version="1.0.0")
main_origins = {
    f"http://{config.host}:{config.port}",
    f"http://localhost:{config.port}",
    f"http://127.0.0.1:{config.port}",
}
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(main_origins),
    allow_credentials=False,
    allow_methods=["POST", "GET", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "ajax-code-runner"}


@app.post("/run")
async def run_code(req: CodeRunRequest):
    return await run_in_threadpool(run_python_code, req.code, req.timeout_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(description="AJAX AI standalone local code runner")
    parser.add_argument("--host", default=config.code_runner_host)
    parser.add_argument("--port", type=int, default=config.code_runner_port)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
