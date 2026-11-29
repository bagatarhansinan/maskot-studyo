"""Stüdyo kontrol paneli: http://127.0.0.1:7860

Tüm yapay zeka modelleri izole alt süreçlerde çalışır:
- Panel anında açılır (başlangıçta model yüklemesi beklenmez).
- Her aşama bitince GPU VRAM ve RAM tamamen boşalır.
- Aynı anda yalnız bir GPU işi çalışır; uzun işlemler İptal Et ile durdurulabilir.
"""
import json
import os
import queue
import shutil
import threading
import time
from tempfile import TemporaryDirectory

import gradio as gr
import psutil
import torch

from uretim.hat import (
    IptalEdildi,
    ORNEK_PROJELER,
    ProjeAyari,
    URETIM_DIR,
    alt_surec_calistir,
    projeleri_listele,
    sahneleri_ayristir,
    uretim_calistir,
)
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
from uretim.qa import kalite_kontrol, rapor_markdown
from uretim.anlatim import ALTYAZI_KONUM, KART_ALANLARI, MUZIK_TARZLARI, ORNEKLER, TEMALAR, kart_coz
from uretim.anlatim import onizleme as anlatim_onizleme

SESLER = sesleri_oku()
ANLATIM_ORNEK = os.path.join(KOK, "animasyon", "test_senaryo.json")
TABLO_BASLIK = ["Anlatım metni", "Maskot pozu", "Kart türü", "Kart içeriği (alanları | ile ayır)"]
OZEL_SESLER = os.path.join(KOK, "tts", "sesler_ozel")
ORNEK_SES_METNI = ("Binlerce arı, tek bir lider olmadan yeni evini seçiyor. Kaşif arılar iki kilometreye kadar "
                   "uçup dönüyor. Peki sence bu gerçek bir demokrasi mi?")
MASKOT_STILI = ("{tarif}. Cute mascot character, full body centered, clean 2D cartoon illustration, "
                "thick soft outlines, flat cel shading, plain solid warm cream background, no text")
_GPU_KILIDI = threading.Lock()
_IPTAL = threading.Event()


def _gpu_kilidi_al():
    if not _GPU_KILIDI.acquire(blocking=False):
        raise gr.Error("Başka bir GPU üretimi sürüyor. Bitmesini bekle veya İptal Et'e bas.")
    _IPTAL.clear()


def _iptal_et():
    _IPTAL.set()
    return "İptal isteği gönderildi; etkin alt süreç durduruluyor..."


def durum_metni():
    """Sistem durumu Markdown tablosunu üretir."""
    satir = ["| Parça | Görev | Durum |", "|---|---|---|"]
    for p in parca_durumlari():
        simge = "✅" if p["hazir"] else "⏳"
        satir.append(f"| {p['ad']} | {p['is']} | {simge} {p['detay']} |")

    ram = psutil.virtual_memory()
    disk = psutil.disk_usage(KOK)
    gpu = "CUDA yok"
    if torch.cuda.is_available():
        bos, top = torch.cuda.mem_get_info()
        gpu = f"{torch.cuda.get_device_name(0)} — {(top - bos) / 2**30:.1f} / {top / 2**30:.1f} GB VRAM dolu"

    etkin = "🔴 Üretim sürüyor" if _GPU_KILIDI.locked() else "🟢 Boşta"
    return "\n".join(satir) + (
        f"\n\n**Durum:** {etkin}  \n"
        f"**Ekran kartı:** {gpu}  \n"
        f"**RAM:** {ram.used / 2**30:.1f} / {ram.total / 2**30:.1f} GB  \n"
        f"**Disk boş:** {disk.free / 2**30:.0f} GB  \n"
        f"**Çıktı klasörü:** `{CIKTI}`"
    )


def ornek_doldur(ad):
    """Seçilen hazır örnek projenin alanlarını döndürür."""
    o = ORNEK_PROJELER.get(ad)
    if not o:
        return "", "", "", "", ""
    return o["proje_adi"], o["metin"], o["sahneler"], o["hareket_istemi"], o["muzik_tarifi"]


def _dosya_yollari(dosyalar):
    if not dosyalar:
        return []
    if isinstance(dosyalar, str):
        return [dosyalar]
    sonuc = []
    for d in dosyalar:
        if isinstance(d, str):
            sonuc.append(d)
        elif hasattr(d, "name"):
            sonuc.append(d.name)
    return [y for y in sonuc if y and os.path.isfile(y)]


def tam_uretim_akisi(
    proje_adi, metin, ses_etiket, hazir_ses, sahne_metni, hazir_sahneler,
    hareket_modu, hareket_istemi, hareket_kare, hareket_adim,
    muzik_acik, muzik_tarifi, muzik_ses, hazir_muzik,
    altyazi_acik, altyazi_kelime, nvenc, devam_et, mevcut_klasor,
):
    """Tam üretim hattını arka iş parçacığında yürütüp canlı günlük ve çıktıları akıtır."""
    _gpu_kilidi_al()
    kuyruk = queue.Queue()
    sonuc_kutu = {}

    ses_yolu = SESLER.get(ses_etiket)
    ayar = ProjeAyari(
        proje_adi=(proje_adi or "").strip() or "yeni_video",
        metin=(metin or "").strip(),
        ses_yolu=ses_yolu,
        hazir_ses=hazir_ses or None,
        sahne_istemleri=sahneleri_ayristir(sahne_metni),
        hazir_sahneler=_dosya_yollari(hazir_sahneler),
        hareket_modu=hareket_modu,
        hareket_istemi=(hareket_istemi or "").strip(),
        hareket_kare=int(hareket_kare),
        hareket_adim=int(hareket_adim),
        muzik_acik=bool(muzik_acik),
        muzik_tarifi=(muzik_tarifi or "").strip(),
        hazir_muzik=hazir_muzik or None,
        muzik_ses=float(muzik_ses),
        altyazi_acik=bool(altyazi_acik),
        altyazi_kelime=int(altyazi_kelime),
        nvenc=bool(nvenc),
        devam_et=bool(devam_et),
        cikti_klasor=(mevcut_klasor or "").strip() or None,
    )

    def _is():
        try:
            manifest = uretim_calistir(
                ayar,
                log_cb=lambda s: kuyruk.put(("log", s)),
                ilerleme_cb=lambda o, a: kuyruk.put(("durum", f"⏳ %{int(o * 100)} — {a}")),
                iptal=_IPTAL,
            )
            sonuc_kutu["manifest"] = manifest
        except IptalEdildi as err:
            sonuc_kutu["iptal"] = str(err)
        except Exception as err:
            sonuc_kutu["hata"] = str(err)
        finally:
            kuyruk.put(("bitti", None))

    t = threading.Thread(target=_is, daemon=True)
    t.start()

    loglar = []
    durum = "⏳ Üretim başlatılıyor..."
    bitti = False
    try:
        while not bitti:
            try:
                tur, veri = kuyruk.get(timeout=0.35)
                if tur == "log":
                    loglar.append(veri)
                elif tur == "durum":
                    durum = veri
                elif tur == "bitti":
                    bitti = True
                while not bitti:
                    tur2, veri2 = kuyruk.get_nowait()
                    if tur2 == "log":
                        loglar.append(veri2)
                    elif tur2 == "durum":
                        durum = veri2
                    elif tur2 == "bitti":
                        bitti = True
            except queue.Empty:
                pass
            if not bitti:
                yield (None, durum, "\n".join(loglar[-120:]), None, None, None, "")

        t.join(timeout=5)
        log_metin = "\n".join(loglar[-200:])
        if "iptal" in sonuc_kutu:
            yield (None, f"⏹ {sonuc_kutu['iptal']}", log_metin, None, None, None, "")
        elif "hata" in sonuc_kutu:
            yield (None, f"❌ Hata: {sonuc_kutu['hata']}", log_metin, None, None, None, "")
        else:
            m = sonuc_kutu["manifest"]
            d = m["dosyalar"]
            ozet = (
                f"{m['qa_md']}\n\n**Toplam süre:** {m['toplam_sn']} sn  \n"
                f"**Proje klasörü:** `{m['proje_klasor']}`"
            )
            yield (
                d.get("video"),
                ozet,
                log_metin,
                d.get("kapak"),
                d.get("anlatim"),
                d.get("muzik"),
                m.get("altyazi_metni", ""),
            )
    finally:
        _GPU_KILIDI.release()


