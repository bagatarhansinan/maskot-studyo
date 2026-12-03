"""Ek video motorları (Blender 3B robot kedi, LTX-Video), motor çözümleme ve gerçek bağımlılık denetimi."""
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from uretim.bulut_motor import BULUT_MOTORLAR, bulut_anahtar_hazir, bulut_motor_mu
from uretim.ortak import hf_hub_yolu

ROOT = Path(__file__).resolve().parents[1]
HF_HUB = Path(hf_hub_yolu())

# LTX'in kendi .venv ortamında gerçekten ihtiyaç duyduğu Python paketleri
LTX_GEREKLI_PAKETLER = (
    "torch",
    "diffusers",
    "transformers",
    "imageio",
    "imageio_ffmpeg",
    "einops",
    "safetensors",
    "sentencepiece",
    "PIL",
    "yaml",
)

# Hafif ortam kontrolü önbelleği: (python_yol, python_mtime, cfg_mtime) -> eksik paket listesi
_LTX_PAKET_ONBELLEK = {}

# Model ağırlıklarının lisansı (kaynaklar: docs/gelistirme_raporlari/2_video_motoru.md).
# Kullanıcı kuralı: yalnız MIT/Apache-2.0 ticari kullanıma serbest sayılır.
_LISANS = {
    "apache": {"lisans": "Apache-2.0", "ticari_serbest": True, "lisans_uyari": ""},
    "ltx": {
        "lisans": "LTX-Video Open Weights License",
        "ticari_serbest": False,
        "lisans_uyari": "Ticari kullanım lisansı kısıtlı: yıllık geliri 10 milyon $ ve üstü şirketler ücretli lisans almalı; kullanım yasakları var.",
    },
    "hunyuan": {
        "lisans": "Tencent Hunyuan Community License (+ FLUX.1 Redux dev görüntü kodlayıcı)",
        "ticari_serbest": False,
        "lisans_uyari": "Ticari kullanım lisansı kısıtlı: AB, Birleşik Krallık ve Güney Kore'de lisans geçersiz; görüntü kodlayıcı deposu ticari olmayan FLUX.1 [dev] lisanslı.",
    },
}

# Turbo (FastWan, 3 adım) sahne başına toplam süre katı; 704x1280 · 49 kare ölçümü (docs/gelistirme_raporlari/6_fastwan.md)
WAN_TURBO_HIZ_KATI = 3.5  # çizim 325→39-45 sn, kod çözme (~70 sn) aynı: sahne 395→~110 sn

MOTOR_BILGI = {
    "wan": {
        "ad": "Wan 2.2",
        "kisa": "Görselden sinematik video (Wan 2.2)",
        "aciklama": "Onaylı ilk kareyi Wan 2.2 ile hareketlendirir. Yüksek kalite, daha uzun sürer.",
        "gereksinimler": "Min. gereksinim: 8 GB VRAM (NVIDIA), 16 GB RAM, ~40 GB disk (FLUX/LongCat + Wan 2.2)",
        "gorsel_gerekli": True,
        **_LISANS["apache"],
        "ozet": "Önerilen · Süre: ~3 dk (hızlı) · ~8 dk (dengeli) /sahne · Kalite: yüksek · 8 GB VRAM",
    },
    "ltx": {
        "ad": "LTX-Video",
        "kisa": "Hızlı görselden video (LTX-Video 2B)",
        "aciklama": "Onaylı ilk kareyi LTX-Video 2B distilled modeliyle hızlıca hareketlendirir (8 GB VRAM uyumlu).",
        "gereksinimler": "Min. gereksinim: 8 GB VRAM (NVIDIA), 16 GB RAM, ~25 GB disk (LTX-Kurulum.bat)",
        "gorsel_gerekli": True,
        **_LISANS["ltx"],
        "ozet": "Süre: ~2-3 dk/sahne · Kalite: orta (288×512) · 8 GB VRAM",
    },
    "framepack": {
        "ad": "FramePack",
        "kisa": "Görselden akıcı video (FramePack I2V)",
        "aciklama": "Onaylı ilk kareyi FramePack (HunyuanVideo) ile akıcı biçimde hareketlendirir. Ayrı pencere açmadan panelden çalışır.",
        "gereksinimler": "Min. gereksinim: 8 GB VRAM (NVIDIA), 16 GB RAM, ~43 GB disk (motorlar/FramePack)",
        "gorsel_gerekli": True,
        **_LISANS["hunyuan"],
        "ozet": "Süre: ~8-13 dk/sahne · Kalite: yüksek, akıcı · 8 GB VRAM",
    },
    "blender": {
        "ad": "Blender 3B Stüdyo",
        "kisa": "Seçili maskot veya 3B robot kedi · prompt ile ışık/dekor/kamera",
        "aciklama": "Seçtiğin maskotu veya 3B robot kediyi Türkçe prompt ile sahneleyip ışık, podyum/neon dekor, renk ve kamera hareketiyle render eder.",
        "gereksinimler": "Min. gereksinim: Blender 4.2+, 8 GB RAM, ~1 GB disk (harici GPU gerekmez)",
        "gorsel_gerekli": False,
        "lisans": "Blender GPL (render çıktısı serbest)",
        "ticari_serbest": True,
        "lisans_uyari": "",
        "ozet": "Süre: ~1-3 dk/sahne · Kalite: 3B karakter · GPU gerekmez",
    },
}

