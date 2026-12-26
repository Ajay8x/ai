import os
import json
import datetime
from typing import Dict, Any, Optional, Tuple
from ai.neural.intent_classifier import intent_classifier
from ai.llm.factory import llm_brain
from tools.registry import registry
from core.context import context_manager
from core.logger import ajax_logger
from database.crud import add_message, add_training_example
from database.db import is_mongo_active, get_mongo_db

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
QA_LOG_JSONL = os.path.join(DATA_DIR, "qa_history.jsonl")
QA_LOG_TXT = os.path.join(DATA_DIR, "saved_qa.txt")

def auto_extract_and_save_facts(query: str, user_id: Optional[str] = None):
    """Detects personal details, preferences, and facts and saves them to MongoDB Atlas memories automatically."""
    q_clean = query.strip()
    import re
    from database.crud import save_memory

    # 1. Names: e.g. 'mera naam Ajay Singh hai', 'my name is Ajay', 'call me Ajay'
    name_match = re.search(r'(?:mera naam|my name is|call me|i am)\s+([A-Za-z\u0900-\u097F\s]{2,30})', q_clean, re.IGNORECASE)
    if name_match:
        val = name_match.group(1).strip()
        val = re.sub(r'\s+(hai|hoon|hu|here|speaking)$', '', val, flags=re.IGNORECASE).title()
        if len(val) >= 2 and val.lower() not in ('a', 'an', 'the', 'fine', 'good'):
            save_memory('user_name', val, category='user_profile', source='auto_extract', user_id=user_id)

    # 2. Profession / Role: e.g. 'main developer hoon', 'i work as a software engineer'
    prof_match = re.search(r'(?:i am an?|main|i work as a?|my profession is)\s+([A-Za-z\s]+?)\s+(?:hoon|hu|developer|engineer|coder|designer|student)', q_clean, re.IGNORECASE)
    if prof_match:
        val = (prof_match.group(1).strip() + ' developer').title()
        save_memory('profession', val, category='user_profile', source='auto_extract', user_id=user_id)

    # 3. Remember notes: e.g. 'remember that meeting is at 5pm', 'yaad rakhna ki kal exam hai'
    rem_match = re.search(r'(?:remember that|remember|yaad rakhna ki|yaad rakho ki|note this|note kar lo|yaad rakhna)\s+(.+)', q_clean, re.IGNORECASE)
    if rem_match:
        fact = rem_match.group(1).strip()
        save_memory('note', fact, category='user_note', source='auto_extract', user_id=user_id)

    # 4. Location: e.g. 'i live in Mumbai', 'main Delhi me rehta hoon'
    loc_match = re.search(r'(?:i live in\s+([A-Za-z\u0900-\u097F]+)|main\s+([A-Za-z\u0900-\u097F]+)\s+me\s+rehta\s+hoon)', q_clean, re.IGNORECASE)
    if loc_match:
        loc = loc_match.group(1) or loc_match.group(2)
        if loc:
            save_memory('location', loc.strip().title(), category='user_profile', source='auto_extract', user_id=user_id)

    # 5. Favorites: e.g. 'my favorite color is blue', 'mera favorite food biryani hai'
    fav_match = re.search(r'(?:my favorite\s+([a-zA-Z]+)\s+is\s+([a-zA-Z0-9\s]+)|mera favorite\s+([a-zA-Z]+)\s+([a-zA-Z0-9\s]+)\s+hai|mujhe\s+([a-zA-Z0-9\s]+)\s+pasand\s+hai)', q_clean, re.IGNORECASE)
    if fav_match:
        if fav_match.group(1) and fav_match.group(2):
            save_memory(f'favorite_{fav_match.group(1).lower().strip()}', fav_match.group(2).strip(), category='user_preference', source='auto_extract', user_id=user_id)
        elif fav_match.group(3) and fav_match.group(4):
            save_memory(f'favorite_{fav_match.group(3).lower().strip()}', fav_match.group(4).strip(), category='user_preference', source='auto_extract', user_id=user_id)
        elif fav_match.group(5):
            save_memory('favorite_item', fav_match.group(5).strip(), category='user_preference', source='auto_extract', user_id=user_id)

    # 6. Projects / Stack: e.g. 'mera project ajax ai hai', 'i am working on python backend'
    proj_match = re.search(r'(?:mera project\s+([a-zA-Z0-9\s]+)\s+hai|i am working on\s+([a-zA-Z0-9\s]+))', q_clean, re.IGNORECASE)
    if proj_match:
        pname = (proj_match.group(1) or proj_match.group(2)).strip().title()
        save_memory('current_project', pname, category='user_project', source='auto_extract', user_id=user_id)


