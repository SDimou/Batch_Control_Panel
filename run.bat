@echo off
title Batch Control Panel Launcher
echo ===================================================
echo            Batch Control Panel Launcher
echo ===================================================
echo.

:: Check for Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found in your system PATH.
    echo Please install Python and add it to your environment variables.
    pause
    exit /b
)

echo [INFO] Python found. Installing dependencies...
echo.
python -m pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo [WARNING] Dependencies installation failed. 
    echo Trying with --user privilege...
    python -m pip install --user -r requirements.txt
)

echo.
echo [INFO] Dependencies installed/checked successfully.
echo.
echo ===================================================
echo  Starting Batch Control Panel Server...
echo  Local access:   http://localhost:8050
echo  Network access: http://[PC_IP_ADDRESS]:8050
echo  Press Ctrl+C in this window to stop the server.
echo ===================================================
echo.

python server.py

pause
