@echo off
setlocal
cd /d "%~dp0"
title AJAX Code Runner
echo Starting AJAX Code Runner using CODE_RUNNER_HOST/CODE_RUNNER_PORT from .env
echo Keep this window open while using the Run button.
echo.
python code_runner_service.py
if errorlevel 1 pause
endlocal
