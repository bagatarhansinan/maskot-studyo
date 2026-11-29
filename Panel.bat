@echo off
setlocal
cd /d "%~dp0"
if not exist "tts\.venv\Scripts\python.exe" (
    call "%~dp0Kurulum.bat"
    exit /b
)
"tts\.venv\Scripts\python.exe" uygulama.py --ac
if errorlevel 1 pause
