"""Wan 2.2 TI2V-5B ile görselden video üretimi (Apache-2.0).

Kullanım:
    python uretim/video.py resim.png "<hareket istemi>" cikti.mp4 [kare]
    python uretim/video.py --resim resim.png --istem "<hareket>" --cikti cikti.mp4 [--kare 49 --adim 20]
    python uretim/video.py --kodla istemler.json      # istemleri önceden kodlayıp önbelleğe yazar
    python uretim/video.py --toplu isler.json         # birden çok sahne, tek model yüklemesi

16 GB RAM + 8 GB ekran kartına sığsın diye iki aşama:
1) Alt süreçte metin kodlayıcı (~11 GB) işlemcide istemleri kodlar, çıkışta bellek tamamen boşalır.
   Gömmeler cikti/.prompt_onbellek altında saklanır; aynı istem (ve sabit negatif istem) bir daha kodlanmaz.
2) Video modeli (~10 GB) fp8 + blok bazlı offload ile ekran kartında çalışır.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from uretim.donanim import donanim_tespit, prompt_onbellek_yolu, wan_bellek_modu  # noqa: E402
from uretim.ortak import sonuc_yaz  # noqa: E402

MODEL = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
# Wan 2.2'nin resmî negatif istemi (wan/configs/shared_config.py) + kısa İngilizce ek; UMT5 çok dillidir
NEGATIF = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，"
           "丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，"
           "静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走, "
           "blurry, distorted, deformed hands, extra hands, watermark, text, subtitles")
METIN_UZUNLUK = 512  # Wan'ın eğitimdeki metin uzunluğu (pipeline varsayılanı)
# Turbo: FastWan2.2-TI2V-5B (Apache-2.0, DMD ile damıtılmış dönüştürücü); VAE, metin kodlayıcı Wan'dan
TURBO_MODEL = "FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers"
TURBO_ADIMLAR = (1000, 757, 522)  # model kartındaki --dmd-denoising-steps


def turbo_var():
    """FastWan dönüştürücüsü yerel önbellekte mi (indirme yapmaz)."""
    from huggingface_hub import try_to_load_from_cache
    return isinstance(try_to_load_from_cache(TURBO_MODEL, "transformer/diffusion_pytorch_model.safetensors"), str)


class DmdZamanlayici:
    """FastWan DMD örnekleyicisi (FastVideo DmdDenoisingStage ile aynı): her adımda temiz kare tahmini
    x0 = x_t - sigma*v; son adım değilse taze gürültüyle bir sonraki sigma'ya yeniden gürültülenir. sigma = t/1000."""
    order = 1

    def __init__(self, adimlar=TURBO_ADIMLAR):
        from types import SimpleNamespace
        self.adimlar = tuple(adimlar)
        self.config = SimpleNamespace(num_train_timesteps=1000)
        self.generator = None
        self.timesteps = None

    def set_timesteps(self, num_inference_steps=None, device=None, **_):
        import torch
        self.timesteps = torch.tensor(self.adimlar, dtype=torch.float32, device=device)

    def step(self, model_output, timestep, sample, return_dict=False, **_):
        import torch
        from diffusers.utils.torch_utils import randn_tensor
        i = int((self.timesteps - float(timestep)).abs().argmin())
        x0 = sample.float() - (float(timestep) / 1000.0) * model_output.float()
        if i + 1 < len(self.timesteps):
            s = float(self.timesteps[i + 1]) / 1000.0
            gurultu = randn_tensor(x0.shape, generator=self.generator, device=x0.device, dtype=torch.float32)
            x0 = (1.0 - s) * x0 + s * gurultu
        return (x0.to(sample.dtype),)


def kare_gecerli_mi(kare):
    """Wan 2.2 kare sayısı 4k+1 olmalı (ör. 17, 33, 49, 81)."""
    return isinstance(kare, int) and kare >= 5 and (kare - 1) % 4 == 0


