# AJAX AI 5.0 ⚡

AJAX AI 5.0 is a **RAG-first autonomous assistant** built with **FastAPI**, **Google Gemini (2.5 Flash Lite)**, **MongoDB Atlas**, **Cloudinary**, **GraphRAG**, and **ONNX/PyTorch Neural Intent Routing**, ready for both local execution and **Vercel serverless deployment**.

## What is included

- **Document RAG & Knowledge Base:** Upload `.txt`, `.md`, `.py`, `.json`, `.csv`, `.yaml`, `.yml`, `.html`, `.js`, `.ts`, `.css`, `.pdf`, or `.docx` files directly from the Chat paperclip or **Documents & RAG**. Files are backed up to **Cloudinary**, chunked, and indexed in **MongoDB Atlas** (with SQLite fallback) for source-grounded Q&A.
- **Google Gemini + Local Fallback Brain:** Powered by the native Google Generative Language REST API (`gemini-2.5-flash-lite`) with automatic cascade to the built-in local conversational/code engine if offline.
- **Merged Neural Intent Router (92 Classes):** ONNX Runtime (`models/ajax_neural_intent.onnx`) with PyTorch `.pt` fallback for fast, deterministic routing across English, Hindi, and Hinglish queries.
- **Search-Guided GraphRAG:** Multi-hop NetworkX knowledge graph + MeiliSearch / in-memory BM25 hybrid retrieval.
- **Cross-Session Memory:** Persistent user facts and conversation history stored in **MongoDB Atlas** (`ALLOW_SQLITE_FALLBACK=true` for offline/serverless failover).
- **Interactive Multi-Page UI:** Dashboard, Chat Studio (SSE streaming), Brain & GraphRAG Topology, Intent Catalog, Memory Manager, Documents & RAG, System Diagnostics, Settings, and Admin Panel.
- **System & Web Tools:** Live DuckDuckGo + Wikipedia web search, calculator, weather, file tools, reminders, and guarded OS commands.

## RAG document workflow

1. Open `/AJAX/chat` and click the **📎 paperclip**, or open **Documents & RAG** (`/AJAX/documents`) from the sidebar.
2. Upload a supported file (up to **15 MB**).
3. The backend backs up the file to **Cloudinary** (when configured) and indexes all chunks into your authenticated user RAG scope.
4. Ask any question in Chat — relevant passages are retrieved and injected into Gemini's grounded context with source citations.

## Configuration (`.env`)

Copy `.env.example` to `.env` (or configure Environment Variables in Vercel):

```env
DEFAULT_LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash-lite

DATABASE_TYPE=mongodb
MONGODB_URI=your_mongodb_atlas_uri
MONGODB_DB=ajax_ai
ALLOW_SQLITE_FALLBACK=true

CLOUD_NAME=your_cloudinary_name
CLOUD_API_KEY=your_cloudinary_key
CLOUD_API_SECRET=your_cloudinary_secret
```

## Start from source

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Start the web server:

```powershell
python main.py --port 8000
```

Other modes:

```powershell
python main.py --no-browser --port 8000
python main.py --cli
python main.py --voice
python main.py --diagnostics
```

On Windows, double-click [`start_ajax_ai.bat`](start_ajax_ai.bat) to start and [`kill_ajax_ai.bat`](kill_ajax_ai.bat) to stop.

## Vercel Serverless Deployment

This repository includes [`vercel.json`](vercel.json), [`.vercelignore`](.vercelignore), and [`api/index.py`](api/index.py) configured for `@vercel/python` (Python 3.11). Set your `.env` secrets in **Vercel Project Settings → Environment Variables** before deploying.

## Validation

Run the automated test suite:

```powershell
python -m unittest discover -s tests -v
```

[![Architecture diagram](https://gitdiagram.com/diagram-badge.svg)](https://gitdiagram.com/ajay8x/ai?utm_source=readme&utm_medium=badge)

## Project layout

```text
Ai full 3.0/
├── main.py                     # Web, CLI, voice, and diagnostics entry point
├── api/
│   ├── index.py                # Vercel serverless ASGI entrypoint
│   └── server.py               # FastAPI app, middleware, and router setup
├── controllers/                # MVC FastAPI route controllers
├── views/templates/            # Jinja2 HTML pages (v5.0 UI)
├── frontend/                   # Static CSS/JS assets
├── ai/
│   ├── llm/                    # Native Gemini REST provider + fallback engine
│   ├── neural/                 # ONNX/PyTorch 92-class intent classifier
│   └── rag/                    # Document loader, vector store, and GraphRAG
├── database/                   # MongoDB Atlas + SQLite fallback driver & CRUD
├── models/                     # ONNX/PyTorch intent weights & schemas
├── data/                       # Intent corpus & runtime data
├── tests/                      # Automated regression tests
├── vercel.json                 # Vercel routing & includeFiles config
└── .vercelignore               # Serverless bundle exclusions
```
