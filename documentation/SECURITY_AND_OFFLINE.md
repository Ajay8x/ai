# AJAX AI – Offline Mode & Security Guide

## Offline Capabilities
- **Local Intent Brain:** 102-class ONNX Neural Intent Model (`models/ajax_neural_intent.onnx`, `1,095` vocab) routes English and Hinglish commands locally with zero internet dependency.
- **Local Multilingual RAG:** `paraphrase-multilingual-MiniLM-L12-v2` (384-dim) indexes and retrieves Hindi/English/Hinglish documents locally.
- **Local Storage:** SQLite (`data/ajax_ai.db`) stores conversations, memories, and settings when MongoDB Atlas is unavailable.
- **Local Tools:** Styled/Hindi PDFs, DOCX, XLSX, PPTX, ZIP archives, Duplicate Finder, Calendar/Notes, System Monitor, and Sandboxed Python all work offline.
- **Connectivity Check:** `GET /api/system/connectivity` reports `online`, `ollama_available`, and `recommended_mode` (`online` | `ollama` | `ajax_local`).

## Security Controls
- **Permission Levels:** Destructive tools (`delete_file`, `restore_encrypted_backup`) require explicit user confirmation (`CONFIRM_REQUIRED`).
- **Python Sandbox:** AST validator blocks dangerous imports (`os`, `sys`, `subprocess`, `socket`, etc.) and builtins (`eval`, `exec`, `open`, `input`) when `Sandbox: ON`.
- **Path Traversal Protection:** `/api/generated-docs/{filename}` strictly resolves paths within the allowed output directory.
- **Client-Safe `.exe`:** Frozen client builds disable `/AJAX/admin` and admin settings mutations (`is_client_exe_mode`).