def tekil_seslendir(metin, ses_etiket, deneme):
    """Tekil VoxCPM2 seslendirme (izole alt süreç)."""
    if not (metin or "").strip():
        raise gr.Error("Metin boş.")
    if ses_etiket not in SESLER:
        raise gr.Error("Bir anlatıcı sesi seç.")
    _gpu_kilidi_al()
    try:
        os.makedirs(CIKTI, exist_ok=True)
        hedef = os.path.join(CIKTI, time.strftime("ses_%Y%m%d_%H%M%S.wav"))
        metin_tmp = hedef + ".txt"
        with open(metin_tmp, "w", encoding="utf-8") as f:
            f.write(metin.strip())
        try:
            cikti = alt_surec_calistir(
                [TTS_PY, os.path.join(URETIM_DIR, "ses.py"),
                 "--metin-dosya", metin_tmp, "--ses", SESLER[ses_etiket],
                 "--cikti", hedef, "--deneme", str(int(deneme))],
                iptal=_IPTAL,
            )
        finally:
            if os.path.exists(metin_tmp):
                os.remove(metin_tmp)
        bilgi = sonuc_oku(cikti) or {}
        durum = "temiz" if bilgi.get("temiz", True) else "⚠️ cızırtılı olabilir, tekrar dene"
        return hedef, (
            f"**{bilgi.get('sure_sn', '?')} sn** ses, {bilgi.get('uretim_sn', '?')} sn'de üretildi "
            f"({bilgi.get('deneme', '?')}. deneme, **{bilgi.get('temizlik_db', '?')} dB** — {durum}).  \n"
            f"Dosya: `{hedef}`"
        )
    finally:
        _GPU_KILIDI.release()


def ses_olustur(ad, stil, ornek_metin, kayit):
    """Tarifle yeni ses tasarlar (VoxCPM) ya da kullanıcının kendi kaydını klon sesi olarak ekler."""
    ad = (ad or "").strip() or " ".join((stil or "").split()[:4]).strip(" ,") or "Kendi sesim"
    if not kayit and not (stil or "").strip():
        raise gr.Error("Bir ses tarifi yaz ya da kendi ses kaydını yükle.")
    os.makedirs(OZEL_SESLER, exist_ok=True)
    dosya = slugify(ad) + ".wav"
    hedef = os.path.join(OZEL_SESLER, dosya)
    ornek = (ornek_metin or "").strip() or ORNEK_SES_METNI
    _gpu_kilidi_al()
    try:
        if kayit:  # kendi kaydı doğrudan klon referansı olur; 20 sn yeter, mono 24 kHz
            alt_surec_calistir([ffmpeg_yolu(), "-y", "-loglevel", "error", "-i", kayit, "-t", "20",
                                "-ac", "1", "-ar", "24000", hedef], iptal=_IPTAL)
        else:
            alt_surec_calistir([TTS_PY, os.path.join(URETIM_DIR, "ses.py"), "--metin",
                                ornek, "--stil", stil.strip() + ", Türkçe",
                                "--cikti", hedef], iptal=_IPTAL)
    finally:
        _GPU_KILIDI.release()
    liste_yolu = os.path.join(OZEL_SESLER, "sesler.json")
    liste = json.load(open(liste_yolu, encoding="utf-8")) if os.path.isfile(liste_yolu) else []
    yeni = {"dosya": dosya, "aciklama": ad, "stil": "kendi kaydı" if kayit else stil.strip()}
    if not kayit:  # söylenen metin bilinirse klon çok daha tutarlı (ses.py devam modu)
        yeni["metin"] = ornek
    liste = [k for k in liste if k["dosya"] != dosya] + [yeni]
    with open(liste_yolu, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=2)
    SESLER.clear()
    SESLER.update(sesleri_oku())
    secim = gr.update(choices=list(SESLER), value=f"{ad} (Özel)")
    return hedef, f"Ses eklendi: **{ad} (Özel)**. Tüm ses listelerinde seçili.", secim, secim, secim


def ses_adini_degistir(wav, yeni_ad):
    """Sesin yanındaki sesler.json'daki adını (aciklama) değiştirir."""
    yol = os.path.join(os.path.dirname(wav), "sesler.json")
    with open(yol, encoding="utf-8") as f:
        liste = json.load(f)
    for k in liste:
        if k["dosya"] == os.path.basename(wav):
            k["aciklama"] = yeni_ad
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=2)


