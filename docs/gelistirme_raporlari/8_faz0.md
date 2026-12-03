# Faz 0 — Hızlı düzeltmeler (3 Aralık 2026)

Kaynak: `7_tasarim_incelemesi.md` › "Faz 0". Testler: 120/120 (`tests/test_faz0.py` yeni, 10 test). `node --check arayuz/app.js` temiz. Commit yapılmadı.

## Yapılanlar
| # | Konu | Değişiklik | Dosyalar |
|---|---|---|---|
| 1 | K2 tuzağı | "Kurguyu hazırla" taslağı doğrudan sahnelere aktarır, "Geri al" önceki sahneleri getirir. `D.kurguKonu` tutulur; konu değişip kurgu yeniden üretilmemişse 4. adımda uyarı çıkar (eski kayıtlarda örnek sahneler tanınır). | app.js, index.html |
| 2 | K1 anahtarsız kurgu | Anahtar yoksa 409 yerine: Ollama 1 sn yoklanır (`kurgu.ollama_modeli`, `/api/tags`), çalışıyorsa o; yoksa anında şablon kurgu (`kurgu.sablon_kurgu`, `saglayici="Sablon"`). Yanıtta `saglayici` ve `yedek_notu`. Yerel Qwen3 seçilmedi: GPU'yu 40+ sn kilitler ve tek GPU kuralıyla çakışır. "?" balonunda Google AI Studio anahtar bağlantısı. | kurgu.py, uygulama.py, app.js |
| 3 | Jargon | Hız düğmeleri "Daha hızlı / Daha net"; teknik ayrıntı yalnız Detaylı modda ve "Wan" yazmıyor. "Whisper ile denetle" → "Okunuşu kontrol et". VRAM/I2V/T2V sade dile çevrildi. Aşama ve plan adlarındaki motor adları (FLUX, VoxCPM2, Whisper, HyperFrames, ACE-Step, Wan) Detaylı mod dışında gizli. İngilizce stil sesler yalnız Detaylı'da (seçiliyse her zaman), grup adları "Türkçe / İngilizce aksanlı / Senin sesin". Müzik tarifi Türkçe kabul ediliyor (`muzik.tarif_ingilizce`, sözlük tabanlı). | index.html, app.js, muzik.py, anlatim.py |
| 4 | Geri bildirim | Sekme başlığı "%NN · Sahne x/y — Maskot Stüdyo". Plan tahmini varsa toplam yüzde ve kalan dakika. Bitince kısa ses, sekme arka plandaysa tarayıcı bildirimi (izin "Videoyu üret"e basınca istenir). "Üretimi durdur" onay soruyor. | app.js |
| 5 | Hata mesajı | `hataGoster`: üstte "ne oldu / ne yapmalı" (bellek, eksik model, bağlantı, genel), ham metin "Ayrıntı" açılırında; eksik modelde "Motorları aç" düğmesi, diğerlerinde mevcut "Kaldığı yerden devam et". | app.js, app.css |
| 6 | Erişilebilirlik | `<label>` içindeki "?" düğmeleri: dış label → div, metin `<label for>` ile alana bağlanır (dinamik HTML için MutationObserver). Rehber `<dialog>` (Escape, odak tuzağı). Yardım balonu `aria-expanded`, Escape odağı geri verir. Detaylı anahtarına odak stili. Sahne ikon düğmeleri 44 px ve "N. sahneyi sil" gibi aria-label. `aria-current` yalnız etkin adımda. Düğme içindeki iç içe "?" ayrıldı. | app.js, index.html, app.css |
| 7 | Sonuç | "📂 Klasörü aç" (`POST /api/klasor-ac`: yalnız `cikti/` veya izinli kök altı, `os.startfile`). YouTube başlık/açıklama düzenlenebilir (kopyala düğmeleri vardı). "Tüm geçmişi kalıcı olarak sil" Projeler penceresine taşındı. | uygulama.py, index.html, app.js |
| 8 | CSS | Tanımsız `--kart/--yazi` → `--yuzey/--murekkep`. Ölü kurallar (`.gorunum-canli-ekran`, `.gc-*`, `.modal-izgara`, div `.rehber`) silindi. Çift odak kuralı teke indi. Koyu temada sabit renkler token'a bağlandı; `--hata` açık tonda, hata rozet/bildirim kontrastı düzeltildi. Tema `<head>` içinde boyamadan önce uygulanıyor; kayıt yoksa `prefers-color-scheme`. | app.css, index.html, app.js |
| 9 | Güvenlik | `ayarlar.guvenli_ortam()`: alt süreçlere gizli anahtarlar geçmez (Python işlerine yalnız `HF_TOKEN`, HyperFrames/npx'e hiçbiri). Çocuk süreç bulut anahtarını `.env`'den kendisi okur. Etiketler: "Seedance 2.0" → "Seedance 1.5 Pro" (v1.5 ucu), "Seedance 2.5 Pro" → "Seedance 2" (v2 ucu). Kling testi artık "doğrulanamadı" diyor (`tamam: false, dogrulanamadi: true`). | ayarlar.py, hat.py, anlatim.py, bulut_motor.py, kurgu.py, uygulama.py |

## Tarayıcıda denetim
4 adım gezildi: rehber dialog Escape ile kapanıyor ve tekrar çıkmıyor; anahtarsız sağlayıcıyla şablon kurgu geldi, "Geri al" örneğe döndü; 3. adımda ses listesi ve "Okunuşu kontrol et"; 4. adımda konu uyarısı, yeni hız düğmeleri, sade plan; Projeler penceresinde silme düğmesi; örnek bellek hatası sade metinle göründü. Koyu tema sistemden geldi, parlama yok.

## Dikkat / bilinen sınırlar
- Denetim sırasında 2. adımda Gemini seçiliyken "Kurguyu hazırla"ya bir kez basıldı; kayıtlı Gemini anahtarıyla **gerçek bir istek gitti** ve 503 (yoğunluk) döndü. Tekrarlanmadı.
- Anahtar var ama sağlayıcı hata verirse (503 gibi) hâlâ hata gösteriliyor; şablona düşülmüyor.
- Şablon kurgu bir iskelet: metinler "buraya yaz" türü yer tutucular içerir, kullanıcı düzenlemeli.
- Toplam yüzde/kalan süre yalnız plan tahmini "güvenilir" olduğunda (önceki ölçüm varsa) görünür.
- Yalnız ortam değişkeninde (.env'de değil) tutulan bulut anahtarı artık çocuk süreçte görünmez.
- Müzik çevirisi sözlük tabanlı; sözlükte olmayan Türkçe kelimeler olduğu gibi kalır.
- Google Fonts bağımlılığı ve dar ekran sarması Faz 0 dışında bırakıldı.
- Tarayıcı bölmesinin localStorage'ında taslak konusu "Kediler neden mırlar?" olarak kaldı.