def record_qa_interaction(query: str, response: str, intent: str, modality: str = "text", tool: Optional[str] = None, user_id: Optional[str] = None):
    """Automatically saves and appends every Q&A pair to MongoDB Atlas (cloud) or local files (fallback)."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    record = {
        "timestamp": timestamp,
        "query": query,
        "response": response,
        "intent": intent,
        "tool": tool,
        "modality": modality
    }
    if user_id:
        record["user_id"] = user_id

    # 1. Primary: Save directly to MongoDB Atlas collection
    if is_mongo_active():
        try:
            db = get_mongo_db()
            db.qa_history.insert_one(record)
        except Exception as e:
            ajax_logger.error(f"Failed writing QA interaction to MongoDB: {e}")
    else:
        # Fallback to local files only if not MongoDB
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(QA_LOG_JSONL, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception as e:
            ajax_logger.warning(f"Local qa_history.jsonl notice: {e}")

    # 2. Auto-extract personal facts into long-term memories (persisted in MongoDB)
    try:
        auto_extract_and_save_facts(query, user_id=user_id)
    except Exception as e:
        ajax_logger.warning(f"Memory auto-extraction notice: {e}")


def _execute_live_web_search(query: str, norm_query: str = "", core_topic: str = "") -> str:
    """Executes live web search across DuckDuckGo and Wikipedia, assembling formatted markdown."""
    import re
    import urllib.parse
    target = core_topic or norm_query or query
    clean_target = re.sub(r'^(search for|search|google|web search|look up|kya hai|batao)\s+', '', target, flags=re.IGNORECASE).strip() or target

    sections = []
    # 1. Wikipedia Overview
    try:
        from tools.web_tools import WikipediaTool
        wiki_res = WikipediaTool().execute(query=clean_target, sentences=4)
        if wiki_res.success and wiki_res.output:
            sections.append(f"### 📚 Wikipedia Overview\n{wiki_res.output}")
    except Exception:
        pass

    # 2. DuckDuckGo Live Web Search
    try:
        from duckduckgo_search import DDGS
        with DDGS(timeout=5) as ddgs:
            results = list(ddgs.text(clean_target, max_results=3))
            if results:
                web_snippets = []
                for idx, r in enumerate(results, 1):
                    title = r.get("title", f"Result {idx}")
                    body = r.get("body", "")
                    href = r.get("href", "")
                    if href:
                        web_snippets.append(f"{idx}. **[{title}]({href})**\n   {body}")
                    else:
                        web_snippets.append(f"{idx}. **{title}**\n   {body}")
                if web_snippets:
                    sections.append("### 🌐 Live Internet Results (DuckDuckGo)\n" + "\n\n".join(web_snippets))
    except Exception as e:
        ajax_logger.warning(f"Live DuckDuckGo search notice: {e}")

    encoded_q = urllib.parse.quote(clean_target or query)
    if sections:
        return f"**Web Search Results for '{query}'**:\n\n" + "\n\n".join(sections) + f"\n\n🔍 *More results on: [DuckDuckGo](https://duckduckgo.com/?q={encoded_q}) | [Google](https://www.google.com/search?q={encoded_q})*"
    else:
        return f"I searched the web for **'{query}'**, but could not retrieve live snippets at this moment.\n\nDirect Search Link: [DuckDuckGo Search: {query}](https://duckduckgo.com/?q={encoded_q})"

def _format_fast_path_thought(
    query: str,
    intent: str,
    confidence: float,
    tool: Optional[str] = None,
    entities: Optional[Dict[str, Any]] = None,
    language: str = "en"
) -> str:
    """Compatibility hook; private reasoning is never emitted to users."""
    return ""


def sanitize_model_output(text: str) -> str:
    """Format or strip reasoning blocks based on LLM_THINKING_MODE."""
    import re
    raw = str(text or "")
    try:
        from config.config_loader import config
        show_thinking = bool(config.llm.thinking_mode)
    except Exception:
        show_thinking = False

    if show_thinking:
        def _fmt_think(match: re.Match) -> str:
            inner = match.group(1).strip()
            if not inner:
                return ""
            quoted = "\n".join(f"> {line}" for line in inner.splitlines())
            return f"> 💭 **Thinking:**\n{quoted}\n\n"

        formatted = re.sub(r"<think>([\s\S]*?)</think>", _fmt_think, raw, flags=re.IGNORECASE)
        formatted = re.sub(r"<think>([\s\S]*)$", _fmt_think, formatted, flags=re.IGNORECASE)
        return formatted.strip()

    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"<think>[\s\S]*$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _maybe_navigate_internal_page(query: str) -> Optional[Dict[str, str]]:
    """Detect commands like 'open ide', 'open settings', 'dashboard kholo' and return target AJAX route."""
    import re
    q = (query or "").strip().lower()
    if not re.search(r"\b(open|go\s+to|launch|show|kholo|khol\s+do|dikhao|chalo)\b", q):
        return None
    routes = [
        (("ide", "coder", "coding agent", "coding workspace", "code editor"), "/AJAX/coder", "Coding Agent IDE"),
        (("chat studio", "ai chat", "new chat", "chat"), "/AJAX/chat", "AI Chat Studio"),
        (("dashboard", "home", "command center"), "/AJAX/dashboard", "Command Center Dashboard"),
        (("documents", "document", "rag", "pdf tools"), "/AJAX/documents", "Documents & RAG"),
        (("memory", "memories"), "/AJAX/memory", "Memory Manager"),
        (("brain", "neural"), "/AJAX/brain", "Brain & Neural Intent"),
        (("intents", "intent catalog"), "/AJAX/intents", "Intent Catalog"),
        (("system", "diagnostics", "system monitor"), "/AJAX/system", "System Diagnostics"),
        (("settings", "setting"), "/AJAX/settings", "Settings"),
        (("admin", "admin panel"), "/AJAX/admin", "Admin Panel"),
    ]
    for keywords, url, label in routes:
        if any(re.search(rf"\b{re.escape(kw)}\b", q) for kw in keywords):
            return {"url": url, "label": label, "text": f"Opening **{label}** ([{url}]({url}))..."}
    return None


def _maybe_auto_create_document(
    query: str,
    language: str = "en",
    conversation_id: Optional[str] = None,
    user_id: Optional[str] = None,
    referenced_id: Optional[str] = None,
    referenced_content: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Auto-execute DocumentCreator when the user explicitly asks to create/generate a downloadable document."""
    import re
    q = (query or "").strip()
    ql = q.lower()
    if any(w in ql for w in ("python code", "code for", "program", "script", "how to", "explain", "tutorial")):
        return None
    has_action = bool(re.search(
        r"\b(create|generate|make|build|export|convert|give|send|download|write|banao|bana\s*do|de\s*do|chahiye)\b",
        ql,
    ))
    has_prep_fmt = bool(re.search(
        r"\b(?:in|as|to|into|me|for)\s+(pdf|docx|word|xlsx|excel|pptx|powerpoint|csv|json|html|markdown|md|txt)\b",
        ql,
    ))
    if not (has_action or has_prep_fmt):
        return None
    fmt_match = re.search(r"\b(pdf|docx|word|xlsx|excel|pptx|powerpoint|csv|json|html|markdown|md|txt)\b", ql)
    if not fmt_match:
        return None

    fmt_raw = fmt_match.group(1)
    fmt_map = {"word": "docx", "excel": "xlsx", "powerpoint": "pptx", "markdown": "md"}
    doc_type = fmt_map.get(fmt_raw, fmt_raw)

    title_match = re.search(r"(?:titled|called|named|on|about)\s+[\"']?([^\"'\n]{2,80})[\"']?", q, re.IGNORECASE)
    if title_match:
        title = title_match.group(1).strip()
    else:
        cleaned_topic = re.sub(r"#?(?:rep|usr)_[a-z0-9_]+\b", " ", q, flags=re.IGNORECASE)
        cleaned_topic = re.sub(
            r"\b(please|ok|okay|create|generate|make|build|export|convert|give\s+me|give|send|download|write|banao|bana\s*do|de\s*do|chahiye|isi\s*ka|isi\s*ko|iska|isko|is\s*ka|is\s*ko|a|an|the|in|as|to|into|for|me|document|file|report|pdf|docx|word|xlsx|excel|pptx|powerpoint|csv|json|html|markdown|md|txt)\b",
            " ",
            cleaned_topic,
            flags=re.IGNORECASE,
        )
        cleaned_topic = re.sub(r"\s+", " ", cleaned_topic).strip(" .,-:;")
        title = cleaned_topic.title()[:70] if len(cleaned_topic) >= 2 else f"Generated {doc_type.upper()} Document"

    # Resolve referenced reply/message content when user cites a Reply ID or says "isi ka/ko pdf banao"
    has_msg_ref = bool(referenced_content and referenced_content.strip()) or bool(
        re.search(r"#?(?:rep|usr)_[a-z0-9_]+\b", ql)
    )
    refers_previous = has_msg_ref or bool(re.search(
        r"\b(isi\s*k[ao]|isko|iska|is\s*k[ao]|is\s*answer|this|that|above|previous|last\s*(?:answer|response|message|reply)|upar\s*wala|pehle\s*wala)\b",
        ql,
    ))
    body_content = ""
    if referenced_content and referenced_content.strip():
        clean_ref = re.sub(r"<think>[\s\S]*?</think>", "", referenced_content, flags=re.IGNORECASE).strip()
        if clean_ref:
            body_content = clean_ref
            if not title_match and title.startswith("Generated "):
                first_line = next((ln.strip("#* `") for ln in clean_ref.splitlines() if ln.strip()), "")
                if first_line and len(first_line) <= 70:
                    title = first_line
    elif refers_previous and conversation_id:
        try:
            from database.crud import get_conversation_messages
            history = get_conversation_messages(conversation_id, limit=15, user_id=user_id)
            if referenced_id:
                for msg in reversed(history):
                    if str(msg.get("id") or "") == str(referenced_id) and (msg.get("content") or "").strip():
                        body_content = re.sub(r"<think>[\s\S]*?</think>", "", str(msg.get("content")), flags=re.IGNORECASE).strip()
                        break
            if not body_content:
                for msg in reversed(history):
                    if msg.get("role") == "assistant" and (msg.get("content") or "").strip():
                        prev_text = re.sub(r"<think>[\s\S]*?</think>", "", str(msg.get("content")), flags=re.IGNORECASE).strip()
                        if (
                            prev_text
                            and "Gemini AI is currently unavailable" not in prev_text
                            and "has been generated automatically!" not in prev_text
                        ):
                            body_content = prev_text
                            break
            if body_content and not title_match and title.startswith("Generated "):
                first_line = next((ln.strip("#* `") for ln in body_content.splitlines() if ln.strip()), "")
                if first_line and len(first_line) <= 70:
                    title = first_line
        except Exception:
            pass

    if not body_content:
        try:
            prompt = (
                f"Write the full, clean plain-text content requested by the user: '{q}'. "
                f"Document title: '{title}'. "
                + ("Format as comma-separated rows with header on line 1." if doc_type in {"csv", "xlsx"} else "Do not use markdown code fences or meta commentary.")
            )
            llm_resp = llm_brain.generate([{"role": "user", "content": prompt}], temperature=0.4, max_tokens=800)
            candidate = (llm_resp.content or "").strip()
            candidate = re.sub(r"<think>[\s\S]*?</think>", "", candidate, flags=re.IGNORECASE).strip()
            if candidate and "Gemini AI is currently unavailable" not in candidate:
                body_content = candidate
        except Exception:
            body_content = ""

    if not body_content:
        body_content = f"{title}\n\nGenerated automatically by AJAX AI for request: {q}"

    if registry.get_tool("create_document") is None:
        try:
            import plugins  # noqa: F401
        except Exception:
            pass
    res = registry.execute_tool(
        "create_document",
        parameters={"doc_type": doc_type, "title": title, "content": body_content},
    )
    if not res.success:
        return None
    dl_url = res.metadata.get("download_url", "")
    fname = res.metadata.get("filename", f"document.{doc_type}")
    text = (
        f"Your **{doc_type.upper()}** document **`{fname}`** has been generated automatically!\n\n"
        f"[⬇ Download {fname}]({dl_url})"
    )
    return {"text": text, "tool_result": res.to_dict(), "download_url": dl_url, "filename": fname}


