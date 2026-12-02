"""FLUX.2 klein 4B ile görsel üretimi.

Kullanım:
    python uretim/gorsel.py "<istem>" cikti.png [genislik yukseklik]
    python uretim/gorsel.py --istem "<istem>" --cikti cikti.png [--genislik 768 --yukseklik 1344 --adim 4 --tohum 42]

Ayrı süreç olarak çalışır; bitince belleğin tamamı boşalır (16 GB RAM, 8 GB ekran kartı).
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uretim.ortak import sonuc_yaz  # noqa: E402

MODEL = "black-forest-labs/FLUX.2-klein-4B"


def _yuvarla_16(deger):
    return max(64, (int(deger) // 16) * 16)


def gorsel_uret(istem, cikti_yolu, genislik=768, yukseklik=1344, adim=4, rehber=1.0, tohum=None, referans=None):
    """FLUX.2 klein 4B ile görsel üretip PNG olarak kaydeder."""
    istem = (istem or "").strip()
    if not istem:
        raise ValueError("Görsel istemi boş.")

    import torch
    from diffusers import Flux2KleinPipeline
    from uretim.donanim import donanim_tespit, torch_hiz_ac

    torch_hiz_ac()
    profil = donanim_tespit(tazele=True)
    gen = _yuvarla_16(genislik)
    yuk = _yuvarla_16(yukseklik)
    tohum = int(time.time()) if tohum is None or int(tohum) < 0 else int(tohum)
    t0 = time.time()

    try:
        pipe = Flux2KleinPipeline.from_pretrained(MODEL, dtype=torch.bfloat16, local_files_only=True)
    except Exception:
        pipe = Flux2KleinPipeline.from_pretrained(MODEL, dtype=torch.bfloat16)

    off = profil["flux"]["offload"]
    if off == "yok":
        pipe.to("cuda")
    elif off == "sequential":
        pipe.enable_sequential_cpu_offload()
    else:
        pipe.enable_model_cpu_offload()
    from PIL import Image
    ref = Image.open(referans).convert("RGB") if referans else None  # aynı karakteri korumak için
    resim = pipe(
        image=ref,
        prompt=istem,
        width=gen,
        height=yuk,
        num_inference_steps=int(adim),
        guidance_scale=float(rehber),
        generator=torch.Generator("cpu").manual_seed(tohum),
    ).images[0]

    ust = os.path.dirname(os.path.abspath(cikti_yolu))
    if ust:
        os.makedirs(ust, exist_ok=True)
    resim.save(cikti_yolu)

    sure = round(time.time() - t0, 1)
    sonuc = {
        "dosya": os.path.abspath(cikti_yolu),
        "genislik": gen,
        "yukseklik": yuk,
        "adim": int(adim),
        "tohum": tohum,
        "uretim_sn": sure,
    }
    print(f"Görsel hazır: {cikti_yolu} ({gen}x{yuk}, {sure} sn)", flush=True)
    return sonuc


def _argumanlari_oku(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and not argv[0].startswith("-"):
        istem = argv[0]
        cikti = argv[1]
        gen = int(argv[2]) if len(argv) > 2 else 768
        yuk = int(argv[3]) if len(argv) > 3 else 1344
        return argparse.Namespace(istem=istem, cikti=cikti, genislik=gen, yukseklik=yuk,
                                  adim=4, rehber=1.0, tohum=-1)
    p = argparse.ArgumentParser(description="FLUX.2 klein 4B görsel üretici")
    p.add_argument("--istem", required=True, help="İngilizce/Türkçe sahne tarifi")
    p.add_argument("--cikti", required=True, help="Çıktı PNG yolu")
    p.add_argument("--genislik", type=int, default=768)
    p.add_argument("--yukseklik", type=int, default=1344)
    p.add_argument("--adim", type=int, default=4)
    p.add_argument("--rehber", type=float, default=1.0)
    p.add_argument("--tohum", type=int, default=-1)
    p.add_argument("--referans", default=None, help="Karakter referans görseli")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _argumanlari_oku()
    bilgi = gorsel_uret(
        istem=args.istem,
        cikti_yolu=args.cikti,
        genislik=args.genislik,
        yukseklik=args.yukseklik,
        adim=args.adim,
        rehber=args.rehber,
        tohum=args.tohum,
        referans=getattr(args, "referans", None),
    )
    sonuc_yaz(bilgi)
