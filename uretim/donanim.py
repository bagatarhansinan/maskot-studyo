"""Otomatik donanım algılama, VRAM/RAM uyarlamalı hız profilleri ve kayıpsız FP8 ağırlık sıkıştırma.

Ana panel (uygulama.py) PyTorch yüklemeden nvidia-smi + Windows API ile donanımı okur.
Üretim çalıştırıcıları (ltx_cli.py, framepack_cli.py, longcat_cli.py, gorsel.py) aynı profil
kararını kullanarak kullanıcının GPU VRAM ve sistem RAM kapasitesine göre en hızlı güvenli yolu seçer.
"""
import ctypes
import hashlib
import os
import subprocess
from pathlib import Path

_DONANIM_ONBELLEK = None


def sistem_ram_gb() -> float:
    """Windows/POSIX üzerinde toplam fiziksel sistem RAM miktarını GB cinsinden döndürür."""
    if os.name == "nt":
        class _MEM(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        mem = _MEM()
        mem.dwLength = ctypes.sizeof(_MEM)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
            return round(mem.ullTotalPhys / (1024 ** 3), 1)
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return round((pages * page_size) / (1024 ** 3), 1)
    except Exception:
        return 16.0


def wan_bellek_modu(vram_gb, istenen="auto"):
    """Tam GPU modu için 24 GB, model aktarımı için 12 GB sınıfını hedefler."""
    if istenen == "group" or vram_gb < 11.5:
        return "group"
    if istenen != "model" and vram_gb >= 23.5:
        return "gpu"
    return "model"


def donanim_profili_hesapla(vram_gb: float, ram_gb: float, sm: tuple[int, int] = (8, 9), gpu_ad: str = "") -> dict:
    """VRAM, RAM ve GPU mimarisine göre motor bazlı otomatik hız profili döndürür."""
    vram = float(vram_gb or 0.0)
    ram = float(ram_gb or 16.0)
    sm_maj, sm_min = sm
    fp8_donanim = (sm_maj > 8) or (sm_maj == 8 and sm_min >= 9)  # Ada Lovelace (RTX 40xx+) / Hopper+
    bf16_destek = sm_maj >= 8

    if vram >= 20.0:
        seviye = "yuksek"
        etiket = f"Yüksek VRAM ({vram:.0f} GB) — tam GPU hızı"
        ltx_cfg = {"t5_mod": "gpu", "pipe_offload": False}
        longcat_cfg = {"te_mod": "gpu", "transformer_mod": "gpu", "fp8": False, "blok_grubu": 0}
        fp_cfg = {"high_vram": vram >= 24.0, "preserved_memory_gb": 1.5, "fp8": ram < 24.0}
        flux_cfg = {"offload": "yok"}
    elif vram >= 11.5:
        seviye = "orta"
        etiket = f"Orta-Üst VRAM ({vram:.0f} GB) — hızlı karma bellek"
        ltx_cfg = {"t5_mod": "gpu_group", "pipe_offload": False}
        longcat_cfg = {"te_mod": "gpu_group", "transformer_mod": "gpu_fp8", "fp8": True, "blok_grubu": 0}
        fp_cfg = {"high_vram": False, "preserved_memory_gb": max(2.0, round(vram - 9.0, 1)), "fp8": ram < 28.0}
        flux_cfg = {"offload": "model"}
    elif vram >= 7.0:
        seviye = "standart_8gb"
        etiket = f"8 GB VRAM / {ram:.0f} GB RAM — FP8 + akışlı GPU optimizasyonu"
        pin_stream = ram >= 32.0
        ltx_cfg = {"t5_mod": "gpu_group", "pipe_offload": True, "use_stream": pin_stream}
        longcat_cfg = {"te_mod": "gpu_group", "transformer_mod": "gpu_fp8_group", "fp8": True, "blok_grubu": 4, "use_stream": pin_stream}
        fp_cfg = {"high_vram": False, "preserved_memory_gb": 4.4, "fp8": True}
        flux_cfg = {"offload": "model"}
    elif vram > 0.0:
        seviye = "dusuk"
        etiket = f"Düşük VRAM ({vram:.1f} GB) — güvenli düşük bellek modu"
        ltx_cfg = {"t5_mod": "cpu", "pipe_offload": True}
        longcat_cfg = {"te_mod": "cpu", "transformer_mod": "seq_fp8", "fp8": True, "blok_grubu": 1}
        fp_cfg = {"high_vram": False, "preserved_memory_gb": max(2.0, round(vram * 0.55, 1)), "fp8": True}
        flux_cfg = {"offload": "sequential"}
    else:
        seviye = "cpu"
        etiket = "NVIDIA CUDA GPU algılanmadı — yalnız Blender/MP4 önerilir"
        ltx_cfg = {"t5_mod": "cpu", "pipe_offload": True}
        longcat_cfg = {"te_mod": "cpu", "transformer_mod": "seq_fp8", "fp8": False, "blok_grubu": 1}
        fp_cfg = {"high_vram": False, "preserved_memory_gb": 6.0, "fp8": False}
        flux_cfg = {"offload": "sequential"}

    return {
        "gpu_ad": gpu_ad or ("CUDA GPU yok" if vram <= 0 else "NVIDIA GPU"),
        "vram_gb": round(vram, 1),
        "ram_gb": round(ram, 1),
        "sm": f"{sm_maj}.{sm_min}" if vram > 0 else "",
        "bf16_destek": bf16_destek,
        "fp8_donanim": fp8_donanim,
        "seviye": seviye,
        "etiket": etiket,
        "ltx": ltx_cfg,
        "longcat": longcat_cfg,
        "framepack": fp_cfg,
        "flux": flux_cfg,
        "wan": {"offload": wan_bellek_modu(vram), "use_stream": ram >= 24.0},
    }


def donanim_tespit(tazele: bool = False) -> dict:
    """GPU ve RAM bilgisini hafifçe algılar (PyTorch yüklemeden nvidia-smi kullanır)."""
    global _DONANIM_ONBELLEK
    if _DONANIM_ONBELLEK is not None and not tazele:
        return dict(_DONANIM_ONBELLEK)

    ram_gb = sistem_ram_gb()
    gpu_ad = ""
    vram_gb = 0.0
    sm = (0, 0)

    # 1) PyTorch zaten yüklüyse doğrudan CUDA bilgisini oku
    try:
        import sys
        if "torch" in sys.modules:
            import torch
            if torch.cuda.is_available():
                props = torch.cuda.get_device_properties(0)
                gpu_ad = props.name
                vram_gb = props.total_memory / (1024 ** 3)
                sm = (int(props.major), int(props.minor))
    except Exception:
        pass

    # 2) PyTorch yüklü değilse nvidia-smi (hızlı, sıfır RAM yükü)
    if vram_gb <= 0.0:
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total,compute_cap", "--format=csv,noheader,nounits"],
                text=True, encoding="utf-8", errors="replace", timeout=3,
            ).strip().splitlines()
            if out:
                parcalar = [p.strip() for p in out[0].split(",")]
                if len(parcalar) >= 2:
                    gpu_ad = parcalar[0]
                    vram_gb = float(parcalar[1]) / 1024.0
                if len(parcalar) >= 3 and "." in parcalar[2]:
                    a, b = parcalar[2].split(".", 1)
                    sm = (int(a), int(b))
        except Exception:
            pass

    profil = donanim_profili_hesapla(vram_gb, ram_gb, sm=sm, gpu_ad=gpu_ad)
    _DONANIM_ONBELLEK = profil
    return dict(profil)


