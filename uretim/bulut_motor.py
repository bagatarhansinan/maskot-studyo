"""Bulut video motoru adaptörleri (fal.ai, Google Veo doğrudan).

Harici pip paketi gerektirmez (yalnız Python stdlib: urllib, hmac, hashlib, base64, json).
API anahtarları `uretim.ayarlar.anahtar_oku` üzerinden `.env` dosyasından okunur; loglara asla yazılmaz.
"""
import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.request

from uretim.ayarlar import anahtar_oku, studyo_ayar_oku
from uretim.ortak import KOK

BULUT_MOTORLAR = {
    "fal_seedance2": {
        "ad": "Seedance 1.5 Pro (fal.ai)",
        "kisa": "Bulut sinematik video — Seedance 1.5 Pro (fal.ai)",
        "aciklama": "ByteDance Seedance 1.5 Pro modelini fal.ai üzerinden çalıştırır. Yerel GPU kullanmaz, 1080p sinematik klip üretir.",
        "gereksinimler": "Bulut API: FAL_KEY gerekli · Yerel VRAM gerekmez",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "fal",
        "anahtarlar": ("FAL_KEY",),
        "fal_i2v": "fal-ai/bytedance/seedance/v1.5/pro/image-to-video",
        "fal_t2v": "fal-ai/bytedance/seedance/v1.5/pro/text-to-video",
        "dogrulama_tarihi": None,  # fiyat resmi sayfadan doğrulanınca YYYY-AA-GG yaz
        "maliyet_sn_usd": 0.12,
    },
    "fal_seedance25": {
        "ad": "Seedance 2 (fal.ai)",
        "kisa": "Bulut amiral gemisi — Seedance 2 (fal.ai)",
        "aciklama": "Seedance 2 (veya tanımlı FAL_SEEDANCE25_MODEL) ile en üst düzey sinematik fizik ve kamera kontrolü.",
        "gereksinimler": "Bulut API: FAL_KEY gerekli · Yerel VRAM gerekmez",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "fal",
        "anahtarlar": ("FAL_KEY",),
        "fal_i2v": "fal-ai/bytedance/seedance/v2/image-to-video",
        "fal_t2v": "fal-ai/bytedance/seedance/v2/text-to-video",
        "dogrulama_tarihi": None,  # fiyat resmi sayfadan doğrulanınca YYYY-AA-GG yaz
        "maliyet_sn_usd": 0.30,
    },
    "fal_kling": {
        "ad": "Kling AI (fal.ai)",
        "kisa": "Bulut sinematik video — Kling AI (fal.ai)",
        "aciklama": "Kling 2.1 video modelini fal.ai üzerinden çalıştırır. Akıcı karakter ve kamera hareketi.",
        "gereksinimler": "Bulut API: FAL_KEY gerekli · Yerel VRAM gerekmez",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "fal",
        "anahtarlar": ("FAL_KEY",),
        "fal_i2v": "fal-ai/kling-video/v2.1/standard/image-to-video",
        "fal_t2v": "fal-ai/kling-video/v2.1/standard/text-to-video",
        "dogrulama_tarihi": None,  # fiyat resmi sayfadan doğrulanınca YYYY-AA-GG yaz
        "maliyet_sn_usd": 0.07,
    },
    "fal_veo3": {
        "ad": "Google Veo 3.1 (fal.ai)",
        "kisa": "Bulut sinema kalitesi — Veo 3.1 Fast (fal.ai)",
        "aciklama": "Google Veo 3.1 Fast modelini fal.ai üzerinden çalıştırır.",
        "gereksinimler": "Bulut API: FAL_KEY gerekli · Yerel VRAM gerekmez",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "fal",
        "anahtarlar": ("FAL_KEY",),
        "fal_i2v": "fal-ai/veo3.1/fast/image-to-video",
        "fal_t2v": "fal-ai/veo3.1/fast",
        "dogrulama_tarihi": None,  # fiyat resmi sayfadan doğrulanınca YYYY-AA-GG yaz
        "maliyet_sn_usd": 0.15,
    },
    "veo_direct": {
        "ad": "Google Veo (Doğrudan)",
        "kisa": "Google Gemini/Veo API doğrudan video üretimi",
        "aciklama": "Google Gemini API (VEO_API_KEY veya GEMINI_API_KEY) üzerinden doğrudan Veo 3 Fast video üretir.",
        "gereksinimler": "Bulut API: VEO_API_KEY veya GEMINI_API_KEY gerekli",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "veo_direct",
        "anahtarlar": ("VEO_API_KEY",),
        "yedek_anahtar": "GEMINI_API_KEY",
        "dogrulama_tarihi": None,  # fiyat resmi sayfadan doğrulanınca YYYY-AA-GG yaz
        "maliyet_sn_usd": 0.15,
    },
    "fal_hailuo": {
        "ad": "Hailuo / MiniMax (fal.ai)",
        "kisa": "Ekonomik bulut video — Hailuo 02 (fal.ai)",
        "aciklama": "MiniMax Hailuo 02 modelini fal.ai üzerinden ekonomik maliyetle çalıştırır.",
        "gereksinimler": "Bulut API: FAL_KEY gerekli · Yerel VRAM gerekmez",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "fal",
        "anahtarlar": ("FAL_KEY",),
        "fal_i2v": "fal-ai/minimax/hailuo-02/standard/image-to-video",
        "fal_t2v": "fal-ai/minimax/hailuo-02/standard/text-to-video",
        "dogrulama_tarihi": None,  # fiyat resmi sayfadan doğrulanınca YYYY-AA-GG yaz
        "maliyet_sn_usd": 0.05,
    },
}


