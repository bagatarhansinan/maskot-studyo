# VoxCPM2 kurulumu: her adımda indirilen MB, toplam boyut ve kalan süre canlı görünür.
$ErrorActionPreference = "Stop"
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

Write-Host "`n=== 1/3 PyTorch (CUDA 12.8) ===" -ForegroundColor Cyan
& $py -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128 --progress-bar on
if ($LASTEXITCODE) { throw "PyTorch kurulamadi" }

Write-Host "`n=== 2/3 voxcpm paketi ===" -ForegroundColor Cyan
& $py -m pip install voxcpm --progress-bar on
if ($LASTEXITCODE) { throw "voxcpm kurulamadi" }

Write-Host "`n=== 3/3 VoxCPM2 modeli (Hugging Face) ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot ".venv\Scripts\hf.exe") download openbmb/VoxCPM2
if ($LASTEXITCODE) { throw "Model indirilemedi" }

Write-Host "`n=== Deneme okutuluyor ===" -ForegroundColor Cyan
& $py (Join-Path $PSScriptRoot "deneme.py")
