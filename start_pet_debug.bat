@echo off
REM DesktopPetAI debug launcher. ASCII-only messages to stay codepage-safe.
cd /d "%~dp0"

set "VENV_PY=.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [DesktopPetAI] .venv\Scripts\python.exe not found.
    echo [DesktopPetAI] Please run:
    echo     powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1
    pause
    exit /b 1
)

"%VENV_PY%" --version >nul 2>nul
if errorlevel 1 (
    echo [DesktopPetAI] The Python in .venv cannot run; the venv may be broken.
    echo [DesktopPetAI] Please run:
    echo     powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1
    pause
    exit /b 1
)

echo [DesktopPetAI] Working dir : %CD%
echo [DesktopPetAI] Python      : %VENV_PY%
for /f "delims=" %%v in ('"%VENV_PY%" --version 2^>^&1') do echo [DesktopPetAI] Version     : %%v
echo [DesktopPetAI] Launching main.py ...
echo.

"%VENV_PY%" "%~dp0main.py"

echo.
echo [DesktopPetAI] Program exited.
pause
