@echo off
setlocal
cd /d "%~dp0"

echo [AJAX] Merging LoRA adapter into a separate Hugging Face model...
python training\merge_lora_adapter.py ^
  --base-model models\training-base\qwen2.5-0.5b-instruct ^
  --adapter-dir models\adapters\ajax_chat_core_lora ^
  --output-dir models\finetuned\ajax_chat_core_hf

if errorlevel 1 (
  echo [AJAX] LoRA merge failed.
  pause
  exit /b 1
)

echo [AJAX] Merge completed. Convert the merged folder to GGUF before using it in the app.
pause
