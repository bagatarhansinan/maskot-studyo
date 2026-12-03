"""Faz 3 — büyüme özellikleri (saf mantık; ağ/GPU yok, hepsi birim testli).

- Şablon galerisi: sahne yapısı, kart türleri, ton; LLM istemine girer ya da iskelet doldurur.
- Kanca puanı: ilk ~3 sn için kural tabanlı puan + kural alternatifleri.
- Komutla düzenleme: "3. sahneyi kısalt / sil / 2. sıraya taşı" kural komutları.
- Emoji altyazı sözlüğü ve sentetik ses efektleri (ffmpeg; dış dosya yok).
- Rhubarb vizemleri → Blender ağız ölçekleri.
- Uzun videodan Shorts: kural tabanlı an seçimi + 9:16 kırpma komutu.
- Marka kitleri ve toplu üretim kuyruğu (JSON dosyada kalıcı).
"""
import json
import os
import re
import threading
import time
import uuid

from uretim.ortak import CIKTI, KOK

# ── 1. Şablon galerisi ────────────────────────────────────────────────────────────────────────────
# yapi: (rol, kart_turu, poz, metin kalıbı, kart kalıbı); {konu} ve {i} doldurulur. "bilgi" rolü hedef süreye göre çoğalır.
SABLONLAR = {
    "bes_bilgi": {
        "ad": "5 ilginç bilgi", "ton": "meraklı, hızlı, sayılı liste",
        "aciklama": "Kanca + numaralı 5 bilgi + yorum sorusu.",
        "yapi": [
            ("kanca", "baslik", "saskin", "{konu} hakkında beş bilgi var, sonuncusu seni şaşırtacak!", "{konu}: *5 bilgi*"),
            ("bilgi", "sayi", "anlatiyor", "{i}. bilgi: {konu} ile ilgili ilginç bir gerçeği buraya yaz.", "{i} | {konu} | bilgi"),
            ("kapanis", "baslik", "selam", "Hangisini biliyordun? Yorumlara yaz!", "Hangisini *biliyordun?*"),
        ], "bilgi_sayisi": 5,
    },
    "biliyor_muydun": {
        "ad": "Biliyor muydun?", "ton": "samimi, şaşırtan tek bilgi",
        "aciklama": "Tek çarpıcı bilgi, nedeni ve kısa kapanış.",
        "yapi": [
            ("kanca", "vurgu", "saskin", "Biliyor muydun? {konu}.", "Biliyor muydun? | {konu}"),
            ("bilgi", "vurgu", "anlatiyor", "Bunun nedeni şu: buraya açıklamayı yaz.", "Neden? | *açıklama*"),
            ("kapanis", "baslik", "selam", "Daha fazlası için takipte kal!", "Takipte *kal!*"),
        ], "bilgi_sayisi": 2,
    },
    "tarihte_bugun": {
        "ad": "Tarihte bugün", "ton": "anlatı, tarih ve sonuç",
        "aciklama": "Tarih kartı, olayın öyküsü ve bugüne etkisi.",
        "yapi": [
            ("kanca", "sayi", "dusunuyor", "Tarihte bugün: {konu}.", "Tarihte bugün | {konu} | 📅"),
            ("bilgi", "alinti", "anlatiyor", "O gün olanları buraya yaz.", "Olay | kaynak"),
            ("kapanis", "vurgu", "selam", "Peki bu olay bugün hayatımızı nasıl etkiliyor? Yorumlara yaz!", "Bugüne *etkisi*"),
        ], "bilgi_sayisi": 2,
    },
    "urun_tanitim": {
        "ad": "Ürün tanıtımı", "ton": "ikna edici, fayda odaklı, net çağrı",
        "aciklama": "Sorun, ürün, 3 fayda, harekete çağrı.",
        "yapi": [
            ("kanca", "vurgu", "saskin", "Hâlâ bu sorunla mı uğraşıyorsun? {konu} tam sana göre.", "Sorun mu? | *{konu}*"),
            ("bilgi", "liste", "anlatiyor", "{i}. fayda: ürünün sana kazandırdığını buraya yaz.", "Fayda {i} | buraya yaz"),
            ("kapanis", "komut", "selam", "Hemen dene, bağlantı açıklamada!", "Hemen *dene*"),
        ], "bilgi_sayisi": 3,
    },
    "nasil_yapilir": {
        "ad": "Nasıl yapılır", "ton": "öğretici, adım adım, sade",
        "aciklama": "Hedef, numaralı adımlar, sonuç.",
        "yapi": [
            ("kanca", "baslik", "anlatiyor", "{konu}? Birkaç adımda göstereyim.", "{konu}"),
            ("bilgi", "adimlar", "anlatiyor", "{i}. adım: yapılacak işi buraya yaz.", "Adım {i} | buraya yaz"),
            ("kapanis", "baslik", "kutluyor", "İşte bu kadar! Denediysen yorumlara yaz.", "İşte *bu kadar!*"),
        ], "bilgi_sayisi": 4,
    },
    "efsane_gercek": {
        "ad": "Efsane mi gerçek mi?", "ton": "sorgulayan, karşılaştırmalı",
        "aciklama": "İnanış, karşılaştırma kartı, kanıt, hüküm.",
        "yapi": [
            ("kanca", "vurgu", "saskin", "{konu}. Efsane mi, gerçek mi?", "Efsane mi | *gerçek mi?*"),
            ("bilgi", "karsilastirma", "dusunuyor", "Çoğu kişi buna inanıyor ama bilim başka şey söylüyor.", "Efsane | inanış | Gerçek | kanıt"),
            ("kapanis", "baslik", "selam", "Sen buna inanıyor muydun? Yorumlara yaz!", "Sen ne *düşünüyorsun?*"),
        ], "bilgi_sayisi": 2,
    },
}


