@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Klee Pet - Debug

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment .venv not found.
    echo Please create it first:
    echo     python -m venv .venv
    echo     .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

echo Starting Klee pet (debug mode, close this window to exit)...
".venv\Scripts\python.exe" main.py
echo.
echo Program exited.
pause
