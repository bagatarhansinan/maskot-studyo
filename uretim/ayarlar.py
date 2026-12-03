"""Stüdyo ayarları ve .env API anahtarı yönetimi.

Kurallar:
- API anahtarları proje kökündeki `.env` dosyasında saklanır, asla ham haliyle API yanıtında dönmez.
- Yazma işlemleri atomiktir (.tmp -> os.replace) ve mevcut bilinmeyen .env satırlarını korur.
"""
import json
import os
import re
import threading

from uretim.ortak import KOK

ENV_YOL = os.path.join(KOK, ".env")
AYAR_YOL = os.path.join(KOK, "cikti", ".studyo_ayarlar.json")
_KILIT = threading.Lock()

# Gizli anahtarlar (.env içinde tutulur, dışarıya maskeli döner)
GIZLI_ANAHTARLAR = (
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "DEEPSEEK_API_KEY",
    "NVIDIA_API_KEY",
    "CUSTOM_LLM_API_KEY",
    "FAL_KEY",
    "VEO_API_KEY",
    "HF_TOKEN",
)



def guvenli_ortam(birak=(), **ek):
    """Alt süreç ortamı: gizli anahtarlar çıkarılır (çocuk süreç gerekirse .env'den kendisi okur)."""
    # shortcut: yalnız ortam değişkeninde (.env'de değil) tutulan bulut anahtarı çocuk süreçte görünmez; gerekirse birak'a ekle
    env = {k: v for k, v in os.environ.items() if k not in GIZLI_ANAHTARLAR or k in birak}
    env.update(ek)
    return env


# Gizli olmayan uç nokta / model ayarları (.env içinde tutulur, maskesiz okunabilir)
ACIK_ENV_ANAHTARLARI = (
    "OLLAMA_BASE_URL",
    "LMSTUDIO_BASE_URL",
    "CUSTOM_LLM_BASE_URL",
    "HF_HOME",
)

VARSAYILAN_STUDYO_AYAR = {
    "marka_yazi": "",
    "en_boy": "9:16",
    "altyazi_stil": "kutu",
    "guncelleme_repo": "",
    "ses_motoru": "",        # "" / "voxcpm" = yerel VoxCPM2, "gemini" = Gemini TTS (bulut)
    "yedek_saglayici": "",   # birincil yapay zekâ çökerse denenecek sağlayıcı ("" = doğrudan şablon)
    "butce_ust_usd": "",     # tek üretimin tahmini bulut maliyet üst sınırı ("" = sınır yok)
    "bulut_kapali": "",      # "1" = hiçbir bulut video/ses isteği gönderilmez
}

_GECERLI_ANAHTAR_RE = re.compile(r"^[A-Z0-9_]{2,64}$")


def maskele(deger: str | None) -> str:
    """Gizli anahtarı güvenli önizlemeye çevir (asla tam değeri döndürme)."""
    s = (deger or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}…{s[-4:]}"


def env_harita_oku(env_yol: str = ENV_YOL) -> dict[str, str]:
    """Proje .env dosyasını sözlük olarak okur (ortam değişkenlerini değiştirmez)."""
    sonuc: dict[str, str] = {}
    if not os.path.isfile(env_yol):
        return sonuc
    try:
        with open(env_yol, encoding="utf-8") as f:
            for satir in f:
                temiz = satir.strip()
                if not temiz or temiz.startswith("#") or "=" not in temiz:
                    continue
                k, _, v = temiz.partition("=")
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k:
                    sonuc[k] = v
    except OSError:
        pass
    return sonuc


def anahtar_oku(ad: str, env_yol: str = ENV_YOL) -> str | None:
    """Önce .env, yoksa os.environ üzerinden bir anahtarın değerini döndürür."""
    harita = env_harita_oku(env_yol)
    if harita.get(ad):
        return harita[ad]
    val = os.environ.get(ad)
    return val.strip() if val else None


