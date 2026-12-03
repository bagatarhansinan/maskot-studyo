# Maskot Stüdyo — Tasarım ve ürün incelemesi (3 Aralık 2026)

Bu belge dört kaynaktan derlendi:
- Arayüz/UX denetimi (kod okuması)
- Yerel ve API kullanım denetimi (sistem kodu, kurulum betikleri)
- Rakip ve özellik boşluğu araştırması (web)
- Panelin canlı gezintisi (4 adım, Ayarlar ve Motorlar pencereleri)

Hiçbir kod değiştirilmedi.

## Tek cümlelik teşhis
Motor tarafı güçlü, ama arayüz kullanıcıya önce teknik kararları soruyor: üretim türü, motor, yapay zekâ sağlayıcısı. Sonuçlar:
- Ana yol bir API anahtarı istiyor.
- Bulut kullanımı GPU'suz bilgisayarda aslında çalışmıyor.
- Aynı ayarlar 2-3 yerde tekrar ediyor.

Rakipler tek bir konu kutusuyla başlıyor. Bizim kozlarımız (yerel, kredisiz, Türkçe ses klonu, maskot kimliği) ilk ekranda görünmüyor.

## Kritik bulgular
| # | Bulgu | Kanıt | Öneri |
|---|---|---|---|
| K1 | Kurgu varsayılan olarak Gemini anahtarı istiyor. Anahtar yoksa kullanıcı Ayarlar'a ve dış siteye gönderiliyor. | index.html:344, app.js:953 | Anahtar yoksa anahtarsız yol varsayılan olsun (yerel Qwen3 ya da şablonla kurgu). Ollama kuruluysa kendiliğinden o seçilsin. |
| K2 | Örnek kurgu ("Bu video sıfır lira") ilk açılışta yükleniyor. Konu alanı sahneleri değiştirmiyor. Kullanıcı konu yazıp "Devam"a basarsa örnek video kendi başlığıyla üretiliyor. | app.js:1797, 934 | "Kurguyu hazırla" taslağı doğrudan aktarsın. Konu değişip kurgu yeniden üretilmemişse 4. adımda uyarı çıksın. |
| K3 | 1. adımda 5 kart var. İkisi (Blender, Prompt Atölyesi) sihirbazın parçası değil, ayrı birer araç. Kullanıcıdan konu yazmadan önce teknik bir seçim isteniyor. | index.html:312, app.js:293 | 1. adım yalnız "Nasıl görünsün?" sorsun: Maskot / Video / Video + maskot. Blender ve Prompt Atölyesi bir "Araçlar" menüsüne taşınsın. |
| K4 | API yolu GPU'suz bilgisayarda çalışmıyor. Seslendirme yalnız yerel VoxCPM2. README ise "yerel VRAM gerekmez" diyor. | ses.py, donanim.py:84, README.md:30 | Bulut ses seçeneği ekle (Gemini TTS). GPU'suz bilgisayarlar için hafif kurulum: CPU torch, VoxCPM yok. |
| K5 | Bulut işlerinde ödenmiş iş kaybolabiliyor. Görev kimliği diske yazılmıyor; geçici hatalarda yeniden deneme yok. "Seedance 2.0" etiketi aslında v1.5 modelini çağırıyor. | bulut_motor.py:18-28, 223… | Görev kimliğini diske yaz ve yeniden başlayınca kaldığı yerden sorgula. Geçici hatalarda 3 deneme. Etiketleri düzelt. Bütçe sınırı koy. |

## Yüksek öncelikli bulgular
- **Uzun işlerde geri bildirim:**
  - Kalan süre gösterilmiyor; yüzde her aşamada sıfırlanıyor.
  - Ham günlük satırları ve iç adlar görünüyor ("Wan:", "Motor: voxcpm").
  - İş bitince bildirim yok; "Durdur" onay sormuyor.
- **Hata mesajları:** Ham `str(err)` gösteriliyor. Öneri: "ne oldu / ne yapmalı" açıklaması ve yanında çözüm düğmesi.
- **Teknik terimler:**
  - Hız düğmelerinde "Wan 480p · 12 adım". Bu düğme yalnız maskot modunda bile görünüyor.
  - "Whisper ile denetle", "VRAM", "I2V".
  - Ses listesinde 15 ses var; "İngilizce stil" ve "Türkçe stil" sürümleri aynı adla tekrar ediyor.
  - Müzik tarifi İngilizce yazılmak zorunda.
- **Tekrar eden ayarlar:**
  - En-boy oranı 3 yerde; yapay zekâ seçici 3 yerde ve listeleri farklı.
  - Sağlayıcı listesi 6 dosyada tekrar ediyor.
  - Geçmiş 2 yerde (Projeler, Önceki videolar).
  - Wan varsayılanları iki yerde farklı (33/12 ile 49/20).