def sablon_listesi():
    return [{"id": k, "ad": v["ad"], "aciklama": v["aciklama"], "ton": v["ton"]} for k, v in SABLONLAR.items()]


def sablon_istem(sablon_id):
    """LLM kurgu istemine eklenecek yapı tarifi ('' = şablon yok)."""
    s = SABLONLAR.get(sablon_id or "")
    if not s:
        return ""
    yapi = "; ".join(f"{rol}: kart {kart}, poz {poz}" for rol, kart, poz, _m, _k in s["yapi"])
    return (f"\nVideo şablonu: \"{s['ad']}\". Ton: {s['ton']}. Yapı: {s['aciklama']} "
            f"Sahne düzeni ({yapi}); 'bilgi' sahnesini yaklaşık {s['bilgi_sayisi']} kez tekrarla.")


def sablon_kurgu(sablon_id, konu, pozlar, hedef_sure_sn=None, sinematik=False):
    """Anahtarsız şablon iskeleti (kurgu.sablon_kurgu ile aynı biçim)."""
    s = SABLONLAR[sablon_id]
    konu = " ".join((konu or "").split()).rstrip("?.!")
    if not konu:
        raise ValueError("Konu boş.")
    poz = lambda p: p if p in pozlar else ("anlatiyor" if "anlatiyor" in pozlar else pozlar[0])  # noqa: E731
    adet = s["bilgi_sayisi"]
    if hedef_sure_sn and sablon_id not in ("bes_bilgi",):
        adet = max(1, min(8, round(hedef_sure_sn / 7) - 2, adet + 2))
    sahneler = []
    for rol, kart, p, metin, kart_ic in s["yapi"]:
        for i in range(1, (adet if rol == "bilgi" else 1) + 1):
            sahneler.append({"metin": metin.format(konu=konu, i=i), "poz": poz(p), "kart_turu": kart,
                             "kart_icerigi": kart_ic.format(konu=konu, i=i)})
    if sinematik:
        for sh in sahneler:
            sh.update(ilk_kare=f"{konu}, sinematik fotoğraf, yumuşak doğal ışık", hareket="kamera yavaşça yaklaşıyor")
    return {"baslik": f"{s['ad']}: {konu}"[:80], "muzik_tarifi": "merak uyandıran hafif fon müziği", "sahneler": sahneler}


# ── 4. Kanca puanı ───────────────────────────────────────────────────────────────────────────────
_GUCLU = ("asla", "kimse", "gizli", "şaşır", "inanama", "yanlış", "neden", "nasıl", "aslında", "hiç", "sır", "tehlike",
          "biliyor muydun", "efsane", "gerçek", "ilk kez", "en ", "sadece", "hemen")
