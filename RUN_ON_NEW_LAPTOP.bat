@echo off
title EYE Q AI - Setup and Launch
cd /d "%~dp0"

echo ============================================================================
echo   EYE Q AI - Portable Setup ^& Launch (Windows)
echo ============================================================================

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [1/3] Created default .env configuration from .env.example
) else (
    echo [1/3] Using existing .env configuration
)

echo [2/3] Checking/Installing Python dependencies...
python -m pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo [ERROR] Python/pip not found or dependency install failed. Install Python 3.10+ first.
    pause
    exit /b 1
)

echo [3/3] Starting EYE Q AI Command Center...
python START_HERE.py
pause
