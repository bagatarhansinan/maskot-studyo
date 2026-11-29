@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0kurulum.ps1" %*
set "sonuc=%ERRORLEVEL%"
if not "%sonuc%"=="0" pause
exit /b %sonuc%
