"""Maskot Stüdyo: yeni başlayanlar için sade arayüz (/) ve detay isteyenler için uzman paneli (/uzman).

python uygulama.py  ->  http://127.0.0.1:7860
Arayüz statik dosyalardır (arayuz/); bu sunucu yalnız JSON uçları ve dosya sunumu yapar. Üretim, uzman paneliyle
aynı kodu ve aynı ekran kartı kilidini kullanır: iki taraftan aynı anda iki ağır iş başlamaz.
"""
import json
import os
import re
import threading
import time
import uuid
from typing import Literal

import gradio as gr
import uvicorn
from fastapi import Body, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import panel as P
from uretim import kurgu
from uretim.anlatim import kart_coz
from uretim.anlatim import ALTYAZI_KONUM, KART_ALANLARI, MUZIK_TARZLARI, ORNEKLER, TEMALAR, html_yaz, onizleme
from uretim.hat import IptalEdildi, alt_surec_calistir
from uretim.ortak import CIKTI, KOK, TTS_PY, parca_durumlari, slugify
from uretim.qa import video_bilgisi
from uretim.maskot_gorsel import maskot_katmani

ARAYUZ = os.path.join(KOK, "arayuz")
YUKLENEN = os.path.join(CIKTI, "yuklenen")
IZINLI_KOKLER = ("tts", "cikti", "maskot", "animasyon")  # /dosya altında sunulabilen klasörler
POZ_ADLARI = {"anlatiyor": "Anlatıyor", "dusunuyor": "Düşünüyor", "kahve": "Kahve içiyor", "kutluyor": "Kutluyor",
              "laptop": "Bilgisayarda", "saskin": "Şaşkın", "selam": "Selam veriyor", "uzgun": "Üzgün"}
# Kart türlerinin arayüzdeki adı, açıklaması ve alanlarının etiketi/örneği (alan sırası KART_ALANLARI'ndan)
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
ISLER = {}  # iş kimliği -> durum; tek kullanıcılı yerel uygulama, bellekte tutmak yeterli
MASKOT_IPTALLERI = {}


def url(yol):
    return "/dosya/" + os.path.relpath(yol, KOK).replace("\\", "/")


def _icinde(yol, kok):
    yol, kok = os.path.realpath(yol), os.path.realpath(kok)
    return yol == kok or yol.startswith(kok + os.sep)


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
    if tur == "gorsel" and os.path.isabs(temiz.get("istem", "")):  # yüklenen resim: yalnız kendi klasörümüzden
        if not (izin_dosya and _icinde(temiz["istem"], YUKLENEN) and os.path.isfile(temiz["istem"])):
            raise ValueError("Görsel kartındaki resim dosyası bulunamadı; yeniden yükle.")
    return temiz


def senaryo_dogrula(g):
    mod = g.get("mod", "maskot")
    if mod not in ("maskot", "video", "karma"):
        raise ValueError("Geçerli bir üretim türü seç.")
    maskot = g.get("maskot")
    if maskot not in P.maskot_klasorleri():
        raise ValueError("Bir maskot seç.")
    pozlar = P.maskot_pozlari(maskot)
    ham = g.get("sahneler") or []
    if not ham:
        raise ValueError("En az bir sahne olmalı.")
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
        sahne = {"metin": metin, "poz": s.get("poz"), "kart": kart}
        if mod != "maskot":
            klip = _metin(s.get("klip"), 1024)
            if klip and not (_icinde(klip, YUKLENEN) and os.path.isfile(klip) and klip.endswith(".mp4")):
                raise ValueError(f"{i}. sahnenin klibi bulunamadı. MP4 dosyasını yeniden yükle.")
            sahne.update(klip=klip, video_istemi=_metin(s.get("video_istemi"), 400))
        sahneler.append(sahne)
    gorunum = g.get("gorunum") or {}
    senaryo = {"mod": mod, "maskot": maskot, "sahneler": sahneler,
               "tema": gorunum.get("tema") if gorunum.get("tema") in TEMALAR else "krem",
               "altyazi_konum": gorunum.get("altyazi_konum") if gorunum.get("altyazi_konum") in ALTYAZI_KONUM else "orta",
               "altyazi_boyut": min(80, max(36, int(gorunum.get("altyazi_boyut") or 52))),
               "maskot_konum": "sag" if gorunum.get("maskot_konum") == "sag" else "orta"}
    return senaryo


def tam_senaryo(g):
    senaryo = senaryo_dogrula(g)
    ses = g.get("ses")
    if ses not in P.SESLER:
        raise ValueError("Bir anlatıcı sesi seç.")
    senaryo.update(ses=P.SESLER[ses], telaffuz_kontrol=bool(g.get("telaffuz", True)),
                   muzik_seviye=min(0.4, max(0.0, float(g.get("muzik_seviye") or 0.10))))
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