# Bulut motorlarını (fal.ai, BytePlus, Kling doğrudan, Veo doğrudan) MOTOR_BILGI'ye ekle
for _bm_id, _bm in BULUT_MOTORLAR.items():
    MOTOR_BILGI[_bm_id] = {
        "ad": _bm["ad"],
        "kisa": _bm["kisa"],
        "aciklama": _bm["aciklama"],
        "gereksinimler": _bm["gereksinimler"],
        "gorsel_gerekli": False,
        "bulut": True,
        "maliyet_sn_usd": _bm["maliyet_sn_usd"],
        "lisans": "Bulut hizmeti (sağlayıcının kullanım şartları)",
        "ticari_serbest": None,
        "lisans_uyari": "Ücretli bulut API: ticari kullanım sağlayıcının şartlarına bağlı.",
        "ozet": f"Süre: ~1-3 dk/sahne · Kalite: çok yüksek · Ücretli (~${_bm['maliyet_sn_usd']:.2f}/sn)",
        "anahtarlar": list(_bm["anahtarlar"]),
    }

GORSEL_MOTOR_BILGI = {
    "flux": {
        "ad": "FLUX.2 klein 4B",
        "kisa": "Hızlı ilk kare üretici (4 adım)",
        "gereksinimler": "8 GB VRAM, ~12 GB disk",
        **_LISANS["apache"],
    },
    "longcat": {
        "ad": "LongCat-Image-Dev",
        "kisa": "Yüksek ayrıntılı ilk kare (20 adım, yavaş)",
        "gereksinimler": "8 GB VRAM, 16 GB RAM, ~29 GB disk",
        **_LISANS["apache"],
    },
    "yukle": {
        "ad": "Kendi görselini yükle",
        "kisa": "Hazır PNG/JPG ilk kare (model çalıştırmaz)",
        "gereksinimler": "Ek model gerekmez",
    },
}


def _dogrulama_kaydi():
    """Bu cihazda gerçek üretimle doğrulanmış motorların kanıt kaydını okur."""
    yol = ROOT / "cikti" / "motor_dogrulama" / "dogrulama_rapor.json"
    sonuc = {}
    if yol.is_file():
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
            for ad, kayit in (veri or {}).items():
                cikti = kayit.get("cikti") if isinstance(kayit, dict) else None
                sonuc[ad] = bool(
                    isinstance(kayit, dict)
                    and kayit.get("durum") == "calisiyor"
                    and cikti
                    and os.path.isfile(cikti)
                    and os.path.getsize(cikti) > 1024
                )
        except (OSError, ValueError):
            pass
    return sonuc

BLENDER_SECENEKLERI = {
    "pozlar": [
        {"ad": "anlatiyor", "etiket": "Anlatıyor"},
        {"ad": "selam", "etiket": "Selam veriyor"},
        {"ad": "dusunuyor", "etiket": "Düşünüyor"},
        {"ad": "saskin", "etiket": "Şaşkın"},
        {"ad": "kutluyor", "etiket": "Kutluyor"},
    ],
    "hareketler": [
        {"ad": "konusma", "etiket": "Konuşma (doğal sallanma)"},
        {"ad": "el_salla", "etiket": "El sallama"},
        {"ad": "bas_salla", "etiket": "Baş sallama"},
        {"ad": "zipla", "etiket": "Sevinçle zıplama"},
        {"ad": "sabit", "etiket": "Sakin / sabit"},
    ],
    "kameralar": [
        {"ad": "yavas_gecis", "etiket": "Yavaş yatay geçiş"},
        {"ad": "yakinlas", "etiket": "Yavaş yakınlaşma"},
        {"ad": "uzaklas", "etiket": "Yavaş uzaklaşma"},
        {"ad": "orbit", "etiket": "Yay çizerek dönüş"},
        {"ad": "isik_degisimi", "etiket": "Işık değişimi (sıcak → soğuk)"},
        {"ad": "isik_yonu", "etiket": "Işık yönü (soldan sağa gölge)"},
        {"ad": "neon_studyo", "etiket": "Neon stüdyo (cyan + pembe)"},
        {"ad": "sabit", "etiket": "Sabit kamera"},
    ],
    "isik_modlari": [
        {"ad": "studyo", "etiket": "Temiz stüdyo (dengeli)"},
        {"ad": "gun_batimi", "etiket": "Gün batımı (sıcak altın)"},
        {"ad": "neon", "etiket": "Neon (cyan + pembe)"},
        {"ad": "dramatik", "etiket": "Dramatik (yüksek kontrast)"},
        {"ad": "gece", "etiket": "Gece (soğuk mavi-turkuaz)"},
        {"ad": "sicak", "etiket": "Sıcak ampul (samimi)"},
    ],
    "arka_planlar": [
        {"ad": "seffaf", "etiket": "Şeffaf (video üstü / temaya uyumlu)"},
        {"ad": "studyo_koyu", "etiket": "Koyu stüdyo + yansımalı zemin"},
        {"ad": "studyo_krem", "etiket": "Sıcak krem stüdyo"},
        {"ad": "neon_oda", "etiket": "Neon gece stüdyosu"},
        {"ad": "uzay", "etiket": "Derin uzay karanlığı"},
    ],
    "dekorlar": [
        {"ad": "yok", "etiket": "Sade (dekor yok)"},
        {"ad": "podyum", "etiket": "Işıklı 3B podyum"},
        {"ad": "neon_halka", "etiket": "Çift 3B neon halka"},
        {"ad": "yildizlar", "etiket": "Süzülen ışıklı küreler"},
        {"ad": "studyo_isiklari", "etiket": "3B stüdyo ışık tüpleri"},
    ],
    "karakter_turleri": [
        {"ad": "maskot_sahne", "etiket": "Seçili maskotum (3B stüdyo sahnesinde)"},
        {"ad": "3d_robot", "etiket": "3B eklem iskeletli robot kedi (renkleri özelleştirilebilir)"},
    ],
}


def blender_yolu():
    elle = os.environ.get("BLENDER_YOLU", "").strip().strip('"')
    if elle and os.path.isfile(elle):
        return elle
    # "Blender 4.10" > "Blender 4.9": sürüm numarasına göre sırala
    adaylar = sorted(
        Path(os.environ.get("ProgramFiles", "C:/Program Files")).glob("Blender Foundation/Blender */blender.exe"),
        key=lambda p: [int(x) for x in re.findall(r"\d+", p.parent.name)],
    )
    return shutil.which("blender") or (str(adaylar[-1]) if adaylar else None)