def bulut_motor_mu(motor: str) -> bool:
    return motor in BULUT_MOTORLAR


def bulut_anahtar_hazir(motor: str) -> tuple[bool, list[str]]:
    """Bulut motorunun gerekli API anahtarlarının tanımlı olup olmadığını döndürür."""
    bilgi = BULUT_MOTORLAR.get(motor)
    if not bilgi:
        return False, [f"Bilinmeyen bulut motoru: {motor}"]
    eksikler = []
    for k in bilgi["anahtarlar"]:
        if not anahtar_oku(k):
            yedek = bilgi.get("yedek_anahtar")
            if yedek and anahtar_oku(yedek):
                continue
            eksikler.append(k)
    return (len(eksikler) == 0), eksikler


def tahmini_maliyet_usd(motor: str, sure_sn: float = 5.0) -> float:
    """Bulut motoru için sahne başı tahmini USD maliyetini döndürür (yerel motorlar 0.0)."""
    bilgi = BULUT_MOTORLAR.get(motor)
    if not bilgi:
        return 0.0
    sn = max(2.0, min(15.0, float(sure_sn or 5.0)))
    return round(bilgi["maliyet_sn_usd"] * sn, 3)


GOREV_DOSYA = ".bulut_gorev.json"
HARCAMA_YOL = os.path.join(KOK, "cikti", ".harcama.json")
DENEME = 3
_bekle = time.sleep  # testler sahte saatle değiştirir


def _http_json(url: str, *, method: str = "GET", headers: dict | None = None, body: dict | None = None, timeout: int = 60) -> dict:
    """JSON isteği; 429 ve (yalnız GET'te) 5xx / bağlantı hatasında üstel beklemeyle en çok 3 deneme.

    POST 5xx'te tekrarlanmaz: görev sağlayıcıda oluşmuş olabilir, iki kez ücret ödenmesin.
    """
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"User-Agent": "MaskotStudio/0.4", **(headers or {})}
    if data is not None and "Content-Type" not in hdrs:
        hdrs["Content-Type"] = "application/json"
    for deneme in range(DENEME):
        son = deneme == DENEME - 1
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            gecici = err.code == 429 or (err.code >= 500 and method == "GET")
            if gecici and not son:
                _bekle(2 ** deneme * 2)
                continue
            detay = ""
            try:
                detay = err.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                pass
            raise RuntimeError(f"Bulut API hatası ({err.code}): {detay}")
        except (urllib.error.URLError, TimeoutError) as err:
            if method == "GET" and not son:
                _bekle(2 ** deneme * 2)
                continue
            raise RuntimeError(f"Bulut sağlayıcısına ulaşılamadı: {getattr(err, 'reason', err)}")


def _dosya_indir(url: str, hedef: str, headers: dict | None = None) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(hedef)), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "MaskotStudio/0.4", **(headers or {})})
    gecici = hedef + ".tmp"
    with urllib.request.urlopen(req, timeout=180) as resp, open(gecici, "wb") as f:
        while parca := resp.read(256 * 1024):
            f.write(parca)
    os.replace(gecici, hedef)
    return hedef