# ── arka plan işleri ─────────────────────────────────────────────────────────────────────────────
def is_baslat(ad, fn, kilit=True, iptal=None):
    """fn(log) arka planda çalışır; kilit=True ise ekran kartı kilidini bu iş tutar."""
    if kilit:
        if not P._GPU_KILIDI.acquire(blocking=False):
            raise HTTPException(409, "Şu an başka bir üretim sürüyor. Bitmesini bekle ya da iptal et.")
        P._IPTAL.clear()
    is_ = {"id": uuid.uuid4().hex[:10], "ad": ad, "durum": "calisiyor", "log": [], "sonuc": None, "hata": None,
           "baslangic": time.time()}
    ISLER[is_["id"]] = is_
    if iptal is not None:
        MASKOT_IPTALLERI[is_["id"]] = iptal

    def log(satir):
        is_["log"] = (is_["log"] + [satir])[-200:]

    def calis():
        try:
            is_["sonuc"] = fn(log)
            is_["durum"] = "bitti"
        except IptalEdildi:
            is_["durum"] = "iptal"
        except Exception as err:  # kullanıcıya gösterilecek mesaj; ayrıntı günlükte
            is_.update(durum="hata", hata=getattr(err, "message", None) or str(err))
        finally:
            MASKOT_IPTALLERI.pop(is_["id"], None)
            if kilit:
                P._GPU_KILIDI.release()
    threading.Thread(target=calis, daemon=True).start()
    return {"id": is_["id"]}


def _video_uret(senaryo, konu):
    def fn(log):
        ad = slugify(konu or "video")
        klasor = os.path.join(CIKTI, time.strftime("%Y%m%d_%H%M%S_") + ad + "_" + uuid.uuid4().hex[:8])
        os.makedirs(klasor, exist_ok=True)
        yol = os.path.join(klasor, "senaryo.json")
        with open(yol, "w", encoding="utf-8") as f:
            json.dump({**senaryo, "konu": konu}, f, ensure_ascii=False, indent=2)
        alt_surec_calistir([TTS_PY, os.path.join(KOK, "uretim", "anlatim.py"), yol, klasor], log_cb=log,
                           iptal=P._IPTAL)
        video = os.path.join(klasor, "video.mp4")
        bilgi = video_bilgisi(video)
        if not bilgi["ses_var"] or not bilgi["sure_sn"] or (bilgi["genislik"], bilgi["yukseklik"]) != (1080, 1920):
            raise RuntimeError("Çıktı doğrulanamadı. Dikey görüntü veya ses akışı eksik.")
        srt = os.path.join(klasor, "altyazi.srt")
        return {"video": url(video), "klasor": klasor, "ad": ad + ".mp4", "sure_sn": bilgi["sure_sn"],
                "altyazi": url(srt) if os.path.isfile(srt) and os.path.getsize(srt) else None}
    return fn


# ── uygulama ─────────────────────────────────────────────────────────────────────────────────────
app = FastAPI(title="Maskot Stüdyo")
app.mount("/arayuz", StaticFiles(directory=ARAYUZ), name="arayuz")


@app.get("/", response_class=HTMLResponse)
def ana_sayfa():
    with open(os.path.join(ARAYUZ, "index.html"), encoding="utf-8") as f:
        return f.read()


@app.get("/dosya/{yol:path}")
def dosya(yol: str):
    parcalar = yol.split("/")
    tam = os.path.join(KOK, *parcalar)
    if (parcalar[0] not in IZINLI_KOKLER or any(p.startswith(".") for p in parcalar)  # .venv, .env sunulmaz
            or not _icinde(tam, KOK) or not os.path.isfile(tam)):
        raise HTTPException(404, "Dosya yok")
    return FileResponse(tam)


