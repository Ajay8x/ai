@echo off
setlocal
title Stop AJAX Code Runner
echo Stopping the standalone code runner...
for /f "tokens=5" %%P in ('netstat -ano ^| findstr ":8001" ^| findstr "LISTENING"') do taskkill /F /PID %%P >nul 2>&1
echo Code runner stopped if it was running.
pause
endlocal