def gomme_yolu(istem):
    return prompt_onbellek_yolu(KOK, "wan_umt5", istem)


def eksik_istemler(istemler):
    """Önbellekte gömmesi olmayan istemler (negatif istem dahil)."""
    return [i for i in dict.fromkeys([*istemler, NEGATIF]) if not gomme_yolu(i).is_file()]


def _istemleri_kodla(istemler):
    """1. aşama: yalnız UMT5 metin kodlayıcıyı CPU'da çalıştırıp eksik gömmeleri önbelleğe yaz."""
    eksikler = eksik_istemler(istemler)
    if not eksikler:
        return
    import torch
    from diffusers import WanImageToVideoPipeline

    ortak = dict(transformer=None, vae=None, image_encoder=None, image_processor=None, dtype=torch.bfloat16)
    try:
        kod = WanImageToVideoPipeline.from_pretrained(MODEL, local_files_only=True, **ortak)
    except Exception:
        kod = WanImageToVideoPipeline.from_pretrained(MODEL, **ortak)

    with torch.no_grad():
        for istem in eksikler:
            # Kodlayıcı yalnız gerçek belirteçler üzerinde koşsun (226), sonra Wan'ın 512 uzunluğuna sıfırla doldur:
            # maskeli T5'te sonuç 512'de kodlamakla aynı, işlemci süresi ~2,3 kat kısa
            pe, _ = kod.encode_prompt(istem, do_classifier_free_guidance=False, max_sequence_length=226,
                                      device=torch.device("cpu"), dtype=torch.bfloat16)
            pe = torch.nn.functional.pad(pe, (0, 0, 0, METIN_UZUNLUK - pe.shape[1]))
            yol = gomme_yolu(istem)
            torch.save(pe.cpu(), str(yol) + ".tmp")
            os.replace(str(yol) + ".tmp", yol)
            print(f"Wan: istem kodlandı ({len(istem)} karakter)", flush=True)


def istemleri_hazirla(istemler):
    """Eksik gömmeler varsa ayrı süreçte kodlar (RAM tamamen boşalsın diye)."""
    if not eksik_istemler(istemler):
        return False
    with tempfile.TemporaryDirectory(prefix="wan_istem_") as gecici:
        liste = os.path.join(gecici, "istemler.json")
        with open(liste, "w", encoding="utf-8") as f:
            json.dump(list(istemler), f, ensure_ascii=False)
        subprocess.run([sys.executable, os.path.abspath(__file__), "--kodla", liste], check=True)
    return True


def pipe_yukle(offload="auto", turbo=False):
    """Wan transformer + VAE'yi fp8 depolama ve offload ile yükler (metin kodlayıcı yüklenmez).
    turbo=True: dönüştürücü FastWan'dan, zamanlayıcı DMD; diğer her şey Wan'dan."""
    import torch
    from diffusers import WanImageToVideoPipeline

    print(f"Wan: {'Turbo (FastWan) ' if turbo else ''}model yükleniyor…", flush=True)
    ortak = dict(text_encoder=None, tokenizer=None, image_encoder=None, image_processor=None, dtype=torch.bfloat16)
    if turbo:
        from diffusers import WanTransformer3DModel
        ortak["transformer"] = WanTransformer3DModel.from_pretrained(
            TURBO_MODEL, subfolder="transformer", torch_dtype=torch.bfloat16, local_files_only=True)
    try:
        pipe = WanImageToVideoPipeline.from_pretrained(MODEL, local_files_only=True, **ortak)
    except Exception:
        pipe = WanImageToVideoPipeline.from_pretrained(MODEL, **ortak)
    pipe.turbo = turbo
    if turbo:
        pipe.scheduler = DmdZamanlayici()

    profil = donanim_tespit(tazele=True)
    secilen = wan_bellek_modu(profil["vram_gb"], offload)
    if secilen != "group":
        bos_bayt, _ = torch.cuda.mem_get_info()
        if bos_bayt < 11 * 1024 ** 3:
            secilen = "group"
        elif secilen == "gpu" and bos_bayt < 20 * 1024 ** 3:
            secilen = "model"
    print(f"Wan bellek modu: {secilen} · {profil['vram_gb']} GB VRAM / {profil['ram_gb']} GB RAM", flush=True)
    if secilen != "gpu":
        pipe.transformer.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=torch.bfloat16)
    offload = secilen
    if offload == "group":
        pipe.enable_group_offload(
            onload_device=torch.device("cuda"),
            offload_device=torch.device("cpu"),
            offload_type="block_level",
            num_blocks_per_group=1,
            use_stream=profil["wan"]["use_stream"],
            low_cpu_mem_usage=True,
        )
    elif offload == "model":
        pipe.enable_model_cpu_offload()
    else:
        pipe.to("cuda")
    # Döşemeli VAE zorunlu: kapalıyken koşul karesinin kodlanması 8 GB'ı aşıp paylaşımlı belleğe taşıyor (ölçüldü)
    pipe.vae.enable_tiling(tile_sample_min_height=512, tile_sample_min_width=512,
                           tile_sample_stride_height=448, tile_sample_stride_width=448)

    return pipe


