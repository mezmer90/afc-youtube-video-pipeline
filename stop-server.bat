@echo off
echo.
echo ============================================================
echo    Stopping YouTube Video Pipeline Engine
echo ============================================================
echo.

echo [INFO] Stopping all Python server processes...

for /f "tokens=2" %%i in ('tasklist /FI "IMAGENAME eq python.exe" /FO LIST ^| find "PID:"') do (
    taskkill /PID %%i /F >nul 2>&1
)

echo [OK] Server stopped
echo.

timeout /t 2 /nobreak >nul
