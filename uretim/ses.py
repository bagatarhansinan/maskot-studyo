"""VoxCPM2 (yerel) ya da Gemini TTS (bulut) ile izole süreçte Türkçe seslendirme.

Kullanım:
    python uretim/ses.py --metin "Metin..." --ses tts/sesler/01_sicak_derin_erkek.wav --cikti cikti.wav
    python uretim/ses.py --metin-dosya metin.txt --ses tts/sesler/01_sicak_derin_erkek.wav --cikti cikti.wav

Ayrı süreç olarak çalışır; iş bitince ekran kartı ve RAM belleğinin tamamı boşalır.
Onaylı/önbellekli sahne sesleri varsa VoxCPM2'yi o sahneler için tekrar çalıştırmaz.
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from uretim.ortak import ses_metni, sonuc_yaz, temizlik_db  # noqa: E402

MODEL = "openbmb/VoxCPM2"
# Resmi belge (ai.google.dev › speech-generation, 2026-12-03): Interactions API, Türkçe destekli, 24 kHz mono 16-bit WAV
GEMINI_TTS_MODEL = "gemini-3.8-flash-tts"
GEMINI_TTS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_SES = "Kore"


class GeminiSes:
    """VoxCPM ile aynı arayüz (tts_model.sample_rate, generate(text=...)): hattın geri kalanı değişmeden çalışır."""

    class tts_model:  # noqa: N801 — VoxCPM'deki öznitelik adı
        sample_rate = 24000

    def __init__(self, anahtar, istek=None):
        import urllib.request
        self.anahtar = anahtar
        self._istek = istek or (lambda req: urllib.request.urlopen(req, timeout=120).read())

    def generate(self, text, **_yok_sayilan):  # ses klonlama / cfg / adım bulutta yok
        import base64
        import io
        import urllib.request
        govde = {
            "model": GEMINI_TTS_MODEL,
            "input": [{"type": "user_input", "content": [{"type": "text", "text": text}]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": GEMINI_SES}]},
        }
        req = urllib.request.Request(GEMINI_TTS_URL, data=json.dumps(govde).encode("utf-8"), method="POST",
                                     headers={"x-goog-api-key": self.anahtar, "Content-Type": "application/json"})
        yanit = json.loads(self._istek(req))
        sesler = [c for st in yanit.get("steps", []) if st.get("type") == "model_output"
                  for c in st.get("content", []) if c.get("type") == "audio"]
        if not sesler:
            raise RuntimeError("Gemini TTS ses döndürmedi.")
        wav, sr = sf.read(io.BytesIO(base64.b64decode(sesler[-1]["data"])), dtype="float32")
        if wav.ndim > 1:
            wav = wav.mean(axis=1)
        if sr != self.tts_model.sample_rate:
            import librosa
            wav = librosa.resample(wav, orig_sr=sr, target_sr=self.tts_model.sample_rate)
        return wav


def ses_motoru_sec(istenen=None):
    """'gemini' ya da 'voxcpm'. Boşsa Ayarlar'daki seçim; bulut kapalıysa her zaman yerel."""
    from uretim.ayarlar import studyo_ayar_oku
    ayar = studyo_ayar_oku()
    motor = istenen or ayar.get("ses_motoru") or "voxcpm"
    return "voxcpm" if ayar.get("bulut_kapali") == "1" else motor
TELAFFUZ_ESIK = 0.85  # duyulan kelimelerin en az bu kadarı metinde olmalı


def telaffuz_denetcisi():
    """Whisper (işlemcide, ekran kartı VoxCPM'de dolu) ile parçanın doğru okunma oranını ve eksik kelimeleri döndürür."""
    import librosa
    from faster_whisper import WhisperModel
    from uretim.montaj import WHISPER_MODEL
    from uretim.qa import metin_ortusme
    # Yarı çekirdek: aynı anda ekran kartını besleyen VoxCPM döngüsüne de işlemci kalsın
    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8", cpu_threads=max(2, (os.cpu_count() or 4) // 2))

    def denetle(wav, sr, metin):
        ses16 = librosa.resample(np.asarray(wav, dtype=np.float32), orig_sr=sr, target_sr=16000)
        # Telaffuz için açgözlü çözüm (beam 1) ve zaman damgasız çıktı yeterli; işlemcide birkaç kat hızlı
        parcalar, _ = model.transcribe(ses16, language="tr", vad_filter=True, beam_size=1,
                                       without_timestamps=True, condition_on_previous_text=False)
        duyulan = " ".join(s.text for s in parcalar).strip()
        ort = metin_ortusme(metin, duyulan)
        return {"oran": ort["oran"], "eksik": ort["eksik"], "duyulan": duyulan, "supheli": ort["oran"] < TELAFFUZ_ESIK}

    return denetle


