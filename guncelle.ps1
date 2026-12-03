<#
.SYNOPSIS
Maskot Studyo guvenli Windows guncelleyici (Git veya GitHub Release ZIP).
Kullanici verilerine (.env, cikti/, tts/.venv, tts/sesler_ozel, motorlar/, music_gen/, maskot/) ASLA dokunmaz.
#>
param(
    [string]$ZipUrl = "",
    [string]$Sha256 = "",
    [int]$Port = 7860,
    [switch]$PaneliAc
)

$ErrorActionPreference = "Stop"
$Kok = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Kok

Write-Host "=== Maskot Studyo Guncelleyici ===" -ForegroundColor Cyan

# 1. Calisan bosta sunucuyu temiz kapat
try {
    $durum = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/durum" -TimeoutSec 2
    if ($durum.mesgul) {
        Write-Host "HATA: Aktif bir video uretimi suruyor. Bitmesini bekleyip tekrar dene." -ForegroundColor Red
        exit 1
    }
    Write-Host "Calisan panel sunucusu temiz kapatiliyor..." -ForegroundColor Yellow
    Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/kapat" -Method Post -Body "{}" -ContentType "application/json" -TimeoutSec 3 | Out-Null
    Start-Sleep -Seconds 2
} catch {
    # Sunucu calismiyor, sorun yok
}

# 2. Yedek al (yalniz kod dosyalari)
$Zaman = Get-Date -Format "yyyyMMdd_HHmmss"
$YedekKlasor = Join-Path $Kok ".guncelleme\yedek-$Zaman"
New-Item -ItemType Directory -Force -Path $YedekKlasor | Out-Null

$KodOgeleri = @("uygulama.py", "VERSION", "MaskotStudioLauncher.cs", "Guncelle.bat", "guncelle.ps1", "kurulum.ps1", "Kurulum.bat", "Baslat.bat", "requirements.txt", "README.md", "arayuz", "uretim", "tests")
foreach ($oge in $KodOgeleri) {
    $kaynak = Join-Path $Kok $oge
    if (Test-Path $kaynak) {
        Copy-Item -Path $kaynak -Destination (Join-Path $YedekKlasor $oge) -Recurse -Force
    }
}
Write-Host "Kod yedegi alindi: $YedekKlasor" -ForegroundColor Green

function GeriAl {
    Write-Host "Guncelleme basarisiz! Kod yedegi geri yukleniyor..." -ForegroundColor Red
    foreach ($oge in $KodOgeleri) {
        $yedek = Join-Path $YedekKlasor $oge
        $hedef = Join-Path $Kok $oge
        if (Test-Path $yedek) {
            if (Test-Path $hedef) { Remove-Item -Path $hedef -Recurse -Force }
            Copy-Item -Path $yedek -Destination $hedef -Recurse -Force
        }
    }
    Write-Host "Geri yukleme tamamlandi." -ForegroundColor Yellow
}

try {
    $GitKlasor = Join-Path $Kok ".git"
    if (-not $ZipUrl -and (Test-Path $GitKlasor)) {
        Write-Host "Git deposu guncelleniyor (git pull --ff-only)..." -ForegroundColor Cyan
        git fetch --tags origin
        if ($LASTEXITCODE -ne 0) { throw "git fetch basarisiz oldu." }
        git pull --ff-only
        if ($LASTEXITCODE -ne 0) { throw "git pull --ff-only basarisiz oldu (yerel degisiklik olabilir)." }
    } elseif ($ZipUrl) {
        $Gecici = Join-Path $Kok ".guncelleme\indirme_$Zaman"
        New-Item -ItemType Directory -Force -Path $Gecici | Out-Null
        $ZipYol = Join-Path $Gecici "surum.zip"
        Write-Host "Yeni surum indiriliyor: $ZipUrl" -ForegroundColor Cyan
        Invoke-WebRequest -Uri $ZipUrl -OutFile $ZipYol -UseBasicParsing
        if ($Sha256) {
            $hash = (Get-FileHash -Path $ZipYol -Algorithm SHA256).Hash.ToLower()
            if ($hash -ne $Sha256.ToLower()) {
                throw "SHA256 dogrulama basarisiz (beklenen $Sha256, bulunan $hash)."
            }
        }
        $Acilan = Join-Path $Gecici "acilan"
        Expand-Archive -Path $ZipYol -DestinationPath $Acilan -Force
        $Alt = Get-ChildItem -Path $Acilan -Directory | Select-Object -First 1
        $KaynakKok = if ($Alt -and (Test-Path (Join-Path $Alt.FullName "uygulama.py"))) { $Alt.FullName } else { $Acilan }
        foreach ($oge in $KodOgeleri) {
            $src = Join-Path $KaynakKok $oge
            $dst = Join-Path $Kok $oge
            if (Test-Path $src) {
                if (Test-Path $dst) { Remove-Item -Path $dst -Recurse -Force }
                Copy-Item -Path $src -Destination $dst -Recurse -Force
            }
        }
        Remove-Item -Path $Gecici -Recurse -Force -ErrorAction SilentlyContinue
    } else {
        throw "Ne .git klasoru var ne de -ZipUrl verildi."
    }

    # 3. Maskot Studio.exe launcher varsa csc.exe ile yeniden derle
    $LauncherCs = Join-Path $Kok "MaskotStudioLauncher.cs"
    $Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
    if ((Test-Path $LauncherCs) -and (Test-Path $Csc)) {
        Write-Host "Maskot Studio.exe guncelleniyor..." -ForegroundColor Cyan
        & $Csc /nologo /target:winexe /out:(Join-Path $Kok "Maskot Studio.exe") $LauncherCs | Out-Null
    }

    $YeniSurum = if (Test-Path (Join-Path $Kok "VERSION")) { (Get-Content (Join-Path $Kok "VERSION") -Raw).Trim() } else { "bilinmiyor" }
    Write-Host "Guncelleme tamamlandi! Yeni surum: v$YeniSurum" -ForegroundColor Green

    if ($PaneliAc) {
        Start-Process -FilePath (Join-Path $Kok "Maskot Studio.exe") -WorkingDirectory $Kok
    }
} catch {
    Write-Host "HATA: $_" -ForegroundColor Red
    GeriAl
    exit 1
}
