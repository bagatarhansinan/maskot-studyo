# 1 — Maskotlu anlatım hattı: hız, görsel kalite ve HyperFrames uyumu

Tarih: 2026-12-02 · Dal: `studyo-gelistirme` · Donanım: RTX 4060 Laptop 8 GB, 16 GB RAM, 12 iş parçacığı

## Özet

| Ölçüm (aynı `animasyon/test_senaryo.json`, sıfırdan) | Önce (tur 0) | Sonra (son test) |
|---|---|---|
| Toplam süre | **283 sn** (4 dk 43 sn) | **180 sn** (3 dk) — %36 daha kısa |
| Seslendirme (VoxCPM2 + telaffuz) | 182,6 sn, 7 okuma (4. sahne 3 kez) | 108,8 sn, 5 okuma |
| Altyazı zamanlaması (Whisper GPU) | ~6 sn | ~6 sn |
| Fon müziği (ACE-Step) | ~28 sn | ~28 sn (önbellekte 0 sn) |
| HyperFrames render | 35,7 sn | 34,3 sn |
| Tek sahne metni değişince güncelleme (tur 3) | — | **87 sn** (yalnız o sahne okundu, müzik önbellekten) |
| `hyperframes check` | lint 1 hata (font), body çerçeve hatası | 0 hata; zamanlı öğe 56 → 24; "okunamaz satır" uyarısı 14 → 3 |

Testler: 70 → **74** test, hepsi geçiyor (`tts/.venv/Scripts/python.exe -m unittest discover -s tests`).

## Bulunanlar

