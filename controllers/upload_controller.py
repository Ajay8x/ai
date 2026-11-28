"""
AJAX AI - MVC Controller: Document Upload & RAG Processing
"""

import os
import base64
import binascii
import re
import uuid
import math
from pathlib import Path, PurePosixPath
from typing import Dict, Any, Tuple
from fastapi import APIRouter, Depends, HTTPException
from starlette.concurrency import run_in_threadpool
from models.schemas import UploadRequest, UploadResponse
from ai.rag.store import rag_store
from config.config_loader import config
from core.logger import ajax_logger, error_logger
from controllers.auth_controller import require_authenticated_user

upload_router = APIRouter(prefix="/api", tags=["Document Processing & RAG"])

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "data", "uploads")
if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
    UPLOAD_DIR = os.path.join("/tmp", "ajax_uploads")

try:
    os.makedirs(UPLOAD_DIR, exist_ok=True)
except OSError:
    pass

UPLOAD_ROOT = Path(UPLOAD_DIR).resolve()
ALLOWED_UPLOAD_EXTENSIONS = {
    ".txt", ".md", ".py", ".json", ".csv", ".yaml", ".yml",
    ".html", ".js", ".ts", ".css", ".pdf", ".docx",
    ".png", ".jpg", ".jpeg", ".webp"
}

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def _extract_text_via_gemini_vision(file_bytes: bytes, mime_type: str, filename: str) -> str:
    """Use Gemini multimodal API to extract text/tables from images or scanned PDFs."""
    api_key = (getattr(config.llm, "gemini_api_key", "") or os.getenv("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return ""
    try:
        import requests
        model = getattr(config.llm, "gemini_model", "gemini-3.5-flash-lite") or "gemini-3.5-flash-lite"
        b64_data = base64.b64encode(file_bytes).decode("ascii")
        resp = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            json={
                "contents": [{
                    "role": "user",
                    "parts": [
                        {"text": f"Extract ALL text, numbers, contact details, tables, and structured information accurately from this uploaded file ({filename}). Preserve exact numbers, emails, names, and headings."},
                        {"inlineData": {"mimeType": mime_type, "data": b64_data}},
                    ],
                }],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 4096},
            },
            timeout=35,
        )
        if resp.status_code != 200:
            ajax_logger.warning(f"Gemini Vision OCR status {resp.status_code}: {resp.text[:200]}")
            return ""
        candidates = resp.json().get("candidates") or []
        if not candidates:
            return ""
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    except Exception as e:
        ajax_logger.warning(f"Gemini Vision OCR fallback notice: {e}")
        return ""


def _build_safe_upload_path(filename: str) -> Tuple[Path, str]:
    """Return a randomized path guaranteed to remain inside the upload root."""
    if not filename or "\x00" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    # Normalize both Windows and POSIX separators before taking the basename.
    original_name = PurePosixPath(filename.replace("\\", "/")).name.strip()
    if not original_name or original_name in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    if len(original_name) > 255:
        raise HTTPException(status_code=400, detail="Filename is too long.")

    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_UPLOAD_EXTENSIONS))
        raise HTTPException(status_code=415, detail=f"Unsupported file type. Allowed extensions: {allowed}")

    stem = Path(original_name).stem
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "upload"
    stored_name = f"{uuid.uuid4().hex}_{safe_stem[:80]}{extension}"
    candidate = (UPLOAD_ROOT / stored_name).resolve()

    # Defense in depth: reject any path that escapes the resolved upload root.
    if candidate.parent != UPLOAD_ROOT:
        raise HTTPException(status_code=400, detail="Unsafe upload path.")

    return candidate, original_name

