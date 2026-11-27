"""Persistent storage for user-approved assistant answers."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from config.config_loader import BASE_DIR


FEEDBACK_FILE = Path(BASE_DIR) / "data" / "liked_answers.jsonl"
_FEEDBACK_LOCK = threading.Lock()


def save_liked_answer(
    query: str,
    response: str,
    conversation_id: str = "",
    user_id: str = "",
    intent: str = "",
) -> Dict[str, Any]:
    """Append one liked Q&A without modifying the active model immediately."""
    record = {
        "id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_id": user_id,
        "conversation_id": conversation_id,
        "query": query.strip(),
        "response": response.strip(),
        "intent": intent,
        "feedback": "like",
    }
    FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    with _FEEDBACK_LOCK:
        with FEEDBACK_FILE.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
