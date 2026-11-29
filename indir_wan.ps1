# Wan 2.2 TI2V-5B (Apache-2.0, ~32 GB), resmi diffusers sürümü. Kesilirse yeniden çalıştır, kaldığı yerden sürer.
# WanGP kullanılmadı: kendi "WanGP Community License"ı var, MIT/Apache kuralına uymuyor.
$ErrorActionPreference = "Stop"
Write-Host "`n=== Wan 2.2 TI2V-5B (~32 GB, video hareketi) ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot "tts\.venv\Scripts\hf.exe") download Wan-AI/Wan2.2-TI2V-5B-Diffusers
if ($LASTEXITCODE) { throw "Wan 2.2 inmedi" }
Write-Host "`nWan 2.2 indi." -ForegroundColor Green