- **Erişilebilirlik:**
  - "?" düğmeleri `<label>` içinde; alanlar adsız kalıyor.
  - Rehber penceresi odağı tutmuyor, Escape ile kapanmıyor.
  - "Detaylı" anahtarının odak stili yok.
  - Sahne düğmeleri yalnız simge, dokunma hedefi 32 px.
- **Güvenlik:** Anahtarlar tüm alt süreçlerin ortamına aktarılıyor (npx ile inen HyperFrames dahil). Kling "testi" gerçek bir istek yapmadan "geçerli" diyor.

## Orta öncelikli bulgular
- **Bir ekranda çok seçenek:** Blender ekranında ~25 kontrol, video modunda sahne başına 12+ alan.
- **İlk açılış:**
  - Hangi modelin kurulu olduğu, neyin indirileceği ve kaç GB olduğu görünmüyor.
  - Model indirme terminal betiklerine bırakılmış.
  - Toplam model boyutu 135 GB.
- **Sonuç ekranı:**
  - "Klasörü aç" düğmesi yok; YouTube alanları salt-okunur; geçmişte küçük resim yok.
  - Kalıcı silme yapan "Tüm geçmişi temizle" 4. adımda duruyor.
- **CSS:**
  - Tanımsız token'lar ve ölü kurallar var; iki odak kuralı birbiriyle çelişiyor.
  - Koyu tema sayfa yüklendikten sonra uygulandığı için önce beyaz parlıyor; sistem temasına bakmıyor.
  - Yazı tipleri Google Fonts'tan geliyor; yerel uygulama internete bağımlı.
- **Dar ekran:** Üst çubuk iki satıra sarıyor; adım adları kayboluyor.

## Kaldır / birleştir
| Ne | Neden | Karar |
|---|---|---|
| LTX-Video, FramePack | MIT/Apache dışı; Wan ve FastWan aynı işi yapıyor. 2 CLI, 2 .bat, ~68 GB. | **Senin kararın.** Kaldırma önerilir. |
| LongCat ilk kare | FLUX.2 klein yeterli; ikinci bir görsel motoru bakımı. | Gelişmişe gizle ya da kaldır |
| Kling (Doğrudan), BytePlus (Doğrudan) | fal.ai ile çakışıyor; ayrı kimlik doğrulama; hiç test edilmedi. | Kaldır, fal.ai kalsın |
| 9 LLM sağlayıcısı, 3 ayrı seçici | 7'si zaten aynı OpenAI-uyumlu kodu kullanıyor. | Tek bir "Yapay zekâ" ayarı: Gemini, Claude ve "OpenAI-uyumlu bağlantı" listesi (Open WebUI kalıbı) |
| Karma mod ayrı tür | Video modunun bir varyantı | Video içinde "Maskot görünsün" anahtarı |
| Blender 3B Stüdyo, Prompt Atölyesi | Üretim türü değil, araç | Araçlar menüsü |
| Projeler penceresi + Önceki videolar | Aynı iş | Tek "Projelerim" ekranı |
| Motorlar penceresi | Ayarlar'ın bir parçası | Ayarlar > Motorlar ve depolama |
| 6 .bat + exe | Kafa karıştırıyor | Tek başlatıcı. Exe kurulum yoksa kurulumu başlatsın. İndirme uygulama içinde olsun. |
| `WAVESPEED_API_KEY`, `LLM_VARSAYILAN_*`, `studyo_ayar.llm_*`, `SAGLAYICILAR` uyum sözlüğü | Kullanılmıyor | Sil |
| `secim_sayfasi/` | Tek seferlik A/B ses sayfası gibi görünüyor | Kullanılmadığını doğrula, sonra sil |
| Yerel Qwen3 çevirisi | Ara sıra hatalı; model her çağrıda yeniden yükleniyor | Önbelleğe al ya da yalnız kural tabanlı yol kalsın |

## Ekle (değer / zorluk sırasıyla)
1. **İlk açılış sihirbazı:**
   - Donanım kartı ve "Yerel / Bulut / Karma" profili.
   - Neyin indirileceği (GB ve süre), isteğe bağlı anahtar girişi.
   - "Örnek videoyu üret" ile ilk video. *(yüksek / orta)*
