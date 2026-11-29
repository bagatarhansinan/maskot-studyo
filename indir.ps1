# Stüdyonun kalan parçalarını indirir. Her adımda inen miktar, toplam ve hız canlı görünür.
# Yarıda kesilirse yeniden çalıştır: Hugging Face indirmeleri kaldığı yerden devam eder.
$ErrorActionPreference = "Stop"
$kok = $PSScriptRoot
$hf = Join-Path $kok "tts\.venv\Scripts\hf.exe"
$py = Join-Path $kok "tts\.venv\Scripts\python.exe"

Write-Host "`n=== 1/5 uv (Python ortam kurucu) ===" -ForegroundColor Cyan
winget install --id astral-sh.uv -e --accept-source-agreements --accept-package-agreements
# winget "zaten kurulu" derse de hata kodu döner; o yüzden kontrol yok

Write-Host "`n=== 2/5 faster-whisper + large-v3-turbo (~1,5 GB, altyazi ve telaffuz kontrolu) ===" -ForegroundColor Cyan
& $py -m pip install faster-whisper --progress-bar on
if ($LASTEXITCODE) { throw "faster-whisper kurulamadi" }
& $hf download deepdml/faster-whisper-large-v3-turbo-ct2
if ($LASTEXITCODE) { throw "Whisper modeli inmedi" }

Write-Host "`n=== 3/5 FLUX.2 klein 4B (~15 GB, gorseller) ===" -ForegroundColor Cyan
# tek dosyalik kopya (flux-2-klein-4b.safetensors) diffusers klasorunun aynisi, 7 GB tasarruf
& $hf download black-forest-labs/FLUX.2-klein-4B --exclude "flux-2-klein-4b.safetensors"
if ($LASTEXITCODE) { throw "FLUX.2 klein inmedi" }

Write-Host "`n=== 4/5 ACE-Step 1.5 kodu ===" -ForegroundColor Cyan
$muzik = Join-Path $kok "music_gen\ACE-Step-1.5"
if (-not (Test-Path $muzik)) { git clone https://github.com/ace-step/ACE-Step-1.5.git $muzik }
if ($LASTEXITCODE) { throw "ACE-Step kodu inmedi" }

Write-Host "`n=== 5/5 ACE-Step 1.5 modelleri (~9,4 GB, muzik) ===" -ForegroundColor Cyan
& $hf download ACE-Step/Ace-Step1.5 --local-dir (Join-Path $muzik "checkpoints")
if ($LASTEXITCODE) { throw "ACE-Step modelleri inmedi" }

Write-Host "`nHepsi indi." -ForegroundColor Green
