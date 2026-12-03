param(
    [switch]$Kontrol,
    [switch]$PanelAcma,
    [switch]$Bulut   # hafif kurulum: CPU torch, VoxCPM indirilmez, ses Gemini (bulut); NVIDIA yoksa otomatik
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$studioPython = Join-Path $PSScriptRoot "tts\.venv\Scripts\python.exe"
if (!$Bulut -and !(Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue)) {
    Write-Host "NVIDIA ekran karti bulunamadi: hafif (bulut) kurulum yapiliyor." -ForegroundColor Yellow
    $Bulut = $true
}
$torchEtiket = if ($Bulut) { "2.11.0+cpu" } else { "2.11.0+cu128" }
$torchAdres = if ($Bulut) { "https://download.pytorch.org/whl/cpu" } else { "https://download.pytorch.org/whl/cu128" }
$hyperframesBin = Join-Path $PSScriptRoot "motorlar\hyperframes\node_modules\.bin\hyperframes.cmd"

function Calistir($program, [string[]]$secenekler) {
    & $program @secenekler
    if ($LASTEXITCODE -ne 0) { throw "$program hata kodu $LASTEXITCODE ile kapandi." }
}

function YollariYenile {
    $makine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $kullanici = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$env:Path;$makine;$kullanici"
}

function PythonBul {
    $baslatici = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($baslatici) {
        $bulunan = & $baslatici.Source -3.13 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $bulunan -and (Test-Path -LiteralPath $bulunan)) { return $bulunan }
    }
    $varsayilan = Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"
    if (Test-Path -LiteralPath $varsayilan) { return $varsayilan }
}

function NpxBul {
    $komut = Get-Command npx.cmd -ErrorAction SilentlyContinue
    if ($komut) { return $komut.Source }
    $varsayilan = Join-Path $env:ProgramFiles "nodejs\npx.cmd"
    if (Test-Path -LiteralPath $varsayilan) { return $varsayilan }
}

function WinGetKur($kimlik) {
    if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "WinGet bulunamadi. Microsoft Store'dan App Installer'i kur ve Kurulum.bat'i yeniden ac."
    }
    Calistir "winget.exe" @("install", "--id", $kimlik, "--exact", "--source", "winget", "--accept-package-agreements", "--accept-source-agreements")
    YollariYenile
}

$paketKontrolu = @'
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
packages = [line.split("==", 1) for line in Path("requirements.txt").read_text(encoding="utf-8").splitlines() if "==" in line]
try:
    assert all(version(name) == wanted for name, wanted in packages)
    assert all(version(name) == sys.argv[1] for name in ("torch", "torchaudio"))
except (AssertionError, PackageNotFoundError):
    raise SystemExit(1)
'@

$modelKontrolu = @'
import sys
from uretim.ortak import parca_durumlari
for p in parca_durumlari():
    if p["ad"] == "VoxCPM2" and not p["hazir"] and sys.argv[1] != "bulut":
        print("openbmb/VoxCPM2")
    if p["ad"] == "faster-whisper" and not p["hazir"]:
        print("deepdml/faster-whisper-large-v3-turbo-ct2")
'@