def verify_answer_with_gemini(
    query: str,
    draft_answer: str,
    source_type: str = "tool",
    language: str = "en",
    rag_context: str = "",
) -> str:
    """Verify and refine any tool, web search, or RAG output through Gemini before returning."""
    if not draft_answer or not str(draft_answer).strip():
        return draft_answer

    try:
        from config.config_loader import config
        api_key = (getattr(config.llm, "gemini_api_key", "") or os.getenv("GEMINI_API_KEY", "")).strip()
        if not api_key:
            return draft_answer

        from ai.llm.gemini_provider import GeminiProvider
        model = getattr(config.llm, "gemini_model", "gemini-3.5-flash-lite") or "gemini-3.5-flash-lite"
        verifier = GeminiProvider(api_key=api_key, model=model)

        target_lang = "Hindi (Devanagari)" if language == "hi" else "the same language as the user's question (English or Hinglish)"
        system_msg = (
            f"You are AJAX AI's final answer verification layer. "
            f"Verify the draft answer produced by {source_type} against the user's question. "
            f"If it is accurate and directly answers the question, return a clean, verified final answer while preserving exact facts, numbers, calculations, times, dates, and citations. "
            f"If the draft is incomplete, noisy, or inaccurate, correct it cleanly. "
            f"Respond in {target_lang} without mentioning this verification step."
        )
        user_content = f"User Question: {query}\n\nDraft Answer ({source_type}):\n{draft_answer}"
        if rag_context:
            user_content += f"\n\nRetrieved RAG Context:\n{rag_context}"

        verified = verifier.generate(
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_content},
            ],
            temperature=0.2,
            max_tokens=1024,
        )
        cleaned = sanitize_model_output(verified.content)
        return cleaned if cleaned else draft_answer
    except Exception as e:
        ajax_logger.warning(f"Gemini final verification fallback ({source_type}): {e}")
        return draft_answer

