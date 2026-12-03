"""ACE-Step 1.5 ile sözsüz fon müziği üretimi.

Kullanım (ACE-Step ortamıyla çalışır: music_gen/ACE-Step-1.5/.venv):
    python uretim/muzik.py "<tarif>" saniye cikti.wav
    python uretim/muzik.py --tarif "<tarif>" --sure 20 --cikti cikti.wav [--adim 8 --tohum -1]

Dil modeli (LM) yüklenmez: fon müziği sözsüz, 8 GB VRAM için yalnız DiT turbo kullanılır.
"""
import argparse
import glob
import json
import os
import shutil
import sys
import tempfile
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACE = os.path.join(KOK, "music_gen", "ACE-Step-1.5")
SONUC_ONEKI = "SONUC_JSON:"


# Türkçe müzik tarifini ACE-Step'in iyi anladığı İngilizce etiketlere çevirir (anahtarsız, internetsiz)
_TR_MUZIK = {
    "sakin": "calm", "huzurlu": "peaceful", "rahat": "relaxed", "hareketli": "upbeat", "enerjik": "energetic",
    "neşeli": "cheerful", "mutlu": "happy", "hüzünlü": "melancholic", "duygusal": "emotional", "gizemli": "mysterious",
    "merak": "curious", "uyandıran": "", "epik": "epic", "dramatik": "dramatic", "gerilimli": "suspenseful",
    "romantik": "romantic", "sıcak": "warm", "yumuşak": "soft", "hafif": "light", "hızlı": "fast", "yavaş": "slow",
    "karanlık": "dark", "parlak": "bright", "eğlenceli": "playful", "sinematik": "cinematic", "modern": "modern",
    "akustik": "acoustic", "elektronik": "electronic", "gitar": "guitar", "piyano": "piano", "keman": "violin",
    "davul": "drums", "bateri": "drums", "bas": "bass", "flüt": "flute", "ney": "ney flute", "bağlama": "baglama saz",
    "orkestra": "orchestral", "orkestral": "orchestral", "yaylılar": "strings", "sentezleyici": "synthesizer",
    "caz": "jazz", "pop": "pop", "rock": "rock", "klasik": "classical", "lofi": "lo-fi", "hiphop": "hip hop",
    "türk": "turkish", "anadolu": "anatolian", "fon": "background", "müziği": "music", "müzik": "music",
    "sözsüz": "no vocals", "vokalsiz": "no vocals", "ritim": "rhythm", "ritimli": "rhythmic", "ve": ",", "ile": ",",
}


def tarif_ingilizce(tarif):
    """Türkçe harf veya bilinen Türkçe sözcük varsa sözlükle çevirir; İngilizce tarife dokunmaz."""
    kelimeler = tarif.replace(",", " , ").split()
    if not any(k.lower() in _TR_MUZIK and _TR_MUZIK[k.lower()] != k.lower() for k in kelimeler)             and not any(c in tarif for c in "çğıöşüÇĞİÖŞÜ"):
        return tarif
    cevrilen = [_TR_MUZIK.get(k.lower(), k) for k in kelimeler]
    metin = " ".join(c for c in cevrilen if c).replace(" ,", ",")
    parcalar = [p.strip() for p in metin.split(",") if p.strip()]
    return ", ".join(dict.fromkeys(parcalar)) or tarif


def muzik_uret(tarif, sure, cikti_yolu, adim=8, tohum=-1):
    """ACE-Step 1.5 turbo ile sözsüz fon müziği üretip WAV olarak kaydeder."""
    tarif = tarif_ingilizce((tarif or "").strip())
    if not tarif:
        raise ValueError("Müzik tarifi boş.")
    hedef_sure = max(10.0, min(600.0, float(sure)))  # ACE-Step en az 10 sn destekler

    if ACE not in sys.path:
        sys.path.insert(0, ACE)
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music

    t0 = time.time()
    dit = AceStepHandler()
    mesaj, tamam = dit.initialize_service(
        project_root=ACE,
        config_path="acestep-v15-turbo",
        device="auto",
        offload_to_cpu=True,
    )
    if not tamam:
        raise RuntimeError(f"ACE-Step yüklenemedi: {mesaj}")

    with tempfile.TemporaryDirectory(prefix="acestep_") as gecici:
        sonuc = generate_music(
            dit,
            None,
            GenerationParams(
                task_type="text2music",
                thinking=False,
                caption=tarif,
                lyrics="[Instrumental]",
                instrumental=True,
                duration=hedef_sure,
                inference_steps=int(adim),
                guidance_scale=1.0,
                seed=int(tohum),
            ),
            GenerationConfig(batch_size=1, audio_format="wav"),
            save_dir=gecici,
        )
        if not sonuc.success:
            raise RuntimeError(f"Müzik üretilemedi: {sonuc.status_message}")
        wavlar = sorted(glob.glob(os.path.join(gecici, "*.wav")))
        if not wavlar:
            raise RuntimeError("ACE-Step WAV dosyası üretmedi.")
        ust = os.path.dirname(os.path.abspath(cikti_yolu))
        if ust:
            os.makedirs(ust, exist_ok=True)
        shutil.copy2(wavlar[0], cikti_yolu)

    uretim_sn = round(time.time() - t0, 1)
    bilgi = {
        "dosya": os.path.abspath(cikti_yolu),
        "sure_sn": round(hedef_sure, 2),
        "adim": int(adim),
        "uretim_sn": uretim_sn,
    }
    print(f"Müzik hazır: {cikti_yolu} ({hedef_sure:.0f} sn, {uretim_sn} sn sürdü)", flush=True)
    return bilgi


def _argumanlari_oku(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and not argv[0].startswith("-"):
        return argparse.Namespace(tarif=argv[0], sure=float(argv[1]), cikti=argv[2], adim=8, tohum=-1)
    p = argparse.ArgumentParser(description="ACE-Step 1.5 sözsüz fon müziği üretici")
    p.add_argument("--tarif", required=True)
    p.add_argument("--sure", type=float, required=True)
    p.add_argument("--cikti", required=True)
    p.add_argument("--adim", type=int, default=8)
    p.add_argument("--tohum", type=int, default=-1)
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _argumanlari_oku()
    bilgi = muzik_uret(args.tarif, args.sure, args.cikti, adim=args.adim, tohum=args.tohum)
    print(f"{SONUC_ONEKI}{json.dumps(bilgi, ensure_ascii=False)}", flush=True)
