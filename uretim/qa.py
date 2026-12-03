"""Üretilen video, ses ve altyazı çıktılarının otomatik kalite kontrolü."""
import difflib
import os
import re
import subprocess

import numpy as np
import soundfile as sf

from uretim.ortak import ffmpeg_yolu, temizlik_db


def _tr_norm(metin):
    """Türkçe büyük/küçük harf, kesme işareti ve noktalama temizliğiyle kelime listesi döndür."""
    s = (metin or "").replace("İ", "i").replace("I", "ı").lower()
    s = s.replace("'", "").replace("’", "")
    return re.findall(r"[a-zçğıöşü0-9]+", s)


def video_bilgisi(video_yolu):
    """FFmpeg stderr çıktısından video çözünürlüğü, süre, fps ve akış bilgisini okur."""
    if not os.path.isfile(video_yolu):
        raise FileNotFoundError(f"Video dosyası yok: {video_yolu}")
    ff = ffmpeg_yolu()
    proc = subprocess.run([ff, "-hide_banner", "-i", video_yolu],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          encoding="utf-8", errors="replace")
    bilgi = proc.stderr

    sure_m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", bilgi)
    sure_sn = None
    if sure_m:
        sure_sn = int(sure_m.group(1)) * 3600 + int(sure_m.group(2)) * 60 + float(sure_m.group(3))

    akislar = re.findall(r"^\s*Stream #\d+:\d+[^\n]*?:\s*(Video|Audio):\s*([^\n]+)",
                         bilgi, re.MULTILINE)
    video = next((detay for tur, detay in akislar
                  if tur == "Video" and "(attached pic)" not in detay), "")
    video_m = re.search(r"^([^,\s]+).*?,\s*(\d{1,5})x(\d{1,5})\b", video)
    fps_m = re.search(r"(\d+(?:\.\d+)?)\s*fps\b", video)
    ses_var = any(tur == "Audio" for tur, _ in akislar)

    return {
        "dosya": os.path.abspath(video_yolu),
        "boyut_kb": round(os.path.getsize(video_yolu) / 1024.0, 1),
        "sure_sn": round(sure_sn, 2) if sure_sn is not None else None,
        "video_var": bool(video_m),
        "kodek": video_m.group(1) if video_m else None,
        "genislik": int(video_m.group(2)) if video_m else None,
        "yukseklik": int(video_m.group(3)) if video_m else None,
        "fps": round(float(fps_m.group(1)), 2) if fps_m else None,
        "ses_var": ses_var,
    }


def ses_bilgisi(ses_yolu):
    """WAV dosyasının süre, RMS, tepe ve temizlik (dB) metriklerini hesaplar."""
    if not os.path.isfile(ses_yolu):
        raise FileNotFoundError(f"Ses dosyası yok: {ses_yolu}")
    wav, sr = sf.read(ses_yolu, dtype="float32")
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    rms = float(np.sqrt(np.mean(wav ** 2))) if len(wav) else 0.0
    tepe = float(np.max(np.abs(wav))) if len(wav) else 0.0
    return {
        "dosya": os.path.abspath(ses_yolu),
        "sure_sn": round(len(wav) / float(sr), 2) if sr else 0.0,
        "ornekleme_hizi": int(sr),
        "rms_db": round(20.0 * np.log10(rms + 1e-9), 1),
        "tepe_db": round(20.0 * np.log10(tepe + 1e-9), 1),
        "temizlik_db": round(temizlik_db(wav, sr), 1),
    }


SAYI_KOKLERI = ("sıfır", "bir", "iki", "üç", "dört", "dörd", "beş", "altı", "yedi", "sekiz", "dokuz", "on",
                "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan", "yüz", "bin",
                "milyon", "milyar")


def _sayi_kelimesi_mi(k):
    """'dörtte', 'dördünü' gibi ekli sayı kelimeleri; 'binlerce' (5 harf ek) sayı sayılmaz."""
    return any(k.startswith(r) and len(k) - len(r) <= 4 for r in SAYI_KOKLERI)


def metin_ortusme(hedef_metin, transkript):
    """Kaynak metindeki kelimelerin kaçının transkriptte geçtiğini hesaplar."""
    hedef = _tr_norm(hedef_metin)
    okunan = set(_tr_norm(transkript))
    if any(c.isdigit() for k in okunan for c in k):  # Whisper sayıyı rakamla yazdıysa yazıyla gelen sayıyı sayma
        hedef = [k for k in hedef if not _sayi_kelimesi_mi(k)]
    if not hedef:
        return {"oran": 1.0, "eksik": [], "hedef_kelime": 0, "okunan_kelime": len(okunan)}
    bitisik = "".join(_tr_norm(transkript))

    def _duyuldu(k):
        # Whisper özel adları bölerek ("Vox CPM") ya da Türkçe yazımla ("gigabaytlik") yazar; bunlar okuma hatası değil
        return (k in okunan or (len(k) >= 5 and k in bitisik)
                or bool(difflib.get_close_matches(k, okunan, n=1, cutoff=0.8)))

    eksik = sorted({k for k in hedef if not _duyuldu(k)})
    eslesen = sum(1 for k in hedef if k not in eksik)
    return {
        "oran": round(eslesen / len(hedef), 3),
        "eksik": eksik[:15],
        "hedef_kelime": len(hedef),
        "okunan_kelime": len(_tr_norm(transkript)),
    }


