"""VoxCPM2 ile izole süreçte Türkçe seslendirme.

Kullanım:
    python uretim/ses.py --metin "Metin..." --ses tts/sesler/01_sicak_derin_erkek.wav --cikti cikti.wav
    python uretim/ses.py --metin-dosya metin.txt --ses tts/sesler/01_sicak_derin_erkek.wav --cikti cikti.wav

Ayrı süreç olarak çalışır; iş bitince ekran kartı ve RAM belleğinin tamamı boşalır.
"""
import argparse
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
    """Whisper (işlemcide, ekran kartı VoxCPM'de dolu) ile parçanın doğru okunma oranını döndüren işlev."""
    import librosa
    from faster_whisper import WhisperModel
    from uretim.montaj import WHISPER_MODEL
    from uretim.qa import metin_ortusme
    model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")

    def denetle(wav, sr, metin):
        ses16 = librosa.resample(np.asarray(wav, dtype=np.float32), orig_sr=sr, target_sr=16000)
        duyulan = " ".join(s.text for s in model.transcribe(ses16, language="tr", vad_filter=True)[0])
        ort = metin_ortusme(metin, duyulan)
        print(f"  telaffuz %{ort['oran'] * 100:.0f}" + (f", eksik: {', '.join(ort['eksik'][:5])}" if ort["eksik"] else ""),
              flush=True)
        return ort["oran"]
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
        oran = denetci(wav, sr, parca_metin) if denetci else 1.0
        anahtar = (oran >= TELAFFUZ_ESIK, puan >= esik_db, oran, puan)  # önce doğru okuma, sonra temizlik
        if en_iyi is None or anahtar > en_iyi_anahtar:
            en_iyi, en_iyi_anahtar = (wav, puan, i + 1), anahtar
        if anahtar[0] and anahtar[1]:
            break
    return en_iyi


def ses_uret(metin, cikti_yolu, ses_yolu=None, stil=None, deneme=3, adim=30, cfg=2.0, esik_db=45.0,
             bosluk_sn=0.35, kontrol=False):
    """VoxCPM2 ile ses üret; boş satırlarla ayrılmış uzun metinleri parça parça üretip birleştirir."""
    metin = (metin or "").strip()
    if not metin:
        raise ValueError("Seslendirilecek metin boş.")
    if ses_yolu and not os.path.isfile(ses_yolu):
        raise FileNotFoundError(f"Referans ses bulunamadı: {ses_yolu}")

    t0 = time.time()
    from voxcpm import VoxCPM
    # Model ana iş parçacığında yüklenir (iş parçacığında torch_cpu.dll çökebiliyor)
    model = VoxCPM.from_pretrained(MODEL, load_denoiser=False)
    sr = model.tts_model.sample_rate
    denetci = telaffuz_denetcisi() if kontrol else None

    parcalar = [p.strip() for p in metin.split("\n\n") if p.strip()]
    if len(parcalar) == 1:
        son_wav, puan_ham, toplam_deneme = _parcalari_uret(
            model, sr, parcalar[0], ses_yolu, stil, deneme, adim, cfg, esik_db, denetci=denetci
        )
        parca_sureleri = [round(len(son_wav) / sr, 3)]
    else:
        ses_parcalari = []
        parca_sureleri = []  # sahne zamanlaması için: parça i, önceki süreler + boşluklar kadar sonra başlar
        puanlar = []
        toplam_deneme = 0
        bosluk = np.zeros(int(sr * float(bosluk_sn)), dtype=np.float32)
        for idx, p_metin in enumerate(parcalar, start=1):
            wav, puan, d_say = _parcalari_uret(
                model, sr, p_metin, ses_yolu, stil, deneme, adim, cfg, esik_db,
                etiket=f" [parça {idx}/{len(parcalar)}]", denetci=denetci,
            )
            ses_parcalari.append(np.asarray(wav, dtype=np.float32))
            parca_sureleri.append(round(len(wav) / sr, 3))
            if idx < len(parcalar):
                ses_parcalari.append(bosluk)
            puanlar.append(puan)
            toplam_deneme = max(toplam_deneme, d_say)
        son_wav = np.concatenate(ses_parcalari)
        puan_ham = temizlik_db(son_wav, sr)

    ust = os.path.dirname(os.path.abspath(cikti_yolu))
    if ust:
        os.makedirs(ust, exist_ok=True)
    sf.write(cikti_yolu, son_wav, sr)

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
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _argumanlari_oku()
    metin = args.metin
    if args.metin_dosya:
        with open(args.metin_dosya, encoding="utf-8") as f:
            metin = f.read()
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
    )
    sonuc_yaz(bilgi)
