@echo off
title Interview Copilot

:: Activate virtual environment
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
) else (
    echo ERROR: venv not found. Run setup.bat first.
    pause
    exit /b 1
)

:: Check .env exists and has keys
if not exist ".env" (
    echo ERROR: .env not found. Run setup.bat first.
    pause
    exit /b 1
)

echo.
echo  ============================================================
echo   Interview Copilot — Starting...
echo  ============================================================
echo.
echo  The ghost overlay will appear top-right.
echo  Control panel will open in your browser.
echo.
echo  Hotkeys:
echo    Ctrl+Alt+G  =  Toggle overlay visibility
echo    Ctrl+Alt+P  =  Pause / Resume
echo    Ctrl+Alt+C  =  Clear context
echo.
echo  Close this window to quit.
echo  ============================================================
echo.

python src\main.py
