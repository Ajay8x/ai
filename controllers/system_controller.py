"""
AJAX AI - MVC Controller: System Diagnostics, Health Checks, Settings & Neural Telemetry
"""

import os
from typing import Dict, Any, Optional
from fastapi import APIRouter, Body, Depends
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
LOCAL_LLM_PROVIDER_PATTERN = r"^(gemini|ajax_local)$"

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
            "brain_status": brain_status
        },
        "neural": neural_diag,
        "voice": {
            "enabled": config.voice.enabled,
            "rate": config.voice.rate,
            "volume": config.voice.volume,
            "wake_word": config.voice.wake_word
        }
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
    # Persist
    config.save_to_file()

    if reload_neural:
        intent_classifier.reload_neural_backend()
    
    # Reload brain with updated settings
    llm_brain.reload()

    ajax_logger.info(f"Updated settings: {', '.join(updated)}")
    return {"success": True, "updated": updated, "active_provider": config.llm.provider, "active_model": config.llm.model}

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
