"""Motor/model depolama yönetimi ve güvenli sürüm güncelleme denetimi."""
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

from uretim.ayarlar import studyo_ayar_oku
from uretim.donanim import donanim_tespit
from uretim.ek_motor import gorsel_motor_durumlari, motor_durumlari
from uretim.ortak import ACE_KOK, CIKTI, KOK, hf_hub_yolu, surum_oku

ONBELLEK_GUNCELLEME_YOL = os.path.join(CIKTI, ".guncelleme_onbellek.json")
ONBELLEK_TTL_SN = 6 * 3600
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def _semver_tuple(s: str) -> tuple[int, ...]:
    temiz = str(s or "").strip().lstrip("vV")
    parcalar = []
    for p in temiz.split("."):
        rakam = "".join(ch for ch in p if ch.isdigit())
        parcalar.append(int(rakam) if rakam else 0)
    while len(parcalar) < 3:
        parcalar.append(0)
    return tuple(parcalar[:3])


def _klasor_boyutu_bayt(yol: str | Path) -> int:
    p = Path(yol)
    if not p.exists():
        return 0
    if p.is_file():
        try:
            return p.stat().st_size
        except OSError:
            return 0
    toplam = 0
    try:
        for kok, _dizinler, dosyalar in os.walk(p):
            for d in dosyalar:
                try:
                    toplam += os.path.getsize(os.path.join(kok, d))
                except OSError:
                    pass
    except OSError:
        pass
    return toplam


def _disk_bilgisi(yol: str) -> dict:
    try:
        hedef = os.path.abspath(yol)
        while hedef and not os.path.exists(hedef):
            ust = os.path.dirname(hedef)
            if ust == hedef:
                break
            hedef = ust
        usage = shutil.disk_usage(hedef)
        surucu = os.path.splitdrive(hedef)[0] or "/"
        return {
            "surucu": surucu,
            "yol": yol,
            "toplam_gb": round(usage.total / (1024 ** 3), 1),
            "bos_gb": round(usage.free / (1024 ** 3), 1),
            "kullanilan_gb": round(usage.used / (1024 ** 3), 1),
        }
    except OSError:
        return {"surucu": "?", "yol": yol, "toplam_gb": 0.0, "bos_gb": 0.0, "kullanilan_gb": 0.0}


