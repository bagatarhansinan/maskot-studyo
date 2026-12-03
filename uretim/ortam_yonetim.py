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
            "id": "fastwan",
            "ad": "FastWan Turbo (Wan 2.2 hızlandırıcı)",
            "kategori": "video",
            "silinebilir": True,
            "min_vram_gb": 8,
            "yollar": [hf / "models--FastVideo--FastWan2.2-TI2V-5B-FullAttn-Diffusers"],
        },
        {
            "id": "rhubarb",
            "ad": "Rhubarb Lip Sync (isteğe bağlı ağız senkronu)",
            "kategori": "ses",
            "silinebilir": True,
            "min_vram_gb": 0,
            "yollar": [Path(KOK) / "motorlar" / "rhubarb"],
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
        if item["id"] == "acestep":  # ağırlık tek başına yetmez: kod da gerekir (yoksa İndir düğmesi kodu kurar)
            mevcut = mevcut and os.path.isdir(os.path.join(ACE_KOK, "acestep"))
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
            "indir_gb": INDIRME_MANIFEST.get(item["id"], {}).get("boyut_gb"),  # None: uygulama içinden indirilemez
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


# ── Uygulama içi model indirme (izinli liste; yalnız MIT/Apache ağırlıklar) ─────────────────────────
# boyut_gb yaklaşık indirme boyutudur (ilerleme yüzdesi ve disk denetimi için); depo değişirse güncelle.
INDIRME_MANIFEST = {
    "flux": {"ad": "FLUX.2 klein 4B", "repo": "black-forest-labs/FLUX.2-klein-4B", "boyut_gb": 15.0, "min_vram_gb": 6,
             "secenek": {"ignore_patterns": ["flux-2-klein-4b.safetensors"]}},  # tek dosyalık kopya aynısı, 7 GB tasarruf
    "wan": {"ad": "Wan 2.2 TI2V-5B", "repo": "Wan-AI/Wan2.2-TI2V-5B-Diffusers", "boyut_gb": 32.0, "min_vram_gb": 8, "secenek": {}},
    "fastwan": {"ad": "FastWan Turbo (Wan gerekir)", "repo": "FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers", "boyut_gb": 10.0,
                "min_vram_gb": 8, "secenek": {"allow_patterns": ["transformer/*", "*.json"]}},
    "acestep": {"ad": "ACE-Step 1.5 (müzik)", "repo": "ACE-Step/Ace-Step1.5", "boyut_gb": 9.4, "min_vram_gb": 6,
                "secenek": {"local_dir": str(Path(ACE_KOK) / "checkpoints")}},
    "whisper": {"ad": "faster-whisper large-v3-turbo", "repo": "deepdml/faster-whisper-large-v3-turbo-ct2", "boyut_gb": 1.6,
                "min_vram_gb": 0, "secenek": {}},
    # İsteğe bağlı: Rhubarb Lip Sync (MIT) — hece bazlı ağız senkronu; Hugging Face değil, GitHub sürüm zip'i
    "rhubarb": {"ad": "Rhubarb Lip Sync (ağız senkronu)", "tur": "zip", "boyut_gb": 0.05, "min_vram_gb": 0,
                "url": "https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.13.0/Rhubarb-Lip-Sync-1.13.0-Windows.zip",
                "secenek": {"local_dir": os.path.join(KOK, "motorlar", "rhubarb")}},
}
_INDIRME_SURECLERI: dict = {}  # is_id -> Popen (iptal için)


def indirme_hedef_klasoru(bilesen_id: str) -> Path:
    m = INDIRME_MANIFEST[bilesen_id]
    if m["secenek"].get("local_dir"):
        return Path(m["secenek"]["local_dir"])
    return Path(hf_hub_yolu()) / ("models--" + m["repo"].replace("/", "--"))


def indirme_on_kontrol(bilesen_id: str) -> dict:
    """İndirmeden önce boyut, boş disk ve donanıma uygunluk."""
    m = INDIRME_MANIFEST.get(bilesen_id)
    if not m:
        raise ValueError(f"Bu bileşen uygulama içinden indirilemez: {bilesen_id}")
    hedef = indirme_hedef_klasoru(bilesen_id)
    disk = _disk_bilgisi(str(hedef))
    mevcut_gb = _klasor_boyutu_bayt(hedef) / 1024 ** 3
    kalan_gb = max(0.0, m["boyut_gb"] - mevcut_gb)
    return {
        "id": bilesen_id, "ad": m["ad"], "boyut_gb": m["boyut_gb"], "kalan_gb": round(kalan_gb, 1),
        "bos_gb": disk["bos_gb"], "yer_yetiyor": disk["bos_gb"] >= kalan_gb + 2,
        "uyum": _donanim_uyum_etiketi(m["min_vram_gb"], donanim_tespit()) if m["min_vram_gb"] else "Her bilgisayarda çalışır",
    }


# ACE-Step kodu (MIT): uretim/muzik.py bu yolu ve bu sürümü bekler (acestep.handler / acestep.inference)
ACE_GIT_URL = "https://github.com/ace-step/ACE-Step-1.5.git"
ACE_GIT_SURUM = "ca1e85fe9430179831e6bc6be790c332190a3866"


def acestep_kod_hazirla(calistir=None) -> list[list[str]]:
    """Kod yoksa git clone + sabit sürüme checkout; .venv yoksa ve uv varsa `uv sync`. Çalıştırılan komutları döndürür."""
    import subprocess
    calistir = calistir or (lambda k, **kw: subprocess.run(k, check=True, **kw))
    komutlar = []
    if not os.path.isdir(os.path.join(ACE_KOK, "acestep")):
        if os.path.isdir(ACE_KOK) and os.listdir(ACE_KOK) and not os.path.isdir(os.path.join(ACE_KOK, ".git")):
            # yalnız checkpoints/ varsa (ağırlık önce inmiş) git clone boş olmayan klasöre klonlayamaz
            komutlar += [["git", "-C", ACE_KOK, "init"], ["git", "-C", ACE_KOK, "remote", "add", "origin", ACE_GIT_URL],
                         ["git", "-C", ACE_KOK, "fetch", "--depth", "1", "origin", ACE_GIT_SURUM]]
        else:
            komutlar += [["git", "clone", ACE_GIT_URL, ACE_KOK]]
        komutlar += [["git", "-C", ACE_KOK, "checkout", "-f", ACE_GIT_SURUM]]
    if not os.path.isfile(os.path.join(ACE_KOK, ".venv", "Scripts", "python.exe")) and shutil.which("uv"):
        komutlar += [["uv", "sync", "--directory", ACE_KOK]]
    for k in komutlar:
        calistir(k)
    return komutlar


def indirme_komutu(bilesen_id: str) -> list[str]:
    from uretim.ortak import TTS_PY
    m = INDIRME_MANIFEST[bilesen_id]
    if m.get("tur") == "zip":  # yalnız izinli manifest URL'si; zip içi yol kaçışı (../) reddedilir
        kod = ("import io,os,sys,zipfile,urllib.request; h=sys.argv[2]; os.makedirs(h,exist_ok=True); "
               "z=zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(sys.argv[1],timeout=60).read())); "
               "assert all(not os.path.isabs(n) and '..' not in n.split('/') for n in z.namelist()); z.extractall(h)")
        return [TTS_PY, "-c", kod, m["url"], m["secenek"]["local_dir"]]
    secenek = json.dumps({"repo_id": m["repo"], **m["secenek"]})
    on = "from uretim.ortam_yonetim import acestep_kod_hazirla; acestep_kod_hazirla(); " if bilesen_id == "acestep" else ""
    kod = on + "import json,sys; from huggingface_hub import snapshot_download; snapshot_download(**json.loads(sys.argv[1]))"
    return [TTS_PY, "-c", kod, secenek]


def indirme_calistir(bilesen_id: str, log, *, komut=None, aralik: float = 1.0) -> dict:
    """Alt süreçte snapshot_download; ilerlemeyi hedef klasör boyutundan GB/yüzde olarak log.guncelle'ye yazar."""
    import subprocess
    from uretim.ayarlar import guvenli_ortam
    m = INDIRME_MANIFEST[bilesen_id]
    hedef = indirme_hedef_klasoru(bilesen_id)
    toplam = m["boyut_gb"]
    is_id = log.is_["id"]
    import tempfile
    gunluk = tempfile.TemporaryFile()  # PIPE değil: tqdm çıktısı boru tamponunu doldurup süreci kilitlerdi
    surec = subprocess.Popen(komut or indirme_komutu(bilesen_id), cwd=KOK, env=guvenli_ortam(birak=("HF_TOKEN",)),
                             stdout=subprocess.DEVNULL, stderr=gunluk,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    _INDIRME_SURECLERI[is_id] = surec
    try:
        while surec.poll() is None:
            inen = _klasor_boyutu_bayt(hedef) / 1024 ** 3
            yuzde = min(99, int(inen / toplam * 100)) if toplam else None
            log.guncelle(asama="indirme", olculmus_yuzde=yuzde,
                         asama_aciklama=f"{m['ad']}: {inen:.1f} / ~{toplam:.0f} GB indi")
            time.sleep(aralik)
        gunluk.seek(0)
        hata = gunluk.read()[-2000:].decode("utf-8", errors="replace")
    finally:
        _INDIRME_SURECLERI.pop(is_id, None)
        gunluk.close()
    if log.is_.get("iptal_istendi"):
        raise IndirmeIptal()
    if surec.returncode != 0:
        raise RuntimeError(f"İndirme tamamlanamadı (yeniden başlatınca kaldığı yerden sürer). {hata.strip().splitlines()[-1] if hata.strip() else ''}")
    return {"id": bilesen_id, "boyut_gb": round(_klasor_boyutu_bayt(hedef) / 1024 ** 3, 2)}


class IndirmeIptal(Exception):
    pass


def indirme_iptal(is_id: str, isler: dict) -> bool:
    surec = _INDIRME_SURECLERI.get(is_id)
    if not surec:
        return False
    if is_id in isler:
        isler[is_id]["iptal_istendi"] = True
    surec.terminate()
    return True
