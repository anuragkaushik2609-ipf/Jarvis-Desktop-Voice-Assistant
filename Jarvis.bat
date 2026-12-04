@echo off
title Jarvis Desktop Voice Assistant
rem Double-click launcher: runs Jarvis with the project's virtual environment.
set "ROOT=%~dp0"
if not exist "%ROOT%.venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found.
    echo Create it first:  python -m venv .venv
    echo Then install:     pip install -r requirements.txt
    pause
    exit /b 1
)
cd /d "%ROOT%Jarvis"
"%ROOT%.venv\Scripts\python.exe" jarvis.py
echo.
echo Jarvis stopped.
pause
