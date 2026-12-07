@echo off
setlocal

cd /d "%~dp0"
title Update & Rebuild AJAX AI EXE

echo [1/4] Stopping any running AJAX_AI.exe...
taskkill /F /IM AJAX_AI.exe /T >nul 2>&1

echo [2/4] Pulling latest code from origin/main (if clean)...
git pull --ff-only origin main

echo [3/4] Installing/updating required Python packages...
python -m pip install -q pyinstaller

echo [4/4] Rebuilding dist\AJAX_AI\AJAX_AI.exe (Client-Safe, No Admin)...
call "%~dp0build_ajax_ai.bat"

endlocal
