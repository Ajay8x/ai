# AJAX AI – Troubleshooting

- **`Gemini AI is currently unavailable` / `503`:** Verify `GEMINI_API_KEY` in `.env` (or Vercel Environment Variables), or configure `FreeLLMAPI` (`http://localhost:5173`) in `/AJAX/settings`.
- **`FreeLLMAPI` returns `401 Invalid API key`:** After moving or resetting `freellmapi`, copy the fresh Unified API Key from `http://localhost:5173` into `/AJAX/settings`.
- **Python `input()` blocked in Chat:** Click `Sandbox: OFF` in the Chat header before running interactive scripts.
- **PDF download 404 on Vercel:** Ensure `MONGODB_URI` is set in Vercel Environment Variables so `/api/generated-docs/{filename}` can serve files across serverless instances.
- **Pytest `pyarrow` access violation on Windows Python 3.13:** Run with `$env:RAG_EMBEDDING_PROVIDER="auto"`.