def ses_zarfi(wav_yol, bas=0.0, sure=None, fps=24):
    """16 bit PCM WAV'ın [bas, bas+sure] diliminden kare başına 0..1 konuşma genliği (dudak senkronu için)."""
    import array
    import wave
    with wave.open(str(wav_yol), "rb") as w:
        if w.getsampwidth() != 2:
            return []
        hz, kanal = w.getframerate(), w.getnchannels()
        w.setpos(min(w.getnframes(), max(0, int(bas * hz))))
        n = w.getnframes() - w.tell() if sure is None else int(sure * hz)
        ornek = array.array("h", w.readframes(max(0, n)))
    adim = max(1, int(hz / fps)) * kanal
    rms = [(sum(x * x for x in ornek[i:i + adim:kanal * 4]) / max(1, len(ornek[i:i + adim:kanal * 4]))) ** 0.5
           for i in range(0, len(ornek), adim)]
    if not rms:
        return []
    tepe = sorted(rms)[int(len(rms) * 0.95)] or 1.0
    esik = tepe * 0.08  # nefes / oda gürültüsünde ağız kapalı kalsın
    ham = [min(1.0, max(0.0, (r - esik) / max(1.0, tepe - esik))) for r in rms]
    # Hızlı açılma, yavaş kapanma: ağız titremesin
    zarf, onceki = [], 0.0
    for v in ham:
        onceki = v if v > onceki else onceki * 0.6 + v * 0.4
        zarf.append(round(onceki, 3))
    return zarf


def _hf_dosya_var(desen, hf_hub=None):
    kok = Path(hf_hub) if hf_hub is not None else HF_HUB
    return bool(glob.glob(str(kok / desen)))


def _yaml_alan_oku(metin, anahtar, varsayilan=""):
    m = re.search(rf'^\s*{re.escape(anahtar)}\s*:\s*["\']?([^"\'#\r\n]+)["\']?', metin, re.MULTILINE)
    return m.group(1).strip() if m else varsayilan


def _ltx_paketleri_denetle(ltx_py, calistirici=None):
    """LTX'in kendi Python ortamında gerekli paketleri hafifçe doğrular (model yüklemez)."""
    py_str = str(ltx_py)
    py_mtime = os.path.getmtime(py_str) if os.path.isfile(py_str) else 0
    venv_cfg = Path(py_str).parents[1] / "pyvenv.cfg"
    cfg_mtime = os.path.getmtime(venv_cfg) if venv_cfg.is_file() else 0
    anahtar = (py_str, py_mtime, cfg_mtime)
    if calistirici is None and anahtar in _LTX_PAKET_ONBELLEK:
        return list(_LTX_PAKET_ONBELLEK[anahtar])

    kod = (
        "import importlib.util, json; "
        f"pkgs={list(LTX_GEREKLI_PAKETLER)!r}; "
        "print(json.dumps([p for p in pkgs if importlib.util.find_spec(p) is None]))"
    )
    try:
        if calistirici is not None:
            cikti = calistirici([py_str, "-c", kod])
        else:
            proc = subprocess.run(
                [py_str, "-c", kod],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15,
            )
            if proc.returncode != 0:
                return list(LTX_GEREKLI_PAKETLER)
            cikti = proc.stdout
        eksikler = json.loads(cikti.strip().splitlines()[-1])
    except Exception:
        return list(LTX_GEREKLI_PAKETLER)

    if calistirici is None:
        _LTX_PAKET_ONBELLEK[anahtar] = tuple(eksikler)
    return list(eksikler)


def _cok_parcali_model_tam_mi(klasor):
    """Çok parçalı HuggingFace modelinde tüm shard dosyalarının gerçekten mevcut ve boş olmadığını doğrular."""
    klasor = Path(klasor)
    indeks = klasor / "model.safetensors.index.json"
    if indeks.is_file():
        try:
            veri = json.loads(indeks.read_text(encoding="utf-8"))
            parcalar = sorted(set((veri.get("weight_map") or {}).values()))
        except (OSError, ValueError):
            return False, ["model.safetensors.index.json (bozuk)"]
        if not parcalar:
            return False, ["model.safetensors.index.json (boş)"]
        eksikler = [p for p in parcalar if not ((klasor / p).is_file() and (klasor / p).stat().st_size > 1024 * 1024)]
        return (len(eksikler) == 0), eksikler
    tek = klasor / "model.safetensors"
    if tek.is_file() and tek.stat().st_size > 1024 * 1024:
        return True, []
    return False, ["model.safetensors"]


