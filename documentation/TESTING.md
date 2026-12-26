# AJAX AI – Testing Guide

## Running the Automated Test Suite
```powershell
$env:RAG_EMBEDDING_PROVIDER="auto"
python -m pytest -q --tb=short
```
*(Setting `RAG_EMBEDDING_PROVIDER=auto` during pytest avoids `pyarrow`/`datasets` DLL collisions with `torch`/`onnxruntime` on Windows Python 3.13.)*

## Test Files
- `tests/test_ajax.py` — Core API & router tests
- `tests/test_benchmark.py` — Intent classifier latency & accuracy
- `tests/test_chat_rag_upload.py` — RAG document upload & retrieval
- `tests/test_code_runner.py` — Python sandbox & runner service
- `tests/test_feedback_store.py` — Like/feedback persistence
- `tests/test_graph_rag.py` — Knowledge graph indexing & traversal
- `tests/test_intent_merge.py` — 102-intent catalog & boundary checks
- `tests/test_model_formats.py` — ONNX/PyTorch parity
- `tests/test_settings.py` — Auth, settings, and chat UI checks
- `tests/test_jarvis_plugins.py` — Styled/Hindi PDF, PDF Merge/Split/Watermark, ZIP, Duplicate Finder, SandboxPython, Chat Rename/Pin, Connectivity & Alerts
