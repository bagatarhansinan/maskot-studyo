"""VoxCPM2 ile izole süreçte Türkçe seslendirme.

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

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from uretim.ortak import ses_metni, sonuc_yaz, temizlik_db  # noqa: E402

MODEL = "openbmb/VoxCPM2"
TELAFFUZ_ESIK = 0.85  # duyulan kelimelerin en az bu kadarı metinde olmalı


def telaffuz_denetcisi():
    """Whisper (işlemcide, ekran kartı VoxCPM'de dolu) ile parçanın doğru okunma oranını ve eksik kelimeleri döndürür."""
    import librosa
    from faster_whisper import WhisperModel
    from uretim.montaj import WHISPER_MODEL
    from uretim.qa import metin_ortusme
    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")

    def denetle(wav, sr, metin):
        ses16 = librosa.resample(np.asarray(wav, dtype=np.float32), orig_sr=sr, target_sr=16000)
        duyulan = " ".join(s.text for s in model.transcribe(ses16, language="tr", vad_filter=True)[0]).strip()
        ort = metin_ortusme(metin, duyulan)
        print(
            f"  telaffuz %{ort['oran'] * 100:.0f}" + (f", eksik: {', '.join(ort['eksik'][:5])}" if ort["eksik"] else ""),
            flush=True,
        )
        return {"oran": ort["oran"], "eksik": ort["eksik"], "duyulan": duyulan, "supheli": ort["oran"] < TELAFFUZ_ESIK}

    return denetle


def _parcalari_uret(model, sr, parca_metin, ses_yolu, stil, deneme, adim, cfg, esik_db, etiket="", denetci=None):
    girdi = f"({stil}){parca_metin}" if (stil and not ses_yolu) else parca_metin
    en_iyi, en_iyi_anahtar = None, None
    for i in range(max(1, int(deneme))):
        print(f"Ses üretiliyor{etiket} (deneme {i + 1}/{deneme})...", flush=True)
        kwargs = {"text": girdi, "cfg_value": float(cfg), "inference_timesteps": int(adim)}
        if ses_yolu:
            kwargs["reference_wav_path"] = ses_yolu
            ornek = ses_metni(ses_yolu)
            if ornek:  # kayıt + metni: VoxCPM'in devam modu, sahneler arasında ses çok daha tutarlı kalır
                kwargs.update(prompt_wav_path=ses_yolu, prompt_text=ornek)
        wav = model.generate(**kwargs)
        puan = temizlik_db(wav, sr)
        print(f"Deneme {i + 1}{etiket}: {len(wav) / sr:.1f} sn, {puan:.1f} dB", flush=True)
        tel = denetci(wav, sr, parca_metin) if denetci else {"oran": 1.0, "eksik": [], "duyulan": "", "supheli": False}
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
):
    """VoxCPM2 ile ses üret; boş satırlarla ayrılmış uzun metinleri parça parça üretip birleştirir."""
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

    if gerekli_indeksler:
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

    for idx, p_metin in enumerate(parcalar):
        etiket = f" [parça {idx + 1}/{len(parcalar)}]" if len(parcalar) > 1 else ""
        if idx in onayli:
            wav, _ = _wav_oku(onayli[idx], hedef_sr=sr)
            puan = temizlik_db(wav, sr)
            tel = {"oran": 1.0, "eksik": [], "duyulan": p_metin, "supheli": False, "onayli_tekrar": True}
            print(f"Onaylı ses tekrar kullanılıyor{etiket}: {len(wav) / sr:.1f} sn", flush=True)
            d_say = 0
        else:
            wav, puan, d_say, tel = _parcalari_uret(
                model, sr, p_metin, ses_yolu, stil, deneme, adim, cfg, esik_db,
                etiket=etiket, denetci=denetci,
            )
            wav = np.asarray(wav, dtype=np.float32)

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
    )
    sonuc_yaz(bilgi)
