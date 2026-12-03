@echo off
setlocal
cd /d "%~dp0"
set "ek=%*"
if "%ek%"=="" (
    echo Maskot Studyo kurulumu
    echo   1^) Tam kurulum: yerel ses, gorsel ve video ^(NVIDIA ekran karti, birkac GB indirme^)
    echo   2^) Hafif kurulum: ekran karti gerekmez, ses ve video bulutta ^(API anahtari gerekir^)
    choice /c 12 /n /m "Secimin (1/2): "
    if errorlevel 2 set "ek=-Bulut"
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0kurulum.ps1" %ek%
set "sonuc=%ERRORLEVEL%"
if not "%sonuc%"=="0" pause
exit /b %sonuc%
