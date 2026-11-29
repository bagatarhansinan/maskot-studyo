"""Konudan maskotlu anlatım kurgusu (sahne metni, poz, kart) üretir: Claude ya da Gemini ile.

API anahtarları proje kökündeki .env dosyasında durur (ANTHROPIC_API_KEY, GEMINI_API_KEY); hiçbir yere yazdırılmaz.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uretim.anlatim import KART_ALANLARI  # noqa: E402
from uretim.ortak import KOK  # noqa: E402

ENV = os.path.join(KOK, ".env")
CLAUDE_MODEL = "claude-opus-5-5"
GEMINI_MODEL = "gemini-3.1-flash-lite"
SAGLAYICILAR = {"Claude": "ANTHROPIC_API_KEY", "Gemini": "GEMINI_API_KEY"}
_EKSIK_TURKCE = frozenset(("hic", "icin", "degil", "cok", "simdi", "sifir", "ucretsiz",
                           "basari", "dunya", "yuksek", "dusuk", "yuzde", "ihtiyac"))


def _yazim_isaretleri(taslak):
    metinler = [taslak["baslik"]]
    for sahne in taslak["sahneler"]:
        metinler.append(sahne["metin"])
        if sahne["kart_turu"] != "gorsel":
            metinler.append(sahne["kart_icerigi"])
    return set(re.findall(r"\b\w+\b", " ".join(metinler).casefold())) & _EKSIK_TURKCE


def _noktalama_temizle(metin):
    # Ondalık sayılardaki virgüle ve bağlantılardaki noktaya dokunma.
    metin = re.sub(r"\s+([,.!?;:…])", r"\1", metin)
    metin = re.sub(r"([,!;?])(?=[^\W\d_])", r"\1 ", metin)
    if not metin or metin.rstrip('”"»)]').endswith((".", "!", "?", "…")):
        return metin
    metin = metin.rstrip(",;:")
    soru = re.search(r"\b(?:mı|mi|mu|mü)(?:sınız|siniz|sunuz|sünüz|sın|sin|sun|sün)?$",
                     metin.casefold())
    return metin + ("?" if soru else ".")


def _noktalama_sorunlari(taslak):
    return [i for i, s in enumerate(taslak["sahneler"], 1)
            if s["metin"] != _noktalama_temizle(s["metin"])
            or re.search(r"(?:^|[.!?]\s+)Peki\s+\w", s["metin"])
            or (len(s["metin"].split()) >= 25 and not re.search(r"[,.!?;:]\s+\w", s["metin"]))]


def _anlatim_noktala(taslak):
    for sahne in taslak["sahneler"]:
        sahne["metin"] = _noktalama_temizle(sahne["metin"])
    return taslak

SISTEM = """Sen Türkçe kısa dikey videolar (Reels / Shorts, 9:16) için senaryo yazıyorsun. Videoda sevimli bir maskot
karakter konuyu anlatıyor; her sahnede ekranın üstünde bir bilgi kartı, altta maskotun bir pozu var.

Kurallar:
- Tüm Türkçe metinleri standart Türkiye Türkçesiyle yaz. Ç, Ğ, İ, Ö, Ş, Ü ve ı harflerini doğru kullan.
  Örnek: "Hic paraniz yoksa" yerine "Hiç paranız yoksa"; "Ucretsiz Kaynaklar" yerine "Ücretsiz Kaynaklar".
  Yanıtı vermeden önce anlatım ve kart metinlerini yazım, noktalama, kişi ve ek uyumu açısından kontrol et.
- Anlatımda her cümleyi büyük harfle başlat ve nokta, soru işareti veya ünlemle bitir.
  Noktalama işaretinden önce boşluk bırakma. Ardından bir boşluk bırak.
  Okurken durak gereken yerde Türkçe yazım kurallarına göre virgül kullan.
  Örnek: "Peki, arılar yönlerini nasıl bulur? Güneşi, kokuları ve çevredeki işaretleri kullanırlar."
  Sahneyi virgülle veya yarım cümleyle bitirme. Kart başlıklarına sırf başlık oldukları için nokta ekleme.