class RequestRouter:
    def process_query(
        self,
        query: str,
        conversation_id: str,
        modality: str = "text",
        confirmed_by_user: bool = False,
        web_search: bool = False,
        language: str = "en",
        user_id: Optional[str] = None,
        active_document: Optional[str] = None,
        referenced_id: Optional[str] = None,
        referenced_content: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Main query orchestration pipeline:
        1. Classify intent & confidence.
        2. High Confidence Direct Tool Execution (Instant zero-latency execution).
        3. LLM Brain with Tool Calling.
        4. Response assembly and permanent persistence.
        """
        ajax_logger.info(f"Incoming Request [{modality}]: '{query}' (web_search={web_search})")
        add_message(conversation_id, "user", query, modality=modality, user_id=user_id)

        # Step 1: Multilingual Normalization & Intent Classification
        from core.language import normalize_multilingual_query
        norm_query, core_topic = normalize_multilingual_query(query)

        # Explicit Web Search Mode Activated by User
        if web_search:
            raw_search_res = _execute_live_web_search(query, norm_query, core_topic)
            raw_search_res = verify_answer_with_gemini(query, raw_search_res, source_type="live web search", language=language)
            thought = _format_fast_path_thought(query, "SEARCH_WEB", 1.0, tool="search_web", entities={"query": core_topic or query}, language=language)
            resp_text = (thought + raw_search_res) if thought else raw_search_res
            add_message(conversation_id, "assistant", resp_text, user_id=user_id)
            record_qa_interaction(query, resp_text, "SEARCH_WEB", modality=modality, tool="search_web", user_id=user_id)
            return {
                "response": resp_text,
                "intent": "SEARCH_WEB",
                "confidence": 1.0,
                "tool_called": "search_web",
                "tool_result": {"success": True, "output": resp_text},
                "needs_confirmation": False
            }

        prediction = intent_classifier.predict(query)
        if prediction["confidence"] < 0.8 and norm_query != query.lower():
            norm_pred = intent_classifier.predict(norm_query)
            if norm_pred["confidence"] > prediction["confidence"]:
                prediction = norm_pred

        intent = prediction["intent"]
        confidence = prediction["confidence"]
        direct_tool = prediction.get("tool")
        entities = prediction.get("entities", {})

        ajax_logger.info(f"Intent Predicted: {intent} (Confidence: {confidence}) | Normalized: '{norm_query}'")

        # Save as candidate for continuous learning
        add_training_example(raw_text=query, intent=intent, entities=entities, confidence=confidence, source=modality, user_id=user_id)

        nav = _maybe_navigate_internal_page(query)
        if nav is not None:
            add_message(conversation_id, "assistant", nav["text"], user_id=user_id)
            return {
                "response": nav["text"],
                "intent": "NAVIGATE_PAGE",
                "confidence": 1.0,
                "tool_called": "navigate_page",
                "tool_result": {"url": nav["url"], "label": nav["label"]},
                "navigate_url": nav["url"],
            }

        # Step 1.5: Auto-run document creation when user explicitly asks to create PDF/DOCX/XLSX/PPTX/etc.
        auto_doc = _maybe_auto_create_document(
            query,
            language=language,
            conversation_id=conversation_id,
            user_id=user_id,
            referenced_id=referenced_id,
            referenced_content=referenced_content,
        )
        if auto_doc is not None:
            thought = _format_fast_path_thought(query, "CREATE_DOCUMENT", 1.0, tool="create_document", entities={"doc_type": auto_doc["filename"].split(".")[-1]}, language=language)
            resp_text = (thought + auto_doc["text"]) if thought else auto_doc["text"]
            add_message(conversation_id, "assistant", resp_text, user_id=user_id)
            record_qa_interaction(query, resp_text, "CREATE_DOCUMENT", modality=modality, tool="create_document", user_id=user_id)
            return {
                "response": resp_text,
                "intent": "CREATE_DOCUMENT",
                "confidence": 1.0,
                "tool_called": "create_document",
                "tool_result": auto_doc["tool_result"],
                "needs_confirmation": False,
            }

        # Step 2: High confidence fast path
        q_low = query.lower()
        is_doc_question = any(
            term in q_low
            for term in (".pdf", ".docx", ".txt", ".md", "pdf", "resume", "document", "uploaded", "upload", "file")
        )
        is_time_question = any(
            term in q_low
            for term in ("time", "clock", "samay", "waqt", "baje", "date", "tareekh", "tarikh", "today", "aaj")
        )
        skip_direct_tool = (
            (direct_tool == "search_web" and is_doc_question)
            or (direct_tool == "get_system_time" and not is_time_question)
            or ("graphrag" in q_low)
        )
        if confidence >= 0.85 and direct_tool and not skip_direct_tool:
            tool_obj = registry.get_tool(direct_tool)
            if tool_obj:
                ajax_logger.info(f"Executing Direct Tool: '{direct_tool}' with entities: {entities}")
                tool_result = registry.execute_tool(direct_tool, parameters=entities, confirmed_by_user=confirmed_by_user, user_id=user_id)
                
                if tool_result.metadata.get("confirmation_needed"):
                    raw_text = tool_result.error or "Confirmation required."
                elif tool_result.success:
                    raw_text = verify_answer_with_gemini(query, str(tool_result.output), source_type=f"tool:{direct_tool}", language=language)
                else:
                    raw_text = verify_answer_with_gemini(query, f"Action failed: {tool_result.error}", source_type=f"tool:{direct_tool}", language=language)

                thought = _format_fast_path_thought(query, intent, confidence, tool=direct_tool, entities=entities, language=language)
                resp_text = (thought + raw_text) if thought else raw_text

                add_message(conversation_id, "assistant", resp_text, user_id=user_id)
                record_qa_interaction(query, resp_text, intent, modality=modality, tool=direct_tool, user_id=user_id)
                return {
                    "response": resp_text,
                    "intent": intent,
                    "confidence": confidence,
                    "tool_called": direct_tool,
                    "tool_result": tool_result.to_dict(),
                    "needs_confirmation": tool_result.metadata.get("confirmation_needed", False)
                }
        
        if confidence >= 0.90 and prediction.get("predefined_response"):
            raw_text = verify_answer_with_gemini(query, prediction["predefined_response"], source_type="intent response", language=language)
            thought = _format_fast_path_thought(query, intent, confidence, language=language)
            resp_text = (thought + raw_text) if thought else raw_text
            add_message(conversation_id, "assistant", resp_text, user_id=user_id)
            record_qa_interaction(query, resp_text, intent, modality=modality, user_id=user_id)
            return {
                "response": resp_text,
                "intent": intent,
                "confidence": confidence,
                "tool_called": None,
                "tool_result": None
            }

        # Step 3: LLM Brain Reasoning + Tool Calling
        from ai.llm.factory import generate_offline_code
        if generate_offline_code(query) is not None:
            rag_sources = []
        else:
            rag_sources = list(getattr(context_manager, "last_rag_sources", []) or [])
        effective_query = norm_query if (norm_query and norm_query != query.lower().strip()) else query
        if referenced_content and referenced_content.strip():
            ref_tag = f" ({referenced_id})" if referenced_id else ""
            effective_query = f"[Referenced Message{ref_tag}]:\n{referenced_content[:8000]}\n\nUser request: {effective_query}"
        intent_ctx = f"Predicted Intent: {intent} (Confidence: {confidence:.2f})" + (f", Entities: {json.dumps(entities)}" if entities else "")
        messages = context_manager.build_context(conversation_id, effective_query, user_id=user_id, language=language, intent_context=intent_ctx, active_document=active_document)
        rag_sources = list(getattr(context_manager, "last_rag_sources", []) or [])
        from ai.llm.factory import generate_offline_code as _gen_offline
        if _gen_offline(query) is not None:
            rag_sources = []
        
        # If user is asking a conversational / factual / wiki question, generate written text directly without tool overhead
        q_lower = query.lower().strip()
        norm_lower = norm_query.lower().strip()
        question_words = ["what is", "what are", "who is", "who was", "where is", "why is", "why do", "how to", "how does", "explain", "define", "tell me about", "kya", "kaun", "kahan", "batao"]
        
        realtime_keywords = [
            "weather", "mausam", "temperature", "forecast", "barish", "rain",
            "iss", "space station", "satellite",
            "earthquake", "bhookamp", "bhukamp", "tremor", "seismic",
            "currency", "exchange rate", "dollar", "rupee", "euro", "inr", "convert",
            "holiday", "chhutti", "festival",
            "geocode", "location", "coordinates", "latitude", "longitude",
            "time", "samay", "status", "system", "alarm", "timer"
        ]
        needs_realtime_tools = any(kw in q_lower or kw in norm_lower for kw in realtime_keywords)

        is_direct_question = (
            any(q_lower.startswith(qw) or f" {qw} " in f" {q_lower} " for qw in question_words)
            or any(norm_lower.startswith(qw) or f" {qw} " in f" {norm_lower} " for qw in question_words)
            or intent in ["SEARCH_WIKIPEDIA", "GENERAL_CHAT"]
        )
        
        if is_direct_question and not needs_realtime_tools:
            llm_resp = llm_brain.generate(messages, tools=None, max_tokens=250)
        else:
            tool_schemas = registry.get_schemas()
            llm_resp = llm_brain.generate(messages, tools=tool_schemas)


        # If LLM triggered tool calls
        if llm_resp.tool_calls:
            tool_outputs = []
            for tc in llm_resp.tool_calls:
                ajax_logger.info(f"LLM Tool Call: {tc.function_name} with args: {tc.arguments}")
                res = registry.execute_tool(tc.function_name, parameters=tc.arguments, confirmed_by_user=confirmed_by_user, user_id=user_id)
                tool_outputs.append((tc, res))

            # Assemble clean final answer
            executed_summaries = []
            needs_confirm = False
            for tc, res in tool_outputs:
                if res.metadata.get("confirmation_needed"):
                    needs_confirm = True
                    executed_summaries.append(res.error)
                elif res.success:
                    executed_summaries.append(str(res.output))
                else:
                    executed_summaries.append(f"Error ({tc.function_name}): {res.error}")

            # If tool execution succeeded, check if it was an accidental 'Opened...' message on a factual question
            all_successful = all(res.success for _, res in tool_outputs)
            combined_summary = "\n\n".join(executed_summaries)
            
            # If the user asked a question (what is, who is, define, etc.) and tool just gave a browser open message
            is_question = any(q_word in query.lower() for q_word in ["what", "who", "where", "why", "how", "explain", "define", "tell me", "kya", "kaun", "kahan", "batao"])
            has_browser_open = "opened " in combined_summary.lower() and "browser" in combined_summary.lower()
            
            if all_successful and not (is_question and has_browser_open):
                final_text = combined_summary
                if llm_resp.content and llm_resp.content not in final_text:
                    final_text = f"{llm_resp.content}\n\n{final_text}"
            else:
                # Synthesize / Generate complete written explanation in chat
                synth_messages = [
                    {"role": "system", "content": "You are AJAX AI. Write a complete, informative, well-structured explanation in response to the user question. Explain what it is, its purpose, key features, and examples in clear natural language (Hindi/English). Do NOT mention opening links or browsers."},
                    {"role": "user", "content": query}
                ]
                try:
                    synth_resp = llm_brain.generate(synth_messages, max_tokens=350)
                    final_text = sanitize_model_output(synth_resp.content) if synth_resp.content else combined_summary
                except Exception:
                    final_text = combined_summary
                
            final_text = sanitize_model_output(final_text)
            if not needs_confirm:
                final_text = verify_answer_with_gemini(query, final_text, source_type="tool+RAG", language=language)
            add_message(conversation_id, "assistant", final_text, user_id=user_id)
            tool_names = [tc.function_name for tc, _ in tool_outputs]
            record_qa_interaction(query, final_text, intent, modality=modality, tool=",".join(tool_names), user_id=user_id)
            return {
                "response": final_text,
                "intent": intent,
                "confidence": confidence,
                "tool_called": tool_names,
                "tool_result": [r.to_dict() for _, r in tool_outputs],
                "needs_confirmation": needs_confirm
            }

        # Pure Conversational LLM Response (verify with Gemini if generated by fallback/local engine)
        resp_text = sanitize_model_output(llm_resp.content or "I processed your request.")
        if getattr(llm_resp, "provider", "") != "gemini":
            resp_text = verify_answer_with_gemini(query, resp_text, source_type="RAG/fallback", language=language)
        thought = _format_fast_path_thought(query, intent, confidence, language=language)
        if thought and "<think>" not in resp_text:
            resp_text = thought + resp_text

        add_message(conversation_id, "assistant", resp_text, user_id=user_id)
        record_qa_interaction(query, resp_text, intent, modality=modality, user_id=user_id)
        return {
            "response": resp_text,
            "intent": intent,
            "confidence": confidence,
            "tool_called": None,
            "tool_result": None,
            "sources": rag_sources,
        }

    def process_query_stream(
        self,
        query: str,
        conversation_id: str,
        modality: str = "text",
        confirmed_by_user: bool = False,
        web_search: bool = False,
        language: str = "en",
        user_id: Optional[str] = None,
        active_document: Optional[str] = None,
        referenced_id: Optional[str] = None,
        referenced_content: Optional[str] = None,
    ):
        """
        Streaming query pipeline:
        Yields Server-Sent Events (SSE) data lines with {type, token, metadata}.
        Guarantees full 5-way auto-persistence after response finishes.
        """
        ajax_logger.info(f"Incoming Stream Request [{modality}]: '{query}' (web_search={web_search})")
        add_message(conversation_id, "user", query, modality=modality, user_id=user_id)

        # Multilingual Normalization & Intent Classification
        from core.language import normalize_multilingual_query
        norm_query, core_topic = normalize_multilingual_query(query)

        # Explicit Web Search Mode Activated by User
        if web_search:
            yield f"data: {json.dumps({'type': 'meta', 'intent': 'SEARCH_WEB', 'confidence': 1.0, 'tool': 'search_web'})}\n\n"
            raw_search_res = _execute_live_web_search(query, norm_query, core_topic)
            raw_search_res = verify_answer_with_gemini(query, raw_search_res, source_type="live web search", language=language)
            thought = _format_fast_path_thought(query, "SEARCH_WEB", 1.0, tool="search_web", entities={"query": core_topic or query}, language=language)
            full_resp = (thought + raw_search_res) if thought else raw_search_res
            add_message(conversation_id, "assistant", full_resp, user_id=user_id)
            record_qa_interaction(query, full_resp, "SEARCH_WEB", modality=modality, tool="search_web", user_id=user_id)

            import re
            parts = re.split(r'(\s+)', full_resp)
            for p in parts:
                if p:
                    yield f"data: {json.dumps({'type': 'token', 'token': p})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'response': full_resp, 'tool': 'search_web', 'intent': 'SEARCH_WEB'})}\n\n"
            return

        prediction = intent_classifier.predict(query)
        if prediction["confidence"] < 0.8 and norm_query != query.lower():
            norm_pred = intent_classifier.predict(norm_query)
            if norm_pred["confidence"] > prediction["confidence"]:
                prediction = norm_pred

        intent = prediction["intent"]
        confidence = prediction["confidence"]
        direct_tool = prediction.get("tool")
        entities = prediction.get("entities", {})

        add_training_example(raw_text=query, intent=intent, entities=entities, confidence=confidence, source=modality, user_id=user_id)

        # Notify intent metadata
        yield f"data: {json.dumps({'type': 'meta', 'intent': intent, 'confidence': confidence, 'tool': direct_tool})}\n\n"

        nav = _maybe_navigate_internal_page(query)
        if nav is not None:
            add_message(conversation_id, "assistant", nav["text"], user_id=user_id)
            yield f"data: {json.dumps({'type': 'token', 'token': nav['text']})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'response': nav['text'], 'intent': 'NAVIGATE_PAGE', 'navigate_url': nav['url']})}\n\n"
            return

        # Auto-run document creation in stream mode as well
        auto_doc = _maybe_auto_create_document(
            query,
            language=language,
            conversation_id=conversation_id,
            user_id=user_id,
            referenced_id=referenced_id,
            referenced_content=referenced_content,
        )
        if auto_doc is not None:
            thought = _format_fast_path_thought(query, "CREATE_DOCUMENT", 1.0, tool="create_document", entities={"doc_type": auto_doc["filename"].split(".")[-1]}, language=language)
            full_resp = (thought + auto_doc["text"]) if thought else auto_doc["text"]
            add_message(conversation_id, "assistant", full_resp, user_id=user_id)
            record_qa_interaction(query, full_resp, "CREATE_DOCUMENT", modality=modality, tool="create_document", user_id=user_id)
            import re
            for p in re.split(r'(\s+)', full_resp):
                if p:
                    yield f"data: {json.dumps({'type': 'token', 'token': p, 'tool': 'create_document'})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'response': full_resp, 'tool': 'create_document', 'intent': 'CREATE_DOCUMENT', 'download_url': auto_doc['download_url'], 'filename': auto_doc['filename']})}\n\n"
            return

        # Fast direct tool execution
        q_low = query.lower()
        is_doc_question = any(
            term in q_low
            for term in (".pdf", ".docx", ".txt", ".md", "pdf", "resume", "document", "uploaded", "upload", "file")
        )
        is_time_question = any(
            term in q_low
            for term in ("time", "clock", "samay", "waqt", "baje", "date", "tareekh", "tarikh", "today", "aaj")
        )
        skip_direct_tool = (
            (direct_tool == "search_web" and is_doc_question)
            or (direct_tool == "get_system_time" and not is_time_question)
            or ("graphrag" in q_low)
        )
        if confidence >= 0.85 and direct_tool and not skip_direct_tool:
            tool_obj = registry.get_tool(direct_tool)
            if tool_obj:
                tool_res = registry.execute_tool(direct_tool, parameters=entities, confirmed_by_user=confirmed_by_user, user_id=user_id)
                if tool_res.metadata.get("confirmation_needed"):
                    raw_text = tool_res.error or "Confirmation required."
                elif tool_res.success:
                    raw_text = verify_answer_with_gemini(query, str(tool_res.output), source_type=f"tool:{direct_tool}", language=language)
                else:
                    raw_text = verify_answer_with_gemini(query, f"Action failed: {tool_res.error}", source_type=f"tool:{direct_tool}", language=language)

                thought = _format_fast_path_thought(query, intent, confidence, tool=direct_tool, entities=entities, language=language)
                full_resp = (thought + raw_text) if thought else raw_text

                add_message(conversation_id, "assistant", full_resp, user_id=user_id)
                record_qa_interaction(query, full_resp, intent, modality=modality, tool=direct_tool, user_id=user_id)

                import re
                parts = re.split(r'(\s+)', full_resp)
                for p in parts:
                    if p:
                        yield f"data: {json.dumps({'type': 'token', 'token': p, 'tool': direct_tool})}\n\n"
                yield f"data: {json.dumps({'type': 'done', 'response': full_resp, 'tool': direct_tool, 'intent': intent})}\n\n"
                return

        if confidence >= 0.90 and prediction.get("predefined_response"):
            raw_text = verify_answer_with_gemini(query, prediction["predefined_response"], source_type="intent response", language=language)
            thought = _format_fast_path_thought(query, intent, confidence, language=language)
            full_resp = (thought + raw_text) if thought else raw_text

            add_message(conversation_id, "assistant", full_resp, user_id=user_id)
            record_qa_interaction(query, full_resp, intent, modality=modality, user_id=user_id)

            import re
            parts = re.split(r'(\s+)', full_resp)
            for p in parts:
                if p:
                    yield f"data: {json.dumps({'type': 'token', 'token': p})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'response': full_resp, 'intent': intent})}\n\n"
            return

        # Streaming LLM Response
        effective_query = norm_query if (norm_query and norm_query != query.lower().strip()) else query
        if referenced_content and referenced_content.strip():
            ref_tag = f" ({referenced_id})" if referenced_id else ""
            effective_query = f"[Referenced Message{ref_tag}]:\n{referenced_content[:8000]}\n\nUser request: {effective_query}"
        intent_ctx = f"Predicted Intent: {intent} (Confidence: {confidence:.2f})" + (f", Entities: {json.dumps(entities)}" if entities else "")
        messages = context_manager.build_context(conversation_id, effective_query, user_id=user_id, language=language, intent_context=intent_ctx, active_document=active_document)
        rag_sources = list(getattr(context_manager, "last_rag_sources", []) or [])
        from ai.llm.factory import generate_offline_code as _gen_offline
        if _gen_offline(query) is not None:
            rag_sources = []

        full_text = ""
        emitted_text = ""

        # Autonomous Antigravity-style Tool-Calling Loop for action/research/tool requests
        action_tool_hints = (
            "search", "research", "weather", "mausam", "forecast", "calendar", "event",
            "reminder", "schedule", "note", "clipboard", "backup", "restore", "calculate",
            "compute", "screenshot", "ocr", "screen", "volume", "mute", "ip ", "my ip",
            "file", "folder", "read ", "find ", "timer", "alarm", "briefing", "heartbeat",
            "health", "holiday", "currency", "convert", "earthquake", "iss", "remember", "recall",
            "create", "generate", "make", "pdf", "docx", "xlsx", "pptx", "banao", "nikalo",
            "dikhao", "batao", "check", "run ", "execute",
        )
        should_offer_tools = any(h in q_low for h in action_tool_hints) or bool(direct_tool)

        try:
            if should_offer_tools:
                tool_schemas = registry.get_schemas()
                tools_used = []
                for _step in range(3):
                    llm_resp = llm_brain.generate(messages, tools=tool_schemas)
                    if not getattr(llm_resp, "tool_calls", None):
                        pre_text = sanitize_model_output(getattr(llm_resp, "content", "") or "")
                        if pre_text:
                            full_text = pre_text
                            import re as _re
                            for p in _re.split(r"(\s+)", full_text):
                                if p:
                                    yield f"data: {json.dumps({'type': 'token', 'token': p})}\n\n"
                        break

                    step_outputs = []
                    for tc in llm_resp.tool_calls:
                        tools_used.append(tc.function_name)
                        yield f"data: {json.dumps({'type': 'tool_start', 'tool': tc.function_name, 'args': tc.arguments})}\n\n"
                        res = registry.execute_tool(
                            tc.function_name,
                            parameters=tc.arguments,
                            confirmed_by_user=confirmed_by_user,
                            user_id=user_id,
                        )
                        meta = res.metadata or {}
                        yield f"data: {json.dumps({'type': 'tool_result', 'tool': tc.function_name, 'success': res.success, 'download_url': meta.get('download_url'), 'filename': meta.get('filename')})}\n\n"
                        out_str = str(res.output) if res.success else f"Error: {res.error}"
                        step_outputs.append(f"[Tool {tc.function_name} Result]: {out_str}")

                    messages.append({"role": "assistant", "content": f"Executed tools: {', '.join(tools_used)}"})
                    messages.append({"role": "user", "content": "\n\n".join(step_outputs) + "\n\nNow provide a clear, helpful final response using these tool results."})
                else:
                    # After 3 tool rounds, stream final synthesis
                    pass

            if not full_text.strip():
                stream_buffer = ""
                for token in llm_brain.stream_generate(messages):
                    stream_buffer += token
                    cleaned = sanitize_model_output(stream_buffer)
                    delta = cleaned[len(emitted_text):] if cleaned.startswith(emitted_text) else cleaned
                    if delta:
                        emitted_text = cleaned
                        full_text = cleaned
                        yield f"data: {json.dumps({'type': 'token', 'token': delta})}\n\n"
        except Exception as e:
            ajax_logger.error(f"Streaming generation failed: {e}")
            full_text = "I couldn't complete that response right now. Please try again."
            yield f"data: {json.dumps({'type': 'token', 'token': full_text})}\n\n"

        full_text = sanitize_model_output(full_text)
        if not full_text.strip():
            full_text = "I processed your request."
            yield f"data: {json.dumps({'type': 'token', 'token': full_text})}\n\n"

        add_message(conversation_id, "assistant", full_text, user_id=user_id)
        record_qa_interaction(query, full_text, intent, modality=modality, user_id=user_id)
        yield f"data: {json.dumps({'type': 'done', 'response': full_text, 'intent': intent, 'sources': rag_sources})}\n\n"

router = RequestRouter()