@app.get("/api/bilgi")
def bilgi():
    with open(P.ANLATIM_ORNEK, encoding="utf-8") as f:
        ornek = json.load(f)
    return {
        "maskotlar": maskotlar(), "maskot_kutuphanesi": maskot_kutuphanesi(), "sesler": sesler(),
        "muzikler": [{"ad": a, "ornek": url(o) if (o := P.muzik_ornegi(a)) else None} for a in MUZIK_TARZLARI],
        "temalar": [{"ad": t, "renkler": TEMALAR[t], "ornek": url(o) if (o := P.tema_ornegi(t)) else None}
                    for t in TEMALAR],
        "kartlar": [{"tur": t, "ad": KART_BILGI[t][0], "aciklama": KART_BILGI[t][1],
                     "alanlar": [{"anahtar": a.lstrip("*"), "liste": a.startswith("*"),
                                  "etiket": KART_BILGI[t][2][a.lstrip("*")][0],
                                  "ornek": KART_BILGI[t][2][a.lstrip("*")][1]} for a in KART_ALANLARI[t]]}
                    for t in KART_ALANLARI],
        "altyazi_konumlari": list(ALTYAZI_KONUM),
        "ornek": {"konu": "Bu video sıfır lira", "sahneler": ornek["sahneler"], "maskot": "maskot"},
        "mesgul": P._GPU_KILIDI.locked(),
        "kurgu_saglayicilari": {ad: bool(kurgu.anahtar_oku(anahtar)) for ad, anahtar in kurgu.SAGLAYICILAR.items()},
    }


@app.get("/api/videolar")
def gecmis_videolar():
    """Diske kaydedilmiş son maskot videolarını listeler."""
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
        try:
            with open(senaryo, encoding="utf-8") as f:
                veri = json.loads(f.read(256_000))
                if isinstance(veri, dict):
                    baslik = _metin(veri.get("konu"), 80)
        except (OSError, ValueError):
            pass
        sonuc.append({"video": url(video), "klasor": giris.path, "ad": giris.name + ".mp4", "baslik": baslik,
                      "altyazi": url(srt) if _icinde(srt, giris.path) and os.path.isfile(srt) else None})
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
    poz = s.get("poz") if s.get("poz") in pozlar else pozlar[0]
    sahne = {"metin": _metin(s.get("metin"), 600) or " ", "poz": poz, "kart": kart}
    mod = g.get("mod", "maskot")
    if mod == "karma":
        sahne["_maskot_src"] = f"/api/maskot-katmani/{maskot}/{poz}"
    klip = s.get("klip")
    if isinstance(klip, str) and klip.lower().endswith(".mp4") and _icinde(klip, YUKLENEN) and os.path.isfile(klip):
        sahne["_klip"] = url(klip)
    if kart["tur"] == "gorsel" and os.path.isabs(kart.get("istem", "")):
        sahne["_gorsel"] = url(kart["istem"])
    gor = senaryo_dogrula({"maskot": maskot, "sahneler": [{"metin": "x", "poz": P.maskot_pozlari(maskot)[0],
                                                          "kart": {"tur": "baslik"}}], "mod": mod, "gorunum": g.get("gorunum")})
    # ilk üç kelime: her biri ayrı altyazı klibi, aynı yerde üst üste; en üstteki (sonuncu vurgulu) görünür
    kelimeler = [(w, 0.0, 9.0) for w in sahne["metin"].split()[:3]]
    sayfa = html_yaz([sahne], [(0.0, 9.0)], kelimeler, 9.0, False, gor)
    on_ek = "/dosya/" + maskot + "/"
    return sayfa.replace('src="assets/', f'src="{on_ek}').replace('muted playsinline', 'muted playsinline autoplay')


@app.post("/api/onizleme")
def onizleme_baslat(g: dict = Body(...)):
    try:
        senaryo = senaryo_dogrula(g)
    except ValueError as err:
        raise HTTPException(400, str(err))
    klasor = os.path.join(CIKTI, "onizleme", time.strftime("%Y%m%d_%H%M%S"))
    return is_baslat("onizleme", lambda log: {"resim": url(onizleme(senaryo, klasor))}, kilit=False)


class KurguIstegi(BaseModel):
    konu: str = Field(min_length=1, max_length=500)
    maskot: str = Field(min_length=1, max_length=120)
    saglayici: Literal["Claude", "Gemini"]
    sahne_sayisi: int | None = Field(default=None, ge=1)
    hedef_sure_sn: int | None = Field(default=None, ge=1)
    mod: Literal["maskot", "video", "karma"] = "maskot"