2. **Tek ekranlı hızlı yol:** Konu kutusu, 3 görünüm kartı ve "Video oluştur". Bugünkü 4 adım "Düzenle" yolu olarak kalır. *(yüksek / orta)*
3. **Şablon galerisi:** "5 ilginç bilgi", "Biliyor muydun?", "Tarihte bugün", "Ürün tanıtımı", her birinin örnek çıktısıyla. *(yüksek / kolay)*
4. **Toplu üretim kuyruğu:** Konu listesi ya da CSV, "bir gecede 30 Shorts". Yerelde kredi olmaması en güçlü argümanımız. *(yüksek / kolay-orta)*
5. **Tek iş paneli:** Bütün uzun işler tek sırada; toplam yüzde, kalan süre, iptal, sekme başlığında ilerleme, bitince bildirim. *(yüksek / orta)*
6. **Uygulama içi model indirme yöneticisi:** `snapshot_download` arka planda; ilerleme panelde. *(yüksek / orta)*
7. **Bulut ses ve hafif kurulum:** Gemini TTS; CPU torch. *(yüksek / orta)*
8. **Bütçe koruması:** Tek üretim üst sınırı, aylık harcama kaydı, "bulutu tamamen kapat" anahtarı. *(orta / kolay)*
9. **Emoji ve ses efektli altyazı:** Noto Emoji (OFL) ve CC0 ses efektleri. *(orta / kolay)*
10. **Kanca puanı:** İlk 3 saniyeyi puanlar ve 3 alternatif kanca önerir. *(orta / kolay)*
11. **Marka kiti:** Logo, renk, yazı tipi, giriş/çıkış. *(orta / kolay)*
12. **Hece bazlı ağız senkronu:** Rhubarb (MIT), 2B maskot ve Blender için. *(orta / orta)*
13. **Otomatik stok B-roll:** Pexels/Pixabay; ücretsiz, ama lisansları MIT/Apache değil, karar senin. *(yüksek / orta)*
14. **Uzun videodan Shorts çıkarma:** Whisper + LLM + PySceneDetect + MediaPipe. *(yüksek / orta)*
15. **Doğrudan YouTube yükleme:** Doğrulanmamış uygulamadan yüklenen video gizli kalabilir; bu kural doğrulanmadı. *(orta / orta)*
16. **Komutla düzenleme:** "3. sahneyi kısalt" gibi. *(orta / orta)*

**Yapılmaması önerilenler:**
- Tam zaman çizelgesi düzenleyici
- Avatar ile konuşturma
- Çok dilli dublaj (YouTube Türkçe dahil kendisi yapıyor)
- TikTok'a otomatik paylaşım (API kısıtlı)

## Konumlandırma
İlk ekran mesajı:

> **"Konunu yaz, maskotun kendi sesinle anlatsın. Türkçe Shorts dakikalar içinde hazır. Kredi yok, abonelik yok, videoların bilgisayarında kalır."**

Öne çıkarılacaklar: yerel ve sınırsız, kendi Türkçe sesin, maskot = kanal kimliği.
Öne çıkarılmayacaklar: motor ve sağlayıcı sayısı.

## Önerilen yol haritası
- **Faz 0 — Hızlı düzeltmeler (1-2 gün):**
  - K2 tuzağı; anahtarsız kurgu varsayılan.
  - Teknik terimleri Detaylı moda taşı.
  - Erişilebilirlik: `<label>` düzeltmeleri, rehberi `dialog` öğesine çevir.
  - Sekme başlığında ilerleme ve bitince bildirim; "Durdur" onayı.
  - "Klasörü aç" düğmesi; düzenlenebilir YouTube alanları.
  - CSS temizliği ve koyu temada parlama.
  - Seedance etiketi; anahtarları alt süreç ortamından çıkar.
- **Faz 1 — Bilgi mimarisi (≈1 hafta):**
  - Tek ekranlı hızlı yol; "Araçlar" menüsü; "Projelerim".
  - Ayarlar sekmeleri; tek "Yapay zekâ" ayarı (`/api/bilgi`'den beslenen).
  - İlk açılış sihirbazı.
- **Faz 2 — Yerel ve API altyapısı (≈1 hafta):**
  - Bulut ses ve hafif kurulum; indirme yöneticisi.
  - Ortak bulut adaptörü, görev sürdürme, bütçe sınırı.
  - Ollama algılama; Kling ve BytePlus'ı kaldır; LTX ve FramePack kararı.
- **Faz 3 — Büyüme özellikleri:**
  - Şablon galerisi, toplu kuyruk, emoji ve ses efektli altyazı, kanca puanı.
  - Marka kiti, Rhubarb ağız senkronu, B-roll, uzun videodan Shorts.

## Doğrulanmamış / riskler
- Bulut yolu hiç gerçek API çağrısıyla denenmedi; fiyatlar ve model kimlikleri doğrulanmadı.
- Kontrast değerleri tahmini; hafif kurulum boyutu (~2-3 GB) tahmini.
- YouTube'un doğrulanmamış uygulama kuralı ve Pexels/Pixabay lisansları ayrıca okunmalı.
