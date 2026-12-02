# 6 — Wan Turbo: FastWan2.2-TI2V-5B (3 adım, DMD) entegrasyonu

Tarih: 2026-12-02 · Dal: `studyo-gelistirme` · Donanım: RTX 4060 Laptop 8 GB, 16 GB RAM, Windows 11

Kapsam: indirilen FastWan2.2-TI2V-5B-FullAttn-Diffusers dönüştürücüsünü mevcut Wan yoluna isteğe bağlı "Turbo" olarak bağlamak.
FastVideo çerçevesi kurulmadı; yalnız diffusers 0.43 kullanıldı. Ücretli API yok, yeni bağımlılık yok, commit yok.

## 1. Model kartı (README.md) ve uygulanan ayar

| Konu | Kart | Uygulama |
|---|---|---|
| Lisans | Apache-2.0 | README lisans tablosuna eklendi |
| İçerik | yalnız `transformer/` (bf16, 9.3 GiB) + `model_index.json` (`WanDMDPipeline`, `expand_timesteps: true`) | VAE, UMT5, zamanlayıcı yapılandırması Wan 2.2 TI2V-5B'den |
| Adım | 3 adım, `--dmd-denoising-steps "1000,757,522"` | `TURBO_ADIMLAR = (1000, 757, 522)` |
| Rehber | DMD: rehbersiz | `rehber=1.0` → diffusers CFG'yi kapatır (tek ileri geçiş / adım) |
| Zamanlayıcı | FastVideo `DmdDenoisingStage`: x0 = x_t − σ·v, sonraki σ'ya **taze gürültüyle** yeniden gürültüleme, σ = t/1000 | `DmdZamanlayici` (diffusers zamanlayıcı arayüzü: `set_timesteps`, `step`, `order`) |
| Çözünürlük | 121×704×1280'de eğitildi, her çözünürlüğü destekler | Dengeli 720p, Hızlı 480p (mevcut kural) |

Korunanlar: fp8 katman depolama, blok bazlı grup offload, döşemeli VAE 512/448, UMT5 istem disk önbelleği, `--toplu` tek yükleme,
bellek hatasında düşük profil. Turbo yalnız dönüştürücüyü ve zamanlayıcıyı değiştirir.

## 2. Ölçüm — aynı resim + istem + tohum, 704×1280, 49 kare

Referans: `cikti/video_tur1_yagmur_e1d014/assets/klip_0_referans.png`, istem oradaki `wan_isler.json`, tohum 11. Normal = 16 adım, rehber 5 (dengeli mod).
Süreler tek sahne CLI çalıştırmasıdır (yükleme dahil). Çıktılar `cikti/gelistirme_testleri/fastwan/`.

| Test | Motor | Çizim | Kod çözme | Toplam | Tepe VRAM (torch) |
|---|---|---|---|---|---|
| Ölçüm (yağmur, 9:16) | Normal Wan | 325.5 sn | 70.3 sn | 466.7 sn | 3.39 GB |
| | **Turbo** | **38.7 sn** | 65.6 sn | **123.6 sn** | 3.36 GB |
| Tur 1 (sincap, 9:16) | Normal | 325.5 | 71.3 | 472.9 | 3.39 |
| | Turbo 3 adım | 45.4 | 70.7 | 118.7 | 3.36 |
| | Turbo 4 adım (…,261) | 41.1 | 68.9 | 111.5 | 3.36 |
| | Turbo + ilk kareye çapa (900/800 başlangıç) | 31-33 | 69 | 101-104 | 3.36 |
| Tur 2 (el + fincan, 9:16) | Normal | 329.5 | 71.4 | 465.9 | 3.39 |
| | Turbo 720p | 32.3 | 68.5 | 102.5 | 3.36 |
| | Turbo 480p (480×832) | 26.5 | 34.9 | 63.6 | 3.05 |
| Tur 3 (göl, **16:9** 1280×704, CLI `--turbo`) | Normal | 325.1 | 70.0 | 444.2 | 3.35 |
| | Turbo | 36.9 | 68.1 | 123.9 | 3.32 |

Örnekleme ≈ **8-10× hızlı** (16 adım × 2 geçiş = 32 geçiş → 3 geçiş). Kod çözme değişmediği için sahne başına toplam ≈ **3.5-4× hızlı**
(720p). 480p'de normal "Hızlı" mod (~92 sn/sahne) ile Turbo 480p (63.6 sn) arası fark ≈ 1.5×. VRAM aynı (offload belirliyor).

### Görsel kalite (kare çıkarılarak; ölçütler `metrik.py` mantığıyla: kare farkı, Laplace keskinliği, ilk→son renk kayması)