@app.post("/api/kurgu")
def kurgu_tasarla(g: KurguIstegi, x_kurgu_anahtari: str = Header(default="")):
    konu = g.konu.strip()
    if not konu or g.maskot not in P.maskot_klasorleri():
        raise HTTPException(400, "Bir konu yaz ve geçerli bir maskot seç.")
    pozlar = P.maskot_pozlari(g.maskot)
    if not pozlar:
        raise HTTPException(400, "Bu maskotun kullanılabilir pozu yok.")
    anahtar_adi = kurgu.SAGLAYICILAR[g.saglayici]
    anahtar = x_kurgu_anahtari.strip()
    if len(anahtar) > 512 or (anahtar and not re.fullmatch(r"[!-~]+", anahtar)):
        raise HTTPException(400, "API anahtarı biçimi geçersiz.")
    if not anahtar and not kurgu.anahtar_oku(anahtar_adi):
        raise HTTPException(409, f"{g.saglayici} API anahtarını gir ve tekrar dene.")
    try:
        taslak = kurgu.kurgu_uret(konu, pozlar, g.sahne_sayisi, g.saglayici,
                                 api_anahtari=anahtar or None, hedef_sure_sn=g.hedef_sure_sn, mod=g.mod)
        sahneler = []
        for s in taslak["sahneler"][:g.sahne_sayisi]:
            kart = kart_coz(s["kart_turu"], s["kart_icerigi"])
            if kart["tur"] == "gorsel":
                kart = {"tur": "baslik", "yazi": kart.get("yazi") or taslak["baslik"] or konu}
            sahne = {"metin": s["metin"], "poz": s["poz"], "kart": kart}
            if g.mod != "maskot":
                sahne["video_istemi"] = _metin(s.get("video_istemi"), 400)
            sahneler.append(sahne)
        temiz = senaryo_dogrula({"maskot": g.maskot, "sahneler": sahneler,
                                 "mod": "karma" if g.mod != "maskot" else "maskot"})
    except Exception:
        raise HTTPException(502, f"{g.saglayici} kullanılabilir bir kurgu döndürmedi. API anahtarını, model ayarını ve bağlantını kontrol et.")
    return {"baslik": _metin(taslak["baslik"], 80) or konu[:80], "sahneler": temiz["sahneler"]}


@app.post("/api/uret")
def uret(g: dict = Body(...)):
    try:
        senaryo = tam_senaryo(g)
    except ValueError as err:
        raise HTTPException(400, str(err))
    if senaryo["mod"] != "maskot" and any(not s["klip"] for s in senaryo["sahneler"]):
        eksikler = [p["ad"] for p in parca_durumlari()
                    if not p["hazir"] and p["ad"].startswith(("FLUX", "Wan"))]
        if eksikler:
            raise HTTPException(409, "Eksik video motoru: " + ", ".join(eksikler)
                                + ". Bu sahnelere MP4 yükleyebilir ya da modelleri kurabilirsin.")
    return is_baslat("video", _video_uret(senaryo, _metin(g.get("konu"), 80)))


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
        sonuc = P.ses_olustur(_metin(g.get("ad"), 60), stil, "", None)  # kendi içinde ekran kartı kilidini alır
        etiket = sonuc[2]["value"]
        return {"etiket": etiket, "ornek": url(P.SESLER[etiket]), "sesler": sesler()}
    return is_baslat("ses", fn, kilit=False)


@app.post("/api/muzik-uret")
def muzik_uret(g: dict = Body(...)):
    tarif = _metin(g.get("tarif"), 300)
    if not tarif:
        raise HTTPException(400, "Müziği tarif et (İngilizce, ör. calm piano, warm).")
    return is_baslat("muzik", lambda log: (lambda r: {"yol": r[0], "ornek": url(r[0])})(P.tekil_muzik(tarif, 60, 8)),
                     kilit=False)


@app.post("/api/yukle")
async def yukle(dosya_: UploadFile = File(..., alias="dosya")):
    uzanti = os.path.splitext(dosya_.filename or "")[1].lower()
    if uzanti not in (".wav", ".mp3", ".ogg", ".m4a", ".flac", ".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(400, "Bu dosya türü desteklenmiyor (ses: wav/mp3/ogg/m4a/flac, resim: png/jpg/webp).")
    os.makedirs(YUKLENEN, exist_ok=True)
    ad = time.strftime("%Y%m%d_%H%M%S_") + re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(dosya_.filename))[-60:]
    yol = os.path.join(YUKLENEN, ad)
    with open(yol, "wb") as f:
        f.write(await dosya_.read())
    return {"yol": yol, "url": url(yol)}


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
    is_ = ISLER.get(is_id)
    if not is_:
        raise HTTPException(404, "İş bulunamadı (uygulama yeniden başlatılmış olabilir).")
    return {**is_, "gecen_sn": round(time.time() - is_["baslangic"])}


@app.post("/api/iptal")
def iptal():
    P._iptal_et()
    return {"tamam": True}


app = gr.mount_gradio_app(app, P.panel_olustur().queue(), path="/uzman")

if __name__ == "__main__":
    import argparse
    import webbrowser
    a = argparse.ArgumentParser(description="Maskot Stüdyo")
    a.add_argument("--port", type=int, default=7860)
    a.add_argument("--ac", action="store_true", help="Tarayıcıda aç")
    args = a.parse_args()
    if args.ac:
        threading.Timer(2.5, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    uvicorn.run(app, host="127.0.0.1", port=args.port)