def env_guncelle(degisiklikler: dict[str, str | None], env_yol: str = ENV_YOL) -> None:
    """Verilen anahtarları .env dosyasında atomik olarak günceller; None/boş değer anahtarı siler.

    Yalnız bilinen GIZLI_ANAHTARLAR ve ACIK_ENV_ANAHTARLARI değiştirilir; diğer satırlar ve yorumlar korunur.
    """
    izinli = set(GIZLI_ANAHTARLAR) | set(ACIK_ENV_ANAHTARLARI)
    temiz_deg: dict[str, str | None] = {}
    for k, v in (degisiklikler or {}).items():
        if k not in izinli or not _GECERLI_ANAHTAR_RE.match(k):
            continue
        if v is None:
            temiz_deg[k] = None
        else:
            s = str(v).strip().replace("\r", "").replace("\n", "")
            temiz_deg[k] = s if s else None

    if not temiz_deg:
        return

    with _KILIT:
        satirlar: list[str] = []
        if os.path.isfile(env_yol):
            try:
                with open(env_yol, encoding="utf-8") as f:
                    satirlar = f.read().splitlines()
            except OSError:
                satirlar = []

        gorulen: set[str] = set()
        yeni_satirlar: list[str] = []
        for satir in satirlar:
            s = satir.strip()
            if not s or s.startswith("#") or "=" not in s:
                yeni_satirlar.append(satir)
                continue
            k, _, _ = s.partition("=")
            k = k.strip()
            if k in temiz_deg:
                gorulen.add(k)
                yeni_val = temiz_deg[k]
                if yeni_val is not None:
                    yeni_satirlar.append(f"{k}={yeni_val}")
                # None ise satırı düşür (sil)
            else:
                yeni_satirlar.append(satir)

        for k, v in temiz_deg.items():
            if k not in gorulen and v is not None:
                yeni_satirlar.append(f"{k}={v}")

        os.makedirs(os.path.dirname(os.path.abspath(env_yol)), exist_ok=True)
        gecici = env_yol + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            f.write("\n".join(yeni_satirlar).rstrip() + ("\n" if yeni_satirlar else ""))
        os.replace(gecici, env_yol)

        # Çalışan sürecin os.environ'unu da senkronize et
        for k, v in temiz_deg.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def studyo_ayar_oku(ayar_yol: str = AYAR_YOL) -> dict:
    """Gizli olmayan stüdyo tercihlerini okur."""
    sonuc = dict(VARSAYILAN_STUDYO_AYAR)
    if os.path.isfile(ayar_yol):
        try:
            with open(ayar_yol, encoding="utf-8") as f:
                veri = json.load(f)
            if isinstance(veri, dict):
                for k in VARSAYILAN_STUDYO_AYAR:
                    if k in veri and isinstance(veri[k], str):
                        sonuc[k] = veri[k].strip()[:160]
        except (OSError, ValueError):
            pass
    return sonuc


def studyo_ayar_kaydet(degisiklikler: dict, ayar_yol: str = AYAR_YOL) -> dict:
    """Gizli olmayan stüdyo tercihlerini atomik olarak kaydeder."""
    with _KILIT:
        mevcut = studyo_ayar_oku(ayar_yol)
        for k in VARSAYILAN_STUDYO_AYAR:
            if k in degisiklikler and degisiklikler[k] is not None:
                mevcut[k] = str(degisiklikler[k]).strip()[:160]
        os.makedirs(os.path.dirname(os.path.abspath(ayar_yol)), exist_ok=True)
        gecici = ayar_yol + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(mevcut, f, ensure_ascii=False, indent=2)
        os.replace(gecici, ayar_yol)
        return mevcut


def guvenli_ayar_ozeti(env_yol: str = ENV_YOL, ayar_yol: str = AYAR_YOL) -> dict:
    """Frontend'e güvenle gönderilebilecek maskeli ayar özeti (ham sır asla dönmez)."""
    anahtarlar = {}
    for k in GIZLI_ANAHTARLAR:
        val = anahtar_oku(k, env_yol)
        anahtarlar[k] = {
            "tanimli": bool(val),
            "onizleme": maskele(val) if val else "",
        }
    acik = {}
    for k in ACIK_ENV_ANAHTARLARI:
        acik[k] = anahtar_oku(k, env_yol) or ""
    return {
        "anahtarlar": anahtarlar,
        "uc_noktalar": acik,
        "studyo": studyo_ayar_oku(ayar_yol),
    }
