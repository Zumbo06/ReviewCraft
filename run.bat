@echo off
title ReviewCraft
echo ============================================
echo          ReviewCraft
echo ============================================
echo.

:: Check virtual environment exists
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found.
    echo Please run setup.bat first.
    pause
    exit /b 1
)

echo Starting ReviewCraft on http://localhost:8080 ...
echo Press Ctrl+C to stop the server.
echo.
.venv\Scripts\python.exe main.py
pause
