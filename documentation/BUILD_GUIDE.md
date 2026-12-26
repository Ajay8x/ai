# AJAX AI – Build & Packaging Guide

## Client Windows EXE (PyInstaller)
Run `update_exe.bat` (or `build_ajax_ai.bat`) from the project root:
- Uses `AJAX_AI.spec` with `--noconfirm`
- Outputs `dist\AJAX_AI\AJAX_AI.exe`
- Automatically runs in client-safe mode (`is_client_exe_mode = True`, disabling `/AJAX/admin` in frozen builds).

## Neural Intent Model Retraining
```bash
python -c "from training.train import train_from_sources; train_from_sources()"
```
Trains `models/ajax_neural_intent.pt` and exports `models/ajax_neural_intent.onnx` + `models/vocab_metadata.json`.

## Vercel Cloud Deployment
Push to `origin/main` on GitHub. `vercel.json` builds `api/index.py` with Python 3.11 and routes all traffic to FastAPI. Writable plugin outputs automatically route to `/tmp` + MongoDB `generated_docs` fallback.