def _gorsel_mime(yol: str) -> str:
    ext = os.path.splitext(yol)[1].lower().lstrip(".")
    return {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(ext, "image/png")


def _gorsel_data_uri(yol: str) -> str:
    with open(yol, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{_gorsel_mime(yol)};base64,{b64}"


def _gorev_kayitlari(hedef: str) -> tuple[str, dict]:
    yol = os.path.join(os.path.dirname(os.path.abspath(hedef)), GOREV_DOSYA)
    try:
        with open(yol, encoding="utf-8") as f:
            veri = json.load(f)
        return yol, veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return yol, {}


def _gorev_yaz(hedef: str, kayit: dict | None) -> None:
    yol, veri = _gorev_kayitlari(hedef)
    ad = os.path.basename(hedef)
    if kayit is None:
        veri.pop(ad, None)
    else:
        veri[ad] = kayit
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    if not veri:
        if os.path.isfile(yol):
            os.remove(yol)
        return
    with open(yol + ".tmp", "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
    os.replace(yol + ".tmp", yol)


def _gorev_bekle(hedef: str, imza: str, gonder, sorgula, *, aralik: float = 3.0, zaman_asimi: float = 420, log_cb=None) -> str:
    """Ortak gönder → bekle → indir iskeleti.

    gonder() -> dict (JSON'a yazılabilir görev bilgisi). sorgula(gorev) -> ("bitti", url, basliklar) |
    ("hata", mesaj, None) | ("bekle", None, None). Görev, sahne klasöründeki .bulut_gorev.json'a yazılır;
    aynı istem/ayarla yeniden başlarsa ödenmiş görev yeniden gönderilmez, kaldığı yerden sorgulanır.
    """
    _, kayitlar = _gorev_kayitlari(hedef)
    eski = kayitlar.get(os.path.basename(hedef))
    if eski and eski.get("imza") == imza:
        gorev = eski["gorev"]
        if log_cb:
            log_cb("Önceki bulut görevi bulundu, kaldığı yerden sorgulanıyor…")
    else:
        gorev = gonder()
        _gorev_yaz(hedef, {"imza": imza, "gorev": gorev, "zaman": time.time()})
    son_zaman = time.time() + zaman_asimi
    while time.time() < son_zaman:
        durum, deger, basliklar = sorgula(gorev)
        if durum == "bitti":
            _dosya_indir(deger, hedef, headers=basliklar)
            _gorev_yaz(hedef, None)
            return hedef
        if durum == "hata":
            _gorev_yaz(hedef, None)
            raise RuntimeError(deger)
        _bekle(aralik)
    # Görev kaydı bilerek silinmez: sağlayıcıda sürüyor olabilir, sonraki denemede sorgulanır
    raise RuntimeError("Bulut görevi zaman aşımına uğradı. Yeniden başlatınca aynı görev sorgulanır (yeniden ücret alınmaz).")


def _fal_uret(bilgi: dict, istem: str, hedef: str, *, gorsel_yol: str | None = None, sure_sn: float = 5.0, en_boy: str = "9:16", log_cb=None) -> str:
    anahtar = anahtar_oku("FAL_KEY")
    if not anahtar:
        raise RuntimeError("FAL_KEY kayıtlı değil (Ayarlar > API Anahtarları).")
    ozel_model = anahtar_oku("FAL_SEEDANCE25_MODEL") if bilgi is BULUT_MOTORLAR.get("fal_seedance25") else None
    i2v = bool(gorsel_yol and os.path.isfile(gorsel_yol))
    model_id = ozel_model or (bilgi["fal_i2v"] if i2v else bilgi["fal_t2v"])
    hdrs = {"Authorization": f"Key {anahtar}"}
    govde = {
        "prompt": istem,
        "aspect_ratio": en_boy if en_boy in ("9:16", "16:9", "1:1") else "9:16",
        "duration": "5" if sure_sn <= 6.5 else "10",
    }
    if i2v:
        govde["image_url"] = _gorsel_data_uri(gorsel_yol)

    def gonder():
        if log_cb:
            log_cb(f"fal.ai kuyruğuna gönderiliyor ({model_id})…")
        g = _http_json(f"https://queue.fal.run/{model_id}", method="POST", headers=hdrs, body=govde, timeout=60)
        hazir = (g.get("video") or {}).get("url") if isinstance(g.get("video"), dict) else None
        if not hazir and not (g.get("status_url") and g.get("response_url")):
            raise RuntimeError(f"fal.ai beklenmeyen yanıt döndürdü: {g}")
        return {"status_url": g.get("status_url"), "response_url": g.get("response_url"), "video_url": hazir}

    def sorgula(g):
        if g.get("video_url"):
            return "bitti", g["video_url"], None
        st = (_http_json(g["status_url"], headers=hdrs, timeout=30).get("status") or "").upper()
        if st == "COMPLETED":
            sonuc = _http_json(g["response_url"], headers=hdrs, timeout=60)
            url = (sonuc.get("video") or {}).get("url") or sonuc.get("video_url")
            return ("bitti", url, None) if url else ("hata", "fal.ai yanıtında video bağlantısı bulunamadı.", None)
        if st in ("FAILED", "CANCELLED"):
            return "hata", f"fal.ai görevi başarısız oldu: {st}", None
        return "bekle", None, None

    imza = _imza(model_id, govde)
    return _gorev_bekle(hedef, imza, gonder, sorgula, aralik=3.0, log_cb=log_cb)


def _veo_direct_uret(istem: str, hedef: str, *, gorsel_yol: str | None = None, sure_sn: float = 5.0, en_boy: str = "9:16", log_cb=None) -> str:
    anahtar = anahtar_oku("VEO_API_KEY") or anahtar_oku("GEMINI_API_KEY")
    if not anahtar:
        raise RuntimeError("VEO_API_KEY veya GEMINI_API_KEY kayıtlı değil.")
    model = anahtar_oku("VEO_MODEL") or "veo-3.0-fast-generate-001"
    base = "https://generativelanguage.googleapis.com/v1beta"
    hdrs = {"x-goog-api-key": anahtar}
    ornek = {"prompt": istem}
    if gorsel_yol and os.path.isfile(gorsel_yol):
        with open(gorsel_yol, "rb") as f:
            ornek["image"] = {"bytesBase64Encoded": base64.b64encode(f.read()).decode("ascii"), "mimeType": _gorsel_mime(gorsel_yol)}
    govde = {
        "instances": [ornek],
        "parameters": {
            "aspectRatio": en_boy if en_boy in ("9:16", "16:9") else "9:16",
            "durationSeconds": 6 if sure_sn <= 6.5 else 8,
        },
    }

    def gonder():
        if log_cb:
            log_cb(f"Google Veo ({model}) görevi başlatılıyor…")
        op = _http_json(f"{base}/models/{model}:predictLongRunning", method="POST", headers=hdrs, body=govde, timeout=60)
        if not op.get("name"):
            raise RuntimeError(f"Google Veo işlem adı döndürmedi: {op}")
        return {"op": op["name"]}

    def sorgula(g):
        st = _http_json(f"{base}/{g['op']}", headers=hdrs, timeout=30)
        if not st.get("done"):
            return "bekle", None, None
        if st.get("error"):
            return "hata", f"Google Veo hatası: {st['error']}", None
        samples = ((st.get("response") or {}).get("generateVideoResponse") or {}).get("generatedSamples") or []
        uri = (samples[0].get("video") or {}).get("uri") if samples else None
        return ("bitti", uri, hdrs) if uri else ("hata", "Google Veo yanıtında video URI bulunamadı.", None)

    return _gorev_bekle(hedef, _imza(model, govde), gonder, sorgula, aralik=4.0, log_cb=log_cb)


def _imza(model: str, govde: dict) -> str:
    return hashlib.sha256(json.dumps([model, govde], sort_keys=True).encode("utf-8")).hexdigest()[:16]


def harcama_ekle(usd: float, yol: str = HARCAMA_YOL) -> dict:
    """Başarıyla biten bulut işinin TAHMİNİ maliyetini aylık toplama ekler (gerçek fatura değildir)."""
    ay = time.strftime("%Y-%m")
    try:
        with open(yol, encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        veri = {}
    kayit = veri.setdefault(ay, {"tahmini_usd": 0.0, "is_sayisi": 0})
    kayit["tahmini_usd"] = round(kayit["tahmini_usd"] + float(usd or 0), 3)
    kayit["is_sayisi"] += 1
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol + ".tmp", "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
    os.replace(yol + ".tmp", yol)
    return kayit


def bu_ay_harcama(yol: str = HARCAMA_YOL) -> dict:
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f).get(time.strftime("%Y-%m")) or {"tahmini_usd": 0.0, "is_sayisi": 0}
    except (OSError, ValueError, AttributeError):
        return {"tahmini_usd": 0.0, "is_sayisi": 0}


def bulut_video_uret(motor: str, istem: str, hedef: str, *, gorsel_yol: str | None = None, sure_sn: float = 5.0, en_boy: str = "9:16", log_cb=None) -> str:
    """Seçilen bulut video motoruyla klip üretip hedef MP4 yoluna kaydeder."""
    bilgi = BULUT_MOTORLAR.get(motor)
    if not bilgi:
        raise ValueError(f"Bilinmeyen bulut motoru: {motor}")
    if studyo_ayar_oku().get("bulut_kapali") == "1":
        raise RuntimeError("Bulut üretimi Ayarlar'dan kapatıldı.")
    sag = bilgi["saglayici"]
    if sag == "fal":
        sonuc = _fal_uret(bilgi, istem, hedef, gorsel_yol=gorsel_yol, sure_sn=sure_sn, en_boy=en_boy, log_cb=log_cb)
    elif sag == "veo_direct":
        sonuc = _veo_direct_uret(istem, hedef, gorsel_yol=gorsel_yol, sure_sn=sure_sn, en_boy=en_boy, log_cb=log_cb)
    else:
        raise ValueError(f"Desteklenmeyen bulut sağlayıcı: {sag}")
    harcama_ekle(tahmini_maliyet_usd(motor, sure_sn))
    return sonuc
