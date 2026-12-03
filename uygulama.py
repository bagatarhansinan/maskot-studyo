"""Maskot Stüdyo: tek birleşik yerel yapay zekâ video stüdyosu.

python uygulama.py  ->  http://127.0.0.1:7860
Arayüz statik dosyalardır (arayuz/); bu sunucu JSON uçları ve dosya sunumu yapar.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
from typing import Literal
from urllib.parse import urlparse

import uvicorn
from fastapi import Body, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import soundfile as sf
from uretim import ayarlar, buyume, kurgu, ortam_yonetim
from uretim import studyo_cekirdek as P
from uretim.anlatim import (
    ALTYAZI_KONUM,
    ALTYAZI_STILLERI,
    DURUM_ONEKI,
    EN_BOY_ORANLARI,
    KART_ALANLARI,
    MUZIK_TARZLARI,
    ORNEKLER,
    SON_PAY,
    TEMALAR,
    _onbellek_oku,
    _parmak_izi,
    _ses_motoru,
    ses_parca_parmak_izi,
    altyazi_grupla,
    hizala,
    html_yaz,
    kart_coz,
    klip_karari,
    onizleme,
    yerlesim_denetle,
)
from uretim.bulut_motor import bu_ay_harcama, bulut_motor_mu, tahmini_maliyet_usd
from uretim.donanim import donanim_tespit, profil_onerisi

try:  # isteğe bağlı: silinen projeler Geri Dönüşüm Kutusu'na gider
    from send2trash import send2trash
except ImportError:
    send2trash = None
from uretim.ek_motor import (
    BLENDER_SECENEKLERI,
    GORSEL_MOTOR_BILGI,
    MOTOR_BILGI,
    WAN_TURBO_HIZ_KATI,
    gereksinim_kontrol,
    gorsel_motor_durumlari,
    longcat_gorsel_uret,
    motor_durumlari,
    sahne_kaynak_coz,
)
from uretim.hat import IptalEdildi, alt_surec_calistir
from uretim.maskot_gorsel import maskot_katmani
from uretim.ortak import CIKTI, KOK, TTS_PY, ffmpeg_yolu, slugify, sonuc_oku, surum_oku
from uretim.qa import video_bilgisi

SUNUCU_SURUM = surum_oku()
ARAYUZ = os.path.join(KOK, "arayuz")
YUKLENEN = os.path.join(CIKTI, "yuklenen")
PROVALAR = os.path.join(CIKTI, "provalar")
SURE_GECMISI_YOL = os.path.join(CIKTI, ".sure_gecmisi.json")
IS_INDEKS_YOL = os.path.join(CIKTI, ".isler.json")
IZINLI_KOKLER = ("tts", "cikti", "maskot", "animasyon")  # /dosya altında sunulabilen klasörler
POZ_ADLARI = {"anlatiyor": "Anlatıyor", "dusunuyor": "Düşünüyor", "kahve": "Kahve içiyor", "kutluyor": "Kutluyor",
              "laptop": "Bilgisayarda", "saskin": "Şaşkın", "selam": "Selam veriyor", "uzgun": "Üzgün"}

KART_BILGI = {
    "baslik": ("Başlık", "Büyük, tek satırlık bir başlık. Sahnenin ana mesajı için.",
               {"yazi": ("Başlık yazısı", "Mac'te *48 saat*")}),
    "sayi": ("Büyük sayı", "Çarpıcı bir rakamı kocaman gösterir; altına kısa açıklama ve isteğe bağlı rozet.",
             {"ust": ("Sayı", "8 GB"), "alt": ("Açıklama", "ekran kartı"), "rozet": ("Rozet (isteğe bağlı)", "RTX 4060")}),
    "komut": ("Yazılan komut", "Bir arama kutusuna harf harf yazılıyormuş gibi görünür.",
              {"yazi": ("Yazılacak metin", "konudan video yap")}),
    "liste": ("Tik listesi", "Maddeler tek tek, tik işaretiyle ekrana gelir.",
              {"baslik": ("Liste başlığı", "Neler var?"), "maddeler": ("Maddeler (her satıra bir madde)", "Ses: *VoxCPM2*")}),
    "karsilastirma": ("Karşılaştırma", "İki şeyi yan yana koyar: önce/sonra, eski/yeni gibi.",
                      {"sol_baslik": ("Sol başlık", "Mac"), "sol": ("Sol değer", "48 saat"),
                       "sag_baslik": ("Sağ başlık", "8×H100"), "sag": ("Sağ değer", "30 dk")}),
    "ilerleme": ("İlerleme çubuğu", "Bir yüzdeyi, dolan bir çubukla gösterir.",
                 {"etiket": ("Etiket", "Pil"), "yuzde": ("Yüzde (0-100)", "72")}),
    "alinti": ("Alıntı", "Bir sözü büyük tırnak içinde gösterir.",
               {"yazi": ("Söz", "*Merak* her şeyin başıdır."), "kaynak": ("Kimin sözü (isteğe bağlı)", "Aristoteles")}),
    "gorsel": ("Görsel", "Yapay zekâ bu sahne için bir resim çizer (sahne başına ~5 dakika ekler).",
               {"istem": ("Resim tarifi (İngilizce)", "honeybees on a tree branch at golden hour"),
                "yazi": ("Resim altı yazısı (isteğe bağlı)", "Arılar karar veriyor")}),
    "adimlar": ("Adımlar", "Bir işlemi numaralı adımlarla anlatır.",
                {"baslik": ("Başlık", "İlk videonu hazırla"), "maddeler": ("Adımlar (her satıra bir adım)", "Konuyu seç")}),
    "vurgu": ("Önemli bilgi", "Bir kavramı ve kısa açıklamasını öne çıkarır.",
              {"ust": ("Üst etiket", "Akılda kalsın"), "yazi": ("Öne çıkacak yazı", "İlk cümle merak uyandırsın.")}),
}

ISLER = {}
MASKOT_IPTALLERI = {}
_DISK_KILIDI = threading.Lock()
_DIS_DOSYA_HARITA = {}  # kimlik -> tam_yol (kullanıcının seçtiği özel çıktı klasörleri için)
_IZINLI_DIS_KOKLER = set()


def url(yol):
    tam = os.path.realpath(yol)
    if _icinde(tam, KOK):
        return "/dosya/" + os.path.relpath(tam, KOK).replace("\\", "/")
    kimlik = hashlib.sha256(tam.encode("utf-8")).hexdigest()[:16]
    _DIS_DOSYA_HARITA[kimlik] = tam
    return f"/api/dosya-dis/{kimlik}/{os.path.basename(tam)}"


def _icinde(yol, kok):
    yol, kok = os.path.realpath(yol), os.path.realpath(kok)
    return yol == kok or yol.startswith(kok + os.sep)


def _json_yaz_atomik(yol, veri):
    os.makedirs(os.path.dirname(os.path.abspath(yol)), exist_ok=True)
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
    os.replace(gecici, yol)


def _sure_gecmisi_oku():
    if os.path.isfile(SURE_GECMISI_YOL):
        try:
            with open(SURE_GECMISI_YOL, encoding="utf-8") as f:
                veri = json.load(f)
            if isinstance(veri, dict):
                return veri
        except (OSError, ValueError):
            pass
    return {}


def _sure_olcum_ekle(motor, sure_sn):
    if not motor or sure_sn is None or sure_sn <= 0:
        return
    with _DISK_KILIDI:
        gecmis = _sure_gecmisi_oku()
        kayitlar = gecmis.setdefault(motor, [])
        kayitlar.append(round(float(sure_sn), 1))
        gecmis[motor] = kayitlar[-10:]
        _json_yaz_atomik(SURE_GECMISI_YOL, gecmis)


def _is_diske_kaydet(is_):
    is_ = {**is_, "son_kayit": time.time()}
    with _DISK_KILIDI:
        klasor = is_.get("proje_klasor")
        if klasor and os.path.isdir(klasor):
            _json_yaz_atomik(os.path.join(klasor, "is_durumu.json"), is_)
        indeks = {}
        if os.path.isfile(IS_INDEKS_YOL):
            try:
                with open(IS_INDEKS_YOL, encoding="utf-8") as f:
                    indeks = json.load(f)
            except (OSError, ValueError):
                indeks = {}
        indeks[is_["id"]] = {
            "id": is_["id"],
            "ad": is_["ad"],
            "durum": is_["durum"],
            "proje_klasor": klasor,
            "baslangic": is_["baslangic"],
        }
        # Son 30 işi tut
        sirali = sorted(indeks.items(), key=lambda kv: kv[1].get("baslangic", 0), reverse=True)[:30]
        _json_yaz_atomik(IS_INDEKS_YOL, dict(sirali))


def _is_diskten_oku(is_id):
    if not os.path.isfile(IS_INDEKS_YOL):
        return None
    try:
        with open(IS_INDEKS_YOL, encoding="utf-8") as f:
            indeks = json.load(f)
        kayit = indeks.get(is_id)
        if not kayit or not kayit.get("proje_klasor"):
            return None
        durum_yol = os.path.join(kayit["proje_klasor"], "is_durumu.json")
        if os.path.isfile(durum_yol):
            with open(durum_yol, encoding="utf-8") as f:
                veri = json.load(f)
            if veri.get("id") != is_id:
                return None
            # Sunucu yeniden başladıysa "calisiyor" kalmış iş artık çalışmıyordur
            if veri.get("durum") == "calisiyor":
                veri["durum"] = "yarim"
                veri["hata"] = "Sunucu yeniden başlatıldığı için üretim durdu. Tamamlanan sahneler korundu; devam edebilirsin."
            return veri
    except (OSError, ValueError):
        return None
    return None


def _aktif_is_id():
    for is_id, is_ in ISLER.items():
        if is_.get("durum") == "calisiyor" and is_.get("ad") == "video":
            return is_id
    return None


def maskotlar():
    return [{"klasor": k, "ad": k.split("/")[-1].replace("_", " ").title(),
             "resim": url(os.path.join(KOK, k, "maskot.png")),
             "pozlar": [{"ad": p, "etiket": POZ_ADLARI.get(p, p.replace("_", " ").title()),
                         "resim": url(os.path.join(KOK, k, p + ".png"))} for p in P.maskot_pozlari(k)]}
            for k in P.maskot_klasorleri()]


def sesler():
    return [{"etiket": e, "ad": e.rsplit(" (", 1)[0], "grup": e.rsplit(" (", 1)[-1].rstrip(")"), "ornek": url(y)}
            for e, y in P.SESLER.items()]


def maskot_kutuphanesi():
    secilebilir = {m["klasor"]: m for m in maskotlar()}
    sonuc = []
    for klasor, eksikler in P.maskot_kayitlari().items():
        resim = os.path.join(KOK, klasor, "maskot.png")
        sonuc.append({"klasor": klasor, "ad": klasor.split("/")[-1].replace("_", " ").title(),
                      "resim": url(resim), "hazir": len(POZ_ADLARI) - len(eksikler), "toplam": len(POZ_ADLARI),
                      "secilebilir": klasor in secilebilir})
    return sonuc


# ── senaryo doğrulama (tarayıcıdan gelen her şey güvensiz girdi) ─────────────────────────────────
def _metin(deger, en_cok=400):
    return str(deger if deger is not None else "").strip()[:en_cok]


def kart_dogrula(kart, izin_dosya=True):
    tur = kart.get("tur") if isinstance(kart, dict) else None
    if tur not in KART_ALANLARI:
        raise ValueError(f"Bilinmeyen kart türü: {tur}")
    temiz = {"tur": tur}
    for alan in KART_ALANLARI[tur]:
        ad = alan.lstrip("*")
        if alan.startswith("*"):
            temiz[ad] = [_metin(m, 120) for m in (kart.get(ad) or []) if _metin(m)][:8]
        else:
            temiz[ad] = _metin(kart.get(ad), 200)
    if tur == "gorsel" and os.path.isabs(temiz.get("istem", "")):
        if not (izin_dosya and _icinde(temiz["istem"], YUKLENEN) and os.path.isfile(temiz["istem"])):
            raise ValueError("Görsel kartındaki resim dosyası bulunamadı; yeniden yükle.")
    return temiz


def senaryo_dogrula(g):
    mod = g.get("mod", "maskot")
    if mod not in ("maskot", "video", "karma"):
        raise ValueError("Geçerli bir üretim türü seç.")

    mevcut_maskotlar = P.maskot_klasorleri()
    maskot = g.get("maskot")
    if mod != "video":
        if maskot not in mevcut_maskotlar:
            raise ValueError("Bir maskot seç.")
        pozlar = P.maskot_pozlari(maskot)
    else:
        maskot = maskot if maskot in mevcut_maskotlar else (mevcut_maskotlar[0] if mevcut_maskotlar else "maskot")
        pozlar = P.maskot_pozlari(maskot) if maskot in mevcut_maskotlar else ["anlatiyor"]

    varsayilan_motor = g.get("varsayilan_motor", "wan")
    if varsayilan_motor not in MOTOR_BILGI:
        raise ValueError("Geçersiz varsayılan motor.")

    ham = g.get("sahneler") or []
    if not ham:
        raise ValueError("En az bir sahne olmalı.")

    b_pozlar = {p["ad"] for p in BLENDER_SECENEKLERI["pozlar"]}
    b_hareketler = {h["ad"] for h in BLENDER_SECENEKLERI["hareketler"]}
    b_kameralar = {k["ad"] for k in BLENDER_SECENEKLERI["kameralar"]}

    sahneler = []
    for i, s in enumerate(ham, 1):
        metin = _metin(s.get("metin"), 600)
        if not metin:
            raise ValueError(f"{i}. sahnenin anlatım metni boş.")
        if mod != "video" and s.get("poz") not in pozlar:
            raise ValueError(f"{i}. sahnenin maskot pozu geçersiz.")
        try:
            kart = kart_dogrula(s.get("kart") or {}) if mod != "video" else {}
        except ValueError as err:
            raise ValueError(f"{i}. sahne: {err}")
        sahne = {"metin": metin, "poz": s.get("poz") or (pozlar[0] if pozlar else "anlatiyor"), "kart": kart}

        # Onaylı prova sesi (varsa ve cikti/ içindeyse koru)
        onayli_ses = _metin(s.get("onayli_ses"), 1024)
        if onayli_ses and _icinde(onayli_ses, CIKTI) and os.path.isfile(onayli_ses):
            sahne["onayli_ses"] = onayli_ses
            sahne["onayli_ses_fp"] = _metin(s.get("onayli_ses_fp"), 64)

        if mod != "maskot":
            klip = _metin(s.get("klip"), 1024)
            if klip and not (_icinde(klip, YUKLENEN) and os.path.isfile(klip) and klip.endswith(".mp4")):
                raise ValueError(f"{i}. sahnenin klibi bulunamadı. MP4 dosyasını yeniden yükle.")
            ham_motor = s.get("motor")
            if ham_motor is not None and ham_motor != "" and ham_motor not in MOTOR_BILGI:
                raise ValueError("Geçersiz sahne motoru.")
            etkin_motor = ham_motor if ham_motor in MOTOR_BILGI else varsayilan_motor
            sahne["motor"] = etkin_motor
            sahne["klip"] = klip
            sahne["ilk_kare"] = _metin(s.get("ilk_kare"), 300)
            ik_m = s.get("ilk_kare_motor")
            sahne["ilk_kare_motor"] = ik_m if ik_m in GORSEL_MOTOR_BILGI else "flux"
            ik_dosya = _metin(s.get("ilk_kare_dosya"), 1024)
            if ik_dosya and _icinde(ik_dosya, CIKTI) and os.path.isfile(ik_dosya):
                sahne["ilk_kare_dosya"] = ik_dosya
            sahne["hareket"] = _metin(s.get("hareket"), 300)
            sahne["video_istemi"] = _metin(s.get("video_istemi"), 400)
            if s.get("blender_poz") in b_pozlar:
                sahne["blender_poz"] = s["blender_poz"]
            if s.get("blender_hareket") in b_hareketler:
                sahne["blender_hareket"] = s["blender_hareket"]
            if s.get("blender_kamera") in b_kameralar:
                sahne["blender_kamera"] = s["blender_kamera"]
            if isinstance(s.get("blender_ayar"), dict):
                sahne["blender_ayar"] = kurgu.blender_ayar_temizle(s["blender_ayar"])
                if mod == "karma":  # yardımcı anlatıcı videonun üstünde durur; stüdyo fonu köşede kutu gibi görünürdü
                    sahne["blender_ayar"]["arka_plan"] = "seffaf"
            if s.get("fp_sure") is not None:
                sahne["fp_sure"] = round(min(10.0, max(1.0, float(s["fp_sure"]))), 1)
            if s.get("fp_adim") is not None:
                sahne["fp_adim"] = min(35, max(8, int(s["fp_adim"])))
            if s.get("fp_gs") is not None:
                sahne["fp_gs"] = round(min(20.0, max(1.0, float(s["fp_gs"]))), 1)
            if s.get("fp_tohum") is not None:
                sahne["fp_tohum"] = max(-1, min(2_147_483_647, int(s["fp_tohum"])))
            if s.get("fp_teacache") is not None:
                sahne["fp_teacache"] = bool(s["fp_teacache"])
            if s.get("fp_koru_gb") is not None:
                sahne["fp_koru_gb"] = round(min(16.0, max(-1.0, float(s["fp_koru_gb"]))), 1)
            if s.get("fp_crf") is not None:
                sahne["fp_crf"] = min(28, max(12, int(s["fp_crf"])))
            # LTX-Video 2B ayarları
            if s.get("ltx_kare") is not None:
                sahne["ltx_kare"] = int(s["ltx_kare"]) if int(s["ltx_kare"]) in (25, 49, 73, 97) else 49
            if s.get("ltx_fps") is not None:
                sahne["ltx_fps"] = min(30, max(12, int(s["ltx_fps"])))
            if s.get("ltx_coz") in ("288x512", "384x640", "512x288", "512x512"):
                sahne["ltx_coz"] = s["ltx_coz"]
            if s.get("ltx_tohum") is not None:
                sahne["ltx_tohum"] = max(-1, min(2_147_483_647, int(s["ltx_tohum"])))
            # Wan 2.2 TI2V-5B ayarları
            if s.get("wan_kare") is not None:
                sahne["wan_kare"] = int(s["wan_kare"]) if int(s["wan_kare"]) in (17, 33, 49, 65, 81) else 49
            if s.get("wan_adim") is not None:
                sahne["wan_adim"] = min(35, max(8, int(s["wan_adim"])))
            if s.get("wan_rehber") is not None:
                sahne["wan_rehber"] = round(min(12.0, max(1.0, float(s["wan_rehber"]))), 1)
            if s.get("wan_fps") is not None:
                sahne["wan_fps"] = 16 if int(s["wan_fps"]) == 16 else 24
            if s.get("wan_tohum") is not None:
                sahne["wan_tohum"] = max(-1, min(2_147_483_647, int(s["wan_tohum"])))
            if s.get("wan_offload") in ("auto", "group", "model"):
                sahne["wan_offload"] = s["wan_offload"]
            # İlk kare (FLUX / LongCat) ayarları
            if s.get("ik_adim") is not None:
                sahne["ik_adim"] = min(35, max(2, int(s["ik_adim"])))
            if s.get("ik_rehber") is not None:
                sahne["ik_rehber"] = round(min(12.0, max(1.0, float(s["ik_rehber"]))), 1)
            if s.get("ik_tohum") is not None:
                sahne["ik_tohum"] = max(-1, min(2_147_483_647, int(s["ik_tohum"])))
            if s.get("ik_coz") in ("432x768", "448x768", "576x1024", "768x1344", "1024x576", "768x768"):
                sahne["ik_coz"] = s["ik_coz"]
            # Bulut motor süresi (5 sn / 10 sn)
            if s.get("bulut_sure") is not None:
                sahne["bulut_sure"] = 10.0 if float(s["bulut_sure"]) >= 8.0 else 5.0
        sahneler.append(sahne)

    gorunum = g.get("gorunum") or {}
    en_boy = gorunum.get("en_boy") or g.get("en_boy")
    en_boy = en_boy if en_boy in EN_BOY_ORANLARI else "9:16"
    altyazi_stil = gorunum.get("altyazi_stil") or g.get("altyazi_stil")
    altyazi_stil = altyazi_stil if altyazi_stil in ALTYAZI_STILLERI else "kutu"
    marka_yazi = _metin(gorunum.get("marka_yazi") if "marka_yazi" in gorunum else g.get("marka_yazi"), 48)
    senaryo = {
        "mod": mod,
        "varsayilan_motor": varsayilan_motor,
        "hiz_modu": "hizli" if g.get("hiz_modu") == "hizli" else "dengeli",
        "wan_turbo": bool(g.get("wan_turbo")),
        "maskot": maskot,
        "sahneler": sahneler,
        "tema": gorunum.get("tema") if gorunum.get("tema") in TEMALAR else "krem",
        "en_boy": en_boy,
        "altyazi_konum": gorunum.get("altyazi_konum") if gorunum.get("altyazi_konum") in ALTYAZI_KONUM else "orta",
        "altyazi_boyut": min(80, max(36, int(gorunum.get("altyazi_boyut") or 52))),
        "altyazi_stil": altyazi_stil,
        "marka_yazi": marka_yazi,
        "marka_kit": buyume.marka_kit_bul(_metin(gorunum.get("marka_kit") or g.get("marka_kit"), 20)),
        "maskot_konum": gorunum.get("maskot_konum") if gorunum.get("maskot_konum") in ("sag", "sol") else "orta",
        "fps": 24 if int(gorunum.get("fps") or g.get("fps") or 30) == 24 else 30,
        "ducking": bool(gorunum.get("ducking", g.get("ducking", True))),
    }
    return senaryo


def tam_senaryo(g):
    senaryo = senaryo_dogrula(g)
    ses = g.get("ses")
    if ses in (None, "", "yok", "__YOK__"):
        ses_degeri = "yok"
    elif ses in P.SESLER:
        ses_degeri = P.SESLER[ses]
    else:
        raise ValueError("Bir anlatıcı sesi seç (veya 'Anlatıcı sesi yok' seç).")
    ham_seviye = g.get("muzik_seviye")
    muzik_seviye = 0.10 if ham_seviye is None else min(0.4, max(0.0, float(ham_seviye)))
    senaryo.update(ses=ses_degeri, telaffuz_kontrol=bool(g.get("telaffuz", True)) and ses_degeri != "yok", muzik_seviye=muzik_seviye)
    m = g.get("muzik") or {}
    if m.get("tur") == "hazir" and m.get("ad") in MUZIK_TARZLARI:
        ornek = P.muzik_ornegi(m["ad"])
        senaryo.update({"muzik": ornek} if ornek else {"muzik_tarifi": MUZIK_TARZLARI[m["ad"]]})
    elif m.get("tur") == "dosya":
        yol = str(m.get("yol") or "")
        if not (os.path.isfile(yol) and (_icinde(yol, CIKTI) or _icinde(yol, ORNEKLER))):
            raise ValueError("Müzik dosyası bulunamadı; yeniden seç.")
        senaryo["muzik"] = yol
    elif m.get("tur") == "tarif" and _metin(m.get("tarif")):
        senaryo["muzik_tarifi"] = _metin(m.get("tarif"), 300)
    elif m.get("tur") not in (None, "yok"):
        raise ValueError("Müzik seçimi eksik.")
    return senaryo


def _coz_coz(deger, varsayilan):
    """'WxH' biçimindeki çözünürlük değerini güvenli biçimde (w, h) tamsayı çiftine çevirir."""
    s = str(deger or "").strip().lower()
    if "x" in s:
        parcalar = s.split("x", 1)
        try:
            w, h = int(parcalar[0]), int(parcalar[1])
            if 64 <= w <= 2048 and 64 <= h <= 2048:
                return (w // 16) * 16, (h // 16) * 16
        except (ValueError, TypeError):
            pass
    return varsayilan


def _icinde_izinli_proje(klasor):
    return bool(klasor) and (_icinde(klasor, CIKTI) or any(_icinde(klasor, k) for k in _IZINLI_DIS_KOKLER))


def uretim_plani_olustur(senaryo, islem_turu="yeni", proje_klasor=None, yeniden_dene_sahne=None):
    """'Bu videoda ne çalışacak?' özetini üreticiyle aynı klip_karari mantığıyla hesaplar."""
    if islem_turu not in ("yeni", "guncelle", "sahne_yeniden_dene"):
        islem_turu = "yeni"
    etkin_klasor = (
        proje_klasor
        if islem_turu != "yeni" and proje_klasor and _icinde_izinli_proje(proje_klasor) and os.path.isdir(proje_klasor)
        else None
    )
    etkin_yeniden = int(yeniden_dene_sahne) if (islem_turu == "sahne_yeniden_dene" and yeniden_dene_sahne) else None

    durumlar = motor_durumlari()
    kontrol = gereksinim_kontrol(senaryo, durumlar)
    onbellek = _onbellek_oku(etkin_klasor) if etkin_klasor else {"ses": {}, "ses_sureleri": {}, "gorsel": {}, "klip": {}, "muzik": {}}
    gecmis = _sure_gecmisi_oku()

    mod = senaryo["mod"]
    varsayilan_motor = senaryo.get("varsayilan_motor", "wan")
    en_boy = senaryo.get("en_boy", "9:16")
    hiz_modu = senaryo.get("hiz_modu", "dengeli")
    wan_turbo = bool(senaryo.get("wan_turbo") and durumlar.get("wan", {}).get("turbo_hazir"))
    sessiz_mod = (not senaryo.get("ses")) or (senaryo.get("ses") == "yok")
    ses_kaynak = "yok" if sessiz_mod else (os.path.join(KOK, senaryo["ses"]) if not os.path.isabs(senaryo["ses"]) else senaryo["ses"])
    varlik = os.path.join(etkin_klasor, "assets") if etkin_klasor else ""
    sahneler = senaryo["sahneler"]
    studyo = ayarlar.studyo_ayar_oku()
    bulut_kapali = studyo.get("bulut_kapali") == "1"
    gemini_ses = studyo.get("ses_motoru") == "gemini" and not bulut_kapali
    ses_etiket = "Seslendirme (Gemini, bulut)" if gemini_ses else "Seslendirme (VoxCPM2)"

    sahne_planlari = []
    asama_plani = [{"id": "hazirlik", "ad": "Hazırlık", "durum": "bekliyor", "sahne": None, "motor": None}]
    olculmus_toplam = 0.0
    tum_olculmus = True
    ilk_indirme_var = False

    # Görsel kart aşamaları
    gorsel_kart_var = False
    if mod != "video":
        for i, s in enumerate(sahneler):
            k = s.get("kart") or {}
            if k.get("tur") == "gorsel" and k.get("istem") and not os.path.isfile(k["istem"]):
                gorsel_kart_var = True
                break
    if gorsel_kart_var:
        asama_plani.append({"id": "gorsel_kart", "ad": "Görsel kartlar (FLUX)", "durum": "bekliyor", "sahne": None, "motor": "flux"})

    if not sessiz_mod:
        asama_plani.append({"id": "ses", "ad": ses_etiket, "durum": "bekliyor", "sahne": None, "motor": "gemini_tts" if gemini_ses else "voxcpm"})

    for i, s in enumerate(sahneler):
        cozum = sahne_kaynak_coz(s, mod, varsayilan_motor)
        ses_fp = ses_parca_parmak_izi(s["metin"], ses_kaynak, _ses_motoru())
        onayli_var = bool(s.get("onayli_ses") and s.get("onayli_ses_fp") == ses_fp and os.path.isfile(s["onayli_ses"]))
        onbellek_ses_var = bool(
            etkin_klasor and onbellek.get("ses", {}).get(str(i)) == ses_fp
            and os.path.isfile(os.path.join(varlik, "ses_parcalari", f"parca_{i:02d}.wav"))
        )
        ses_tekrar = onayli_var or onbellek_ses_var

        # Kesin sahne süresini yalnız doğrulanmış ses varsa bil; yoksa None (belirsiz)
        olculen_sure = None
        if onbellek_ses_var and str(i) in (onbellek.get("ses_sureleri") or {}):
            olculen_sure = float(onbellek["ses_sureleri"][str(i)])
        elif onayli_var:
            try:
                ek = 0.35 if i < len(sahneler) - 1 else SON_PAY
                olculen_sure = round(float(sf.info(s["onayli_ses"]).duration) + ek, 3)
            except Exception:
                olculen_sure = None

        karar = {"tekrar_kullan": False, "belirsiz": False, "gerekce": "Maskot sahnesi"}
        if mod != "maskot":
            if etkin_klasor:
                karar = klip_karari(
                    s, i, olculen_sure, mod, varsayilan_motor, varlik, onbellek,
                    yeniden_dene_sahne=etkin_yeniden, en_boy=en_boy, hiz_modu=hiz_modu,
                )
            else:
                karar = {
                    "tekrar_kullan": False,
                    "belirsiz": False,
                    "gerekce": "Yeni proje — sıfırdan üretilecek" if cozum["kaynak"] == "motor" else "Yüklenmiş MP4 işlenecek",
                }

        motor = cozum["motor"]
        ik_motor = s.get("ilk_kare_motor") or "flux"
        onayli_ik_var = bool(s.get("ilk_kare_dosya") and os.path.isfile(s["ilk_kare_dosya"]))
        if motor and durumlar[motor].get("ilk_indirme_gerekli"):
            ilk_indirme_var = True
        if motor and not karar["tekrar_kullan"]:
            anahtar = "wan_turbo" if motor == "wan" and wan_turbo else motor
            if gecmis.get(anahtar):
                olculmus_toplam += sum(gecmis[anahtar]) / len(gecmis[anahtar])
            elif anahtar == "wan_turbo" and gecmis.get("wan"):
                # Turbo henüz ölçülmediyse normal Wan ölçümünden, ölçülen hız katıyla
                olculmus_toplam += sum(gecmis["wan"]) / len(gecmis["wan"]) / WAN_TURBO_HIZ_KATI
            else:
                tum_olculmus = False

        yeni_ogeler = []
        tekrar_ogeler = []
        if sessiz_mod:
            tekrar_ogeler.append("Anlatıcı yok (sessiz)")
        elif ses_tekrar:
            tekrar_ogeler.append("Onaylı/kayıtlı ses")
        else:
            yeni_ogeler.append(ses_etiket)

        if mod != "maskot":
            if cozum["kaynak"] == "mp4":
                if karar["tekrar_kullan"]:
                    tekrar_ogeler.append(f"{cozum['etiket']} ({karar['gerekce']})")
                else:
                    yeni_ogeler.append(f"{cozum['etiket']} ({karar['gerekce']})")
            elif karar["tekrar_kullan"]:
                tekrar_ogeler.append(f"Hazır klip ({cozum['etiket']} · {karar['gerekce']})")
            else:
                if motor in ("wan", "ltx", "framepack"):
                    if onayli_ik_var:
                        tekrar_ogeler.append("Onaylı ilk kare")
                    else:
                        ik_etiket = "LongCat" if ik_motor == "longcat" else "FLUX"
                        yeni_ogeler.append(f"İlk kare ({ik_etiket})")
                yeni_ogeler.append(f"Video klip ({cozum['etiket']} · {karar['gerekce']})")

        if mod != "video" and s.get("kart", {}).get("tur") == "gorsel" and s["kart"].get("istem"):
            if os.path.isfile(s["kart"]["istem"]):
                tekrar_ogeler.append("Yüklenmiş kart resmi")
            else:
                yeni_ogeler.append("Görsel kart (FLUX)")

        sahne_maliyet = 0.0
        if motor and bulut_motor_mu(motor) and not karar["tekrar_kullan"]:
            if s.get("bulut_sure") is not None:
                ham_sn = float(s["bulut_sure"])
            else:
                ham_sn = olculen_sure or max(5.0, len((s.get("metin") or "").split()) / 2.3)
            if motor == "veo_direct":
                faturali_sn = 6.0 if ham_sn <= 6.5 else 8.0
            else:
                faturali_sn = 5.0 if ham_sn <= 6.5 else 10.0
            sahne_maliyet = tahmini_maliyet_usd(motor, faturali_sn)

        sahne_planlari.append({
            "no": i + 1,
            "kaynak": cozum["kaynak"],
            "motor": motor,
            "ilk_kare_motor": ik_motor,
            "onayli_ilk_kare": onayli_ik_var,
            "etiket": cozum["etiket"],
            "bulut": bool(motor and bulut_motor_mu(motor)),
            "tahmini_maliyet_usd": sahne_maliyet,
            "tekrar_kullan": bool(karar["tekrar_kullan"]),
            "belirsiz": bool(karar["belirsiz"]),
            "gerekce": karar["gerekce"],
            "yeni": yeni_ogeler,
            "tekrar": tekrar_ogeler,
        })

    if ilk_indirme_var:
        asama_plani.append({"id": "indirme", "ad": "Model indirme", "durum": "bekliyor", "sahne": None, "motor": None})

    if mod != "maskot":
        for sp in sahne_planlari:
            if sp["motor"] in ("wan", "ltx", "framepack") and not sp["tekrar_kullan"] and not sp["onayli_ilk_kare"]:
                ik_m = sp.get("ilk_kare_motor") or "flux"
                ik_et = "LongCat" if ik_m == "longcat" else "FLUX"
                asama_plani.append({
                    "id": f"gorsel_{sp['no']}",
                    "ad": f"Sahne {sp['no']} · İlk kare ({ik_et})",
                    "durum": "bekliyor",
                    "sahne": sp["no"],
                    "motor": ik_m,
                })
            asama_plani.append({
                "id": f"klip_{sp['no']}",
                "ad": f"Sahne {sp['no']} · {sp['etiket']}",
                "durum": "bekliyor",
                "sahne": sp["no"],
                "motor": sp["motor"] or "mp4",
            })

    if not sessiz_mod:
        asama_plani.append({"id": "altyazi", "ad": "Altyazı zamanlaması (Whisper)", "durum": "bekliyor", "sahne": None, "motor": "whisper"})

    muzik_seviye = float(senaryo.get("muzik_seviye", 0.10))
    muzik_var = muzik_seviye > 0.0 and bool(senaryo.get("muzik") or senaryo.get("muzik_tarifi"))
    if muzik_var:
        asama_plani.append({"id": "muzik", "ad": "Fon müziği", "durum": "bekliyor", "sahne": None, "motor": "acestep" if senaryo.get("muzik_tarifi") else "ffmpeg"})

    asama_plani.append({"id": "montaj", "ad": "Son montaj (HyperFrames)", "durum": "bekliyor", "sahne": None, "motor": "hyperframes"})
    asama_plani.append({"id": "dogrulama", "ad": "Çıktı doğrulama", "durum": "bekliyor", "sahne": None, "motor": None})

    if not gemini_ses and any(ses_etiket in sp["yeni"] for sp in sahne_planlari):
        if gecmis.get("voxcpm"):
            olculmus_toplam += sum(gecmis["voxcpm"]) / len(gecmis["voxcpm"])
        else:
            tum_olculmus = False
    if gecmis.get("montaj"):
        olculmus_toplam += sum(gecmis["montaj"]) / len(gecmis["montaj"])
    else:
        tum_olculmus = False

    muzik_ozet = "Müziksiz (seviye 0)" if muzik_seviye <= 0.0 else (
        "Hazır / yüklenen müzik" if senaryo.get("muzik") else ("Yeni müzik (ACE-Step)" if senaryo.get("muzik_tarifi") else "Müziksiz")
    )

    uyarilar = list(kontrol["uyarilar"]) + yerlesim_denetle(senaryo)
    if tum_olculmus and olculmus_toplam > 0:
        tahmin = {
            "guvenilir": True,
            "tahmini_sn": round(olculmus_toplam),
            "aciklama": f"Bu cihazdaki önceki ölçümlere göre yaklaşık {max(1, round(olculmus_toplam / 60))} dk"
                        + (" (+ ilk model indirme süresi)" if ilk_indirme_var else ""),
        }
    else:
        tahmin = {
            "guvenilir": False,
            "tahmini_sn": None,
            "aciklama": "Bu motor için cihazında henüz yeterli ölçüm yok; güvenilir süre tahmini ilk üretimden sonra oluşur."
                        + (" İlk çalışmada model indirmesi ek süre alabilir." if ilk_indirme_var else ""),
        }

    toplam_maliyet_usd = round(sum(sp.get("tahmini_maliyet_usd", 0.0) for sp in sahne_planlari), 3)
    if bulut_kapali and any(sp.get("bulut") and not sp["tekrar_kullan"] for sp in sahne_planlari):
        kontrol["engeller"].append("Bulut üretimi Ayarlar'dan kapalı; bulut motorlu sahneleri yerel motora çevir ya da bulutu aç.")
    try:
        butce_ust = float(studyo.get("butce_ust_usd") or 0)
    except ValueError:
        butce_ust = 0.0
    butce_asimi = bool(butce_ust > 0 and toplam_maliyet_usd > butce_ust)

    plan_imza = _parmak_izi({
        "toplam_maliyet_usd": toplam_maliyet_usd,
        "islem_turu": islem_turu,
        "proje_klasor": etkin_klasor,
        "yeniden_dene_sahne": etkin_yeniden,
        "mod": mod,
        "muzik_ozet": muzik_ozet,
        "muzik_seviye": muzik_seviye,
        "sahneler": [(sp["no"], sp["kaynak"], sp["motor"], sp["tekrar_kullan"], sp["belirsiz"], sp["gerekce"]) for sp in sahne_planlari],
        "engeller": kontrol["engeller"],
    })
    yerel_gpu_gerekli = (
        (not gemini_ses and any(ses_etiket in sp["yeni"] for sp in sahne_planlari))
        or any("Görsel kart (FLUX)" in sp["yeni"] for sp in sahne_planlari)
        or any(
            sp["motor"] in ("wan", "ltx", "framepack") and not sp["tekrar_kullan"]
            for sp in sahne_planlari
        )
        or bool(muzik_var and senaryo.get("muzik_tarifi"))
    )

    return {
        "islem_turu": islem_turu,
        "proje_klasor": etkin_klasor,
        "yeniden_dene_sahne": etkin_yeniden,
        "plan_imza": plan_imza,
        "mod": mod,
        "varsayilan_motor": varsayilan_motor,
        "sahneler": sahne_planlari,
        "asama_plani": asama_plani,
        "muzik_ozet": muzik_ozet,
        "muzik_seviye": muzik_seviye,
        "toplam_maliyet_usd": toplam_maliyet_usd,
        "butce_ust_usd": butce_ust or None,
        "butce_asimi": butce_asimi,
        "yerel_gpu_gerekli": yerel_gpu_gerekli,
        "engeller": kontrol["engeller"],
        "uyarilar": uyarilar,
        "tahmin": tahmin,
    }


# ── arka plan işleri ─────────────────────────────────────────────────────────────────────────────
def is_baslat(ad, fn, kilit=True, iptal=None, proje_klasor=None, asama_plani=None):
    """fn(log) arka planda çalışır; kilit=True ise ekran kartı kilidini bu iş tutar."""
    if kilit:
        if not P._GPU_KILIDI.acquire(blocking=False):
            raise HTTPException(409, "Şu an başka bir üretim sürüyor. Bitmesini bekle ya da iptal et.")
        P._IPTAL.clear()
    asamalar = [dict(a) for a in (asama_plani or [])]
    is_ = {
        "id": uuid.uuid4().hex[:10],
        "ad": ad,
        "durum": "calisiyor",
        "log": [],
        "sonuc": None,
        "hata": None,
        "baslangic": time.time(),
        "proje_klasor": proje_klasor,
        "asama": "hazirlik",
        "asama_aciklama": "Hazırlık yapılıyor…",
        "asama_durumlari": asamalar,
        "sahne_no": None,
        "toplam_sahne": None,
        "motor": None,
        "olculmus_yuzde": None,
        "tamamlanan_klipler": [],
        "parca_sureleri": None,
        "parca_telaffuz": [],
    }
    ISLER[is_["id"]] = is_
    if iptal is not None:
        MASKOT_IPTALLERI[is_["id"]] = iptal

    def log(satir):
        is_["log"] = (is_["log"] + [satir])[-200:]

    def asama_durumu_set(asama_id, yeni_durum, gerekce=None):
        liste = is_["asama_durumlari"]
        for item in liste:
            if item["id"] == asama_id:
                item["durum"] = yeni_durum
                if gerekce:
                    item["gerekce"] = gerekce
                return
        # Planda olmayan ama gerçekten gerçekleşen dinamik aşama (ör. beklenmedik indirme)
        liste.append({"id": asama_id, "ad": asama_id, "durum": yeni_durum, "sahne": is_.get("sahne_no"), "motor": is_.get("motor"), **({"gerekce": gerekce} if gerekce else {})})

    def guncelle(**alanlar):
        is_.update(alanlar)
        if ad == "video":
            _is_diske_kaydet(is_)

    log.guncelle = guncelle
    log.asama_durumu = asama_durumu_set
    log.is_ = is_

    def calis():
        try:
            is_["sonuc"] = fn(log)
            if any(a["id"] == "dogrulama" for a in is_["asama_durumlari"]):
                asama_durumu_set("dogrulama", "tamamlandi")
            is_["durum"] = "bitti"
            is_["asama"] = "bitti"
            is_["asama_aciklama"] = "Tamamlandı"
            is_["olculmus_yuzde"] = 100
        except IptalEdildi:
            is_["durum"] = "iptal"
            is_["asama_aciklama"] = "Kullanıcı tarafından durduruldu."
        except Exception as err:
            if is_.get("asama"):
                asama_durumu_set(is_["asama"], "hata")
            is_.update(durum="hata", hata=getattr(err, "message", None) or str(err))
        finally:
            is_["bitis"] = time.time()
            try:
                if ad == "video":
                    _is_diske_kaydet(is_)
            finally:
                MASKOT_IPTALLERI.pop(is_["id"], None)
                if kilit:
                    P._GPU_KILIDI.release()

    threading.Thread(target=calis, daemon=True).start()
    return {"id": is_["id"]}


def youtube_paketi_olustur(senaryo, sure_sn=None, parca_sureleri=None):
    """Üretilen video için kopyala-yapıştır hazır Türkçe YouTube / Shorts başlık, açıklama ve etiket paketi."""
    sahneler = senaryo.get("sahneler") or []
    konu = _metin(senaryo.get("konu"), 80)
    if not konu and sahneler:
        ilk = sahneler[0]
        kart_yazi = re.sub(r"[*_`]+", "", (ilk.get("kart") or {}).get("yazi") or "")
        konu = _metin(kart_yazi or ilk.get("metin"), 65)
    baslik = (konu or "Yeni Video")[:65]
    if sure_sn is not None and float(sure_sn) <= 65 and "#shorts" not in baslik.lower():
        if len(baslik) + 8 <= 70:
            baslik = f"{baslik} #Shorts"

    satirlar = []
    if sahneler:
        ozet = " ".join(_metin(s.get("metin"), 240) for s in sahneler[:3]).strip()
        if ozet:
            satirlar.append(ozet)

    if len(sahneler) >= 2:
        bolumler = []
        t = 0.0
        for idx, s in enumerate(sahneler):
            dk, sn = divmod(int(round(t)), 60)
            kart_y = re.sub(r"[*_`]+", "", (s.get("kart") or {}).get("yazi") or "").strip()
            etiket = _metin(kart_y or s.get("metin"), 48) or f"Sahne {idx + 1}"
            bolumler.append(f"{dk:02d}:{sn:02d} {etiket}")
            if parca_sureleri and idx < len(parca_sureleri):
                t += float(parca_sureleri[idx]) + 0.25
            else:
                kelime_n = max(1, len((s.get("metin") or "").split()))
                t += max(2.2, kelime_n / 2.3) + 0.25
        satirlar.append("\nBölümler:\n" + "\n".join(bolumler))

    durak = {"bir", "ve", "ile", "için", "neden", "nasıl", "bu", "şu", "ama", "çok", "daha", "gibi", "olan", "olanlar", "mi", "mı", "mu", "mü"}
    ham_kelimeler = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]{3,}", f"{konu} " + " ".join(s.get("metin") or "" for s in sahneler[:2]))
    etiketler = []
    gorulen = set()
    for w in ham_kelimeler:
        lw = w.lower()
        if lw in durak or lw in gorulen:
            continue
        gorulen.add(lw)
        etiketler.append(w)
        if len(etiketler) >= 6:
            break
    hashtagler = []
    if sure_sn is None or float(sure_sn) <= 65:
        hashtagler.append("#Shorts")
    for w in etiketler[:5]:
        tag = "#" + re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü0-9]", "", w)
        if len(tag) > 2 and tag.lower() not in {h.lower() for h in hashtagler}:
            hashtagler.append(tag)
    if hashtagler:
        satirlar.append("\n" + " ".join(hashtagler))

    return {
        "baslik": baslik,
        "aciklama": "\n".join(satirlar).strip(),
        "etiketler": etiketler,
        "shorts": bool(sure_sn is None or float(sure_sn) <= 65),
    }


def _video_uret(senaryo, konu, islem_turu="yeni", proje_klasor=None, yeniden_dene_sahne=None, cikti_kok=None, proje_klasor_adi=None):
    def fn(log):
        log.asama_durumu("hazirlik", "calisiyor")
        ad = slugify(proje_klasor_adi or konu or "video")
        kok_hedef = CIKTI
        if cikti_kok and isinstance(cikti_kok, str):
            temiz_kok = os.path.realpath(cikti_kok.strip())
            if os.path.isdir(temiz_kok) and (_icinde(temiz_kok, CIKTI) or temiz_kok in _IZINLI_DIS_KOKLER):
                kok_hedef = temiz_kok
        if islem_turu != "yeni" and proje_klasor and (_icinde(proje_klasor, CIKTI) or any(_icinde(proje_klasor, k) for k in _IZINLI_DIS_KOKLER)) and os.path.isdir(proje_klasor):
            klasor = proje_klasor
        else:
            on_ek = slugify(proje_klasor_adi, 48) if proje_klasor_adi else (time.strftime("%Y%m%d_%H%M%S_") + ad + "_" + uuid.uuid4().hex[:8])
            klasor = os.path.join(kok_hedef, on_ek)
            if os.path.exists(klasor):
                klasor = os.path.join(kok_hedef, on_ek + "_" + uuid.uuid4().hex[:6])
            os.makedirs(klasor, exist_ok=True)
        log.guncelle(proje_klasor=klasor, toplam_sahne=len(senaryo["sahneler"]))

        yol = os.path.join(klasor, "senaryo.json")
        _json_yaz_atomik(yol, {**senaryo, "konu": konu})
        log.asama_durumu("hazirlik", "tamamlandi")

        def izle(satir):
            temiz = satir.strip()
            if temiz.startswith(DURUM_ONEKI):
                try:
                    ev = json.loads(temiz[len(DURUM_ONEKI):])
                except ValueError:
                    return
                olay = ev.get("olay")
                if olay == "asama":
                    a_id = ev.get("asama")
                    if a_id:
                        log.asama_durumu(a_id, "calisiyor")
                    log.guncelle(
                        asama=a_id,
                        asama_aciklama=ev.get("aciklama") or "",
                        sahne_no=ev.get("sahne"),
                        toplam_sahne=ev.get("toplam") or len(senaryo["sahneler"]),
                        motor=ev.get("motor"),
                        olculmus_yuzde=None,
                    )
                elif olay == "asama_sonuc":
                    a_id = ev.get("asama")
                    if a_id:
                        log.asama_durumu(a_id, ev.get("durum") or "tamamlandi", gerekce=ev.get("gerekce"))
                    log.guncelle()
                elif olay == "klip_hazir":
                    dosya = ev.get("dosya")
                    klipler = [k for k in log.is_["tamamlanan_klipler"] if k["sahne"] != ev.get("sahne")]
                    if dosya and os.path.isfile(dosya):
                        klipler.append({
                            "sahne": ev.get("sahne"),
                            "motor": ev.get("motor"),
                            "url": url(dosya),
                            "onbellek": bool(ev.get("onbellek")),
                        })
                        klipler.sort(key=lambda x: x["sahne"])
                    log.guncelle(tamamlanan_klipler=klipler)
                elif olay == "ses_sureleri":
                    log.guncelle(
                        parca_sureleri=ev.get("parca_sureleri"),
                        parca_telaffuz=ev.get("parca_telaffuz") or [],
                    )
                elif olay == "olcum":
                    _sure_olcum_ekle(ev.get("motor"), ev.get("sure_sn"))
                elif olay == "uyari":
                    log.guncelle(asama_aciklama=ev.get("mesaj") or "")
                    log(ev.get("mesaj") or "")
                return

            if re.search(r"Downloading|Fetching|model\.safetensors", temiz, re.IGNORECASE):
                log.asama_durumu("indirme", "calisiyor")
                log.guncelle(asama="indirme", asama_aciklama="Model indiriliyor…", olculmus_yuzde=None)
            elif "İstem kodlandı" in temiz or "encode_prompt" in temiz:
                log.guncelle(asama_aciklama="Metin kodlanıyor…")
            elif temiz.startswith(("Wan:", "LTX:", "FramePack:")):
                log.guncelle(asama_aciklama=temiz[:160])
            elif re.match(r"^%\d+$", temiz):
                log.guncelle(olculmus_yuzde=min(99, int(temiz[1:])))
            elif "Ses üretiliyor [parça " in temiz:
                m = re.search(r"parça (\d+)/(\d+)", temiz)
                if m:
                    log.asama_durumu("ses", "calisiyor")
                    log.guncelle(asama="ses", sahne_no=int(m.group(1)), toplam_sahne=int(m.group(2)),
                                 motor="voxcpm", asama_aciklama=f"{m.group(1)}/{m.group(2)}. sahne seslendiriliyor")
            log(satir)

        cmd = [TTS_PY, os.path.join(KOK, "uretim", "anlatim.py"), yol, klasor]
        if islem_turu == "sahne_yeniden_dene" and yeniden_dene_sahne is not None:
            cmd += ["--yeniden-dene-sahne", str(int(yeniden_dene_sahne))]
        alt_surec_calistir(cmd, log_cb=izle, iptal=P._IPTAL)

        log.asama_durumu("dogrulama", "calisiyor")
        log.guncelle(asama="dogrulama", asama_aciklama="Çıktı doğrulanıyor…")
        video = os.path.join(klasor, "video.mp4")
        bilgi = video_bilgisi(video)
        oran = EN_BOY_ORANLARI.get(senaryo.get("en_boy", "9:16"), EN_BOY_ORANLARI["9:16"])
        beklenen_boyut = (oran["genislik"], oran["yukseklik"])
        if not bilgi["ses_var"] or not bilgi["sure_sn"] or (bilgi["genislik"], bilgi["yukseklik"]) != beklenen_boyut:
            raise RuntimeError(f"Çıktı doğrulanamadı. Beklenen boyut {beklenen_boyut[0]}×{beklenen_boyut[1]} veya ses akışı eksik.")
        srt = os.path.join(klasor, "altyazi.srt")
        return {
            "video": url(video),
            "klasor": klasor,
            "ad": ad + ".mp4",
            "sure_sn": bilgi["sure_sn"],
            "parca_sureleri": log.is_.get("parca_sureleri"),
            "parca_telaffuz": log.is_.get("parca_telaffuz"),
            "altyazi": url(srt) if os.path.isfile(srt) and os.path.getsize(srt) else None,
            "youtube": youtube_paketi_olustur({**senaryo, "konu": konu}, bilgi["sure_sn"], log.is_.get("parca_sureleri")),
        }

    return fn


# ── uygulama ─────────────────────────────────────────────────────────────────────────────────────
app = FastAPI(title="Maskot Stüdyo")

_YEREL_HOSTLAR = frozenset(("127.0.0.1", "localhost", "::1", "testserver"))
_GUNCELLEME_HOSTLAR = frozenset((
    "github.com",
    "api.github.com",
    "codeload.github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
))


def _host_yerel_mi(host_deger: str) -> bool:
    if not host_deger:
        return True
    temiz = host_deger.strip().lower()
    if temiz.startswith("["):
        h = temiz.split("]")[0].lstrip("[")
    else:
        h = temiz.split(":")[0]
    return h in _YEREL_HOSTLAR


@app.middleware("http")
async def yerel_guvenlik_katmani(request: Request, call_next):
    host = request.headers.get("host", "")
    if host and not _host_yerel_mi(host):
        return JSONResponse(status_code=403, content={"detail": "Yalnız yerel istekler kabul edilir."})
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        origin = request.headers.get("origin")
        referer = request.headers.get("referer")
        kaynak = origin or referer
        if kaynak:
            p = urlparse(kaynak)
            if p.scheme not in ("http", "https") or not _host_yerel_mi(p.hostname or ""):
                return JSONResponse(status_code=403, content={"detail": "Dış kaynaklı yazma isteği engellendi."})
    return await call_next(request)


app.mount("/arayuz", StaticFiles(directory=ARAYUZ), name="arayuz")


@app.get("/", response_class=HTMLResponse)
def ana_sayfa():
    with open(os.path.join(ARAYUZ, "index.html"), encoding="utf-8") as f:
        return f.read()


@app.get("/dosya/{yol:path}")
def dosya(yol: str):
    if not yol or "\\" in yol or "\x00" in yol or ":" in yol:
        raise HTTPException(404, "Dosya yok")
    parcalar = [p for p in yol.split("/") if p]
    if not parcalar or parcalar[0] not in IZINLI_KOKLER:
        raise HTTPException(404, "Dosya yok")
    if any(p in (".", "..") or p.startswith(".") for p in parcalar):
        raise HTTPException(404, "Dosya yok")
    kok_izin = os.path.realpath(os.path.join(KOK, parcalar[0]))
    tam = os.path.realpath(os.path.join(KOK, *parcalar))
    if not _icinde(tam, kok_izin) or not os.path.isfile(tam):
        raise HTTPException(404, "Dosya yok")
    goreli = os.path.relpath(tam, kok_izin).split(os.sep)
    if any(p.startswith(".") for p in goreli):
        raise HTTPException(404, "Dosya yok")
    return FileResponse(tam)


@app.get("/api/durum")
def sunucu_durumu():
    return {
        "surum": SUNUCU_SURUM,
        "mesgul": P._GPU_KILIDI.locked(),
        "aktif_is": _aktif_is_id(),
        "pid": os.getpid(),
    }


@app.post("/api/kapat")
def sunucu_kapat():
    """Sürüm uyuşmazlığında yalnız aktif üretim YOKKEN sunucuyu temiz kapatır."""
    if P._GPU_KILIDI.locked():
        raise HTTPException(409, "Aktif üretim sürerken sunucu kapatılamaz. Önce üretimin bitmesini bekle ya da durdur.")

    def _kapat():
        time.sleep(0.3)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=_kapat, daemon=True).start()
    return {"tamam": True}


@app.get("/api/bilgi")
def bilgi():
    with open(P.ANLATIM_ORNEK, encoding="utf-8") as f:
        ornek = json.load(f)
    md, don, llm = motor_durumlari(), donanim_tespit(), kurgu.saglayici_durumlari()
    ollama_modelleri = kurgu.ollama_modelleri()
    return {
        "surum": SUNUCU_SURUM,
        "maskotlar": maskotlar(),
        "maskot_kutuphanesi": maskot_kutuphanesi(),
        "sesler": sesler(),
        "muzikler": [{"ad": a, "ornek": url(o) if (o := P.muzik_ornegi(a)) else None} for a in MUZIK_TARZLARI],
        "temalar": [{"ad": t, "renkler": TEMALAR[t], "ornek": url(o) if (o := P.tema_ornegi(t)) else None}
                    for t in TEMALAR],
        "kartlar": [{"tur": t, "ad": KART_BILGI[t][0], "aciklama": KART_BILGI[t][1],
                     "alanlar": [{"anahtar": a.lstrip("*"), "liste": a.startswith("*"),
                                  "etiket": KART_BILGI[t][2][a.lstrip("*")][0],
                                  "ornek": KART_BILGI[t][2][a.lstrip("*")][1]} for a in KART_ALANLARI[t]]}
                    for t in KART_ALANLARI],
        "altyazi_konumlari": list(ALTYAZI_KONUM),
        "en_boy_oranlari": [{"id": k, **v} for k, v in EN_BOY_ORANLARI.items()],
        "altyazi_stilleri": [{"id": k, "etiket": v} for k, v in ALTYAZI_STILLERI.items()],
        "ornek": {"konu": "Bu video sıfır lira", "sahneler": ornek["sahneler"], "maskot": "maskot"},
        "mesgul": P._GPU_KILIDI.locked(),
        "aktif_is": _aktif_is_id(),
        "motorlar": list(MOTOR_BILGI.keys()),
        "motor_durumlari": md,
        "gorsel_motor_durumlari": gorsel_motor_durumlari(),
        "donanim": don,
        "blender_secenekleri": BLENDER_SECENEKLERI,
        "llm_saglayicilari": llm,
        "studyo_ayar": ayarlar.studyo_ayar_oku(),
        "ollama_modelleri": ollama_modelleri,
        "profil_onerileri": {pr: profil_onerisi(pr, don.get("vram_gb", 0), llm, md, ollama_modelleri)
                             for pr in ("Yerel", "Bulut", "Karma")},
        "bu_ay_harcama": bu_ay_harcama(),
        "cop_kutusu": send2trash is not None,
        "sablonlar": buyume.sablon_listesi(),
        "yazi_tipleri": list(buyume.YAZI_TIPLERI),
        "rhubarb_var": bool(buyume.rhubarb_yolu()),
    }


@app.post("/api/klasor-ac")
def klasor_ac(g: dict = Body(...)):
    """Çıktı klasörünü Dosya Gezgini'nde açar; yalnız cikti/ (veya izinli kök) altındaki klasörler."""
    yol = _metin(g.get("klasor"), 400)
    if yol and os.path.isfile(yol):
        yol = os.path.dirname(yol)
    if not yol or not _icinde_izinli_proje(yol) or not os.path.isdir(yol):
        raise HTTPException(400, "Bu klasör açılamaz.")
    if not hasattr(os, "startfile"):
        raise HTTPException(501, "Klasör açma yalnız Windows'ta destekleniyor.")
    os.startfile(os.path.realpath(yol))
    return {"tamam": True}