def _deneme_uret(model, sr, parca_metin, ses_yolu, stil, adim, cfg, etiket, no, deneme):
    """VoxCPM2 ile tek bir okuma denemesi; (wav, temizlik dB) döndürür."""
    girdi = f"({stil}){parca_metin}" if (stil and not ses_yolu) else parca_metin
    print(f"Ses üretiliyor{etiket} (deneme {no}/{deneme})...", flush=True)
    kwargs = {"text": girdi, "cfg_value": float(cfg), "inference_timesteps": int(adim)}
    if ses_yolu:
        kwargs["reference_wav_path"] = ses_yolu
        ornek = ses_metni(ses_yolu)
        if ornek:  # kayıt + metni: VoxCPM'in devam modu, sahneler arasında ses çok daha tutarlı kalır
            kwargs.update(prompt_wav_path=ses_yolu, prompt_text=ornek)
    wav = np.asarray(model.generate(**kwargs), dtype=np.float32)
    puan = temizlik_db(wav, sr)
    print(f"Deneme {no}{etiket}: {len(wav) / sr:.1f} sn, {puan:.1f} dB", flush=True)
    return wav, puan


def _parcalari_uret(model, sr, parca_metin, ses_yolu, stil, deneme, adim, cfg, esik_db, etiket="", denetci=None, ilk=None):
    """En iyi denemeyi seçer. ilk=(wav, puan, telaffuz): önceden (paralel turda) üretilmiş birinci deneme."""
    en_iyi, en_iyi_anahtar = None, None
    for i in range(max(1, int(deneme))):
        if i == 0 and ilk is not None:
            wav, puan, tel = ilk
        else:
            wav, puan = _deneme_uret(model, sr, parca_metin, ses_yolu, stil, adim, cfg, etiket, i + 1, deneme)
            tel = denetci(wav, sr, parca_metin) if denetci else {"oran": 1.0, "eksik": [], "duyulan": "", "supheli": False}
        if denetci:  # ana iş parçacığında yazılır: arka plandaki denetimin çıktısı ilerleme çubuğuna karışmasın
            print(f"  telaffuz{etiket} (deneme {i + 1}) %{tel['oran'] * 100:.0f}"
                  + (f", eksik: {', '.join(tel['eksik'][:5])}" if tel["eksik"] else ""), flush=True)
        oran = tel["oran"]
        anahtar = (oran >= TELAFFUZ_ESIK, puan >= esik_db, oran, puan)  # önce doğru okuma, sonra temizlik
        if en_iyi is None or anahtar > en_iyi_anahtar:
            en_iyi, en_iyi_anahtar = (wav, puan, i + 1, tel), anahtar
        if anahtar[0] and anahtar[1]:
            break
    return en_iyi


def _wav_oku(yol, hedef_sr=None):
    wav, sr = sf.read(yol, dtype="float32")
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    if hedef_sr and sr != hedef_sr:
        import librosa
        wav = librosa.resample(wav, orig_sr=sr, target_sr=hedef_sr)
        sr = hedef_sr
    return np.asarray(wav, dtype=np.float32), int(sr)


