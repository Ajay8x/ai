@echo off
setlocal
cd /d "%~dp0"

echo [AJAX] Training the next 250 records on CPU...
python training\finetune_lora_batches_cpu.py ^
  --model-path models\training-base\qwen2.5-0.5b-instruct ^
  --dataset data\finetune\chat_dataset.jsonl ^
  --output-dir models\adapters\ajax_chat_core_lora ^
  --batch-records 250 ^
  --batches-per-run 1 ^
  --epochs-per-batch 1

if errorlevel 1 (
  echo [AJAX] LoRA training failed.
  pause
  exit /b 1
)

echo [AJAX] 250-record batch saved. Run this file again for the next batch.
pause
