"""
AJAX AI - MVC Controller: System Diagnostics, Health Checks, Settings & Neural Telemetry
"""

import os
from typing import Dict, Any, Optional
from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from system.monitor import system_monitor
from core.diagnostics import diagnostics
from core.logger import LOGS_DIR, ajax_logger
from config.config_loader import config
from ai.neural.intent_classifier import intent_classifier
from ai.llm.factory import llm_brain
from training.auto_retrainer import auto_training_manager
from controllers.auth_controller import require_authenticated_user, require_admin

system_router = APIRouter(prefix="/api", tags=["System, Settings & Neural Diagnostics"])
LOCAL_LLM_PROVIDER_PATTERN = r"^(gemini|freellmapi|anthropic|ajax_local)$"


def _persist_env_setting(key: str, value: str) -> None:
    """Safely update or append a key in the local .env file without touching settings.json."""
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    try:
        lines: list[str] = []
        found = False
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
        new_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped and stripped.split("=", 1)[0].strip() == key:
                new_lines.append(f"{key}={value}")
                found = True
            else:
                new_lines.append(line)
        if not found:
            new_lines.append(f"{key}={value}")
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(new_lines) + "\n")
    except Exception as exc:
        ajax_logger.warning(f"Could not persist {key} to .env: {exc}")


class SettingsUpdateRequest(BaseModel):
    llm_provider: Optional[str] = Field(default=None, min_length=1, max_length=32, pattern=LOCAL_LLM_PROVIDER_PATTERN)
    llm_model: Optional[str] = Field(default=None, min_length=1, max_length=128)
    llm_model_path: Optional[str] = Field(default=None, min_length=1, max_length=512)
    llm_temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    llm_max_tokens: Optional[int] = Field(default=None, ge=1, le=32768)
    neural_backend: Optional[str] = Field(default=None, min_length=1, max_length=16, pattern=r"^(auto|pytorch|onnx)$")
    onnx_model_path: Optional[str] = Field(default=None, min_length=1, max_length=512)
    default_language: Optional[str] = None
    thinking_mode: Optional[bool] = None
    freellmapi_base_url: Optional[str] = Field(default=None, max_length=256)
    freellmapi_api_key: Optional[str] = Field(default=None, max_length=512)
    freellmapi_model: Optional[str] = Field(default=None, max_length=256)
    demo_auto_create: Optional[bool] = None
    demo_auto_delete: Optional[bool] = None
    demo_auto_delete_minutes: Optional[int] = Field(default=None, ge=1, le=10080)

class NeuralPredictRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=10000)

