# Maskot Stüdyo

**Türkçe YouTube Shorts ve dikey videolar için yerel yapay zekâ stüdyosu.** Bir konu ve hedef süre yaz, sahnelerini düzenle, sesini prova et ve 1080×1920 MP4 + SRT altyazı + hazır YouTube/Shorts başlık/açıklama paketi al. Seslendirme, altyazı hizalama ve montaj kendi Windows bilgisayarında çalışır; ekran kartın yoksa ses (Gemini) ve video bulutta üretilebilir.

![Maskot Stüdyo karma video örneği. Arıların görüntüsü üzerinde bir bilgi kartı, Türkçe altyazı ve şeffaf maskot görünüyor.](docs/karma-video.png)

## İlk videomu nasıl oluştururum? (En kısa yol)

1. Windows'ta ZIP'in tamamını yazılabilir bir klasöre çıkar. İlk kurulum için internet bağlantısı ve tam kurulum için yaklaşık 20 GB boş disk alanı gerekir. Python 3.13 veya Node.js eksikse kurucu bunları WinGet ile yükler. WinGet bulunamazsa Microsoft Store'dan **App Installer**'ı kurup tekrar dene.
2. **`Baslat.bat`** dosyasına çift tıkla. Klasörde `Maskot Studio.exe` varsa başlatıcı onu açar. İlk kurulumda iki seçenek sunulur:
   - **Tam kurulum** (CUDA destekli NVIDIA ekran kartı) yerel VoxCPM2 seslendirme ve Faster-Whisper altyazıyı kurar. Ek görsel ve video modellerini Ayarlar'dan indirebilirsin.
   - **Hafif kurulum** ekran kartı gerektirmez ve Faster-Whisper altyazıyı işlemcide çalıştırır. Varsayılan Gemini seslendirmesi için Ayarlar'da Gemini API anahtarını (`GEMINI_API_KEY`) gir. Kurucu `nvidia-smi.exe` komutunu bulamazsa otomatik olarak hafif kuruluma geçer.
