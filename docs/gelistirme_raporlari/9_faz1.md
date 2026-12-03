# Faz 1 — Bilgi mimarisi (3 Aralık 2026)

Kaynak: `7_tasarim_incelemesi.md` › "Faz 1". Testler: 131/131 (`tests/test_faz1.py` yeni, 11 test). `node --check arayuz/app.js` temiz. Commit yapılmadı.

## Yapılanlar
| # | Konu | Değişiklik | Dosyalar |
|---|---|---|---|
| 1 | Hızlı yol | Açılış artık `data-bolum="0"`: başlıkta konumlandırma cümlesi, büyük konu kutusu, örnek çipler, 3 görünüm kartı (Maskot / Video / Video + maskot), "Video oluştur" = kurguyu hazırla → 4. adım → `uretimBaslat("yeni")`. Her zaman yeni proje açar. "Düzenle / ince ayar →" 4 adımlı sihirbaza geçer; 1. adımda ve üst şeritte "← Hızlı yol" geri döner. Adım şeridi hızlı yolda ve Araçlar'da gizli. | index.html, app.js, app.css |
| 2 | Karma birleşti | 1. adımda iki kart (Maskotlu anlatım / Video motoru) + Video kutusunda "Maskot görünsün" anahtarı. API'ye yine `mod: "karma"` gider; eski kayıtlar ve projeler aynen açılır. | index.html, app.js |
| 3 | Üst menü | Video oluştur · Projelerim · Araçlar ▾ (Blender 3B Stüdyo, Prompt Atölyesi, Yeni maskot tasarla) · Ayarlar (+ tema). Araçlar `data-bolum="5"` bölümünde; menü ok tuşu/Escape destekli, açılan aracın başlığına odak gider. Blender ve Atölye 1. adımdan çıktı. Blender "Sahnelere uygula" maskot modundaysa Video'ya geçirir. | index.html, app.js, app.css |
| 4 | Projelerim | Projeler + "Önceki videolar" tek pencerede, küçük resimli ızgara (video ilk karesi `#t=0.5`, videosuzsa var olan ilk kare görseli `kapak`). İzle / Aç / Kopyala (yeni proje olarak açar, disk kopyası yok) / Yeniden üret (4. adım) / Klasör / Sil. Silme onaylı; `send2trash` kuruluysa Geri Dönüşüm Kutusu'na, değilse eskisi gibi kalıcı (şu an **kurulu değil**). `/api/projeler` artık `kapak`, `altyazi`, `youtube` da döndürür. | uygulama.py, app.js, index.html |
| 5 | Ayarlar sekmeleri | Yapay zekâ · Motorlar ve depolama (eski Motorlar penceresi silindi) · Kayıt yeri (4. adımdan taşındı) · Gelişmiş (Detaylı mod anahtarı, kurulum sihirbazı, bulut video anahtarları). ARIA tablist, ←/→ ile gezinme. | index.html, app.js, app.css |
| 5b | Tek yapay zekâ ayarı | Tüm seçiciler (`kurgu-saglayici`, `bl-llm`, `serbest-llm`, ayar anahtar/URL listeleri, yerel test seçicisi, model ipucu) `/api/bilgi › llm_saglayicilari`'ndan üretiliyor; HTML'deki 6 tekrar kalktı (`saglayici_durumlari` artık anahtar/URL **adını** da verir, değerini değil). Ayar `D.llmSaglayici/llmModel`. Kurgu ve Blender seçicileri yalnız Detaylı'da "yalnız bu iş" geçersiz kılması; Atölye'de "Hızlı kurallar" varsayılan kaldı. `kurgu.llm_cagir` tek dallanma noktası (kurgu, Atölye, Blender). Silindi: `WAVESPEED_API_KEY`, `LLM_VARSAYILAN_*`, `studyo_ayar.llm_*`, `kurgu.SAGLAYICILAR`, `/api/bilgi › kurgu_saglayicilari` (grep ile kullanılmadığı doğrulandı). | kurgu.py, ayarlar.py, uygulama.py, app.js, index.html |
| 6 | İlk açılış sihirbazı | 5 kartlı rehber yerine `<dialog id="kurulum">`: donanım kartı, Yerel/Karma/Bulut profili (`donanim.profil_onerisi`: VRAM≥7 → Wan + Video+maskot, değilse Blender motoru + Maskot; LLM: Yerel → Ollama, Karma → anahtarı kayıtlı bulut LLM yoksa Ollama, Bulut → kayıtlı bulut LLM yoksa Gemini; bulut motoru yalnız hazırsa), kurulu/eksik modeller ve GB (`/api/ortam/ozet`), isteğe bağlı anahtar + Test et, "Kaydet ve başla", "Örnek videoyu üret" (örnek kurgu, LLM'siz). Bir kez gösterilir (`…-kurulum`), Ayarlar › Gelişmiş'ten açılır. | donanim.py, uygulama.py, app.js, index.html |
| 6b | Ollama yedeği | Sağlayıcı Ollama seçili ama çalışmıyorsa `/api/kurgu` şablona düşer (Yerel profil için gerekli). | uygulama.py |
| 7 | Gizleme | LTX-Video, FramePack (motor kartları, sahne ve Atölye seçicileri) ve LongCat (ilk kare seçicileri) yalnız Detaylı'da; seçili olan her zaman görünür. Detaylı anahtarı değişince kartlar yeniden çizilir. | app.js, index.html |
| — | Küçük düzeltme | Koyu temada seçili tür/motor kartının kenarlığı görünmüyordu (özgüllük); düzeltildi. | app.css |

## Tarayıcıda denetim (Claude Browser, 1280 ve 768 px)
Kurulum sihirbazı (Yerel seçildi → Ollama + Wan + Video+maskot), hızlı yol, Düzenle → 1. adım, "Maskot görünsün" açık/kapalı (`karma`↔`video`), Araçlar menüsü (klavye ile Prompt Atölyesi; Blender; Yeni maskot), Ayarlar 4 sekme, Projelerim ızgarası, Kopyala (4. adım değil 2. adım, `sonProjeKlasor=null`, `islemTuru=yeni`), İzle (sonuç ekranı + YouTube paketi), Detaylı'da LTX görünür/gizlenir. Konsolda yeni hata yok (`/dosya/maskot/anlatim.wav` 404'ü önceden vardı). **"Kurguyu hazırla" / "Video oluştur" / "Örnek videoyu üret"e basılmadı**; gerçek LLM ya da GPU işi başlatılmadı. Sunucu yeniden başlatıldı, çalışıyor (127.0.0.1:7860).

## Dikkat / bilinen sınırlar
- Hızlı yol "Video oluştur" uçtan uca (kurgu → üretim) tarayıcıda denenmedi; yalnız parçaları denendi.
- Hızlı yol seçili Yapay zekâ ayarını kullanır: anahtarlı bulut sağlayıcı seçiliyse gerçek (olası ücretli) istek gider.
- `send2trash` kurulu değil → silme hâlâ kalıcı; onay metni bunu söylüyor. Kurmak için `pip install send2trash` (BSD).
- Yapay zekâ ayarı tarayıcı taslağında (`localStorage`) tutulur, sunucuda değil.
- Header'daki "Rehber" ve "Detaylı" düğmeleri kalktı; Detaylı artık Ayarlar › Gelişmiş'te.
- Kurulumdaki model listesi yalnız kurulu boyutu gösterir; eksik modelin indirme boyutu bilinmiyor (Faz 2 indirme yöneticisi).
- Tarayıcı bölmesinin taslağı denetimde "Dağ gölü" projesinin kopyasına döndü, Yapay zekâ ayarı Ollama oldu.