_ZAYIF_ACILIS = ("merhaba", "selam", "bugün", "bu videoda", "herkese", "hoş geldiniz", "arkadaşlar")
_SORU_RE = re.compile(r"\?|\b(mı|mi|mu|mü|neden|nasıl|ne|kim|hangi)\b", re.IGNORECASE)
_SAYI_RE = re.compile(r"\d|\b(bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yüz|bin|milyon|milyar)\b", re.IGNORECASE)
_HITAP_RE = re.compile(r"\b(sen|siz|seni|sana|senin|sizin)\b|\w+(sın|sin|sun|sün|ın|in|un|ün)\b\?", re.IGNORECASE)


def kanca_puani(metin):
    """İlk ~3 sn (≈7 kelime, 2,3 kelime/sn) için 0-100 puan ve Türkçe gerekçeler."""
    metin = " ".join(str(metin or "").split())
    kelimeler = metin.split()
    ilk = " ".join(kelimeler[:7]).lower()
    ilk_cumle = re.split(r"(?<=[.!?])\s", metin, maxsplit=1)[0]
    puan, artilar, eksiler = 20, [], []

    def kural(kosul, deger, arti, eksi):
        nonlocal puan
        if kosul:
            puan += deger
            artilar.append(arti)
        elif eksi:
            eksiler.append(eksi)
    kural(_SORU_RE.search(ilk), 20, "İlk saniyelerde soru var.", "İlk 3 sn'ye bir soru ekle.")
    kural(any(g in ilk for g in _GUCLU), 20, "Merak uyandıran güçlü kelime var.", "\"aslında\", \"kimse bilmiyor\" gibi merak kelimesi ekle.")
    kural(_SAYI_RE.search(ilk), 10, "Somut sayı var.", "Somut bir sayı kullan.")
    kural(_HITAP_RE.search(ilk), 10, "İzleyiciye doğrudan sesleniyor.", "İzleyiciye \"sen\" diye seslen.")
    kural(len(ilk_cumle.split()) <= 12, 10, "İlk cümle kısa.", "İlk cümleyi 12 kelimenin altına indir.")
    if any(ilk.startswith(z) for z in _ZAYIF_ACILIS):
        puan -= 25
        eksiler.insert(0, "\"Merhaba / bugün\" gibi girişler izleyiciyi kaçırır; doğrudan konuya gir.")
    else:
        puan += 10
    puan = max(0, min(100, puan))
    return {"puan": puan, "etiket": "Güçlü" if puan >= 70 else ("Orta" if puan >= 45 else "Zayıf"),
            "artilar": artilar, "oneriler": eksiler[:3]}


def kanca_alternatifleri_kural(konu, metin=""):
    """LLM yokken 3 kalıp kanca (puanıyla, yüksekten düşüğe)."""
    konu = " ".join(str(konu or metin or "bu konu").split()).rstrip("?.!")[:70]
    adaylar = [
        f"{konu}? Kimsenin söylemediği gerçek aslında çok basit.",
        f"Bunu bilmeyen yüzde doksan kişiden biri misin? {konu}.",
        f"Herkes {konu.lower()} hakkında yanılıyor, sen de mi?",
    ]
    return sorted(({"metin": a, **kanca_puani(a)} for a in adaylar), key=lambda x: -x["puan"])


KANCA_SEMA = {"type": "object", "additionalProperties": False, "required": ["kancalar"],
              "properties": {"kancalar": {"type": "array", "items": {"type": "string"}}}}


def kanca_istemi(konu, metin):
    return (f"Konu: {konu}\nMevcut açılış cümlesi: {metin}\n"
            "Bu kısa dikey video için ilk 3 saniyede izleyiciyi tutacak 3 farklı Türkçe açılış cümlesi yaz. "
            "Her biri en çok 12 kelime, sayıları yazıyla, emoji yok, uydurma iddia yok. JSON: {\"kancalar\": [..3 cümle..]}")


# ── 8. Komutla düzenleme (kural yolu) ────────────────────────────────────────────────────────────
_SIRA = {"ilk": 1, "birinci": 1, "ikinci": 2, "üçüncü": 3, "dördüncü": 4, "beşinci": 5, "altıncı": 6, "yedinci": 7,
         "sekizinci": 8, "dokuzuncu": 9, "onuncu": 10}
_NO = r"(\d+|" + "|".join(_SIRA) + r"|son)"


def _no(deger, toplam):
    deger = deger.lower()
    if deger == "son":
        return toplam
    return int(deger) if deger.isdigit() else _SIRA[deger]


