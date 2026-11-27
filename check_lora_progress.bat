@echo off
setlocal
cd /d "%~dp0"
python training\lora_progress.py --output-dir models\adapters\ajax_chat_core_lora --batch-records 250
pause
endlocal
