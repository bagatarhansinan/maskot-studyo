# 2 — Video motoru yolu: lisans, hız, kalite ve dayanıklılık

Tarih: 2026-12-02 · Dal: `studyo-gelistirme` · Donanım: RTX 4060 Laptop 8 GB (WDDM), 16 GB RAM, Windows 11

Kapsam: video modunda sahne başına ilk kare (FLUX.2 / LongCat) → hareket (Wan 2.2 / LTX-Video / FramePack / bulut) yolu.
Ücretli bulut API'si çağrılmadı; yeni bileşen eklenmedi (yalnız mevcut diffusers/torch özellikleri kullanıldı).

## 1. Kurulu motorlar ve lisans denetimi

| Bileşen | Kurulu mu | Lisans | Ticari kullanım | Kaynak |
|---|---|---|---|---|
| Wan 2.2 TI2V-5B (hareket) | Evet (HF önbelleği, ~32 GB) | Apache-2.0 | Serbest | https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers · https://github.com/Wan-Video/Wan2.2/blob/main/LICENSE.txt |
| FLUX.2 [klein] 4B (ilk kare) | Evet (~15 GB) | Apache-2.0 | Serbest | https://huggingface.co/black-forest-labs/FLUX.2-klein-4B |
| LongCat-Image-Dev (ilk kare) | Evet (~28 GB) | Apache-2.0 | Serbest | https://huggingface.co/meituan-longcat/LongCat-Image-Dev |
| LTX-Video 2B 0.9.6 distilled (hareket) | Evet (motorlar/LTX-Video) | LTX-Video Open Weights License (kod Apache-2.0) | **Kısıtlı**: yıllık geliri ≥ 10 M$ olan kuruluş ücretli lisans almalı; Ek A kullanım yasakları; lisans veren uzaktan kısıtlama hakkı saklı tutuyor | https://huggingface.co/Lightricks/LTX-Video/blob/main/LTX-Video-Open-Weights-License-0.X.txt |
| LTX metin kodlayıcı (PixArt-XL-2-1024-MS T5) | Evet (~18 GB) | CreativeML OpenRAIL++-M | Kullanım kısıtlı | https://huggingface.co/PixArt-alpha/PixArt-XL-2-1024-MS |
| FramePack (hareket) | Evet (motorlar/FramePack) | Kod Apache-2.0; ağırlık HunyuanVideo = Tencent Hunyuan Community License | **Kısıtlı**: AB, Birleşik Krallık, Güney Kore'de geçersiz; 100 M MAU eşiği; AUP | https://github.com/lllyasviel/FramePack · https://huggingface.co/tencent/HunyuanVideo/blob/main/LICENSE |
| FramePack görüntü kodlayıcı (lllyasviel/flux_redux_bfl) | Evet | FLUX.1 [dev] Non-Commercial (FLUX.1-Redux-dev'den) | **Ticari değil** | https://huggingface.co/black-forest-labs/FLUX.1-Redux-dev |
| FramePackI2V_HY | Evet | Model kartında lisans alanı yok (HunyuanVideo türevi) | Belirsiz → kısıtlı sayıldı | https://huggingface.co/lllyasviel/FramePackI2V_HY |
| Blender (3D) | Kullanıcı kurulumu | GPL (render çıktısı kullanıcınındır) | Serbest | https://www.blender.org/about/license/ |
| Bulut motorları (fal, BytePlus, Kling, Veo…) | Anahtara bağlı | Hizmet sözleşmesi | Sağlayıcının şartlarına bağlı | — (çağrılmadı) |

Sonuç: Yalnız **Wan 2.2 + FLUX.2 / LongCat** zinciri MIT/Apache-2.0 ölçütüne uyuyor. Varsayılan motor zaten `wan` idi; öyle bırakıldı
ve arayüzde "Önerilen" olarak öne alındı. LTX ve FramePack silinmedi; arayüzde, README'de ve plan uyarılarında
"⚠ Ticari kullanım lisansı kısıtlı" etiketi gösteriliyor.

## 2. Araştırma özeti (8 GB I2V hızlandırma, kalite, tutarlılık)

| Konu | Bulgu | Uygulandı mı |
|---|---|---|
| fp8 depolama (layerwise casting) | Wan'da zaten vardı; FLUX dönüştürücüsünde yoktu → bf16 (~8 GB) paylaşımlı belleğe taşıyordu | **Evet** (FLUX, ölçüldü: 236/336 sn → 45/117 sn) |
| VAE döşeme (tiling) | Wan VAE döşemesiz 8 GB'ta paylaşımlı belleğe taşıp takılıyor (E3); 512/448 döşeme varsayılandan 2× hızlı çözüyor, SSIM 0.98 | **Evet** (zorunlu + 512/448) |
| Model CPU offload vs grup offload | model offload 8 GB'ta takıldı (E2); grup offload (blok, stream) kararlı | **Evet** (11.5 GB altında grup offload'a zorlanıyor) |
| UMT5 istem kodlama | CPU'da 512 token ~120-200 sn; 226 token kodlayıp sıfırla 512'ye doldurmak aynı gömmeyi ~2.3× hızlı veriyor (Wan metin maskesi zaten dolguyu sıfırlıyor) | **Evet** + disk önbelleği (`cikti/.prompt_onbellek`) |
| Model yüklemelerini toplama | Her sahne için FLUX/Wan yeniden yükleniyordu | **Evet** (FLUX tek yükleme, Wan tek yükleme; hata olursa sahne sahne eski yola dönülüyor) |
| `cudnn.benchmark` | Wan 3D VAE'de her yeni şekil için kıyaslama yapıp E1'i ~2× yavaşlattı | **Evet** (video.py'den kaldırıldı) |
| Adım distilasyonu (FastWan2.2-TI2V-5B, Apache-2.0, 3-4 adım DMD) | Örnekleme süresini ~4× kısaltabilir; dönüştürücü ~9.3 GiB indirme | **Hayır** — indirme izin denetimince engellendi; öneri (bkz. §6) |
| lightx2v distill LoRA'ları | Yalnız Wan 2.2 A14B için; 5B'ye uygun değil | Hayır |
| diffusers önbellekleri (FirstBlockCache, MagCache, TaylorSeer, PAB, FasterCache) | Wan 5B'de doğrulanmış ayar yok; 12-16 adımda atlama payı düşük | Hayır (risk/kazanç düşük) |
| Resmî negatif istem | Wan resmî Çince negatif istemi + "deformed hands, extra hands, watermark, text" | **Evet** — baz testteki istenmeyen el belirmesi kayboldu (E1) |
| İstem formülü | Alibaba rehberi: özne + sahne + hareket + kamera; I2V'de ilk kare tarifini istemde tekrar etmek tutarlılığı artırıyor | **Evet** (Wan istemi = hareket + ilk kare tarifi; kurgu.py yönergesi) |
| Sahneler arası tutarlılık | Her ilk karede aynı stil ifadesini tekrar etmek | **Evet** (kurgu.py LLM yönergesi) |
| Çözünürlük | Wan TI2V-5B 720p (704×1280) eğitimli; 480p'de ayrıntı kaybı, VAE 16×16×4 sıkıştırma | **Evet** (dengeli = 720p, hızlı = 480p) |

## 3. Değişiklikler (dosya:satır)

- `uretim/ek_motor.py:36` `_LISANS` (Apache / LTX / Hunyuan etiket + uyarı); `:50` `MOTOR_BILGI` her motora `lisans`, `ticari_serbest`, `lisans_uyari`, `ozet` (süre · kalite · VRAM); `GORSEL_MOTOR_BILGI` FLUX/LongCat Apache-2.0; `:673` `gereksinim_kontrol` kısıtlı lisanslı motor kullanılırsa plan uyarısı.
- `uretim/anlatim.py:648` `_ilk_kare_ayari` (FLUX ilk kare 704×1280, birleşik Wan istemi); `:676-706` `_WAN_720P`, `_wan_isi`, `_wan_komutu` (hız moduna göre 480p/720p, kare/adım); `:708` `_toplu_on_hazirlik` (tek FLUX yüklemesi, istem ön-kodlama, tek Wan yüklemesi, hata olursa sahne sahne); `:786-829` `bellek_hatasi_mi`, `dusuk_bellek_profili` (Wan 480p/33 kare/grup offload, LTX 33 kare, FramePack koruma 6 GB + TeaCache); `:964-1025` `_hareketlendir` + bellek hatasında düşük profille bir kez yeniden deneme, uyarı olayı ve anlaşılır Türkçe hata.
- `uretim/video.py:31` resmî negatif istem; `:52-89` UMT5 226 token + 512'ye dolgu, disk önbelleği, `--kodla` alt süreci; `:91-125` `pipe_yukle` (8 GB'ta grup offload'a zorlama, zorunlu VAE döşeme 512/448, `cudnn.benchmark` kaldırıldı); `:127` `video_uret` (ilerleme satırları "Wan: …", çizim/kod çözme süresi, tepe VRAM); `:212` `toplu_uret` (`--toplu`).
- `uretim/gorsel.py:27` `_pipe_yukle` ayrıldı + 8 GB'ta FLUX dönüştürücüsüne fp8 depolama; `:96` `toplu_uret` (`--toplu`, tek yükleme).
- `uretim/kurgu.py:708` Wan hareket yönergesi (formül, el/yeni nesne ekleme yasağı, 480p-720p); ilk karelerde ortak stil ifadesi kuralı.
- `uygulama.py:915` `uyari` olayı (düşük profile geçiş panelde görünür); `:925` "Wan:/LTX:/FramePack:" satırları aşama açıklamasına yansır.
- `arayuz/index.html:230` "Video motoru" başlığı + "?" yardım; `:541` hız düğmelerinde Wan çözünürlüğü/adımı.
- `arayuz/app.js:25` `video-motor` yardım metni; `:239-240` motor kartında özet + lisans etiketi (kısıtlıysa ⚠ kırmızı); `:674`, `:2352` sahne motoru seçiminde lisans işareti, Wan ilk sırada; Wan gelişmiş ayarları kapalı `<details>`.
- `arayuz/app.css` `.motor-ozet`, `.motor-lisans`, `.motor-lisans.kisitli`.
- `README.md:26` Wan "önerilen, Apache-2.0", ölçülen süre; LTX/FramePack "⚠ Ticari kullanım lisansı kısıtlı"; `:32` "Model lisansları (ticari kullanım)" tablosu.
- `tests/test_video_motoru.py` (yeni, 5 test): lisans etiketleri ve plan uyarısı; bellek hatası tanıma / düşük profil; toplu hazırlıkta tek yükleme, işlerin gerçek `video_uret`/`gorsel.toplu_uret` imzalarına uyması; toplu Wan bellek hatasında sahne sahne + 480p yeniden deneme.

## 4. Ölçümler

Tüm testler gerçek video modu üretimi (API `POST /api/uret`), 2 sahne, Wan + FLUX, müzik yok. Çıktılar `cikti/gelistirme_testleri/`.

### Baz (eski kod, `video_tur0`, hızlı 480p, 33 kare, 12 adım)
Toplam **865 sn**. FLUX 432×768: 86 + 100 sn. Wan sahne 1: 286 sn (UMT5 kodlama 122, yükleme 58, örnekleme 58 ≈ 4.8 sn/adım, VAE 47). Wan sahne 2: 263 sn.
Çıktı 1080×1920 h264+aac 5.47 sn. Kusur: 1. sahnede istenmeyen, bozuk bir el belirdi; 2. sahnede buhar aşırı büyüdü.

### Deneyler (aynı tohum/resim, `deney/`)
| # | Ayar | Sonuç |
|---|---|---|
| E1 | yeni negatif + birleşik istem | istenmeyen el yok; ama `cudnn.benchmark` yüzünden örnekleme 112, VAE 92 sn |
| E2 | model CPU offload | 4.5 dk adım yok, paylaşımlı belleğe taştı → durduruldu |
| E3 | VAE döşemesiz | 7.7 GB'ta takıldı → döşeme zorunlu yapıldı |
| E5 | yeni kod, varsayılan döşeme | 177 sn (örnekleme 67.8, VAE 49), tepe 1.34 GB |
| E6 | döşeme 512/448 | VAE 22.9 sn, toplam 130 sn, SSIM 0.98 (E5'e göre) |
| E7 | 704×1280, 33 kare, 12 adım | örnekleme 164 sn (13.7 sn/adım), VAE 49, toplam 283 sn, belirgin daha keskin |
| F1 | FLUX 704×1280 bf16 → fp8 dönüştürücü | 236/336 sn → 45/117 sn, görsel fark yok |
| F2 | FLUX metin kodlayıcı da fp8 | `Promotion for Float8 Types is not supported` → uygulanmadı |

### Tur 1 — dengeli (720p, 49 kare, 16 adım), "Yağmurlu bahçe"
Toplam **1705 sn** (6.1 sn video). FLUX toplu 2 kare (bf16, 704×1280): 236 + 336 sn ← darboğaz. Wan istem kodlama (2 istem) ~92 sn;
Wan tek yükleme 31 sn; sahne 1: çizim 332 + VAE 73 sn; sahne 2: çizim 343 + VAE 70 sn (~21 sn/adım).
ffprobe: h264 1080×1920 30 fps 183 kare + aac, 6.10 sn. Kareler: damlalar düşüyor, salyangoz ilerliyor; el/deformasyon yok, altyazı doğru.
Geliştirme → FLUX fp8 (F1), gorsel.py belge satırı düzeltildi, süre etiketleri ölçüme göre dolduruldu.

### Tur 2 — hızlı (480p), baz senaryonun aynısı (aynı tohumlar)
Toplam **666 sn** (baz 865 sn → **%23 daha kısa**, üstelik ilk kareler 432×768 yerine 704×1280). FLUX toplu (fp8): 56 + 117 sn.
Wan sahne başına **~92 sn** (baz ~275 sn → 3×): çizim 70/68 sn (~5.7 sn/adım), VAE 24/22 sn; tek model yüklemesi, istemler önbellekten.
ffprobe: h264 1080×1920 30 fps 168 kare + aac, 5.60 sn. Kareler: bazdaki istenmeyen el yok, buhar doğal boyutta, 2. sahnede eller ve fincan tutarlı.
Kusur: 1. sahnenin sonunda kupa hafif saydamlaşıyor (480p · 12 adımın sınırı) → hızlı mod taslak içindir; son sürüm için "dengeli" (720p) önerisi
yardım metninde. FLUX'ta 2. kare hep ~2× yavaş: empty_cache denendi (41/109 sn), fark yok; neden bf16 Qwen3-4B metin kodlayıcının (~8 GB) taşması (§6).

### Tur 3 — hızlı, **16:9**, 3 sahne: 1 kullanıcı MP4'ü (dikey, yönü uyumsuz) + 2 Wan, "Dağ gölü"
Toplam **674 sn** (8.2 sn video). FLUX toplu 1280×704: 65 + 84 sn. Wan 832×480: 97 + 91 sn (çizim 70/68, VAE 26/22).
ffprobe: h264 1920×1080 30 fps 246 kare + aac, 8.20 sn. Kareler: dikey MP4 kırpılarak yatayı doldurdu, göl/kayık sahneleri aynı ışık ve
stil ifadesiyle tutarlı, bozulma yok.
Bulunan hata → düzeltildi: toplu hazırlıkta aşama kimlikleri `gorsel_1` / `klip_1` sabit yazılmıştı; 1. sahne MP4 olunca arayüz yanlış
sahneyi "çalışıyor" gösteriyordu (`uretim/anlatim.py:745`, `:771`). Ayrıca yardım metnine "Hızlı mod taslak içindir; son sürümü Dengeli ile üret" eklendi.

### Son test
Tüm düzeltmelerle, **dengeli 720p**, 9:16, 3 sahne (1 kullanıcı MP4'ü + 2 Wan), "Sonbahar ormanı".
Toplam **1293 sn** (7.4 sn video). Aynı ayarlı Tur 1'e göre (2 Wan sahnesi, 1705 sn) **~410 sn daha kısa**; kazanç FLUX fp8'den:
FLUX 704×1280: 64 + 99 sn (Tur 1: 236 + 336). Wan: çizim 313/330 sn, VAE 69/69 sn.
Aşama kimlikleri doğru (`klip_1` MP4 → `gorsel_2`, `klip_2`, `gorsel_3`, `klip_3`), tüm aşamalar "tamamlandı".
ffprobe: h264 1080×1920 30 fps 222 kare + aac, 7.40 sn. Kareler: yapraklar düşüyor, sincap başını çeviriyor, anatomi tutarlı, bozulma yok.
Birim testleri: 79/79 geçti (önceki ajanın 74 testi dahil); `node --check arayuz/app.js` temiz.

### Özet tablo
| Üretim | Mod | Sahne (Wan) | Toplam | Wan / sahne | FLUX / kare |
|---|---|---|---|---|---|
| Baz (eski kod) | hızlı 480p | 2 | 865 sn | ~275 sn | 86-100 sn (432×768) |
| Tur 1 | dengeli 720p | 2 | 1705 sn | ~410 sn | 236-336 sn (704×1280, bf16) |
| Tur 2 | hızlı 480p | 2 | **666 sn** | **~92 sn** | 56-117 sn (704×1280, fp8) |
| Tur 3 | hızlı 16:9 | 2 + MP4 | 674 sn | ~94 sn | 65-84 sn (1280×704) |
| Son test | dengeli 720p | 2 + MP4 | **1293 sn** | ~390 sn | 64-99 sn |

## 5. Kaynaklar
- Wan 2.2 model kartı ve lisans: https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers
- Wan 2.2 resmî ayarlar (adım 50, rehber 5, flow_shift 5, negatif istem, text_len 512): https://github.com/Wan-Video/Wan2.2/blob/main/wan/configs/shared_config.py · https://github.com/Wan-Video/Wan2.2/blob/main/wan/configs/wan_ti2v_5B.py
- diffusers önbellek yöntemleri: https://huggingface.co/docs/diffusers/main/en/optimization/cache
- diffusers bellek (grup offload, layerwise casting, VAE tiling): https://huggingface.co/docs/diffusers/main/en/optimization/memory
- FastWan2.2-TI2V-5B (Apache-2.0, 3-4 adım): https://huggingface.co/FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers · örnek I2V kullanımı: https://huggingface.co/spaces/KingNish/wan2-2-fast
- lightx2v distill LoRA (yalnız A14B): https://huggingface.co/lightx2v
- Alibaba Wan istem rehberi: https://help.aliyun.com/en/model-studio/text-to-video-prompt
- LTX-Video lisansı: https://huggingface.co/Lightricks/LTX-Video/blob/main/LTX-Video-Open-Weights-License-0.X.txt
- HunyuanVideo lisansı: https://huggingface.co/tencent/HunyuanVideo/blob/main/LICENSE
- FLUX.1 [dev] ticari olmayan lisans: https://huggingface.co/black-forest-labs/FLUX.1-Redux-dev

## 6. Kalan riskler ve öneriler
- **FastWan2.2-TI2V-5B önerisi (en büyük kazanç):** Apache-2.0, 3-4 adım; Wan örneklemesini ~4× kısaltması beklenir. İndirme (~9.3 GiB
  dönüştürücü) bu oturumda izin denetimince engellendi; kullanıcı `huggingface-cli download FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers`
  ile indirirse `video.py`'de yalnız dönüştürücü yolu + `rehber=0`, `adim=4`, UniPC `flow_shift=8` gerekir. Denenmedi.
- **FLUX metin kodlayıcı taşması:** Qwen3-4B bf16 (~8 GB) 8 GB karta sığmıyor; tepe 7.8 GB, 2. kare hep ~2× yavaş. fp8 katman dönüşümü
  float8 yükseltme hatası veriyor. Çözüm adayı: istem gömmelerini tek seferde önceden hesaplayıp kodlayıcıyı boşaltmak (Wan'da yapıldığı gibi).
- Hızlı modda (480p · 12 adım) ince nesnelerde hafif saydamlaşma görülebiliyor; dengeli mod ~2.5× daha uzun ama temiz.
- Dengeli mod 8 GB'ta sahne başına ~7 dk; uzun videolarda (10+ sahne) toplam süre saatleri bulabilir.
- Bellek hatasında düşük profil yolu sahte testle doğrulandı; gerçek OOM üretilmedi (8 GB'ta grup offload ile hiç OOM olmadı).
- Bulut motorları yalnız mevcut sahte testlerle doğrulandı; hiçbir ücretli API çağrılmadı.
- `gorsel.py`'de `torch_hiz_ac` (cudnn.benchmark) hâlâ açık; FLUX 2D olduğu için zararı ölçülmedi.
- diffusers önbellekleri (FirstBlockCache vb.) Wan 5B'de denenmedi; FastWan ile birlikte ayrıca ölçülmeli.
- LTX/FramePack ağırlıklarının lisansları değişebilir; README tablosu 2026-12-02 tarihli bilgiye dayanır.
