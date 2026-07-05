@echo off
REM DesktopPetAI silent launcher. ASCII-only messages to stay codepage-safe.
cd /d "%~dp0"

set "VENV_PYW=.venv\Scripts\pythonw.exe"
set "VENV_PY=.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [DesktopPetAI] .venv not found.
    echo [DesktopPetAI] Please run:
    echo     powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1
    pause
    exit /b 1
)

if exist "%VENV_PYW%" (
    start "" "%VENV_PYW%" "%~dp0main.py"
    exit /b 0
)

echo [DesktopPetAI] pythonw.exe not found; falling back to python.exe (a console window will appear).
echo [DesktopPetAI] To fix, run:
echo     powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1
start "" "%VENV_PY%" "%~dp0main.py"
exit /b 0
