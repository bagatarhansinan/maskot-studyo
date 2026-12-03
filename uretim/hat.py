"""Uçtan uca yerel video üretim hattı orkestratörü.

Aşamalar (her biri ayrı alt süreçte çalışır; aşama bitince GPU ve RAM tamamen boşalır):
    1. Seslendirme (VoxCPM2)        -> anlatim.wav
    2. Sahne görselleri (FLUX.2)    -> sahneler/sahne_XX.png + kapak.png
    3. Hareket (Wan 2.2, opsiyonel) -> sahneler/sahne_XX.mp4
    4. Fon müziği (ACE-Step 1.5)    -> muzik.wav
    5. Kurgu + Altyazı (Whisper+FF) -> video.mp4 + altyazi.ass + altyazi.txt
    6. Kalite kontrolü (QA)         -> qa.json

CLI kullanımı:
    python uretim/hat.py --proje "Arilar" --metin "..." --ses tts/sesler/01_sicak_derin_erkek.wav \
        --sahneler "prompt 1" "prompt 2" --muzik-tarifi "warm ambient documentary"
    python uretim/hat.py --ayar cikti/proje/proje.json --devam
"""
import argparse
from dataclasses import asdict, dataclass, field
import json
import os
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import soundfile as sf  # noqa: E402
from uretim.ortak import (  # noqa: E402
    ACE_PY,
    CIKTI,
    KOK,
    TTS_PY,
    ace_ortami_hazir,
    sesleri_oku,
    slugify,
    sonuc_oku,
)
from uretim.qa import kalite_kontrol, rapor_markdown  # noqa: E402
from uretim.video import kare_gecerli_mi  # noqa: E402

URETIM_DIR = os.path.dirname(os.path.abspath(__file__))

ORNEK_PROJELER = {
    "Arıların Demokrasisi": {
        "proje_adi": "arilarin_demokrasisi",
        "metin": (
            "Binlerce arı, tek bir lider olmadan yeni evini seçiyor. "
            "Kaşif arılar iki kilometreye kadar uçup dönüyor ve buldukları yeri dansla anlatıyor. "
            "Peki sence bu gerçek bir demokrasi mi?"
        ),
        "sahneler": "\n".join([
            "Cinematic macro photography of golden honeybees clustered on glowing honeycomb inside a hollow oak tree, warm amber shafts of sunlight, shallow depth of field, National Geographic documentary style, vertical 9:16",
            "Close-up aerial view of a single honeybee flying over a sunlit wildflower meadow at golden hour, crisp wings in motion, rich natural colors, cinematic documentary photography, vertical 9:16",
            "Detailed macro shot of honeybees performing a waggle dance on hexagonal wax cells, warm golden lighting, ultra sharp details, documentary film look, vertical 9:16",
        ]),
        "hareket_istemi": "Warm golden sunlight slowly shifting across the honeycomb, honeybees gently fluttering their wings, smooth slow cinematic macro push-in",
        "muzik_tarifi": "warm ambient documentary background music, soft piano and gentle strings, curious wonder atmosphere, light and calm, instrumental",
    },
    "Okyanusun Karanlık Yüzü": {
        "proje_adi": "okyanusun_karanlik_yuzu",
        "metin": (
            "Okyanusların yüzde sekseni hâlâ hiç haritalanmadı. "
            "Ay yüzeyini kendi denizlerimizden daha iyi biliyoruz. "
            "Derinlerde ışık yok ama kendi ışığını üreten binlerce canlı var."
        ),
        "sahneler": "\n".join([
            "Dramatic deep ocean underwater view looking down into an endless midnight blue abyss, faint sunbeams piercing the surface far above, cinematic nature documentary, vertical 9:16",
            "Glowing bioluminescent jellyfish floating gracefully in pitch black deep sea water, electric cyan and violet light trails, ultra detailed macro photography, vertical 9:16",
            "Mysterious deep sea anglerfish and glowing plankton illuminated in the dark ocean depths, cinematic underwater lighting, BBC Blue Planet style, vertical 9:16",
        ]),
        "hareket_istemi": "Bioluminescent jellyfish pulsing gently in dark deep ocean water, glowing particles drifting slowly, smooth underwater camera glide",
        "muzik_tarifi": "mysterious atmospheric deep ocean ambient music, soft echoing synth pads, slow deep bass pulse, cinematic documentary mood, instrumental",
    },
    "Kahvenin Yolculuğu": {
        "proje_adi": "kahvenin_yolculugu",
        "metin": (
            "Sabah içtiğin bir fincan kahve, tropikal dağlardan fincanına kadar tam sekiz elden geçiyor. "
            "Tek bir ağaç yılda sadece yarım kilo kavrulmuş çekirdek veriyor. "
            "Bir dahaki yudumda bunu hatırla."
        ),
        "sahneler": "\n".join([
            "Misty sunrise over lush green tropical mountain coffee plantation, ripe red coffee cherries on branches with morning dew, warm cinematic documentary photography, vertical 9:16",
            "Close-up of freshly roasted dark coffee beans tumbling in warm golden light with delicate wisps of aromatic smoke, rich textures, macro cinema shot, vertical 9:16",
            "Freshly brewed espresso pouring into a ceramic cup on a rustic wooden table, rising steam backlit by warm morning window light, cozy documentary aesthetic, vertical 9:16",
        ]),
        "hareket_istemi": "Delicate steam rising slowly from a warm ceramic coffee cup, soft morning sunlight rays shifting gently, smooth cinematic close-up",
        "muzik_tarifi": "warm acoustic lo-fi documentary music, gentle nylon guitar, soft Rhodes electric piano, cozy morning atmosphere, calm tempo, instrumental",
    },
}