def video_uret(resim_yolu, istem, cikti_yolu, kare=49, adim=20, rehber=5.0, fps=24,
               tohum=None, offload="auto", genislik=None, yukseklik=None, pipe=None, etiket="", turbo=False):
    """Görselden Wan 2.2 TI2V-5B video klibi üretip MP4 olarak kaydeder.
    turbo=True: FastWan (3 adım, rehbersiz); ağırlık yoksa normal Wan'a düşer."""
    if not os.path.isfile(resim_yolu):
        raise FileNotFoundError(f"Kaynak görsel bulunamadı: {resim_yolu}")
    kare = int(kare)
    if not kare_gecerli_mi(kare):
        raise ValueError(f"Kare sayısı 4k+1 olmalı (ör. 33, 49, 81), verilen: {kare}")
    istem = (istem or "").strip() or "gentle cinematic camera motion, natural subtle movement"
    if pipe is not None:
        turbo = getattr(pipe, "turbo", False)
    elif turbo and not turbo_var():
        print("Wan: Turbo (FastWan) ağırlığı bulunamadı; normal Wan kullanılıyor.", flush=True)
        turbo = False
    if turbo:  # DMD damıtılmış model rehbersiz (CFG yok) ve sabit 3 adımla çalışır
        adim, rehber = len(TURBO_ADIMLAR), 1.0

    import torch
    from PIL import Image, ImageOps
    from diffusers.utils import export_to_video, load_image

    t0 = time.time()
    print("Wan: istem hazırlanıyor…", flush=True)
    kodlandi = istemleri_hazirla([istem])
    # Gömmeler CUDA'ya alınır; CPU'da kalırsa transformer condition_embedder (type_as) tensörü CPU'ya çeker
    pe = torch.load(gomme_yolu(istem), map_location="cuda", weights_only=True).to(dtype=torch.bfloat16)
    npe = torch.load(gomme_yolu(NEGATIF), map_location="cuda", weights_only=True).to(dtype=torch.bfloat16)
    print(f"İstem kodlandı ({time.time() - t0:.0f} sn{'' if kodlandi else ', önbellekten'})", flush=True)

    pipe = pipe or pipe_yukle(offload, turbo)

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
    if turbo:
        pipe.scheduler.generator = jenerator

    t_ornek = time.time()
    son_adim = [t_ornek]

    def _adim_sonu(_pipe, _adim_no, _t, kw):  # ilerleme yüzdesini tqdm veriyor; burada yalnız süre ölçülür
        son_adim[0] = time.time()
        return kw
    print(f"Wan: {etiket}{kare} kare, {int(adim)} adım çiziliyor ({gen}x{yuk})…", flush=True)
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
        callback_on_step_end=_adim_sonu,
    ).frames[0]
    if turbo:
        # FastWan 1. kareden itibaren kendi (daha kontrastlı) üslubuna geçiyor; referans kareyi atmak
        # klibin başındaki ani sıçramayı kaldırır (ölçüldü: 6_fastwan.md, tur 1)
        kareler = kareler[1:]
    ornek_sn = round(son_adim[0] - t_ornek, 1)
    vae_sn = round(time.time() - son_adim[0], 1)

    ust = os.path.dirname(os.path.abspath(cikti_yolu))
    if ust:
        os.makedirs(ust, exist_ok=True)
    # Baştaki satır sonu: tqdm çubuğu satırı bitirmediğinden bu satır çubuğa yapışıp panelde kayboluyordu
    print(f"\nWan: çizim {ornek_sn} sn, kod çözme {vae_sn} sn; video kaydediliyor…", flush=True)
    export_to_video(kareler, cikti_yolu, fps=int(fps))

    sure = round(time.time() - t0, 1)
    tepe = round(torch.cuda.max_memory_allocated() / 1024 ** 3, 2) if torch.cuda.is_available() else 0
    sonuc = {
        "dosya": os.path.abspath(cikti_yolu),
        "genislik": gen,
        "yukseklik": yuk,
        "kare": len(kareler),
        "fps": int(fps),
        "sure_sn": round(len(kareler) / float(fps), 2),
        "adim": int(adim),
        "turbo": bool(turbo),
        "ornekleme_sn": ornek_sn,
        "vae_sn": vae_sn,
        "uretim_sn": sure,
        "tepe_vram_gb": tepe,
    }
    print(f"Video hazır: {cikti_yolu} ({gen}x{yuk}, {len(kareler)} kare, {sure} sn, çizim {ornek_sn} sn)", flush=True)
    return sonuc