def ses_uret(
    metin,
    cikti_yolu,
    ses_yolu=None,
    stil=None,
    deneme=3,
    adim=30,
    cfg=2.0,
    esik_db=45.0,
    bosluk_sn=0.35,
    kontrol=False,
    parca_klasor=None,
    onayli_sesler=None,
    motor="voxcpm",
):
    """VoxCPM2 / Gemini TTS ile ses üret; boş satırlarla ayrılmış uzun metinleri parça parça üretip birleştirir."""
    metin = (metin or "").strip()
    if not metin:
        raise ValueError("Seslendirilecek metin boş.")
    if ses_yolu and not os.path.isfile(ses_yolu):
        raise FileNotFoundError(f"Referans ses bulunamadı: {ses_yolu}")

    t0 = time.time()
    parcalar = [p.strip() for p in metin.split("\n\n") if p.strip()]
    onayli = {}
    if onayli_sesler:
        for k, v in onayli_sesler.items():
            if v and os.path.isfile(v) and os.path.getsize(v) > 44:
                onayli[int(k)] = v

    if parca_klasor:
        os.makedirs(parca_klasor, exist_ok=True)

    # Tüm parçalar onaylıysa VoxCPM'i yüklemeye bile gerek yok
    gerekli_indeksler = [i for i in range(len(parcalar)) if i not in onayli]
    model = None
    denetci = None
    sr = None

    if gerekli_indeksler and motor == "gemini":
        from uretim.ayarlar import anahtar_oku
        anahtar = anahtar_oku("GEMINI_API_KEY")
        if not anahtar:
            raise RuntimeError("Gemini sesi için GEMINI_API_KEY gerekli (Ayarlar › Yapay zekâ).")
        model, ses_yolu, stil = GeminiSes(anahtar), None, None  # bulut ses klonlamaz; tek deneme yeter
        deneme = 1 if not kontrol else min(int(deneme), 2)
        sr = GeminiSes.tts_model.sample_rate
        denetci = telaffuz_denetcisi() if kontrol else None
    elif gerekli_indeksler:
        from voxcpm import VoxCPM
        # Model ana iş parçacığında yüklenir (iş parçacığında torch_cpu.dll çökebiliyor)
        model = VoxCPM.from_pretrained(MODEL, load_denoiser=False)
        sr = int(model.tts_model.sample_rate)
        denetci = telaffuz_denetcisi() if kontrol else None
    else:
        _, sr = _wav_oku(onayli[0])

    ses_parcalari = []
    parca_sureleri = []
    parca_dosyalari = []
    parca_telaffuz = []
    toplam_deneme = 0
    bosluk = np.zeros(int(sr * float(bosluk_sn)), dtype=np.float32)

    def _etiket(idx):
        return f" [parça {idx + 1}/{len(parcalar)}]" if len(parcalar) > 1 else ""

    # 1. tur: her parçanın ilk okuması ekran kartında art arda üretilir; telaffuz denetimi işlemcide arka planda
    # yürür (ekran kartı beklemez). Sorunlu çıkan parçalar aşağıdaki döngüde yeniden okunur.
    ilkler = {}
    if denetci and gerekli_indeksler:
        with ThreadPoolExecutor(max_workers=1) as havuz:
            isler = {}
            for idx in gerekli_indeksler:
                wav, puan = _deneme_uret(model, sr, parcalar[idx], ses_yolu, stil, adim, cfg, _etiket(idx), 1, deneme)
                isler[idx] = (wav, puan, havuz.submit(denetci, wav, sr, parcalar[idx]))
            ilkler = {idx: (w, p, f.result()) for idx, (w, p, f) in isler.items()}

    for idx, p_metin in enumerate(parcalar):
        etiket = _etiket(idx)
        if idx in onayli:
            wav, _ = _wav_oku(onayli[idx], hedef_sr=sr)
            puan = temizlik_db(wav, sr)
            tel = {"oran": 1.0, "eksik": [], "duyulan": p_metin, "supheli": False, "onayli_tekrar": True}
            print(f"Onaylı ses tekrar kullanılıyor{etiket}: {len(wav) / sr:.1f} sn", flush=True)
            d_say = 0
        else:
            wav, puan, d_say, tel = _parcalari_uret(
                model, sr, p_metin, ses_yolu, stil, deneme, adim, cfg, esik_db,
                etiket=etiket, denetci=denetci, ilk=ilkler.get(idx),
            )

        if parca_klasor:
            p_yol = os.path.join(parca_klasor, f"parca_{idx:02d}.wav")
            p_tmp = p_yol + ".tmp.wav"
            sf.write(p_tmp, wav, sr)
            os.replace(p_tmp, p_yol)
            parca_dosyalari.append(os.path.abspath(p_yol))
        elif idx in onayli:
            parca_dosyalari.append(os.path.abspath(onayli[idx]))

        ses_parcalari.append(wav)
        parca_sureleri.append(round(len(wav) / sr, 3))
        parca_telaffuz.append({"sahne": idx + 1, **tel})
        if idx < len(parcalar) - 1:
            ses_parcalari.append(bosluk)
        toplam_deneme = max(toplam_deneme, d_say)

    son_wav = ses_parcalari[0] if len(ses_parcalari) == 1 else np.concatenate(ses_parcalari)
    puan_ham = temizlik_db(son_wav, sr)

    ust = os.path.dirname(os.path.abspath(cikti_yolu))
    if ust:
        os.makedirs(ust, exist_ok=True)
    gecici = cikti_yolu + ".tmp.wav"
    sf.write(gecici, son_wav, sr)
    os.replace(gecici, cikti_yolu)

    sure_sn = round(len(son_wav) / sr, 2)
    uretim_sn = round(time.time() - t0, 1)
    puan = round(puan_ham, 1)
    sonuc = {
        "dosya": os.path.abspath(cikti_yolu),
        "sure_sn": sure_sn,
        "uretim_sn": uretim_sn,
        "deneme": toplam_deneme,
        "parca_sayisi": len(parcalar),
        "parca_sureleri": parca_sureleri,
        "parca_dosyalari": parca_dosyalari,
        "parca_telaffuz": parca_telaffuz,
        "bosluk_sn": float(bosluk_sn),
        "temizlik_db": puan,
        "temiz": puan >= esik_db,
        "ornekleme_hizi": int(sr),
        "motor": motor,
    }
    print(
        f"Ses hazır: {cikti_yolu} ({sure_sn} sn, {len(parcalar)} parça, {uretim_sn} sn sürdü, {puan} dB)",
        flush=True,
    )
    return sonuc