@app.get("/api/videolar")
def gecmis_videolar():
    """Diske kaydedilmiş son videoları listeler."""
    if not os.path.isdir(CIKTI):
        return []
    sonuc = []
    with os.scandir(CIKTI) as girdiler:
        sirali = sorted(girdiler, key=lambda g: g.name, reverse=True)
    for giris in sirali:
        if not giris.is_dir(follow_symlinks=False):
            continue
        video = os.path.join(giris.path, "video.mp4")
        srt = os.path.join(giris.path, "altyazi.srt")
        senaryo = os.path.join(giris.path, "senaryo.json")
        if not all(os.path.isfile(p) and _icinde(p, giris.path) for p in (video, senaryo)):
            continue
        if not os.path.getsize(video):
            continue
        baslik = ""
        mod = "maskot"
        sahne_sayisi = 0
        youtube = None
        try:
            with open(senaryo, encoding="utf-8") as f:
                veri = json.loads(f.read(256_000))
                if isinstance(veri, dict):
                    baslik = _metin(veri.get("konu"), 80)
                    mod = veri.get("mod") or "maskot"
                    sahne_sayisi = len(veri.get("sahneler") or [])
                    youtube = youtube_paketi_olustur(veri)
        except (OSError, ValueError):
            pass
        boyut_mb = round(os.path.getsize(video) / (1024 * 1024), 1)
        tarih = time.strftime("%d.%m.%Y %H:%M", time.localtime(os.path.getmtime(video)))
        sonuc.append({
            "video": url(video),
            "klasor": giris.path,
            "ad": giris.name + ".mp4",
            "baslik": baslik,
            "mod": mod,
            "sahne_sayisi": sahne_sayisi,
            "boyut_mb": boyut_mb,
            "tarih": tarih,
            "youtube": youtube,
            "altyazi": url(srt) if _icinde(srt, giris.path) and os.path.isfile(srt) else None,
        })
        if len(sonuc) == 12:
            break
    return sonuc


