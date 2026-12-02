"""Bulut video motoru adaptörleri (fal.ai, BytePlus ModelArk, Kling AI doğrudan, Google Veo doğrudan).

Harici pip paketi gerektirmez (yalnız Python stdlib: urllib, hmac, hashlib, base64, json).
API anahtarları `uretim.ayarlar.anahtar_oku` üzerinden `.env` dosyasından okunur; loglara asla yazılmaz.
"""
import base64
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request

from uretim.ayarlar import anahtar_oku

BULUT_MOTORLAR = {
    "fal_seedance2": {
        "ad": "Seedance 2.0 (fal.ai)",
        "kisa": "Bulut sinematik video — Seedance 2.0 (fal.ai)",
        "aciklama": "ByteDance Seedance 2.0 modelini fal.ai üzerinden çalıştırır. Yerel GPU kullanmaz, 1080p sinematik klip üretir.",
        "gereksinimler": "Bulut API: FAL_KEY gerekli · Yerel VRAM gerekmez",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "fal",
        "anahtarlar": ("FAL_KEY",),
        "fal_i2v": "fal-ai/bytedance/seedance/v1.5/pro/image-to-video",
        "fal_t2v": "fal-ai/bytedance/seedance/v1.5/pro/text-to-video",
        "maliyet_sn_usd": 0.12,
    },
    "fal_seedance25": {
        "ad": "Seedance 2.5 Pro (fal.ai)",
        "kisa": "Bulut amiral gemisi — Seedance 2.5 Pro (fal.ai)",
        "aciklama": "Seedance 2.5 Pro (veya tanımlı FAL_SEEDANCE25_MODEL) ile en üst düzey sinematik fizik ve kamera kontrolü.",
        "gereksinimler": "Bulut API: FAL_KEY gerekli · Yerel VRAM gerekmez",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "fal",
        "anahtarlar": ("FAL_KEY",),
        "fal_i2v": "fal-ai/bytedance/seedance/v2/image-to-video",
        "fal_t2v": "fal-ai/bytedance/seedance/v2/text-to-video",
        "maliyet_sn_usd": 0.30,
    },
    "byteplus_seedance": {
        "ad": "Seedance (BytePlus Doğrudan)",
        "kisa": "BytePlus ModelArk doğrudan Seedance API",
        "aciklama": "ByteDance'in resmi BytePlus ModelArk API'si üzerinden aracısız en düşük maliyetli Seedance video üretimi.",
        "gereksinimler": "Bulut API: BYTEPLUS_API_KEY gerekli · Yerel VRAM gerekmez",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "byteplus",
        "anahtarlar": ("BYTEPLUS_API_KEY",),
        "maliyet_sn_usd": 0.08,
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
        "maliyet_sn_usd": 0.07,
    },
    "kling_direct": {
        "ad": "Kling AI (Doğrudan)",
        "kisa": "Kling AI resmi API (Access + Secret Key)",
        "aciklama": "Kling AI resmi API'sine doğrudan JWT ile bağlanarak video üretir.",
        "gereksinimler": "Bulut API: KLING_ACCESS_KEY + KLING_SECRET_KEY gerekli",
        "gorsel_gerekli": False,
        "bulut": True,
        "saglayici": "kling_direct",
        "anahtarlar": ("KLING_ACCESS_KEY", "KLING_SECRET_KEY"),
        "maliyet_sn_usd": 0.06,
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


def _http_json(url: str, *, method: str = "GET", headers: dict | None = None, body: dict | None = None, timeout: int = 60) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"User-Agent": "MaskotStudio/0.4", **(headers or {})}
    if data is not None and "Content-Type" not in hdrs:
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detay = ""
        try:
            detay = err.read().decode("utf-8", errors="ignore")[:300]
        except Exception:
            pass
        raise RuntimeError(f"Bulut API hatası ({err.code}): {detay}")


def _dosya_indir(url: str, hedef: str, headers: dict | None = None) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(hedef)), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "MaskotStudio/0.4", **(headers or {})})
    gecici = hedef + ".tmp"
    with urllib.request.urlopen(req, timeout=180) as resp, open(gecici, "wb") as f:
        while parca := resp.read(256 * 1024):
            f.write(parca)
    os.replace(gecici, hedef)
    return hedef


