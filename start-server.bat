@echo off
echo.
echo ============================================================
echo    Starting YouTube Video Pipeline Engine
echo ============================================================
echo.

REM Check if already running
netstat -ano | findstr :5000 | findstr LISTENING >nul
if "%ERRORLEVEL%"=="0" (
    echo [WARNING] Server already running on port 5000!
    echo [INFO] Opening browser...
    start http://localhost:5000
    timeout /t 2 /nobreak >nul
    exit
)

echo [INFO] Starting server...
echo.

REM Start server in this window
python app\server.py

pause
