"""Maskot Stüdyo çekirdek yardımcıları (Gradio bağımlılığı olmadan GPU kilidi, maskot, ses ve müzik)."""
import json
import os
import threading
import time
from tempfile import TemporaryDirectory

from uretim.anlatim import ORNEKLER
from uretim.hat import IptalEdildi, alt_surec_calistir
from uretim.ortak import (
    ACE_PY,
    CIKTI,
    KOK,
    TTS_PY,
    ace_ortami_hazir,
    ffmpeg_yolu,
    parca_durumlari,
    sesleri_oku,
    slugify,
    sonuc_oku,
)
from uretim.pozlar import eksik_pozlar

URETIM_DIR = os.path.join(KOK, "uretim")


def durum_metni():
    """Kurulu modellerin okunabilir özetini döndürür."""
    return "\n".join(f"{'✓' if p['hazir'] else '✗'} {p['ad']}: {p['detay']}" for p in parca_durumlari())

SESLER = sesleri_oku()
ANLATIM_ORNEK = os.path.join(KOK, "animasyon", "test_senaryo.json")
OZEL_SESLER = os.path.join(KOK, "tts", "sesler_ozel")
ORNEK_SES_METNI = (
    "Binlerce arı, tek bir lider olmadan yeni evini seçiyor. Kaşif arılar iki kilometreye kadar "
    "uçup dönüyor. Peki sence bu gerçek bir demokrasi mi?"
)
MASKOT_STILI = (
    "{tarif}. Cute mascot character, full body centered, clean 2D cartoon illustration, "
    "thick soft outlines, flat cel shading, plain solid warm cream background, no text"
)
_GPU_KILIDI = threading.Lock()
_IPTAL = threading.Event()


def _gpu_kilidi_al():
    if not _GPU_KILIDI.acquire(blocking=False):
        raise RuntimeError("Başka bir GPU üretimi sürüyor. Bitmesini bekle veya İptal Et'e bas.")
    _IPTAL.clear()


def _iptal_et():
    _IPTAL.set()
    return "İptal isteği gönderildi; etkin alt süreç durduruluyor..."


def ses_olustur(ad, stil, ornek_metin, kayit):
    """Tarifle yeni ses tasarlar (VoxCPM) ya da kullanıcının kendi kaydını klon sesi olarak ekler."""
    ad = (ad or "").strip() or " ".join((stil or "").split()[:4]).strip(" ,") or "Kendi sesim"
    if not kayit and not (stil or "").strip():
        raise ValueError("Bir ses tarifi yaz ya da kendi ses kaydını yükle.")
    os.makedirs(OZEL_SESLER, exist_ok=True)
    dosya = slugify(ad) + ".wav"
    hedef = os.path.join(OZEL_SESLER, dosya)
    ornek = (ornek_metin or "").strip() or ORNEK_SES_METNI
    _gpu_kilidi_al()
    try:
        if kayit:
            alt_surec_calistir(
                [ffmpeg_yolu(), "-y", "-loglevel", "error", "-i", kayit, "-t", "20", "-ac", "1", "-ar", "24000", hedef],
                iptal=_IPTAL,
            )
        else:
            alt_surec_calistir(
                [TTS_PY, os.path.join(URETIM_DIR, "ses.py"), "--metin", ornek, "--stil", stil.strip() + ", Türkçe", "--cikti", hedef],
                iptal=_IPTAL,
            )
    finally:
        _GPU_KILIDI.release()
    liste_yolu = os.path.join(OZEL_SESLER, "sesler.json")
    if os.path.isfile(liste_yolu):
        with open(liste_yolu, encoding="utf-8") as f:
            liste = json.load(f)
    else:
        liste = []
    yeni = {"dosya": dosya, "aciklama": ad, "stil": "kendi kaydı" if kayit else stil.strip()}
    if not kayit:
        yeni["metin"] = ornek
    liste = [k for k in liste if k["dosya"] != dosya] + [yeni]
    with open(liste_yolu, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=2)
    SESLER.clear()
    SESLER.update(sesleri_oku())
    return hedef, f"Ses eklendi: {ad} (Özel)."


def tekil_muzik(tarif, sure, adim):
    """Tekil ACE-Step 1.5 sözsüz fon müziği üretimi."""
    if not (tarif or "").strip():
        raise ValueError("Müzik tarifi boş.")
    if not ace_ortami_hazir():
        raise RuntimeError("ACE-Step ortamı henüz hazır değil (music_gen/ACE-Step-1.5/.venv).")
    _gpu_kilidi_al()
    try:
        hedef = os.path.join(CIKTI, "tekil", time.strftime("muzik_%Y%m%d_%H%M%S.wav"))
        os.makedirs(os.path.dirname(hedef), exist_ok=True)
        cikti = alt_surec_calistir(
            [ACE_PY, os.path.join(URETIM_DIR, "muzik.py"), "--tarif", tarif.strip(), "--sure", str(float(sure)),
             "--cikti", hedef, "--adim", str(int(adim))],
            iptal=_IPTAL,
        )
        bilgi = sonuc_oku(cikti) or {}
        return hedef, f"{bilgi.get('sure_sn', sure)} sn müzik, {bilgi.get('uretim_sn', '?')} sn'de üretildi."
    finally:
        _GPU_KILIDI.release()