def _gorsel_data_uri(yol: str) -> str:
    ext = os.path.splitext(yol)[1].lower().lstrip(".")
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(ext, "image/png")
    with open(yol, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _kling_jwt(access_key: str, secret_key: str) -> str:
    """Harici paket olmadan Kling AI için HS256 JWT üretir."""
    def _b64u(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    now = int(time.time())
    header = _b64u(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64u(json.dumps({"iss": access_key, "exp": now + 1800, "nbf": now - 5}, separators=(",", ":")).encode("utf-8"))
    imza = hmac.new(secret_key.encode("utf-8"), f"{header}.{payload}".encode("ascii"), hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64u(imza)}"


def _fal_uret(bilgi: dict, istem: str, hedef: str, *, gorsel_yol: str | None = None, sure_sn: float = 5.0, en_boy: str = "9:16", log_cb=None) -> str:
    anahtar = anahtar_oku("FAL_KEY")
    if not anahtar:
        raise RuntimeError("FAL_KEY kayıtlı değil (Ayarlar > API Anahtarları).")
    ozel_model = anahtar_oku("FAL_SEEDANCE25_MODEL") if bilgi is BULUT_MOTORLAR.get("fal_seedance25") else None
    model_id = ozel_model or (bilgi["fal_i2v"] if (gorsel_yol and os.path.isfile(gorsel_yol)) else bilgi["fal_t2v"])
    hdrs = {"Authorization": f"Key {anahtar}"}
    govde = {
        "prompt": istem,
        "aspect_ratio": en_boy if en_boy in ("9:16", "16:9", "1:1") else "9:16",
        "duration": "5" if sure_sn <= 6.5 else "10",
    }
    if gorsel_yol and os.path.isfile(gorsel_yol):
        govde["image_url"] = _gorsel_data_uri(gorsel_yol)

    if log_cb:
        log_cb(f"fal.ai kuyruğuna gönderiliyor ({model_id})…")
    gonder = _http_json(f"https://queue.fal.run/{model_id}", method="POST", headers=hdrs, body=govde, timeout=60)
    status_url = gonder.get("status_url")
    response_url = gonder.get("response_url")
    if not status_url or not response_url:
        video_url = ((gonder.get("video") or {}).get("url") if isinstance(gonder.get("video"), dict) else None)
        if video_url:
            return _dosya_indir(video_url, hedef)
        raise RuntimeError(f"fal.ai beklenmeyen yanıt döndürdü: {gonder}")

    son_zaman = time.time() + 420
    while time.time() < son_zaman:
        durum = _http_json(status_url, headers=hdrs, timeout=30)
        st = (durum.get("status") or "").upper()
        if st == "COMPLETED":
            sonuc = _http_json(response_url, headers=hdrs, timeout=60)
            video_url = (sonuc.get("video") or {}).get("url") or sonuc.get("video_url")
            if not video_url:
                raise RuntimeError("fal.ai yanıtında video bağlantısı bulunamadı.")
            return _dosya_indir(video_url, hedef)
        if st in ("FAILED", "CANCELLED"):
            raise RuntimeError(f"fal.ai görevi başarısız oldu: {durum.get('error') or st}")
        time.sleep(3.0)
    raise RuntimeError("fal.ai video üretimi zaman aşımına uğradı.")


def _byteplus_uret(istem: str, hedef: str, *, gorsel_yol: str | None = None, sure_sn: float = 5.0, en_boy: str = "9:16", log_cb=None) -> str:
    anahtar = anahtar_oku("BYTEPLUS_API_KEY")
    if not anahtar:
        raise RuntimeError("BYTEPLUS_API_KEY kayıtlı değil (Ayarlar > API Anahtarları).")
    model = anahtar_oku("BYTEPLUS_SEEDANCE_MODEL") or "seedance-1-5-pro-251215"
    hdrs = {"Authorization": f"Bearer {anahtar}"}
    icerik = [{"type": "text", "text": f"{istem} --ratio {en_boy} --dur {5 if sure_sn <= 6.5 else 10}"}]
    if gorsel_yol and os.path.isfile(gorsel_yol):
        icerik.append({"type": "image_url", "image_url": {"url": _gorsel_data_uri(gorsel_yol)}})

    if log_cb:
        log_cb(f"BytePlus ModelArk görevi başlatılıyor ({model})…")
    base = "https://ark.ap-southeast.bytepluses.com/api/v3/contents/generations/tasks"
    res = _http_json(base, method="POST", headers=hdrs, body={"model": model, "content": icerik}, timeout=60)
    task_id = res.get("id")
    if not task_id:
        raise RuntimeError(f"BytePlus görev ID döndürmedi: {res}")

    son_zaman = time.time() + 420
    while time.time() < son_zaman:
        st = _http_json(f"{base}/{task_id}", headers=hdrs, timeout=30)
        durum = (st.get("status") or "").lower()
        if durum == "succeeded":
            video_url = (st.get("content") or {}).get("video_url")
            if not video_url:
                raise RuntimeError("BytePlus yanıtında video_url bulunamadı.")
            return _dosya_indir(video_url, hedef)
        if durum in ("failed", "canceled", "cancelled"):
            raise RuntimeError(f"BytePlus görevi başarısız: {st.get('error') or durum}")
        time.sleep(3.5)
    raise RuntimeError("BytePlus Seedance görevi zaman aşımına uğradı.")


def _kling_direct_uret(istem: str, hedef: str, *, gorsel_yol: str | None = None, sure_sn: float = 5.0, en_boy: str = "9:16", log_cb=None) -> str:
    ak = anahtar_oku("KLING_ACCESS_KEY")
    sk = anahtar_oku("KLING_SECRET_KEY")
    if not ak or not sk:
        raise RuntimeError("KLING_ACCESS_KEY ve KLING_SECRET_KEY kayıtlı değil.")
    token = _kling_jwt(ak, sk)
    hdrs = {"Authorization": f"Bearer {token}"}
    i2v = bool(gorsel_yol and os.path.isfile(gorsel_yol))
    uc = "https://api.klingai.com/v1/videos/" + ("image2video" if i2v else "text2video")
    govde = {
        "model_name": "kling-v2-1",
        "prompt": istem,
        "duration": "5" if sure_sn <= 6.5 else "10",
        "aspect_ratio": en_boy if en_boy in ("9:16", "16:9", "1:1") else "9:16",
    }
    if i2v:
        with open(gorsel_yol, "rb") as f:
            govde["image"] = base64.b64encode(f.read()).decode("ascii")

    if log_cb:
        log_cb("Kling AI (doğrudan) görevi gönderiliyor…")
    res = _http_json(uc, method="POST", headers=hdrs, body=govde, timeout=60)
    task_id = (res.get("data") or {}).get("task_id")
    if not task_id:
        raise RuntimeError(f"Kling AI görev başlatılamadı: {res}")

    son_zaman = time.time() + 420
    while time.time() < son_zaman:
        st = _http_json(f"{uc}/{task_id}", headers=hdrs, timeout=30)
        data = st.get("data") or {}
        durum = (data.get("task_status") or "").lower()
        if durum == "succeed":
            videolar = (data.get("task_result") or {}).get("videos") or []
            if not videolar or not videolar[0].get("url"):
                raise RuntimeError("Kling AI yanıtında video URL bulunamadı.")
            return _dosya_indir(videolar[0]["url"], hedef)
        if durum == "failed":
            raise RuntimeError(f"Kling AI görevi başarısız: {data.get('task_status_msg') or durum}")
        time.sleep(3.5)
    raise RuntimeError("Kling AI görevi zaman aşımına uğradı.")


def _veo_direct_uret(istem: str, hedef: str, *, gorsel_yol: str | None = None, sure_sn: float = 5.0, en_boy: str = "9:16", log_cb=None) -> str:
    anahtar = anahtar_oku("VEO_API_KEY") or anahtar_oku("GEMINI_API_KEY")
    if not anahtar:
        raise RuntimeError("VEO_API_KEY veya GEMINI_API_KEY kayıtlı değil.")
    model = anahtar_oku("VEO_MODEL") or "veo-3.0-fast-generate-001"
    base = "https://generativelanguage.googleapis.com/v1beta"
    hdrs = {"x-goog-api-key": anahtar}
    ornek = {"prompt": istem}
    if gorsel_yol and os.path.isfile(gorsel_yol):
        ext = os.path.splitext(gorsel_yol)[1].lower().lstrip(".")
        mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(ext, "image/png")
        with open(gorsel_yol, "rb") as f:
            ornek["image"] = {
                "bytesBase64Encoded": base64.b64encode(f.read()).decode("ascii"),
                "mimeType": mime,
            }
    govde = {
        "instances": [ornek],
        "parameters": {
            "aspectRatio": en_boy if en_boy in ("9:16", "16:9") else "9:16",
            "durationSeconds": 6 if sure_sn <= 6.5 else 8,
        },
    }
    if log_cb:
        log_cb(f"Google Veo ({model}) görevi başlatılıyor…")
    op = _http_json(f"{base}/models/{model}:predictLongRunning", method="POST", headers=hdrs, body=govde, timeout=60)
    op_name = op.get("name")
    if not op_name:
        raise RuntimeError(f"Google Veo işlem adı döndürmedi: {op}")

    son_zaman = time.time() + 420
    while time.time() < son_zaman:
        st = _http_json(f"{base}/{op_name}", headers=hdrs, timeout=30)
        if st.get("done"):
            if st.get("error"):
                raise RuntimeError(f"Google Veo hatası: {st['error']}")
            samples = ((st.get("response") or {}).get("generateVideoResponse") or {}).get("generatedSamples") or []
            uri = (samples[0].get("video") or {}).get("uri") if samples else None
            if not uri:
                raise RuntimeError("Google Veo yanıtında video URI bulunamadı.")
            return _dosya_indir(uri, hedef, headers=hdrs)
        time.sleep(4.0)
    raise RuntimeError("Google Veo görevi zaman aşımına uğradı.")


def bulut_video_uret(motor: str, istem: str, hedef: str, *, gorsel_yol: str | None = None, sure_sn: float = 5.0, en_boy: str = "9:16", log_cb=None) -> str:
    """Seçilen bulut video motoruyla klip üretip hedef MP4 yoluna kaydeder."""
    bilgi = BULUT_MOTORLAR.get(motor)
    if not bilgi:
        raise ValueError(f"Bilinmeyen bulut motoru: {motor}")
    sag = bilgi["saglayici"]
    if sag == "fal":
        return _fal_uret(bilgi, istem, hedef, gorsel_yol=gorsel_yol, sure_sn=sure_sn, en_boy=en_boy, log_cb=log_cb)
    if sag == "byteplus":
        return _byteplus_uret(istem, hedef, gorsel_yol=gorsel_yol, sure_sn=sure_sn, en_boy=en_boy, log_cb=log_cb)
    if sag == "kling_direct":
        return _kling_direct_uret(istem, hedef, gorsel_yol=gorsel_yol, sure_sn=sure_sn, en_boy=en_boy, log_cb=log_cb)
    if sag == "veo_direct":
        return _veo_direct_uret(istem, hedef, gorsel_yol=gorsel_yol, sure_sn=sure_sn, en_boy=en_boy, log_cb=log_cb)
    raise ValueError(f"Desteklenmeyen bulut sağlayıcı: {sag}")
