@echo off
setlocal
title Building J.A.R.V.I.S. Windows EXE

echo ========================================================
echo   J.A.R.V.I.S. Desktop HUD - Windows EXE Builder
echo ========================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

if not exist ".venv" (
    echo [1/4] Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo [2/4] Installing dependencies + PyInstaller...
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller

echo [3/4] Generating Arc Reactor icon...
python -m jarvis.icon_gen

echo [4/4] Compiling dist\JARVIS.exe ...
pyinstaller --clean --noconfirm jarvis.spec

if exist "dist\JARVIS.exe" (
    echo.
    echo ========================================================
    echo   SUCCESS! Built: dist\JARVIS.exe
    echo ========================================================
) else (
    echo [ERROR] Build failed. Check output above.
)

pause