def sesleri_arsivle(yollar, kalsin, adlar=()):
    """Adı değişen sesleri yeniden adlandırır; işareti kaldırılanları tts/arsiv/<klasör>/ altına taşır.
    Sesler dosya yoluyla izlenir: ad değişince etiket değişir ama yol aynı kalır."""
    etiketi = {y: e for e, y in SESLER.items()}
    gidecek = [y for y, k in zip(yollar, kalsin) if not k and y in etiketi]
    if len(gidecek) >= len(SESLER):
        raise gr.Error("En az bir ses kalmalı.")
    degisen = 0
    for y, ad in zip(yollar, adlar):
        ad = (ad or "").strip()
        if y in etiketi and y not in gidecek and ad and ad != etiketi[y].rsplit(" (", 1)[0]:
            ses_adini_degistir(y, ad)
            degisen += 1
    for wav in gidecek:
        klasor = os.path.dirname(wav)
        arsiv = os.path.join(KOK, "tts", "arsiv", os.path.basename(klasor))
        os.makedirs(arsiv, exist_ok=True)
        shutil.move(wav, os.path.join(arsiv, os.path.basename(wav)))
        for kok, kosul in ((klasor, lambda k: k["dosya"] != os.path.basename(wav)), (arsiv, None)):
            yol = os.path.join(kok, "sesler.json")
            liste = json.load(open(yol, encoding="utf-8")) if os.path.isfile(yol) else []
            if kosul:  # kaynak listeden çıkar, kaydı arşiv listesine taşı
                kayit = [k for k in liste if not kosul(k)]
                liste = [k for k in liste if kosul(k)]
            else:
                liste += kayit
            with open(yol, "w", encoding="utf-8") as f:
                json.dump(liste, f, ensure_ascii=False, indent=2)
    SESLER.clear()
    SESLER.update(sesleri_oku())
    secim = gr.update(choices=list(SESLER), value=next(iter(SESLER)))
    gorunum = [gr.update(visible=y in SESLER.values()) for y in yollar]
    return (f"{len(gidecek)} ses arşive taşındı, {degisen} sesin adı değişti, {len(SESLER)} ses var.",
            secim, secim, secim, *gorunum)


def tekil_gorsel(istem, genislik, yukseklik, adim):
    """Tekil FLUX.2 klein 4B görsel üretimi."""
    if not (istem or "").strip():
        raise gr.Error("Görsel istemi boş.")
    _gpu_kilidi_al()
    try:
        hedef = os.path.join(CIKTI, "tekil", time.strftime("gorsel_%Y%m%d_%H%M%S.png"))
        cikti = alt_surec_calistir(
            [TTS_PY, os.path.join(URETIM_DIR, "gorsel.py"),
             "--istem", istem.strip(), "--cikti", hedef,
             "--genislik", str(int(genislik)), "--yukseklik", str(int(yukseklik)),
             "--adim", str(int(adim))],
            iptal=_IPTAL,
        )
        bilgi = sonuc_oku(cikti) or {}
        return hedef, (
            f"**{bilgi.get('genislik', genislik)}x{bilgi.get('yukseklik', yukseklik)}** görsel, "
            f"{bilgi.get('uretim_sn', '?')} sn'de üretildi.  \nDosya: `{hedef}`"
        )
    finally:
        _GPU_KILIDI.release()


def tekil_video(resim, istem, kare, adim):
    """Tekil Wan 2.2 TI2V-5B görselden video üretimi."""
    if not resim or not os.path.isfile(resim):
        raise gr.Error("Bir kaynak görsel yükle.")
    _gpu_kilidi_al()
    try:
        hedef = os.path.join(CIKTI, "tekil", time.strftime("klip_%Y%m%d_%H%M%S.mp4"))
        cikti = alt_surec_calistir(
            [TTS_PY, os.path.join(URETIM_DIR, "video.py"),
             "--resim", resim,
             "--istem", (istem or "").strip() or "gentle cinematic camera motion",
             "--cikti", hedef, "--kare", str(int(kare)), "--adim", str(int(adim))],
            iptal=_IPTAL,
        )
        bilgi = sonuc_oku(cikti) or {}
        return hedef, (
            f"**{bilgi.get('genislik', '?')}x{bilgi.get('yukseklik', '?')}**, "
            f"{bilgi.get('kare', kare)} kare ({bilgi.get('sure_sn', '?')} sn), "
            f"{bilgi.get('uretim_sn', '?')} sn'de üretildi.  \nDosya: `{hedef}`"
        )
    finally:
        _GPU_KILIDI.release()


def tekil_muzik(tarif, sure, adim):
    """Tekil ACE-Step 1.5 sözsüz fon müziği üretimi."""
    if not (tarif or "").strip():
        raise gr.Error("Müzik tarifi boş.")
    if not ace_ortami_hazir():
        raise gr.Error("ACE-Step ortamı henüz hazır değil (music_gen/ACE-Step-1.5/.venv).")
    _gpu_kilidi_al()
    try:
        hedef = os.path.join(CIKTI, "tekil", time.strftime("muzik_%Y%m%d_%H%M%S.wav"))
        cikti = alt_surec_calistir(
            [ACE_PY, os.path.join(URETIM_DIR, "muzik.py"),
             "--tarif", tarif.strip(), "--sure", str(float(sure)),
             "--cikti", hedef, "--adim", str(int(adim))],
            iptal=_IPTAL,
        )
        bilgi = sonuc_oku(cikti) or {}
        return hedef, (
            f"**{bilgi.get('sure_sn', sure)} sn** müzik, "
            f"{bilgi.get('uretim_sn', '?')} sn'de üretildi.  \nDosya: `{hedef}`"
        )
    finally:
        _GPU_KILIDI.release()


def tekil_montaj(anlatim, muzik, sahneler, muzik_ses, altyazi_acik, kelime, nvenc):
    """Hazır ses, sahne ve müzik dosyalarından dikey Reels videosu birleştirir."""
    sahne_yollari = _dosya_yollari(sahneler)
    if not anlatim or not os.path.isfile(anlatim):
        raise gr.Error("Anlatım ses dosyası (.wav) gerekli.")
    if not sahne_yollari:
        raise gr.Error("En az bir sahne görseli veya videosu yükle.")
    _gpu_kilidi_al()
    try:
        hedef_klasor = os.path.join(CIKTI, "tekil", time.strftime("montaj_%Y%m%d_%H%M%S"))
        os.makedirs(hedef_klasor, exist_ok=True)
        hedef = os.path.join(hedef_klasor, "video.mp4")
        ass_yol = os.path.join(hedef_klasor, "altyazi.ass")
        txt_yol = os.path.join(hedef_klasor, "altyazi.txt")
        cmd = [
            TTS_PY, os.path.join(URETIM_DIR, "montaj.py"),
            "--cikti", hedef, "--anlatim", anlatim,
            "--sahneler", *sahne_yollari,
            "--muzik-ses", str(float(muzik_ses)),
            "--kelime", str(int(kelime)),
        ]
        if muzik and os.path.isfile(muzik):
            cmd += ["--muzik", muzik]
        if not altyazi_acik:
            cmd.append("--altyazi-yok")
        else:
            cmd += ["--ass-cikti", ass_yol, "--metin-cikti", txt_yol]
        if nvenc:
            cmd.append("--nvenc")
        alt_surec_calistir(cmd, iptal=_IPTAL)
        transkript = open(txt_yol, encoding="utf-8").read().strip() if os.path.isfile(txt_yol) else None
        qa = kalite_kontrol(hedef, anlatim, transkript=transkript)
        return hedef, rapor_markdown(qa) + f"\n\nDosya: `{hedef}`"
    finally:
        _GPU_KILIDI.release()