1. **Telaffuz denetiminde yanlış alarm, gereksiz yeniden okuma.** 4. sahnede Whisper "VoxCPM"i "Vox CPM", "FLUX"u "Eflux", "HyperFrames"i "Hyper Frames" yazıyor; birebir eşleşme bunları "eksik" sayıp sahneyi 3 kez okutuyordu (~45 sn boşa). Seçilen yine ilk okumaydı.
2. **Denetim seri çalışıyordu.** Her okumadan sonra ekran kartı, Whisper işlemcide bitene kadar boş bekliyordu. Ölçüm: large-v3-turbo int8 işlemcide parça başına ~5,7 sn; beam 5 → 1 ve iş parçacığı sayısı neredeyse fark etmedi (Whisper 30 sn'lik pencereyi her durumda kodluyor; süreyi kodlayıcı belirliyor).
3. **Gerçek görsel hata: `<body class="maskot">` ile `.maskot` CSS kuralı çakışıyordu.** Maskot modunda `body`'ye maskot kutusunun kenarlığı, gölgesi ve `zipla` animasyonu uygulanıyordu. Kayıtta tüm karenin altında yuvarlak bir çerçeve görünüyordu (tur 0 karelerinde var, sonrasında yok).
4. **Müzik önbelleği iki kez işleniyordu.** Ducking sonucu `muzik.wav`'ın üstüne yazılıyordu. Önbellekten tekrar kullanılınca zaten kısılmış müzik yeniden kısılıp yeniden fade alıyordu. Ayrıca parmak izi süreyi 0,1 sn hassasiyetle tuttuğu için tek sahnenin yeniden okunması ACE-Step'i baştan çalıştırıyordu. Sidechain anlatımdan kısa kaldığı için müzik slotu da 0,45 sn kısa kalıyordu (`clip_media_fit` uyarısı).
5. **Altyazı her kelimede ayrı klipti** (56 zamanlı öğe). Grup her kelimede yeniden "zıplıyordu" (giriş animasyonu her klipte tekrar), HyperFrames `check` her kelimeyi ayrı satır sanıp "okunamaz" uyarısı veriyordu.
6. HyperFrames kuralları: CSS `@keyframes` sonlu olmalı (`infinite` vardı). `Segoe UI Variable` için `@font-face` olmadığından lint **hata** veriyordu (derleyici Segoe UI'yi zaten Roboto'ya eşliyordu). 9:16 güvenli alan dışına taşan altyazı ve kartlar vardı.
7. Komut satırından (`python uretim/anlatim.py …`) çıktı yönlendirilince cp1254 konsolda `UnicodeEncodeError` ile çöküyordu (sunucu `PYTHONIOENCODING` verdiği için panelde görünmüyordu).
8. Render darboğazı ekran görüntüsü yakalama (800 kare ~24 sn). `--workers 3/4/6`, `--gpu`, `--quality draft` ve degrade arka planı kaldırmak 28–33 sn arasında kaldı, anlamlı kazanç yok. Bu yüzden render ayarı değiştirilmedi.

## Değişiklikler (dosya:satır, son hâl)

### Hız
- `uretim/ses.py:157` — **Paralel telaffuz denetimi.** İlk turda her sahnenin ilk okuması ekran kartında arka arkaya üretiliyor. Whisper denetimi tek iş parçacıklı `ThreadPoolExecutor` ile işlemcide paralel yürüyor. Sorunlu çıkan sahne sonra yeniden okunuyor. Denetim sonuçları ana iş parçacığında yazdırılıyor, böylece ilerleme çubuğuna karışmıyor.
- `uretim/ses.py:48` `_deneme_uret` (tek okuma) ve `uretim/ses.py:64` `_parcalari_uret(..., ilk=)` — ilk tur sonucu yeniden kullanılıyor, retry mantığı aynı.
- `uretim/ses.py:27-45` — Whisper denetimi: `beam_size=1`, `without_timestamps=True`, `cpu_threads=çekirdek/2` (VoxCPM döngüsüne işlemci bırakmak için).
- `uretim/qa.py:90` `metin_ortusme._duyuldu` — Özel adlar bölünse de ("Vox CPM") veya yakın yazılsa da (difflib ≥ 0,8) kelime duyulmuş sayılıyor. Gerçekten farklı kelimeler hâlâ eksik ("binlerce/bişlerze" testi korunuyor).
- `uretim/anlatim.py:474-480` `muzik_ham_yolu`, `muzik_basamagi` ve `uretim/anlatim.py:1131-1200` — Ham müzik `muzik_ham.wav` olarak ayrı saklanıyor, ducking her turda ham kayıttan `muzik.wav`'a yazılıyor (çift işleme yok). Müzik uzunluğu 5 sn'lik basamağa yuvarlanıyor, bu yüzden küçük ses değişimleri ACE-Step'i yeniden çalıştırmıyor. Sidechain `apad` ile uzatılıyor (müzik slotu artık tam). Ducking başarısız olursa ham müzikle devam ediliyor.

### Görsel kalite (yalnız CSS, GSAP yok)
- `uretim/anlatim.py:383, 418-436` — **Maskot sürekliliği.** Çerçeve yalnız ilk sahnede giriyor, sonraki sahnelerde yerinde kalıyor (`devam`). Poz değişince eski poz üstte 0,2 sn'de sönüyor (`onceki`, kendi `id`/`data-start`'ı var). Yeni poz hafif ezilip yerine oturuyor (`poz-al`: anticipation → squash → settle). Nefes animasyonunun fazı sahneler arasında kesintisiz (`--t` ile negatif gecikme), sahne sınırında zıplama yok.
- `uretim/anlatim.py:1242-1253` — **Kart çıkışı.** Son sahne hariç her kart sahne bitmeden 0,22 sn'lik yukarı kayıp sönme ile ayrılıyor (`.cikis`, `--son`). İlk kare (kapak/kanca) dolu kalıyor.
- `uretim/anlatim.py:339` `altyazi_klipleri` ve `:1352` — **Grup başına tek altyazı klibi.** Konuşulan kelime `@keyframes kelime` ile gruba göre gecikmeli vurgulanıyor. Stil renkleri CSS değişkenleriyle veriliyor (`--alt-vurgu`, `--alt-olcek`, `--alt-golge`: kutu/karma/dış çizgi/minimal/hormozi).
- `uretim/anlatim.py:1317-1322` — `.maskot` kuralları `div.maskot` ile sınırlandı (body çakışması giderildi). Görsel kartlardaki `img`'ler de artık nefes animasyonu almıyor.
- `uretim/anlatim.py:449` — Ortadaki maskot kutusu 800 → 760 px, `bottom` 150 → 130 px. İki satırlık altyazı artık kutunun üstüne binmiyor.
- `uretim/anlatim.py:201` ve `.adimlar li` — Az adımlı "adımlar" kartında yazı büyüyor (≤3 adım 44 px, 4 adım 36 px, fazlası 30 px). Satır yüksekliği 1,2 (Türkçe harflerin alt kısmı kesilmiyor).
- `uretim/anlatim.py:1386-1388` — 9:16'da altyazı yatayda 120–888 px güvenli bandında. Liste, adımlar ve alıntı kartları üstten, ilerleme ve karşılaştırma kartları sağdan güvenli alana çekildi.

