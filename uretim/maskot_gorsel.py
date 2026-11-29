"""Karma sahneler için orijinal pozları değiştirmeden şeffaf katman üretir."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def maskot_katmani(kaynak):
    yol = Path(kaynak).resolve()
    return _katman_png(str(yol), yol.stat().st_mtime_ns)


@lru_cache(maxsize=32)
def _katman_png(yol, _degisim):
    with Image.open(yol) as kaynak:
        resim = kaynak.convert("RGBA")
    resim.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    genislik, yukseklik = resim.size
    alfa = resim.getchannel("A")
    if alfa.getextrema() == (255, 255):
        rgb = np.asarray(resim, dtype=np.int16)[:, :, :3]
        k = max(1, min(genislik, yukseklik) // 20)
        koseler = np.concatenate([a.reshape(-1, 3) for a in
                                  (rgb[:k, :k], rgb[:k, -k:], rgb[-k:, :k], rgb[-k:, -k:])])
        arka_plan = np.median(koseler, axis=0)
        yakin = np.max(np.abs(rgb - arka_plan), axis=2) <= 38
        # Sadece dış kenarla bağlantılı rengi sil. Karakterin içindeki krem bölgeler kalır.
        dis = Image.new("L", (genislik + 2, yukseklik + 2), 255)
        dis.paste(Image.fromarray(yakin.astype(np.uint8) * 255), (1, 1))
        ImageDraw.floodfill(dis, (0, 0), 128)
        zemin = np.asarray(dis)[1:-1, 1:-1] == 128
        if .08 < zemin.mean() < .98:
            alfa = Image.fromarray((~zemin).astype(np.uint8) * 255)
            alfa = alfa.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.65))
            resim.putalpha(alfa)
    sinir = alfa.getbbox()
    if sinir:
        x1, y1, x2, y2 = sinir
        resim = resim.crop((max(0, x1 - 8), max(0, y1 - 8), min(genislik, x2 + 8), min(yukseklik, y2 + 8)))
    tampon = BytesIO()
    resim.save(tampon, format="PNG")
    return tampon.getvalue()