class IptalEdildi(RuntimeError):
    """Kullanıcı üretimi iptal ettiğinde fırlatılır."""


@dataclass
class ProjeAyari:
    proje_adi: str = "yeni_video"
    metin: str = ""
    ses_yolu: str | None = None
    hazir_ses: str | None = None
    sahne_istemleri: list[str] = field(default_factory=list)
    hazir_sahneler: list[str] = field(default_factory=list)
    hareket_modu: str = "kapali"  # kapali | acilis | tumu
    hareket_istemi: str = ""
    hareket_kare: int = 49
    hareket_adim: int = 20
    muzik_acik: bool = True
    muzik_tarifi: str = ""
    hazir_muzik: str | None = None
    muzik_ses: float = 0.12
    altyazi_acik: bool = True
    altyazi_kelime: int = 3
    nvenc: bool = False
    devam_et: bool = False
    cikti_klasor: str | None = None
    gorsel_genislik: int = 768
    gorsel_yukseklik: int = 1344
    gorsel_adim: int = 4
    ses_deneme: int = 3


def sahneleri_ayristir(metin):
    """Çok satırlı sahne istemi metnini temiz satır listesine ayırır."""
    sonuc = []
    for satir in (metin or "").splitlines():
        temiz = satir.strip()
        if temiz and not temiz.startswith("#"):
            sonuc.append(temiz)
    return sonuc


def _hareket_modu_gecerli_mi(mod):
    if mod in ("kapali", "acilis", "tumu"):
        return True
    parcalar = [p.strip() for p in (mod or "").split(",") if p.strip()]
    return bool(parcalar) and all(p.isdigit() and int(p) >= 1 for p in parcalar)


