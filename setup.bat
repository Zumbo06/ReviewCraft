@echo off
title ReviewCraft - Setup
echo ============================================
echo          ReviewCraft Setup
echo ============================================
echo.

:: Check Python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment...
if not exist ".venv" (
    python -m venv .venv
    echo       Virtual environment created.
) else (
    echo       Virtual environment already exists, skipping.
)

echo.
echo [2/3] Installing dependencies...
.venv\Scripts\pip.exe install --upgrade pip >nul 2>&1
.venv\Scripts\pip.exe install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

echo.
echo [3/3] Creating required directories...
if not exist "uploads" mkdir uploads
if not exist "uploads\gallery" mkdir uploads\gallery
if not exist "saved_reviews" mkdir saved_reviews

echo.
echo ============================================
echo   Setup complete! Run 'run.bat' to start.
echo ============================================
pause