def guncelleme_kontrol(repo: str | None = None, zorla: bool = False) -> dict:
    """GitHub Releases üzerinden yeni sürüm kontrolü yapar (6 saat önbellekli, çevrimdışı güvenli)."""
    mevcut = surum_oku()
    hedef_repo = (repo or "").strip() or (studyo_ayar_oku().get("guncelleme_repo") or "").strip() or os.environ.get("MASKOT_STUDIO_REPO", "").strip()
    git_var = os.path.isdir(os.path.join(KOK, ".git"))

    if not hedef_repo:
        return {
            "mevcut_surum": mevcut,
            "guncel_surum": mevcut,
            "guncelleme_var": False,
            "git_kurulumu": git_var,
            "repo_tanimli": False,
            "mesaj": "Güncelleme deposu (owner/repo) Ayarlar'dan tanımlanmadı. Yerel git güncellemesi kullanılabilir." if git_var else "Güncelleme deposu Ayarlar'dan tanımlanmadı.",
        }
    if not _REPO_RE.match(hedef_repo):
        return {
            "mevcut_surum": mevcut,
            "guncel_surum": mevcut,
            "guncelleme_var": False,
            "git_kurulumu": git_var,
            "repo_tanimli": False,
            "mesaj": "Geçersiz depo biçimi (ör. kullanici/maskot-studyo).",
        }

    if not zorla and os.path.isfile(ONBELLEK_GUNCELLEME_YOL):
        try:
            with open(ONBELLEK_GUNCELLEME_YOL, encoding="utf-8") as f:
                kayit = json.load(f)
            if (
                kayit.get("repo") == hedef_repo
                and kayit.get("mevcut_surum") == mevcut
                and (time.time() - float(kayit.get("zaman", 0))) < ONBELLEK_TTL_SN
            ):
                return kayit
        except (OSError, ValueError):
            pass

    url = f"https://api.github.com/repos/{hedef_repo}/releases/latest"
    try:
        req = urllib.request.Request(
            url,
            headers={"Accept": "application/vnd.github+json", "User-Agent": f"MaskotStudio/{mevcut}"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            veri = json.loads(resp.read().decode("utf-8"))
        tag = str(veri.get("tag_name") or "").strip()
        yeni = tag.lstrip("vV") or mevcut
        var_mi = _semver_tuple(yeni) > _semver_tuple(mevcut)
        zip_url = veri.get("zipball_url") or ""
        for asset in (veri.get("assets") or []):
            if str(asset.get("name", "")).lower().endswith(".zip") and asset.get("browser_download_url"):
                zip_url = asset["browser_download_url"]
                break
        sonuc = {
            "mevcut_surum": mevcut,
            "guncel_surum": yeni,
            "guncelleme_var": var_mi,
            "git_kurulumu": git_var,
            "repo_tanimli": True,
            "repo": hedef_repo,
            "notlar": str(veri.get("body") or "")[:1200],
            "sayfa_url": veri.get("html_url") or "",
            "zip_url": zip_url,
            "zaman": time.time(),
            "mesaj": f"Yeni sürüm hazır: v{yeni}" if var_mi else f"Güncelsin (v{mevcut}).",
        }
        os.makedirs(CIKTI, exist_ok=True)
        gecici = ONBELLEK_GUNCELLEME_YOL + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(sonuc, f, ensure_ascii=False, indent=2)
        os.replace(gecici, ONBELLEK_GUNCELLEME_YOL)
        return sonuc
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError) as err:
        return {
            "mevcut_surum": mevcut,
            "guncel_surum": mevcut,
            "guncelleme_var": False,
            "git_kurulumu": git_var,
            "repo_tanimli": True,
            "repo": hedef_repo,
            "cevrimdisi": True,
            "mesaj": f"Güncelleme kontrolü yapılamadı (çevrimdışı veya depo erişilemedi): {err}",
        }


def _bilesen_katalogu() -> list[dict]:
    hf = Path(hf_hub_yolu())
    return [
        {
            "id": "voxcpm",
            "ad": "VoxCPM2 (Anlatıcı Sesi)",
            "kategori": "temel",
            "silinebilir": False,
            "min_vram_gb": 4,
            "yollar": [hf / "models--openbmb--VoxCPM2"],
        },
        {
            "id": "whisper",
            "ad": "faster-whisper (Altyazı & Telaffuz)",
            "kategori": "temel",
            "silinebilir": False,
            "min_vram_gb": 2,
            "yollar": [hf / "models--deepdml--faster-whisper-large-v3-turbo-ct2"],
        },
        {
            "id": "flux",
            "ad": "FLUX.2 klein 4B (Hızlı İlk Kare)",
            "kategori": "gorsel",
            "silinebilir": True,
            "min_vram_gb": 6,
            "yollar": [hf / "models--black-forest-labs--FLUX.2-klein-4B"],
        },
        {
            "id": "longcat",
            "ad": "LongCat-Image-Dev (Yüksek Ayrıntı İlk Kare)",
            "kategori": "gorsel",
            "silinebilir": True,
            "min_vram_gb": 8,
            "paylasilan_venv": "motorlar/LTX-Video/.venv",
            "yollar": [hf / "models--meituan-longcat--LongCat-Image-Dev"],
        },
        {
            "id": "ltx",
            "ad": "LTX-Video 2B (Hızlı Yerel Video)",
            "kategori": "video",
            "silinebilir": True,
            "min_vram_gb": 8,
            "bagimli_bilesenler": ["longcat"],
            "yollar": [hf / "models--Lightricks--LTX-Video"],
        },
        {
            "id": "framepack",
            "ad": "FramePack I2V (Akıcı Yerel Video)",
            "kategori": "video",
            "silinebilir": True,
            "min_vram_gb": 8,
            "yollar": [
                Path(KOK) / "motorlar" / "FramePack" / "hf_download" / "hub" / "models--lllyasviel--FramePackI2V_HY",
                Path(KOK) / "motorlar" / "FramePack" / "hf_download" / "hub" / "models--hunyuanvideo-community--HunyuanVideo",
                Path(KOK) / "motorlar" / "FramePack" / "hf_download" / "hub" / "models--lllyasviel--flux_redux_bfl",
                hf / "models--lllyasviel--FramePackI2V_HY",
                hf / "models--hunyuanvideo-community--HunyuanVideo",
                hf / "models--lllyasviel--flux_redux_bfl",
            ],
        },
        {
            "id": "wan",
            "ad": "Wan 2.2 TI2V-5B (Sinematik Yerel Video)",
            "kategori": "video",
            "silinebilir": True,
            "min_vram_gb": 8,
            "yollar": [hf / "models--Wan-AI--Wan2.2-TI2V-5B-Diffusers"],
        },
        {
            "id": "acestep",
            "ad": "ACE-Step 1.5 (Fon Müziği)",
            "kategori": "ses",
            "silinebilir": True,
            "min_vram_gb": 6,
            "yollar": [Path(ACE_KOK) / "checkpoints"],
        },
    ]


def _donanim_uyum_etiketi(min_vram: float, donanim: dict) -> str:
    vram = float(donanim.get("vram_gb") or 0.0)
    if vram <= 0:
        return "GPU yok (bulut önerilir)"
    if vram >= max(16.0, min_vram * 2):
        return "Çok hızlı çalışır"
    if vram >= min_vram:
        return "Donanımına uygun"
    return f"VRAM düşük (önerilen {min_vram:.0f} GB+)"


def ortam_ozeti() -> dict:
    """Disk boşluğu, donanım önerisi, motor ağırlık boyutları ve önbellek özetini döndürür."""
    donanim = donanim_tespit()
    hf = hf_hub_yolu()
    diskler = [_disk_bilgisi(KOK)]
    if os.path.splitdrive(os.path.abspath(hf))[0].lower() != os.path.splitdrive(os.path.abspath(KOK))[0].lower():
        diskler.append(_disk_bilgisi(hf))

    bilesenler = []
    toplam_model_bayt = 0
    for item in _bilesen_katalogu():
        boyut = sum(_klasor_boyutu_bayt(p) for p in item["yollar"])
        mevcut = boyut > 1024 * 1024
        toplam_model_bayt += boyut
        bilesenler.append({
            "id": item["id"],
            "ad": item["ad"],
            "kategori": item["kategori"],
            "kurulu": mevcut,
            "boyut_gb": round(boyut / (1024 ** 3), 2),
            "silinebilir": bool(item["silinebilir"] and mevcut),
            "min_vram_gb": item["min_vram_gb"],
            "uyum": _donanim_uyum_etiketi(item["min_vram_gb"], donanim),
            "not": f"Ortak ortam: {item['paylasilan_venv']}" if item.get("paylasilan_venv") else "",
        })

    onbellek_yollari = [
        os.path.join(CIKTI, "onizleme"),
        os.path.join(CIKTI, "provalar"),
    ]
    onbellek_bayt = sum(_klasor_boyutu_bayt(p) for p in onbellek_yollari)

    return {
        "surum": surum_oku(),
        "hf_hub": hf,
        "donanim": donanim,
        "diskler": diskler,
        "bilesenler": bilesenler,
        "toplam_model_gb": round(toplam_model_bayt / (1024 ** 3), 2),
        "onbellek_mb": round(onbellek_bayt / (1024 ** 2), 1),
        "motor_durumlari": motor_durumlari(),
        "gorsel_motor_durumlari": gorsel_motor_durumlari(),
    }


def bilesen_kaldir(bilesen_id: str) -> dict:
    """Seçili bileşenin yalnızca model ağırlık klasörlerini güvenli biçimde siler."""
    katalog = {b["id"]: b for b in _bilesen_katalogu()}
    hedef = katalog.get(bilesen_id)
    if not hedef:
        raise ValueError(f"Bilinmeyen bileşen: {bilesen_id}")
    if not hedef["silinebilir"]:
        raise ValueError(f"{hedef['ad']} temel bileşendir; panelden kaldırılamaz.")

    silinen_bayt = 0
    for p in hedef["yollar"]:
        if p.exists():
            silinen_bayt += _klasor_boyutu_bayt(p)
            shutil.rmtree(p, ignore_errors=False)
    return {
        "tamam": True,
        "id": bilesen_id,
        "silinen_gb": round(silinen_bayt / (1024 ** 3), 2),
    }


def onbellek_temizle() -> dict:
    """Güvenli geçici önbellekleri (önizleme ve ses provaları) temizler; bitmiş projelere dokunmaz."""
    temizlenen = 0
    for alt in ("onizleme", "provalar"):
        yol = os.path.join(CIKTI, alt)
        if os.path.isdir(yol):
            temizlenen += _klasor_boyutu_bayt(yol)
            shutil.rmtree(yol, ignore_errors=True)
            os.makedirs(yol, exist_ok=True)
    return {"tamam": True, "temizlenen_mb": round(temizlenen / (1024 ** 2), 1)}