| Test | Normal Wan | Turbo |
|---|---|---|
| Ölçüm (yağmur) | Referansa sadık, yavaş yakınlaşma, damla düşüyor | Yağmur çizgileri daha canlı; ama gökyüzü/arka plan değişiyor, keskinlik son karede 2.5× (aşırı keskinleşme) |
| Tur 1 (sincap, "kamera sabit") | Kafa çevirme doğal, sadık (keskinlik oranı 0.66) | **0→1. karede üslup sıçraması** (kontrast, beyaz göğüs, kulaklar değişiyor), kamera talimata rağmen yaklaşıyor; 4 adım aynı; çapa daha kötü (pozlama titremesi, titreme 0.6→2.1-2.4) |
| Tur 2 (el + fincan) | Sıcak gün ışığı korunuyor, fincan kalkıyor | El/fincan bozulmasız, buhar var; ama sıcak ışık soğuk/gri günışığına dönüyor (doygunluk 0.69, renk kayması 19.6) |
| Tur 3 (göl, sağa kaydırma) | Gün doğumu + sis korunuyor | Kaydırma doğru, bozulma yok; ama gün doğumu → mavi gündüz, sis azalıyor (renk kayması 19.3) |

Ortak sonuç: Turbo'da **bulanıklık, uzuv bozulması, titreme yok**; hareket akıcı. Asıl kusur **ilk kareye sadakatsizlik**: damıtma yalnız
metinden videoya (veri kullanılmadan) yapıldığı için model ilk karenin ışığını/rengini kendi kontrastlı üslubuna çekiyor, "kamera sabit"
gibi talimatlara daha az uyuyor. **Kalite eşdeğer değil → varsayılan normal Wan kaldı; Turbo isteğe bağlı taslak seçeneği.**

### Turlar arası ayarlar
- Tur 1 → 4 adım (`1000,757,522,261`) denendi: fark yok, 3 adım kaldı. İlk kare gizilinden "çapalı" başlangıç (SDEdit benzeri, 900/800)
  denendi: pozlama titremesi + daha fazla kayma → **uygulanmadı**.
- Tur 1 → 0. kare (referans) ile 1. kare arasındaki sert sıçrama nedeniyle Turbo çıktısında **referans kare atılıyor** (`video.py:241`); klip
  48 kare, montaj zaten sahne süresine uyduruyor.
- Tur 2 → 480p ölçüldü; yardım metnine Hızlı modda kazancın ≈1.5× olduğu yazıldı.
- Tur 3 → gerçek CLI yolu (`--turbo`) 16:9'da doğrulandı.

### Son test — uçtan uca üretim (API `POST /api/uret`, Turbo açık)
Video modu, dengeli 720p, 9:16, 2 Wan sahnesi (FLUX ilk kare), VoxCPM2 anlatım, müzik yok. `cikti/gelistirme_testleri/fastwan/son_test_turbo/`.
- Toplam **689 sn** (ses 50, FLUX toplu 78 + 117, **Wan Turbo toplu 110 + 97 sn/sahne** — tek yükleme, istemler önbellekten, montaj).
  Karşılaştırma: 2. rapor "Son test" dengeli normal Wan sahne başına ~390 sn.
- Tüm aşamalar "tamamlandı"; ffprobe: h264 1080×1920 30 fps 197 kare + aac, 6.57 sn. Kareler: yağmur ve buhar hareketli, altyazı doğru, bozulma yok.
- Plan tahmini (Turbo açık): 195 sn ≈ 3 dk (Turbo ölçümü yokken normal Wan ölçümü / 3.5); Turbo kapalı: 457 sn.
- Bulunan hata → düzeltildi: toplu Wan üretiminde sahne döngüsündeki süre ölçümü ~0 sn çıkıp atlanıyordu (önceden de vardı; geçmişte
  `wan` için yalnız eski tek sahne ölçümleri vardı). Artık toplu sürenin sahne başı ortalaması `wan` / `wan_turbo` olarak kaydediliyor (`anlatim.py:828-837`).

## 3. Değişiklikler (dosya:satır)
- `uretim/video.py:37-38` `TURBO_MODEL`, `TURBO_ADIMLAR`; `:41` `turbo_var()` (yalnız yerel önbellek, indirme yok); `:47` `DmdZamanlayici`;
  `:128` `pipe_yukle(offload, turbo)` — FastWan dönüştürücüsü + Wan'ın geri kalanı, `:146` DMD zamanlayıcı; `:185` ağırlık yoksa normal Wan'a düşme;
  Turbo'da `adim=3`, `rehber=1`, jeneratör zamanlayıcıya (tekrarlanabilir taze gürültü); `:241` referans kareyi atma; sonuçta `turbo`, gerçek kare sayısı;
  `:275` `toplu_uret` Turbo; `:306` `--turbo` bayrağı.
