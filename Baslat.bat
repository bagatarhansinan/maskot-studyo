@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
if errorlevel 1 goto klasor_hatasi

if exist "Maskot Studio.exe" (
    start "" "%~dp0Maskot Studio.exe"
    if errorlevel 1 goto baslatma_hatasi
    exit /b 0
)

if not exist "uygulama.py" goto paket_hatasi
set "python=tts\.venv\Scripts\python.exe"
set "kurulum_bekliyor=tts\.venv\maskot-kurulum-bekliyor"
if not exist "%python%" goto kurulum
if exist "%kurulum_bekliyor%" goto kurulum
goto panel

:kurulum
if not exist "Kurulum.bat" goto paket_hatasi
echo Maskot Studyo ilk kurulum
echo   1^) Tam kurulum - NVIDIA ekran karti ve yerel seslendirme
echo   2^) Hafif kurulum - CPU altyazi ve Gemini seslendirme
set "kurulum_turu="
choice /c 12 /n /m "Secimin (1/2): "
if errorlevel 3 goto baslatma_hatasi
if not errorlevel 1 exit /b 1
if errorlevel 2 set "kurulum_turu=-Bulut"

if not exist "tts\.venv\." mkdir "tts\.venv"
if not exist "tts\.venv\." goto klasor_hatasi
type nul > "%kurulum_bekliyor%"
if errorlevel 1 goto klasor_hatasi
call ".\Kurulum.bat" -PanelAcma %kurulum_turu%
set "sonuc=%errorlevel%"
if not "%sonuc%"=="0" exit /b %sonuc%
if not exist "%python%" goto baslatma_hatasi
del "%kurulum_bekliyor%"
if exist "%kurulum_bekliyor%" goto klasor_hatasi

:panel
"%python%" -B -u "%~dp0uygulama.py" --ac
set "sonuc=%errorlevel%"
if "%sonuc%"=="0" exit /b 0
echo Panel hata kodu %sonuc% ile kapandi.
echo Kurulum yarida kaldiysa Kurulum.bat'i ayni kurulum turuyle yeniden calistir.
pause
exit /b %sonuc%

:paket_hatasi
echo Uygulama veya kurulum dosyasi eksik. ZIP'in tamamini bir klasore cikar.
goto hata

:klasor_hatasi
echo Proje klasorune erisilemedi veya yazilamadi. ZIP'i yazilabilir bir klasore cikar.
goto hata

:baslatma_hatasi
echo Maskot Studyo baslatilamadi. Kurulum ciktilarini kontrol et.

:hata
pause
exit /b 1
