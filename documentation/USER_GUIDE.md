# AJAX AI – User Guide

1. **Login / Demo:** Open `http://127.0.0.1:8000/AJAX` (or `https://ajaxai.vercel.app`). Sign in or click **Demo Login**.
2. **Chat Studio (`/AJAX/chat`):**
   - Each chat has a unique URL (`/AJAX/chat/<conv_id>`) and copyable **Chat ID**.
   - Every message and reply has a clickable **Reply ID** (`#rep_...`) — you can reference it directly (e.g., `rep_xxx isi ka pdf banao`).
   - Use **Search**, **Pin (`📌`)**, **Rename (`✏️`)**, and **Delete (`✕`)** in the Recent Sessions sidebar.
   - Export any conversation as **PDF**, **Word (.docx)**, or **Markdown**.
3. **Voice & Sandbox:** Both default to **OFF** on every new session. Toggle `Sandbox: ON/OFF` for Python `input()` scripts, and use `Stop Voice` while AI is speaking.
4. **Documents & RAG:** Upload PDF/DOCX/TXT in `/AJAX/documents` and choose `Auto`, `None`, or a specific document in Chat.