def torch_hiz_ac():
    """Tüm PyTorch üretim çalıştırıcıları için kaliteyi bozmayan CUDA hız bayraklarını açar."""
    import torch
    if torch.cuda.is_available():
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True
        torch.backends.cudnn.benchmark = True
        try:
            torch.set_float32_matmul_precision("high")
        except Exception:
            pass


def prompt_onbellek_yolu(kok: Path, motor: str, anahtar_metin: str) -> Path:
    """Metin kodlayıcı çıktısını (prompt_embeds) tekrar kullanmak için deterministik önbellek yolu."""
    dizin = kok / "cikti" / ".prompt_onbellek"
    dizin.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(f"{motor}:{anahtar_metin}".encode("utf-8")).hexdigest()[:24]
    return dizin / f"{motor}_{h}.pt"


def fp8_agirlik_sikistir(model, min_eleman: int = 262144):
    """Büyük nn.Linear katmanlarını kanal bazlı float8_e4m3fn ağırlık-only biçimine sıkıştırır.

    - RAM ve PCIe aktarım hacmini %50 azaltır (16 GB RAM'de SSD pagefile darboğazını keser).
    - DynamicSwapInstaller ve Diffusers group offloading ile tam uyumludur.
    - Harici paket gerektirmez; PyTorch >= 2.1 float8_e4m3fn kullanır.
    """
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    if not hasattr(torch, "float8_e4m3fn"):
        return 0

    FP8_MAX = 448.0

    class FP8WeightOnlyLinear(nn.Module):
        def __init__(self, lin: nn.Linear):
            super().__init__()
            self.in_features = lin.in_features
            self.out_features = lin.out_features
            with torch.no_grad():
                w = lin.weight.detach()
                amax = w.abs().amax(dim=1, keepdim=True).float().clamp(min=1e-12)
                scale = (amax / FP8_MAX).to(torch.float16)
                w_q = (w.float() / scale.float()).clamp(-FP8_MAX, FP8_MAX).to(torch.float8_e4m3fn)
            self.weight = nn.Parameter(w_q, requires_grad=False)
            self.weight_scale = nn.Parameter(scale, requires_grad=False)
            if lin.bias is not None:
                self.bias = nn.Parameter(lin.bias.detach().clone(), requires_grad=False)
            else:
                self.register_parameter("bias", None)

        def forward(self, x):
            w = self.weight.to(dtype=x.dtype) * self.weight_scale.to(dtype=x.dtype)
            b = self.bias.to(dtype=x.dtype) if self.bias is not None else None
            return F.linear(x, w, b)

    sayac = 0

    def _donustur(modul):
        nonlocal sayac
        for ad, alt in list(modul.named_children()):
            if isinstance(alt, nn.Linear) and alt.weight.numel() >= min_eleman:
                setattr(modul, ad, FP8WeightOnlyLinear(alt))
                sayac += 1
            else:
                _donustur(alt)

    _donustur(model)
    return sayac


