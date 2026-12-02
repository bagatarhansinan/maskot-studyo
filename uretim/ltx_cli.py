"""LTX-Video 2B (distilled) donanım-uyarlamalı çevrimdışı I2V üretici.

Kullanıcının GPU VRAM ve RAM kapasitesine göre otomatik profil seçer:
- >=20 GB VRAM: T5 + LTX + VAE tamamı GPU'da (en yüksek hız).
- 7-19 GB VRAM: T5 GPU akışlı group_offload (CPU yerine ~8x hızlı) + prompt_embeds önbelleği + LTX GPU'da.
- <7 GB VRAM: T5 güvenli CPU bfloat16 + offload_to_cpu.
Çok sahneli toplu üretim (--batch-json) destekler: modeli 1 kez yükleyip tüm sahneleri art arda üretir.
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
LTX_REPO = ROOT / "motorlar" / "LTX-Video"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(LTX_REPO))
HF_HUB = Path.home() / ".cache" / "huggingface" / "hub"

from uretim.donanim import donanim_tespit, prompt_onbellek_yolu, torch_hiz_ac  # noqa: E402


def _snap_bul(repo_id: str) -> Path:
    kok = HF_HUB / ("models--" + repo_id.replace("/", "--")) / "snapshots"
    snaps = sorted((p for p in kok.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    if not snaps:
        raise FileNotFoundError(f"Yerel snapshot bulunamadı: {kok}")
    return snaps[0]


def _promptlari_kodla(istemler: list[str], te_snap: Path, t5_mod: str, use_stream: bool = False):
    """Eksik prompt gömmelerini tek seferde T5 ile kodlayıp diske önbellekler."""
    import torch

    sonuclar = {}
    eksikler = []
    for istem in dict.fromkeys(istemler):
        yol = prompt_onbellek_yolu(ROOT, "ltx_t5", istem)
        if yol.is_file() and yol.stat().st_size > 1024:
            try:
                veri = torch.load(yol, map_location="cpu", weights_only=True)
                sonuclar[istem] = (veri["embeds"], veri["mask"])
                continue
            except Exception:
                pass
        eksikler.append(istem)

    if not eksikler:
        print("LTX: prompt_embeds önbellekten yüklendi (T5 atlandı).", flush=True)
        return sonuclar

    from transformers import T5EncoderModel, T5Tokenizer

    tokenizer = T5Tokenizer.from_pretrained(str(te_snap / "tokenizer"), local_files_only=True)
    text_encoder = T5EncoderModel.from_pretrained(
        str(te_snap / "text_encoder"),
        torch_dtype=torch.bfloat16,
        low_cpu_mem_usage=True,
        local_files_only=True,
    )
    text_encoder.eval()

    hedef_cihaz = "cpu"
    if t5_mod == "gpu":
        text_encoder.to("cuda")
        hedef_cihaz = "cuda"
    elif t5_mod == "gpu_group":
        try:
            from diffusers.hooks import apply_group_offloading
            apply_group_offloading(
                text_encoder,
                onload_device=torch.device("cuda"),
                offload_device=torch.device("cpu"),
                offload_type="leaf_level",
                use_stream=bool(use_stream),
            )
            hedef_cihaz = "cuda"
        except Exception:
            hedef_cihaz = "cpu"

    with torch.no_grad():
        for istem in eksikler:
            tok = tokenizer(
                istem,
                padding="max_length",
                max_length=256,
                truncation=True,
                return_tensors="pt",
            )
            ids = tok.input_ids.to(hedef_cihaz)
            mask = tok.attention_mask.to(hedef_cihaz)
            embeds = text_encoder(ids, attention_mask=mask)[0].to(dtype=torch.bfloat16, device="cpu")
            mask_cpu = tok.attention_mask.cpu()
            sonuclar[istem] = (embeds, mask_cpu)
            yol = prompt_onbellek_yolu(ROOT, "ltx_t5", istem)
            try:
                torch.save({"embeds": embeds, "mask": mask_cpu}, yol)
            except OSError:
                pass

    del text_encoder, tokenizer
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return sonuclar


def main():
    p = argparse.ArgumentParser(description="LTX-Video 2B donanım-uyarlamalı I2V")
    p.add_argument("--resim", default="")
    p.add_argument("--istem", default="")
    p.add_argument("--cikti", default="")
    p.add_argument("--genislik", type=int, default=288)
    p.add_argument("--yukseklik", type=int, default=512)
    p.add_argument("--kare", type=int, default=49)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--tohum", type=int, default=42)
    p.add_argument("--batch-json", default="", help="Çok sahneli toplu iş JSON dosyası")
    args = p.parse_args()
    if int(args.tohum) < 0:
        import random
        args.tohum = random.randint(1, 2_147_483_647)

    t_load0 = time.time()
    import imageio
    import numpy as np
    import torch
    from ltx_video.inference import create_transformer, load_image_to_tensor_with_resize_and_crop
    from ltx_video.models.autoencoders.causal_video_autoencoder import CausalVideoAutoencoder
    from ltx_video.models.transformers.symmetric_patchifier import SymmetricPatchifier
    from ltx_video.pipelines.pipeline_ltx_video import ConditioningItem, LTXVideoPipeline
    from ltx_video.schedulers.rf import RectifiedFlowScheduler
    from safetensors import safe_open

    if not torch.cuda.is_available():
        raise RuntimeError("LTX-Video için CUDA GPU gerekli.")
    torch_hiz_ac()
    torch.cuda.reset_peak_memory_stats()

    profil = donanim_tespit(tazele=True)
    ltx_cfg = profil["ltx"]
    print(f"LTX profil: {profil['seviye']} ({profil['gpu_ad']}, {profil['vram_gb']} GB VRAM, t5={ltx_cfg['t5_mod']})", flush=True)

    if args.batch_json:
        isler = json.loads(Path(args.batch_json).read_text(encoding="utf-8"))
    else:
        if not (args.resim and args.istem and args.cikti):
            raise ValueError("--resim, --istem ve --cikti zorunlu.")
        isler = [{
            "resim": args.resim,
            "istem": args.istem.strip(),
            "cikti": args.cikti,
            "genislik": args.genislik,
            "yukseklik": args.yukseklik,
            "kare": args.kare,
            "fps": args.fps,
            "tohum": args.tohum,
        }]

    te_snap = _snap_bul("PixArt-alpha/PixArt-XL-2-1024-MS")
    ltx_snap = _snap_bul("Lightricks/LTX-Video")
    ckpt_path = ltx_snap / "ltxv-2b-0.9.6-distilled-04-25.safetensors"
    if not ckpt_path.is_file():
        raise FileNotFoundError(f"LTX ağırlık dosyası bulunamadı: {ckpt_path}")

    # 1) Tüm sahnelerin promptlarını tek seferde kodla (önbellek + GPU group offload)
    gommeler = _promptlari_kodla([j["istem"].strip() for j in isler], te_snap, ltx_cfg["t5_mod"], bool(ltx_cfg.get("use_stream", False)))

    # 2) LTX 2B transformer + VAE tek kez yükle
    with safe_open(str(ckpt_path), framework="pt") as f:
        meta = f.metadata() or {}
        allowed_steps = json.loads(meta.get("config", "{}")).get("allowed_inference_steps", None)

    vae = CausalVideoAutoencoder.from_pretrained(str(ckpt_path)).to(torch.bfloat16)
    transformer = create_transformer(str(ckpt_path), "bfloat16")
    scheduler = RectifiedFlowScheduler.from_pretrained(str(ckpt_path))
    patchifier = SymmetricPatchifier(patch_size=1)

    pipe = LTXVideoPipeline(
        transformer=transformer,
        patchifier=patchifier,
        text_encoder=None,
        tokenizer=None,
        scheduler=scheduler,
        vae=vae,
        prompt_enhancer_image_caption_model=None,
        prompt_enhancer_image_caption_processor=None,
        prompt_enhancer_llm_model=None,
        prompt_enhancer_llm_tokenizer=None,
        allowed_inference_steps=allowed_steps,
    )
    pipe = pipe.to("cuda")
    yukleme_sn = round(time.time() - t_load0, 1)

    t_gen0 = time.time()
    sonuclar = []
    for is_ in isler:
        w = max(64, (int(is_.get("genislik", 288)) // 32) * 32)
        h = max(64, (int(is_.get("yukseklik", 512)) // 32) * 32)
        ham_kare = max(9, min(161, int(is_.get("kare", 49))))
        kare = ((ham_kare - 1) // 8) * 8 + 1
        fps = max(12, min(30, int(is_.get("fps", 24))))
        tohum = int(is_.get("tohum", 42))
        if tohum < 0:
            tohum = int(time.time() * 1000) % 2_147_483_647
        pe, pm = gommeler[is_["istem"].strip()]
        img_tensor = load_image_to_tensor_with_resize_and_crop(is_["resim"], h, w)
        cond = [ConditioningItem(img_tensor, 0, 1.0)]

        with torch.no_grad():
            out = pipe(
                height=h,
                width=w,
                num_frames=kare,
                frame_rate=float(fps),
                prompt=None,
                negative_prompt=None,
                prompt_embeds=pe.to("cuda"),
                prompt_attention_mask=pm.to("cuda"),
                negative_prompt_embeds=torch.zeros_like(pe).to("cuda"),
                negative_prompt_attention_mask=pm.to("cuda"),
                guidance_scale=1.0,
                stg_scale=0.0,
                rescaling_scale=1.0,
                num_inference_steps=8,
                decode_timestep=0.05,
                decode_noise_scale=0.025,
                stochastic_sampling=True,
                conditioning_items=cond,
                generator=torch.Generator("cuda").manual_seed(tohum),
                offload_to_cpu=bool(ltx_cfg["pipe_offload"]),
                vae_per_channel_normalize=True,
                output_type="pt",
                is_video=True,
            ).images

        video = out[0].permute(1, 2, 3, 0).float().cpu().numpy()
        video = np.clip(video * 255.0, 0, 255).astype(np.uint8)
        out_path = Path(is_["cikti"]).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_mp4 = str(out_path) + ".tmp.mp4"
        with imageio.get_writer(tmp_mp4, fps=fps, codec="libx264", quality=8) as wr:
            for frame in video:
                wr.append_data(frame)
        os.replace(tmp_mp4, out_path)
        sonuclar.append({"dosya": str(out_path), "genislik": w, "yukseklik": h, "kare": kare})

    uretim_sn = round(time.time() - t_gen0, 1)
    peak_gb = round(torch.cuda.max_memory_allocated() / (1024 ** 3), 2)
    ozet = {
        **(sonuclar[0] if len(sonuclar) == 1 else {"dosyalar": sonuclar}),
        "profil": profil["seviye"],
        "yukleme_sn": yukleme_sn,
        "uretim_sn": uretim_sn,
        "toplam_sn": round(yukleme_sn + uretim_sn, 1),
        "tepe_vram_gb": peak_gb,
    }
    print("SONUC_JSON:" + json.dumps(ozet, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
