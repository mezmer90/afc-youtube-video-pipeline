@echo off
echo.
echo ============================================================
echo    Quick Start - YouTube Video Pipeline Engine
echo ============================================================
echo.

REM Check if already running
netstat -ano | findstr :5000 | findstr LISTENING >nul
if "%ERRORLEVEL%"=="0" (
    echo [INFO] Server already running!
    echo [OK] Opening browser...
    start http://localhost:5000
    timeout /t 2 /nobreak >nul
    exit
)

echo [INFO] Starting server in background...

start "YouTube Pipeline Server" python app\server.py

echo [OK] Server starting...
echo [INFO] Waiting for initialization...
timeout /t 5 /nobreak >nul

echo [OK] Opening browser to http://localhost:5000
start http://localhost:5000

echo.
echo [OK] Server is running in background
echo [INFO] Use 'stop-server.bat' to stop the server
echo.

timeout /t 3 /nobreak >nul
