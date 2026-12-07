@echo off
setlocal

cd /d "%~dp0"

echo Starting FreeLLMAPI in a new window...
start "FreeLLMAPI Server" cmd /c "%~dp0start_freellmapi.bat"

timeout /t 2 /nobreak >nul

echo Starting AJAX AI...
call "%~dp0start_ajax_ai.bat"

endlocal
