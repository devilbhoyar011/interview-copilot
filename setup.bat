@echo off
setlocal enabledelayedexpansion
title Interview Copilot — Setup

echo.
echo  ============================================================
echo   Interview Copilot — Windows Setup
echo  ============================================================
echo.

:: ── Check Python ─────────────────────────────────────────────────────────────
echo [1/6] Checking Python version...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ERROR: Python not found.
    echo  Please install Python 3.10+ from https://python.org
    echo  Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo  Found Python %PYVER%

:: ── Check pip ─────────────────────────────────────────────────────────────────
echo [2/6] Checking pip...
pip --version >nul 2>&1
if errorlevel 1 (
    echo  Installing pip...
    python -m ensurepip --upgrade
)

:: ── Create venv ───────────────────────────────────────────────────────────────
echo [3/6] Creating virtual environment...
if not exist "venv" (
    python -m venv venv
    echo  Virtual environment created.
) else (
    echo  Virtual environment already exists.
)

:: ── Activate venv ─────────────────────────────────────────────────────────────
echo [4/6] Activating virtual environment...
call venv\Scripts\activate.bat

:: ── Install dependencies ──────────────────────────────────────────────────────
echo [5/6] Installing dependencies (this may take 2-3 minutes)...
pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo.
    echo  ERROR: Dependency installation failed.
    echo  Check your internet connection and try again.
    pause
    exit /b 1
)
echo  All dependencies installed.

:: ── Create .env if not exists ─────────────────────────────────────────────────
echo [6/6] Setting up configuration...
if not exist ".env" (
    copy .env.example .env >nul
    echo.
    echo  ============================================================
    echo   ACTION REQUIRED: Edit .env with your API keys
    echo  ============================================================
    echo.
    echo  Opening .env in Notepad...
    echo  Fill in:
    echo    DEEPGRAM_API_KEY  - from https://console.deepgram.com
    echo    OPENAI_API_KEY    - from https://platform.openai.com
    echo.
    start notepad .env
    echo.
    echo  After saving .env, run:  start.bat
    pause
) else (
    echo  .env already configured.
    echo.
    echo  ============================================================
    echo   Setup complete! Run start.bat to launch.
    echo  ============================================================
    echo.
    pause
)
