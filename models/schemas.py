"""
AJAX AI - MVC Model: Request/Response Schemas & Data Transfer Objects
"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=10000, description="User query or instruction")
    conversation_id: Optional[str] = Field(None, max_length=128, description="Active conversation session ID")
    modality: Optional[str] = Field("api", max_length=32, description="Interaction modality: api, text, voice")
    web_search: Optional[bool] = Field(False, description="Whether to force live web search")
    language: Optional[str] = Field("en", pattern="^(en|hi)$", description="Preferred response language: 'en' or 'hi'")
    active_document: Optional[str] = Field(None, max_length=512, description="Optional user-selected RAG document source/name")
    referenced_id: Optional[str] = Field(None, max_length=128, description="Optional referenced message/reply ID")
    referenced_content: Optional[str] = Field(None, max_length=25000, description="Optional referenced message/reply content")

class ChatResponse(BaseModel):
    response: str
    intent: str
    confidence: float
    tool_called: Optional[Any] = None
    tool_result: Optional[Any] = None
    needs_confirmation: Optional[bool] = False

class CodeRunRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=30000)
    language: str = Field("python", pattern="^(python|py)$")
    timeout_seconds: int = Field(10, ge=1, le=15)

class AnswerFeedbackRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=10000)
    response: str = Field(..., min_length=1, max_length=30000)
    conversation_id: Optional[str] = Field("", max_length=128)
    feedback: str = Field("like", pattern="^like$")

class UploadRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255, description="Name of the file being uploaded")
    # 15 MB default binary limit plus base64 overhead. The controller applies
    # the final environment-specific MAX_UPLOAD_SIZE_MB check after decoding.
    content_base64: str = Field(..., max_length=21_000_000, description="Base64 encoded file payload")

class UploadResponse(BaseModel):
    success: bool
    filename: str
    chunks: int
    message: str

class MemoryRequest(BaseModel):
    key: str = Field(..., min_length=1, max_length=200)
    value: str = Field(..., min_length=1, max_length=5000)
    category: Optional[str] = Field("general", max_length=64)

class ToolExecRequest(BaseModel):
    tool_name: str = Field(..., min_length=1, max_length=128, pattern="^[A-Za-z0-9_.-]+$")
    parameters: Optional[Dict[str, Any]] = None
    confirmed: Optional[bool] = False