@app.get("/api/maskot-katmani/{klasor:path}/{poz}")
def maskot_katmani_png(klasor: str, poz: str):
    if klasor not in P.maskot_klasorleri() or poz not in P.maskot_pozlari(klasor):
        raise HTTPException(404, "Maskot pozu bulunamadı.")
    kaynak = os.path.join(KOK, klasor, poz + ".png")
    if not _icinde(kaynak, os.path.join(KOK, "maskot")):
        raise HTTPException(404, "Maskot pozu bulunamadı.")
    return Response(maskot_katmani(kaynak), media_type="image/png",
                    headers={"Cache-Control": "private, max-age=60"})


@app.post("/api/kare", response_class=HTMLResponse)
def kare(g: dict = Body(...)):
    """Tek sahnenin canlı önizlemesi: videodakiyle aynı HTML/CSS, animasyonlar tarayıcıda oynar."""
    maskot = g.get("maskot") if g.get("maskot") in P.maskot_klasorleri() else "maskot"
    s = g.get("sahne") or {}
    try:
        kart = kart_dogrula(s.get("kart") or {})
    except ValueError:
        kart = {"tur": "baslik", "yazi": ""}
    pozlar = P.maskot_pozlari(maskot)
    poz = s.get("poz") if s.get("poz") in pozlar else next(iter(pozlar), "anlatiyor")
    sahne = {"metin": _metin(s.get("metin"), 600) or " ", "poz": poz, "kart": kart}
    mod = g.get("mod", "maskot")
    if mod not in ("maskot", "video", "karma"):
        mod = "maskot"
    if mod != "video":
        sahne["_maskot_src"] = f"/api/maskot-katmani/{maskot}/{poz}"
    klip = s.get("klip")
    if isinstance(klip, str) and klip.lower().endswith(".mp4") and _icinde(klip, YUKLENEN) and os.path.isfile(klip):
        sahne["_klip"] = url(klip)
    ik_dosya = s.get("ilk_kare_dosya")
    if (not sahne.get("_klip")) and mod != "maskot" and isinstance(ik_dosya, str) and _icinde(ik_dosya, CIKTI) and os.path.isfile(ik_dosya):
        sahne["_ilk_kare_onizleme"] = url(ik_dosya)
    if kart["tur"] == "gorsel" and os.path.isabs(kart.get("istem", "")):
        sahne["_gorsel"] = url(kart["istem"])
    gor = senaryo_dogrula({"maskot": maskot, "sahneler": [{"metin": "x", "poz": poz,
                                                          "kart": {"tur": "baslik"}}], "mod": mod, "gorunum": g.get("gorunum")})
    sozler = sahne["metin"].split()[:3]
    kelimeler = [(w, 0.0, 9.0) for w in sozler]
    sayfa = html_yaz([sahne], [(0.0, 9.0)], kelimeler, 9.0, False, gor)
    sayfa = sayfa.replace("</style>", ".altyazi:not(#a0){display:none!important;}</style>")
    on_ek = "/dosya/" + maskot + "/"
    return sayfa.replace('src="assets/', f'src="{on_ek}').replace('muted playsinline', 'muted playsinline autoplay')


