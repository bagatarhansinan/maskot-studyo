"""Wan 2.2 TI2V-5B ile görselden video üretimi.

Kullanım:
    python uretim/video.py resim.png "<hareket istemi>" cikti.mp4 [kare]
    python uretim/video.py --resim resim.png --istem "<hareket>" --cikti cikti.mp4 [--kare 49 --adim 20]

16 GB RAM + 8 GB ekran kartına sığsın diye iki aşama:
1) Alt süreçte metin kodlayıcı (~11 GB) işlemcide istemi kodlar, çıkışta bellek tamamen boşalır;
2) Video modeli (~10 GB) fp8 + blok bazlı offload ile ekran kartında çalışır.
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uretim.ortak import sonuc_yaz  # noqa: E402

MODEL = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
NEGATIF = "blurry, low quality, distorted, deformed, static, watermark, text, subtitles, jpeg artifacts"


def kare_gecerli_mi(kare):
    """Wan 2.2 kare sayısı 4k+1 olmalı (ör. 17, 33, 49, 81)."""
    return isinstance(kare, int) and kare >= 5 and (kare - 1) % 4 == 0


def _istemi_kodla(istem, gomme_yolu, negatif=NEGATIF):
    """1. aşama: yalnız UMT5 metin kodlayıcıyı CPU'da çalıştırıp gömmeleri diske yaz."""
    import torch
    from diffusers import WanImageToVideoPipeline

    try:
        kod = WanImageToVideoPipeline.from_pretrained(
            MODEL, transformer=None, vae=None, image_encoder=None, image_processor=None,
            dtype=torch.bfloat16, local_files_only=True,
        )
    except Exception:
        kod = WanImageToVideoPipeline.from_pretrained(
            MODEL, transformer=None, vae=None, image_encoder=None, image_processor=None,
            dtype=torch.bfloat16,
        )

    with torch.no_grad():
        pe, npe = kod.encode_prompt(istem, negatif, device=torch.device("cpu"), dtype=torch.bfloat16)
        torch.save((pe.cpu(), npe.cpu()), gomme_yolu)


