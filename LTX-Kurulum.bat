@echo off
cd /d "%~dp0"
if not exist motorlar mkdir motorlar
if not exist "motorlar\LTX-Video\inference.py" git clone https://github.com/Lightricks/LTX-Video.git motorlar\LTX-Video
if errorlevel 1 goto fail
cd motorlar\LTX-Video
if not exist .venv\Scripts\python.exe uv venv --python 3.12 .venv
if errorlevel 1 goto fail
uv pip install --python .venv\Scripts\python.exe torch torchvision --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto fail
uv pip install --python .venv\Scripts\python.exe -e ".[inference]"
if errorlevel 1 goto fail
echo LTX hazir.
pause
exit /b 0
:fail
echo Kurulum tamamlanamadi. Git ve uv kurulu olmali.
pause
exit /b 1