@app.post("/api/onizleme")
def onizleme_baslat(g: dict = Body(...)):
    try:
        senaryo = senaryo_dogrula(g)
    except ValueError as err:
        raise HTTPException(400, str(err))
    klasor = os.path.join(CIKTI, "onizleme", time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:8])
    return is_baslat("onizleme", lambda log: {"resim": url(onizleme(senaryo, klasor))}, kilit=False)


@app.post("/api/turkce-denetle")
def turkce_denetle_uc(g: dict = Body(...)):
    """Anlatım metni ve kart yazıları için bağlam içi Türkçe düzeltme önerileri döndürür."""
    if "metin" in g:
        return kurgu.turkce_denetle(g.get("metin", ""), baslik_mi=bool(g.get("baslik_mi", False)))
    sahneler = g.get("sahneler") or []
    sonuclar = []
    for i, s in enumerate(sahneler, 1):
        metin_d = kurgu.turkce_denetle(s.get("metin", ""), baslik_mi=False)
        kart_onerileri = {}
        kart = s.get("kart") or {}
        if kart.get("tur") != "gorsel":
            for k, v in kart.items():
                if k == "tur":
                    continue
                if isinstance(v, str) and v.strip():
                    d = kurgu.turkce_denetle(v, baslik_mi=True)
                    if d["degisiklikler"]:
                        kart_onerileri[k] = d
                elif isinstance(v, list):
                    yeni_liste = []
                    degisti = False
                    for madde in v:
                        d = kurgu.turkce_denetle(madde, baslik_mi=True)
                        yeni_liste.append(d["onerilen"])
                        if d["degisiklikler"]:
                            degisti = True
                    if degisti:
                        kart_onerileri[k] = {"orijinal": v, "onerilen": yeni_liste}
        if metin_d["degisiklikler"] or kart_onerileri:
            sonuclar.append({"sahne": i, "metin": metin_d, "kart": kart_onerileri})
    return {"oneriler": sonuclar}