def video_uret(resim_yolu, istem, cikti_yolu, kare=49, adim=20, rehber=5.0, fps=24,
               tohum=None, offload="group", genislik=None, yukseklik=None):
    """Görselden Wan 2.2 TI2V-5B video klibi üretip MP4 olarak kaydeder."""
    if not os.path.isfile(resim_yolu):
        raise FileNotFoundError(f"Kaynak görsel bulunamadı: {resim_yolu}")
    kare = int(kare)
    if not kare_gecerli_mi(kare):
        raise ValueError(f"Kare sayısı 4k+1 olmalı (ör. 33, 49, 81), verilen: {kare}")
    istem = (istem or "").strip() or "gentle cinematic camera motion, natural subtle movement"

    import torch
    from PIL import Image, ImageOps
    from diffusers import WanImageToVideoPipeline
    from diffusers.utils import export_to_video, load_image

    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="wan_istem_") as gecici:
        gomme = os.path.join(gecici, "istem.pt")
        subprocess.run([sys.executable, os.path.abspath(__file__), "--kodla", istem, gomme], check=True)
        # Gömmeler CUDA'ya alınır; CPU'da kalırsa transformer condition_embedder (type_as) tensörü CPU'ya çeker
        pe, npe = torch.load(gomme, map_location="cuda", weights_only=True)
        pe = pe.to(device="cuda", dtype=torch.bfloat16)
        npe = npe.to(device="cuda", dtype=torch.bfloat16)

    print(f"İstem kodlandı ({time.time() - t0:.0f} sn)", flush=True)

    try:
        pipe = WanImageToVideoPipeline.from_pretrained(
            MODEL, text_encoder=None, tokenizer=None, image_encoder=None, image_processor=None,
            dtype=torch.bfloat16, local_files_only=True,
        )
    except Exception:
        pipe = WanImageToVideoPipeline.from_pretrained(
            MODEL, text_encoder=None, tokenizer=None, image_encoder=None, image_processor=None,
            dtype=torch.bfloat16,
        )

    pipe.transformer.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=torch.bfloat16)
    if offload == "group":
        pipe.enable_group_offload(
            onload_device=torch.device("cuda"),
            offload_device=torch.device("cpu"),
            offload_type="block_level",
            num_blocks_per_group=1,
            use_stream=True,
            low_cpu_mem_usage=True,
        )
    else:
        pipe.enable_model_cpu_offload()
    pipe.vae.enable_tiling()

    resim = load_image(resim_yolu)
    if genislik and yukseklik:
        gen, yuk = (int(genislik) // 32) * 32, (int(yukseklik) // 32) * 32
    elif abs(resim.width - resim.height) <= 32:
        gen, yuk = (640, 640)
    else:
        gen, yuk = (480, 832) if resim.height > resim.width else (832, 480)
    resim = ImageOps.fit(resim, (gen, yuk), method=Image.Resampling.LANCZOS)

    jenerator = None
    if tohum is not None and int(tohum) >= 0:
        jenerator = torch.Generator("cuda").manual_seed(int(tohum))

    kareler = pipe(
        image=resim,
        prompt_embeds=pe,
        negative_prompt_embeds=npe,
        height=yuk,
        width=gen,
        num_frames=kare,
        num_inference_steps=int(adim),
        guidance_scale=float(rehber),
        generator=jenerator,
    ).frames[0]

    ust = os.path.dirname(os.path.abspath(cikti_yolu))
    if ust:
        os.makedirs(ust, exist_ok=True)
    export_to_video(kareler, cikti_yolu, fps=int(fps))

    sure = round(time.time() - t0, 1)
    sonuc = {
        "dosya": os.path.abspath(cikti_yolu),
        "genislik": gen,
        "yukseklik": yuk,
        "kare": kare,
        "fps": int(fps),
        "sure_sn": round(kare / float(fps), 2),
        "adim": int(adim),
        "uretim_sn": sure,
    }
    print(f"Video hazır: {cikti_yolu} ({gen}x{yuk}, {kare} kare, {sure} sn)", flush=True)
    return sonuc


def _argumanlari_oku(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--kodla":
        return argparse.Namespace(kodla=True, istem=argv[1], gomme=argv[2])
    if argv and not argv[0].startswith("-"):
        resim = argv[0]
        istem = argv[1]
        cikti = argv[2]
        kare = int(argv[3]) if len(argv) > 3 else 49
        return argparse.Namespace(
            kodla=False, resim=resim, istem=istem, cikti=cikti, kare=kare,
            adim=20, rehber=5.0, fps=24, tohum=-1, offload="group",
            genislik=None, yukseklik=None,
        )
    p = argparse.ArgumentParser(description="Wan 2.2 TI2V-5B görselden video üretici")
    p.add_argument("--resim", required=True)
    p.add_argument("--istem", required=True)
    p.add_argument("--cikti", required=True)
    p.add_argument("--kare", type=int, default=49)
    p.add_argument("--adim", type=int, default=20)
    p.add_argument("--rehber", type=float, default=5.0)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--tohum", type=int, default=-1)
    p.add_argument("--offload", choices=("group", "model"), default="group")
    p.add_argument("--genislik", type=int, default=None)
    p.add_argument("--yukseklik", type=int, default=None)
    args = p.parse_args(argv)
    args.kodla = False
    return args


if __name__ == "__main__":
    args = _argumanlari_oku()
    if args.kodla:
        _istemi_kodla(args.istem, args.gomme)
        sys.exit(0)
    bilgi = video_uret(
        resim_yolu=args.resim,
        istem=args.istem,
        cikti_yolu=args.cikti,
        kare=args.kare,
        adim=args.adim,
        rehber=args.rehber,
        fps=args.fps,
        tohum=args.tohum,
        offload=args.offload,
        genislik=args.genislik,
        yukseklik=args.yukseklik,
    )
    sonuc_yaz(bilgi)
