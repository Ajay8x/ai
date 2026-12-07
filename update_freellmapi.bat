@echo off
setlocal

cd /d "%~dp0..\freellmapi"
title Update FreeLLMAPI

echo Pulling latest changes from GitHub...
git -c http.sslBackend=openssl pull

echo.
echo Installing any new dependencies...
call npm install --no-audit --no-fund

echo.
echo Done!
pause
endlocal