def toplu_uret(isler):
    """Birden çok sahneyi tek model yüklemesiyle üretir; her iş video_uret argümanlarını taşır."""
    istemleri_hazirla([i["istem"] for i in isler])
    turbo = bool(isler[0].get("turbo")) and turbo_var()
    pipe = pipe_yukle(isler[0].get("offload", "auto"), turbo)
    return [video_uret(pipe=pipe, etiket=f"{n}/{len(isler)}. sahne · ", **i) for n, i in enumerate(isler, 1)]


def _argumanlari_oku(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("--kodla", "--toplu"):
        return argparse.Namespace(kodla=argv[0] == "--kodla", toplu=argv[0] == "--toplu", liste=argv[1])
    if argv and not argv[0].startswith("-"):
        resim = argv[0]
        istem = argv[1]
        cikti = argv[2]
        kare = int(argv[3]) if len(argv) > 3 else 49
        return argparse.Namespace(
            kodla=False, resim=resim, istem=istem, cikti=cikti, kare=kare,
            adim=20, rehber=5.0, fps=24, tohum=-1, offload="auto",
            genislik=None, yukseklik=None, turbo=False,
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
    p.add_argument("--offload", choices=("auto", "group", "model"), default="auto")
    p.add_argument("--genislik", type=int, default=None)
    p.add_argument("--yukseklik", type=int, default=None)
    p.add_argument("--turbo", action="store_true", help="FastWan 3 adım (yoksa normal Wan)")
    args = p.parse_args(argv)
    args.kodla = False
    return args


if __name__ == "__main__":
    args = _argumanlari_oku()
    if args.kodla:
        with open(args.liste, encoding="utf-8") as f:
            _istemleri_kodla(json.load(f))
        sys.exit(0)
    if getattr(args, "toplu", False):
        with open(args.liste, encoding="utf-8") as f:
            sonuc_yaz({"isler": toplu_uret(json.load(f))})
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
        turbo=args.turbo,
    )
    sonuc_yaz(bilgi)
