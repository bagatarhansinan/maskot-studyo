"""LongCat-Image-Dev ilk kare üretici (donanım-uyarlamalı FP8 + GPU akışlı group offload + prompt önbelleği).

- >=20 GB VRAM: Qwen2.5-VL + Transformer tam GPU'da BF16.
- 12-19 GB VRAM: Qwen2.5-VL GPU group offload + Transformer FP8 (~6 GB) sabit GPU'da.
- 7-11.5 GB VRAM (ör. RTX 4060 8 GB): Qwen2.5-VL GPU leaf-stream + Transformer FP8 + block-stream offload.
- <7 GB VRAM: Qwen2.5-VL CPU + Transformer FP8 + sequential offload.
"""
import argparse
import gc
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from uretim.donanim import (  # noqa: E402
    donanim_tespit,
    fp8_agirlik_sikistir,
    prompt_onbellek_yolu,
    torch_hiz_ac,
)

MODEL = "meituan-longcat/LongCat-Image-Dev"


def _yuvarla_16(deger):
    return max(256, (int(deger) // 16) * 16)


def _prompt_kodla(snap_dir: str, istem: str, te_mod: str, use_stream: bool = False):
    import torch
    from diffusers import LongCatImagePipeline

    yol = prompt_onbellek_yolu(ROOT, "longcat_qwen", istem)
    if yol.is_file() and yol.stat().st_size > 1024:
        try:
            veri = torch.load(yol, map_location="cpu", weights_only=True)
            print("LongCat: prompt_embeds önbellekten yüklendi (Qwen2.5-VL atlandı).", flush=True)
            return veri["pe"], veri["pt"], veri["ne"], veri["nt"]
        except Exception:
            pass

    te_pipe = LongCatImagePipeline.from_pretrained(
        snap_dir,
        transformer=None,
        vae=None,
        torch_dtype=torch.bfloat16,
        local_files_only=True,
        low_cpu_mem_usage=True,
    )
    if te_mod == "gpu":
        te_pipe.text_encoder.to("cuda")
    elif te_mod == "gpu_group":
        # Qwen2.5-VL'i 8 GB VRAM'de FP8 sıkıştırıp akışlı GPU offload ile ~15x hızlı çalıştır
        fp8_agirlik_sikistir(te_pipe.text_encoder)
        try:
            from diffusers.hooks import apply_group_offloading
            apply_group_offloading(
                te_pipe.text_encoder,
                onload_device=torch.device("cuda"),
                offload_device=torch.device("cpu"),
                offload_type="leaf_level",
                use_stream=bool(use_stream),
            )
        except Exception:
            pass

    with torch.no_grad():
        pe, pt = te_pipe.encode_prompt(prompt=istem)
        ne, nt = te_pipe.encode_prompt(prompt="")
        pe, pt = pe.to(dtype=torch.bfloat16, device="cpu"), pt.to(device="cpu")
        ne, nt = ne.to(dtype=torch.bfloat16, device="cpu"), nt.to(device="cpu")
    del te_pipe
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    try:
        torch.save({"pe": pe, "pt": pt, "ne": ne, "nt": nt}, yol)
    except OSError:
        pass
    return pe, pt, ne, nt


def main():
    p = argparse.ArgumentParser(description="LongCat-Image-Dev donanım-uyarlamalı görsel üretici")
    p.add_argument("--istem", required=True)
    p.add_argument("--cikti", required=True)
    p.add_argument("--genislik", type=int, default=576)
    p.add_argument("--yukseklik", type=int, default=1024)
    p.add_argument("--adim", type=int, default=20)
    p.add_argument("--rehber", type=float, default=4.5)
    p.add_argument("--tohum", type=int, default=42)
    p.add_argument("--dusuk-bellek", action="store_true", help="Daha küçük çözünürlük")
    args = p.parse_args()
    if int(args.tohum) < 0:
        import random
        args.tohum = random.randint(1, 2_147_483_647)

    import torch
    from diffusers import LongCatImagePipeline

    if not torch.cuda.is_available():
        raise RuntimeError("LongCat-Image-Dev için CUDA GPU gerekli.")
    torch_hiz_ac()
    torch.cuda.reset_peak_memory_stats()

    profil = donanim_tespit(tazele=True)
    lc_cfg = profil["longcat"]
    print(f"LongCat profil: {profil['seviye']} ({profil['gpu_ad']}, {profil['vram_gb']} GB VRAM, mod={lc_cfg['transformer_mod']})", flush=True)

    gen = _yuvarla_16(448 if args.dusuk_bellek else args.genislik)
    yuk = _yuvarla_16(768 if args.dusuk_bellek else args.yukseklik)

    hf_hub = Path.home() / ".cache" / "huggingface" / "hub"
    kok = hf_hub / ("models--" + MODEL.replace("/", "--")) / "snapshots"
    snaps = sorted((p for p in kok.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    if not snaps:
        raise FileNotFoundError(f"LongCat yerel snapshot bulunamadı: {kok}")
    snap_dir = str(snaps[0])

    # 1) Metin kodlama (önbellek + GPU akışlı FP8)
    t_load0 = time.time()
    prompt_embeds, prompt_text_ids, neg_embeds, neg_text_ids = _prompt_kodla(
        snap_dir, args.istem.strip(), lc_cfg["te_mod"], bool(lc_cfg.get("use_stream", False))
    )

    # 2) Transformer + VAE (donanıma göre tam GPU / FP8 sabit GPU / FP8 block-stream)
    pipe = LongCatImagePipeline.from_pretrained(
        snap_dir,
        text_encoder=None,
        tokenizer=None,
        text_processor=None,
        torch_dtype=torch.bfloat16,
        local_files_only=True,
        low_cpu_mem_usage=True,
    )
    fp8_katman = 0
    if lc_cfg["fp8"]:
        fp8_katman = fp8_agirlik_sikistir(pipe.transformer)
        print(f"LongCat: {fp8_katman} Linear katman FP8 sıkıştırıldı (~%50 RAM/VRAM tasarrufu).", flush=True)

    t_mod = lc_cfg["transformer_mod"]
    if t_mod in ("gpu", "gpu_fp8"):
        pipe.to("cuda")
    elif t_mod == "gpu_fp8_group":
        from diffusers.hooks import apply_group_offloading
        apply_group_offloading(
            pipe.transformer,
            onload_device=torch.device("cuda"),
            offload_device=torch.device("cpu"),
            offload_type="block_level",
            num_blocks_per_group=max(2, int(lc_cfg.get("blok_grubu", 4))),
            use_stream=bool(lc_cfg.get("use_stream", False)),
        )
        pipe.vae.to("cuda")
    else:
        pipe.enable_sequential_cpu_offload()

    if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()

    _pe_gpu = prompt_embeds.to("cuda")
    _pt_gpu = prompt_text_ids.to("cuda")
    _ne_gpu = neg_embeds.to("cuda")
    _nt_gpu = neg_text_ids.to("cuda")

    def _encode_cached(prompt=None, num_images_per_prompt=1, prompt_embeds=None):
        if prompt_embeds is not None and prompt_embeds.data_ptr() == _ne_gpu.data_ptr():
            return _ne_gpu, _nt_gpu
        return _pe_gpu, _pt_gpu

    pipe.encode_prompt = _encode_cached
    yukleme_sn = round(time.time() - t_load0, 1)

    t_gen0 = time.time()
    with torch.no_grad():
        out = pipe(
            prompt=None,
            negative_prompt=None,
            prompt_embeds=_pe_gpu,
            negative_prompt_embeds=_ne_gpu,
            width=gen,
            height=yuk,
            num_inference_steps=int(args.adim),
            guidance_scale=float(args.rehber),
            enable_prompt_rewrite=False,
            generator=torch.Generator("cpu").manual_seed(int(args.tohum)),
        )
    resim = out.images[0]
    cikti = Path(args.cikti).resolve()
    cikti.parent.mkdir(parents=True, exist_ok=True)
    resim.save(cikti)

    uretim_sn = round(time.time() - t_gen0, 1)
    peak_gb = round(torch.cuda.max_memory_allocated() / (1024 ** 3), 2)
    sonuc = {
        "dosya": str(cikti),
        "genislik": gen,
        "yukseklik": yuk,
        "adim": int(args.adim),
        "profil": profil["seviye"],
        "fp8_katman": fp8_katman,
        "yukleme_sn": yukleme_sn,
        "uretim_sn": uretim_sn,
        "toplam_sn": round(yukleme_sn + uretim_sn, 1),
        "tepe_vram_gb": peak_gb,
    }
    print("SONUC_JSON:" + json.dumps(sonuc, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