def maskot_klasorleri():
    """'maskot' (ilk maskot) + maskot/<ad>/maskot.png olan her klasör."""
    kok = os.path.join(KOK, "maskot")
    return ["maskot"] + sorted(f"maskot/{d}" for d in os.listdir(kok)  # pozları çizilmemiş maskot listelenmez
                               if os.path.isfile(os.path.join(kok, d, "maskot.png"))
                               and os.path.isfile(os.path.join(kok, d, "anlatiyor.png")))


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
    return sorted(f[:-4] for f in os.listdir(d)
                  if f.endswith(".png") and not f.startswith(("taslak", "maskot", "pozlar")))


def anlatim_ornek_tablo():
    """Örnek senaryoyu panel tablosuna çevirir (kart alanları | ile birleşir)."""
    with open(ANLATIM_ORNEK, encoding="utf-8") as f:
        s = json.load(f)
    satirlar = []
    for x in s["sahneler"]:
        k = x["kart"]
        parcalar = []
        for alan in KART_ALANLARI[k["tur"]]:
            v = k.get(alan.lstrip("*"), "")
            parcalar += v if isinstance(v, list) else [v]
        satirlar.append([x["metin"], x["poz"], k["tur"], " | ".join(parcalar).rstrip(" |")])
    return satirlar, s.get("muzik_tarifi", "")


def maskot_galerisi():
    return [(os.path.join(KOK, k, "maskot.png"), k.split("/")[-1]) for k in maskot_klasorleri()]


def maskot_bilgisi(klasor):
    return f"**Seçili maskot:** `{klasor.split('/')[-1]}` · pozlar: {', '.join(maskot_pozlari(klasor))}"


def maskot_sec(evt: gr.SelectData):
    k = maskot_klasorleri()[evt.index]
    return k, maskot_bilgisi(k)


def muzik_ornegi(ad):
    """Hazır müzik tarzının örnek dosyası (animasyon/ornekler); henüz üretilmediyse None."""
    yol = os.path.join(ORNEKLER, f"muzik_{slugify(ad)}.wav")
    return yol if os.path.isfile(yol) else None


def muzik_secildi(secim):
    if secim in MUZIK_TARZLARI:
        ornek = muzik_ornegi(secim)
        return (ornek, gr.update(visible=False),
                "" if ornek else "Örnek henüz hazır değil; video üretilirken bu tarzda müzik yapılır.")
    if secim == "Kendi tarifim":
        return None, gr.update(visible=True), "Tarifi yaz ve **Müziği üret ve dinle**'ye bas ya da dosya yükle."
    return None, gr.update(visible=False), "Video müziksiz olacak."


def tema_ornegi(tema):
    yol = os.path.join(ORNEKLER, f"tema_{tema}.jpg")
    return yol if os.path.isfile(yol) else None


def _senaryo_kur(tablo, maskot, tema, altyazi_konum, altyazi_boyut, maskot_konum):
    """Panel tablosu + görünüm ayarları -> senaryo (ses ve müzik hariç)."""
    satirlar = [r for r in (tablo or []) if r and str(r[0]).strip()]
    if not satirlar:
        raise gr.Error("En az bir sahne yaz.")
    pozlar = maskot_pozlari(maskot)
    sahneler = []
    for i, (metin, poz, tur, icerik) in enumerate(satirlar, start=1):
        poz, tur = str(poz).strip(), str(tur).strip()
        if poz not in pozlar:
            raise gr.Error(f"Sahne {i}: '{poz}' pozu yok. Var olanlar: {', '.join(pozlar)}")
        try:
            kart = kart_coz(tur, str(icerik))
        except ValueError as err:
            raise gr.Error(f"Sahne {i}: {err}")
        sahneler.append({"metin": str(metin).strip(), "poz": poz, "kart": kart})
    return {"maskot": maskot, "sahneler": sahneler, "tema": tema, "altyazi_konum": altyazi_konum,
            "altyazi_boyut": int(altyazi_boyut), "maskot_konum": maskot_konum}


def kurgu_taslagi(tablo, maskot, tema, altyazi_konum, altyazi_boyut, maskot_konum):
    """Ses ve müzik üretmeden her sahneden bir kare (ekran kartı kullanmaz, kilit gerekmez)."""
    senaryo = _senaryo_kur(tablo, maskot, tema, altyazi_konum, altyazi_boyut, maskot_konum)
    klasor = os.path.join(CIKTI, "onizleme", time.strftime("%Y%m%d_%H%M%S"))
    try:
        return anlatim_onizleme(senaryo, klasor)
    except RuntimeError as err:
        raise gr.Error(f"Önizleme yapılamadı: {err}")


def anlatim_uret(tablo, maskot, tema, altyazi_konum, altyazi_boyut, maskot_konum, konu, ses_etiket,
                 muzik_secim, muzik_dosya, muzik_tarifi, muzik_seviye, telaffuz):
    """Panel tablosundan senaryo kurup uretim/anlatim.py ile maskotlu anlatım videosu üretir."""
    senaryo = _senaryo_kur(tablo, maskot, tema, altyazi_konum, altyazi_boyut, maskot_konum)
    if ses_etiket not in SESLER:
        raise gr.Error("Bir anlatıcı sesi seç.")
    senaryo.update(ses=SESLER[ses_etiket], muzik_seviye=float(muzik_seviye), telaffuz_kontrol=bool(telaffuz))
    if muzik_secim != "Müziksiz":
        if muzik_dosya:  # dinlenen örnek ya da yüklenen dosya aynen kullanılır
            senaryo["muzik"] = muzik_dosya
        elif muzik_secim in MUZIK_TARZLARI:
            senaryo["muzik_tarifi"] = MUZIK_TARZLARI[muzik_secim]
        elif (muzik_tarifi or "").strip():
            senaryo["muzik_tarifi"] = muzik_tarifi.strip()
        else:
            raise gr.Error("Kendi müzik tarifini yaz ya da bir müzik dosyası yükle.")
    _gpu_kilidi_al()
    try:
        klasor = os.path.join(CIKTI, time.strftime("%Y%m%d_%H%M%S_") + slugify(konu or "anlatim"))
        os.makedirs(klasor, exist_ok=True)
        yol = os.path.join(klasor, "senaryo.json")
        with open(yol, "w", encoding="utf-8") as f:
            json.dump(senaryo, f, ensure_ascii=False, indent=2)
        t0 = time.time()
        alt_surec_calistir([TTS_PY, os.path.join(URETIM_DIR, "anlatim.py"), yol, klasor], iptal=_IPTAL)
        return (os.path.join(klasor, "video.mp4"),
                f"{len(senaryo['sahneler'])} sahne, {time.time() - t0:.0f} sn'de üretildi.  \nKlasör: `{klasor}`")
    finally:
        _GPU_KILIDI.release()


