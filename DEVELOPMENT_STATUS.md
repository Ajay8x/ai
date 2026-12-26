# AJAX AI – Project Audit & Development Status

> Honest, verified status against the **AJAX AI Ultimate Master Development Prompt** (`c:\Users\Ajaysingh\PROJECT\Ai full 3.0`).  
> Architecture: **FastAPI + Jinja2 + Vanilla JS + PyTorch/ONNX (102 intents) + Sentence-Transformers (`paraphrase-multilingual-MiniLM-L12-v2`) + MongoDB Atlas / SQLite + PyInstaller `.exe` + Vercel**.

---

## Module-by-Module Status

| Module | Implemented & Working | Gaps / Next Incremental Work |
|---|---|---|
| **A. AI Chat Assistant** | Streaming SSE (`process_query_stream`), Chat IDs (`/AJAX/chat/{id}`), Per-Reply IDs + Reply-ID follow-up/PDF resolution, Copy/Regenerate/Like, Rename, Pin, Search, Delete chat, Markdown + Highlight.js, PDF Export (`/api/conversations/{id}/export-pdf`), Markdown Export, Light/Dark themes, Multi-provider (`Gemini`, `FreeLLMAPI`, `Anthropic`, `AJAX Local`), Hindi/English/Hinglish | Chat Folder grouping, Message Edit UI |
| **B. Autonomous AI Agent** | 102-class ONNX Intent Classifier (`1,095` vocab), Multi-step tool-calling loop in `process_query_stream` (up to 3 rounds), Live Antigravity-style tool step pills (`tool_start` / `tool_result`), Permission levels (`SAFE`, `CONFIRM_REQUIRED`), Audit logging | Task cancellation mid-tool-loop UI, Multi-agent handoff UI |
| **C. Document Viewer** | Document upload & management (`/AJAX/documents`), RAG indexing (`pypdf`, `python-docx`, text), GraphRAG knowledge graph (`data/knowledge/graph_db.json`) | In-app multi-tab previewer for XLS/PPTX/images |
| **D. Document Creator** | `DocumentCreator` plugin supporting **9 formats**: Styled + Hindi Unicode PDF (`reportlab.platypus`), DOCX, XLSX, PPTX, TXT, MD, CSV, JSON, HTML + **PDF Merge (`merge_pdfs`), Split (`split_pdf`), Watermark (`watermark_pdf`)** + `/api/generated-docs/{filename}` (local + Vercel `/tmp` + MongoDB cache) | Batch folder converter UI |
| **E. Document Summarizer** | Chunked RAG + GraphRAG Q&A & summaries in English, Hindi, Hinglish, Active Document selector (`Auto`, `None`, or specific doc) | Dedicated `/AJAX/summarizer` batch page |
| **F. Coding Agent** | Dedicated **Coding Agent & IDE (`/AJAX/coder`)** with Project Explorer (`GET /api/code/tree`), safe file reader (`GET /api/code/file`), **Monaco Editor** (with offline textarea fallback), Inline Python Run (`Sandbox: ON/OFF` via `/api/code/run`), and AI Explain / Find Bugs / Refactor / Write Tests | Git commit/diff UI & multi-language runner |
| **G. Web Research Agent** | `search_web` (DuckDuckGo), `search_wikipedia`, `deep_research`, `search_public_apis` | Playwright browser tab automation page |
| **H. Windows PC Assistant** | `get_system_status`, `get_ip_address`, `heartbeat_check`, `search_files`, `read_file`, `delete_file` (`CONFIRM_REQUIRED`), `list_windows`, `focus_window`, `control_volume`, `media_control`, `take_screenshot`, `read_clipboard`, `write_clipboard` | Dedicated `/AJAX/files` manager & Recycle Bin UI |
| **I. Voice Assistant** | ChatGPT-style Voice Conversation Mode (live bar, 5s countdown, chunked TTS, `Stop Voice` while speaking, default OFF on new sessions), Hindi/English/Hinglish | Optional local `faster-whisper` offline STT |
| **J. Productivity Center** | `add_calendar_event`, `list_calendar_events`, `get_startup_briefing`, `save_quick_note`, `read_quick_notes`, `set_timer` | Proactive UI reminder notification banner |
| **K. Advanced Tools & Backup** | `ScreenOCR`, `ScientificCalculator`, `WeatherIntelligence`, `EncryptedBackup` (AES-256 Fernet export/list/restore) | QR generator, ZIP viewer/creator, Duplicate finder |
| **Deployment & Packaging** | Web app (`http://127.0.0.1:8000/AJAX`), Vercel cloud (`https://ajaxai.vercel.app` with `/tmp` + MongoDB doc fallback), Client-safe `.exe` (`AJAX_AI.spec` + `update_exe.bat`) | Dedicated `AJAX_AI_Setup.exe` Inno/NSIS installer |

---

## Completed Recent Milestones
1. Styled + Hindi Unicode PDF engine (`reportlab.platypus` + `Nirmala.ttc`) — commit `b13d2f3`.
2. Per-Chat URL routing (`/AJAX/chat/{id}`), Per-Reply IDs, and Reply-ID resolution — commits `2ccb094`, `f01d377`, `5ea90b4`.
3. Voice Mode & Sandbox default OFF on new sessions — commit `27ac52c`.
4. 102-intent Hinglish ONNX Brain upgrade — commit `3e3643b`.
5. Mobile responsive Chat Studio UI — commit `164396c`.
6. Vercel `/tmp` + MongoDB serverless compatibility — commit `603cae5`.
7. Antigravity multi-step streaming tool loop + live tool pills + 1-click Chat PDF export — commit `6ce0f59`.
8. Chat Rename, Pin (`PATCH /api/conversations/{id}`), Sidebar Chat Search, and PDF Merge / Split / Watermark tools (`merge_pdfs`, `split_pdf`, `watermark_pdf`).
