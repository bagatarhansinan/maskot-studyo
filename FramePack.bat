@echo off
setlocal
cd /d "%~dp0motorlar\FramePack" || exit /b 1
if not exist ".venv\Scripts\python.exe" uv venv --python 3.10 .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -c "import torch, torchvision, torchaudio; assert torch.cuda.is_available()" >nul 2>&1
if errorlevel 1 (
  uv pip install --python .venv\Scripts\python.exe torch==2.6.0 torchvision==0.21.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu126
  if errorlevel 1 goto fail
)
uv pip install --python .venv\Scripts\python.exe -r requirements.txt "huggingface-hub<1"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" demo_gradio.py --server 127.0.0.1 --port 7862 --inbrowser
if not errorlevel 1 exit /b 0
:fail
echo FramePack baslatilamadi. Ayrintilar yukarida.
pause
exit /b 1
