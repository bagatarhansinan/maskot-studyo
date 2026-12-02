"""Tüm üretim modüllerinin ve panelin paylaştığı yol ve yardımcı işlevler."""
import glob
import json
import os
import re
import shutil

import numpy as np

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TTS_PY = os.path.join(KOK, "tts", ".venv", "Scripts", "python.exe")
ACE_KOK = os.path.join(KOK, "music_gen", "ACE-Step-1.5")
ACE_PY = os.path.join(ACE_KOK, ".venv", "Scripts", "python.exe")
HYPERFRAMES_BIN = os.path.join(KOK, "motorlar", "hyperframes", "node_modules", ".bin", "hyperframes.cmd")
CIKTI = os.path.join(KOK, "cikti")


def hyperframes_yolu():
    """Yerel kurulu HyperFrames CLI ikilisini döndür (yoksa None)."""
    if os.path.isfile(HYPERFRAMES_BIN):
        return HYPERFRAMES_BIN
    return shutil.which("hyperframes")


def hf_hub_yolu():
    """HuggingFace Hub önbellek dizinini döndür (HF_HUB_CACHE / HF_HOME destekli)."""
    if os.environ.get("HF_HUB_CACHE"):
        return os.environ["HF_HUB_CACHE"]
    if os.environ.get("HF_HOME"):
        return os.path.join(os.environ["HF_HOME"], "hub")
    return os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub")


def surum_oku():
    """Proje kökündeki VERSION dosyasından SemVer sürümünü oku."""
    yol = os.path.join(KOK, "VERSION")
    if os.path.isfile(yol):
        try:
            with open(yol, encoding="utf-8") as f:
                s = f.read().strip()
            if s:
                return s
        except OSError:
            pass
    return "0.4.0"


HF_HUB = hf_hub_yolu()

SONUC_ONEKI = "SONUC_JSON:"

MODEL_PARCALARI = [
    ("VoxCPM2", "Anlatıcı sesi (TTS)",
     os.path.join(HF_HUB, "models--openbmb--VoxCPM2", "snapshots", "*", "model.safetensors")),
    ("faster-whisper", "Altyazı ve telaffuz kontrolü",
     os.path.join(HF_HUB, "models--deepdml--faster-whisper-large-v3-turbo-ct2", "snapshots", "*", "model.bin")),
    ("FLUX.2 klein 4B", "Sahne görselleri",
     os.path.join(HF_HUB, "models--black-forest-labs--FLUX.2-klein-4B", "snapshots", "*",
                  "transformer", "diffusion_pytorch_model.safetensors")),
    ("ACE-Step 1.5", "Fon müziği",
     os.path.join(ACE_KOK, "checkpoints", "acestep-v15-turbo", "model.safetensors")),
    ("Wan 2.2 TI2V-5B", "Görselden video hareketi",
     os.path.join(HF_HUB, "models--Wan-AI--Wan2.2-TI2V-5B-Diffusers", "snapshots", "*",
                  "transformer", "diffusion_pytorch_model-00005-of-00005.safetensors")),
]

_TR_HARITA = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
_DLL_DIZINLERI = []


def ffmpeg_yolu():
    """Sistem PATH'inde ya da imageio-ffmpeg paketindeki ffmpeg ikilisini döndür."""
    bulunan = shutil.which("ffmpeg")
    if bulunan:
        return bulunan
    try:
        import imageio_ffmpeg
        yol = imageio_ffmpeg.get_ffmpeg_exe()
        if yol and os.path.isfile(yol):
            return yol
    except Exception:
        pass
    raise FileNotFoundError("ffmpeg bulunamadı (PATH ve imageio-ffmpeg kontrol edildi).")


def torch_cuda_dll_ekle():
    """Windows'ta ctranslate2 / faster-whisper için torch/lib CUDA DLL dizinini ekle."""
    adaylar = []
    try:
        import torch
        adaylar.append(os.path.join(os.path.dirname(torch.__file__), "lib"))
    except Exception:
        pass
    adaylar.append(os.path.join(KOK, "tts", ".venv", "Lib", "site-packages", "torch", "lib"))

    for dizin in adaylar:
        if os.path.isdir(dizin):
            mevcut_path = os.environ.get("PATH", "")
            if dizin.lower() not in mevcut_path.lower():
                os.environ["PATH"] = dizin + os.pathsep + mevcut_path
            if hasattr(os, "add_dll_directory"):
                try:
                    _DLL_DIZINLERI.append(os.add_dll_directory(dizin))
                except OSError:
                    pass
            return dizin
    return None