@system_router.get("/status")
async def get_system_status(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    return system_monitor.get_full_diagnostics()

@system_router.get("/diagnostics")
async def get_system_diagnostics(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    return diagnostics.run_health_check()

@system_router.get("/logs")
async def get_recent_logs(admin: Dict[str, Any] = Depends(require_admin)):
    log_file = os.path.join(LOGS_DIR, "ajax.log")
    lines = []
    if os.path.exists(log_file):
        try:
            with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                lines = [line.strip() for line in f.readlines()[-30:] if line.strip()]
        except Exception:
            pass
    return {"logs": lines}

# ----------------- SETTINGS & LLM CONFIGURATION ----------------- #
@system_router.get("/settings")
def get_settings(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Retrieve safe, non-secret settings for the authenticated settings page."""
    from database.crud import cleanup_expired_demo_users, count_demo_users

    if config.demo_auto_delete:
        try:
            cleanup_expired_demo_users(max_age_minutes=config.demo_auto_delete_minutes)
        except Exception:
            pass

    neural_diag = intent_classifier.get_diagnostics()
    brain_status = llm_brain.get_status()

    return {
        "llm": {
            "provider": config.llm.provider,
            "model": config.llm.model,
            "local_model_path": config.llm.local_model_path,
            "temperature": config.llm.temperature,
            "max_tokens": config.llm.max_tokens,
            "thinking_mode": config.llm.thinking_mode,
            "freellmapi_base_url": config.llm.freellmapi_base_url,
            "freellmapi_model": config.llm.freellmapi_model,
            "freellmapi_configured": bool(config.llm.freellmapi_api_key),
            "brain_status": brain_status
        },
        "neural": neural_diag,
        "voice": {
            "enabled": config.voice.enabled,
            "rate": config.voice.rate,
            "volume": config.voice.volume,
            "wake_word": config.voice.wake_word
        },
        "demo": {
            "auto_create": bool(config.demo_auto_create),
            "auto_delete": bool(config.demo_auto_delete),
            "auto_delete_minutes": int(config.demo_auto_delete_minutes),
            "active_demo_count": count_demo_users(),
        },
    }

@system_router.post("/settings")
async def update_settings(req: SettingsUpdateRequest, admin: Dict[str, Any] = Depends(require_admin)):
    """Update runtime LLM and assistant configuration."""
    updated = []
    if req.llm_provider is not None:
        config.llm.provider = req.llm_provider
        updated.append(f"provider={req.llm_provider}")
    if req.llm_model is not None:
        config.llm.model = req.llm_model
        updated.append(f"model={req.llm_model}")
    if req.llm_model_path is not None:
        config.llm.local_model_path = req.llm_model_path.strip()
        updated.append("local_model_path=updated")
    if req.llm_temperature is not None:
        config.llm.temperature = float(req.llm_temperature)
        updated.append(f"temperature={req.llm_temperature}")
    if req.llm_max_tokens is not None:
        config.llm.max_tokens = int(req.llm_max_tokens)
        updated.append(f"max_tokens={req.llm_max_tokens}")
    reload_neural = False
    if req.neural_backend is not None:
        config.neural.backend = req.neural_backend.strip().lower()
        updated.append(f"neural_backend={config.neural.backend}")
        reload_neural = True
    if req.onnx_model_path is not None:
        config.neural.onnx_model_path = req.onnx_model_path.strip()
        updated.append("onnx_model_path=updated")
        reload_neural = True
    if req.thinking_mode is not None:
        config.llm.thinking_mode = bool(req.thinking_mode)
        updated.append(f"thinking_mode={config.llm.thinking_mode}")
    if req.freellmapi_base_url is not None and req.freellmapi_base_url.strip():
        clean_url = req.freellmapi_base_url.strip().rstrip("/")
        config.llm.freellmapi_base_url = clean_url
        _persist_env_setting("FREELLMAPI_BASE_URL", clean_url)
        updated.append("freellmapi_base_url=updated")
    if req.freellmapi_api_key is not None and req.freellmapi_api_key.strip():
        clean_key = req.freellmapi_api_key.strip()
        config.llm.freellmapi_api_key = clean_key
        _persist_env_setting("FREELLMAPI_API_KEY", clean_key)
        updated.append("freellmapi_api_key=updated")
    if req.freellmapi_model is not None and req.freellmapi_model.strip():
        clean_fmodel = req.freellmapi_model.strip()
        config.llm.freellmapi_model = clean_fmodel
        _persist_env_setting("FREELLMAPI_MODEL", clean_fmodel)
        if config.llm.provider == "freellmapi":
            config.llm.model = clean_fmodel
        updated.append(f"freellmapi_model={clean_fmodel}")
    elif config.llm.provider == "freellmapi" and req.llm_model is not None and req.llm_model.strip():
        clean_fmodel = req.llm_model.strip()
        config.llm.freellmapi_model = clean_fmodel
        _persist_env_setting("FREELLMAPI_MODEL", clean_fmodel)
        updated.append(f"freellmapi_model={clean_fmodel}")
    if req.demo_auto_create is not None:
        config.demo_auto_create = bool(req.demo_auto_create)
        updated.append(f"demo_auto_create={config.demo_auto_create}")
    if req.demo_auto_delete is not None:
        config.demo_auto_delete = bool(req.demo_auto_delete)
        updated.append(f"demo_auto_delete={config.demo_auto_delete}")
    if req.demo_auto_delete_minutes is not None:
        config.demo_auto_delete_minutes = max(1, int(req.demo_auto_delete_minutes))
        updated.append(f"demo_auto_delete_minutes={config.demo_auto_delete_minutes}")
    # Persist
    config.save_to_file()

    if config.demo_auto_delete:
        try:
            from database.crud import cleanup_expired_demo_users
            cleanup_expired_demo_users(max_age_minutes=config.demo_auto_delete_minutes)
        except Exception:
            pass

    if reload_neural:
        intent_classifier.reload_neural_backend()
    
    # Reload brain with updated settings
    llm_brain.reload()

    ajax_logger.info(f"Updated settings: {', '.join(updated)}")
    return {"success": True, "updated": updated, "active_provider": config.llm.provider, "active_model": config.llm.model}


@system_router.get("/freellmapi/models")
def list_freellmapi_models(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Fetch live model IDs from the configured FreeLLMAPI proxy so users can pick any model."""
    import requests
    base_url = (config.llm.freellmapi_base_url or "http://localhost:3001/v1").rstrip("/")
    api_key = config.llm.freellmapi_api_key or ""
    if not api_key:
        return {"models": ["auto"], "live": False, "detail": "Set FreeLLMAPI API Key first to load live models."}
    try:
        resp = requests.get(f"{base_url}/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=5)
        if resp.status_code != 200:
            return {"models": ["auto"], "live": False, "detail": f"HTTP {resp.status_code}"}
        data = resp.json()
        ids = ["auto"] + sorted({str(m.get("id")) for m in data.get("data", []) if m.get("id")})
        return {"models": ids, "live": True, "count": len(ids)}
    except Exception as exc:
        return {"models": ["auto"], "live": False, "detail": str(exc)}


@system_router.post("/admin/demo-cleanup")
async def admin_demo_cleanup(payload: Dict[str, Any] = None, admin: Dict[str, Any] = Depends(require_admin)):
    """Delete expired or all auto-created demo accounts and their sandbox data (Admin only)."""
    from database.crud import cleanup_expired_demo_users, count_demo_users

    mode = str((payload or {}).get("mode", "expired")).strip().lower()
    delete_all = mode == "all"
    deleted = cleanup_expired_demo_users(
        max_age_minutes=config.demo_auto_delete_minutes,
        delete_all=delete_all,
    )
    remaining = count_demo_users()
    ajax_logger.info(f"Admin {admin['id']} ran demo cleanup (mode={mode}): deleted={deleted}, remaining={remaining}")
    return {"success": True, "deleted": deleted, "remaining_demo_count": remaining}


@system_router.get("/generated-docs/{filename}")
async def download_generated_document(filename: str, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Download a document generated by DocumentCreator (path-traversal safe, Vercel-compatible)."""
    import base64
    import tempfile
    from pathlib import Path
    from fastapi.responses import FileResponse, Response

    safe_name = Path(filename).name
    if not safe_name or safe_name != filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    candidate_dirs = [
        Path(tempfile.gettempdir()) / "ajax_generated_docs",
        Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) / "data" / "generated_docs",
    ]
    for docs_dir in candidate_dirs:
        target = (docs_dir / safe_name).resolve()
        if str(target).startswith(str(docs_dir.resolve())) and target.is_file():
            return FileResponse(path=str(target), filename=safe_name, media_type="application/octet-stream")

    try:
        from database.db import is_mongo_active, get_mongo_db
        if is_mongo_active():
            doc = get_mongo_db().generated_docs.find_one({"filename": safe_name}, {"_id": 0, "content_b64": 1})
            if doc and doc.get("content_b64"):
                raw = base64.b64decode(doc["content_b64"])
                return Response(
                    content=raw,
                    media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
                )
    except Exception:
        pass

    raise HTTPException(status_code=404, detail="Generated document not found.")


@system_router.post("/code/run")
async def run_python_code_endpoint(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Run Python code either in strict SandboxPython mode (sandbox=True) or unrestricted local mode (sandbox=False)."""
    import subprocess
    import sys
    import time

    code = str((payload or {}).get("code") or "")
    use_sandbox = bool((payload or {}).get("sandbox", False))
    stdin_data = str((payload or {}).get("stdin") or "\n\n\n\n\n")
    if not code.strip():
        raise HTTPException(status_code=400, detail="Code is required.")

    if use_sandbox:
        from tools.registry import registry
        res = registry.execute_tool("run_sandboxed_python", parameters={"code": code}, user_id=current_user.get("id"))
        return {
            "status": "passed" if res.success else "failed",
            "stdout": res.output or "",
            "error": res.error or "",
            "sandbox": True,
        }

    start = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            input=stdin_data,
            capture_output=True,
            text=True,
            timeout=10,
        )
        duration_ms = round((time.time() - start) * 1000, 1)
        return {
            "status": "passed" if proc.returncode == 0 else "failed",
            "stdout": (proc.stdout or "").strip(),
            "stderr": (proc.stderr or "").strip(),
            "duration_ms": duration_ms,
            "sandbox": False,
        }
    except subprocess.TimeoutExpired:
        return {"status": "failed", "stdout": "", "error": "Execution timed out (10s limit).", "sandbox": False}
    except Exception as exc:
        return {"status": "failed", "stdout": "", "error": str(exc), "sandbox": False}

# ----------------- NEURAL LIVE PLAYGROUND & PREDICTION ----------------- #
@system_router.post("/neural/predict")
async def predict_neural_intent(req: NeuralPredictRequest, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Real-time neural intent classifier testing endpoint."""
    if not req.query.strip():
        return JSONResponse(status_code=400, content={"error": "Empty query provided"})
    
    result = intent_classifier.predict(req.query)
    diagnostics = intent_classifier.get_diagnostics()
    
    return {
        "query": req.query,
        "prediction": result,
        "engine_diagnostics": {
            "compute_device": diagnostics.get("compute_device"),
            "pytorch_available": diagnostics.get("pytorch_available"),
            "neural_loaded": diagnostics.get("neural_loaded"),
            "vocab_size": diagnostics.get("vocab_size"),
            "num_classes": diagnostics.get("num_classes")
        }
    }

@system_router.get("/brain/diagnostics")
async def get_brain_diagnostics(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Consolidated telemetry for AI Brain & Neural subsystem."""
    return {
        "neural": intent_classifier.get_diagnostics(),
        "llm": llm_brain.get_status()
    }

@system_router.post("/training/retrain")
async def trigger_continuous_training(admin: Dict[str, Any] = Depends(require_admin)):
    """Triggers continuous model training: ingests approved chat samples from MongoDB Atlas and retrains PyTorch neural model."""
    from starlette.concurrency import run_in_threadpool

    result = await run_in_threadpool(auto_training_manager.retrain_now)
    if not result.get("success"):
        return JSONResponse(status_code=409, content=result)
    return {
        "success": True,
        "message": "Neural intent retraining completed! models/ajax_neural_intent.pt updated."
    }


@system_router.get("/system/connectivity")
async def get_system_connectivity(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Detect internet connectivity, local Ollama availability, and active online/offline mode."""
    import socket
    import urllib.request

    online = False
    if os.environ.get("VERCEL"):
        online = True
    else:
        try:
            with socket.create_connection(("1.1.1.1", 53), timeout=1.5):
                online = True
        except Exception:
            online = False

    ollama_models = []
    if not os.environ.get("VERCEL"):
        try:
            with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.2) as r:
                data = json.loads(r.read().decode("utf-8", "ignore"))
                ollama_models = [m.get("name") for m in (data.get("models") or []) if m.get("name")]
        except Exception:
            ollama_models = []

    recommended_mode = "online" if online else ("ollama" if ollama_models else "ajax_local")
    return {
        "online": online,
        "ollama_available": len(ollama_models) > 0,
        "ollama_models": ollama_models[:20],
        "recommended_mode": recommended_mode,
        "active_provider": config.llm.provider,
        "onnx_ready": bool(intent_classifier.get_diagnostics().get("neural_loaded")),
    }


@system_router.get("/system/alerts")
async def get_proactive_alerts(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Return proactive calendar reminders and CPU/RAM/Disk health alerts."""
    from datetime import datetime
    alerts = []

    try:
        from plugins.briefing_calendar.briefing_calendar_plugin import _load_events
        today = datetime.now().strftime("%Y-%m-%d")
        for ev in _load_events():
            dt = str(ev.get("date") or "")
            if dt.startswith(today):
                alerts.append({
                    "type": "reminder",
                    "severity": "info",
                    "title": f"Reminder: {ev.get('title', 'Event')}",
                    "detail": f"Scheduled at {dt}",
                })
    except Exception:
        pass

    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0.1)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage(os.path.abspath(os.sep)).percent
        if cpu >= 90:
            alerts.append({"type": "system", "severity": "warning", "title": "High CPU Usage", "detail": f"CPU at {cpu:.0f}%"})
        if ram >= 90:
            alerts.append({"type": "system", "severity": "warning", "title": "High RAM Usage", "detail": f"RAM at {ram:.0f}%"})
        if disk >= 92:
            alerts.append({"type": "system", "severity": "warning", "title": "Low Disk Space", "detail": f"Disk at {disk:.0f}%"})
    except Exception:
        pass

    return {"alerts": alerts, "count": len(alerts)}