### HyperFrames uyumu ve dayanıklılık
- Tüm `infinite` animasyonlar sonlu (nefes 400, imleç 40 tekrar). Test, şablonda `infinite` kalmadığını denetliyor.
- `uretim/anlatim.py:1225` — Yazı tipi `Roboto` (Apache-2.0, HyperFrames içinde paketli, Türkçe karakterli). Lint hatası giderildi, render belirlenimci.
- Maskot kutusuna `data-layout-allow-overflow` eklendi (nefes ölçeği bilinçli taşma).
- `uretim/anlatim.py:1415-1416` — Komut satırında stdout UTF-8, alt süreçlere `PYTHONIOENCODING=utf-8`.
- `arayuz/app.js:24` — "Telaffuz kontrolü" yardım metni güncellendi (paralel çalıştığını ve yanlış okunan sahnenin yeniden seslendirildiğini sade dille söylüyor).

### Testler
- Yeni dosya: `tests/test_maskotlu_anlatim.py` (4 test). Özel ad eşleşmesi, maskot sürekliliği, kart çıkışı ve sonlu animasyon, müzik basamağı ve **gerçek `ses.ses_uret` akışı**: sahte VoxCPM ile önce tüm ilk okumaların yapıldığını, yalnız sorunlu parçanın yeniden okunduğunu doğruluyor.
- `tests/test_cikti_kalitesi.py:51` — Altyazı HTML'inden metin çıkarma yeni işaretlemeye uyarlandı (`<em>` yerine tüm etiketler soyuluyor). HTML ve SRT gruplarının birebir aynı olduğu iddiası korundu.

## Test turları

| Tur | Nasıl | Senaryo | Süre | Doğrulama |
|---|---|---|---|---|
| 0 (önce) | CLI | test_senaryo (krem, kutu) | 283 sn. Ses 182,6 sn (4. sahne 3 okuma), render 35,7 sn | 1080×1920, 30 fps, h264+aac, 26,67 sn. Karelerde body çerçevesi hatası. Lint 1 hata |
| 1 | CLI | test_senaryo | 203 sn. Ses 132,7 sn (yeniden okuma yok), render 33,3 sn | 1080×1920, 25,53 sn. Kart çıkışı, poz geçişi ve sabit çerçeve karelerde görüldü. `check`: güvenli alan, müzik slotu, yinelenen medya ve okunamaz satır uyarıları → tur 2 öncesi düzeltildi |
| 2 | **API** `/api/uret` (sunucu yeniden başlatıldı) | yeni senaryo (koyu tema, hormozi altyazı, ilerleme/karşılaştırma/adımlar/vurgu/alıntı kartları, ACE-Step tarifi) | 164 sn | 21,07 sn, 1080×1920, müzik ham 25 sn → işlenmiş 21,05 sn. Yeni bulgular: altyazı maskot kutusuna değiyor, adımlar kartı küçük, kelime-başı klip uyarıları → grup başına klip, kutu küçültme |
| 3 | API güncelleme (`proje_klasor`, 4. sahne metni değişti) | tur 2 | **87 sn** | Yalnız 4. sahne okundu, müzik önbellekten (basamak 25 sn aynı). 20,43 sn, −13,3 LUFS. `check`: zamanlı öğe 24, okunamaz satır 3 (gerçekten hızlı konuşma). 3 `clipped_text` hatası (adımlar satır yüksekliği) → düzeltildi |
| Son | CLI, sıfırdan | test_senaryo | **180 sn**. Ses 108,8 sn, müzik 14,5 sn üretim, render 34,3 sn | 1080×1920, 30 fps, h264+aac, 26,2 sn. Telaffuz %100/%100/%88/%92/%100, yeniden okuma yok. `check`: **0 hata** (lint 7, düzen 6, craft 1 uyarı) |

Kare kontrolleri: `cikti/gelistirme_testleri/<tur>/kk*/sheet.png` (tur 0: `kareler_kontrol/sheet.png`). Videolar aynı klasörlerde (`tur2/video_tur2.mp4` = tur 2, `tur2/video.mp4` = tur 3).

## Kaynaklar ve lisanslar