try {
    Write-Host "Maskot Studyo - Windows kurulumu" -ForegroundColor Cyan
    if ($Kontrol) {
        $eksik = @()
        if (!(NpxBul)) { $eksik += "Node.js" }
        if (!(Test-Path -LiteralPath $studioPython)) {
            if (!(PythonBul)) { $eksik += "Python 3.13" }
            $eksik += "Proje Python ortami ve paketler"
        } else {
            $paketKontrolu | & $studioPython -B - $torchEtiket
            if ($LASTEXITCODE -ne 0) { $eksik += "Python paketleri" }
            else {
                $eksik += @($modelKontrolu | & $studioPython -B - $(if ($Bulut) { "bulut" } else { "yerel" }))
                if ($LASTEXITCODE -ne 0) { throw "Model kontrolu calismadi." }
                if (!$Bulut) {
                    & $studioPython -B -c "import torch; raise SystemExit(not torch.cuda.is_available())"
                    if ($LASTEXITCODE -ne 0) { $eksik += "NVIDIA CUDA surucusu" }
                }
            }
        }
        if ($eksik.Count) { throw ("Eksik: " + ($eksik -join ", ")) }
        Write-Host "Panel, CUDA ve temel modeller hazir." -ForegroundColor Green
        exit 0
    }

    Write-Host "[1/4] Python ve Node.js kontrol ediliyor."
    if (!(Test-Path -LiteralPath $studioPython)) {
        $temelPython = PythonBul
        if (!$temelPython) { WinGetKur "Python.Python.3.13"; $temelPython = PythonBul }
        if (!$temelPython) { throw "Python 3.13 bulunamadi. Yeni bir terminal acip kurulumu tekrar baslat." }
        Calistir $temelPython @("-m", "venv", "tts\.venv")
    }
    if (!(NpxBul)) { WinGetKur "OpenJS.NodeJS.LTS" }
    if (!(NpxBul)) { throw "Node.js bulunamadi. Yeni bir terminal acip kurulumu tekrar baslat." }

    Write-Host "[2/4] Video studyo paketleri kontrol ediliyor."
    $paketKontrolu | & $studioPython -B - $torchEtiket
    if ($LASTEXITCODE -ne 0) {
        Calistir $studioPython @("-m", "pip", "install", "torch==2.11.0", "torchaudio==2.11.0", "--index-url", $torchAdres)
        Calistir $studioPython @("-m", "pip", "install", "-r", "requirements.txt")
    }
    if ($Bulut) {
        # Ses varsayılanı Gemini (bulut); yerel VoxCPM2 Ayarlar'dan yine seçilebilir (ekran kartı ister)
        Calistir $studioPython @("-B", "-c", "from uretim.ayarlar import studyo_ayar_kaydet as k; k({'ses_motoru': 'gemini'})")
        Write-Host "Hafif kurulum: ses Gemini ile (GEMINI_API_KEY gerekir), altyazi islemcide calisir." -ForegroundColor Yellow
    }
    & $studioPython -B -c "import torch; raise SystemExit(0 if torch.cuda.is_available() else 1)"
    if (!$Bulut -and $LASTEXITCODE -ne 0) {
        Write-Host "UYARI: NVIDIA CUDA algilanamadi. Yerel GPU video motorlari (LTX/FramePack/Wan) devre disi kalir; Maskot, Blender ve Bulut Video API modlari kullanilabilir." -ForegroundColor Yellow
    }

    Write-Host "[3/4] Temel ses ve altyazi modelleri hazirlaniyor. Ilk kurulumda birkac GB indirilir."
    $modeller = @($modelKontrolu | & $studioPython -B - $(if ($Bulut) { "bulut" } else { "yerel" }))
    if ($LASTEXITCODE -ne 0) { throw "Model kontrolu calismadi." }
    $hf = Join-Path $PSScriptRoot "tts\.venv\Scripts\hf.exe"
    foreach ($model in $modeller) { Calistir $hf @("download", $model) }

    Write-Host "[4/4] Video birlestirici (HyperFrames) ve panel bilesenleri kontrol ediliyor."
    if (!(Test-Path -LiteralPath $hyperframesBin)) {
        # Yerel kopya: her videoda npx'in internetten cekmesi gerekmez. Olmazsa uretim npx'e duser.
        $npm = Join-Path (Split-Path (NpxBul)) "npm.cmd"
        & $npm install --prefix (Join-Path $PSScriptRoot "motorlar\hyperframes") "hyperframes@0.9.102" --no-fund --no-audit
        if ($LASTEXITCODE -ne 0) { Write-Host "UYARI: HyperFrames yerele kurulamadi; videolar npx ile birlestirilecek." -ForegroundColor Yellow }
    }
    Calistir $studioPython @("-B", "-c", "import uygulama; assert uygulama.maskotlar() and uygulama.sesler()")
    Write-Host "Kurulum tamamlandi. Sonraki acilislar icin Maskot Studio.exe kullan." -ForegroundColor Green
    if (!$PanelAcma) { Calistir $studioPython @("uygulama.py", "--ac") }
} catch {
    Write-Host ("Kurulum tamamlanamadi: " + $_.Exception.Message) -ForegroundColor Red
    Write-Host "Sorunu giderdikten sonra Kurulum.bat'i yeniden calistirabilirsin."
    exit 1
}
