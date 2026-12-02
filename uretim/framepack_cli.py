"""FramePack headless I2V üretici (donanım-uyarlamalı FP8 + SageAttention + dinamik VRAM koruma + prompt önbelleği).

- >=24 GB VRAM: High-VRAM tam GPU modu.
- 12-19 GB VRAM: Düşük koruma payı + gerekirse FP8 + SageAttention.
- 7-11.5 GB VRAM / 16 GB RAM (ör. RTX 4060 8 GB): Pure-PyTorch FP8 ağırlık sıkıştırma (24.5 GB -> 12.2 GB RAM,
  Windows SSD pagefile darboğazını keser) + preserved_memory_gb=3.2 + SageAttention + TeaCache + TF32.
- <7 GB VRAM: FP8 + yüksek koruma payı + tiled VAE.
"""
import argparse
import gc
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FP_REPO = ROOT / "motorlar" / "FramePack"
os.environ["HF_HOME"] = str((FP_REPO / "hf_download").resolve())
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(FP_REPO))

from uretim.donanim import (  # noqa: E402
    donanim_tespit,
    fp8_agirlik_sikistir,
    prompt_onbellek_yolu,
    torch_hiz_ac,
)


def _fp_snap(repo_id: str) -> str:
    kok = FP_REPO / "hf_download" / "hub" / ("models--" + repo_id.replace("/", "--")) / "snapshots"
    snaps = sorted((p for p in kok.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    if not snaps:
        raise FileNotFoundError(f"FramePack yerel modeli eksik: {kok}")
    return str(snaps[0])


def main():
    p = argparse.ArgumentParser(description="FramePack donanım-uyarlamalı headless I2V")
    p.add_argument("--resim", required=True)
    p.add_argument("--istem", required=True)
    p.add_argument("--cikti", required=True)
    p.add_argument("--sure", type=float, default=1.0, help="Hedef klip süresi (sn, min 1.0)")
    p.add_argument("--adim", type=int, default=16, help="Örnekleme adımı (8-35)")
    p.add_argument("--gs", type=float, default=10.0, help="Distilled CFG Scale (1-20, varsayılan 10.0)")
    p.add_argument("--tohum", type=int, default=42, help="Seed (-1 ise rastgele)")
    p.add_argument("--bellek-koru-gb", type=float, default=-1.0, help="<0 ise donanıma göre otomatik")
    p.add_argument("--teacache", action=argparse.BooleanOptionalAction, default=True, help="TeaCache hızlandırma")
    p.add_argument("--crf", type=int, default=18, help="MP4 kalitesi CRF (14-24, düşük=daha keskin)")
    args = p.parse_args()
    if int(args.tohum) < 0:
        import random
        args.tohum = random.randint(1, 2_147_483_647)

    t_load0 = time.time()
    import numpy as np
    import torch
    from PIL import Image
    from diffusers import AutoencoderKLHunyuanVideo
    from transformers import (
        CLIPTextModel,
        CLIPTokenizer,
        LlamaModel,
        LlamaTokenizerFast,
        SiglipImageProcessor,
        SiglipVisionModel,
    )
    from diffusers_helper.bucket_tools import find_nearest_bucket
    from diffusers_helper.clip_vision import hf_clip_vision_encode
    from diffusers_helper.hunyuan import encode_prompt_conds, vae_decode, vae_encode
    from diffusers_helper.memory import (
        DynamicSwapInstaller,
        fake_diffusers_current_device,
        get_cuda_free_memory_gb,
        gpu,
        load_model_as_complete,
        move_model_to_device_with_memory_preservation,
        offload_model_from_device_for_memory_preservation,
        unload_complete_models,
    )
    from diffusers_helper.models.hunyuan_video_packed import HunyuanVideoTransformer3DModelPacked
    from diffusers_helper.pipelines.k_diffusion_hunyuan import sample_hunyuan
    from diffusers_helper.utils import (
        crop_or_pad_yield_mask,
        resize_and_center_crop,
        save_bcthw_as_mp4,
        soft_append_bcthw,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("FramePack için CUDA GPU gerekli.")
    torch_hiz_ac()
    torch.cuda.reset_peak_memory_stats()

    profil = donanim_tespit(tazele=True)
    fp_cfg = profil["framepack"]
    free_mem_gb = get_cuda_free_memory_gb(gpu)
    high_vram = bool(fp_cfg["high_vram"]) or (free_mem_gb > 24.0)
    koru_gb = float(args.bellek_koru_gb) if args.bellek_koru_gb > 0 else float(fp_cfg["preserved_memory_gb"])
    print(
        f"FramePack profil: {profil['seviye']} ({profil['gpu_ad']}, {profil['vram_gb']} GB VRAM, "
        f"free={free_mem_gb:.2f} GB, koru={koru_gb} GB, fp8={fp_cfg['fp8']})",
        flush=True,
    )

    hy_dir = _fp_snap("hunyuanvideo-community/HunyuanVideo")
    redux_dir = _fp_snap("lllyasviel/flux_redux_bfl")
    fp_dir = _fp_snap("lllyasviel/FramePackI2V_HY")
    kw = {"local_files_only": True}

    with torch.no_grad():
        # 1) Metin kodlama (önbellekli; eksikse Llama+CLIP kodlayıp hemen serbest bırak)
        p_yol = prompt_onbellek_yolu(ROOT, "framepack_hy", args.istem.strip())
        if p_yol.is_file() and p_yol.stat().st_size > 1024:
            veri = torch.load(p_yol, map_location="cpu", weights_only=True)
            llama_vec, llama_attention_mask = veri["lv"], veri["lm"]
            clip_l_pooler = veri["cp"]
            llama_vec_n, llama_attention_mask_n = torch.zeros_like(llama_vec), torch.ones_like(llama_attention_mask)
            clip_l_pooler_n = torch.zeros_like(clip_l_pooler)
            print("FramePack: prompt_embeds önbellekten yüklendi (Llama+CLIP atlandı).", flush=True)
        else:
            text_encoder = LlamaModel.from_pretrained(hy_dir, subfolder="text_encoder", torch_dtype=torch.float16, low_cpu_mem_usage=True, **kw).cpu()
            text_encoder_2 = CLIPTextModel.from_pretrained(hy_dir, subfolder="text_encoder_2", torch_dtype=torch.float16, low_cpu_mem_usage=True, **kw).cpu()
            tokenizer = LlamaTokenizerFast.from_pretrained(hy_dir, subfolder="tokenizer", **kw)
            tokenizer_2 = CLIPTokenizer.from_pretrained(hy_dir, subfolder="tokenizer_2", **kw)
            text_encoder.eval(); text_encoder.requires_grad_(False)
            text_encoder_2.eval(); text_encoder_2.requires_grad_(False)
            if not high_vram:
                DynamicSwapInstaller.install_model(text_encoder, device=gpu)
                fake_diffusers_current_device(text_encoder, gpu)
                load_model_as_complete(text_encoder_2, target_device=gpu)
            else:
                text_encoder.to(gpu); text_encoder_2.to(gpu)

            llama_vec, clip_l_pooler = encode_prompt_conds(args.istem, text_encoder, text_encoder_2, tokenizer, tokenizer_2)
            llama_vec_n, clip_l_pooler_n = torch.zeros_like(llama_vec), torch.zeros_like(clip_l_pooler)
            llama_vec, llama_attention_mask = crop_or_pad_yield_mask(llama_vec, length=512)
            llama_vec_n, llama_attention_mask_n = crop_or_pad_yield_mask(llama_vec_n, length=512)
            llama_vec = llama_vec.cpu(); llama_attention_mask = llama_attention_mask.cpu()
            llama_vec_n = llama_vec_n.cpu(); llama_attention_mask_n = llama_attention_mask_n.cpu()
            clip_l_pooler = clip_l_pooler.cpu(); clip_l_pooler_n = clip_l_pooler_n.cpu()
            try:
                torch.save({"lv": llama_vec, "lm": llama_attention_mask, "cp": clip_l_pooler}, p_yol)
            except OSError:
                pass
            unload_complete_models(text_encoder, text_encoder_2)
            del text_encoder, text_encoder_2, tokenizer, tokenizer_2
            gc.collect()
            torch.cuda.empty_cache()

        # 2) Görsel + VAE + SigLIP kodlama -> SigLIP'i RAM'den sil
        input_image = np.array(Image.open(args.resim).convert("RGB"))
        H, W, _ = input_image.shape
        height, width = find_nearest_bucket(H, W, resolution=640)
        input_image_np = resize_and_center_crop(input_image, target_width=width, target_height=height)
        input_image_pt = torch.from_numpy(input_image_np).float() / 127.5 - 1
        input_image_pt = input_image_pt.permute(2, 0, 1)[None, :, None]

        vae = AutoencoderKLHunyuanVideo.from_pretrained(hy_dir, subfolder="vae", torch_dtype=torch.float16, low_cpu_mem_usage=True, **kw).cpu()
        vae.eval(); vae.requires_grad_(False)
        if not high_vram:
            vae.enable_slicing(); vae.enable_tiling()
            load_model_as_complete(vae, target_device=gpu)
        else:
            vae.to(gpu)
        start_latent = vae_encode(input_image_pt, vae).cpu()
        unload_complete_models(vae)

        feature_extractor = SiglipImageProcessor.from_pretrained(redux_dir, subfolder="feature_extractor", **kw)
        image_encoder = SiglipVisionModel.from_pretrained(redux_dir, subfolder="image_encoder", torch_dtype=torch.float16, low_cpu_mem_usage=True, **kw).cpu()
        image_encoder.eval(); image_encoder.requires_grad_(False)
        if not high_vram:
            load_model_as_complete(image_encoder, target_device=gpu)
        else:
            image_encoder.to(gpu)
        image_encoder_last_hidden_state = hf_clip_vision_encode(input_image_np, feature_extractor, image_encoder).last_hidden_state.cpu()
        unload_complete_models(image_encoder)
        del image_encoder, feature_extractor
        gc.collect()
        torch.cuda.empty_cache()

        # 3) Transformer yükle + düşük RAM/VRAM profillerinde FP8 ağırlık sıkıştırma (24.5 GB -> 12.2 GB RAM!)
        transformer = HunyuanVideoTransformer3DModelPacked.from_pretrained(fp_dir, torch_dtype=torch.bfloat16, low_cpu_mem_usage=True, **kw).cpu()
        transformer.eval(); transformer.requires_grad_(False)
        transformer.high_quality_fp32_output_for_inference = True
        fp8_katman = 0
        if fp_cfg["fp8"]:
            fp8_katman = fp8_agirlik_sikistir(transformer)
            gc.collect()
            print(f"FramePack: {fp8_katman} Linear katman FP8 sıkıştırıldı (~%50 RAM/PCIe tasarrufu).", flush=True)

        if not high_vram:
            DynamicSwapInstaller.install_model(transformer, device=gpu)
        else:
            transformer.to(gpu)

        yukleme_sn = round(time.time() - t_load0, 1)
        t_gen0 = time.time()

        llama_vec = llama_vec.to(device=gpu, dtype=torch.bfloat16)
        llama_attention_mask = llama_attention_mask.to(device=gpu)
        llama_vec_n = llama_vec_n.to(device=gpu, dtype=torch.bfloat16)
        llama_attention_mask_n = llama_attention_mask_n.to(device=gpu)
        clip_l_pooler = clip_l_pooler.to(device=gpu, dtype=torch.bfloat16)
        clip_l_pooler_n = clip_l_pooler_n.to(device=gpu, dtype=torch.bfloat16)
        image_encoder_last_hidden_state = image_encoder_last_hidden_state.to(device=gpu, dtype=torch.bfloat16)

        latent_window_size = 9
        total_latent_sections = int(max(round((max(1.0, args.sure) * 30.0) / (latent_window_size * 4)), 1))
        rnd = torch.Generator("cpu").manual_seed(int(args.tohum))
        num_frames = latent_window_size * 4 - 3
        history_latents = torch.zeros(size=(1, 16, 1 + 2 + 16, height // 8, width // 8), dtype=torch.float32).cpu()
        history_pixels = None
        total_generated_latent_frames = 0
        latent_paddings = list(reversed(range(total_latent_sections)))

        for latent_padding in latent_paddings:
            is_last_section = latent_padding == 0
            latent_padding_size = latent_padding * latent_window_size
            indices = torch.arange(0, sum([1, latent_padding_size, latent_window_size, 1, 2, 16])).unsqueeze(0)
            clean_latent_indices_pre, _, latent_indices, clean_latent_indices_post, clean_latent_2x_indices, clean_latent_4x_indices = indices.split(
                [1, latent_padding_size, latent_window_size, 1, 2, 16], dim=1
            )
            clean_latent_indices = torch.cat([clean_latent_indices_pre, clean_latent_indices_post], dim=1)
            clean_latents_pre = start_latent.to(history_latents)
            clean_latents_post, clean_latents_2x, clean_latents_4x = history_latents[:, :, :1 + 2 + 16, :, :].split([1, 2, 16], dim=2)
            clean_latents = torch.cat([clean_latents_pre, clean_latents_post], dim=2)

            if not high_vram:
                unload_complete_models()
                move_model_to_device_with_memory_preservation(transformer, target_device=gpu, preserved_memory_gb=koru_gb)
            transformer.initialize_teacache(enable_teacache=bool(args.teacache), num_steps=int(args.adim))

            def _cb(d):
                cur = d["i"] + 1
                if cur == 1 or cur % 4 == 0 or cur == int(args.adim):
                    print(f"FramePack adım {cur}/{args.adim}", flush=True)

            generated_latents = sample_hunyuan(
                transformer=transformer,
                sampler="unipc",
                width=width,
                height=height,
                frames=num_frames,
                real_guidance_scale=1.0,
                distilled_guidance_scale=float(args.gs),
                guidance_rescale=0.0,
                num_inference_steps=int(args.adim),
                generator=rnd,
                prompt_embeds=llama_vec,
                prompt_embeds_mask=llama_attention_mask,
                prompt_poolers=clip_l_pooler,
                negative_prompt_embeds=llama_vec_n,
                negative_prompt_embeds_mask=llama_attention_mask_n,
                negative_prompt_poolers=clip_l_pooler_n,
                device=gpu,
                dtype=torch.bfloat16,
                image_embeddings=image_encoder_last_hidden_state,
                latent_indices=latent_indices,
                clean_latents=clean_latents,
                clean_latent_indices=clean_latent_indices,
                clean_latents_2x=clean_latents_2x,
                clean_latent_2x_indices=clean_latent_2x_indices,
                clean_latents_4x=clean_latents_4x,
                clean_latent_4x_indices=clean_latent_4x_indices,
                callback=_cb,
            )
            if is_last_section:
                generated_latents = torch.cat([start_latent.to(generated_latents), generated_latents], dim=2)
            total_generated_latent_frames += int(generated_latents.shape[2])
            history_latents = torch.cat([generated_latents.to(history_latents), history_latents], dim=2)

            if not high_vram:
                offload_model_from_device_for_memory_preservation(transformer, target_device=gpu, preserved_memory_gb=8)
                load_model_as_complete(vae, target_device=gpu)

            real_history_latents = history_latents[:, :, :total_generated_latent_frames, :, :]
            if history_pixels is None:
                history_pixels = vae_decode(real_history_latents, vae).cpu()
            else:
                section_latent_frames = (latent_window_size * 2 + 1) if is_last_section else (latent_window_size * 2)
                overlapped_frames = latent_window_size * 4 - 3
                current_pixels = vae_decode(real_history_latents[:, :, :section_latent_frames], vae).cpu()
                history_pixels = soft_append_bcthw(current_pixels, history_pixels, overlapped_frames)

            if not high_vram:
                unload_complete_models()

    out_path = Path(args.cikti).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_mp4 = str(out_path) + ".tmp.mp4"
    save_bcthw_as_mp4(history_pixels, tmp_mp4, fps=30, crf=max(12, min(28, int(args.crf))))
    os.replace(tmp_mp4, out_path)

    uretim_sn = round(time.time() - t_gen0, 1)
    peak_gb = round(torch.cuda.max_memory_allocated() / (1024 ** 3), 2)
    sonuc = {
        "dosya": str(out_path),
        "genislik": int(width),
        "yukseklik": int(height),
        "adim": int(args.adim),
        "gs": float(args.gs),
        "tohum": int(args.tohum),
        "teacache": bool(args.teacache),
        "crf": int(args.crf),
        "bolum": int(total_latent_sections),
        "profil": profil["seviye"],
        "fp8_katman": fp8_katman,
        "koru_gb": koru_gb,
        "yukleme_sn": yukleme_sn,
        "uretim_sn": uretim_sn,
        "toplam_sn": round(yukleme_sn + uretim_sn, 1),
        "tepe_vram_gb": peak_gb,
    }
    print("SONUC_JSON:" + json.dumps(sonuc, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