def maskot_uret(ad, tarif, *, mevcut=None, log_cb=None, iptal=None) -> str:
    """GPU kilidi çağırana aittir. Yeni maskot üretir veya mevcut anahtarın pozlarını tamamlar.

    Mevcut bir anahtar verildiğinde ad ve tarif kullanılmaz. Tamamlanan maskotun
    anahtarını döndürür. Girdi hataları ValueError, iptal IptalEdildi ile bildirilir.
    """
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
        if (govde in {"con", "prn", "aux", "nul"} or
                (len(govde) == 4 and govde[:3] in {"com", "lpt"} and govde[3] in "123456789")):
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
        alt_surec_calistir([TTS_PY, os.path.join(URETIM_DIR, "pozlar.py"), ref, klasor],
                           log_cb=log_cb, iptal=iptal)
        if eksik_pozlar(klasor):
            raise RuntimeError(f"Maskotun pozları tamamlanamadı: {secili}")
    return secili


def yeni_maskot(ad, tarif, *, mevcut=None):
    """Uzman paneli için maskotu üretir ve galeri seçimini günceller."""
    _gpu_kilidi_al()
    try:
        secili = maskot_uret(ad, tarif, mevcut=mevcut, iptal=_IPTAL)
    except ValueError as err:
        raise gr.Error(str(err)) from err
    finally:
        _GPU_KILIDI.release()
    return maskot_galerisi(), secili, maskot_bilgisi(secili), f"Hazır: `{os.path.join(KOK, secili)}`"


def maskot_pozlarini_tamamla(klasor):
    """Uzman panelinin galeri çıktılarıyla mevcut maskotun eksik pozlarını tamamlar."""
    return yeni_maskot(None, None, mevcut=klasor)


def proje_secenekleri():
    """Geçmiş projelerin Dropdown seçenek listesini döndürür."""
    secenekler = []
    for p in projeleri_listele():
        etiket = f"{p.get('olusturma', '?')} — {p.get('proje_adi', '?')} [{p.get('durum', '?')}]"
        secenekler.append((etiket, p["proje_klasor"]))
    return secenekler


def proje_incele(klasor):
    """Seçilen geçmiş projenin video, kapak, ses, müzik ve QA özetini yükler."""
    if not klasor:
        return None, None, None, None, "Proje seçilmedi."
    yol = os.path.join(klasor, "proje.json")
    if not os.path.isfile(yol):
        return None, None, None, None, f"`proje.json` bulunamadı: `{klasor}`"
    with open(yol, encoding="utf-8") as f:
        m = json.load(f)
    d = m.get("dosyalar", {})
    mevcut = lambda p: p if (p and os.path.isfile(p)) else None
    ozet = (
        f"### {m.get('proje_adi', 'Proje')} (`{m.get('durum', '?')}`)\n"
        f"- **Tarih:** {m.get('olusturma', '?')} · **Süre:** {m.get('toplam_sn', '?')} sn\n"
        f"- **Klasör:** `{klasor}`\n\n"
        + (m.get("qa_md") or "")
    )
    return mevcut(d.get("video")), mevcut(d.get("kapak")), mevcut(d.get("anlatim")), mevcut(d.get("muzik")), ozet


