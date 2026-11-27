"""Authenticated feedback endpoints for answer quality signals."""

from typing import Any, Dict

from fastapi import APIRouter, Depends

from ai.neural.intent_classifier import intent_classifier
from controllers.auth_controller import require_authenticated_user
from core.feedback_store import save_liked_answer
from database.crud import add_training_example
from models.schemas import AnswerFeedbackRequest


feedback_router = APIRouter(prefix="/api/chat", tags=["Chat Feedback"])


@feedback_router.post("/feedback")
async def save_answer_feedback(req: AnswerFeedbackRequest, current_user: Dict[str, Any] = Depends(require_authenticated_user)):
    prediction = intent_classifier.predict(req.query)
    intent = prediction.get("intent", "GENERAL_CHAT")
    confidence = max(float(prediction.get("confidence", 0.0) or 0.0), 0.95)
    record = save_liked_answer(
        query=req.query,
        response=req.response,
        conversation_id=req.conversation_id or "",
        user_id=current_user["id"],
        intent=intent,
    )
    training_id = add_training_example(
        raw_text=req.query,
        intent=intent,
        entities={"feedback": "like", "feedback_id": record["id"]},
        confidence=confidence,
        source="liked_answer",
        user_id=current_user["id"],
    )
    return {
        "success": True,
        "feedback_id": record["id"],
        "training_example_id": training_id,
        "intent": intent,
        "message": "Liked answer saved for approved training feedback.",
    }