@upload_router.post("/upload", response_model=UploadResponse)
async def upload_document(req: UploadRequest, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Run CPU/disk/network-heavy indexing outside FastAPI's event loop."""
    return await run_in_threadpool(_process_upload_document, req, current_user)


def _process_upload_document(req: UploadRequest, current_user: Dict[str, Any]):
    if not req.content_base64:
        raise HTTPException(status_code=400, detail="No base64 file content provided.")
    try:
        file_path_obj, original_filename = _build_safe_upload_path(req.filename)
        encoded_content = req.content_base64
        if encoded_content.startswith("data:") and "," in encoded_content:
            encoded_content = encoded_content.split(",", 1)[1]
        max_bytes = config.max_upload_size_mb * 1024 * 1024
        max_encoded_length = math.ceil(max_bytes * 4 / 3) + 16
        if len(encoded_content) > max_encoded_length:
            raise HTTPException(status_code=413, detail="Encoded upload exceeds the configured size limit.")
        try:
            file_bytes = base64.b64decode(encoded_content, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(status_code=400, detail="Invalid base64 file content.")
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        if len(file_bytes) > max_bytes:
            actual_mb = len(file_bytes) / (1024 * 1024)
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds maximum upload limit of {config.max_upload_size_mb} MB (Your file is {actual_mb:.2f} MB)."
            )

        extension = file_path_obj.suffix.lower()
        if extension == ".pdf" and not file_bytes.startswith(b"%PDF"):
            raise HTTPException(status_code=415, detail="The uploaded file is not a valid PDF.")
        if extension == ".docx" and not file_bytes.startswith(b"PK"):
            raise HTTPException(status_code=415, detail="The uploaded file is not a valid Office document.")

        file_path = str(file_path_obj)
        with open(file_path_obj, "xb") as f:
            f.write(file_bytes)

        # Cloudinary cloud backup if configured
        cloud_url = None
        if config.cloud_name and config.cloud_api_key and config.cloud_api_secret:
            try:
                import cloudinary
                import cloudinary.uploader
                cloudinary.config(
                    cloud_name=config.cloud_name,
                    api_key=config.cloud_api_key,
                    api_secret=config.cloud_api_secret
                )
                upload_res = cloudinary.uploader.upload(
                    file_path,
                    resource_type="auto",
                    folder=f"ajax_ai_uploads/{current_user['id']}",
                    use_filename=False,
                    unique_filename=True
                )
                cloud_url = upload_res.get("secure_url")
                ajax_logger.info(f"File uploaded to Cloudinary: {cloud_url}")
            except Exception as ce:
                ajax_logger.warning(f"Cloudinary upload skipped or failed: {ce}")
        
        # Index document into the user-owned RAG scope (with Gemini Vision OCR for images / scanned PDFs).
        if extension in IMAGE_EXTENSIONS:
            mime_map = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
            ocr_text = _extract_text_via_gemini_vision(file_bytes, mime_map.get(extension, "image/png"), original_filename)
            if ocr_text:
                rag_store.index_text(ocr_text, source_key=file_path, display_name=original_filename, user_id=current_user["id"])
        else:
            rag_store.index_file(file_path, user_id=current_user["id"], display_name=original_filename)
            chunks_count = sum(
                1 for d in rag_store.documents
                if d.get("source") == file_path and d.get("user_id") == current_user["id"]
            )
            if chunks_count == 0 and extension == ".pdf":
                ocr_text = _extract_text_via_gemini_vision(file_bytes, "application/pdf", original_filename)
                if ocr_text:
                    rag_store.index_text(ocr_text, source_key=file_path, display_name=original_filename, user_id=current_user["id"])

        chunks_count = sum(
            1 for d in rag_store.documents
            if d.get("source") == file_path and d.get("user_id") == current_user["id"]
        )
        
        ajax_logger.info(f"Uploaded and indexed '{original_filename}' with {chunks_count} chunks.")
        msg = f"Document '{original_filename}' indexed successfully."
        if cloud_url:
            msg += f" Stored in Cloudinary ({cloud_url})."
        return {
            "success": True,
            "filename": original_filename,
            "chunks": chunks_count,
            "message": msg
        }
    except HTTPException:
        raise
    except Exception as e:
        error_logger.error(f"Failed to process file upload: {e}")
        raise HTTPException(status_code=500, detail="File processing failed. Please try again.")
    finally:
        try:
            if 'file_path_obj' in locals() and file_path_obj.exists():
                file_path_obj.unlink()
        except OSError as cleanup_error:
            ajax_logger.warning(f"Upload cleanup notice: {cleanup_error}")


@upload_router.get("/documents")
async def list_my_documents(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Return ONLY the authenticated user's uploaded RAG documents."""
    return {"documents": rag_store.list_user_documents(current_user["id"])}


@upload_router.delete("/documents")
async def delete_my_document(source: str, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Delete ONLY a document owned by the current authenticated user."""
    target = (source or "").strip()
    if not target:
        raise HTTPException(status_code=400, detail="Document source is required.")
    removed = rag_store.remove_source(target, user_id=current_user["id"])
    if removed <= 0:
        raise HTTPException(status_code=404, detail="Document not found in your account.")
    ajax_logger.info(f"User {current_user['id']} deleted RAG document '{target}' ({removed} chunks).")
    return {"success": True, "removed_chunks": removed, "message": "Document deleted successfully."}