def _argumanlari_oku(argv=None):
    p = argparse.ArgumentParser(description="VoxCPM2 Türkçe seslendirme")
    grup = p.add_mutually_exclusive_group(required=True)
    grup.add_argument("--metin", help="Seslendirilecek metin")
    grup.add_argument("--metin-dosya", help="UTF-8 metin dosyası yolu")
    p.add_argument("--ses", default=None, help="Referans ses klonu (.wav)")
    p.add_argument("--stil", default=None, help="Referans ses yoksa stil tarifi")
    p.add_argument("--cikti", required=True, help="Çıktı .wav yolu")
    p.add_argument("--deneme", type=int, default=3, help="En çok deneme sayısı")
    p.add_argument("--adim", type=int, default=30, help="Çıkarım adım sayısı")
    p.add_argument("--cfg", type=float, default=2.0, help="CFG değeri")
    p.add_argument("--esik", type=float, default=45.0, help="Temizlik eşiği (dB)")
    p.add_argument("--kontrol", action="store_true", help="Whisper ile telaffuzu denetle, yanlışsa yeniden oku")
    p.add_argument("--parca-klasor", default=None, help="Her sahnenin ayrı .wav kaydının yazılacağı klasör")
    p.add_argument("--motor", choices=("voxcpm", "gemini"), default=None, help="Boşsa Ayarlar'daki ses seçimi")
    p.add_argument("--onayli-sesler", default=None, help="Önceden onaylı sahne sesleri JSON haritası ({index: yol})")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _argumanlari_oku()
    metin = args.metin
    if args.metin_dosya:
        with open(args.metin_dosya, encoding="utf-8") as f:
            metin = f.read()
    onayli = None
    if args.onayli_sesler and os.path.isfile(args.onayli_sesler):
        with open(args.onayli_sesler, encoding="utf-8") as f:
            onayli = json.load(f)
    bilgi = ses_uret(
        metin=metin,
        cikti_yolu=args.cikti,
        ses_yolu=args.ses,
        stil=args.stil,
        deneme=args.deneme,
        adim=args.adim,
        cfg=args.cfg,
        esik_db=args.esik,
        kontrol=args.kontrol,
        parca_klasor=args.parca_klasor,
        onayli_sesler=onayli,
        motor=ses_motoru_sec(args.motor),
    )
    sonuc_yaz(bilgi)