def kalite_kontrol(video_yolu, anlatim_yolu, kaynak_metin=None, transkript=None,
                   hedef_gen=1080, hedef_yuk=1920, min_temizlik_db=45.0):
    """Üretilen video ve anlatım üzerinde kapsamlı kalite kontrolü yürütür."""
    hatalar = []
    uyarilar = []
    kontroller = []

    v = video_bilgisi(video_yolu)
    s = ses_bilgisi(anlatim_yolu)
    metrikler = {"video": v, "anlatim": s}

    def _ekle(ad, durum, aciklama):
        kontroller.append({"ad": ad, "durum": durum, "aciklama": aciklama})
        if durum == "hata":
            hatalar.append(f"{ad}: {aciklama}")
        elif durum == "uyari":
            uyarilar.append(f"{ad}: {aciklama}")

    if v["video_var"] and v["boyut_kb"] > 10:
        _ekle("Video akışı", "ok", f"{v['kodek']}, {v['boyut_kb']} KB")
    else:
        _ekle("Video akışı", "hata", "Geçerli video akışı yok veya dosya çok küçük")

    if v["genislik"] == hedef_gen and v["yukseklik"] == hedef_yuk:
        _ekle("Çözünürlük", "ok", f"{v['genislik']}x{v['yukseklik']} @ {v['fps']} fps")
    else:
        _ekle("Çözünürlük", "hata", f"Beklenen {hedef_gen}x{hedef_yuk}, çıkan {v['genislik']}x{v['yukseklik']}")

    if v["ses_var"]:
        _ekle("Ses akışı", "ok", "Video içinde ses akışı mevcut")
    else:
        _ekle("Ses akışı", "hata", "Video dosyasında ses akışı yok")

    beklenen_sure = s["sure_sn"] + 0.6
    if v["sure_sn"] is not None and abs(v["sure_sn"] - beklenen_sure) <= 1.2:
        _ekle("Süre uyumu", "ok", f"Video {v['sure_sn']} sn / Anlatım {s['sure_sn']} sn")
    else:
        _ekle("Süre uyumu", "uyari", f"Video {v['sure_sn']} sn, beklenen ~{beklenen_sure:.1f} sn")

    if s["rms_db"] > -45.0:
        _ekle("Ses seviyesi", "ok", f"RMS {s['rms_db']} dB, tepe {s['tepe_db']} dB")
    else:
        _ekle("Ses seviyesi", "hata", f"Anlatım neredeyse sessiz (RMS {s['rms_db']} dB)")

    if s["temizlik_db"] >= min_temizlik_db:
        _ekle("Ses temizliği", "ok", f"{s['temizlik_db']} dB (eşik {min_temizlik_db:.0f} dB)")
    else:
        _ekle("Ses temizliği", "uyari", f"{s['temizlik_db']} dB — hafif cızırtı olabilir")

    if kaynak_metin and transkript is not None:
        ort = metin_ortusme(kaynak_metin, transkript)
        metrikler["telaffuz"] = ort
        yuzde = round(ort["oran"] * 100)
        if ort["oran"] >= 0.70:
            _ekle("Telaffuz / Altyazı", "ok", f"%{yuzde} kelime uyumu ({ort['okunan_kelime']}/{ort['hedef_kelime']})")
        elif ort["oran"] >= 0.45:
            _ekle("Telaffuz / Altyazı", "uyari",
                  f"%{yuzde} kelime uyumu — eksik: {', '.join(ort['eksik'][:5])}")
        else:
            _ekle("Telaffuz / Altyazı", "hata",
                  f"Çok düşük uyum (%{yuzde}) — anlatımı dinleyip kontrol et")

    return {
        "gecti": len(hatalar) == 0,
        "hatalar": hatalar,
        "uyarilar": uyarilar,
        "kontroller": kontroller,
        "metrikler": metrikler,
    }


def rapor_markdown(qa):
    """QA sonucunu okunabilir Markdown tabloya çevirir."""
    baslik = "✅ Kalite kontrolü geçti" if qa["gecti"] else "❌ Kalite kontrolünde hata var"
    if qa["gecti"] and qa["uyarilar"]:
        baslik = "⚠️ Kalite kontrolü uyarılarla geçti"
    satirlar = [f"### {baslik}", "", "| Kontrol | Durum | Detay |", "|---|---|---|"]
    simge = {"ok": "✅", "uyari": "⚠️", "hata": "❌"}
    for k in qa["kontroller"]:
        satirlar.append(f"| {k['ad']} | {simge.get(k['durum'], '•')} | {k['aciklama']} |")
    return "\n".join(satirlar)