@app.post("/api/sahne-prova")
def sahne_prova_baslat(g: dict = Body(...)):
    """Tek sahneyi düşük adımla hızlıca seslendirir (veya sessiz modda anında zamanlar)."""
    metin = _metin(g.get("metin"), 600)
    if not metin:
        raise HTTPException(400, "Prova için sahnenin anlatım metnini yaz.")
    ses_etiket = g.get("ses")
    altyazi_boyut = int(g.get("altyazi_boyut") or 52)
    temiz_metin = " ".join(metin.split())

    # Anlatıcı sesi yok (sessiz mod): anında zamanlı sessiz prova döndür (<0.2 sn)
    if ses_etiket in (None, "", "yok", "__YOK__"):
        os.makedirs(PROVALAR, exist_ok=True)
        sozler = temiz_metin.split()
        sure_t = round(max(2.2, len(sozler) / 2.3), 2)
        adim = sure_t / max(1, len(sozler))
        hizali = [(w, k * adim, (k + 1) * adim) for k, w in enumerate(sozler)]
        hedef = os.path.join(PROVALAR, f"sessiz_{int(round(sure_t * 10))}.wav")
        if not os.path.isfile(hedef):
            subprocess.run(
                [ffmpeg_yolu(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono",
                 "-t", f"{sure_t:.2f}", "-c:a", "pcm_s16le", hedef],
                check=False, timeout=15,
            )
        return {
            "hazir": True,
            "sonuc": {
                "ses_url": url(hedef),
                "ses_yol": hedef,
                "ses_fp": "sessiz",
                "sure_sn": sure_t,
                "telaffuz": {"oran": 1.0, "eksik": [], "duyulan": "", "supheli": False},
                "kelimeler": [[w, round(b, 3), round(e, 3)] for w, b, e in hizali],
                "gruplar": altyazi_grupla(hizali, sahne_kelime_sayilari=[len(sozler)], altyazi_boyut=altyazi_boyut),
                "onbellek": True,
            },
        }

    if ses_etiket not in P.SESLER:
        raise HTTPException(400, "Bir anlatıcı sesi seç (veya 'Anlatıcı sesi yok' seç).")
    ses_kaynak = os.path.join(KOK, P.SESLER[ses_etiket]) if not os.path.isabs(P.SESLER[ses_etiket]) else P.SESLER[ses_etiket]
    telaffuz = bool(g.get("telaffuz", False))
    yeniden = bool(g.get("yeniden", False))
    hizli_prova = bool(g.get("hizli", True))
    fp = _parmak_izi({"metin": temiz_metin, "ses": ses_kaynak, "hizli": hizli_prova})
    os.makedirs(PROVALAR, exist_ok=True)
    hedef = os.path.join(PROVALAR, f"prova_{fp}.wav")
    meta_yol = os.path.join(PROVALAR, f"prova_{fp}.json")

    if not yeniden and os.path.isfile(hedef) and os.path.getsize(hedef) > 44 and os.path.isfile(meta_yol):
        try:
            with open(meta_yol, encoding="utf-8") as f:
                kayit = json.load(f)
            if kayit.get("kelimeler"):
                hizali_k = [(k[0], float(k[1]), float(k[2])) for k in kayit["kelimeler"]]
                gruplar_guncel = altyazi_grupla(
                    hizali_k,
                    sahne_kelime_sayilari=[len(metin.split())],
                    altyazi_boyut=altyazi_boyut,
                )
                return {
                    "hazir": True,
                    "sonuc": {
                        **kayit,
                        "gruplar": gruplar_guncel,
                        "ses_url": url(hedef),
                        "ses_yol": hedef,
                        "ses_fp": fp,
                        "onbellek": True,
                    },
                }
        except (OSError, ValueError):
            pass

    def fn(log):
        # Hızlı prova: 10 adım, tek deneme (~3× daha hızlı)
        adim_say = "10" if hizli_prova else "20"
        deneme_say = "1" if hizli_prova else "2"
        cmd = [TTS_PY, os.path.join(KOK, "uretim", "ses.py"), "--metin", temiz_metin,
               "--ses", ses_kaynak, "--cikti", hedef, "--adim", adim_say, "--deneme", deneme_say]
        if telaffuz and not hizli_prova:
            cmd.append("--kontrol")
        cikti = alt_surec_calistir(cmd, log_cb=log, iptal=P._IPTAL)
        bilgi = sonuc_oku(cikti) or {}
        tel = (bilgi.get("parca_telaffuz") or [{}])[0]
        if hizli_prova:
            sozler = temiz_metin.split()
            sure_t = float(bilgi.get("sure_sn") or max(1.0, len(sozler) / 2.3))
            adim = sure_t / max(1, len(sozler))
            hizali = [(w, k * adim, (k + 1) * adim) for k, w in enumerate(sozler)]
        else:
            from uretim.montaj import kelime_zamanlari
            try:
                ham_kelimeler = kelime_zamanlari(hedef)
                hizali = hizala(ham_kelimeler, temiz_metin)
            except Exception:
                sozler = temiz_metin.split()
                sure_t = float(bilgi.get("sure_sn") or max(1.0, len(sozler) / 2.3))
                adim = sure_t / max(1, len(sozler))
                hizali = [(w, k * adim, (k + 1) * adim) for k, w in enumerate(sozler)]
        kelimeler = [[w, round(float(bas), 3), round(float(bit), 3)] for w, bas, bit in hizali]
        gruplar = altyazi_grupla(hizali, sahne_kelime_sayilari=[len(temiz_metin.split())], altyazi_boyut=altyazi_boyut)
        sonuc = {
            "ses_url": url(hedef),
            "ses_yol": hedef,
            "ses_fp": fp,
            "sure_sn": bilgi.get("sure_sn"),
            "telaffuz": tel,
            "kelimeler": kelimeler,
            "gruplar": gruplar,
            "onbellek": False,
        }
        _json_yaz_atomik(meta_yol, sonuc)
        return sonuc

    return is_baslat("prova", fn, kilit=True)


class KurguIstegi(BaseModel):
    konu: str = Field(min_length=1, max_length=500)
    maskot: str | None = Field(default=None, max_length=120)
    saglayici: Literal["Gemini", "Claude", "OpenAI", "OpenRouter", "DeepSeek", "NVIDIA", "Ollama", "LM Studio", "Ozel"] = "Gemini"
    llm_model: str | None = Field(default=None, max_length=120)
    llm_base_url: str | None = Field(default=None, max_length=256)
    sahne_sayisi: int | None = Field(default=None, ge=1)
    hedef_sure_sn: int | None = Field(default=None, ge=1)
    mod: Literal["maskot", "video", "karma"] = "maskot"
    motor: str = Field(default="wan", max_length=40)
    ilk_kare_motor: Literal["flux", "longcat", "yukle"] = "flux"
    odak: Literal["tumu", "metin", "gorsel", "tek_sahne"] = "tumu"
    mevcut_sahneler: list[dict] | None = None
    sahne_indeks: int | None = Field(default=None, ge=0)
    sablon: str | None = Field(default=None, max_length=40)


@app.post("/api/kurgu")
def kurgu_tasarla(g: KurguIstegi, x_kurgu_anahtari: str = Header(default="")):
    konu = g.konu.strip()
    if g.saglayici not in kurgu.LLM_SAGLAYICILAR:
        raise HTTPException(400, f"Geçersiz yapay zekâ sağlayıcısı: {g.saglayici}")
    if g.motor not in MOTOR_BILGI:
        raise HTTPException(400, f"Geçersiz video motoru: {g.motor}")
    mevcut_maskotlar = P.maskot_klasorleri()
    maskot = g.maskot if (g.maskot in mevcut_maskotlar) else (mevcut_maskotlar[0] if g.mod == "video" and mevcut_maskotlar else None)
    if not konu or not maskot:
        raise HTTPException(400, "Bir konu yaz ve geçerli bir maskot seç.")
    pozlar = P.maskot_pozlari(maskot)
    if not pozlar:
        raise HTTPException(400, "Bu maskotun kullanılabilir pozu yok.")
    sag_bilgi = kurgu.LLM_SAGLAYICILAR[g.saglayici]
    anahtar_adi = sag_bilgi.get("anahtar")
    anahtar = x_kurgu_anahtari.strip()
    if len(anahtar) > 512 or (anahtar and not re.fullmatch(r"[!-~]+", anahtar)):
        raise HTTPException(400, "API anahtarı biçimi geçersiz.")
    saglayici, llm_model, yedek_notu = g.saglayici, g.llm_model, ""
    if sag_bilgi.get("anahtar_gerekli") and not anahtar and not (anahtar_adi and kurgu.anahtar_oku(anahtar_adi)):
        # Anahtar yoksa anahtarsız yola düş: önce yerel Ollama (1 sn yoklama), yoksa anında şablon
        ollama = kurgu.ollama_modeli()
        if ollama:
            saglayici, llm_model = "Ollama", ollama
            yedek_notu = f"{g.saglayici} anahtarı olmadığı için bilgisayarındaki Ollama ({ollama}) kullanıldı."
        else:
            saglayici, llm_model = "Sablon", None
            yedek_notu = ("Yapay zekâ anahtarı olmadığı için hazır şablonla bir iskelet kuruldu. "
                          "Metinleri kendi bilgilerinle düzenle ya da Ayarlar'dan ücretsiz bir anahtar ekle.")
    elif g.saglayici == "Ollama" and not g.llm_base_url and not kurgu.ollama_modeli():
        saglayici, llm_model = "Sablon", None
        yedek_notu = "Ollama çalışmadığı için hazır şablonla bir iskelet kuruldu. Metinleri kendi bilgilerinle düzenle."
    birincil = saglayici
    yedek = ayarlar.studyo_ayar_oku().get("yedek_saglayici") or ""
    adaylar = [(saglayici, llm_model)]
    if saglayici != "Sablon":
        if yedek in kurgu.LLM_SAGLAYICILAR and yedek != saglayici:
            adaylar.append((yedek, None))
        adaylar.append(("Sablon", None))  # son çare: anında şablon, kullanıcı hiç boş elle kalmaz

    def _cagir(sag, mdl):
        ilk = sag == birincil
        return kurgu.kurgu_uret(
            konu, pozlar, g.sahne_sayisi, sag,
            api_anahtari=(anahtar or None) if ilk else None,
            model=mdl,
            base_url=g.llm_base_url if ilk else None,
            hedef_sure_sn=g.hedef_sure_sn,
            mod=g.mod,
            motor=g.motor,
            ilk_kare_motor=g.ilk_kare_motor,
            odak=g.odak,
            mevcut_sahneler=g.mevcut_sahneler,
            sahne_indeks=g.sahne_indeks,
            sablon=g.sablon if g.sablon in buyume.SABLONLAR else None,
        )

    try:
        taslak, saglayici, hatalar = kurgu.dayanikli_cagir(adaylar, _cagir)
        if saglayici != birincil:
            yedek_notu = (f"{birincil} yanıt vermedi; "
                          + ("hazır şablonla bir iskelet kuruldu. Metinleri kendi bilgilerinle düzenle."
                             if saglayici == "Sablon" else f"yedek sağlayıcı {saglayici} kullanıldı."))
        sahneler = []
        ham_liste = taslak["sahneler"] if g.sahne_sayisi is None else taslak["sahneler"][:g.sahne_sayisi]
        for s in ham_liste:
            kart = kart_coz(s["kart_turu"], s["kart_icerigi"])
            if kart["tur"] == "gorsel":
                kart = {"tur": "baslik", "yazi": kart.get("yazi") or taslak["baslik"] or konu}
            sahne = {"metin": s["metin"], "poz": s["poz"], "kart": kart}
            if g.mod != "maskot":
                sahne["motor"] = g.motor
                sahne["video_istemi"] = _metin(s.get("video_istemi"), 400)
                if s.get("ilk_kare"):
                    sahne["ilk_kare"] = _metin(s["ilk_kare"], 300)
                if s.get("hareket"):
                    sahne["hareket"] = _metin(s["hareket"], 300)
                for bk in ("blender_poz", "blender_hareket", "blender_kamera"):
                    if s.get(bk):
                        sahne[bk] = s[bk]
            sahneler.append(sahne)
        temiz = senaryo_dogrula({
            "maskot": maskot,
            "sahneler": sahneler,
            "mod": "karma" if g.mod != "maskot" else "maskot",
            "varsayilan_motor": g.motor,
        })
    except Exception as err:
        detay = str(err).strip().splitlines()[0][:220] if str(err).strip() else ""
        ek = f" ({detay})" if detay else ""
        raise HTTPException(502, f"{saglayici} kullanılabilir bir kurgu döndürmedi{ek}. API anahtarını, model ayarını ve bağlantını kontrol et.")

    dil_onerileri = []
    for idx, s in enumerate(temiz["sahneler"], 1):
        d = kurgu.turkce_denetle(s["metin"])
        if d["degisiklikler"]:
            dil_onerileri.append({"sahne": idx, **d})

    return {
        "baslik": _metin(taslak["baslik"], 80) or konu[:80],
        "sahneler": temiz["sahneler"],
        "hedef_sure_sn": g.hedef_sure_sn,
        "taslak_tahmini_sn": kurgu.taslak_suresi_tahmin(temiz["sahneler"]),
        "dil_onerileri": dil_onerileri,
        "anlati_uyarilari": kurgu.kurgu_anlati_uyarilari(temiz["sahneler"]) if g.odak == "tumu" else [],
        "gorsel_uyarilar": kurgu.kurgu_gorsel_uyarilari(temiz["sahneler"], g.motor, g.ilk_kare_motor)
        if g.mod != "maskot" else {},
        "saglayici": saglayici,
        "yedek_notu": yedek_notu,
    }


@app.post("/api/plan")
def plan_hesapla(g: dict = Body(...)):
    """Üretim başlamadan önce sunucunun gerçekten uygulayacağı planı ve eksikleri döndürür."""
    try:
        senaryo = tam_senaryo(g)
    except ValueError as err:
        raise HTTPException(400, str(err))
    islem_turu = g.get("islem_turu") or ("sahne_yeniden_dene" if g.get("yeniden_dene_sahne") else ("guncelle" if g.get("proje_klasor") else "yeni"))
    return uretim_plani_olustur(
        senaryo,
        islem_turu=islem_turu,
        proje_klasor=g.get("proje_klasor"),
        yeniden_dene_sahne=g.get("yeniden_dene_sahne"),
    )


@app.post("/api/uret")
def uret(g: dict = Body(...)):
    try:
        senaryo = tam_senaryo(g)
    except ValueError as err:
        raise HTTPException(400, str(err))
    islem_turu = g.get("islem_turu") or ("sahne_yeniden_dene" if g.get("yeniden_dene_sahne") else ("guncelle" if g.get("proje_klasor") else "yeni"))
    plan = uretim_plani_olustur(
        senaryo,
        islem_turu=islem_turu,
        proje_klasor=g.get("proje_klasor"),
        yeniden_dene_sahne=g.get("yeniden_dene_sahne"),
    )
    if plan["engeller"]:
        raise HTTPException(409, "Eksik gereksinim:\n- " + "\n- ".join(plan["engeller"]))
    beklenen = g.get("beklenen_plan_imza")
    if beklenen and beklenen != plan["plan_imza"]:
        return JSONResponse(
            status_code=409,
            content={
                "detail": "Plan ile üretim arasında kaynak veya ayar değişti. Güncel planı inceleyip tekrar başlat.",
                "plan": plan,
            },
        )
    if plan["butce_asimi"] and not g.get("butce_onay"):
        return JSONResponse(
            status_code=409,
            content={
                "detail": (f"Tahmini bulut maliyeti ${plan['toplam_maliyet_usd']:.2f}, "
                           f"Ayarlar'daki tek üretim sınırını (${plan['butce_ust_usd']:.2f}) aşıyor."),
                "butce_asimi": True,
                "plan": plan,
            },
        )
    cikti_kok_ham = _metin(g.get("cikti_kok"), 400) or None
    if cikti_kok_ham:
        gercek_kok = os.path.realpath(cikti_kok_ham)
        if not (os.path.isdir(gercek_kok) and (_icinde(gercek_kok, CIKTI) or gercek_kok in _IZINLI_DIS_KOKLER)):
            raise HTTPException(400, "Seçilen kayıt klasörü doğrulanmadı. 'Klasör seç' düğmesiyle yeniden seç.")
    return is_baslat(
        "video",
        _video_uret(
            senaryo,
            _metin(g.get("konu"), 80),
            islem_turu=plan["islem_turu"],
            proje_klasor=plan["proje_klasor"],
            yeniden_dene_sahne=plan["yeniden_dene_sahne"],
            cikti_kok=cikti_kok_ham,
            proje_klasor_adi=_metin(g.get("proje_klasor_adi"), 80) or None,
        ),
        kilit=bool(plan.get("yerel_gpu_gerekli", True)),
        proje_klasor=plan["proje_klasor"],
        asama_plani=plan["asama_plani"],
    )


class MaskotIstegi(BaseModel):
    ad: str = Field(default="", max_length=60)
    tarif: str = Field(default="", max_length=500)
    mevcut: str | None = Field(default=None, max_length=100)


@app.post("/api/maskot-uret")
def maskot_isini_baslat(g: MaskotIstegi):
    if g.mevcut:
        kayit = next((m for m in maskot_kutuphanesi() if m["klasor"] == g.mevcut), None)
        if not kayit or kayit["hazir"] >= kayit["toplam"]:
            raise HTTPException(400, "Eksik pozu olan bir maskot seç.")
    elif not g.ad.strip() or not g.tarif.strip():
        raise HTTPException(400, "Maskota bir ad ver ve nasıl görünmesini istediğini yaz.")

    iptal = threading.Event()

    def fn(log):
        klasor = P.maskot_uret(g.ad.strip(), g.tarif.strip(), mevcut=g.mevcut, log_cb=log, iptal=iptal)
        return {"klasor": klasor, "maskotlar": maskotlar(), "kutuphane": maskot_kutuphanesi()}

    return is_baslat("maskot", fn, iptal=iptal)


@app.post("/api/maskot-uret/{is_id}/iptal")
def maskot_iptal(is_id: str):
    is_ = ISLER.get(is_id)
    iptal = MASKOT_IPTALLERI.get(is_id)
    if not is_ or not iptal or is_["durum"] != "calisiyor":
        raise HTTPException(404, "Çalışan maskot üretimi bulunamadı.")
    iptal.set()
    return {"tamam": True}


@app.post("/api/ses-tasarla")
def ses_tasarla(g: dict = Body(...)):
    stil = _metin(g.get("tarif"), 300)
    if not stil:
        raise HTTPException(400, "Sesi tarif et (ör. genç kadın, sıcak ve samimi).")

    def fn(log):
        sonuc = P.ses_olustur(_metin(g.get("ad"), 60), stil, "", None)
        hedef_yol = sonuc[0]
        hedef_real = os.path.realpath(hedef_yol)
        etiket = None
        for et, yol in P.SESLER.items():
            if os.path.realpath(yol) == hedef_real or os.path.basename(yol) == os.path.basename(hedef_yol):
                etiket = et
                break
        if not etiket:
            etiket = next(iter(P.SESLER), os.path.basename(hedef_yol))
        return {"etiket": etiket, "ornek": url(hedef_yol), "sesler": sesler()}
    return is_baslat("ses", fn, kilit=False)


@app.post("/api/muzik-uret")
def muzik_uret(g: dict = Body(...)):
    tarif = _metin(g.get("tarif"), 300)
    if not tarif:
        raise HTTPException(400, "Müziği tarif et (Türkçe ya da İngilizce, ör. sakin piyano, sıcak).")
    return is_baslat("muzik", lambda log: (lambda r: {"yol": r[0], "ornek": url(r[0])})(P.tekil_muzik(tarif, 60, 8)),
                     kilit=False)


@app.post("/api/yukle")
def yukle(dosya_: UploadFile = File(..., alias="dosya")):
    uzanti = os.path.splitext(dosya_.filename or "")[1].lower()
    if uzanti not in (".wav", ".mp3", ".ogg", ".m4a", ".flac", ".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(400, "Bu dosya türü desteklenmiyor (ses: wav/mp3/ogg/m4a/flac, resim: png/jpg/webp).")
    os.makedirs(YUKLENEN, exist_ok=True)
    ad = time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:8] + "_" + re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(dosya_.filename))[-60:]
    yol = os.path.join(YUKLENEN, ad)
    toplam = 0
    sinir = 50 * 1024 * 1024
    try:
        with open(yol, "wb") as f:
            while parca := dosya_.file.read(1024 * 1024):
                toplam += len(parca)
                if toplam > sinir:
                    raise HTTPException(413, "Dosya en fazla 50 MB olabilir.")
                f.write(parca)
        if toplam < 64:
            raise HTTPException(400, "Dosya boş veya bozuk.")
    except Exception:
        if os.path.isfile(yol):
            os.remove(yol)
        raise
    return {"yol": yol, "url": url(yol)}


