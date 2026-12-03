# Devir notu — Maskot Stüdyo (studyo-gelistirme dalı)

Sen bu projede çalışmaya devam edecek bir yapay zekâ asistanısın. Aşağıda, senden önce Claude'un (6 alt ajanla) yaptığı işin özeti var. Kod değiştirmeden önce bunu ve `docs/gelistirme_raporlari/` içindeki raporları oku.

## Proje
- **Ne:** "Maskot Stüdyo" — bir konudan Türkçe Reels/Shorts videosu üreten yerel yapay zekâ stüdyosu.
- **Uygulama:** FastAPI `uygulama.py` (http://127.0.0.1:7860, yalnız yerel istek kabul eder) + `arayuz/` tek sayfa arayüz (`app.js`, `index.html`, `app.css`).
- **Üretim kodu:** `uretim/`. Render HyperFrames (`npx hyperframes@0.9.102`); animasyon yalnız CSS/WAAPI, **GSAP kullanma**.
- **Donanım:** Windows 11, RTX 4060 Laptop **8 GB VRAM**, 16 GB RAM, Blender 5.3.
- **Python:** `tts\.venv\Scripts\python.exe`
- **Testler:** `tts\.venv\Scripts\python.exe -m unittest discover -s tests` → **171/171 geçmeli**. Ayrıca `node --check arayuz/app.js` temiz olmalı.
- **Modeller:**
  - Ses: VoxCPM2 (TTS, ses klonlama)
  - Altyazı ve telaffuz kontrolü: faster-whisper large-v3-turbo
  - Görsel: FLUX.2 klein 4B
  - Müzik: ACE-Step 1.5
  - Video: Wan 2.2 TI2V-5B; isteğe bağlı FastWan Turbo
  - Blender robot kedi

## Kesin kurallar
1. **Lisans:** Yalnız ticari kullanılabilir **MIT / Apache-2.0 / CC0 / OFL** bileşen. LTX-Video ve FramePack bu kurala uymuyor. İkisi arayüzde "⚠ Ticari kullanım lisansı kısıtlı" etiketiyle duruyor; kaldırma kararı kullanıcının.
2. **Gizli bilgiler:** `.env` içinde API anahtarları var. **Okuma, yazdırma, loglama.**
3. **Para:** Ücretli bulut API'si çağırma.
4. **GitHub:** Repo `bagatarhansinan/maskot-studyo` **herkese açık**. Kullanıcı açıkça istemeden push yapma.
5. **Ekran kartı:** Aynı anda **tek GPU işi** çalıştır; 8 GB'ta ikinci iş bellek taşmasıyla çöker.
6. **Kullanıcı verisi:** `cikti/`, `tts/sesler*`, `maskot/` silinmez.
7. **Arayüz:** Metinler Türkçe ve acemi dostu; yardım için "?" balonları kullanılıyor.
8. **Sunucu:** Kod değişince `uygulama.py` sunucusunu yeniden başlat.

## Yapılanlar (commit sırasıyla, hepsi yerel `studyo-gelistirme` dalında)
| Commit | Alan | Özet | Rapor |
|---|---|---|---|
| e1361fc | Maskotlu anlatım | Telaffuz kontrolü seslendirmeyle paralel çalışıyor; özel adlarda yanlış alarm giderildi; müzik önbelleği düzeltildi; maskot geçişleri yumuşadı; HyperFrames denetimi temiz. Üretim 283 sn → 180 sn. | 1_maskotlu_anlatim.md |
| 090580e | Video motoru | Lisans denetimi ve etiketleri. Wan: istem önbelleği, grup offload, VAE döşeme, `--toplu` (tek model yüklemesi). FLUX 8 GB'ta fp8. Bellek taşmasında düşük profille bir kez yeniden deneme. Sade motor seçimi. Aynı senaryo 865 sn → 666 sn. | 2_video_motoru.md |
| f43df2a | Karma (video + yardımcı anlatıcı) | Maskot konumu orta/sağ/sol, 9:16 güvenli alanda (`KARMA_MASKOT_YER`). Whisper zamanlarına bağlı konuşma zıplaması. Blender anlatıcı şeffaf, arkasında bulanık video. Sahneler arası yakınlaşmalı geçiş. | 3_karma.md |
| 6a55b5a | Blender 3B Stüdyo | Kadraj en-boy oranına göre hesaplanıyor. Gölge kumlanması giderildi. Ağız sesin genliğine göre açılıp kapanıyor (`ek_motor.ses_zarfi`). Şeffaf MOV ProRes 4444 çıktısı. 6 hazır sahne. Zaman aşımı ve "Blender bulunamadı" için Türkçe hata. | 4_blender.md |
| c4f4844 | Prompt Atölyesi | Anahtarsız kural tabanlı iyileştirme (`prompt_kural_iyilestir`). FLUX'un içindeki Qwen3-4B ile yerel Türkçe→İngilizce çeviri (`uretim/cevir.py`). İstem puanı (`prompt_puanla`). Önce/sonra karşılaştırması, şablonlar, "Kurgudaki sahneye uygula". | 5_prompt_atolyesi.md |
| 2e2ab3f | FastWan Turbo | `uretim/video.py` içinde `DmdZamanlayici` (3 adım, CFG yok), `--turbo` bayrağı. Sahne başına ~466 sn → ~120 sn. İlk kareye sadakat zayıf olduğu için varsayılan **kapalı**. Ağırlık yoksa seçenek gizleniyor. | 6_fastwan.md |
| — | Tasarım incelemesi | Kullanıcı yolculuğu, rakip karşılaştırması ve Faz 0-3 yol haritası. | 7_tasarim_incelemesi.md |
| 7f3c92b | Faz 0 — hızlı düzeltmeler | Kurgu taslağı doğrudan sahnelere + Geri al; anahtarsız kurgu (Ollama → şablon); sade dil (motor adları yalnız Detaylı modda); sekme başlığında ilerleme, bitiş sesi/bildirimi; "ne oldu / ne yapmalı" hata kutusu; erişilebilirlik ve güvenlik düzeltmeleri. | 8_faz0.md |
| 0576875 | Faz 1 — bilgi mimarisi | Açılış = hızlı yol (`data-bolum="0"`: konu + görünüm + "Video oluştur"); üst menü Video oluştur / Projelerim / Araçlar / Ayarlar; tek "Yapay zekâ" ayarı (`/api/bilgi › llm_saglayicilari`); ilk açılış sihirbazı (Yerel / Karma / Bulut profili). | 9_faz1.md |
| acb813a | Faz 2 — yerel ve API altyapısı | Gemini TTS (`ses.py --motor`); hafif kurulum (`kurulum.ps1 -Bulut`); uygulama içi indirme yöneticisi (`INDIRME_MANIFEST`, `/api/ortam/indir`); ortak bulut adaptörü (fal + Veo, kalıcı görev); bütçe sınırı ve "bulutu kapat"; LLM yeniden deneme → yedek → şablon. `indir.ps1`/`Panel.bat` silindi. | 10_faz2.md |
| (commit yok) | Faz 3 — büyüme özellikleri | Faz 2 hataları: ses önbelleği motoru ayırt ediyor, ACE-Step kodu indirme yöneticisinden kuruluyor. Şablon galerisi (6), toplu üretim kuyruğu (`cikti/.kuyruk.json`, kalıcı), emoji + sentetik SFX altyazı (Noto Emoji OFL yerel), kanca puanı, marka kiti (`cikti/marka/`), Rhubarb ağız senkronu (isteğe bağlı, indirilmedi), uzun videodan Shorts, komutla düzenleme. Mantık `uretim/buyume.py`. | 11_faz3.md |

## Bilinen açıklar / sıradaki işler
- Video modunda altyazı Blender robotun yüzüne biniyor. Şimdilik "Altyazı yeri: alt" seçilince çözülüyor; kalıcı çözüm altyazıyı otomatik olarak yüzden uzağa yerleştirmek.
- FastWan Turbo sıcak ışığı griye çekiyor ve ilk kareden kayıyor. Renk sabitleme veya ilk kareye bağlı başlangıç denenebilir.
- Prompt Atölyesi'nde LLM yolu yalnız sahte yanıtlarla test edildi. Gemini ve NVIDIA'nın ücretsiz katman olduğu doğrulanmadı; doğrulanmadan gerçek çağrı yapma.
- Yerel çeviri ara sıra hatalı ("demli" → "milk tea"). Ayrıca model her çağrıda yeniden yükleniyor.
- Blender ağız hareketi: Rhubarb kuruluysa vizemlerle, değilse sesin yüksekliğiyle. Rhubarb hiç indirilip denenmedi (Ayarlar › Motorlar › İndir).
- Faz 3 yolları (Shorts uçtan uca, toplu kuyruk gerçek üretimle, LLM kanca/komut/an seçimi) yalnız sahte yanıt ve birim testle denendi.
- Gemini TTS ve tüm bulut yolları yalnız sahte yanıtla denendi; fiyatlar doğrulanmadı.
- Test edilmeyenler:
  - 16:9 ve 1:1 karma modu
  - 81 kare ve üzeri Turbo
  - Gerçek bellek taşması (OOM) yolu
  - Bulut motorları (yalnız sahte testle denendi)
- Arayüzün çoğu API üzerinden test edildi; tarayıcıda tıklayarak uçtan uca bir kontrol yapılmalı.
- Bilinen konsol hatası: Blender formu `D.bilgi` yüklenmeden çağrılınca TypeError (Faz 3 öncesinden).
- Faz 3 değişiklikleri commit edilmedi; kullanıcı istemeden commit/push yapma.

## Çalışma şekli
- Değişiklikten önce ilgili raporu ve çağıranları oku. En küçük çalışan değişikliği yap.
- Yeni mantık için `tests/` altına test ekle.
- Test çıktılarını `cikti/gelistirme_testleri/` altına koy.
- Kullanıcı Türkçe yazar; Türkçe ve sade cevap ver.