- `uretim/anlatim.py:602` `wan_turbo` klip parmak izine girer (Turbo aç/kapa sahneyi yeniden üretir; kapalı projelerin izi değişmez);
  `:737` `_wan_isi` → `turbo`; `:755` `_wan_komutu` → `--turbo`; `:828-837` toplu süre ölçümü; `:1088` tek sahne ölçümü `wan_turbo` anahtarıyla;
  `:1324` senaryodaki `wan_turbo` sahnelere aktarılır.
- `uretim/ek_motor.py:51` `WAN_TURBO_HIZ_KATI = 3.5`; `:561` FastWan ağırlık denetimi; `:595-596` `wan.turbo_hazir`, `turbo_kat`.
- `uygulama.py:389` senaryoda `wan_turbo`; `:471`, `:538-543` plan tahmini: Turbo ölçümü varsa o, yoksa normal Wan ölçümü / 3.5.
- `arayuz/index.html:271-272` Video motoru kutusunda "Wan hızı · Turbo (≈3,5 kat hızlı)" onay kutusu + "?"; ağırlık yoksa gizli.
- `arayuz/app.js:25` `wan-turbo` yardım metni (hız, bedeli, ne zaman kullanılır); `:257-261` görünürlük ve etiket; `:322-327` `TURBO_VARSAYILAN = false`,
  `turboAcik()` (ağırlık yoksa her zaman kapalı), değişiklik dinleyicisi; `:1136` senaryoya `wan_turbo`; proje açılışında geri yükleme.
- `README.md:39` lisans satırı (FastWan2.2-TI2V-5B, Apache-2.0); `:81` isteğe bağlı indirme komutu.
- `tests/test_fastwan.py` (yeni, 9 test): DMD adımları ve son adım matematiği, ara adımda tohumla tekrarlanan yeniden gürültüleme, iş/komut bayrağı,
  CLI argümanı, parmak izi, `turbo_hazir` yalnız ağırlık varken, olmayan model → `turbo_var()` False, toplu ölçüm olayı, plan tahmini (ölçümlü/ölçümsüz).
- Birim testleri: **110/110** geçti (önceki 101 + 9); `node --check arayuz/app.js` temiz; sunucu yeniden başlatıldı (127.0.0.1:7860, çalışır);
  tarayıcıda Video modunda kutu görünüyor, işaretlenince `senaryo().wan_turbo = true`, yardım balonu açılıyor, yatay taşma yok.

Deney dosyaları: `cikti/gelistirme_testleri/fastwan/deney.py` (adım listeleri), `deney2.py` (çapalı başlangıç, reddedildi), `tur_calistir.sh`,
karşılaştırma görselleri `olcum_karsilastirma.jpg`, `tur1_*.jpg`, `tur2_karsilastirma.jpg`, `tur3_karsilastirma.jpg`, `son_test/kareler.jpg`.

## 4. Kaynaklar
- FastWan2.2-TI2V-5B-FullAttn-Diffusers (Apache-2.0, 3 adım, `1000,757,522`): https://huggingface.co/FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers
- FastVideo DMD örnekleme (DmdDenoisingStage): https://github.com/hao-ai-lab/FastVideo
- Wan 2.2 TI2V-5B: https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers

## 5. Riskler ve atlananlar
- **İlk kareye sadakat düşük:** Turbo ışığı/rengi değiştirebiliyor (sıcak gün ışığı → gri gündüz, gün doğumu → mavi gökyüzü), nesne biraz
  farklı görünebiliyor. Bu yüzden varsayılan değil; yardım metni "taslak için, son sürümü Turbo kapalıyken üret" diyor.
- Referans kare atıldığı için Turbo klibi onaylı ilk kareyle birebir başlamıyor (sıçrama yerine küçük üslup farkı).
- `DmdZamanlayici` FastVideo kodu okunarak yeniden yazıldı (σ = t/1000 varsayımı, FastVideo'nun en yakın zaman adımı aramasıyla aynı); FastVideo
  çıktısıyla bire bir karşılaştırılmadı (çerçeve kurulmadı).
- Turbo ölçümleri 3 tohum/sahne üzerinden; 81+ kare, 1:1 ve LoRA'lı kullanım denenmedi. Bellek hatası yolu Turbo'da gerçek OOM ile denenmedi
  (tepe 3.4 GB, offload sayesinde).
- Plan tahmini Turbo ölçümü birikene kadar normal Wan ölçümünün 1/3.5'i; mevcut `wan` geçmişi eski hızlı mod ölçümlerinden (184 sn), kaba.
- FastWan dönüştürücüsü RAM'de bf16 yükleniyor (~10 GB) sonra fp8'e iniyor; 16 GB RAM'de sorun çıkmadı, ama başka büyük süreç açıkken risk.
- `diffusers` güncellemesinde `WanImageToVideoPipeline` döngüsü zamanlayıcıdan farklı alan isterse `DmdZamanlayici` güncellenmeli.