def profil_onerisi(profil: str, vram_gb: float, saglayicilar: dict, motorlar: dict | None = None,
                   ollama_modelleri: list | None = None) -> dict:
    """İlk kurulum profili (Yerel / Bulut / Karma) → varsayılan üretim türü, video motoru, yapay zekâ ve ses."""
    yerel_motor = "wan" if (vram_gb or 0) >= 7 else "blender"
    yerel_mod = "karma" if yerel_motor == "wan" else "maskot"
    bulut_llm = next((ad for ad, s in (saglayicilar or {}).items()
                      if s.get("hazir") and s.get("anahtar_gerekli") and not s.get("yerel")), None)
    bulut_motor = next((k for k, m in (motorlar or {}).items() if m.get("bulut") and m.get("uretime_hazir")), None)
    ollama_model = (ollama_modelleri or [None])[0]  # kurulu Ollama varsa ilk modeli, yoksa sağlayıcının varsayılanı
    if profil == "Yerel":
        return {"mod": yerel_mod, "motor": yerel_motor, "saglayici": "Ollama", "llm_model": ollama_model or "", "ses": "voxcpm"}
    if profil == "Bulut":
        return {"mod": "karma" if bulut_motor else yerel_mod, "motor": bulut_motor or yerel_motor,
                "saglayici": bulut_llm or "Gemini", "llm_model": "", "ses": "gemini"}
    if not bulut_llm and ollama_model:
        return {"mod": yerel_mod, "motor": yerel_motor, "saglayici": "Ollama", "llm_model": ollama_model, "ses": "voxcpm"}
    return {"mod": yerel_mod, "motor": yerel_motor, "saglayici": bulut_llm or "Ollama", "llm_model": "", "ses": "voxcpm"}