def maskot_klasorleri():
    """'maskot' (ilk maskot) + maskot/<ad>/maskot.png olan her klasör."""
    kok = os.path.join(KOK, "maskot")
    if not os.path.isdir(kok):
        return []
    liste = ["maskot"] if os.path.isfile(os.path.join(kok, "maskot.png")) else []
    return liste + sorted(
        f"maskot/{d}"
        for d in os.listdir(kok)
        if os.path.isfile(os.path.join(kok, d, "maskot.png"))
        and os.path.isfile(os.path.join(kok, d, "anlatiyor.png"))
    )


def maskot_kayitlari() -> dict[str, tuple[str, ...]]:
    """Referansı bulunan maskotların anahtarlarını ve eksik standart pozlarını döndürür."""
    kok = os.path.realpath(os.path.join(KOK, "maskot"))
    if not os.path.isdir(kok):
        return {}
    kayitlar = {}
    for ad in ("", *sorted(os.listdir(kok))):
        klasor = os.path.join(kok, ad) if ad else kok
        ref = os.path.join(klasor, "maskot.png")
        if os.path.realpath(ref) == ref and os.path.isfile(ref):
            kayitlar[f"maskot/{ad}" if ad else "maskot"] = eksik_pozlar(klasor)
    return kayitlar


def maskot_pozlari(klasor):
    d = os.path.join(KOK, klasor)
    return sorted(
        f[:-4]
        for f in os.listdir(d)
        if f.endswith(".png") and not f.startswith(("taslak", "maskot", "pozlar"))
    )


def muzik_ornegi(ad):
    yol = os.path.join(ORNEKLER, f"muzik_{slugify(ad)}.wav")
    return yol if os.path.isfile(yol) else None


def tema_ornegi(tema):
    yol = os.path.join(ORNEKLER, f"tema_{tema}.jpg")
    return yol if os.path.isfile(yol) else None


def maskot_uret(ad, tarif, *, mevcut=None, log_cb=None, iptal=None) -> str:
    """GPU kilidi çağırana aittir. Yeni maskot üretir veya mevcut anahtarın pozlarını tamamlar."""
    if iptal is not None and iptal.is_set():
        raise IptalEdildi("Üretim kullanıcı tarafından iptal edildi.")
    kok = os.path.realpath(os.path.join(KOK, "maskot"))
    if mevcut is not None:
        if mevcut not in maskot_kayitlari():
            raise ValueError("Referans görseli bulunan bir maskot seçin.")
        secili = mevcut
        klasor = os.path.join(kok, mevcut.split("/", 1)[1]) if "/" in mevcut else kok
    else:
        if not (ad or "").strip() or not (tarif or "").strip():
            raise ValueError("Maskot adı ve tarifi gerekli.")
        govde = slugify(ad)
        if govde in {"con", "prn", "aux", "nul"} or (len(govde) == 4 and govde[:3] in {"com", "lpt"} and govde[3] in "123456789"):
            govde = f"maskot_{govde}"
        os.makedirs(kok, exist_ok=True)
        sira = 1
        while True:
            slug = govde if sira == 1 else f"{govde}_{sira}"
            klasor = os.path.join(kok, slug)
            try:
                os.mkdir(klasor)
                break
            except FileExistsError:
                sira += 1
        secili = f"maskot/{slug}"
        if log_cb:
            log_cb("Maskotun referans çizimi hazırlanıyor…")
        try:
            with TemporaryDirectory(prefix=".referans-", dir=klasor) as gecici:
                taslak = os.path.join(gecici, "maskot.png")
                alt_surec_calistir(
                    [TTS_PY, os.path.join(URETIM_DIR, "gorsel.py"),
                     "--istem", MASKOT_STILI.format(tarif=tarif.strip()),
                     "--cikti", taslak, "--genislik", "1024", "--yukseklik", "1024"],
                    log_cb=log_cb, iptal=iptal,
                )
                os.replace(taslak, os.path.join(klasor, "maskot.png"))
        finally:
            if not os.path.isfile(os.path.join(klasor, "maskot.png")) and not os.listdir(klasor):
                os.rmdir(klasor)

    if iptal is not None and iptal.is_set():
        raise IptalEdildi("Üretim kullanıcı tarafından iptal edildi.")
    eksikler = eksik_pozlar(klasor)
    if eksikler:
        if log_cb:
            log_cb(f"Poz üretimi başladı. {len(eksikler)} eksik poz hazırlanacak.")
        ref = os.path.join(klasor, "maskot.png")
        alt_surec_calistir([TTS_PY, os.path.join(URETIM_DIR, "pozlar.py"), ref, klasor], log_cb=log_cb, iptal=iptal)
        if eksik_pozlar(klasor):
            raise RuntimeError(f"Maskotun pozları tamamlanamadı: {secili}")
    return secili
