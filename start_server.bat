@echo off
title LinkedIn Monitoring System Launcher
:: Force UTF-8 codepage for console output
chcp 65001 >nul
:: Ensure we run in the directory of the batch file
cd /d "%~dp0"
cls

echo =======================================================
echo [START] LINKEDIN CAREER MONITORING SYSTEM SETUP
echo =======================================================
echo.

:: 1. Verify Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not added to your Windows PATH.
    echo Please download and install Python 3.8+ before running this system.
    echo.
    pause
    exit /b
)

:: 2. Setup .env file if it doesn't exist
if not exist .env (
    echo [SETUP] No configuration file .env found.
    echo Please enter the Make.com Webhook URL Flow 2 where qualifying
    echo candidates should be sent.
    echo.
    set /p WEBHOOK_URL="Make.com Webhook URL: "
    
    rem Remove quotes if entered by user
    set WEBHOOK_URL=###%WEBHOOK_URL%###
    set WEBHOOK_URL=%WEBHOOK_URL:"=%
    set WEBHOOK_URL=%WEBHOOK_URL:###=%
    
    echo MAKE_WEBHOOK_URL=%WEBHOOK_URL% > .env
    echo.
    echo [SUCCESS] Configuration saved to .env file!
    echo.
)

:: Check for virtual environment and activate if present
if exist .venv\Scripts\activate.bat (
    echo [ENV] Activating virtual environment .venv...
    call .venv\Scripts\activate.bat
) else if exist venv\Scripts\activate.bat (
    echo [ENV] Activating virtual environment venv...
    call venv\Scripts\activate.bat
)

:: 3. Check and Install Python Dependencies
echo [DEP] Checking Python dependencies...
python -c "import flask, playwright, bs4, lxml" >nul 2>&1
if %errorlevel% neq 0 (
    echo [DEP] Installing missing Python dependencies...
    python -m pip install playwright beautifulsoup4 lxml flask
    if %errorlevel% neq 0 (
        echo [WARNING] Failed to install pip dependencies. Proceeding anyway...
    )
    echo [DEP] Installing Playwright browser binaries...
    python -m playwright install chromium
    if %errorlevel% neq 0 (
        echo [WARNING] Failed to install Playwright Chromium. Proceeding anyway...
    )
) else (
    echo [DEP] All Python dependencies are already installed.
)
echo.

:: 4. Start the Flask Monitoring Server
echo [LAUNCH] Starting Flask monitoring server on port 5000...
start "LinkedIn Monitoring Server" /d "%~dp0" cmd /k "set \"PYTHONIOENCODING=utf-8\" && python server.py"

:: Wait 2 seconds for server boot-up
timeout /t 2 /nobreak >nul

:: 5. Check and Start ngrok
ngrok --version >nul 2>&1
if %errorlevel% equ 0 (
    echo [TUNNEL] Starting ngrok tunnel on port 5000...
    start "ngrok Tunnel" /d "%~dp0" cmd /k "ngrok http 5000"
    echo.
    echo =======================================================
    echo === SETUP COMPLETE AND PIPELINE LAUNCHED! ===
    echo =======================================================
    echo  1. The Webhook server is running in one window.
    echo  2. The ngrok tunnel is running in the other window.
    echo  3. Copy your secure HTTPS URL from the ngrok window,
    echo     append /start-monitoring at the end, and paste in Make.com!
    echo =======================================================
) else (
    echo.
    echo -------------------------------------------------------
    echo [WARNING] ngrok is not found on your Windows PATH.
    echo -------------------------------------------------------
    echo  The server has started successfully, but you must 
    echo  start ngrok manually in another terminal window by running:
    echo     ngrok http 5000
    echo -------------------------------------------------------
)
echo.
echo Press any key to close this launcher console.
echo (The background server and tunnel will continue running!)
pause >nul
