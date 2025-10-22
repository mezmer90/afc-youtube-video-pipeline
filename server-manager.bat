@echo off
setlocal enabledelayedexpansion

REM ============================================================
REM YouTube Video Pipeline Engine - Server Manager
REM ============================================================

:MENU
cls
echo.
echo ============================================================
echo    YouTube Video Pipeline Engine - Server Manager
echo ============================================================
echo.
echo    1. Start Server
echo    2. Stop Server
echo    3. Restart Server
echo    4. Check Server Status
echo    5. Start Server and Open Browser
echo    6. View Logs
echo    7. Exit
echo.
echo ============================================================
echo.

set /p choice=Enter your choice (1-7):

if "%choice%"=="1" goto START
if "%choice%"=="2" goto STOP
if "%choice%"=="3" goto RESTART
if "%choice%"=="4" goto STATUS
if "%choice%"=="5" goto START_BROWSER
if "%choice%"=="6" goto LOGS
if "%choice%"=="7" goto EXIT
goto MENU

:START
echo.
echo [INFO] Starting server...
echo.

REM Check if already running
tasklist /FI "IMAGENAME eq python.exe" /FI "WINDOWTITLE eq *server.py*" 2>NUL | find /I /N "python.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo [WARNING] Server appears to be already running!
    echo.
    pause
    goto MENU
)

REM Start server in new window
start "YouTube Pipeline Server" python app\server.py

echo [OK] Server starting in new window...
echo [OK] Dashboard will be available at: http://localhost:5000
echo.
timeout /t 3 /nobreak >nul
goto MENU

:STOP
echo.
echo [INFO] Stopping server...
echo.

REM Kill all Python processes running server.py
for /f "tokens=2" %%i in ('tasklist /FI "IMAGENAME eq python.exe" /FO LIST ^| find "PID:"') do (
    taskkill /PID %%i /F >nul 2>&1
)

echo [OK] Server stopped
echo.
timeout /t 2 /nobreak >nul
goto MENU

:RESTART
echo.
echo [INFO] Restarting server...
echo.

REM Stop first
for /f "tokens=2" %%i in ('tasklist /FI "IMAGENAME eq python.exe" /FO LIST ^| find "PID:"') do (
    taskkill /PID %%i /F >nul 2>&1
)

echo [OK] Server stopped
timeout /t 2 /nobreak >nul

REM Start again
start "YouTube Pipeline Server" python app\server.py

echo [OK] Server restarting in new window...
echo [OK] Dashboard will be available at: http://localhost:5000
echo.
timeout /t 3 /nobreak >nul
goto MENU

:STATUS
echo.
echo [INFO] Checking server status...
echo.

REM Check if port 5000 is in use
netstat -ano | findstr :5000 | findstr LISTENING >nul
if "%ERRORLEVEL%"=="0" (
    echo [OK] Server is RUNNING on port 5000
    echo.

    REM Show process details
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr :5000 ^| findstr LISTENING') do (
        echo Process ID: %%a
        for /f "tokens=*" %%b in ('tasklist /FI "PID eq %%a" /FO LIST ^| find "Image Name:"') do echo %%b
    )

    echo.
    echo Dashboard URL: http://localhost:5000
) else (
    echo [INFO] Server is NOT running
)

echo.
pause
goto MENU

:START_BROWSER
echo.
echo [INFO] Starting server and opening browser...
echo.

REM Check if already running
tasklist /FI "IMAGENAME eq python.exe" /FI "WINDOWTITLE eq *server.py*" 2>NUL | find /I /N "python.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo [INFO] Server already running, just opening browser...
) else (
    REM Start server
    start "YouTube Pipeline Server" python app\server.py
    echo [OK] Server starting...

    REM Wait for server to start
    echo [INFO] Waiting for server to initialize...
    timeout /t 5 /nobreak >nul
)

REM Open browser
echo [OK] Opening browser...
start http://localhost:5000

echo.
echo [OK] Browser opened to http://localhost:5000
echo.
timeout /t 2 /nobreak >nul
goto MENU

:LOGS
echo.
echo ============================================================
echo    Log Files Viewer
echo ============================================================
echo.
echo    1. View API Logs (api.log)
echo    2. View Error Logs (errors.log)
echo    3. View Today's Main Logs (app_YYYY-MM-DD.log)
echo    4. Open Logs Folder
echo    5. Back to Main Menu
echo.

set /p logchoice=Enter your choice (1-5):

if "%logchoice%"=="1" (
    if exist logs\api.log (
        type logs\api.log | more
    ) else (
        echo [INFO] No API logs found
    )
    pause
    goto LOGS
)

if "%logchoice%"=="2" (
    if exist logs\errors.log (
        type logs\errors.log | more
    ) else (
        echo [INFO] No error logs found
    )
    pause
    goto LOGS
)

if "%logchoice%"=="3" (
    REM Get today's date in YYYY-MM-DD format
    for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /value') do set datetime=%%I
    set today=%datetime:~0,4%-%datetime:~4,2%-%datetime:~6,2%

    if exist logs\app_%today%.log (
        type logs\app_%today%.log | more
    ) else (
        echo [INFO] No logs found for today (%today%)
        echo [INFO] Available log files:
        dir /b logs\app_*.log 2>nul
    )
    pause
    goto LOGS
)

if "%logchoice%"=="4" (
    if exist logs (
        start explorer logs
    ) else (
        echo [INFO] Logs folder not found
    )
    timeout /t 2 /nobreak >nul
    goto LOGS
)

if "%logchoice%"=="5" goto MENU
goto LOGS

:EXIT
echo.
echo [INFO] Exiting...
echo.

REM Ask if user wants to stop server
set /p stopserver=Stop the server before exiting? (y/n):
if /i "%stopserver%"=="y" (
    echo [INFO] Stopping server...
    for /f "tokens=2" %%i in ('tasklist /FI "IMAGENAME eq python.exe" /FO LIST ^| find "PID:"') do (
        taskkill /PID %%i /F >nul 2>&1
    )
    echo [OK] Server stopped
)

echo.
echo Goodbye!
timeout /t 2 /nobreak >nul
exit

endlocal