def temizlik_db(wav, sr):
    """Konuşma seviyesi (p90) ile sessiz kısım (p10) arasındaki fark (dB). Yüksek = temiz."""
    dizi = np.asarray(wav, dtype=np.float32)
    if dizi.ndim > 1:
        dizi = dizi.mean(axis=1)
    pencere = max(1, int(0.02 * sr))
    n_cerceve = len(dizi) // pencere
    if n_cerceve < 2:
        return 0.0
    cerceveler = dizi[:n_cerceve * pencere].reshape(-1, pencere)
    db = 20.0 * np.log10(np.sqrt((cerceveler ** 2).mean(axis=1)) + 1e-9)
    return float(np.percentile(db, 90) - np.percentile(db, 10))


def sesleri_oku():
    """tts/sesler ve tts/sesler_tr klasörlerindeki referans sesleri döndür: {etiket: wav_yolu}."""
    sesler = {}
    for klasor, tur in (("sesler_ozel", "Özel"), ("sesler", "İngilizce stil"), ("sesler_tr", "Türkçe stil")):
        yol = os.path.join(KOK, "tts", klasor, "sesler.json")
        if os.path.isfile(yol):
            with open(yol, encoding="utf-8") as f:
                for kayit in json.load(f):
                    wav_yolu = os.path.join(KOK, "tts", klasor, kayit["dosya"])
                    if os.path.isfile(wav_yolu):
                        sesler[f'{kayit["aciklama"]} ({tur})'] = wav_yolu
    return sesler


def ses_metni(wav_yolu):
    """Referans sesin içinde söylenen metin (yanındaki sesler.json'dan); bilinmiyorsa None."""
    yol = os.path.join(os.path.dirname(wav_yolu), "sesler.json")
    if not os.path.isfile(yol):
        return None
    with open(yol, encoding="utf-8") as f:
        for kayit in json.load(f):
            if kayit["dosya"] == os.path.basename(wav_yolu):
                return kayit.get("metin")
    return None


def slugify(metin, max_len=40):
    """Türkçe karakterleri ASCII'ye çevirip güvenli dosya/klasör adı üret."""
    temiz = (metin or "").translate(_TR_HARITA).lower()
    temiz = re.sub(r"[^a-z0-9]+", "_", temiz).strip("_")
    return temiz[:max_len] or "proje"


def ace_ortami_hazir():
    """ACE-Step Python ortamının kurulup kurulmadığını kontrol et."""
    if not os.path.isfile(ACE_PY):
        return False
    site = os.path.join(ACE_KOK, ".venv", "Lib", "site-packages")
    return os.path.isdir(os.path.join(site, "torch"))


def parca_durumlari():
    """Tüm modellerin ve çalışma ortamlarının hazırlık durumunu döndür."""
    sonuc = []
    for ad, is_, desen in MODEL_PARCALARI:
        hazir = bool(glob.glob(desen))
        sonuc.append({"ad": ad, "is": is_, "hazir": hazir, "detay": "hazır" if hazir else "inmedi"})

    tts_ok = os.path.isfile(TTS_PY)
    sonuc.append({"ad": "Ana Python (.venv)", "is": "TTS, Görsel, Video, Montaj",
                  "hazir": tts_ok, "detay": "hazır" if tts_ok else "eksik"})

    ace_ok = ace_ortami_hazir()
    sonuc.append({"ad": "ACE-Step Ortamı", "is": "Müzik üretimi (.venv)",
                  "hazir": ace_ok, "detay": "hazır" if ace_ok else "kuruluyor / eksik"})

    try:
        ff = ffmpeg_yolu()
        sonuc.append({"ad": "FFmpeg", "is": "Video/ses kurgu", "hazir": True, "detay": os.path.basename(ff)})
    except FileNotFoundError:
        sonuc.append({"ad": "FFmpeg", "is": "Video/ses kurgu", "hazir": False, "detay": "eksik"})

    hf_bin = hyperframes_yolu()
    sonuc.append({"ad": "HyperFrames (Yerel)", "is": "Video montaj motoru",
                  "hazir": bool(hf_bin), "detay": "yerel kurulu" if hf_bin else "npx (çevrimiçi)"})

    return sonuc


def sonuc_yaz(veri):
    """Alt süreçten üst sürece tek satırda JSON sonuç aktar."""
    print(f"{SONUC_ONEKI}{json.dumps(veri, ensure_ascii=False)}", flush=True)


def sonuc_oku(cikti_metni):
    """Alt süreç çıktısından son SONUC_JSON satırını ayrıştır."""
    for satir in reversed((cikti_metni or "").splitlines()):
        satir = satir.strip()
        if satir.startswith(SONUC_ONEKI):
            try:
                return json.loads(satir[len(SONUC_ONEKI):])
            except json.JSONDecodeError:
                return None
    return None