- İlk sahne merak uyandıran bir kanca olsun; son sahne izleyiciye yorum yaptıracak bir soruyla bitsin.
- Her sahnenin "metin" alanı anlatıcının okuyacağı 1-2 kısa, akıcı Türkçe cümle. Sayıları yazıyla yaz ("sekiz", "iki bin
  yirmi beş"), kısaltma ve emoji kullanma; metin seslendirilecek.
- Emin olmadığın rakam, tarih ya da iddiayı uydurma; yaygın kabul gören bilgiyi kullan.
- "poz": sahnenin duygusuna en uygun maskot pozu, yalnız verilen listeden.
- "kart_turu" ve "kart_icerigi": kart alanlarını | ile ayır, alan sırası aşağıda. Kart yazıları çok kısa olsun (en çok 5-6
  kelime), en önemli kelimeyi *yıldız* içine al. Kartlar metni tekrarlamasın, onu görselleştirsin (sayı, karşılaştırma,
  liste, ilerleme...). "gorsel" kartını en fazla bir kez kullan; ilk alanı İngilizce görsel tarifi olsun.
- Sayıları yazıyla yazma kuralı yalnız anlatım metni içindir. İlerleme kartının yüzde alanına
  sadece 0 ile 100 arasında bir rakam yaz (örnek: "Hedefe ulaşma | 60").
- "muzik_tarifi": videoya uyan sözsüz fon müziği, İngilizce kısa tarif.
- "baslik": videonun kısa Türkçe adı.

Kart türleri ve alan sırası:
""" + "\n".join(f"- {t}: {' | '.join(a.lstrip('*') + ('…' if a.startswith('*') else '') for a in al)}"
                for t, al in KART_ALANLARI.items())


def sema(pozlar, sinematik=False):
    """Yanıtın JSON şeması: pozlar ve kart türleri liste dışına çıkamaz."""
    sahne = {"type": "object", "additionalProperties": False,
             "required": ["metin", "poz", "kart_turu", "kart_icerigi"],
             "properties": {"metin": {"type": "string"}, "poz": {"type": "string", "enum": list(pozlar)},
                            "kart_turu": {"type": "string", "enum": list(KART_ALANLARI)},
                            "kart_icerigi": {"type": "string"}}}
    if sinematik:
        sahne["properties"]["video_istemi"] = {"type": "string"}
        sahne["required"].append("video_istemi")
    return {"type": "object", "additionalProperties": False, "required": ["baslik", "muzik_tarifi", "sahneler"],
            "properties": {"baslik": {"type": "string"}, "muzik_tarifi": {"type": "string"},
                           "sahneler": {"type": "array", "items": sahne}}}


def anahtar_oku(ad):
    """.env içinden bir anahtarı okur; yoksa ortam değişkenine bakar."""
    if os.path.isfile(ENV):
        with open(ENV, encoding="utf-8") as f:
            for satir in f:
                k, _, v = satir.strip().partition("=")
                if k == ad and v:
                    return v
    return os.environ.get(ad)


def anahtar_kaydet(ad, deger):
    """.env içinde tek bir anahtarı yazar/günceller; diğer satırlara dokunmaz."""
    satirlar = []
    if os.path.isfile(ENV):
        with open(ENV, encoding="utf-8") as f:
            satirlar = [s.rstrip("\n") for s in f if not s.startswith(ad + "=")]
    satirlar.append(f"{ad}={deger.strip()}")
    with open(ENV, "w", encoding="utf-8") as f:
        f.write("\n".join(satirlar) + "\n")


def duzelt(veri, pozlar):
    """Model çıktısını güvenli hale getirir: geçersiz poz/kart türü varsayılana döner, boş sahne atılır."""
    yedek_poz = "anlatiyor" if "anlatiyor" in pozlar else pozlar[0]
    sahneler = []
    for s in veri.get("sahneler", []):
        metin = " ".join(str(s.get("metin", "")).split())
        if not metin:
            continue
        sahneler.append({"metin": metin,
                         "poz": s.get("poz") if s.get("poz") in pozlar else yedek_poz,
                         "kart_turu": s.get("kart_turu") if s.get("kart_turu") in KART_ALANLARI else "baslik",
                         "kart_icerigi": str(s.get("kart_icerigi", "")).strip()})
        if s.get("video_istemi"):
            sahneler[-1]["video_istemi"] = str(s["video_istemi"]).strip()[:400]
    if not sahneler:
        raise ValueError("Model hiç sahne döndürmedi; konuyu biraz daha açık yazıp tekrar dene.")
    return {"baslik": str(veri.get("baslik", "")).strip(), "muzik_tarifi": str(veri.get("muzik_tarifi", "")).strip(),
            "sahneler": sahneler}


def _claude(istek, sema_, api_anahtari=None):
    import anthropic
    anahtar = api_anahtari or anahtar_oku("ANTHROPIC_API_KEY")
    if not anahtar:
        raise RuntimeError("Claude API anahtarı kayıtlı değil (panelde 'API anahtarları').")
    try:
        yanit = anthropic.Anthropic(api_key=anahtar).beta.messages.create(
            model=CLAUDE_MODEL, max_tokens=16000, system=SISTEM, messages=[{"role": "user", "content": istek}],
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": sema_}},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default")  # reddedilirse uygun modelle tekrar dener
    except anthropic.AuthenticationError:
        raise RuntimeError("Claude API anahtarı geçersiz.")
    except anthropic.RateLimitError:
        raise RuntimeError("Claude hız sınırına takıldı; biraz bekleyip tekrar dene.")
    except anthropic.APIConnectionError:
        raise RuntimeError("Claude'a bağlanılamadı; internet bağlantını kontrol et.")
    except anthropic.APIStatusError as err:
        raise RuntimeError(f"Claude hata verdi ({err.status_code}): {err.message}")
    if yanit.stop_reason == "refusal":
        raise RuntimeError("Claude bu konuda senaryo yazmayı reddetti; konuyu değiştir.")
    return json.loads(next(b.text for b in yanit.content if b.type == "text"))


def _gemini(istek, sema_, api_anahtari=None):
    from google import genai
    from google.genai import types
    anahtar = api_anahtari or anahtar_oku("GEMINI_API_KEY")
    if not anahtar:
        raise RuntimeError("Gemini API anahtarı kayıtlı değil (panelde 'API anahtarları').")
    try:
        with genai.Client(api_key=anahtar) as client:
            yanit = client.models.generate_content(
                model=anahtar_oku("GEMINI_MODEL") or GEMINI_MODEL, contents=istek,
                config=types.GenerateContentConfig(system_instruction=SISTEM, response_mime_type="application/json",
                                                   response_json_schema=sema_))
    except Exception as err:  # google-genai hata sınıfları sürüme göre değişiyor; mesajı olduğu gibi göster
        raise RuntimeError(f"Gemini hata verdi: {err}")
    if not yanit.text:
        raise RuntimeError("Gemini boş yanıt döndürdü (güvenlik filtresi olabilir); konuyu değiştir.")
    return json.loads(yanit.text)


def kurgu_uret(konu, pozlar, sahne_sayisi=None, saglayici="Claude", *, api_anahtari=None, hedef_sure_sn=None, mod="maskot"):
    """Konudan {'baslik', 'muzik_tarifi', 'sahneler': [{metin, poz, kart_turu, kart_icerigi}]} döndürür."""
    konu = (konu or "").strip()
    if not konu:
        raise ValueError("Konu boş.")
    sahne_hedefi = ("Sahne sayısını konuya ve hedef süreye göre seç. Gerektiğinde sahne ekle veya çıkar."
                   if sahne_sayisi is None else f"Hedef sahne sayısı: {int(sahne_sayisi)}")
    sure_hedefi = ""
    if hedef_sure_sn is not None:
        sure_hedefi = (
            f"Videonun hedef toplam süresi {hedef_sure_sn} saniye. "
            f"Anlatım metinlerinin toplamı kabaca {max(1, round(hedef_sure_sn * 2.1))} kelime olmalı. "
            "Sadece anlatıcının okuyacağı metinleri hesaba kat. "
            "Süreyi toplam kelime sayısı / 2,3 + sahne sayısı × 0,35 + 0,8 saniye ile tahmin et. "
            "Taslağı döndürmeden önce kelime sayısını ve sahne sayısını hedef süreye yakın olacak şekilde düzenle.\n"
        )
    istek = (f"Konu: {konu}\n{sahne_hedefi}\n{sure_hedefi}"
             f"Kullanılabilir maskot pozları: {', '.join(pozlar)}")
    sinematik = mod in ("video", "karma")
    if sinematik:
        istek += ("\nHer sahneye video_istemi alanı ekle. İngilizce, kısa ve görsel bir çekim tarifi yaz. "
                  "Konu, ortam ve kompozisyonu tarif et. Üzerinde yazı veya maskot isteme.")
    saglayici_fn = _gemini if saglayici == "Gemini" else _claude
    sema_ = sema(pozlar, sinematik)
    taslak = duzelt(saglayici_fn(istek, sema_, api_anahtari), list(pozlar))

    def tahmin(veri):
        sahneler = veri["sahneler"]
        kelimeler = sum(len(s["metin"].split()) for s in sahneler)
        return kelimeler / 2.3 + len(sahneler) * 0.35 + 0.8

    ilk_sure = tahmin(taslak)
    isaretler = _yazim_isaretleri(taslak)
    noktalama = _noktalama_sorunlari(taslak)
    sure_sapti = hedef_sure_sn is not None and abs(ilk_sure - hedef_sure_sn) > max(5, hedef_sure_sn * 0.15)
    if not sure_sapti and not isaretler and not noktalama:
        return taslak
    duzeltme = "\nAşağıdaki taslağı gözden geçir ve düzeltilmiş JSON'u döndür."
    if sure_sapti:
        duzeltme += (f" Tahmini süre {ilk_sure:.0f} saniye, hedef {hedef_sure_sn} saniye. "
                     "Gerekirse sahne ekle veya çıkar ve anlatım uzunluğunu ayarla.")
    if isaretler:
        duzeltme += (" Türkçe karakterleri ve yazımı özellikle kontrol et. Şüpheli kelimeler: "
                     + ", ".join(sorted(isaretler)) + ". Özel adları ve doğru yazılan terimleri koru.")
    if noktalama:
        duzeltme += (" Anlatım metninin noktalamasını düzelt. Özellikle şu sahneleri incele: "
                     + ", ".join(map(str, noktalama))
                     + ". Eksik virgülleri, cümle sonlarını ve soru işaretlerini tamamla. "
                       "Süreyi düzeltmen gerekmiyorsa sahne sayısını, anlamı, pozları ve kartları koru.")
    duzeltme += "\n" + json.dumps(taslak, ensure_ascii=False)
    try:
        ikinci = duzelt(saglayici_fn(istek + duzeltme, sema_, api_anahtari), list(pozlar))
    except (RuntimeError, ValueError, TypeError, KeyError, IndexError, StopIteration):
        return _anlatim_noktala(taslak)
    secilen = min((ikinci, taslak), key=lambda veri: (
        len(_yazim_isaretleri(veri)) + len(_noktalama_sorunlari(veri)),
        abs(tahmin(veri) - hedef_sure_sn) if hedef_sure_sn is not None else 0,
    ))
    return _anlatim_noktala(secilen)


if __name__ == "__main__":
    # kendi kendine kontrol: geçersiz poz/kart düzeltilir, boş sahne atılır
    d = duzelt({"baslik": "x", "sahneler": [{"metin": " a  b ", "poz": "yok", "kart_turu": "uydurma"},
                                            {"metin": "", "poz": "selam"}]}, ["selam", "anlatiyor"])
    assert d["sahneler"] == [{"metin": "a b", "poz": "anlatiyor", "kart_turu": "baslik", "kart_icerigi": ""}], d
    assert sema(["selam"])["properties"]["sahneler"]["items"]["properties"]["poz"]["enum"] == ["selam"]
    print("tamam")