def panel_olustur():
    """Tüm sekmeleriyle Gradio stüdyo arayüzünü kurar."""
    varsayilan_ses = next(iter(SESLER), None)
    varsayilan_ornek = SESLER.get(varsayilan_ses)
    ilk_ornek = ORNEK_PROJELER["Arıların Demokrasisi"]

    with gr.Blocks(title="AI Video Stüdyosu") as arayuz:
        gr.Markdown("# 🎬 Yerel AI Video Stüdyosu\n"
                    "Seslendirme (`VoxCPM2`), görsel (`FLUX.2`), hareket (`Wan 2.2`), "
                    "müzik (`ACE-Step 1.5`), altyazı (`faster-whisper`) ve kurgu (`FFmpeg`).")

        # ── 1. TAM ÜRETİM HATTI ───────────────────────────────────────────
        with gr.Tab("🎬 Video Üret"):
            with gr.Row():
                gr.Markdown("**Hazır örnek yükle:**")
                ornek_butonlari = [gr.Button(ad, size="sm") for ad in ORNEK_PROJELER]

            with gr.Row():
                with gr.Column(scale=5):
                    proje_adi = gr.Textbox(label="Proje adı", value=ilk_ornek["proje_adi"])
                    metin = gr.Textbox(label="Anlatım metni (Türkçe)", lines=4, value=ilk_ornek["metin"])
                    with gr.Row():
                        ses_sec = gr.Dropdown(list(SESLER), label="Anlatıcı sesi", value=varsayilan_ses)
                        ses_ornek = gr.Audio(label="Ses örneği", type="filepath",
                                             value=varsayilan_ornek, interactive=False)
                    sahne_metni = gr.Textbox(
                        label="Sahne görsel istemleri (her satır 1 sahne — İngilizce önerilir)",
                        lines=5, value=ilk_ornek["sahneler"],
                    )

                    with gr.Accordion("Hareket — Wan 2.2 TI2V-5B (isteğe bağlı, yavaştır)", open=False):
                        hareket_modu = gr.Radio(
                            choices=[("Kapalı (yavaş zoom)", "kapali"),
                                     ("Yalnız açılış sahnesi", "acilis"),
                                     ("Tüm sahneler", "tumu")],
                            value="kapali", label="Hareket modu",
                        )
                        hareket_istemi = gr.Textbox(
                            label="Hareket istemi (satır satır veya tek ortak tarif)",
                            lines=2, value=ilk_ornek["hareket_istemi"],
                        )
                        with gr.Row():
                            hareket_kare = gr.Dropdown([17, 33, 49, 81], value=49, label="Kare (4k+1, 24 fps)")
                            hareket_adim = gr.Slider(10, 35, value=20, step=1, label="Çıkarım adımı")

                    with gr.Accordion("Fon Müziği — ACE-Step 1.5", open=True):
                        with gr.Row():
                            muzik_acik = gr.Checkbox(label="Fon müziği ekle", value=True)
                            muzik_ses = gr.Slider(0.0, 0.4, value=0.12, step=0.01, label="Müzik ses düzeyi")
                        muzik_tarifi = gr.Textbox(label="Müzik tarifi (sözsüz)", lines=2,
                                                  value=ilk_ornek["muzik_tarifi"])

                    with gr.Accordion("Altyazı, Hazır Dosyalar ve Devam Ayarları", open=False):
                        with gr.Row():
                            altyazi_acik = gr.Checkbox(label="Altyazı ekle (faster-whisper)", value=True)
                            altyazi_kelime = gr.Slider(1, 6, value=3, step=1, label="Ekrandaki kelime sayısı")
                            nvenc = gr.Checkbox(label="NVENC GPU kodlama (sürücü ≥610 gerekir)", value=False)
                        hazir_ses = gr.Audio(label="Hazır anlatım sesi (doluysa TTS atlanır)",
                                             type="filepath", sources=["upload"])
                        hazir_muzik = gr.Audio(label="Hazır fon müziği (doluysa ACE-Step atlanır)",
                                               type="filepath", sources=["upload"])
                        hazir_sahneler = gr.File(label="Hazır sahne dosyaları (.png / .mp4)",
                                                 file_count="multiple")
                        with gr.Row():
                            devam_et = gr.Checkbox(label="Mevcut çıktılardan devam et", value=False)
                            mevcut_klasor = gr.Textbox(label="Devam edilecek klasör (boşsa yeni açılır)",
                                                       placeholder=r"cikti\20261126_...")

                    with gr.Row():
                        uret_btn = gr.Button("🚀 Videoyu Üret", variant="primary")
                        iptal_btn = gr.Button("⏹ İptal Et", variant="stop")

                with gr.Column(scale=5):
                    cikti_video = gr.Video(label="Üretilen Reels Videosu (1080×1920)")
                    qa_md = gr.Markdown("Henüz üretim başlatılmadı.")
                    log_kutu = gr.Textbox(label="Canlı işlem günlüğü", lines=14, interactive=False)
                    with gr.Accordion("Ara çıktılar (kapak, ses, müzik, altyazı)", open=False):
                        ara_kapak = gr.Image(label="Kapak görseli", type="filepath")
                        ara_anlatim = gr.Audio(label="Anlatım sesi", type="filepath")
                        ara_muzik = gr.Audio(label="Fon müziği", type="filepath")
                        ara_altyazi = gr.Textbox(label="Whisper transkripti", lines=3, interactive=False)

            ses_sec.change(lambda s: SESLER.get(s), ses_sec, ses_ornek)
            for dugme, ad in zip(ornek_butonlari, ORNEK_PROJELER):
                dugme.click(
                    lambda a=ad: ornek_doldur(a),
                    None,
                    [proje_adi, metin, sahne_metni, hareket_istemi, muzik_tarifi],
                )
            uret_btn.click(
                tam_uretim_akisi,
                inputs=[
                    proje_adi, metin, ses_sec, hazir_ses, sahne_metni, hazir_sahneler,
                    hareket_modu, hareket_istemi, hareket_kare, hareket_adim,
                    muzik_acik, muzik_tarifi, muzik_ses, hazir_muzik,
                    altyazi_acik, altyazi_kelime, nvenc, devam_et, mevcut_klasor,
                ],
                outputs=[cikti_video, qa_md, log_kutu, ara_kapak, ara_anlatim, ara_muzik, ara_altyazi],
            )
            iptal_btn.click(_iptal_et, None, qa_md)

        # ── 1b. MASKOTLU ANLATIM ──────────────────────────────────────────
        with gr.Tab("🐱 Maskotlu Anlatım"):
            ornek_satirlar, _ = anlatim_ornek_tablo()
            a_maskot = gr.State("maskot")

            gr.Markdown("### 1 · Maskotunu seç")
            a_galeri = gr.Gallery(maskot_galerisi(), columns=6, fit_columns=False, height=220, allow_preview=False,
                                  show_label=False, object_fit="contain", interactive=False)
            a_maskot_bilgi = gr.Markdown(maskot_bilgisi("maskot"))
            with gr.Accordion("➕ Yeni maskot tasarla (çizim + 8 poz, ~1,5 saat)", open=False):
                with gr.Row():
                    m_ad = gr.Textbox(label="Maskot adı", placeholder="baykus")
                    m_tarif = gr.Textbox(label="Tarif (İngilizce)", scale=3,
                                         placeholder="a small wise owl with round glasses and a red bow tie")
                m_btn = gr.Button("Maskotu Çiz")
                m_bilgi = gr.Markdown()

            gr.Markdown("### 2 · Konu ve kurgu")
            a_konu = gr.Textbox(label="Konu (video adı)", placeholder="Arılar yeni evlerini nasıl seçer?")
            a_tablo = gr.Dataframe(value=ornek_satirlar, headers=TABLO_BASLIK, datatype=["str"] * 4,
                                   column_count=4, column_limits=(4, 4), type="array", interactive=True, wrap=True,
                                   label="Sahneler (her satır bir sahne; hücreye tıklayıp düzenle)")
            with gr.Accordion("Kart türleri nasıl yazılır?", open=False):
                gr.Markdown(
                    "Kart içeriğinde alanları `|` ile ayır, `*yıldız*` arası kırmızı vurgulanır.  \n"
                    + "  \n".join(f"`{t}`: {' | '.join(a.lstrip('*') + ('…' if a.startswith('*') else '') for a in al)}"
                                  for t, al in KART_ALANLARI.items())
                    + "  \n`gorsel` kartında ilk alan bir resim dosyası yolu ya da İngilizce tarif (FLUX çizer, +5 dk).")
            a_taslak_btn = gr.Button("👁️ Kurguyu önizle (sessiz taslak, ~1 dk)")
            a_taslak = gr.Image(label="Kurgu taslağı: her sahneden bir kare", type="filepath", height=640)

            gr.Markdown("### 3 · Ses ve görünüm")
            with gr.Row():
                with gr.Column():
                    a_ses = gr.Dropdown(list(SESLER), label="Anlatıcı sesi", value=varsayilan_ses)
                    a_ses_ornek = gr.Audio(label="Anlatıcı örneği", type="filepath", value=varsayilan_ornek,
                                           interactive=False)
                    with gr.Accordion("🎙️ Kendi anlatıcını tarif et (10 sn örnek)", open=False):
                        at_stil = gr.Textbox(label="Ses tarifi (Türkçe)",
                                             placeholder="Genç kadın, sıcak ve samimi, hafif gülümseyen ses")
                        at_ad = gr.Textbox(label="Ad (boşsa tariften)")
                        at_btn = gr.Button("10 sn örnek üret")
                        at_ornek = gr.Audio(label="Örnek ses", type="filepath")
                        at_bilgi = gr.Markdown()
                with gr.Column():
                    a_muzik_secim = gr.Radio([*MUZIK_TARZLARI, "Kendi tarifim", "Müziksiz"],
                                             value=next(iter(MUZIK_TARZLARI)), label="Fon müziği")
                    a_muzik_dosya = gr.Audio(label="Müzik örneği (videoda bu dosya kullanılır; kendi müziğini de yükleyebilirsin)",
                                             type="filepath", sources=["upload"],
                                             value=muzik_ornegi(next(iter(MUZIK_TARZLARI))))
                    with gr.Group(visible=False) as a_kendi_muzik:
                        a_muzik_tarifi = gr.Textbox(label="Müzik tarifi (İngilizce, sözsüz)")
                        a_muzik_btn = gr.Button("🎵 Müziği üret ve dinle (60 sn)")
                    a_muzik_bilgi = gr.Markdown()
                with gr.Column():
                    a_tema = gr.Radio(list(TEMALAR), value="krem", label="Renk teması")
                    a_tema_ornek = gr.Image(tema_ornegi("krem"), label="Tema örneği", height=360,
                                            interactive=False)
            with gr.Accordion("Gelişmiş ayarlar", open=False):
                with gr.Row():
                    a_alt_konum = gr.Dropdown(list(ALTYAZI_KONUM), value="orta", label="Altyazı konumu")
                    a_alt_boyut = gr.Slider(36, 80, value=52, step=2, label="Altyazı boyutu")
                    a_maskot_konum = gr.Dropdown(["orta", "sag"], value="orta", label="Maskot konumu")
                with gr.Row():
                    a_muzik_seviye = gr.Slider(0.0, 0.4, value=0.10, step=0.01, label="Müzik seviyesi")
                    a_telaffuz = gr.Checkbox(label="Telaffuz kontrolü (yanlış okunan sahne yeniden okunur)",
                                             value=True)

            gr.Markdown("### 4 · Videoyu üret")
            with gr.Row():
                a_btn = gr.Button("🎬 Videoyu Üret", variant="primary")
                a_iptal = gr.Button("⏹ İptal Et", variant="stop")
            a_video = gr.Video(label="Sonuç (1080×1920)")
            a_bilgi = gr.Markdown()

            gorunum = [a_tablo, a_maskot, a_tema, a_alt_konum, a_alt_boyut, a_maskot_konum]
            a_galeri.select(maskot_sec, None, [a_maskot, a_maskot_bilgi])
            a_taslak_btn.click(kurgu_taslagi, gorunum, a_taslak)
            a_ses.change(lambda e: SESLER.get(e), a_ses, a_ses_ornek)
            a_muzik_secim.change(muzik_secildi, a_muzik_secim, [a_muzik_dosya, a_kendi_muzik, a_muzik_bilgi])
            a_muzik_btn.click(lambda t: tekil_muzik(t, 60, 8), a_muzik_tarifi, [a_muzik_dosya, a_muzik_bilgi])
            a_tema.change(tema_ornegi, a_tema, a_tema_ornek)
            a_btn.click(anlatim_uret, [*gorunum, a_konu, a_ses, a_muzik_secim, a_muzik_dosya, a_muzik_tarifi,
                                       a_muzik_seviye, a_telaffuz], [a_video, a_bilgi])
            a_iptal.click(_iptal_et, None, a_bilgi)
            m_btn.click(yeni_maskot, [m_ad, m_tarif], [a_galeri, a_maskot, a_maskot_bilgi, m_bilgi])

        # ── 2. HIZLI SESLENDİRME ──────────────────────────────────────────
        with gr.Tab("🎙️ Seslendir"):
            s_metin = gr.Textbox(label="Metin", lines=5, placeholder="Seslendirilecek Türkçe metni yaz...")
            with gr.Row():
                s_ses = gr.Dropdown(list(SESLER), label="Anlatıcı sesi", value=varsayilan_ses)
                s_deneme = gr.Slider(1, 5, value=3, step=1, label="En çok deneme (cızırtı filtresi)")
            s_ornek = gr.Audio(label="Seçilen sesin örneği", type="filepath",
                               value=varsayilan_ornek, interactive=False)
            s_btn = gr.Button("Seslendir", variant="primary")
            s_sonuc = gr.Audio(label="Sonuç", type="filepath")
            s_bilgi = gr.Markdown()
            s_ses.change(lambda s: SESLER.get(s), s_ses, s_ornek)
            s_btn.click(tekil_seslendir, [s_metin, s_ses, s_deneme], [s_sonuc, s_bilgi])

            with gr.Accordion("➕ Yeni ses oluştur (tarifle tasarla ya da kendi sesini ekle)", open=True):
                gr.Markdown("**Tarif** yazarsan VoxCPM o tarzda yeni bir ses tasarlar (her denemede farklı çıkar, "
                            "beğenmezsen tekrar bas). **Kendi kaydını** yüklersen ya da mikrofonla kaydedersen "
                            "videolar senin sesinle okunur (10-20 sn, sessiz ortamda, net konuş).")
                with gr.Row():
                    y_ad = gr.Textbox(label="Ses adı", placeholder="Benim sesim")
                    y_stil = gr.Textbox(label="Ses tarifi (Türkçe)", scale=2,
                                        placeholder="Orta yaşlı erkek, sakin ve güven veren, net diksiyon")
                y_metin = gr.Textbox(label="Örnek cümle (boşsa hazır cümle)", lines=2)
                y_kayit = gr.Audio(label="Kendi ses kaydın (doluysa tarif yerine bu kullanılır)",
                                   type="filepath", sources=["upload", "microphone"])
                y_btn = gr.Button("Sesi Oluştur", variant="primary")
                y_sonuc = gr.Audio(label="Yeni ses", type="filepath")
                y_bilgi = gr.Markdown()

        # ── 3. TEKİL ARAÇLAR ──────────────────────────────────────────────
        with gr.Tab("🛠️ Tekil Araçlar"):
            with gr.Tab("🎨 Görsel (FLUX.2)"):
                g_istem = gr.Textbox(label="Görsel istemi", lines=3,
                                     placeholder="Cinematic vertical 9:16 documentary shot...")
                with gr.Row():
                    g_gen = gr.Number(value=768, precision=0, label="Genişlik")
                    g_yuk = gr.Number(value=1344, precision=0, label="Yükseklik")
                    g_adim = gr.Slider(2, 8, value=4, step=1, label="Adım")
                g_btn = gr.Button("Görsel Üret", variant="primary")
                g_sonuc = gr.Image(label="Sonuç", type="filepath")
                g_bilgi = gr.Markdown()
                g_btn.click(tekil_gorsel, [g_istem, g_gen, g_yuk, g_adim], [g_sonuc, g_bilgi])

            with gr.Tab("🎞️ Hareket (Wan 2.2)"):
                v_resim = gr.Image(label="Kaynak görsel", type="filepath")
                v_istem = gr.Textbox(label="Hareket istemi", lines=2,
                                     value="gentle cinematic camera push-in, subtle natural motion")
                with gr.Row():
                    v_kare = gr.Dropdown([17, 33, 49, 81], value=49, label="Kare (4k+1)")
                    v_adim = gr.Slider(10, 35, value=20, step=1, label="Adım")
                v_btn = gr.Button("Klip Üret", variant="primary")
                v_sonuc = gr.Video(label="Sonuç")
                v_bilgi = gr.Markdown()
                v_btn.click(tekil_video, [v_resim, v_istem, v_kare, v_adim], [v_sonuc, v_bilgi])

            with gr.Tab("🎵 Müzik (ACE-Step 1.5)"):
                m_tarif = gr.Textbox(label="Müzik tarifi (sözsüz)", lines=2,
                                     value=ilk_ornek["muzik_tarifi"])
                with gr.Row():
                    m_sure = gr.Slider(10, 120, value=20, step=1, label="Süre (sn)")
                    m_adim = gr.Slider(4, 16, value=8, step=1, label="Adım")
                m_btn = gr.Button("Müzik Üret", variant="primary")
                m_sonuc = gr.Audio(label="Sonuç", type="filepath")
                m_bilgi = gr.Markdown()
                m_btn.click(tekil_muzik, [m_tarif, m_sure, m_adim], [m_sonuc, m_bilgi])

            with gr.Tab("✂️ Montaj (Whisper + FFmpeg)"):
                mo_anlatim = gr.Audio(label="Anlatım sesi (.wav)", type="filepath", sources=["upload"])
                mo_muzik = gr.Audio(label="Fon müziği (isteğe bağlı)", type="filepath", sources=["upload"])
                mo_sahneler = gr.File(label="Sahne görselleri / klipleri", file_count="multiple")
                with gr.Row():
                    mo_mses = gr.Slider(0.0, 0.4, value=0.12, step=0.01, label="Müzik seviyesi")
                    mo_altyazi = gr.Checkbox(label="Altyazı ekle", value=True)
                    mo_kelime = gr.Slider(1, 6, value=3, step=1, label="Kelime/satır")
                    mo_nvenc = gr.Checkbox(label="NVENC", value=False)
                mo_btn = gr.Button("Birleştir", variant="primary")
                mo_sonuc = gr.Video(label="Sonuç Video")
                mo_bilgi = gr.Markdown()
                mo_btn.click(
                    tekil_montaj,
                    [mo_anlatim, mo_muzik, mo_sahneler, mo_mses, mo_altyazi, mo_kelime, mo_nvenc],
                    [mo_sonuc, mo_bilgi],
                )

        # ── 4. PROJELER & SES KÜTÜPHANESİ ─────────────────────────────────
        with gr.Tab("📁 Projeler & Sesler"):
            with gr.Tab("Üretilen Projeler"):
                with gr.Row():
                    p_sec = gr.Dropdown(choices=proje_secenekleri(), label="Proje seç", scale=4)
                    p_yenile = gr.Button("Listeyi Yenile", scale=1)
                with gr.Row():
                    p_video = gr.Video(label="Video")
                    p_kapak = gr.Image(label="Kapak", type="filepath")
                with gr.Row():
                    p_anlatim = gr.Audio(label="Anlatım", type="filepath")
                    p_muzik = gr.Audio(label="Müzik", type="filepath")
                p_ozet = gr.Markdown()
                p_sec.change(proje_incele, p_sec, [p_video, p_kapak, p_anlatim, p_muzik, p_ozet])
                p_yenile.click(lambda: gr.update(choices=proje_secenekleri()), None, p_sec)

            with gr.Tab(f"Ses Kütüphanesi ({len(SESLER)})"):
                gr.Markdown("Dinle; adı sesle uyuşmuyorsa **Ad** kutusundan düzelt, istemediklerinin **Kalsın** "
                            "işaretini kaldır, sonra **Seçimi uygula**'ya bas. Kaldırılanlar silinmez, "
                            "`tts/arsiv/` klasörüne taşınır.")
                kutu_yollari, kutular, ad_kutulari, satirlar = list(SESLER.values()), [], [], []
                for etiket, yol in SESLER.items():
                    with gr.Row(equal_height=True) as satir:
                        gr.Audio(yol, label=etiket, type="filepath", interactive=False, scale=4)
                        with gr.Column(scale=2, min_width=160):
                            ad_kutulari.append(gr.Textbox(value=etiket.rsplit(" (", 1)[0], label="Ad"))
                            kutular.append(gr.Checkbox(value=True, label="Kalsın"))
                    satirlar.append(satir)
                k_btn = gr.Button("Seçimi uygula", variant="primary")
                k_bilgi = gr.Markdown()

        # ── 5. SİSTEM DURUMU ──────────────────────────────────────────────
        with gr.Tab("🖥️ Sistem Durumu"):
            durum_md = gr.Markdown(durum_metni())
            gr.Button("Yenile").click(durum_metni, None, durum_md)

        # ses listeleri farklı sekmelerde; yeni ses hepsine eklensin diye bağlantı en sonda
        y_btn.click(ses_olustur, [y_ad, y_stil, y_metin, y_kayit], [y_sonuc, y_bilgi, ses_sec, s_ses, a_ses])
        at_btn.click(lambda ad, stil: ses_olustur(ad, stil, "", None), [at_ad, at_stil],
                     [at_ornek, at_bilgi, ses_sec, s_ses, a_ses])
        k_btn.click(lambda *d: sesleri_arsivle(kutu_yollari, d[:len(kutular)], d[len(kutular):]),
                    [*kutular, *ad_kutulari], [k_bilgi, ses_sec, s_ses, a_ses, *satirlar])

    return arayuz


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="AI Video Stüdyosu Paneli")
    p.add_argument("--port", type=int, default=7860)
    p.add_argument("--ac", action="store_true", help="Hazır olunca tarayıcıyı aç")
    args = p.parse_args()
    panel = panel_olustur()
    panel.queue().launch(server_name="127.0.0.1", server_port=args.port, inbrowser=args.ac)