3. Kurulum tamamlanınca panel tarayıcıda açılır. Tarayıcı açılmazsa [http://127.0.0.1:7860/](http://127.0.0.1:7860/) adresini aç. Sonraki açılışlarda yine **`Baslat.bat`** veya varsa **`Maskot Studio.exe`** kullan. Başlatıcı penceresini paneli kullanırken açık tut.
4. **1. Üretim türü:** Ek model indirmeden hemen denemek için **Maskotlu anlatım** veya Blender kuruluysa **Blender ile üret (ana karakter)** seç.
5. **2. Kurgu:** Konu yaz (veya **Örnek kurguyu yükle** tıkla), sahneleri gözden geçir.
6. **3. Ses ve görünüm:** Anlatıcı sesi ve tema seç; istersen **Seçili sahneyi prova et** ile sesi ve altyazıyı üretim öncesi dinle.
7. **4. Üret:** Sunucu planını gör ve **Videoyu üret** düğmesine bas. Çıktılar `cikti/` altında ayrı proje klasörüne kaydedilir.

> Tam kurulumda örnek kurgu ve yerel seslendirmeyle ilk videonu API anahtarı olmadan oluşturabilirsin. Gemini veya Claude ile otomatik senaryo taslağı üretmek için seçtiğin sağlayıcının anahtarı gerekir.

## Tek başına görsel, klip ve ses üret

Ana ekrandaki **Görsel oluştur**, **Klip oluştur** ve **Ses oluştur** girişleri ayrı bir video projesi gerektirmez. Görsel atölyesi bir PNG, klip atölyesi MP4, ses atölyesi anlatım veya fon müziği üretir. Motorların kurulum durumu için **Ayarlar → Motorlar** ekranını aç. Teknik seçenekleri üst menüden **Ayrıntılı ayarlar** ile göster.

## Üretim Yolları ve Gereksinimler

| Üretim yolu | Ne yapar? | Ek indirme / gereksinim | Bu cihazda (RTX 4060 8 GB, 16 GB RAM) durumu |
|---|---|---|---|
| **Maskotlu anlatım** | 2B maskot pozları, animasyonlu bilgi kartları, seslendirme ve kelime vurgulu altyazı | Yalnız temel kurulum (~20 GB disk) | Gerçek üretimle doğrulandı |
| **Hazır 3B Blender maskotu** | Uygulamanın yerleşik 3B robot kedi stüdyosunu seçilen poz, hareket, ışık (`isik_yonu`, `isik_degisimi`, `neon_studyo`) ve kamerayla şeffaf WebM olarak render eder | Blender 4.2+ (`~1 GB` disk, FLUX/Wan gerekmez) | Blender 5.3 ile saf + karma + çok sahneli gerçek üretim doğrulandı |
| **Kullanıcı MP4 klibi** | Kendi MP4 dosyanı (veya kendi özel `.blend` projenden Blender'da dışa aktardığın MP4'ü) sahneye arka plan olarak ekler | Ek model indirmez | Gerçek montaj ve önbellek doğrulandı |
| **Wan 2.2** (önerilen, **Apache-2.0**) | İlk kareyi FLUX.2 veya LongCat ile çizer, Wan 2.2 TI2V-5B ile sinematik hareketlendirir | ~47 GB disk (FLUX.2 + Wan, Ayarlar › Motorlar'dan indirilir), 8 GB VRAM | Varsayılan video motoru; gerçek üretimle doğrulandı (8 GB laptopta sahne başına ~3 dk hızlı 480p, ~8 dk dengeli 720p) |
| **LTX-Video 2B** ⚠ *Ticari kullanım lisansı kısıtlı* | İlk kareyi FLUX.2 veya LongCat ile çizer, LTX-Video 2B (8 adım) ile hızlı hareketlendirir | ~15 GB disk (`LTX-Kurulum.bat` + `FLUX.2-klein-4B`), 8 GB VRAM | Ayar paneli ve üretim hattı doğrulandı |
| **FramePack I2V** ⚠ *Ticari kullanım lisansı kısıtlı* | İlk kareyi HunyuanVideo tabanlı FramePack + FP8 + TeaCache ile 30 fps akıcı hareketlendirir | ~30 GB disk (`FramePack.bat`), 8 GB VRAM | Tam ayar paneli ve üretim hattı doğrulandı |
| **Bulut Video API** | Seedance 1.5 Pro / 2, Kling 2.1, Veo 3.1, Hailuo 02 (fal.ai) ve Google Veo (doğrudan) ile klip üretir | İlgili API anahtarı (Ayarlar'dan girilir). Klip bulutta üretilir; seslendirme için ya yerel VoxCPM2 (NVIDIA ekran kartı) ya da Gemini sesi (bulut) gerekir | Yalnız sahte yanıtlarla test edildi; bütçe sınırı ve görev sürdürme var |
| **Prompt Atölyesi** | Tek Türkçe fikri LLM ile motora özel optimize edip doğrudan görsel (PNG) veya video (MP4) üretir | Seçili görsel/video motoru veya Bulut API | Canlı arayüz ve doğrulama hazır |

### Model lisansları (ticari kullanım)

Kural: yalnız MIT / Apache-2.0 lisanslı modeller ticari kullanıma serbest sayılır. Kısıtlı motorlar silinmedi; panelde ⚠ ile işaretlidir ve plan ekranında uyarı çıkar.

| Model | Lisans | Ticari kullanım |
|---|---|---|
| Wan 2.2 TI2V-5B (video) | [Apache-2.0](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers) | Serbest |
| FastWan2.2-TI2V-5B (Wan Turbo, isteğe bağlı) | [Apache-2.0](https://huggingface.co/FastVideo/FastWan2.2-TI2V-5B-FullAttn-Diffusers) | Serbest |
| FLUX.2 klein 4B (ilk kare) | [Apache-2.0](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) | Serbest |
| LongCat-Image-Dev (ilk kare) | [Apache-2.0](https://huggingface.co/meituan-longcat/LongCat-Image-Dev) | Serbest |
| LTX-Video 2B 0.9.6 distilled | [LTX-Video Open Weights License](https://huggingface.co/Lightricks/LTX-Video/blob/main/LTX-Video-Open-Weights-License-0.X.txt) (kod Apache-2.0) | ⚠ Kısıtlı: yıllık geliri ≥10 milyon $ olanlar ücretli lisans almalı, kullanım yasakları var |
| FramePack (HunyuanVideo + FramePackI2V_HY) | [Tencent Hunyuan Community License](https://huggingface.co/tencent/HunyuanVideo/blob/main/LICENSE) (kod Apache-2.0); görüntü kodlayıcı deposu [FLUX.1 Redux dev, ticari olmayan](https://huggingface.co/black-forest-labs/FLUX.1-Redux-dev) | ⚠ Kısıtlı: AB, Birleşik Krallık ve Güney Kore'de geçersiz, 100 milyon aylık kullanıcı sınırı |

Ayrıntı ve kaynaklar: `docs/gelistirme_raporlari/2_video_motoru.md`.

### Blender ayrımı (önemli)

- **Uygulamanın kendi Blender sahnesi:** Panelde **Blender ile üret** veya sahne motoru olarak **Blender (3B robot kedi)** seçtiğinde, uygulama hazır 3B robot kedi karakterini seçtiğin poz, hareket, ışık ve kamera açısıyla doğrudan render eder. Serbest metinden yeni 3B oda/dekor üretmez.
- **Özel `.blend` dosyaları:** Panel keyfi `.blend` dosyalarını doğrudan açıp render etmez. Kendi `.blend` sahneni Blender içinden MP4 olarak dışa aktarıp kurgu adımında **hazır klip (MP4)** olarak yükleyebilirsin.

## Kurulum Detayları

<details>
<summary>Elle kurulum ve sorun giderme</summary>

Kaynak pakette `Baslat.bat` ile başlatılan ilk kurulum yarıda kalırsa başlatıcıyı tekrar açıp aynı kurulum türünü seç. Mevcut bir kurulumda panel açılmazsa `Kurulum.bat` dosyasını açıp kullandığın kurulum türünü yeniden seçebilirsin.

Tam kurulumu elle yapmak için Python 3.13 ve Node.js kuruluysa PowerShell’i proje klasöründe aç:

```powershell
py -3.13 -m venv tts\.venv
.\tts\.venv\Scripts\python.exe -m pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128
.\tts\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Temel seslendirme ve altyazı modellerini indir:

```powershell
.\tts\.venv\Scripts\hf.exe download openbmb/VoxCPM2
.\tts\.venv\Scripts\hf.exe download deepdml/faster-whisper-large-v3-turbo-ct2
```

Kurulumu değiştirmeden denetlemek için PowerShell’de tam kurulumda `.\Kurulum.bat -Kontrol`, hafif kurulumda `.\Kurulum.bat -Kontrol -Bulut` çalıştır.

</details>

### İsteğe bağlı eklentiler

- **Gemini / Claude senaryo asistanı:** `.env.example` dosyasını `.env` olarak kopyala, `GEMINI_API_KEY` veya `ANTHROPIC_API_KEY` gir ve paneli yeniden başlat.
- **Model ağırlıkları (FLUX.2 klein ~15 GB, Wan 2.2 ~32 GB, Wan Turbo ~10 GB, ACE-Step ~9 GB):** panelde **Ayarlar › Motorlar ve depolama › İndir**. İndirmeden önce boyut, boş disk ve donanıma uygunluk gösterilir; ilerleme GB/yüzde olarak görünür, iptal edilebilir ve kaldığı yerden sürer. Wan Turbo inince Video motoru kutusunda "Turbo" seçeneği görünür.
- **LTX-Video 2B:** `LTX-Kurulum.bat`
- **Fon müziği (ACE-Step 1.5):** Kendi ses dosyanı yükleyebilir veya ACE-Step 1.5 ortamını `music_gen/ACE-Step-1.5/.venv` altına kurabilirsin.

## Geliştirme ve Doğrulama

```powershell
.\tts\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
node --check arayuz/app.js
```

- `uygulama.py` ve `arayuz/`: yerel FastAPI paneli (4 adımlı akış, Light/Dark tema, Prompt Atölyesi, 9:16/16:9/1:1 en-boy oranları, canlı prova, plan/maliyet doğrulama, YouTube/Shorts paketi).
- `uretim/`: kurgu ve 9 sağlayıcılı LLM geçidi (`kurgu.py`), ses (`ses.py`), montaj/HyperFrames/altyazı (`anlatim.py`), bulut video adaptörleri (`bulut_motor.py`), Blender 3B sahne (`blender_sahne.py`), motor yönetimi (`ek_motor.py`, `framepack_cli.py`, `ltx_cli.py`, `longcat_cli.py`), ayarlar ve depolama (`ayarlar.py`, `ortam_yonetim.py`), kalite kontrolü (`qa.py`).

> Depo yalnızca kaynak kodu, testleri ve kurulum betiklerini içerir. Model ağırlıkları, `.env` API anahtarları, kişisel ses kayıtları ve üretilen videolar `.gitignore` ile dışarıda tutulur.