@app.post("/api/ilk-kare-yukle")
def ilk_kare_yukle(dosya_: UploadFile = File(..., alias="dosya")):
    """Sahnenin onaylı ilk karesi olarak kullanılacak PNG/JPG görselini yükler."""
    ext = os.path.splitext(dosya_.filename or "")[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(400, "Geçerli bir PNG, JPG veya WebP görseli seç.")
    os.makedirs(YUKLENEN, exist_ok=True)
    sinir = 20 * 1024 * 1024
    veri = dosya_.file.read(sinir + 1)
    if len(veri) > sinir:
        raise HTTPException(413, "Görsel en fazla 20 MB olabilir.")
    if len(veri) < 128:
        raise HTTPException(400, "Görsel dosyası boş veya bozuk.")
    gecerli_imza = (
        veri.startswith(b"\x89PNG\r\n\x1a\n")
        or veri.startswith(b"\xff\xd8\xff")
        or (veri[:4] == b"RIFF" and veri[8:12] == b"WEBP")
    )
    if not gecerli_imza:
        raise HTTPException(400, "Geçerli bir PNG, JPG veya WebP dosyası değil.")
    hedef = os.path.join(YUKLENEN, f"kare_{uuid.uuid4().hex[:10]}{ext}")
    with open(hedef, "wb") as f:
        f.write(veri)
    return {"yol": hedef, "url": url(hedef)}


@app.post("/api/ilk-kare-uret")
def ilk_kare_uret_baslat(g: dict = Body(...)):
    """Tek sahnenin ilk karesini FLUX veya LongCat ile üretir; kullanıcı beğenirse hareket motorunda tekrar kullanılır."""
    istem = _metin(g.get("istem"), 400)
    if not istem:
        raise HTTPException(400, "İlk kare üretmek için sahnenin görsel tarifini yaz.")
    motor = g.get("motor") or "flux"
    if motor not in ("flux", "longcat"):
        raise HTTPException(400, "İlk kare üretimi için FLUX veya LongCat seç.")
    en_boy = g.get("en_boy") if g.get("en_boy") in EN_BOY_ORANLARI else "9:16"

    os.makedirs(YUKLENEN, exist_ok=True)
    hedef = os.path.join(YUKLENEN, f"kare_{motor}_{uuid.uuid4().hex[:10]}.png")
    varsayilan_boyut = (
        {"9:16": (576, 1024), "16:9": (1024, 576), "1:1": (768, 768)}
        if motor == "longcat"
        else {"9:16": (432, 768), "16:9": (768, 432), "1:1": (640, 640)}
    ).get(en_boy, (576, 1024) if motor == "longcat" else (432, 768))
    ik_w, ik_h = _coz_coz(g.get("ik_coz"), varsayilan_boyut)
    try:
        ik_adim = min(35, max(2, int(g.get("ik_adim") or (20 if motor == "longcat" else 4))))
        ik_rehber = round(min(12.0, max(1.0, float(g.get("ik_rehber") if g.get("ik_rehber") is not None else (4.5 if motor == "longcat" else 1.0)))), 1)
        ik_tohum = max(-1, min(2_147_483_647, int(g.get("ik_tohum") if g.get("ik_tohum") is not None else (42 if motor == "longcat" else -1))))
    except (ValueError, TypeError):
        raise HTTPException(400, "İlk kare sayısal parametreleri geçersiz.")

    def fn(log):
        def _calis(cmd, cwd=None):
            return alt_surec_calistir(cmd, log_cb=log, iptal=P._IPTAL, cwd=cwd)

        if motor == "longcat":
            longcat_gorsel_uret(_calis, istem + ", no text", hedef, genislik=ik_w, yukseklik=ik_h, adim=ik_adim, rehber=ik_rehber, tohum=ik_tohum)
        else:
            _calis([TTS_PY, os.path.join(KOK, "uretim", "gorsel.py"), "--istem", istem + ", no text",
                    "--cikti", hedef, "--genislik", str(ik_w), "--yukseklik", str(ik_h),
                    "--adim", str(ik_adim), "--rehber", str(ik_rehber), "--tohum", str(ik_tohum)])
        return {"yol": hedef, "url": url(hedef), "motor": motor}

    return is_baslat("ilk_kare", fn, kilit=True)


@app.post("/api/klip-yukle")
def klip_yukle(dosya_: UploadFile = File(..., alias="dosya")):
    if os.path.splitext(dosya_.filename or "")[1].lower() != ".mp4":
        raise HTTPException(400, "Bir MP4 klip seç.")
    baslik = dosya_.file.read(12)
    if len(baslik) < 12 or baslik[4:8] != b"ftyp":
        raise HTTPException(400, "Geçerli bir MP4 dosyası seç.")
    dosya_.file.seek(0)
    os.makedirs(YUKLENEN, exist_ok=True)
    yol = os.path.join(YUKLENEN, uuid.uuid4().hex + ".mp4")
    try:
        toplam = 0
        with open(yol, "xb") as f:
            while parca := dosya_.file.read(1024 * 1024):
                toplam += len(parca)
                if toplam > 150 * 1024 * 1024:
                    raise HTTPException(413, "Klip en fazla 150 MB olabilir.")
                f.write(parca)
        bilgi = video_bilgisi(yol)
        if not bilgi["video_var"] or not bilgi["sure_sn"]:
            raise HTTPException(400, "Bu dosyada oynatılabilir bir video bulunamadı.")
    except Exception:
        if os.path.isfile(yol):
            os.remove(yol)
        raise
    return {"yol": yol, "url": url(yol)}


@app.get("/api/is/{is_id}")
def is_durumu(is_id: str):
    is_ = ISLER.get(is_id) or _is_diskten_oku(is_id)
    if not is_:
        raise HTTPException(404, "İş bulunamadı (uygulama yeniden başlatılmış olabilir).")
    son = time.time() if is_["durum"] == "calisiyor" else (
        is_.get("bitis") or is_.get("son_kayit") or is_["baslangic"]
    )
    return {**is_, "gecen_sn": max(0, round(son - is_["baslangic"]))}


@app.post("/api/iptal")
def iptal():
    P._iptal_et()
    return {"tamam": True}


# ── ayarlar, proje kütüphanesi, tarayıcı mikrofon ses kaydı ──────────────────────────────────────
@app.get("/api/ayarlar")
def ayarlar_getir():
    """Maskeli API anahtarı durumu ve stüdyo tercihleri (ham sır asla dönmez)."""
    return ayarlar.guvenli_ayar_ozeti()


@app.post("/api/ayarlar")
def ayarlar_kaydet(g: dict = Body(...)):
    """API anahtarlarını (.env) ve stüdyo tercihlerini atomik olarak kaydeder."""
    env_deg = {}
    for ad, val in (g.get("anahtarlar") or {}).items():
        if ad not in ayarlar.GIZLI_ANAHTARLAR:
            continue
        if val is None:
            continue
        s = str(val).strip()
        # "__SIL__" özel işareti mevcut anahtarı temizler; boş string mevcut anahtara dokunmaz
        if s == "__SIL__":
            env_deg[ad] = None
        elif s:
            if len(s) > 512 or not re.fullmatch(r"[!-~]+", s):
                raise HTTPException(400, f"{ad} biçimi geçersiz.")
            env_deg[ad] = s
    for ad, val in (g.get("uc_noktalar") or {}).items():
        if ad not in ayarlar.ACIK_ENV_ANAHTARLARI:
            continue
        if val is None:
            continue
        s = str(val).strip()
        if s and ad.endswith("_BASE_URL"):
            p = urlparse(s)
            if p.scheme not in ("http", "https") or not p.netloc:
                raise HTTPException(400, f"{ad} geçerli bir http:// veya https:// adresi olmalı.")
        env_deg[ad] = s if s else None
    if env_deg:
        ayarlar.env_guncelle(env_deg)
    if isinstance(g.get("studyo"), dict):
        ayarlar.studyo_ayar_kaydet(g["studyo"])
    return ayarlar.guvenli_ayar_ozeti()


@app.post("/api/ayarlar/test")
def ayarlar_baglanti_test(g: dict = Body(...)):
    """Seçili LLM sağlayıcısı veya bulut video API anahtarı için canlı bağlantı testi yapar."""
    saglayici = str(g.get("saglayici") or "Gemini").strip()
    anahtar = str(g.get("api_anahtari") or "").strip() or None
    model = str(g.get("model") or "").strip() or None
    base_url = str(g.get("base_url") or "").strip() or None

    # Bulut video API anahtarı testleri
    if saglayici in ("FAL_KEY", "VEO_API_KEY"):
        try:
            if saglayici == "FAL_KEY":
                key = anahtar or ayarlar.anahtar_oku("FAL_KEY")
                if not key:
                    return {"tamam": False, "mesaj": "FAL_KEY girilmedi."}
                req = urllib.request.Request(
                    "https://api.fal.ai/v1/models?limit=1",
                    headers={"Authorization": f"Key {key}", "User-Agent": "MaskotStudio/0.4"},
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    if resp.status == 200:
                        return {"tamam": True, "mesaj": "fal.ai anahtarı doğrulandı."}
                return {"tamam": True, "mesaj": "fal.ai bağlantısı başarılı."}
            if saglayici == "VEO_API_KEY":
                key = anahtar or ayarlar.anahtar_oku("VEO_API_KEY") or ayarlar.anahtar_oku("GEMINI_API_KEY")
                return kurgu.baglanti_test_et("Gemini", api_anahtari=key)
        except urllib.error.HTTPError as err:
            if err.code in (401, 403):
                return {"tamam": False, "mesaj": f"Anahtar geçersiz veya yetkisiz ({err.code})."}
            return {"tamam": False, "mesaj": f"HTTP {err.code}: {err.reason}"}
        except Exception as err:
            return {"tamam": False, "mesaj": str(err)}

    return kurgu.baglanti_test_et(saglayici, api_anahtari=anahtar, model=model, base_url=base_url)


def _proje_kapagi(veri: dict, klasor: str) -> str | None:
    """Videosu olmayan proje için var olan ilk kare görselinin adresi (yalnız proje ya da cikti/ içinden)."""
    for s in veri.get("sahneler") or []:
        yol = s.get("ilk_kare_dosya") if isinstance(s, dict) else None
        if isinstance(yol, str) and os.path.isfile(yol) and (_icinde(yol, klasor) or _icinde(yol, CIKTI)):
            return url(yol)
    return None


@app.get("/api/projeler")
def projeler_listele():
    """cikti/ altındaki tüm kaydedilmiş projeleri (bitmiş veya yarım) listeler."""
    if not os.path.isdir(CIKTI):
        return []
    sonuc = []
    with os.scandir(CIKTI) as girdiler:
        sirali = sorted(girdiler, key=lambda g: g.name, reverse=True)
    for giris in sirali:
        if not giris.is_dir(follow_symlinks=False) or giris.name.startswith("."):
            continue
        if giris.name in ("yuklenen", "provalar", "onizleme", "ornekler", "muzik", "ses"):
            continue
        senaryo_yol = os.path.join(giris.path, "senaryo.json")
        if not os.path.isfile(senaryo_yol):
            continue
        video_yol = os.path.join(giris.path, "video.mp4")
        video_var = os.path.isfile(video_yol) and os.path.getsize(video_yol) > 0
        try:
            with open(senaryo_yol, encoding="utf-8") as f:
                veri = json.loads(f.read(512_000))
        except (OSError, ValueError):
            continue
        if not isinstance(veri, dict):
            continue
        sonuc.append({
            "ad": giris.name,
            "klasor": giris.path,
            "baslik": _metin(veri.get("konu"), 80) or giris.name,
            "mod": veri.get("mod") or "maskot",
            "en_boy": veri.get("en_boy") or "9:16",
            "sahne_sayisi": len(veri.get("sahneler") or []),
            "video_var": video_var,
            "video": url(video_yol) if video_var else None,
            "kapak": None if video_var else _proje_kapagi(veri, giris.path),
            "altyazi": url(srt) if video_var and os.path.isfile(srt := os.path.join(giris.path, "altyazi.srt")) else None,
            "youtube": youtube_paketi_olustur(veri) if video_var else None,
            "tarih": time.strftime("%d.%m.%Y %H:%M", time.localtime(os.path.getmtime(senaryo_yol))),
        })
        if len(sonuc) >= 40:
            break
    return sonuc


def _proje_klasoru_coz(klasor_adi: str) -> str:
    if not klasor_adi or "/" in klasor_adi or "\\" in klasor_adi or ".." in klasor_adi or klasor_adi.startswith("."):
        raise HTTPException(400, "Geçersiz proje adı.")
    tam = os.path.join(CIKTI, klasor_adi)
    if not _icinde(tam, CIKTI) or not os.path.isdir(tam):
        raise HTTPException(404, "Proje bulunamadı.")
    return tam


@app.get("/api/projeler/{klasor_adi}")
def proje_yukle(klasor_adi: str):
    """Kaydedilmiş bir projenin senaryo.json içeriğini editöre geri yüklemek için döndürür."""
    tam = _proje_klasoru_coz(klasor_adi)
    senaryo_yol = os.path.join(tam, "senaryo.json")
    if not os.path.isfile(senaryo_yol):
        raise HTTPException(404, "Proje senaryosu bulunamadı.")
    try:
        with open(senaryo_yol, encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        raise HTTPException(500, "Proje senaryosu okunamadı.")
    # Ses yolunu mevcut etiketle eşleştir (mümkünse)
    ses_etiket = None
    kayitli_ses = veri.get("ses")
    if kayitli_ses in (None, "", "yok", "__YOK__"):
        ses_etiket = "yok"
    else:
        norm = os.path.normpath(kayitli_ses)
        for et, yol in P.SESLER.items():
            if os.path.normpath(yol) == norm or os.path.basename(yol) == os.path.basename(norm):
                ses_etiket = et
                break
    for s in (veri.get("sahneler") or []):
        ik_d = s.get("ilk_kare_dosya")
        if isinstance(ik_d, str) and os.path.isfile(ik_d) and (_icinde(ik_d, CIKTI) or _icinde(ik_d, tam)):
            s["ilk_kare_url"] = url(ik_d)
    video_yol = os.path.join(tam, "video.mp4")
    return {
        "ad": klasor_adi,
        "klasor": tam,
        "senaryo": veri,
        "ses_etiket": ses_etiket,
        "video": url(video_yol) if os.path.isfile(video_yol) and os.path.getsize(video_yol) > 0 else None,
    }


@app.delete("/api/projeler/{klasor_adi}")
def proje_sil(klasor_adi: str):
    """Kaydedilmiş bir proje klasörünü siler (aktif üretim klasörüne dokunmaz)."""
    tam = _proje_klasoru_coz(klasor_adi)
    aktif = _aktif_is_id()
    if aktif and ISLER.get(aktif, {}).get("proje_klasor") == tam:
        raise HTTPException(409, "Şu an üretilen proje silinemez.")
    if send2trash is not None:
        send2trash(tam)  # geri alınabilir: Geri Dönüşüm Kutusu
        return {"tamam": True, "ad": klasor_adi, "cop_kutusu": True}
    shutil.rmtree(tam)
    return {"tamam": True, "ad": klasor_adi, "cop_kutusu": False}


@app.post("/api/ses-kaydet")
async def ses_kaydet(
    dosya_: UploadFile = File(..., alias="dosya"),
    ad: str = Form(default="Kendi Sesim"),
    metin: str = Form(default=""),
):
    """Tarayıcı mikrofonundan kaydedilen ses örneğini WAV olarak tts/sesler_ozel/ içine kaydeder."""
    veri = await dosya_.read()
    if len(veri) < 256 or len(veri) > 25 * 1024 * 1024:
        raise HTTPException(400, "Ses kaydı boş veya çok büyük (en çok 25 MB).")
    os.makedirs(P.OZEL_SESLER, exist_ok=True)
    temiz_ad = _metin(ad, 60) or "Kendi Sesim"
    dosya_adi = f"{slugify(temiz_ad, 30)}_{time.strftime('%H%M%S')}.wav"
    ham_yol = os.path.join(P.OZEL_SESLER, f".ham_{uuid.uuid4().hex[:8]}.bin")
    wav_yol = os.path.join(P.OZEL_SESLER, dosya_adi)
    try:
        with open(ham_yol, "wb") as f:
            f.write(veri)
        ff = ffmpeg_yolu()
        r = subprocess.run(
            [ff, "-y", "-i", ham_yol, "-ac", "1", "-ar", "44100", "-sample_fmt", "s16", wav_yol],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0 or not os.path.isfile(wav_yol) or os.path.getsize(wav_yol) < 100:
            raise HTTPException(400, "Ses kaydı WAV formatına dönüştürülemedi.")
    finally:
        if os.path.isfile(ham_yol):
            os.remove(ham_yol)

    meta_yol = os.path.join(P.OZEL_SESLER, "sesler.json")
    if os.path.isfile(meta_yol):
        with open(meta_yol, encoding="utf-8") as f:
            kayitlar = json.load(f)
    else:
        kayitlar = []
    kayitlar.append({"dosya": dosya_adi, "aciklama": temiz_ad, "metin": _metin(metin, 300)})
    _json_yaz_atomik(meta_yol, kayitlar)
    P.SESLER.clear()
    P.SESLER.update(P.sesleri_oku())
    etiket = f"{temiz_ad} (Özel)"
    return {"etiket": etiket, "ornek": url(wav_yol), "sesler": sesler()}


# ── sürüm güncelleme ve depolama / motor yönetimi ────────────────────────────────────────────────
@app.get("/api/guncelleme-kontrol")
def guncelleme_kontrol_uc(zorla: bool = False):
    return ortam_yonetim.guncelleme_kontrol(zorla=zorla)


@app.post("/api/guncelle")
def guncelle_baslat(g: dict = Body(default={})):
    """Harici Guncelle.bat sürecini başlatır; aktif üretim varsa reddeder."""
    if P._GPU_KILIDI.locked():
        raise HTTPException(409, "Aktif üretim sürerken güncelleme başlatılamaz.")
    script = os.path.join(KOK, "guncelle.ps1")
    if not os.path.isfile(script):
        raise HTTPException(404, "guncelle.ps1 bulunamadı.")
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, "-PaneliAc"]
    zip_url = str(g.get("zip_url") or "").strip()
    if zip_url:
        p = urlparse(zip_url)
        if p.scheme != "https" or (p.hostname or "").lower() not in _GUNCELLEME_HOSTLAR:
            raise HTTPException(400, "Güncelleme adresi yalnızca GitHub Releases (https://github.com/…) olabilir.")
        cmd += ["-ZipUrl", zip_url]
    creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    subprocess.Popen(cmd, cwd=KOK, creationflags=creationflags)
    return {"tamam": True, "mesaj": "Güncelleme penceresi başlatıldı."}


@app.get("/api/ortam/ozet")
def ortam_ozeti_uc():
    return ortam_yonetim.ortam_ozeti()


_INDIRME_KILIDI = threading.Lock()


@app.get("/api/ortam/indir/{bilesen_id}")
def ortam_indir_on_kontrol(bilesen_id: str):
    """İndirmeden önce boyut, boş disk ve donanıma uygunluk (indirme başlatmaz)."""
    try:
        return ortam_yonetim.indirme_on_kontrol(bilesen_id)
    except ValueError as err:
        raise HTTPException(400, str(err))


@app.post("/api/ortam/indir/{bilesen_id}")
def ortam_indir_uc(bilesen_id: str):
    """Model ağırlığını arka planda indirir; ilerleme /api/is/{id} üzerinden (GB, yüzde). Aynı anda tek indirme."""
    try:
        on = ortam_yonetim.indirme_on_kontrol(bilesen_id)
    except ValueError as err:
        raise HTTPException(400, str(err))
    if not on["yer_yetiyor"]:
        raise HTTPException(409, f"Diskte yer yetmiyor: ~{on['kalan_gb']} GB gerekli, {on['bos_gb']} GB boş.")
    if not _INDIRME_KILIDI.acquire(blocking=False):
        raise HTTPException(409, "Başka bir model iniyor. Bitmesini bekle ya da iptal et.")

    def fn(log):
        try:
            return ortam_yonetim.indirme_calistir(bilesen_id, log)
        except ortam_yonetim.IndirmeIptal:
            raise IptalEdildi()
        finally:
            _INDIRME_KILIDI.release()

    return is_baslat("indirme", fn, kilit=False)


@app.post("/api/ortam/indir-iptal/{is_id}")
def ortam_indir_iptal_uc(is_id: str):
    if not ortam_yonetim.indirme_iptal(is_id, ISLER):
        raise HTTPException(404, "Süren bir indirme bulunamadı.")
    return {"tamam": True}


@app.delete("/api/ortam/kaldir/{bilesen_id}")
def ortam_kaldir_uc(bilesen_id: str):
    if P._GPU_KILIDI.locked():
        raise HTTPException(409, "Aktif üretim sürerken model ağırlıkları kaldırılamaz.")
    try:
        return ortam_yonetim.bilesen_kaldir(bilesen_id)
    except ValueError as err:
        raise HTTPException(400, str(err))


@app.post("/api/ortam/onbellek-temizle")
def ortam_onbellek_temizle_uc():
    if P._GPU_KILIDI.locked():
        raise HTTPException(409, "Aktif üretim sürerken önbellek temizlenemez.")
    return ortam_yonetim.onbellek_temizle()


# ── dış çıktı klasörü, geçmiş temizleme ve Prompt Atölyesi (tek prompt -> görsel/video) ──────────
@app.get("/api/dosya-dis/{kimlik}/{ad}")
def dosya_dis(kimlik: str, ad: str):
    yol = _DIS_DOSYA_HARITA.get(kimlik)
    if not yol or not os.path.isfile(yol) or os.path.basename(yol) != ad:
        raise HTTPException(404, "Dosya bulunamadı.")
    return FileResponse(yol)


@app.delete("/api/videolar")
def gecmis_videolari_temizle():
    """cikti/ içindeki eski bitmiş video klasörlerini temizler (aktif üretime ve sistem önbelleklerine dokunmaz)."""
    if not os.path.isdir(CIKTI):
        return {"silinen": 0}
    aktif = _aktif_is_id()
    aktif_klasor = os.path.realpath(ISLER[aktif]["proje_klasor"]) if (aktif and ISLER.get(aktif, {}).get("proje_klasor")) else None
    korunan = {"yuklenen", "provalar", "onizleme", "ornekler", "muzik", "ses", "serbest",
               "motor_dogrulama", "hiz_benchmark", "ornek_ai_prompt_2sn", "longcat_image_dev_deneme"}
    silinen = 0
    with os.scandir(CIKTI) as girdiler:
        for giris in list(girdiler):
            if not giris.is_dir(follow_symlinks=False) or giris.name.startswith(".") or giris.name in korunan:
                continue
            if aktif_klasor and os.path.realpath(giris.path) == aktif_klasor:
                continue
            if os.path.isfile(os.path.join(giris.path, "video.mp4")) or os.path.isfile(os.path.join(giris.path, "senaryo.json")):
                shutil.rmtree(giris.path, ignore_errors=True)
                silinen += 1
    return {"tamam": True, "silinen": silinen}


@app.post("/api/klasor-sec")
def klasor_sec_uc():
    """Windows yerel klasör seçme penceresini açar ve seçilen dizin yolunu döndürür."""
    ps_kod = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$f = New-Object System.Windows.Forms.Form; $f.TopMost = $true; $f.StartPosition = 'CenterScreen'; "
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$d.Description = 'Maskot Studyo proje cikti klasorunu sec'; "
        "$d.ShowNewFolderButton = $true; "
        "if ($d.ShowDialog($f) -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }; "
        "$f.Dispose()"
    )
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", ps_kod],
            capture_output=True, text=True, timeout=60,
        )
        secilen = (r.stdout or "").strip()
        if secilen and os.path.isdir(secilen):
            _IZINLI_DIS_KOKLER.add(os.path.realpath(secilen))
            return {"secildi": True, "yol": secilen}
        return {"secildi": False, "yol": ""}
    except subprocess.TimeoutExpired:
        return {"secildi": False, "yol": "", "zaman_asimi": True}
    except Exception as err:
        raise HTTPException(500, f"Klasör seçici açılamadı: {err}")


@app.post("/api/prompt-optimize")
def prompt_optimize_uc(g: dict = Body(...)):
    """Türkçe fikri hedef motora uygun İngilizce isteme çevirir, puanlar ve denetler.

    saglayici: "Kural" (LLM'siz, anında) · "Yerel" (FLUX.2'nin Qwen3 kodlayıcısıyla ücretsiz çeviri + kural) · LLM adı.
    Anahtar yoksa ya da LLM hata verirse kural tabanlı sonuca düşer.
    """
    turkce_istem = _metin(g.get("turkce_istem"), 1000)
    if not turkce_istem:
        raise HTTPException(400, "Önce ne üretmek istediğini yaz.")
    tur = "gorsel" if g.get("tur") == "gorsel" else "video"
    motor = str(g.get("motor") or ("flux" if tur == "gorsel" else "wan")).strip()
    ilk_kare_motor = str(g.get("ilk_kare_motor") or "flux").strip()
    en_boy = g.get("en_boy") if g.get("en_boy") in EN_BOY_ORANLARI else "9:16"
    saglayici = str(g.get("saglayici") or "Kural").strip()
    llm_model = _metin(g.get("llm_model"), 120) or None
    kural = lambda metin, not_="", kaynak=None: _not_ekle(kurgu.prompt_kural_iyilestir(
        metin, motor, tur=tur, ilk_kare_motor=ilk_kare_motor, en_boy=en_boy, kaynak=kaynak), not_)
    if saglayici == "Kural":
        return kural(turkce_istem)
    if saglayici == "Yerel":
        if not P._GPU_KILIDI.acquire(blocking=False):
            raise HTTPException(409, "Ekran kartı şu an başka bir işte. Bitince tekrar dene ya da 'Kural' seçeneğini kullan.")
        try:
            t0 = time.time()
            cikti = alt_surec_calistir([TTS_PY, os.path.join(KOK, "uretim", "cevir.py"), "--metin", turkce_istem])
            ceviri = (sonuc_oku(cikti) or {}).get("ceviri", "").strip()
        except Exception as err:
            return kural(turkce_istem, f"Yerel çeviri çalışmadı ({str(err)[-120:]}); kural tabanlı sonuç gösteriliyor.")
        finally:
            P._GPU_KILIDI.release()
        if not ceviri:
            return kural(turkce_istem, "Yerel çeviri boş döndü; kural tabanlı sonuç gösteriliyor.")
        sonuc = kural(ceviri, f"Yerel Qwen3 ile çevrildi ({time.time() - t0:.0f} sn).", kaynak=turkce_istem)
        sonuc["ceviri"] = ceviri
        return sonuc
    if saglayici not in kurgu.LLM_SAGLAYICILAR:
        raise HTTPException(400, f"Geçersiz sağlayıcı: {saglayici}")
    sag_bilgi = kurgu.LLM_SAGLAYICILAR[saglayici]
    if sag_bilgi.get("anahtar_gerekli") and not kurgu.anahtar_oku(sag_bilgi["anahtar"]):
        return kural(turkce_istem, f"{saglayici} anahtarı yok; anahtarsız kural tabanlı sonuç gösteriliyor (Ayarlar'dan anahtar ekleyebilirsin).")
    try:
        return kurgu.prompt_optimize_et(
            turkce_istem,
            motor,
            saglayici=saglayici,
            tur=tur,
            ilk_kare_motor=ilk_kare_motor,
            en_boy=en_boy,
            model=llm_model,
        )
    except Exception as err:
        return kural(turkce_istem, f"{saglayici} yanıt vermedi ({str(err)[:120]}); kural tabanlı sonuç gösteriliyor.")


def _not_ekle(sonuc, not_):
    if not_:
        sonuc["aciklama"] = f"{not_} {sonuc['aciklama']}"
    return sonuc


@app.post("/api/prompt-denetle")
def prompt_denetle_uc(g: dict = Body(...)):
    """Elle düzenlenen istemi LLM'siz puanlar (0-100) ve eksikleri söyler."""
    tur = "gorsel" if g.get("tur") == "gorsel" else "video"
    return kurgu.prompt_puanla(_metin(g.get("ilk_kare"), 600), _metin(g.get("hareket"), 500) if tur == "video" else "",
                               tur, str(g.get("motor") or "wan"))


@app.post("/api/serbest-uret")
def serbest_uret_uc(g: dict = Body(...)):
    """Prompt Atölyesi: tek prompt'tan doğrudan seçili görsel veya video motoruyla çıktı üretir."""
    tur = "gorsel" if g.get("tur") == "gorsel" else "video"
    motor = str(g.get("motor") or ("flux" if tur == "gorsel" else "wan")).strip()
    ilk_kare = _metin(g.get("ilk_kare"), 600)
    hareket = _metin(g.get("hareket"), 500)
    if not ilk_kare and not hareket:
        raise HTTPException(400, "Üretim için en az bir prompt gir.")
    en_boy = g.get("en_boy") if g.get("en_boy") in EN_BOY_ORANLARI else "9:16"
    ilk_kare_motor = str(g.get("ilk_kare_motor") or "flux").strip()
    try:
        sure_sn = max(2.0, min(10.0, float(g.get("sure_sn") or 3.0)))
    except (ValueError, TypeError):
        sure_sn = 3.0
    cikti_kok = _metin(g.get("cikti_kok"), 400)
    if cikti_kok:
        gercek_kok = os.path.realpath(cikti_kok)
        if not (os.path.isdir(gercek_kok) and (_icinde(gercek_kok, CIKTI) or gercek_kok in _IZINLI_DIS_KOKLER)):
            raise HTTPException(400, "Seçilen kayıt klasörü doğrulanmadı. 'Klasör seç' düğmesiyle yeniden seç.")
        hedef_kok = gercek_kok
    else:
        hedef_kok = os.path.join(CIKTI, "serbest")
    os.makedirs(hedef_kok, exist_ok=True)
    damga = time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]

    bulut_mu = tur == "video" and bulut_motor_mu(motor)
    referans = _metin(g.get("referans"), 1024)
    if referans:
        if tur != "video" or bulut_mu:
            raise HTTPException(400, "Hazır ilk kare için yerel bir klip motoru seç.")
        if not (_icinde(referans, YUKLENEN) and os.path.isfile(referans)
                and os.path.splitext(referans)[1].lower() in (".png", ".jpg", ".jpeg", ".webp")):
            raise HTTPException(400, "İlk kare bulunamadı. Görseli yeniden seç.")
    if bulut_mu:
        from uretim.bulut_motor import bulut_anahtar_hazir
        ok, eksikler = bulut_anahtar_hazir(motor)
        if not ok:
            raise HTTPException(409, f"{motor} için API anahtarı eksik: {', '.join(eksikler)}")

    etkin_ik = motor if tur == "gorsel" else ilk_kare_motor
    longcat_etkin = (etkin_ik == "longcat")
    boyut_harita = (
        {"9:16": (576, 1024), "16:9": (1024, 576), "1:1": (768, 768)}
        if longcat_etkin
        else {"9:16": (432, 768), "16:9": (768, 432), "1:1": (640, 640)}
    )
    gw, gh = _coz_coz(g.get("ik_coz"), boyut_harita.get(en_boy, (432, 768)))
    try:
        ik_adim = min(35, max(2, int(g.get("ik_adim") or (20 if longcat_etkin else 4))))
        ik_rehber = round(min(12.0, max(1.0, float(g.get("ik_rehber") if g.get("ik_rehber") is not None else (4.5 if longcat_etkin else 1.0)))), 1)
        ik_tohum = max(-1, min(2_147_483_647, int(g.get("ik_tohum") if g.get("ik_tohum") is not None else -1)))
    except (ValueError, TypeError):
        raise HTTPException(400, "Görsel sayısal parametreleri geçersiz.")

    def fn(log):
        def _calis(cmd, cwd=None):
            return alt_surec_calistir(cmd, log_cb=log, iptal=P._IPTAL, cwd=cwd)

        if tur == "gorsel":
            hedef = os.path.join(hedef_kok, f"{damga}_{motor}.png")
            log(f"Görsel üretiliyor ({motor})…")
            if motor == "longcat":
                longcat_gorsel_uret(_calis, ilk_kare, hedef, genislik=gw, yukseklik=gh, adim=ik_adim, rehber=ik_rehber, tohum=ik_tohum)
            else:
                _calis([TTS_PY, os.path.join(KOK, "uretim", "gorsel.py"),
                        "--istem", ilk_kare, "--cikti", hedef, "--genislik", str(gw), "--yukseklik", str(gh),
                        "--adim", str(ik_adim), "--rehber", str(ik_rehber), "--tohum", str(ik_tohum)])
            return {"tur": "gorsel", "motor": motor, "yol": hedef, "url": url(hedef), "ad": os.path.basename(hedef)}

        hedef = os.path.join(hedef_kok, f"{damga}_{motor}.mp4")
        if bulut_mu:
            from uretim.bulut_motor import bulut_video_uret
            birlesik = ". ".join(p for p in (ilk_kare, hareket) if p)
            b_sure = 10.0 if float(g.get("bulut_sure") or sure_sn) >= 8.0 else 5.0
            log(f"Bulut video üretiliyor ({motor}, {int(b_sure)} sn)…")
            bulut_video_uret(motor, birlesik, hedef, sure_sn=b_sure, en_boy=en_boy, log_cb=log)
            return {"tur": "video", "motor": motor, "yol": hedef, "url": url(hedef), "ad": os.path.basename(hedef)}

        # Yerel video motorları (LTX / FramePack / Wan): önce ilk kare, sonra hareket
        if referans:
            kare_yol = referans
            log("1/2 Hazır ilk kare kullanılıyor.")
        else:
            kare_yol = os.path.join(hedef_kok, f"{damga}_ilkkare.png")
            log(f"1/2 İlk kare üretiliyor ({ilk_kare_motor})…")
            if ilk_kare_motor == "longcat":
                longcat_gorsel_uret(_calis, (ilk_kare or hareket) + ", no text", kare_yol, genislik=gw, yukseklik=gh, adim=ik_adim, rehber=ik_rehber, tohum=ik_tohum)
            else:
                _calis([TTS_PY, os.path.join(KOK, "uretim", "gorsel.py"),
                        "--istem", (ilk_kare or hareket) + ", no text", "--cikti", kare_yol,
                        "--genislik", str(gw), "--yukseklik", str(gh),
                        "--adim", str(ik_adim), "--rehber", str(ik_rehber), "--tohum", str(ik_tohum)])

        log(f"2/2 Video hareketlendiriliyor ({motor})…")
        hr = hareket or ilk_kare
        if motor == "ltx":
            from uretim.ek_motor import ltx_uret
            ltx_vars = {"9:16": (288, 512), "16:9": (512, 288), "1:1": (512, 512)}.get(en_boy, (288, 512))
            lw, lh = _coz_coz(g.get("ltx_coz"), ltx_vars)
            ham_ltx_k = max(9, min(161, int(g.get("ltx_kare") or 49)))
            ltx_kare = ((ham_ltx_k - 1) // 8) * 8 + 1
            ltx_fps = min(30, max(12, int(g.get("ltx_fps") or 24)))
            ltx_tohum = max(-1, min(2_147_483_647, int(g.get("ltx_tohum") if g.get("ltx_tohum") is not None else 42)))
            ltx_uret(_calis, kare_yol, hr, hedef, genislik=lw, yukseklik=lh, kare=ltx_kare, fps=ltx_fps, tohum=ltx_tohum)
        elif motor == "framepack":
            from uretim.ek_motor import framepack_uret
            fp_sure = round(min(10.0, max(1.0, float(g.get("fp_sure") or 1.0))), 1)
            fp_adim = min(35, max(8, int(g.get("fp_adim") or 16)))
            fp_gs = round(min(20.0, max(1.0, float(g.get("fp_gs") if g.get("fp_gs") is not None else 10.0))), 1)
            fp_tohum = max(-1, min(2_147_483_647, int(g.get("fp_tohum") if g.get("fp_tohum") is not None else 42)))
            fp_teacache = bool(g.get("fp_teacache", True))
            fp_koru_gb = round(min(16.0, max(-1.0, float(g.get("fp_koru_gb") if g.get("fp_koru_gb") is not None else -1.0))), 1)
            fp_crf = min(28, max(12, int(g.get("fp_crf") or 18)))
            framepack_uret(
                _calis, kare_yol, hr, hedef,
                sure=fp_sure, adim=fp_adim, tohum=fp_tohum, gs=fp_gs,
                teacache=fp_teacache, bellek_koru_gb=fp_koru_gb, crf=fp_crf,
            )
        elif motor == "wan":
            ham_wk = max(9, min(81, int(g.get("wan_kare") or 33)))
            wan_kare = str(((ham_wk - 1) // 4) * 4 + 1)
            wan_adim = str(min(35, max(8, int(g.get("wan_adim") or 12))))
            wan_rehber = str(round(min(12.0, max(1.0, float(g.get("wan_rehber") if g.get("wan_rehber") is not None else 5.0))), 1))
            wan_fps = str(16 if int(g.get("wan_fps") or 24) == 16 else 24)
            wan_tohum = str(max(-1, min(2_147_483_647, int(g.get("wan_tohum") if g.get("wan_tohum") is not None else -1))))
            wan_off = g.get("wan_offload") if g.get("wan_offload") in ("model", "group") else "auto"
            # Wan I2V: ilk kare tarifini hareketle birlikte vermek tutarlılığı artırır (2. rapor, E1)
            wan_istem = ", ".join(dict.fromkeys(", ".join(p for p in (hareket, ilk_kare) if p).split(", ")))[:700] or hr
            _calis([TTS_PY, os.path.join(KOK, "uretim", "video.py"),
                    "--resim", kare_yol, "--istem", wan_istem, "--cikti", hedef,
                    "--kare", wan_kare, "--adim", wan_adim, "--rehber", wan_rehber,
                    "--fps", wan_fps, "--tohum", wan_tohum, "--offload", wan_off])
        else:
            raise RuntimeError(f"Desteklenmeyen motor: {motor}")
        return {"tur": "video", "motor": motor, "yol": hedef, "url": url(hedef), "ilk_kare_url": url(kare_yol), "ad": os.path.basename(hedef)}

    return is_baslat("serbest", fn, kilit=not bulut_mu)


@app.post("/api/blender-prompt")
def blender_prompt_uc(g: dict = Body(...)):
    """Blender sekmesindeki Türkçe sahne/düzeltme prompt'unu 3B sahne ayar JSON'una çevirir."""
    prompt = _metin(g.get("prompt"), 800)
    if not prompt:
        raise HTTPException(400, "Önce Blender sahnesinde ne istediğini veya neyi düzeltmek istediğini yaz.")
    maskot = g.get("maskot") if g.get("maskot") in P.maskot_klasorleri() else "maskot"
    maskot_ad = os.path.basename(maskot) if maskot != "maskot" else "Ana Maskot"
    saglayici = str(g.get("saglayici") or "Gemini").strip()
    if saglayici not in kurgu.LLM_SAGLAYICILAR:
        saglayici = "Gemini"
    llm_model = _metin(g.get("llm_model"), 120) or None
    mevcut_ayar = g.get("mevcut_ayar") if isinstance(g.get("mevcut_ayar"), dict) else None
    return kurgu.blender_prompt_coz(
        prompt,
        mevcut_ayar=mevcut_ayar,
        maskot_ad=maskot_ad,
        saglayici=saglayici,
        model=llm_model,
    )


@app.post("/api/blender-onizle")
def blender_onizle_uc(g: dict = Body(...)):
    """Seçili maskot ve Blender ayarlarıyla hızlı 3B önizleme karesi (PNG) veya kısa 3B klip (MP4/WebM) render eder."""
    from uretim.ek_motor import blender_uret, blender_yolu
    if not blender_yolu():
        raise HTTPException(409, "Blender bulunamadı. blender.org'dan Blender 4.2 veya daha yeni sürümü kurup tekrar dene "
                                 "(farklı klasöre kurduysan BLENDER_YOLU ortam değişkenine blender.exe yolunu yaz).")
    maskot = g.get("maskot") if g.get("maskot") in P.maskot_klasorleri() else "maskot"
    tur = "video" if g.get("tur") == "video" else "kare"
    en_boy = g.get("en_boy") if g.get("en_boy") in EN_BOY_ORANLARI else "9:16"
    try:
        sure_sn = max(1.5, min(8.0, float(g.get("sure_sn") or 3.0)))
    except (ValueError, TypeError):
        sure_sn = 3.0
    ayar = kurgu.blender_ayar_temizle(g.get("ayar") if isinstance(g.get("ayar"), dict) else {})
    boyut_harita = {"9:16": (540, 960), "16:9": (960, 540), "1:1": (640, 640)}
    bw, bh = boyut_harita.get(en_boy, (540, 960))
    ayar["genislik"], ayar["yukseklik"] = bw, bh

    hedef_kok = os.path.join(CIKTI, "blender_studyo")
    os.makedirs(hedef_kok, exist_ok=True)
    damga = time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
    seffaf_video = (tur == "video" and ayar.get("arka_plan") == "seffaf")
    # Şeffaf klip: WebM (tarayıcı/HyperFrames) ya da MOV ProRes 4444 (Premiere, DaVinci, CapCut masaüstü)
    uzanti = ".png" if tur == "kare" else ((".mov" if g.get("bicim") == "mov" else ".webm") if seffaf_video else ".mp4")
    hedef = os.path.join(hedef_kok, f"{damga}_blender{uzanti}")

    def fn(log):
        def _calis(cmd, cwd=None):
            return alt_surec_calistir(cmd, log_cb=log, iptal=P._IPTAL, cwd=cwd)

        log("Blender 3B sahne render ediliyor…" if tur == "kare" else f"Blender 3B klip render ediliyor ({sure_sn:.1f} sn)…")
        blender_uret(
            _calis, hedef, sure_sn,
            ayar["poz"], ffmpeg_yolu(),
            hareket=ayar["hareket"], kamera=ayar["kamera"],
            ayar=ayar, maskot_klasor=maskot, tek_kare=(tur == "kare"),
        )
        return {
            "tur": tur,
            "yol": hedef,
            "url": url(hedef),
            "ad": os.path.basename(hedef),
            "ayar": ayar,
            "maskot": maskot,
        }

    # Klip ekran kartını saniyelerce meşgul eder: başka GPU üretimiyle aynı anda çalışmasın (tek kare hafif, serbest)
    return is_baslat("blender", fn, kilit=(tur == "video"))


def _mevcut_sunucu_denetle(port):
    """Portta zaten çalışan bir Maskot Stüdyo sunucusu varsa sürüm ve meşguliyet bilgisini döndürür."""
    base = f"http://127.0.0.1:{port}"
    for yol in ("/api/durum", "/api/bilgi"):
        try:
            req = urllib.request.Request(base + yol)
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                veri = json.loads(resp.read().decode("utf-8"))
            return {"calisiyor": True, "surum": veri.get("surum"), "mesgul": bool(veri.get("mesgul")), "yeni_uc": yol == "/api/durum"}
        except urllib.error.HTTPError:
            continue
        except Exception:
            return {"calisiyor": False}
    return {"calisiyor": False}


# ── Faz 3: şablon, kanca, komut, marka kiti, toplu kuyruk, uzun videodan Shorts ─────────────────────
def _llm_hazir(saglayici):
    """Anahtarı kayıtlı (ya da anahtar istemeyen) sağlayıcı; yoksa çalışan Ollama; o da yoksa None (kural yolu)."""
    sag = saglayici if saglayici in kurgu.LLM_SAGLAYICILAR else (ayarlar.studyo_ayar_oku().get("llm_saglayici") or "Gemini")
    bilgi = kurgu.LLM_SAGLAYICILAR.get(sag) or {}
    if bilgi and (not bilgi.get("anahtar_gerekli") or (bilgi.get("anahtar") and kurgu.anahtar_oku(bilgi["anahtar"]))):
        if sag != "Ollama" or kurgu.ollama_modeli():
            return sag, None
    ollama = kurgu.ollama_modeli()
    return ("Ollama", ollama) if ollama else None


@app.post("/api/kanca")
def kanca(g: dict = Body(...)):
    """İlk sahne için kural puanı + 3 alternatif (LLM varsa ondan, yoksa kalıp)."""
    metin = _metin(g.get("metin"), 400)
    konu = _metin(g.get("konu"), 80)
    if not metin:
        raise HTTPException(400, "İlk sahnenin metni boş.")
    sonuc = {"puan": buyume.kanca_puani(metin), "kaynak": "kural", "alternatifler": []}
    if g.get("alternatif"):
        llm = _llm_hazir(g.get("saglayici"))
        if llm:
            try:
                ham = kurgu.llm_cagir(llm[0], buyume.kanca_istemi(konu, metin), buyume.KANCA_SEMA, model=llm[1])
                alt = [_metin(k, 160) for k in (ham.get("kancalar") or []) if _metin(k, 160)][:3]
                if alt:
                    sonuc.update(kaynak=llm[0], alternatifler=sorted(
                        ({"metin": a, **buyume.kanca_puani(a)} for a in alt), key=lambda x: -x["puan"]))
            except Exception as err:  # LLM düşerse kural kalıplarına dön
                sonuc["not"] = f"{llm[0]} yanıt vermedi ({str(err)[:80]}); kalıp öneriler gösteriliyor."
        if not sonuc["alternatifler"]:
            sonuc["alternatifler"] = buyume.kanca_alternatifleri_kural(konu, metin)
    return sonuc


@app.post("/api/komut")
def komutla_duzenle(g: dict = Body(...)):
    """Kurgu komutu: LLM varsa sahne JSON'unu düzenler; yoksa kısalt/sil/taşı kuralları."""
    komut = _metin(g.get("komut"), 300)
    sahneler = g.get("sahneler")
    if not komut or not isinstance(sahneler, list) or not sahneler or len(sahneler) > 40:
        raise HTTPException(400, "Bir komut yaz ve kurguda en az bir sahne olsun.")
    try:
        yeni, mesaj = buyume.komut_kural(sahneler, komut)
    except ValueError as err:
        raise HTTPException(400, str(err))
    if yeni is not None:
        return {"sahneler": yeni, "mesaj": mesaj, "kaynak": "kural"}
    llm = _llm_hazir(g.get("saglayici"))
    if not llm:
        raise HTTPException(400, mesaj + " (Yapay zekâ bağlı değil; esprili yap gibi serbest komutlar için Ayarlar'dan bağla.)")
    maskot = g.get("maskot") if g.get("maskot") in P.maskot_klasorleri() else None
    pozlar = P.maskot_pozlari(maskot) if maskot else ["anlatiyor"]
    try:
        ham = kurgu.llm_cagir(llm[0], buyume.komut_istemi(
            [{"metin": s.get("metin", ""), "poz": s.get("poz", ""), "kart_turu": (s.get("kart") or {}).get("tur", "baslik"),
              "kart_icerigi": " | ".join(str(v if not isinstance(v, list) else " | ".join(v))
                                         for k, v in (s.get("kart") or {}).items() if k != "tur")} for s in sahneler], komut),
            kurgu.sema(pozlar), model=llm[1])
        temiz = kurgu.duzelt(ham, list(pozlar))
    except Exception as err:
        raise HTTPException(502, f"{llm[0]} komutu uygulayamadı ({str(err)[:120]}).")
    yeni = []
    for i, s in enumerate(temiz["sahneler"]):
        eski = sahneler[i] if i < len(sahneler) else {}
        yeni.append({**eski, "metin": s["metin"], "poz": s["poz"], "kart": kart_coz(s["kart_turu"], s["kart_icerigi"])})
    return {"sahneler": yeni, "mesaj": f"Komut uygulandı ({llm[0]}).", "kaynak": llm[0]}


@app.get("/api/marka-kitleri")
def marka_kitleri_listele():
    return {"kitler": [{**k, "logo_url": url(k["logo"]) if k.get("logo") else None} for k in buyume.marka_kitleri()],
            "yazi_tipleri": list(buyume.YAZI_TIPLERI)}


@app.post("/api/marka-kitleri")
def marka_kiti_kaydet(g: dict = Body(...)):
    try:
        return buyume.marka_kit_kaydet(g)
    except ValueError as err:
        raise HTTPException(400, str(err))


@app.delete("/api/marka-kitleri/{kit_id}")
def marka_kiti_sil(kit_id: str):
    if not buyume.marka_kit_sil(kit_id):
        raise HTTPException(404, "Marka kiti bulunamadı.")
    return {"tamam": True}


@app.post("/api/marka-logo")
def marka_logo_yukle(dosya_: UploadFile = File(..., alias="dosya")):
    veri = dosya_.file.read(5 * 1024 * 1024 + 1)
    if len(veri) > 5 * 1024 * 1024 or not veri.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(400, "Logo en fazla 5 MB'lık bir PNG olmalı (şeffaf arka plan önerilir).")
    os.makedirs(buyume.MARKA_KLASOR, exist_ok=True)
    yol = os.path.join(buyume.MARKA_KLASOR, f"logo_{uuid.uuid4().hex[:10]}.png")
    with open(yol, "xb") as f:
        f.write(veri)
    return {"yol": yol, "url": url(yol)}


_KUYRUK = {"thread": None, "iptal": threading.Event()}


def _kuyruk_isci(bekle=3.0):
    """Kuyruktaki konuları sırayla üretir. Tek GPU kuralı: başka iş sürerken bekler, kendi işi bitmeden yenisini açmaz."""
    while not _KUYRUK["iptal"].is_set():
        k = buyume.kuyruk_oku()
        oge = next((o for o in k["ogeler"] if o["durum"] == "bekliyor"), None) if k["durum"] == "calisiyor" else None
        if oge is None:
            if k["durum"] == "calisiyor":
                k["durum"] = "bitti"
                buyume.kuyruk_yaz(k)
            return
        if P._GPU_KILIDI.locked():
            time.sleep(bekle)
            continue
        fmt = k["format"] or {}
        try:
            taslak = kurgu_tasarla(KurguIstegi(konu=oge["konu"], **(fmt.get("kurgu") or {})), x_kurgu_anahtari="")
            yanit = uret({**(fmt.get("uret") or {}), "konu": oge["konu"], "sahneler": taslak["sahneler"],
                          "islem_turu": "yeni", "proje_klasor": None})
            if isinstance(yanit, JSONResponse):
                raise RuntimeError(json.loads(yanit.body).get("detail") or "Üretim başlatılamadı.")
            oge.update(durum="calisiyor", is_id=yanit["id"])
            buyume.kuyruk_yaz(k)
            while (is_ := ISLER.get(yanit["id"])) and is_["durum"] == "calisiyor":
                if _KUYRUK["iptal"].is_set():
                    P._iptal_et()
                time.sleep(bekle)
            is_ = ISLER.get(yanit["id"]) or {}
            oge.update(durum={"bitti": "bitti", "iptal": "iptal"}.get(is_.get("durum"), "hata"),
                       hata=is_.get("hata"), video=(is_.get("sonuc") or {}).get("video"))
        except HTTPException as err:
            if err.status_code == 409 and "başka bir üretim" in str(err.detail):
                continue  # kilidi o an başkası aldı: sırayı bozmadan yeniden dene
            oge.update(durum="hata", hata=str(err.detail)[:300])
        except Exception as err:
            oge.update(durum="hata", hata=str(err)[:300])
        k2 = buyume.kuyruk_oku()  # bu arada iptal edildiyse durumu koru
        k["durum"] = k2["durum"] if k2["durum"] == "iptal" else k["durum"]
        buyume.kuyruk_yaz(k)


def kuyruk_isci_baslat():
    if _KUYRUK["thread"] and _KUYRUK["thread"].is_alive():
        return False
    _KUYRUK["iptal"].clear()
    _KUYRUK["thread"] = threading.Thread(target=_kuyruk_isci, daemon=True)
    _KUYRUK["thread"].start()
    return True


@app.get("/api/kuyruk")
def kuyruk_durumu():
    k = buyume.kuyruk_oku()
    return {**k, "isci_calisiyor": bool(_KUYRUK["thread"] and _KUYRUK["thread"].is_alive())}


@app.post("/api/kuyruk")
def kuyruk_baslat(g: dict = Body(...)):
    mevcut = buyume.kuyruk_oku()
    if mevcut["durum"] == "calisiyor" and any(o["durum"] in ("bekliyor", "calisiyor") for o in mevcut["ogeler"]):
        raise HTTPException(409, "Bir toplu üretim zaten sürüyor. Bitmesini bekle ya da iptal et.")
    konular = buyume.konulari_ayikla(g.get("konular"))
    fmt = g.get("format") or {}
    try:
        KurguIstegi(konu="deneme", **(fmt.get("kurgu") or {}))  # biçimi baştan doğrula
        k = buyume.kuyruk_olustur(konular, fmt)
    except (ValueError, TypeError) as err:
        raise HTTPException(400, str(err)[:300])
    buyume.kuyruk_yaz(k)
    kuyruk_isci_baslat()
    return k


@app.post("/api/kuyruk/iptal")
def kuyruk_iptal():
    k = buyume.kuyruk_oku()
    k["durum"] = "iptal"
    for o in k["ogeler"]:
        if o["durum"] == "bekliyor":
            o["durum"] = "iptal"
    buyume.kuyruk_yaz(k)
    _KUYRUK["iptal"].set()
    return k


@app.post("/api/kuyruk/devam")
def kuyruk_devam():
    k = buyume.kuyruk_yeniden_baslangic(buyume.kuyruk_oku())
    for o in k["ogeler"]:
        if o["durum"] == "iptal":
            o["durum"] = "bekliyor"
    if not any(o["durum"] == "bekliyor" for o in k["ogeler"]):
        raise HTTPException(400, "Kuyrukta bekleyen konu yok.")
    k["durum"] = "calisiyor"
    buyume.kuyruk_yaz(k)
    kuyruk_isci_baslat()
    return k


@app.get("/api/kuyruk/oner")
def kuyruk_oner(konu: str = ""):
    return {"konular": buyume.aynisindan_konular(_metin(konu, 80))}


@app.post("/api/shorts-yukle")
def shorts_yukle(dosya_: UploadFile = File(..., alias="dosya")):
    if os.path.splitext(dosya_.filename or "")[1].lower() not in (".mp4", ".mov", ".mkv", ".webm"):
        raise HTTPException(400, "Bir video dosyası seç (MP4, MOV, MKV, WEBM).")
    os.makedirs(YUKLENEN, exist_ok=True)
    yol = os.path.join(YUKLENEN, "uzun_" + uuid.uuid4().hex + os.path.splitext(dosya_.filename)[1].lower())
    try:
        toplam = 0
        with open(yol, "xb") as f:
            while parca := dosya_.file.read(4 * 1024 * 1024):
                toplam += len(parca)
                if toplam > 4 * 1024 ** 3:
                    raise HTTPException(413, "Video en fazla 4 GB olabilir.")
                f.write(parca)
        bilgi = video_bilgisi(yol)
        if not bilgi["video_var"] or not bilgi["sure_sn"]:
            raise HTTPException(400, "Bu dosyada oynatılabilir bir video bulunamadı.")
    except Exception:
        if os.path.isfile(yol):
            os.remove(yol)
        raise
    return {"yol": yol, "url": url(yol), "sure_sn": bilgi["sure_sn"]}


@app.post("/api/shorts")
def shorts_baslat(g: dict = Body(...)):
    """Uzun video → transkript → en iyi 30-60 sn anlar → merkezden 9:16 + altyazı."""
    yol = os.path.realpath(_metin(g.get("yol"), 400))
    if not (os.path.isfile(yol) and _icinde(yol, YUKLENEN)):
        raise HTTPException(400, "Önce uzun videoyu yükle.")
    adet = max(1, min(3, int(g.get("adet") or 1)))
    saglayici = g.get("saglayici")

    def fn(log):
        from uretim.montaj import ass_yaz
        klasor = os.path.join(CIKTI, "shorts", time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6])
        os.makedirs(klasor, exist_ok=True)
        log.guncelle(proje_klasor=klasor, asama="transkript", asama_aciklama="Konuşma yazıya dökülüyor…")
        tj = os.path.join(klasor, "transkript.json")
        alt_surec_calistir([TTS_PY, os.path.join(KOK, "uretim", "shorts.py"), yol, tj], log_cb=log, iptal=P._IPTAL)
        with open(tj, encoding="utf-8") as f:
            kelimeler = [tuple(k) for k in json.load(f)]
        cumleler = buyume.cumlelere_bol(kelimeler)
        if not cumleler:
            raise RuntimeError("Videoda anlaşılır konuşma bulunamadı.")
        log.guncelle(asama="secim", asama_aciklama="En iyi anlar seçiliyor…")
        anlar, kaynak = None, "kural"
        llm = _llm_hazir(saglayici)
        if llm:
            try:
                ham = kurgu.llm_cagir(llm[0], buyume.shorts_istemi(cumleler, adet), buyume.SHORTS_SEMA, model=llm[1])
                anlar = [a for a in (ham.get("anlar") or []) if 15 <= float(a["bit"]) - float(a["bas"]) <= 75][:adet]
                kaynak = llm[0] if anlar else "kural"
            except Exception as err:
                log(f"{llm[0]} yanıt vermedi, kural seçimine dönülüyor: {str(err)[:100]}")
        anlar = anlar or buyume.en_iyi_anlar(cumleler, adet)
        videolar = []
        for n, an in enumerate(anlar, 1):
            bas, bit = float(an["bas"]), float(an["bit"])
            log.guncelle(asama="kirpma", asama_aciklama=f"{n}/{len(anlar)}. Short kırpılıyor (9:16)…")
            ass = os.path.join(klasor, f"short_{n}.ass")
            ass_yaz([(w, b - bas, e - bas) for w, b, e in kelimeler if bas <= b < bit], ass)
            hedef = os.path.join(klasor, f"short_{n}.mp4")
            alt_surec_calistir(buyume.kirp_komutu(ffmpeg_yolu(), yol, bas, bit, os.path.basename(ass), hedef),
                               log_cb=log, iptal=P._IPTAL, cwd=klasor)
            videolar.append({"video": url(hedef), "bas": round(bas, 1), "bit": round(bit, 1),
                             "neden": an.get("neden") or f"Puan {an.get('puan', 0)}: soru/sayı/ünlem yoğunluğu"})
        return {"videolar": videolar, "klasor": klasor, "kaynak": kaynak, "yuz_takibi": False}

    return is_baslat("shorts", fn, kilit=True)


if __name__ == "__main__":
    import argparse
    import sys
    import webbrowser

    a = argparse.ArgumentParser(description="Maskot Stüdyo")
    a.add_argument("--port", type=int, default=7860)
    a.add_argument("--ac", action="store_true", help="Tarayıcıda aç")
    a.add_argument("--yeniden-baslat", action="store_true", help="Eski sürüm boşta ise kapatıp güncel sürümü başlat")
    args = a.parse_args()

    mevcut = _mevcut_sunucu_denetle(args.port)
    if mevcut["calisiyor"]:
        if mevcut["surum"] == SUNUCU_SURUM:
            print(f"Maskot Stüdyo ({SUNUCU_SURUM}) zaten http://127.0.0.1:{args.port} adresinde çalışıyor.", flush=True)
            if args.ac:
                webbrowser.open(f"http://127.0.0.1:{args.port}")
            sys.exit(0)
        if mevcut["mesgul"]:
            print(
                f"http://127.0.0.1:{args.port} adresinde eski sürümde aktif bir video üretimi sürüyor.\n"
                "Aktif üretim otomatik sonlandırılmadı. İş bittikten sonra Maskot Studio.exe ile yeniden başlat.",
                flush=True,
            )
            sys.exit(1)
        print(
            f"http://127.0.0.1:{args.port} adresinde eski bir panel sürümü açık "
            f"(çalışan: {mevcut['surum'] or 'eski'}, güncel: {SUNUCU_SURUM}).",
            flush=True,
        )
        onay = args.yeniden_baslat
        if not onay and sys.stdin.isatty():
            cevap = input("Eski boşta sunucuyu kapatıp güncel sürümü başlatalım mı? [E/h]: ").strip().lower()
            onay = cevap in ("", "e", "evet", "y", "yes")
        if onay and mevcut.get("yeni_uc"):
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{args.port}/api/kapat", method="POST", data=b"{}")
                urllib.request.urlopen(req, timeout=2)
                for _ in range(25):
                    time.sleep(0.2)
                    if not _mevcut_sunucu_denetle(args.port)["calisiyor"]:
                        break
            except Exception as err:
                print(f"Eski sunucu kapatılamadı: {err}", flush=True)
                sys.exit(1)
        elif onay:
            print("Eski sunucu uzaktan kapatmayı desteklemiyor. Eski panel penceresini kapatıp Maskot Studio.exe'yi tekrar aç.", flush=True)
            sys.exit(1)
        else:
            print("İşlem iptal edildi. Farklı portta ikinci panel açılmadı.", flush=True)
            sys.exit(1)

    if buyume.kuyruk_oku().get("durum") == "calisiyor":  # yarıda kalan toplu üretim kaldığı yerden sürer
        buyume.kuyruk_yaz(buyume.kuyruk_yeniden_baslangic(buyume.kuyruk_oku()))
        kuyruk_isci_baslat()
    if args.ac:
        threading.Timer(2.5, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port)