def _snapshot_klasorleri(hf_hub, repo_id):
    kok = Path(hf_hub) / ("models--" + repo_id.replace("/", "--")) / "snapshots"
    if not kok.is_dir():
        return []
    return sorted((p for p in kok.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)


def ltx_hazirlik_denetle(repo=None, hf_hub=None, calistirici=None, flux_ok=None):
    """LTX-Video 2B'nin gerçek çalışma yolunu denetler (indirme başlatmaz, model yüklemez).

    Durumlar:
      - kurulum_eksik: repo, .venv, yapılandırma, FLUX veya gerekli Python paketi eksik
      - ilk_indirme_gerekli: ortam/paketler tamam ama ana model, tokenizer veya metin kodlayıcı parçaları eksik
      - uretime_hazir: tüm paketler, ana model, tokenizer ve çok parçalı metin kodlayıcı yerelde doğrulanmış
    """
    repo = Path(repo) if repo is not None else (ROOT / "motorlar" / "LTX-Video")
    hf_hub = Path(hf_hub) if hf_hub is not None else HF_HUB
    if flux_ok is None:
        flux_ok = _hf_dosya_var(
            "models--black-forest-labs--FLUX.2-klein-4B/snapshots/*/transformer/diffusion_pytorch_model.safetensors",
            hf_hub=hf_hub,
        )

    ltx_py = repo / ".venv" / "Scripts" / "python.exe"
    ltx_inf = repo / "inference.py"
    ltx_cfg = repo / "configs" / "ltxv-2b-0.9.6-distilled.yaml"

    eksik_kurulum = []
    eksik_paketler = []
    eksik_modeller = []
    yapilacaklar = []

    if not ltx_inf.is_file() or not ltx_py.is_file():
        eksik_kurulum.append("LTX-Video ortamı (.venv)")
        yapilacaklar.append("LTX-Kurulum.bat dosyasını çalıştır.")
    if not ltx_cfg.is_file():
        eksik_kurulum.append("LTX yapılandırma dosyası (configs/ltxv-2b-0.9.6-distilled.yaml)")
    if not flux_ok:
        eksik_kurulum.append("FLUX.2 klein 4B (ilk kare için)")
        yapilacaklar.append("FLUX.2 klein 4B modelini indir.")

    if ltx_py.is_file() and ltx_inf.is_file():
        eksik_paketler = _ltx_paketleri_denetle(ltx_py, calistirici=calistirici)
        if eksik_paketler:
            eksik_kurulum.append("LTX eksik Python paketleri: " + ", ".join(eksik_paketler))
            yapilacaklar.append(
                f'LTX ortamına eksik paketleri kur: uv pip install --python "{ltx_py}" ' + " ".join(eksik_paketler)
            )

    # Yapılandırmadan gerçek model ve metin kodlayıcı adlarını oku
    ckpt_ad = "ltxv-2b-0.9.6-distilled-04-25.safetensors"
    te_repo = "PixArt-alpha/PixArt-XL-2-1024-MS"
    if ltx_cfg.is_file():
        cfg_metin = ltx_cfg.read_text(encoding="utf-8", errors="replace")
        ckpt_ad = _yaml_alan_oku(cfg_metin, "checkpoint_path", ckpt_ad)
        te_repo = _yaml_alan_oku(cfg_metin, "text_encoder_model_name_or_path", te_repo)

    # 1) Ana LTX checkpoint dosyası
    ckpt_ok = False
    for snap in _snapshot_klasorleri(hf_hub, "Lightricks/LTX-Video"):
        aday = snap / ckpt_ad
        if aday.is_file() and aday.stat().st_size > 100 * 1024 * 1024:
            ckpt_ok = True
            break
    if not ckpt_ok:
        eksik_modeller.append(f"LTX ana model ({ckpt_ad})")

    # 2) Metin kodlayıcı (tokenizer + çok parçalı text_encoder)
    tok_ok = False
    te_ok = False
    te_eksik_parcalar = []
    for snap in _snapshot_klasorleri(hf_hub, te_repo):
        tok_dir = snap / "tokenizer"
        if tok_dir.is_dir() and (tok_dir / "tokenizer_config.json").is_file() and (
            ((tok_dir / "spiece.model").is_file() and (tok_dir / "spiece.model").stat().st_size > 1024)
            or ((tok_dir / "tokenizer.json").is_file() and (tok_dir / "tokenizer.json").stat().st_size > 1024)
        ):
            tok_ok = True
        te_dir = snap / "text_encoder"
        if te_dir.is_dir():
            ok, eks = _cok_parcali_model_tam_mi(te_dir)
            if ok:
                te_ok = True
                te_eksik_parcalar = []
                break
            te_eksik_parcalar = eks
    if not tok_ok:
        eksik_modeller.append(f"LTX tokenizer ({te_repo}/tokenizer)")
    if not te_ok:
        detay = f" ({', '.join(te_eksik_parcalar)})" if te_eksik_parcalar else ""
        eksik_modeller.append(f"LTX metin kodlayıcı ({te_repo}/text_encoder){detay}")

    if eksik_kurulum:
        durum = "kurulum_eksik"
        etiket = "Kurulum eksik"
    elif eksik_modeller:
        durum = "ilk_indirme_gerekli"
        etiket = "İlk indirme gerekli"
        yapilacaklar.append("İlk LTX üretiminde eksik model dosyaları HuggingFace üzerinden indirilecek.")
    else:
        durum = "uretime_hazir"
        etiket = "Üretime hazır"

    dogrulama = _dogrulama_kaydi()
    kurulu_ok = ltx_py.is_file() and ltx_inf.is_file() and ltx_cfg.is_file() and not eksik_paketler
    dosyalar_ok = ckpt_ok and tok_ok and te_ok
    return {
        **MOTOR_BILGI["ltx"],
        "destekleniyor": True,
        "kurulu": kurulu_ok,
        "ortam_hazir": kurulu_ok,
        "dosyalar_indirildi": dosyalar_ok,
        "cihazda_dogrulandi": bool(dogrulama.get("ltx", False)),
        "ilk_indirme_gerekli": durum == "ilk_indirme_gerekli",
        "uretime_hazir": durum == "uretime_hazir",
        "durum": durum,
        "durum_etiket": etiket,
        "eksikler": eksik_kurulum,
        "eksik_paketler": eksik_paketler,
        "eksik_modeller": eksik_modeller,
        "yapilacak": " ".join(dict.fromkeys(yapilacaklar)),
    }


def framepack_hazirlik_denetle(repo=None):
    """FramePack ortamını ve yerel hf_download ağırlıklarını denetler."""
    repo = Path(repo) if repo is not None else (ROOT / "motorlar" / "FramePack")
    fp_py = repo / ".venv" / "Scripts" / "python.exe"
    fp_cli = ROOT / "uretim" / "framepack_cli.py"
    fp_hub = repo / "hf_download" / "hub"

    eksik_kurulum = []
    eksik_modeller = []
    if not fp_py.is_file() or not (repo / "diffusers_helper").is_dir():
        eksik_kurulum.append("FramePack ortamı (motorlar/FramePack/.venv)")
    if not fp_cli.is_file():
        eksik_kurulum.append("uretim/framepack_cli.py")

    for rid, ad in (
        ("hunyuanvideo-community/HunyuanVideo", "HunyuanVideo"),
        ("lllyasviel/flux_redux_bfl", "SigLIP (flux_redux_bfl)"),
        ("lllyasviel/FramePackI2V_HY", "FramePackI2V_HY"),
    ):
        if not _snapshot_klasorleri(fp_hub, rid):
            eksik_modeller.append(ad)

    ortam_ok = not eksik_kurulum
    dosyalar_ok = not eksik_modeller
    dogrulama = _dogrulama_kaydi()
    if not ortam_ok:
        durum, etiket = "kurulum_eksik", "Kurulum eksik"
    elif not dosyalar_ok:
        durum, etiket = "ilk_indirme_gerekli", "İlk indirme gerekli"
    else:
        durum, etiket = "uretime_hazir", "Üretime hazır"

    return {
        **MOTOR_BILGI["framepack"],
        "destekleniyor": True,
        "kurulu": ortam_ok,
        "ortam_hazir": ortam_ok,
        "dosyalar_indirildi": dosyalar_ok,
        "cihazda_dogrulandi": bool(dogrulama.get("framepack", False)),
        "ilk_indirme_gerekli": durum == "ilk_indirme_gerekli",
        "uretime_hazir": durum == "uretime_hazir",
        "durum": durum,
        "durum_etiket": etiket,
        "eksikler": eksik_kurulum,
        "eksik_modeller": eksik_modeller,
        "yapilacak": "" if durum == "uretime_hazir" else "FramePack.bat ile ortamı ve ağırlıkları tamamla.",
    }


def longcat_hazirlik_denetle(hf_hub=None):
    """LongCat-Image-Dev ilk kare üreticisinin yerel ortam ve ağırlıklarını denetler."""
    hf_hub = Path(hf_hub) if hf_hub is not None else HF_HUB
    py = ROOT / "motorlar" / "LTX-Video" / ".venv" / "Scripts" / "python.exe"
    cli = ROOT / "uretim" / "longcat_cli.py"
    snaps = _snapshot_klasorleri(hf_hub, "meituan-longcat/LongCat-Image-Dev")
    dosyalar_ok = bool(snaps and (snaps[0] / "model_index.json").is_file())
    ortam_ok = py.is_file() and cli.is_file()
    dogrulama = _dogrulama_kaydi()

    eksikler = []
    if not ortam_ok:
        eksikler.append("LongCat çalışma ortamı (motorlar/LTX-Video/.venv)")
    eksik_modeller = [] if dosyalar_ok else ["LongCat-Image-Dev ağırlıkları"]
    if not ortam_ok:
        durum, etiket = "kurulum_eksik", "Kurulum eksik"
    elif not dosyalar_ok:
        durum, etiket = "ilk_indirme_gerekli", "İlk indirme gerekli"
    else:
        durum, etiket = "uretime_hazir", "Üretime hazır"

    return {
        **GORSEL_MOTOR_BILGI["longcat"],
        "kurulu": ortam_ok,
        "ortam_hazir": ortam_ok,
        "dosyalar_indirildi": dosyalar_ok,
        "cihazda_dogrulandi": bool(dogrulama.get("longcat", False)),
        "uretime_hazir": durum == "uretime_hazir",
        "durum": durum,
        "durum_etiket": etiket,
        "eksikler": eksikler,
        "eksik_modeller": eksik_modeller,
    }


def gorsel_motor_durumlari(hf_hub=None):
    """İlk kare üretim kaynaklarının (FLUX, LongCat, Yükle) durumunu döndürür."""
    flux_ok = _hf_dosya_var(
        "models--black-forest-labs--FLUX.2-klein-4B/snapshots/*/transformer/diffusion_pytorch_model.safetensors",
        hf_hub=hf_hub,
    )
    return {
        "flux": {
            **GORSEL_MOTOR_BILGI["flux"],
            "kurulu": True,
            "ortam_hazir": True,
            "dosyalar_indirildi": flux_ok,
            "cihazda_dogrulandi": flux_ok,
            "uretime_hazir": flux_ok,
            "durum": "uretime_hazir" if flux_ok else "ilk_indirme_gerekli",
            "durum_etiket": "Üretime hazır" if flux_ok else "İlk indirme gerekli",
            "eksikler": [] if flux_ok else ["FLUX.2 klein 4B"],
        },
        "longcat": longcat_hazirlik_denetle(hf_hub=hf_hub),
        "yukle": {
            **GORSEL_MOTOR_BILGI["yukle"],
            "kurulu": True,
            "ortam_hazir": True,
            "dosyalar_indirildi": True,
            "cihazda_dogrulandi": True,
            "uretime_hazir": True,
            "durum": "uretime_hazir",
            "durum_etiket": "Hazır",
            "eksikler": [],
        },
    }


def motor_durumlari(hf_hub=None):
    """Her motor ve temel bileşen için kanıta dayalı hazırlık durumu döndürür."""
    flux_ok = _hf_dosya_var(
        "models--black-forest-labs--FLUX.2-klein-4B/snapshots/*/transformer/diffusion_pytorch_model.safetensors",
        hf_hub=hf_hub,
    )
    wan_ok = _hf_dosya_var(
        "models--Wan-AI--Wan2.2-TI2V-5B-Diffusers/snapshots/*/transformer/diffusion_pytorch_model-00005-of-00005.safetensors",
        hf_hub=hf_hub,
    )
    turbo_ok = _hf_dosya_var(
        "models--FastVideo--FastWan2.2-TI2V-5B-FullAttn-Diffusers/snapshots/*/transformer/diffusion_pytorch_model.safetensors",
        hf_hub=hf_hub,
    )
    vox_ok = _hf_dosya_var("models--openbmb--VoxCPM2/snapshots/*/model.safetensors", hf_hub=hf_hub)
    whisper_ok = _hf_dosya_var("models--deepdml--faster-whisper-large-v3-turbo-ct2/snapshots/*/model.bin", hf_hub=hf_hub)

    blender_exe = blender_yolu()
    ltx_bilgi = ltx_hazirlik_denetle(hf_hub=hf_hub, flux_ok=flux_ok)
    fp_bilgi = framepack_hazirlik_denetle()

    wan_eksik = []
    if not flux_ok:
        wan_eksik.append("FLUX.2 klein 4B")
    if not wan_ok:
        wan_eksik.append("Wan 2.2 TI2V-5B")

    blender_eksik = [] if blender_exe else ["Blender 4.2+"]

    return {
        "wan": {
            **MOTOR_BILGI["wan"],
            "destekleniyor": True,
            "kurulu": True,
            "ortam_hazir": True,
            "dosyalar_indirildi": bool(wan_ok),
            "cihazda_dogrulandi": bool(wan_ok and flux_ok),
            "ilk_indirme_gerekli": bool(wan_eksik),
            "uretime_hazir": not wan_eksik,
            "durum": "uretime_hazir" if not wan_eksik else "ilk_indirme_gerekli",
            "durum_etiket": "Üretime hazır" if not wan_eksik else "İlk indirme gerekli",
            "eksikler": wan_eksik,
            "eksik_modeller": wan_eksik,
            "yapilacak": "" if not wan_eksik else "Ayarlar › Motorlar ve depolama'dan eksik modeli indir.",
            "turbo_hazir": bool(turbo_ok and wan_ok),  # FastWan dönüştürücüsü; VAE/metin kodlayıcı Wan'dan
            "turbo_kat": WAN_TURBO_HIZ_KATI,
        },
        "ltx": ltx_bilgi,
        "framepack": fp_bilgi,
        "blender": {
            **MOTOR_BILGI["blender"],
            "destekleniyor": True,
            "kurulu": bool(blender_exe),
            "ortam_hazir": bool(blender_exe),
            "dosyalar_indirildi": bool(blender_exe),
            "cihazda_dogrulandi": bool(blender_exe),
            "ilk_indirme_gerekli": False,
            "uretime_hazir": bool(blender_exe),
            "durum": "uretime_hazir" if blender_exe else "kurulum_eksik",
            "durum_etiket": "Üretime hazır" if blender_exe else "Kurulum eksik",
            "eksikler": blender_eksik,
            "eksik_modeller": [],
            "yol": blender_exe,
            "yapilacak": "" if blender_exe else "Blender 4.2 veya daha yeni sürümü kur.",
            "secenekler": BLENDER_SECENEKLERI,
        },
        "temel": {
            "voxcpm": {"kurulu": True, "uretime_hazir": vox_ok, "ilk_indirme_gerekli": not vox_ok},
            "whisper": {"kurulu": True, "uretime_hazir": whisper_ok, "ilk_indirme_gerekli": not whisper_ok},
            "flux": {"kurulu": True, "uretime_hazir": flux_ok, "ilk_indirme_gerekli": not flux_ok},
        },
        **{
            bm_id: (lambda ok_eks: {
                **MOTOR_BILGI[bm_id],
                "destekleniyor": True,
                "bulut": True,
                "kurulu": True,
                "ortam_hazir": True,
                "dosyalar_indirildi": True,
                "cihazda_dogrulandi": ok_eks[0],
                "ilk_indirme_gerekli": False,
                "uretime_hazir": ok_eks[0],
                "durum": "uretime_hazir" if ok_eks[0] else "anahtar_eksik",
                "durum_etiket": "API hazır" if ok_eks[0] else "API anahtarı gerekli",
                "eksikler": [f"API anahtarı: {', '.join(ok_eks[1])}"] if ok_eks[1] else [],
                "eksik_modeller": [],
                "yapilacak": "" if ok_eks[0] else f"Ayarlar > API Anahtarları bölümünden {', '.join(ok_eks[1])} gir.",
            })(bulut_anahtar_hazir(bm_id))
            for bm_id in BULUT_MOTORLAR
        },
    }


def sahne_kaynak_coz(sahne, mod, varsayilan_motor="wan"):
    """Tek doğruluk kaynağı: bir sahnenin gerçekte nereden üretileceğini belirler."""
    if mod == "maskot":
        return {"kaynak": "maskot", "motor": None, "klip": "", "etiket": "Maskot + bilgi kartı"}
    klip = str(sahne.get("klip") or "").strip()
    if klip:
        return {"kaynak": "mp4", "motor": None, "klip": klip, "etiket": f"Yüklenmiş MP4 ({os.path.basename(klip)})"}
    motor = sahne.get("motor") or varsayilan_motor or "wan"
    if motor not in MOTOR_BILGI:
        raise ValueError(f"Geçersiz sahne motoru: {motor}")
    return {"kaynak": "motor", "motor": motor, "klip": "", "etiket": MOTOR_BILGI[motor]["ad"]}


def gereksinim_kontrol(senaryo, durumlar=None):
    """Yalnız seçilen üretim yolunun ve sahnelerin gerçekten ihtiyaç duyduğu bileşenleri denetler."""
    durumlar = durumlar or motor_durumlari()
    mod = senaryo.get("mod", "maskot")
    varsayilan = senaryo.get("varsayilan_motor", "wan")
    engeller = []
    uyarilar = []
    kullanilan = set()

    if mod != "maskot":
        for i, sahne in enumerate(senaryo.get("sahneler", []), 1):
            cozum = sahne_kaynak_coz(sahne, mod, varsayilan)
            if cozum["kaynak"] != "motor":
                continue
            m = cozum["motor"]
            kullanilan.add(m)
            bilgi = durumlar[m]
            if m == "blender" and not bilgi["kurulu"]:
                engeller.append(f"{i}. sahne için Blender 4.2+ gerekli (kurulu değil).")
            elif m == "wan" and bilgi["eksikler"]:
                engeller.append(f"{i}. sahne (Wan) için eksik: {', '.join(bilgi['eksikler'])}.")
            elif m == "ltx":
                if bilgi["eksikler"]:
                    ek = f" — {bilgi['yapilacak']}" if bilgi.get("yapilacak") else ""
                    engeller.append(f"{i}. sahne (LTX) için eksik: {', '.join(bilgi['eksikler'])}{ek}")
                elif bilgi["ilk_indirme_gerekli"]:
                    modeller = ", ".join(bilgi.get("eksik_modeller") or ["LTX ağırlıkları"])
                    uyarilar.append(f"{i}. sahne (LTX): ortam hazır; ilk çalışmada indirilecek: {modeller}.")
            elif m == "framepack":
                if bilgi["eksikler"]:
                    engeller.append(f"{i}. sahne (FramePack) için eksik: {', '.join(bilgi['eksikler'])}.")
                elif bilgi["ilk_indirme_gerekli"]:
                    engeller.append(f"{i}. sahne (FramePack) için eksik ağırlık: {', '.join(bilgi.get('eksik_modeller') or [])}.")
            elif bulut_motor_mu(m):
                if bilgi["eksikler"]:
                    engeller.append(f"{i}. sahne ({bilgi['ad']}) için eksik: {', '.join(bilgi['eksikler'])}.")
                else:
                    uyarilar.append(f"{i}. sahne ({bilgi['ad']}) ücretli bulut API ile üretilecek.")
            if m in ("wan", "ltx", "framepack") and not sahne.get("ilk_kare_dosya"):
                ik_m = sahne.get("ilk_kare_motor") or "flux"
                if ik_m == "longcat":
                    lc = longcat_hazirlik_denetle()
                    if not lc["uretime_hazir"]:
                        engeller.append(f"{i}. sahne ilk karesi (LongCat) hazır değil.")
                elif ik_m == "yukle":
                    engeller.append(f"{i}. sahne için 'Kendi görselini yükle' seçili ama görsel yüklenmedi.")
                elif ik_m == "flux" and m == "framepack" and not durumlar["temel"]["flux"]["uretime_hazir"]:
                    engeller.append(f"{i}. sahne (FramePack) ilk karesi için FLUX.2 klein 4B gerekli.")

    if mod != "video":
        for i, sahne in enumerate(senaryo.get("sahneler", []), 1):
            kart = sahne.get("kart") or {}
            if kart.get("tur") == "gorsel" and kart.get("istem") and not os.path.isfile(kart["istem"]):
                if not durumlar["temel"]["flux"]["uretime_hazir"]:
                    engeller.append(f"{i}. sahnedeki yapay zekâ görsel kartı için FLUX.2 klein 4B gerekli.")

    for m in sorted(kullanilan):
        if MOTOR_BILGI[m].get("ticari_serbest") is False:
            uyarilar.append(f"{MOTOR_BILGI[m]['ad']}: {MOTOR_BILGI[m]['lisans_uyari']}")

    return {
        "engeller": list(dict.fromkeys(engeller)),
        "uyarilar": list(dict.fromkeys(uyarilar)),
        "kullanilan_motorlar": sorted(kullanilan),
    }


def _maskot_poz_png_bul(maskot_klasor, poz):
    if not maskot_klasor:
        return None
    dizin = ROOT / maskot_klasor
    if not dizin.is_dir():
        return None
    for aday_ad in (f"{poz}.png", "anlatiyor.png", "maskot.png"):
        aday = dizin / aday_ad
        if aday.is_file():
            return aday
    return None


def blender_uret(
    calis,
    kaynak,
    sure,
    poz,
    ffmpeg,
    hareket=None,
    kamera=None,
    *,
    ayar=None,
    maskot_klasor=None,
    tek_kare=False,
):
    exe = blender_yolu()
    if not exe:
        raise ValueError("Blender bulunamadı. blender.org'dan Blender 4.2 veya daha yeni bir sürüm kur "
                         "(farklı bir klasöre kurduysan BLENDER_YOLU ortam değişkenine blender.exe yolunu yaz).")
    with tempfile.TemporaryDirectory() as tmp:
        cfg = dict(ayar) if isinstance(ayar, dict) else {}
        if tek_kare:
            cfg["tek_kare"] = True
        cfg.setdefault("ornek", 32 if tek_kare else 16)
        # Takılan bir render sonsuza kadar beklemesin: ~1,5 sn/kare + açılış payı
        cfg.setdefault("zaman_siniri", 90 + float(sure) * 24 * 1.5)
        if maskot_klasor and not cfg.get("karakter_turu"):
            cfg["karakter_turu"] = "3d_robot" if maskot_klasor == "maskot" else "maskot_sahne"
        if cfg.get("karakter_turu") == "maskot_sahne" and not cfg.get("maskot_png"):
            poz_etkin = cfg.get("poz") or poz or "anlatiyor"
            ham_png = _maskot_poz_png_bul(maskot_klasor or "maskot", poz_etkin)
            if ham_png is not None:
                from uretim.maskot_gorsel import maskot_katmani
                seffaf_yol = os.path.join(tmp, "maskot_seffaf.png")
                with open(seffaf_yol, "wb") as f:
                    f.write(maskot_katmani(str(ham_png)))
                cfg["maskot_png"] = seffaf_yol

        cmd = [
            exe, "-b", "--factory-startup", "-noaudio", "-q", "--python-exit-code", "1", "-P",
            str(ROOT / "uretim/blender_sahne.py"), "--",
            tmp, str(sure), str(cfg.get("poz") or poz or "anlatiyor"),
            str(cfg.get("hareket") or hareket or ""), str(cfg.get("kamera") or kamera or "yavas_gecis"),
        ]
        if cfg:
            cfg_yol = os.path.join(tmp, "blender_cfg.json")
            with open(cfg_yol, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False)
            cmd.append(cfg_yol)
        try:
            calis(cmd)
        except RuntimeError as hata:
            if "BLENDER_ZAMAN_ASIMI" in str(hata):
                raise RuntimeError(
                    f"Blender render'ı {cfg['zaman_siniri']:.0f} sn sınırını aştı ve durduruldu. Klip süresini kısalt "
                    "ya da ekran kartını kullanan diğer programları (oyun, başka üretim) kapatıp tekrar dene."
                ) from hata
            raise

        if tek_kare:
            ilk_png = os.path.join(tmp, "0001.png")
            if not os.path.isfile(ilk_png):
                raise RuntimeError("Blender önizleme karesi (0001.png) oluşmadı.")
            os.makedirs(os.path.dirname(os.path.abspath(kaynak)), exist_ok=True)
            shutil.copyfile(ilk_png, kaynak)
            return

        uzanti = os.path.splitext(str(kaynak).lower())[1]
        seffaf = uzanti == ".webm"
        gecici = str(kaynak) + ".tmp" + (uzanti if uzanti in (".webm", ".mov") else ".mp4")
        if uzanti == ".mov":
            # ProRes 4444 + alfa: Premiere / DaVinci / CapCut masaüstünde şeffaf katman olarak açılır
            calis([
                ffmpeg, "-y", "-loglevel", "error", "-framerate", "24", "-i",
                str(Path(tmp) / "%04d.png"),
                "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0", gecici,
            ])
        elif seffaf:
            calis([
                ffmpeg, "-y", "-loglevel", "error", "-framerate", "24", "-i",
                str(Path(tmp) / "%04d.png"),
                "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "28",
                "-deadline", "realtime", "-cpu-used", "4", "-auto-alt-ref", "0", gecici,
            ])
        else:
            calis([
                ffmpeg, "-y", "-loglevel", "error", "-framerate", "24", "-i",
                str(Path(tmp) / "%04d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", gecici,
            ])
        os.replace(gecici, kaynak)


def ltx_uret(calis, resim, istem, kaynak, *, genislik=288, yukseklik=512, kare=49, fps=24, tohum=42):
    repo = ROOT / "motorlar/LTX-Video"
    python = repo / ".venv/Scripts/python.exe"
    cli = ROOT / "uretim/ltx_cli.py"
    if not python.exists() or not cli.exists():
        raise ValueError("LTX için önce LTX-Kurulum.bat dosyasını çalıştırın.")
    eksik_pkt = _ltx_paketleri_denetle(python)
    if eksik_pkt:
        raise ValueError("LTX ortamında eksik paket var: " + ", ".join(eksik_pkt))
    gecici = str(kaynak) + ".tmp.mp4"
    calis([
        str(python), str(cli),
        "--resim", str(resim),
        "--istem", str(istem),
        "--cikti", gecici,
        "--genislik", str(int(genislik)),
        "--yukseklik", str(int(yukseklik)),
        "--kare", str(int(kare)),
        "--fps", str(int(fps)),
        "--tohum", str(int(tohum)),
    ], cwd=ROOT)
    if not os.path.isfile(gecici) or os.path.getsize(gecici) <= 1024:
        raise RuntimeError("LTX beklenen MP4 dosyasını üretmedi.")
    os.replace(gecici, kaynak)


def framepack_uret(
    calis,
    resim,
    istem,
    kaynak,
    sure=1.0,
    adim=16,
    *,
    tohum=42,
    gs=10.0,
    teacache=True,
    bellek_koru_gb=-1.0,
    crf=18,
):
    repo = ROOT / "motorlar/FramePack"
    python = repo / ".venv/Scripts/python.exe"
    cli = ROOT / "uretim/framepack_cli.py"
    if not python.exists() or not cli.exists():
        raise ValueError("FramePack ortamı eksik (FramePack.bat ile kurun).")
    gecici = str(kaynak) + ".tmp.mp4"
    calis([
        str(python), str(cli),
        "--resim", str(resim),
        "--istem", str(istem),
        "--cikti", gecici,
        "--sure", f"{max(1.0, min(10.0, float(sure or 1.0))):.1f}",
        "--adim", str(max(8, min(35, int(adim)))),
        "--gs", f"{max(1.0, min(20.0, float(gs))):.1f}",
        "--tohum", str(int(tohum)),
        "--bellek-koru-gb", f"{float(bellek_koru_gb):.1f}",
        "--crf", str(max(12, min(28, int(crf)))),
        "--teacache" if teacache else "--no-teacache",
    ], cwd=ROOT)
    if not os.path.isfile(gecici) or os.path.getsize(gecici) <= 1024:
        raise RuntimeError("FramePack beklenen MP4 dosyasını üretmedi.")
    os.replace(gecici, kaynak)


def longcat_gorsel_uret(calis, istem, cikti, genislik=576, yukseklik=1024, adim=20, rehber=4.5, tohum=42):
    python = ROOT / "motorlar/LTX-Video/.venv/Scripts/python.exe"
    cli = ROOT / "uretim/longcat_cli.py"
    if not python.exists() or not cli.exists():
        raise ValueError("LongCat-Image-Dev çalışma ortamı hazır değil.")
    calis([
        str(python), str(cli),
        "--istem", str(istem),
        "--cikti", str(cikti),
        "--genislik", str(int(genislik)),
        "--yukseklik", str(int(yukseklik)),
        "--adim", str(int(adim)),
        "--rehber", f"{float(rehber):.1f}",
        "--tohum", str(int(tohum)),
    ], cwd=ROOT)
    if not os.path.isfile(cikti) or os.path.getsize(cikti) <= 1024:
        raise RuntimeError("LongCat-Image-Dev geçerli PNG üretmedi.")