- HyperFrames CLI 0.10.8 yerel belgeleri ve paketli skill'ler (`motorlar/hyperframes/node_modules/hyperframes/dist/skills/hyperframes/references/runtimes.md`, `captions.md`, `types/vertical.md`, `types/character.md`, `format.md`): CSS `@keyframes` sonlu olmalı; 9:16 güvenli alan 288–1248 px dikey, 120–888 px yatay; grup başına altyazı, aynı anda tek grup; maskotta mimik değişimi bir "take" ile (anticipation, squash, yeni yüz, oturma); ilk kare kanca olmalı. Lisans: Apache-2.0 (HyperFrames). Yalnız kurallar uygulandı, kod kopyalanmadı.
- https://hyperframes.heygen.com/llms.txt → https://hyperframes.heygen.com/guides/performance.md (draft kalite, pahalı CSS filtreleri) ve https://hyperframes.heygen.com/concepts/determinism.md (zamana bağlı, tekrarlanabilir kare).
- faster-whisper (MIT): https://github.com/SYSTRAN/faster-whisper ve https://pypi.org/project/faster-whisper (int8 işlemci, `cpu_threads`, batched). Yerel ölçümde kodlayıcı baskın çıktı, bu yüzden kazanç paralelleştirmeden geldi.
- Roboto yazı tipi: Apache-2.0 (HyperFrames derleyicisi Google Fonts'tan önbelleğe alıyor, `~/.cache/hyperframes/fonts`).
- Kısa video kurgusu (kanca, ritim, sessiz izleme için altyazı): https://www.opus.pro/blog/youtube-shorts-hook-formulas, https://www.capcut.com/create/pattern-interrupt-technique-short-form-video, https://dev.to/bulkdl/hook-engineering-the-science-of-the-first-3-seconds-in-short-form-video-2026-2jp9. Ortak ve kullanılan çıkarımlar: ilk kare dolu, 2–4 sn'de bir yeni vuruş (sahne başına kart girişi ve çıkışı), sessizde de okunan altyazı. Sayısal iddialar doğrulanmadı.
- **Yeni bağımlılık eklenmedi** (yalnız Python standart kütüphanesi: `concurrent.futures`, `difflib`, `math`).

## Kalan riskler ve öneriler

- **Bulanık eşleşme bazı ek hatalarını kaçırabilir:** "torpidosunda" ile "torpidosunu da" eşleşmiş sayıldı (oran 0,96). Türkçe ek hatalarında Whisper'ın kendisi de güvenilir değil. Eşik (`qa.py`, 0,8) gerekirse 0,9'a çekilebilir.
- **VoxCPM2 başlangıcı ~40–55 sn** (model yükleme + ısınma) ve okuma gerçek zamanın ~3 katı (`torch.compile` kapalı, triton yok). Asıl kalan darboğaz bu. Windows'ta triton kurulumu ayrı bir iş.
- **TikTok sağ sütunu:** 840 px'in altında güvenli genişlik 780 px'e daralıyor. Ortadaki altyazı 888 px'e kadar uzanabiliyor (`check` uyarısı). Tam uyum altyazıyı belirgin biçimde sola kaydırır. Görsel denge için bilerek bırakıldı.
- **HyperFrames yapı uyarıları** (`nested_structure_needs_subcomposition`, `timeline_track_too_dense`): sahneleri ayrı `compositions/*.html` alt kompozisyonlarına bölmek gerekir. Studio'da düzenlemeyi kolaylaştırır ama büyük bir yeniden yapılanma, bu turda yapılmadı.
- Hızlı konuşmada birkaç altyazı grubu 1–1,2 sn ekranda kalıyor (`line_unread` 3 uyarı). Konuşma hızına bağlı, gruplama kuralı değiştirilmedi.
- `.karma .sahne-isik { z-index:-1 }` lint uyarısı (karma mod) duruyor. Bu turda karma mod test edilmedi.
- Render süresi (~1,3× video süresi) yakalama hızıyla sınırlı. Worker, GPU ve kalite ayarları kazanç getirmedi.
- npx yedek sürümü `hyperframes@0.9.102`, yerel kurulu CLI 0.10.8 (yerel olan kullanılıyor). Yerel kurulum silinirse eski sürüme düşülür.
- Telaffuz için iki pas ayrı Whisper çalıştırması var (işlemcide denetim + GPU'da hizalama). Birleştirmek ~6 sn kazandırır ama paralel hattı bozar, yapılmadı.
