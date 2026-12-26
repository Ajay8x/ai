"""
AJAX AI - MVC Controller: Chat & Conversation Endpoints
"""

from typing import Dict, Any
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool
from models.schemas import ChatRequest, ChatResponse
from core.router import router
from controllers.auth_controller import require_authenticated_user
from database.crud import (
    create_conversation,
    get_conversation,
    list_conversations,
    update_conversation,
    get_conversation_messages,
    delete_conversation
)

chat_router = APIRouter(prefix="/api", tags=["Chat & Intelligence"])

@chat_router.post("/chat", response_model=ChatResponse)
async def process_chat_message(req: ChatRequest, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    user_id = current_user["id"]
    conv_id = req.conversation_id
    if not conv_id:
        conv_id = create_conversation("API Chat", user_id=user_id)
    elif not get_conversation(conv_id, user_id=user_id):
        create_conversation("API Chat", user_id=user_id, conversation_id=conv_id)

    result = await run_in_threadpool(
        router.process_query,
        req.query,
        conv_id,
        modality=req.modality or "api",
        web_search=bool(req.web_search),
        language=req.language or "en",
        user_id=user_id,
        active_document=req.active_document,
        referenced_id=req.referenced_id,
        referenced_content=req.referenced_content,
    )
    return JSONResponse(content=result, status_code=200)

@chat_router.post("/chat/stream")
async def process_chat_message_stream(req: ChatRequest, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Server-Sent Events (SSE) real-time token streaming endpoint."""
    user_id = current_user["id"]
    conv_id = req.conversation_id
    if not conv_id:
        conv_id = create_conversation("Web Chat", user_id=user_id)
    elif not get_conversation(conv_id, user_id=user_id):
        create_conversation("Web Chat", user_id=user_id, conversation_id=conv_id)

    return StreamingResponse(
        router.process_query_stream(
            req.query,
            conv_id,
            modality=req.modality or "web_stream",
            web_search=bool(req.web_search),
            language=req.language or "en",
            user_id=user_id,
            active_document=req.active_document,
            referenced_id=req.referenced_id,
            referenced_content=req.referenced_content,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )

@chat_router.get("/conversations")
async def get_all_conversations(current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Retrieve recent chat sessions for sidebar history."""
    convs = list_conversations(limit=40, user_id=current_user["id"])
    return {"conversations": convs}

@chat_router.get("/conversations/{conv_id}")
async def get_conversation_history(conv_id: str, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Retrieve full message history for a specific conversation session."""
    if not get_conversation(conv_id, user_id=current_user["id"]):
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = get_conversation_messages(conv_id, limit=100, user_id=current_user["id"])
    return {"conversation_id": conv_id, "messages": messages}

@chat_router.delete("/conversations/{conv_id}")
async def remove_conversation(conv_id: str, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Delete a conversation session and all its messages."""
    success = delete_conversation(conv_id, user_id=current_user["id"])
    return {"success": success, "conversation_id": conv_id}


@chat_router.patch("/conversations/{conv_id}")
async def patch_conversation(conv_id: str, payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Rename or pin/unpin a conversation session."""
    from fastapi import HTTPException
    title = payload.get("title") if isinstance(payload, dict) else None
    is_pinned = payload.get("is_pinned") if isinstance(payload, dict) else None
    ok = update_conversation(conv_id, title=title, is_pinned=is_pinned, user_id=current_user["id"])
    if not ok:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"success": True, "conversation_id": conv_id}


@chat_router.post("/conversations/{conv_id}/export-pdf")
async def export_conversation_pdf(conv_id: str, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Export an entire chat conversation as a styled PDF document."""
    from fastapi import HTTPException
    from plugins.doc_creator.doc_creator_plugin import CreateDocumentTool

    conv = get_conversation(conv_id, user_id=current_user["id"])
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = get_conversation_messages(conv_id, limit=200, user_id=current_user["id"])
    if not messages:
        raise HTTPException(status_code=400, detail="Conversation has no messages to export.")

    title = (conv.get("title") or f"AJAX Chat {conv_id[:12]}").strip()
    sections = []
    for m in messages:
        role_label = "You" if m.get("role") == "user" else "AJAX AI"
        content = str(m.get("content") or "").strip()
        if content:
            sections.append(f"## {role_label}\n{content}")
    body = "\n\n---\n\n".join(sections)

    res = CreateDocumentTool().execute("pdf", title, body)
    if not res.success:
        raise HTTPException(status_code=500, detail=res.error or "PDF export failed.")
    return {
        "success": True,
        "filename": res.metadata.get("filename"),
        "download_url": res.metadata.get("download_url"),
    }


@chat_router.post("/conversations/{conv_id}/export-docx")
async def export_conversation_docx(conv_id: str, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    """Export an entire chat conversation as a Word (.docx) document."""
    from fastapi import HTTPException
    from plugins.doc_creator.doc_creator_plugin import CreateDocumentTool

    conv = get_conversation(conv_id, user_id=current_user["id"])
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = get_conversation_messages(conv_id, limit=200, user_id=current_user["id"])
    if not messages:
        raise HTTPException(status_code=400, detail="Conversation has no messages to export.")

    title = (conv.get("title") or f"AJAX Chat {conv_id[:12]}").strip()
    sections = []
    for m in messages:
        role_label = "You" if m.get("role") == "user" else "AJAX AI"
        content = str(m.get("content") or "").strip()
        if content:
            sections.append(f"{role_label}:\n{content}")
    body = "\n\n---\n\n".join(sections)

    res = CreateDocumentTool().execute("docx", title, body)
    if not res.success:
        raise HTTPException(status_code=500, detail=res.error or "DOCX export failed.")
    return {
        "success": True,
        "filename": res.metadata.get("filename"),
        "download_url": res.metadata.get("download_url"),
    }