def _kisalt(metin):
    cumleler = re.split(r"(?<=[.!?])\s+", metin.strip())
    if len(cumleler) > 1:
        return " ".join(cumleler[:max(1, len(cumleler) // 2)])
    k = metin.split()
    if len(k) <= 6:
        return metin
    return " ".join(k[:max(5, round(len(k) * 0.6))]).rstrip(",;:") + "."


def komut_kural(sahneler, komut):
    """Kısalt / sil / taşı / başa / sona. Döner: (yeni_sahneler, mesaj); kural dışı komutta (None, açıklama).
    Anlaşılan ama uygulanamayan komut (olmayan sahne, zaten kısa) ValueError: yapay zekâya boşuna gönderilmesin."""
    k = " ".join(str(komut or "").lower().split())
    sahneler = [dict(s) for s in sahneler]
    n = len(sahneler)
    m = re.search(_NO + r"\.?\s*sahne\w*", k)
    if not m:
        return None, "Hangi sahne? Ör. \"3. sahneyi kısalt\", \"2. sahneyi sil\", \"4. sahneyi başa taşı\"."
    i = _no(m.group(1), n)
    if not 1 <= i <= n:
        raise ValueError(f"{i}. sahne yok; bu kurguda {n} sahne var.")
    if "kısalt" in k:
        eski = sahneler[i - 1]["metin"]
        sahneler[i - 1]["metin"] = _kisalt(eski)
        if sahneler[i - 1]["metin"] == eski:
            raise ValueError(f"{i}. sahne zaten kısa.")
        return sahneler, f"{i}. sahne kısaltıldı."
    if re.search(r"\bsil|kaldır|çıkar", k):
        if n == 1:
            raise ValueError("Tek sahne silinemez.")
        sahneler.pop(i - 1)
        return sahneler, f"{i}. sahne silindi."
    if re.search(r"taşı|al\b|götür", k):
        if "başa" in k:
            hedef = 1
        elif "sona" in k:
            hedef = n
        else:
            h = re.search(_NO + r"\.?\s*(sıra|yer|sahne)\w*", k[m.end():])
            if not h:
                raise ValueError("Nereye? Ör. \"4. sahneyi 2. sıraya taşı\" ya da \"başa / sona taşı\".")
            hedef = _no(h.group(1), n)
        hedef = max(1, min(n, hedef))
        sahneler.insert(hedef - 1, sahneler.pop(i - 1))
        return sahneler, f"{i}. sahne {hedef}. sıraya taşındı."
    return None, "Yapay zekâ olmadan yalnız kısalt, sil ve taşı komutları çalışır."


def komut_istemi(sahneler, komut):
    return ("Aşağıdaki video kurgusunu kullanıcının komutuna göre düzenle. Komutun istemediği sahnelere dokunma, "
            "sahne alanlarını (metin, poz, kart_turu, kart_icerigi ve varsa görsel alanlar) koru. "
            f"Komut: {komut}\nMevcut sahneler:\n" + json.dumps(sahneler, ensure_ascii=False))


# ── 3. Emoji altyazı ve ses efektleri ────────────────────────────────────────────────────────────
# Kelime kökü → emoji (Noto Emoji, OFL; arayuz/fontlar/NotoEmoji.ttf). Kök küçük harf, kelime başında aranır.
EMOJI_SOZLUK = {
    "para": "💰", "zengin": "💰", "lira": "💰", "dolar": "💵", "kahve": "☕", "çay": "🍵", "ay": "🌙", "güneş": "☀️",
    "yıldız": "⭐", "uzay": "🚀", "roket": "🚀", "dünya": "🌍", "okyanus": "🌊", "deniz": "🌊", "su": "💧",
    "ateş": "🔥", "sıcak": "🔥", "soğuk": "🥶", "kalp": "❤️", "sev": "❤️", "beyin": "🧠", "düşün": "🤔", "fikir": "💡",
    "zaman": "⏰", "saat": "⏰", "hızlı": "⚡", "enerji": "⚡", "elektrik": "⚡", "telefon": "📱", "bilgisayar": "💻",
    "kitap": "📚", "okul": "🏫", "müzik": "🎵", "film": "🎬", "video": "🎬", "kedi": "🐱", "köpek": "🐶", "arı": "🐝",
    "balık": "🐟", "ağaç": "🌳", "çiçek": "🌸", "yemek": "🍽️", "sağlık": "💪", "spor": "⚽", "doğru": "✅",
    "yanlış": "❌", "dikkat": "⚠️", "tehlike": "⚠️", "gizli": "🤫", "sır": "🤫", "şaşır": "😮", "komik": "😂",
    "mutlu": "😊", "üzgün": "😢", "korku": "😱", "soru": "❓", "neden": "❓", "kazan": "🏆", "rekor": "🏆", "ilk": "🥇",
    "bilim": "🔬", "tarih": "📜", "harita": "🗺️", "araba": "🚗", "uçak": "✈️", "ev": "🏠", "iş": "💼", "yapay": "🤖",
    "robot": "🤖", "oyun": "🎮", "fotoğraf": "📸", "hediye": "🎁", "parti": "🎉", "kutla": "🎉",
}
_EMOJI_KOKLER = sorted(EMOJI_SOZLUK, key=len, reverse=True)


def emoji_bul(kelime):
    k = re.sub(r"[^\wçğıöşü]", "", str(kelime).lower().replace("I", "ı").replace("İ", "i"))
    if len(k) < 2:
        return None
    for kok in _EMOJI_KOKLER:
        # kısa kökler (ay, su, ev, iş) yalnız tam eşleşir: "aynı", "sunum" yanlış emoji almasın
        if k == kok or (len(kok) >= 4 and k.startswith(kok)):
            return EMOJI_SOZLUK[kok]
    return None


SFX = {  # ffmpeg ile sentetik üretilir (dış dosya, lisans yükü yok)
    "whoosh": ["-f", "lavfi", "-i", "anoisesrc=d=0.45:c=pink:a=0.5:r=48000",
               "-af", "highpass=f=400,lowpass=f=5000,afade=t=in:st=0:d=0.2,afade=t=out:st=0.2:d=0.25,volume=0.7"],
    "pop": ["-f", "lavfi", "-i", "sine=f=880:d=0.12:r=48000",
            "-af", "afade=t=in:st=0:d=0.005,afade=t=out:st=0.02:d=0.1,volume=0.6"],
}


def sfx_komutu(ff, ad, hedef):
    return [ff, "-y", "-loglevel", "error", *SFX[ad], "-ac", "1", "-c:a", "pcm_s16le", hedef]


def sfx_zamanlari(zamanlar, gruplar):
    """Sahne geçişlerine whoosh, sahne başına ilk emojili gruba pop. [(ad, sn)], çakışma yok."""
    olaylar = [("whoosh", max(0.0, bas - 0.15)) for bas, _uz in zamanlar[1:]]
    for bas, uz in zamanlar:
        g = next((g for g in gruplar if bas <= g["bas"] < bas + uz and any(emoji_bul(k["w"]) for k in g["kelimeler"])), None)
        if g and all(abs(g["bas"] - t) > 0.5 for _a, t in olaylar):
            olaylar.append(("pop", g["bas"]))
    return sorted(olaylar, key=lambda x: x[1])


# ── 6. Rhubarb vizemleri → ağız ölçeği (x genişlik, z açıklık) ───────────────────────────────────
VIZEM_OLCEK = {"A": (0.80, 0.08), "B": (0.95, 0.35), "C": (1.05, 0.60), "D": (1.10, 1.00), "E": (0.85, 0.70),
               "F": (0.65, 0.45), "G": (1.00, 0.20), "H": (0.95, 0.55), "X": (0.85, 0.10)}
RHUBARB_KOK = os.path.join(KOK, "motorlar", "rhubarb")


def rhubarb_yolu():
    for kok, _d, dosyalar in os.walk(RHUBARB_KOK):
        if "rhubarb.exe" in dosyalar or "rhubarb" in dosyalar:
            return os.path.join(kok, "rhubarb.exe" if "rhubarb.exe" in dosyalar else "rhubarb")
    return None


def vizem_kareleri(rhubarb_json, fps=24, sure=None):
    """Rhubarb `-f json` çıktısı → kare başına [genişlik, açıklık]."""
    ipuclari = (rhubarb_json or {}).get("mouthCues") or []
    son = sure if sure is not None else (ipuclari[-1]["end"] if ipuclari else 0)
    kareler, j = [], 0
    for f in range(max(1, round(son * fps))):
        t = f / fps
        while j < len(ipuclari) - 1 and t >= ipuclari[j]["end"]:
            j += 1
        v = ipuclari[j]["value"] if ipuclari and ipuclari[j]["start"] <= t < ipuclari[j]["end"] + 1e-6 else "X"
        kareler.append(list(VIZEM_OLCEK.get(v, VIZEM_OLCEK["X"])))
    return kareler


def rhubarb_vizemleri(wav, bas, sure, fps=24, calistir=None):
    """Rhubarb varsa sahne dilimi için kare başına vizem ölçekleri; yoksa ya da hata olursa None (genlik yöntemi)."""
    exe = rhubarb_yolu()
    if not exe:
        return None
    import subprocess
    import tempfile
    from uretim.ortak import ffmpeg_yolu
    calistir = calistir or (lambda k: subprocess.run(k, check=True, capture_output=True, timeout=120,
                                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    with tempfile.TemporaryDirectory() as tmp:
        dilim, cikti = os.path.join(tmp, "dilim.wav"), os.path.join(tmp, "agiz.json")
        try:
            calistir([ffmpeg_yolu(), "-y", "-loglevel", "error", "-ss", f"{bas:.3f}", "-t", f"{sure:.3f}", "-i", wav,
                      "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dilim])
            # phonetic: dil bağımsız tanıyıcı (Türkçe için İngilizce sözlükten iyi)
            calistir([exe, "-f", "json", "-r", "phonetic", "-q", "-o", cikti, dilim])
            with open(cikti, encoding="utf-8") as f:
                return vizem_kareleri(json.load(f), fps=fps, sure=sure)
        except (OSError, ValueError, subprocess.SubprocessError) as hata:
            print(f"Rhubarb çalışmadı, genlik yöntemine dönülüyor: {hata}", flush=True)
            return None


# ── 7. Uzun videodan Shorts ──────────────────────────────────────────────────────────────────────
def cumlelere_bol(kelimeler):
    """[(kelime, bas, bit)] → [{"metin","bas","bit"}]; nokta/soru/ünlem ya da 1 sn sessizlikte böler."""
    cumleler, akim = [], []
    for i, (w, b, e) in enumerate(kelimeler):
        akim.append((w, b, e))
        sonraki = kelimeler[i + 1][1] if i + 1 < len(kelimeler) else None
        if w.endswith((".", "?", "!")) or sonraki is None or sonraki - e > 1.0:
            cumleler.append({"metin": " ".join(x[0] for x in akim), "bas": akim[0][1], "bit": akim[-1][2]})
            akim = []
    return cumleler


def an_puani(metin):
    """Kural: soru, sayı, ünlem ve merak kelimesi yoğunluğu (100 kelime başına)."""
    k = max(1, len(metin.split()))
    ham = (3 * metin.count("?") + 2 * metin.count("!") + 2 * len(_SAYI_RE.findall(metin))
           + 2 * sum(metin.lower().count(g) for g in _GUCLU))
    return round(ham * 100 / k, 1)


def en_iyi_anlar(cumleler, adet=1, en_az=30.0, en_cok=60.0):
    """Cümle sınırında başlayıp biten 30-60 sn pencereler; puana göre, çakışmasız ilk `adet`."""
    adaylar = []
    for i in range(len(cumleler)):
        for j in range(i, len(cumleler)):
            uz = cumleler[j]["bit"] - cumleler[i]["bas"]
            if uz > en_cok:
                break
            if uz >= en_az:
                metin = " ".join(c["metin"] for c in cumleler[i:j + 1])
                adaylar.append({"bas": cumleler[i]["bas"], "bit": cumleler[j]["bit"], "metin": metin,
                                "puan": an_puani(metin) + (5 if "?" in cumleler[i]["metin"] else 0)})
    if not adaylar and cumleler:  # video 30 sn'den kısaysa tamamı
        adaylar = [{"bas": cumleler[0]["bas"], "bit": min(cumleler[-1]["bit"], cumleler[0]["bas"] + en_cok),
                    "metin": " ".join(c["metin"] for c in cumleler), "puan": 0}]
    secilen = []
    for a in sorted(adaylar, key=lambda x: (-x["puan"], x["bas"])):
        if all(a["bit"] <= s["bas"] or a["bas"] >= s["bit"] for s in secilen):
            secilen.append(a)
        if len(secilen) >= adet:
            break
    return sorted(secilen, key=lambda x: x["bas"])


SHORTS_SEMA = {"type": "object", "additionalProperties": False, "required": ["anlar"],
               "properties": {"anlar": {"type": "array", "items": {
                   "type": "object", "additionalProperties": False, "required": ["bas", "bit", "neden"],
                   "properties": {"bas": {"type": "number"}, "bit": {"type": "number"}, "neden": {"type": "string"}}}}}}


def shorts_istemi(cumleler, adet):
    satirlar = "\n".join(f"[{c['bas']:.1f}-{c['bit']:.1f}] {c['metin']}" for c in cumleler)[:24000]
    return (f"Aşağıdaki zamanlı transkriptten Shorts için en ilgi çekici {adet} anı seç. Her an 30-60 saniye, "
            "cümle başında başlayıp cümle sonunda bitsin, kendi başına anlaşılır olsun, çakışmasın. "
            f"JSON: {{\"anlar\": [{{\"bas\": sn, \"bit\": sn, \"neden\": kısa Türkçe}}]}}\n{satirlar}")


def kirp_komutu(ff, girdi, bas, bit, ass_yolu, hedef):
    """Merkezden 9:16 kırpma + 1080x1920 + altyazı yakma (yüz takibi yok)."""
    ass = ass_yolu.replace("\\", "/").replace(":", "\\:")
    vf = ("crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',scale=1080:1920:force_original_aspect_ratio=increase,"
          f"crop=1080:1920,setsar=1,ass='{ass}'")
    return [ff, "-y", "-loglevel", "error", "-ss", f"{bas:.3f}", "-to", f"{bit:.3f}", "-i", girdi, "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", hedef]


# ── 5. Marka kitleri ────────────────────────────────────────────────────────────────────────────
MARKA_KLASOR = os.path.join(CIKTI, "marka")
MARKA_DOSYA = os.path.join(MARKA_KLASOR, "kitler.json")
YAZI_TIPLERI = {  # bilgisayarda kurulu (Windows) ya da uygulamayla gelen yerel yazı tipleri; CDN yok
    "varsayilan": 'Roboto, "Segoe UI", Arial, sans-serif',
    "segoe": '"Segoe UI", Arial, sans-serif',
    "bahnschrift": 'Bahnschrift, "Segoe UI", sans-serif',
    "georgia": 'Georgia, "Times New Roman", serif',
    "trebuchet": '"Trebuchet MS", "Segoe UI", sans-serif',
    "verdana": 'Verdana, "Segoe UI", sans-serif',
    "impact": 'Impact, "Arial Black", sans-serif',
    "consolas": 'Consolas, "Courier New", monospace',
}
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_KILIT = threading.Lock()


def _json_oku(yol, varsayilan):
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return varsayilan


def _json_yaz(yol, veri):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    os.replace(gecici, yol)


def marka_kitleri():
    return _json_oku(MARKA_DOSYA, [])


def marka_kit_temizle(ham):
    ad = " ".join(str(ham.get("ad") or "").split())[:40]
    if not ad:
        raise ValueError("Marka kitine bir ad ver.")
    renk = str(ham.get("renk") or "#D93829")
    if not _HEX.match(renk):
        raise ValueError("Ana renk #RRGGBB biçiminde olmalı.")
    logo = str(ham.get("logo") or "")
    if logo and not (os.path.isfile(logo) and logo.lower().endswith(".png")
                     and os.path.realpath(logo).startswith(os.path.realpath(CIKTI))):
        raise ValueError("Logo PNG dosyası bulunamadı; yeniden yükle.")
    return {
        "id": re.sub(r"[^a-z0-9]", "", str(ham.get("id") or "").lower())[:16] or uuid.uuid4().hex[:8],
        "ad": ad, "renk": renk, "logo": logo,
        "yazi_tipi": ham.get("yazi_tipi") if ham.get("yazi_tipi") in YAZI_TIPLERI else "varsayilan",
        "giris": " ".join(str(ham.get("giris") or "").split())[:60],
        "cikis": " ".join(str(ham.get("cikis") or "").split())[:60],
    }


def marka_kit_kaydet(ham):
    kit = marka_kit_temizle(ham)
    with _KILIT:
        kitler = [k for k in marka_kitleri() if k.get("id") != kit["id"]] + [kit]
        _json_yaz(MARKA_DOSYA, kitler)
    return kit


def marka_kit_sil(kit_id):
    with _KILIT:
        kitler = marka_kitleri()
        kalan = [k for k in kitler if k.get("id") != kit_id]
        _json_yaz(MARKA_DOSYA, kalan)
    return len(kalan) < len(kitler)


def marka_kit_bul(kit_id):
    return next((k for k in marka_kitleri() if k.get("id") == kit_id), None) if kit_id else None


def marka_html_css(kit, sure):
    """HyperFrames sayfasına eklenecek (html, css). Logo 'assets/marka_logo.png' olarak kopyalanır."""
    if not kit:
        return "", ""
    import html as _h
    parcalar = []
    if kit.get("logo"):
        parcalar.append('<img class="marka-logo" src="assets/marka_logo.png" alt="">')
    if kit.get("giris"):
        parcalar.append(f'<div class="clip marka-kart marka-giris" data-start="0" data-duration="{min(1.0, sure):.3f}" '
                        f'data-track-index="8"><span>{_h.escape(kit["giris"])}</span></div>')
    if kit.get("cikis") and sure > 4:  # giriş kartıyla (0-1 sn) çakışmasın
        parcalar.append(f'<div class="clip marka-kart marka-cikis" data-start="{sure - 1.5:.3f}" data-duration="1.500" '
                        f'data-track-index="8"><span>{_h.escape(kit["cikis"])}</span></div>')
    css = (f"body {{ --kirmizi:{kit['renk']}; --alt-vurgu:{kit['renk']}; }}\n"
           f"body, .altyazi span {{ font-family:{YAZI_TIPLERI[kit.get('yazi_tipi', 'varsayilan')]} !important; }}\n"
           ".marka-logo { position:absolute; top:38px; left:42px; z-index:10; max-width:180px; max-height:120px; "
           "object-fit:contain; filter:drop-shadow(0 4px 10px rgba(0,0,0,.35)); }\n"
           ".marka-kart { position:absolute; inset:0; z-index:12; display:flex; align-items:center; justify-content:center; "
           f"background:{kit['renk']}; color:#fff; font-size:84px; font-weight:900; text-align:center; padding:80px; }}\n"
           ".marka-giris { animation:marka-sol .3s ease-in .7s both; }\n"
           ".marka-cikis { animation:marka-gir .35s ease-out both; }\n"
           "@keyframes marka-sol { to { opacity:0; } } @keyframes marka-gir { from { opacity:0; } }\n")
    return "\n".join(parcalar), css


# ── 2. Toplu üretim kuyruğu (kalıcı) ─────────────────────────────────────────────────────────────
KUYRUK_DOSYA = os.path.join(CIKTI, ".kuyruk.json")
KUYRUK_EN_COK = 50


def konulari_ayikla(metin):
    """Satır satır ya da CSV (ilk sütun = konu, başlık satırı 'konu' ise atlanır)."""
    import csv
    import io
    konular = []
    for satir in csv.reader(io.StringIO(str(metin or ""))):
        if not satir:
            continue
        konu = " ".join(satir[0].split()).strip('"')[:80]
        if konu and konu.lower() not in ("konu", "topic", "başlık"):
            konular.append(konu)
    return list(dict.fromkeys(konular))[:KUYRUK_EN_COK]


def kuyruk_oku():
    return _json_oku(KUYRUK_DOSYA, {"durum": "bos", "format": None, "ogeler": []})


def kuyruk_yaz(k):
    with _KILIT:
        _json_yaz(KUYRUK_DOSYA, k)


def kuyruk_olustur(konular, format_):
    if not konular:
        raise ValueError("En az bir konu yaz (her satıra bir konu).")
    return {"durum": "calisiyor", "format": format_, "olusturma": time.time(),
            "ogeler": [{"konu": k, "durum": "bekliyor", "is_id": None, "hata": None, "video": None} for k in konular]}


def kuyruk_yeniden_baslangic(k):
    """Uygulama kapanınca yarıda kalan öğe yeniden 'bekliyor' olur; sıra kaldığı yerden sürer."""
    for o in k.get("ogeler", []):
        if o["durum"] == "calisiyor":
            o.update(durum="bekliyor", is_id=None)
    return k


def aynisindan_konular(konu, adet=10):
    """'Aynı formatta 10 tane daha' için düzenlenebilir konu taslakları (LLM'siz)."""
    konu = " ".join(str(konu or "").split()).rstrip("?.!")[:60] or "Yeni konu"
    return [f"{konu} — bölüm {i}" for i in range(2, adet + 2)]
