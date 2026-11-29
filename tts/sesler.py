"""Farklı anlatıcı sesleri üretir: tts/sesler/*.wav + dinleme sayfası sesler/index.html.

`python sesler.py tr` stil komutu olarak Türkçe açıklamayı kullanır, klasör sesler_tr/.

VoxCPM2 "ses tasarımı" her üretimde yeni bir ses uydurur. Seçilen ses sabit kalsın diye
buradaki wav dosyası ileride klon referansı (reference_wav_path) olarak kullanılacak.
"""
import html
import json
import os
import sys

import numpy as np
import soundfile as sf
from voxcpm import VoxCPM

METIN = ("Binlerce arı, tek bir lider olmadan yeni evini seçiyor. Kaşif arılar iki kilometreye kadar "
         "uçup dönüyor. Peki sence bu gerçek bir demokrasi mi?")
SESLER = [  # (dosya adı, Türkçe açıklama, modele giden stil komutu)
    ("01_sicak_derin_erkek", "Sıcak, derin erkek — belgesel anlatıcı",
     "Warm, deep adult male narrator voice, calm documentary pace"),
    ("02_genc_enerjik_erkek", "Genç, enerjik erkek — sosyal medya",
     "Young energetic male voice, upbeat and fast, social media style"),
    ("03_bilge_yasli_erkek", "Olgun, bilge yaşlı erkek",
     "Elderly wise man, slow, gentle and thoughtful storytelling"),
    ("04_sicak_kadin", "Sıcak, sakin kadın anlatıcı",
     "Warm calm adult female narrator, soft and clear documentary voice"),
    ("05_genc_enerjik_kadin", "Genç, enerjik kadın",
     "Young cheerful female voice, lively and bright, social media style"),
    ("06_gizemli_erkek", "Gizemli, alçak erkek — gerilim",
     "Low mysterious male voice, slow and suspenseful, almost whispering"),
    ("07_haber_spikeri_kadin", "Ciddi haber spikeri — kadın",
     "Professional female news anchor, serious, crisp and confident"),
    ("08_samimi_erkek", "Samimi, sohbet eden genç erkek",
     "Friendly casual young man talking to a friend, relaxed and natural"),
    ("09_sinema_fragmani", "Derin, dramatik — sinema fragmanı",
     "Epic deep movie trailer voice, dramatic and powerful"),
    ("10_masal_kadin", "Yumuşak, masal anlatan kadın",
     "Soft gentle female storyteller, bedtime story, slow and soothing"),
]
MODEL = "openbmb/VoxCPM2"
ADIM, CFG = 30, 2.0
ESIK_DB = 45   # konuşma ile sessiz kısım arası bundan azsa cızırtılı say
DENEME = 3
TURKCE = sys.argv[1:] == ["tr"]
KLASOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sesler_tr" if TURKCE else "sesler")


def temizlik_db(wav, sr):
    """Konuşma seviyesi ile sessiz kısımlar arasındaki fark (dB). Büyük = temiz."""
    f = int(0.02 * sr)
    db = 20 * np.log10(np.sqrt((wav[:len(wav) // f * f].reshape(-1, f) ** 2).mean(1)) + 1e-9)
    return float(np.percentile(db, 90) - np.percentile(db, 10))


assert temizlik_db(np.r_[np.full(4800, 0.3), np.full(4800, 0.0003)], 48000) > 55  # kendi kendine kontrol

if __name__ == "__main__":
    os.makedirs(KLASOR, exist_ok=True)
    model = VoxCPM.from_pretrained(MODEL, load_denoiser=False)
    sr = model.tts_model.sample_rate
    kayit = []
    for ad, aciklama, stil in SESLER:
        if TURKCE:
            stil = aciklama.replace(" — ", ", ") + " sesi, Türkçe"
        en_iyi = None
        for i in range(DENEME):
            wav = model.generate(text=f"({stil}){METIN}", cfg_value=CFG, inference_timesteps=ADIM)
            puan = temizlik_db(wav, sr)
            print(f"{ad} deneme {i + 1}: {puan:.0f} dB")
            if en_iyi is None or puan > en_iyi[1]:
                en_iyi = (wav, puan)
            if puan >= ESIK_DB:
                break
        sf.write(os.path.join(KLASOR, ad + ".wav"), en_iyi[0], sr)
        kayit.append({"dosya": ad + ".wav", "aciklama": aciklama, "stil": stil, "metin": METIN,
                      "temizlik_db": round(en_iyi[1])})

    with open(os.path.join(KLASOR, "sesler.json"), "w", encoding="utf-8") as f:
        json.dump(kayit, f, ensure_ascii=False, indent=2)

    satirlar = "".join(
        f'<li><b>{i + 1}. {html.escape(k["aciklama"])}</b> <small>({k["temizlik_db"]} dB)</small><br>'
        f'<audio controls preload="none" src="{k["dosya"]}"></audio></li>' for i, k in enumerate(kayit))
    with open(os.path.join(KLASOR, "index.html"), "w", encoding="utf-8") as f:
        f.write('<!doctype html><meta charset="utf-8"><title>Anlatıcı sesleri</title>'
                '<style>body{font:16px system-ui;max-width:640px;margin:2em auto}li{margin:1em 0}'
                f'audio{{width:100%}}</style><h1>Anlatıcı sesleri — {MODEL}</h1>'
                f'<p>Metin: {html.escape(METIN)}</p><p>Parantezdeki sayı temizlik: 45 dB üstü temiz.</p>'
                f'<ol style="padding-left:0;list-style:none">{satirlar}</ol>')
    print("Bitti:", os.path.join(KLASOR, "index.html"))
