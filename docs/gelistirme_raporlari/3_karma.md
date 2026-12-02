# 3 — Karma mod: video arka planı üstünde yardımcı anlatıcı maskot

Tarih: 2026-12-02 · Dal: `studyo-gelistirme` · Donanım: RTX 4060 Laptop 8 GB, 16 GB RAM

Kapsam: "Maskot + video (yardımcı anlatıcı)" türü. Arka plan Wan / kullanıcı MP4'ü, üstünde şeffaf 2B maskot ya da Blender 3B robot kedi.
1. ve 2. raporun işine dokunulmadı (maskot modu ve video motoru yolu aynen duruyor). Yeni bağımlılık yok, ücretli API çağrılmadı.

## Özet

| | Önce (tur 1) | Sonra (son test) |
|---|---|---|
| Maskot konumu (9:16) | Sağ alt köşe: x 620–1020, y 1325–1760. TikTok'un sağ düğme sütununa ve alttaki açıklama bandına giriyor | Seçilebilir orta / sağ / sol. Üçü de x 120–888 içinde, alttan ≥ 300 px (test ediliyor) |
| Maskot konuşurken | Tamamen hareketsiz (`animation:none`) | Whisper kelime zamanlarına bağlı squash/stretch zıplama. İki genlik sırayla, konuşma durunca maskot da durur |
| Blender robot kedi anlatıcı | Opak stüdyo fonu: köşede 512×512 **kutu** (tur 3'te görüldü). Arka plan videosu yok, düz tema rengi | Karma modda fon her zaman şeffaf. Arkada en yakın video sahnesi bulanık ve karartılmış fon olarak oynuyor |
| Sahne geçişi | Sert kesme | Yeni arka plan 0,45 sn yakınlaşma ve parlama ile giriyor |
| Hormozi / dış çizgi altyazı | Opak olmayan stilde kalan `backdrop-filter` parlak videoda bulanık, lekeli bir kutu bırakıyordu | Metin boyunda yumuşak karartma (%30, kenarı yumuşak, tam genişlik bant değil) |
| `hyperframes check` | `negative_z_index` uyarısı | Bu uyarı yok, `ok: true`. Kalan: altyazının TikTok sağ kenarı (1. raporda bilerek bırakılmıştı), alt kompozisyon önerileri |
| Testler | 79 | **83** (yeni `tests/test_karma.py`, 4 test), hepsi geçiyor. `node --check arayuz/app.js` temiz |

## Değişiklikler (dosya:satır)

- `uretim/anlatim.py:377` `KARMA_MASKOT_YER`: orta (480×520, alttan 300 px), sağ ve sol (400×435, alttan 320 px), hepsi 9:16 güvenli alanda. `--mx` değişkeni görselin hizasını ve zıplamanın dayanak noktasını belirliyor.
- `uretim/anlatim.py:384` `_yakin_arka_klip`: Blender anlatıcı sahnesine fon olarak önce önceki, yoksa sonraki video sahnesinin klibini seçiyor.
- `uretim/anlatim.py:392` `konusma_animasyonu`: sahnedeki her kelimede `konus-a`/`konus-b` (0,26 sn) animasyonu. Gecikme sahne başına göre hesaplanıyor. Poz değişiminde önce `poz-al` geliyor. Render belirlenimci (CSS + kelime zamanı), en çok 60 kelime.
- `uretim/anlatim.py:435-445`: Blender anlatıcı sahnesinde bulanık `arka-fon` videosu var. Anlatıcıdan sonra 2B maskot yeniden giriş animasyonuyla geliyor (önceden yerinde "beliriyordu").
- `uretim/anlatim.py:448` sahne kliplerine `gecis` sınıfı (2. sahneden itibaren). `:467` karma maskot `img`'sine konuşma animasyonu satır içi stil olarak veriliyor.
- `uretim/anlatim.py:488-492` karma yerleşimi `KARMA_MASKOT_YER`'den geliyor. Maskot modunda "sol" sağ köşenin aynası.
- `uretim/anlatim.py:1457-1458` `@keyframes konus-a/konus-b`. `:1546` `.maskot-blender-sol`. Blender sağ ve orta anlatıcı da güvenli alana çekildi (sağ: 480 px, sağdan 192 px, alttan 300 px; orta: 560 px, alttan 300 px).
- `uretim/anlatim.py:1556-1565` karma CSS: `z-index:-1` kaldırıldı (DOM sırası yetiyor). `arka-fon` (blur 14 px, parlaklık 0,6), arka plansız altyazı stilleri için metin boyunda karartma, `klip-gir` geçişi. Koyu altyazı kutusu yalnız `stil-kutu`'da ve gereksiz `backdrop-filter` kaldırıldı.
- `uygulama.py:326-327` karma modda `blender_ayar.arka_plan` her zaman `seffaf` (parmak izine girdiği için eski opak klip yeniden render ediliyor). `:396` `maskot_konum` artık `sol` da kabul ediyor.
- `arayuz/index.html:59` karma kartı açıklaması, `:473` "Solda, küçük" seçeneği.
- `arayuz/app.js:23` "Maskot yeri" yardımı (güvenli alan ve konuşma zıplaması sade dille anlatılıyor). `:516` karma modda Blender "Arka plan" seçimi kilitli ve nedeni yazıyor.
- `tests/test_karma.py` (yeni, 4 test): konuşma animasyonu (tuple ve grup girdisi, sahneye göre gecikme, poz değişimi), maskot modunda eklenmemesi, üç konumun güvenli alan sınırları, geçiş sınıfı, negatif z-index yokluğu, altyazı kutusu kapsamı, Blender anlatıcının karmada şeffaf (video modunda değişmeden) kalması ve bulanık fon ile yeniden giriş.

## Test turları (gerçek üretim, API `POST /api/uret`, `cikti/gelistirme_testleri/`)

| Tur | Senaryo | Süre | Çıktı | Bulgular → yapılan |
|---|---|---|---|---|
| 1 (eski kod) | "Okyanus dalgaları", gece teması, kutu altyazı. 3 sahne: MP4 + Wan (hızlı 480p) + MP4. VoxCPM2 + ACE-Step müzik | **607 sn** (FLUX 71,6; Wan çizim 80,4 + kod çözme 24,2 = 172,7; müzik 17,9) | 1080×1920, 30 fps, h264+aac, 10,13 sn, −12,9 LUFS, tepe −1,5 dBFS | Maskot güvenli alan dışında ve hareketsiz. Sert kesmeler. `negative_z_index`. Kenar temiz → konum, zıplama, geçiş |
| 2 | Tur 1 projesinin güncellemesi: krem tema, hormozi altyazı, maskot sağda | **44 sn** (ses, klip ve müzik önbellekten) | 10,13 sn, aynı ses ölçümü | Konum ve zıplama doğru. Hormozi'de parlak videoda bulanık kutu izi → kapsam düzeltildi |
| 3 | "Arılar", koyu tema, dış çizgi altyazı, maskot solda. MP4 + **Blender robot kedi** + Wan | **590 sn** | 11,40 sn, −13,4 LUFS | Blender anlatıcı opak kutu, video fonu yok. Anlatıcıdan sonra maskot girişsiz beliriyor. Parlak sarı çiçekte altyazı zayıf → şeffaf fon, bulanık video fonu, yeniden giriş, metin karartması |
| Son | Tur 3 projesinin güncellemesi (düzeltmelerle) | **65 sn** (yalnız Blender sahnesi yeniden render edildi, gerisi önbellekten) | 1080×1920, 30 fps, 11,40 sn, −13,4 LUFS. `check` ok, 0 hata | Robot şeffaf, arkada bulanık video. Zıplama kare şeridinde görülüyor (`karma_son/kk/bounce.png`) |

Kare kontrolleri: `karma_tur1_89e291/kk/sheet.png`, `karma_tur2/kk/sheet.png`, `karma_tur3/kk/sheet.png`, `karma_son/kk/sheet.png` (+ `maskot_kenar.png`, `gecis.png`, `bounce.png`).
Tur 2 ve son test, tur 1 ve tur 3 proje klasörlerinin üstüne yazıldı. Önceki videolar `karma_tur2/video_tur2.mp4` (tur 2) ve `karma_tur3/video_tur3.mp4` (tur 3) olarak kopyalandı. Son video: `karma_son/video.mp4`.

**Ducking ölçümü (tur 1, 0,5 sn pencere):** konuşma altında müzik ham kayda göre 11–16 dB kısılıyor, sessiz aralıklarda (3,0 ve 6,5 sn) 0 dB. Mevcut sidechain (eşik 0,03, oran 4, 35/320 ms) doğru çalışıyor, değiştirilmedi.

**Kenar temizliği:** `maskot_gorsel.py`'nin taşma dolgusu (flood fill), 3 px aşındırma ve 0,65 bulanıklıkla yaptığı matlama tam çözünürlükte hale bırakmıyor (`maskot_kenar.png`). Maskotların koyu dış çizgisi kenarı kapatıyor. Bu yüzden rembg/BiRefNet **eklenmedi**: gerek yok, ek model indirmesi ve VRAM yükü getirirdi.

## Kaynaklar

- HyperFrames paketli skill'leri (Apache-2.0, `motorlar/hyperframes/.../references/`): `types/vertical.md` (güvenli alan 288–1248 × 120–888 px, alt ve sağ UI), `overlays.md` (parlak videoda koyu karartma ve koyu cam, kart girişi 0,4 sn), `captions.md` (parlaklık > 60 ise metin boyunda %30–40 karartma, tam genişlik bant değil), `types/character.md` (anticipation → squash → oturma, aynı hareketin tekrarı yapay görünür), `sound.md` (konuşma altında müzik ~0,14, −16…−14 LUFS). Yalnız kurallar uygulandı, kod kopyalanmadı.
- Güvenli alanlar: https://reap.video/blog/short-form-video-safe-zones · https://www.kapwing.com/video-editor/youtube-shorts/safe-zone · https://www.capcut.com/create/vertical-video-subtitles-placement-tips. Kaynaklar alt ölü bölgeyi ~300–350 px olarak tahmin ediyor. Platformlar resmî bir değer yayımlamıyor.
- Konuşan PNG avatar (PNGTuber) deseni, yani konuşurken zıplama ve duraklamada durma: https://docs.citrus.fyi/utilities/pngtuber.html. Ses yerine Whisper kelime zamanlarıyla, CSS'te belirlenimci olarak uygulandı.

## Riskler ve atlananlar

- **Varsayılan konum değişti:** Arayüzün varsayılanı "orta" olduğundan karma maskot artık alt ortada (önceden hep sağ alttaydı). Eski görünüm için "Sağda, küçük" seçilebilir (artık güvenli alanın içinde).
- Liste veya adımlar kartı 6+ maddeyle ~1100 px'e uzarsa ortadaki maskotun başına değebilir (maskot üstte çizilir). Denenmedi.
- Blender anlatıcının bulanık fonu başka bir sahnenin klibini baştan oynatıyor (`yinelenen medya` uyarısı verebilir). Sahnede hiç video yoksa düz tema fonu kalıyor. Aynı sahnede "MP4 + Blender anlatıcı" birlikte seçilemiyor (iki klip gerekir, yapılmadı).
- Karma modda Blender "Arka plan" seçimi yok sayılıyor. Arayüzde kilitli ve gerekçesi yazıyor.
- Ağız animasyonu yok: tek PNG poz olduğu için yalnız gövde zıplaması var. Ağız için poz başına "ağız açık/kapalı" çifti gerekir (FLUX ile ek poz üretimi), yapılmadı.
- `arka-fon` ve `klip-gir` CSS `filter` kullanıyor. Render süresine etkisi ayrıca ölçülmedi (son testin tamamı 65 sn sürdü). Uzun Blender sahnelerinde maliyetli olabilir.
- 16:9 ve 1:1'de karma maskot eski kurallarla sağ altta. Bu oranlar test edilmedi.
- Ses −13,4/−12,9 LUFS (hedef −14 civarı). Anlatım −16'ya normalize ediliyor, fark render karışımından geliyor. Karma modla ilgili olmadığından dokunulmadı.
