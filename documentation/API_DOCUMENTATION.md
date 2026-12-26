# AJAX AI – API Documentation

## Authentication
- `POST /api/auth/login` — Email/password login (sets HttpOnly session cookie + bearer token)
- `POST /api/auth/demo-login` — Creates an isolated demo account
- `GET /api/auth/me` — Current user identity & role
- `POST /api/auth/api-token` — Issue personal API token for `.exe` / external clients

## Chat & Conversations
- `POST /api/chat` — Synchronous chat + tool execution
- `POST /api/chat/stream` — SSE streaming with live `tool_start`, `tool_result`, `token`, `done` events
- `GET /api/conversations` — List user sessions (pinned first)
- `GET /api/conversations/{conv_id}` — Fetch message history
- `PATCH /api/conversations/{conv_id}` — Rename (`title`) or pin (`is_pinned`)
- `DELETE /api/conversations/{conv_id}` — Delete session
- `POST /api/conversations/{conv_id}/export-pdf` — Export conversation as styled PDF

## Documents, Code & System
- `GET /api/generated-docs/{filename}` — Download generated PDF, DOCX, XLSX, PPTX, ZIP, etc.
- `POST /api/code/run` — Execute Python (`sandbox: true` or `false`)
- `GET /api/system/connectivity` — Online status, Ollama models, recommended mode
- `GET /api/system/alerts` — Proactive calendar reminders & CPU/RAM/Disk alerts
- `GET /api/settings` / `POST /api/settings` — Read/update LLM provider & runtime settings