def ayari_dogrula(ayar):
    """Proje ayarlarını kontrol eder, hata listesi döndürür (boşsa geçerli)."""
    hatalar = []
    if ayar.hazir_ses:
        if not os.path.isfile(ayar.hazir_ses):
            hatalar.append(f"Hazır ses dosyası bulunamadı: {ayar.hazir_ses}")
    else:
        if not (ayar.metin or "").strip():
            hatalar.append("Anlatım metni boş (hazır ses de verilmedi).")
        if ayar.ses_yolu and not os.path.isfile(ayar.ses_yolu):
            hatalar.append(f"Seçilen referans ses bulunamadı: {ayar.ses_yolu}")

    if not ayar.sahne_istemleri and not ayar.hazir_sahneler:
        hatalar.append("En az bir sahne istemi veya hazır sahne dosyası gerekli.")
    for yol in ayar.hazir_sahneler:
        if not os.path.isfile(yol):
            hatalar.append(f"Hazır sahne dosyası bulunamadı: {yol}")

    if not _hareket_modu_gecerli_mi(ayar.hareket_modu):
        hatalar.append(f"Geçersiz hareket modu: {ayar.hareket_modu}")
    elif ayar.hareket_modu != "kapali" and not kare_gecerli_mi(int(ayar.hareket_kare)):
        hatalar.append(f"Hareket kare sayısı 4k+1 olmalı (ör. 33, 49, 81), verilen: {ayar.hareket_kare}")

    if ayar.muzik_acik:
        if ayar.hazir_muzik:
            if not os.path.isfile(ayar.hazir_muzik):
                hatalar.append(f"Hazır müzik dosyası bulunamadı: {ayar.hazir_muzik}")
        elif not (ayar.muzik_tarifi or "").strip():
            hatalar.append("Fon müziği açık ama müzik tarifi boş.")

    if not (0.0 <= float(ayar.muzik_ses) <= 1.0):
        hatalar.append("Müzik ses seviyesi 0.0 ile 1.0 arasında olmalı.")
    if not (1 <= int(ayar.altyazi_kelime) <= 8):
        hatalar.append("Altyazı kelime sayısı 1 ile 8 arasında olmalı.")
    return hatalar


