"""
AJAX AI - Context Manager
Assembles dynamic context from conversation history, persistent memories, cross-session MongoDB records, and RAG knowledge.
"""

from typing import List, Dict, Any, Optional
from database.crud import get_conversation_messages, search_memories, get_cross_session_context
from database.db import SYSTEM_SCOPE
from core.prompts import format_system_prompt
from ai.rag.store import rag_store

class ContextManager:
    def __init__(self, max_history_turns: int = 10):
        self.max_history_turns = max_history_turns
        self.last_rag_sources: List[Dict[str, str]] = []

    def build_context(
        self,
        conversation_id: str,
        current_query: str,
        rag_context: str = "",
        language: str = "en",
        intent_context: str = "",
        user_id: Optional[str] = None,
        active_document: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        # 1. Fetch cross-session knowledge & memories from MongoDB Atlas
        cross_session_ctx = get_cross_session_context(
            query=current_query,
            user_id=user_id,
            current_conversation_id=conversation_id,
            limit=5
        )

        # 2. Retrieve relevant system and user-owned document chunks before
        # building the model context. The ownership scope is critical: a
        # logged-in user may see shared system documents and their own uploads,
        # but never another user's private RAG chunks.
        rag_owner_access = False
        self.last_rag_sources = []
        if not rag_context:
            try:
                query_kwargs = {
                    "top_k": 4,
                    "user_id": user_id or SYSTEM_SCOPE,
                }
                if active_document:
                    query_kwargs["active_source"] = active_document
                rag_results = rag_store.query(
                    current_query,
                    **query_kwargs,
                )
                if rag_results:
                    rag_owner_access = any(bool(r.get("is_owner")) for r in rag_results)
                    is_explicit_doc = bool(active_document) or any(
                        t in current_query.lower()
                        for t in (".pdf", ".docx", ".txt", "pdf", "resume", "document", "file", "upload", "email", "phone", "number", "contact")
                    )
                    seen_citations = set()
                    relevant_results = []
                    has_explicit_selection = bool(active_document and active_document != "__none__")
                    for r in rag_results:
                        has_score = r.get("score") is not None
                        score = float(r.get("score") or 0.0)
                        is_owner_doc = bool(r.get("is_owner"))
                        if has_score and not has_explicit_selection:
                            if not is_owner_doc and score < 0.25:
                                continue
                            if is_owner_doc and not is_explicit_doc and score < 0.12:
                                continue
                        relevant_results.append(r)
                        # Only surface genuine document citations in UI badges
                        if has_score and not is_explicit_doc and not (is_owner_doc and score >= 0.65) and score < 0.85:
                            continue
                        if has_score and not is_owner_doc and score < 0.65 and not has_explicit_selection:
                            continue
                        cit = r.get("citation") or r.get("file_name") or "Uploaded document"
                        if cit not in seen_citations:
                            seen_citations.add(cit)
                            self.last_rag_sources.append({
                                "file_name": r.get("file_name") or cit,
                                "citation": cit,
                            })
                    formatted_chunks = []
                    for index, result in enumerate(relevant_results, 1):
                        citation = result.get("citation") or result.get("file_name") or "Uploaded document"
                        formatted_chunks.append(
                            f"[{index}] {citation}\n{result.get('chunk', '').strip()}"
                        )
                    rag_context = "\n\n---\n\n".join(formatted_chunks)
            except Exception:
                # RAG is an enrichment layer; a retrieval outage must not
                # prevent the normal chat experience from responding.
                rag_context = ""

        # 3. Build system prompt with language mode, neural intent, memory,
        # and the grounded document context assembled above.
        system_prompt = format_system_prompt(
            memories_context="",
            past_sessions_context=cross_session_ctx,
            rag_context=rag_context,
            language=language,
            intent_context=intent_context,
            rag_owner_access=rag_owner_access,
        )
        
        messages = [{"role": "system", "content": system_prompt}]

        # 4. Retrieve recent conversation history for current session
        history = get_conversation_messages(conversation_id, limit=self.max_history_turns, user_id=user_id)
        for msg in history:
            messages.append({
                "role": msg["role"],
                "content": msg["content"]
            })

        # 4. Append current user query if not already present
        if not history or history[-1]["content"] != current_query or history[-1]["role"] != "user":
            messages.append({
                "role": "user",
                "content": current_query
            })

        return messages

context_manager = ContextManager()
