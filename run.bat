@echo off
title AI Ticket Management System
echo ============================================
echo   AI Ticket Management System - Setup ^& Run
echo ============================================
echo.

:: Navigate to project directory
cd /d "%~dp0"

:: Check if Python is installed
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo         Please install Python 3.10+ from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment (if not exists)...
if not exist "venv" (
    python -m venv venv
    echo       Virtual environment created.
) else (
    echo       Virtual environment already exists, skipping.
)

:: Activate the virtual environment
call venv\Scripts\activate.bat

echo [2/3] Installing dependencies...
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to install dependencies. Check requirements.txt
    pause
    exit /b 1
)
echo       All dependencies installed successfully.

echo [3/3] Starting the server...
echo.
echo ============================================
echo   Server starting at http://localhost:8000
echo   Frontend at   http://localhost:8000/login.html
echo   Press Ctrl+C to stop the server
echo ============================================
echo.

python -m backend.main
pause
