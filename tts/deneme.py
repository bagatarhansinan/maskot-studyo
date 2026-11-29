"""VoxCPM2 Türkçe deneme: tts/deneme.wav yazar, süreyi ve en yüksek VRAM'i gösterir."""
import os
import time

import soundfile as sf
import torch
from voxcpm import VoxCPM

METIN = ("(Warm, deep adult male narrator voice, calm documentary pace)"
         "Binlerce arı, tek bir lider olmadan yeni evini seçiyor. Kaşif arılar 2 kilometreye kadar "
         "uçup dönüyor ve buldukları yeri dansla anlatıyor. Peki sence bu gerçek bir demokrasi mi?")
CIKTI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deneme.wav")

model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
torch.cuda.reset_peak_memory_stats()
t0 = time.time()
wav = model.generate(text=METIN, cfg_value=2.0, inference_timesteps=10)
sure = time.time() - t0
sr = model.tts_model.sample_rate
sf.write(CIKTI, wav, sr)

uzunluk = len(wav) / sr
assert uzunluk > 3, f"Ses çok kısa çıktı: {uzunluk:.1f} sn"
print(f"Ses: {uzunluk:.1f} sn, üretim: {sure:.1f} sn (gerçek zamanın {sure / uzunluk:.2f} katı)")
print(f"En yüksek VRAM: {torch.cuda.max_memory_allocated() / 2**30:.2f} GB")
print(f"Dosya: {CIKTI}")
