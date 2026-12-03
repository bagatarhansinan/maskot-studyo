"""Uzun videonun kelime zamanlı transkriptini çıkarır (faster-whisper; ayrı süreç → iş bitince VRAM boşalır).

Kullanım: python uretim/shorts.py girdi.mp4 transkript.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uretim.montaj import kelime_zamanlari  # noqa: E402

if __name__ == "__main__":
    girdi, cikti = sys.argv[1], sys.argv[2]
    print("Konuşma yazıya dökülüyor (faster-whisper)...", flush=True)
    kelimeler = kelime_zamanlari(girdi)  # ffmpeg sesi doğrudan videodan çözer
    with open(cikti + ".tmp", "w", encoding="utf-8") as f:
        json.dump(kelimeler, f, ensure_ascii=False)
    os.replace(cikti + ".tmp", cikti)
    print(f"Transkript hazır: {len(kelimeler)} kelime", flush=True)
