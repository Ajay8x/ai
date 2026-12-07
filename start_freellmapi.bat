@echo off
setlocal

cd /d "%~dp0..\freellmapi"
title FreeLLMAPI Server

echo Starting FreeLLMAPI...
echo Dashboard: http://localhost:5173
echo API:       http://localhost:3001/v1
echo.

call npm run dev

if errorlevel 1 (
    echo.
    echo FreeLLMAPI could not start. Check the error above.
    pause
)

endlocal