def _surec_oldur(proc):
    """Windows'ta alt süreç ağacını temiz şekilde sonlandır."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def alt_surec_calistir(cmd, log_cb=None, iptal=None, cwd=KOK):
    """Alt süreci canlı log akışı ve iptal desteğiyle çalıştırır."""
    from uretim.ayarlar import guvenli_ortam
    env = guvenli_ortam(birak=("HF_TOKEN",), PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    satirlar = []

    def _oku():
        assert proc.stdout is not None
        for satir in proc.stdout:
            temiz = satir.rstrip("\r\n")
            satirlar.append(temiz)
            if log_cb:
                log_cb(temiz)

    t = threading.Thread(target=_oku, daemon=True)
    t.start()

    while proc.poll() is None:
        if iptal is not None and iptal.is_set():
            _surec_oldur(proc)
            t.join(timeout=3)
            raise IptalEdildi("Üretim kullanıcı tarafından iptal edildi.")
        time.sleep(0.2)

    t.join(timeout=5)
    tum_cikti = "\n".join(satirlar)
    if proc.returncode != 0:
        son_satirlar = "\n".join(satirlar[-20:])
        raise RuntimeError(f"Alt süreç hata kodu {proc.returncode} ile çıktı:\n{son_satirlar}")
    return tum_cikti


def _dosya_hazir_mi(yol):
    return bool(yol and os.path.isfile(yol) and os.path.getsize(yol) > 0)


def _manifest_kaydet(proje_klasor, manifest):
    yol = os.path.join(proje_klasor, "proje.json")
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    os.replace(gecici, yol)


def _gorsel_uzantili_mi(yol):
    return yol.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))


def uretim_calistir(ayar, log_cb=None, ilerleme_cb=None, iptal=None, calistirici=None):
    """Tüm üretim aşamalarını sırayla çalıştırır, proje manifestini döndürür."""
    hatalar = ayari_dogrula(ayar)
    if hatalar:
        raise ValueError("Geçersiz ayarlar:\n- " + "\n- ".join(hatalar))

    t_bas = time.time()
    calistir = calistirici or (lambda cmd: alt_surec_calistir(cmd, log_cb=log_cb, iptal=iptal))

    def _log(msg):
        if log_cb:
            log_cb(msg)

    def _ilerle(oran, aciklama):
        if ilerleme_cb:
            ilerleme_cb(oran, aciklama)

    def _iptal_kontrol():
        if iptal is not None and iptal.is_set():
            raise IptalEdildi("Üretim kullanıcı tarafından iptal edildi.")

    if ayar.cikti_klasor:
        proje_klasor = os.path.abspath(ayar.cikti_klasor)
    else:
        ad = f"{time.strftime('%Y%m%d_%H%M%S')}_{slugify(ayar.proje_adi)}"
        proje_klasor = os.path.join(CIKTI, ad)

    sahne_klasor = os.path.join(proje_klasor, "sahneler")
    os.makedirs(sahne_klasor, exist_ok=True)

    metin_yolu = os.path.join(proje_klasor, "metin.txt")
    with open(metin_yolu, "w", encoding="utf-8") as f:
        f.write(ayar.metin or "")

    anlatim_yolu = os.path.join(proje_klasor, "anlatim.wav")
    muzik_yolu = os.path.join(proje_klasor, "muzik.wav") if ayar.muzik_acik else None
    video_yolu = os.path.join(proje_klasor, "video.mp4")
    kapak_yolu = os.path.join(proje_klasor, "kapak.png")
    ass_yolu = os.path.join(proje_klasor, "altyazi.ass") if ayar.altyazi_acik else None
    transkript_yolu = os.path.join(proje_klasor, "altyazi.txt") if ayar.altyazi_acik else None

    manifest = {
        "proje_adi": ayar.proje_adi,
        "olusturma": time.strftime("%Y-%m-%d %H:%M:%S"),
        "proje_klasor": proje_klasor,
        "durum": "calisiyor",
        "ayar": asdict(ayar),
        "asamalar": {},
        "dosyalar": {
            "anlatim": None,
            "sahneler": [],
            "kapak": None,
            "muzik": None,
            "altyazi_ass": None,
            "altyazi_txt": None,
            "video": None,
        },
        "altyazi_metni": "",
        "qa": None,
        "qa_md": "",
        "toplam_sn": 0.0,
    }
    _manifest_kaydet(proje_klasor, manifest)

    try:
        # 1. AŞAMA: SESLENDİRME
        _iptal_kontrol()
        _ilerle(0.05, "1/6 Seslendirme (VoxCPM2)...")
        _log("=== [1/6] Seslendirme ===")
        if ayar.hazir_ses:
            if os.path.abspath(ayar.hazir_ses) != os.path.abspath(anlatim_yolu):
                shutil.copy2(ayar.hazir_ses, anlatim_yolu)
            manifest["asamalar"]["ses"] = {"durum": "hazir_dosya", "dosya": anlatim_yolu}
            _log(f"Hazır ses kopyalandı: {anlatim_yolu}")
        elif ayar.devam_et and _dosya_hazir_mi(anlatim_yolu):
            manifest["asamalar"]["ses"] = {"durum": "atlandi", "dosya": anlatim_yolu}
            _log(f"Mevcut anlatım kullanılıyor: {anlatim_yolu}")
        else:
            cmd = [
                TTS_PY, os.path.join(URETIM_DIR, "ses.py"),
                "--metin-dosya", metin_yolu,
                "--cikti", anlatim_yolu,
                "--deneme", str(int(ayar.ses_deneme)),
            ]
            if ayar.ses_yolu:
                cmd += ["--ses", ayar.ses_yolu]
            cikti = calistir(cmd)
            manifest["asamalar"]["ses"] = sonuc_oku(cikti) or {"durum": "tamam", "dosya": anlatim_yolu}
        manifest["dosyalar"]["anlatim"] = anlatim_yolu
        anlatim_suresi = sf.info(anlatim_yolu).duration if os.path.isfile(anlatim_yolu) else 15.0
        _manifest_kaydet(proje_klasor, manifest)

        # 2. AŞAMA: SAHNE GÖRSELLERİ
        _iptal_kontrol()
        _ilerle(0.22, "2/6 Sahne görselleri (FLUX.2 klein 4B)...")
        _log("=== [2/6] Sahne görselleri ===")
        sahneler = []
        gorsel_kayitlari = []

        for idx, kaynak in enumerate(ayar.hazir_sahneler, start=1):
            uzanti = os.path.splitext(kaynak)[1].lower() or ".png"
            hedef = os.path.join(sahne_klasor, f"sahne_{idx:02d}{uzanti}")
            if os.path.abspath(kaynak) != os.path.abspath(hedef):
                shutil.copy2(kaynak, hedef)
            sahneler.append(hedef)
            gorsel_kayitlari.append({"sahne": idx, "durum": "hazir_dosya", "dosya": hedef})
            _log(f"Hazır sahne {idx}: {os.path.basename(hedef)}")

        baslangic_idx = len(sahneler) + 1
        toplam_istem = len(ayar.sahne_istemleri)
        for j, istem in enumerate(ayar.sahne_istemleri):
            _iptal_kontrol()
            idx = baslangic_idx + j
            hedef = os.path.join(sahne_klasor, f"sahne_{idx:02d}.png")
            _ilerle(0.22 + 0.25 * (j / max(1, toplam_istem)), f"2/6 Görsel {j + 1}/{toplam_istem} (FLUX.2)...")
            if ayar.devam_et and _dosya_hazir_mi(hedef):
                gorsel_kayitlari.append({"sahne": idx, "durum": "atlandi", "dosya": hedef})
                _log(f"Mevcut görsel kullanılıyor: {os.path.basename(hedef)}")
            else:
                cmd = [
                    TTS_PY, os.path.join(URETIM_DIR, "gorsel.py"),
                    "--istem", istem,
                    "--cikti", hedef,
                    "--genislik", str(int(ayar.gorsel_genislik)),
                    "--yukseklik", str(int(ayar.gorsel_yukseklik)),
                    "--adim", str(int(ayar.gorsel_adim)),
                ]
                cikti = calistir(cmd)
                gorsel_kayitlari.append(sonuc_oku(cikti) or {"sahne": idx, "durum": "tamam", "dosya": hedef})
            sahneler.append(hedef)

        for s in sahneler:
            if _gorsel_uzantili_mi(s) and os.path.isfile(s):
                shutil.copy2(s, kapak_yolu)
                manifest["dosyalar"]["kapak"] = kapak_yolu
                break
        manifest["asamalar"]["gorseller"] = gorsel_kayitlari
        manifest["dosyalar"]["sahneler"] = list(sahneler)
        _manifest_kaydet(proje_klasor, manifest)

        # 3. AŞAMA: HAREKET (WAN 2.2 - İSTEĞE BAĞLI)
        _iptal_kontrol()
        hareket_kayitlari = []
        if ayar.hareket_modu != "kapali":
            gorsel_indeksleri = [i for i, s in enumerate(sahneler) if _gorsel_uzantili_mi(s)]
            if ayar.hareket_modu == "acilis":
                hedef_indeksler = gorsel_indeksleri[:1]
            elif ayar.hareket_modu == "tumu":
                hedef_indeksler = gorsel_indeksleri
            else:
                secilen = {int(p.strip()) - 1 for p in ayar.hareket_modu.split(",") if p.strip().isdigit()}
                hedef_indeksler = [i for i in gorsel_indeksleri if i in secilen]
            hareket_satirlari = sahneleri_ayristir(ayar.hareket_istemi)
            _log(f"=== [3/6] Video hareketi (Wan 2.2, {len(hedef_indeksler)} sahne) ===")
            for k, i in enumerate(hedef_indeksler):
                _iptal_kontrol()
                _ilerle(0.50 + 0.18 * (k / max(1, len(hedef_indeksler))),
                        f"3/6 Hareket {k + 1}/{len(hedef_indeksler)} (Wan 2.2)...")
                resim_yolu = sahneler[i]
                klip_yolu = os.path.splitext(resim_yolu)[0] + ".mp4"
                h_istem = (
                    hareket_satirlari[k] if k < len(hareket_satirlari)
                    else (hareket_satirlari[-1] if hareket_satirlari
                          else "subtle natural cinematic camera movement, realistic motion")
                )
                if ayar.devam_et and _dosya_hazir_mi(klip_yolu):
                    hareket_kayitlari.append({"sahne": i + 1, "durum": "atlandi", "dosya": klip_yolu})
                    _log(f"Mevcut klip kullanılıyor: {os.path.basename(klip_yolu)}")
                else:
                    cmd = [
                        TTS_PY, os.path.join(URETIM_DIR, "video.py"),
                        "--resim", resim_yolu,
                        "--istem", h_istem,
                        "--cikti", klip_yolu,
                        "--kare", str(int(ayar.hareket_kare)),
                        "--adim", str(int(ayar.hareket_adim)),
                    ]
                    cikti = calistir(cmd)
                    hareket_kayitlari.append(sonuc_oku(cikti) or {"sahne": i + 1, "durum": "tamam", "dosya": klip_yolu})
                sahneler[i] = klip_yolu
            manifest["dosyalar"]["sahneler"] = list(sahneler)
        else:
            _log("=== [3/6] Video hareketi kapalı (görsellere yavaş yakınlaşma uygulanacak) ===")
        manifest["asamalar"]["hareket"] = hareket_kayitlari
        _manifest_kaydet(proje_klasor, manifest)

        # 4. AŞAMA: FON MÜZİĞİ (ACE-STEP 1.5 - İSTEĞE BAĞLI)
        _iptal_kontrol()
        if ayar.muzik_acik and muzik_yolu:
            _ilerle(0.70, "4/6 Fon müziği (ACE-Step 1.5)...")
            _log("=== [4/6] Fon müziği ===")
            if ayar.hazir_muzik:
                if os.path.abspath(ayar.hazir_muzik) != os.path.abspath(muzik_yolu):
                    shutil.copy2(ayar.hazir_muzik, muzik_yolu)
                manifest["asamalar"]["muzik"] = {"durum": "hazir_dosya", "dosya": muzik_yolu}
                _log(f"Hazır müzik kopyalandı: {muzik_yolu}")
            elif ayar.devam_et and _dosya_hazir_mi(muzik_yolu):
                manifest["asamalar"]["muzik"] = {"durum": "atlandi", "dosya": muzik_yolu}
                _log(f"Mevcut müzik kullanılıyor: {muzik_yolu}")
            else:
                if calistirici is None and not ace_ortami_hazir():
                    raise RuntimeError(
                        "ACE-Step Python ortamı hazır değil (music_gen/ACE-Step-1.5/.venv). "
                        "Önce ACE-Step ortam kurulumunu tamamla veya fon müziğini kapat."
                    )
                muzik_sure = max(12.0, round(anlatim_suresi + 2.0, 1))
                cmd = [
                    ACE_PY, os.path.join(URETIM_DIR, "muzik.py"),
                    "--tarif", ayar.muzik_tarifi,
                    "--sure", str(muzik_sure),
                    "--cikti", muzik_yolu,
                ]
                cikti = calistir(cmd)
                manifest["asamalar"]["muzik"] = sonuc_oku(cikti) or {"durum": "tamam", "dosya": muzik_yolu}
            manifest["dosyalar"]["muzik"] = muzik_yolu
        else:
            _log("=== [4/6] Fon müziği kapalı ===")
            manifest["asamalar"]["muzik"] = {"durum": "kapali"}
        _manifest_kaydet(proje_klasor, manifest)

        # 5. AŞAMA: KURGU & ALTYAZI
        _iptal_kontrol()
        _ilerle(0.84, "5/6 Kurgu ve altyazı (Whisper + FFmpeg)...")
        _log("=== [5/6] Kurgu ve altyazı ===")
        cmd = [
            TTS_PY, os.path.join(URETIM_DIR, "montaj.py"),
            "--cikti", video_yolu,
            "--anlatim", anlatim_yolu,
            "--sahneler", *sahneler,
            "--muzik-ses", str(float(ayar.muzik_ses)),
            "--kelime", str(int(ayar.altyazi_kelime)),
        ]
        if muzik_yolu:
            cmd += ["--muzik", muzik_yolu]
        if not ayar.altyazi_acik:
            cmd.append("--altyazi-yok")
        else:
            cmd += ["--ass-cikti", ass_yolu, "--metin-cikti", transkript_yolu]
        if ayar.nvenc:
            cmd.append("--nvenc")

        cikti = calistir(cmd)
        montaj_bilgi = sonuc_oku(cikti) or {"durum": "tamam", "dosya": video_yolu}
        manifest["asamalar"]["montaj"] = montaj_bilgi
        manifest["dosyalar"]["video"] = video_yolu
        if ass_yolu and os.path.isfile(ass_yolu):
            manifest["dosyalar"]["altyazi_ass"] = ass_yolu
        if transkript_yolu and os.path.isfile(transkript_yolu):
            manifest["dosyalar"]["altyazi_txt"] = transkript_yolu
            with open(transkript_yolu, encoding="utf-8") as f:
                manifest["altyazi_metni"] = f.read().strip()
        elif isinstance(montaj_bilgi, dict) and montaj_bilgi.get("altyazi_metni"):
            manifest["altyazi_metni"] = montaj_bilgi["altyazi_metni"]
        _manifest_kaydet(proje_klasor, manifest)

        # 6. AŞAMA: KALİTE KONTROL
        _iptal_kontrol()
        _ilerle(0.95, "6/6 Kalite kontrolü (QA)...")
        _log("=== [6/6] Kalite kontrolü ===")
        qa = kalite_kontrol(
            video_yolu=video_yolu,
            anlatim_yolu=anlatim_yolu,
            kaynak_metin=ayar.metin if ayar.metin.strip() else None,
            transkript=manifest["altyazi_metni"] if ayar.altyazi_acik else None,
        )
        qa_md = rapor_markdown(qa)
        with open(os.path.join(proje_klasor, "qa.json"), "w", encoding="utf-8") as f:
            json.dump(qa, f, ensure_ascii=False, indent=2)

        manifest["qa"] = qa
        manifest["qa_md"] = qa_md
        manifest["durum"] = "tamam" if qa["gecti"] else "qa_uyari"
        manifest["toplam_sn"] = round(time.time() - t_bas, 1)
        _manifest_kaydet(proje_klasor, manifest)

        _ilerle(1.0, "Tamamlandı.")
        _log(f"=== Bitti ({manifest['toplam_sn']} sn): {video_yolu} ===")
        return manifest

    except IptalEdildi:
        manifest["durum"] = "iptal"
        manifest["toplam_sn"] = round(time.time() - t_bas, 1)
        _manifest_kaydet(proje_klasor, manifest)
        _log("Üretim iptal edildi.")
        raise
    except Exception as err:
        manifest["durum"] = "hata"
        manifest["hata"] = str(err)
        manifest["toplam_sn"] = round(time.time() - t_bas, 1)
        _manifest_kaydet(proje_klasor, manifest)
        _log(f"HATA: {err}")
        raise


def projeleri_listele(cikti_kok=CIKTI):
    """cikti/ altındaki proje.json dosyalarını yeniden eskiye sıralı döndürür."""
    if not os.path.isdir(cikti_kok):
        return []
    liste = []
    for ad in os.listdir(cikti_kok):
        yol = os.path.join(cikti_kok, ad, "proje.json")
        if os.path.isfile(yol):
            try:
                with open(yol, encoding="utf-8") as f:
                    veri = json.load(f)
                veri.setdefault("proje_klasor", os.path.dirname(yol))
                liste.append(veri)
            except Exception:
                continue
    liste.sort(key=lambda x: x.get("olusturma", ""), reverse=True)
    return liste


def _argumanlari_oku(argv=None):
    p = argparse.ArgumentParser(description="Uçtan uca yerel video üretim hattı")
    p.add_argument("--ayar", help="Mevcut proje.json dosyası")
    p.add_argument("--proje", default="yeni_video")
    p.add_argument("--metin", default="")
    p.add_argument("--metin-dosya", default=None)
    p.add_argument("--ses", default=None, help="Referans ses (.wav)")
    p.add_argument("--hazir-ses", default=None)
    p.add_argument("--sahneler", nargs="*", default=[])
    p.add_argument("--hazir-sahneler", nargs="*", default=[])
    p.add_argument("--hareket", default="kapali", help="kapali | acilis | tumu | 1,3,5")
    p.add_argument("--hareket-istemi", default="")
    p.add_argument("--hareket-kare", type=int, default=49)
    p.add_argument("--hareket-adim", type=int, default=20)
    p.add_argument("--muzik-yok", action="store_true")
    p.add_argument("--muzik-tarifi", default="")
    p.add_argument("--hazir-muzik", default=None)
    p.add_argument("--muzik-ses", type=float, default=0.12)
    p.add_argument("--altyazi-yok", action="store_true")
    p.add_argument("--kelime", type=int, default=3)
    p.add_argument("--nvenc", action="store_true")
    p.add_argument("--devam", action="store_true")
    p.add_argument("--cikti-klasor", default=None)
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _argumanlari_oku()
    if args.ayar:
        with open(args.ayar, encoding="utf-8") as f:
            veri = json.load(f)
        ham = veri.get("ayar", veri)
        ayar = ProjeAyari(**{k: v for k, v in ham.items() if k in ProjeAyari.__dataclass_fields__})
        ayar.cikti_klasor = args.cikti_klasor or veri.get("proje_klasor") or os.path.dirname(os.path.abspath(args.ayar))
        if args.devam:
            ayar.devam_et = True
    else:
        metin = args.metin
        if args.metin_dosya:
            with open(args.metin_dosya, encoding="utf-8") as f:
                metin = f.read()
        ses = args.ses
        if not ses and not args.hazir_ses:
            mevcut_sesler = sesleri_oku()
            if mevcut_sesler:
                ses = next(iter(mevcut_sesler.values()))
        ayar = ProjeAyari(
            proje_adi=args.proje,
            metin=metin,
            ses_yolu=ses,
            hazir_ses=args.hazir_ses,
            sahne_istemleri=args.sahneler,
            hazir_sahneler=args.hazir_sahneler,
            hareket_modu=args.hareket,
            hareket_istemi=args.hareket_istemi,
            hareket_kare=args.hareket_kare,
            hareket_adim=args.hareket_adim,
            muzik_acik=not args.muzik_yok,
            muzik_tarifi=args.muzik_tarifi,
            hazir_muzik=args.hazir_muzik,
            muzik_ses=args.muzik_ses,
            altyazi_acik=not args.altyazi_yok,
            altyazi_kelime=args.kelime,
            nvenc=args.nvenc,
            devam_et=args.devam,
            cikti_klasor=args.cikti_klasor,
        )

    sonuc = uretim_calistir(ayar, log_cb=lambda s: print(s, flush=True))
    print("\n" + sonuc["qa_md"], flush=True)
