# AJAX AI – Installation & Setup Guide

## Prerequisites
- Python 3.11+ (3.13 supported locally; Vercel uses 3.11)
- Optional: Node.js 18+ (for FreeLLMAPI proxy)
- Optional: Ollama (`http://localhost:11434`) for local GGUF inference

## Local Setup
```bash
git clone https://github.com/Ajay8x/ai.git
cd "Ai full 3.0"
pip install -r requirements.txt
cp .env.example .env
```

Set your keys in `.env`:
- `GEMINI_API_KEY`: Google AI Studio key (`AIza...`)
- `MONGODB_URI`: Optional MongoDB Atlas URI (falls back to local SQLite `data/ajax_ai.db` if omitted)

## Running Locally
- **AJAX AI Server:** `python main.py` → `http://127.0.0.1:8000/AJAX`
- **FreeLLMAPI Companion:** `start_freellmapi.bat` → `http://localhost:3001/v1` (Dashboard `http://localhost:5173`)
- **Build Client EXE:** `update_exe.bat` (creates client-safe `dist\AJAX_AI\AJAX_AI.exe` without admin controls)
