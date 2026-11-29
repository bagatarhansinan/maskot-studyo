# Maskot Stüdyo

**Türkçe kısa videolar için yerel yapay zekâ stüdyosu.** Bir konu yaz, sahnelerini düzenle ve maskotlu, sinematik ya da karma bir dikey video üret. Seslendirme, altyazı ve montaj bilgisayarında çalışır. İstersen Gemini’den düzenlenebilir bir kurgu taslağı alabilir veya kendi metninle başlayabilirsin.

![Maskot Stüdyo karma video örneği. Arıların görüntüsü üzerinde bir bilgi kartı, Türkçe altyazı ve şeffaf maskot görünüyor.](docs/karma-video.png)

## Neler yapabilirsin?

- **Maskotlu anlatım:** Sahneye poz, animasyonlu kart, anlatıcı ve altyazı ekle.
- **Sinematik video:** MP4 klibini yükle veya FLUX ve Wan ile sahne klibi üret.
- **Karma video:** Sinematik klibin üzerinde şeffaf maskot, bilgi kartı ve altyazı kullan.
- **Maskot atölyesi:** Yeni bir karakter tarif et, pozlarını üret, yarım kalan poz üretimine devam et.
- **Dışa aktar:** 1080×1920 MP4 ve ayrı SRT altyazı indir. Önceki videoları panelden tekrar aç.

Gemini bağlantısı isteğe bağlıdır ve açıldığında konu Gemini’ye iletilir. Seslendirme ve video çıktısı yerel olarak üretilir. Blender’dan dışa aktardığın bir MP4’ü sahne klibi olarak kullanabilirsin. Panel, `.blend` dosyalarını doğrudan render etmez.

## Windows’ta kolay kurulum

1. GitHub’da **Code → Download ZIP** seçeneğini kullan ve ZIP’in tamamını bir klasöre çıkar.
2. **`Kurulum.bat`** dosyasına çift tıkla. Eksikse Python 3.13 ve Node.js kurulur. Ardından Python paketleri, seslendirme ve altyazı modelleri indirilir. Kurulum tamamlanınca panel tarayıcıda açılır.
3. Sonraki açılışlarda **`Panel.bat`** dosyasını kullan. Panelin adresi [127.0.0.1:7860](http://127.0.0.1:7860/).

İlk deneme için **Maskotlu anlatım → Kurgu → Örnek kurguyu yükle** yolunu izle. Gemini hesabı veya anahtarı gerekmeden örneği düzenleyip üretebilirsin.

Windows 11 ve RTX 4060 Laptop 8 GB ile denendi. Güncel NVIDIA sürücüsü, internet bağlantısı ve ilk kurulum için yaklaşık **20 GB boş alan** önerilir. Python veya Node.js eksikse kurulum [WinGet](https://learn.microsoft.com/windows/package-manager/winget/) kullanır. Blender, FLUX, Wan ve ACE-Step temel kurulum için isteğe bağlıdır.

<details>
<summary>Elle kurulum ve sorun giderme</summary>

Python 3.13 ve Node.js kuruluysa PowerShell’i proje klasöründe aç:

```powershell
py -3.13 -m venv tts\.venv
.\tts\.venv\Scripts\python.exe -m pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128
.\tts\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

İlk seslendirme ve altyazı için modelleri indir:

```powershell
.\tts\.venv\Scripts\hf.exe download openbmb/VoxCPM2
.\tts\.venv\Scripts\hf.exe download deepdml/faster-whisper-large-v3-turbo-ct2
```

Ardından `Panel.bat` dosyasını aç. Kurulumu değiştirmeden temel bileşenleri denetlemek için PowerShell’de `.\Kurulum.bat -Kontrol` çalıştır.

</details>

### İsteğe bağlı motorlar

- **Gemini:** `.env.example` dosyasını `.env` olarak kopyala ve kendi `GEMINI_API_KEY` değerini gir. Paneli yeniden başlat.
- **Yapay zekâ görselleri ve maskot üretimi:** `hf download black-forest-labs/FLUX.2-klein-4B --exclude flux-2-klein-4b.safetensors` komutunu proje ortamındaki `hf.exe` ile çalıştır.
- **Wan klip üretimi:** `indir_wan.ps1` betiği model ağırlıklarını indirir.
- **Fon müziği:** Kendi ses dosyanı yükleyebilir veya ACE-Step 1.5’i ayrı bir Python ortamında kurabilirsin. Kod, ACE-Step ortamını `music_gen/ACE-Step-1.5/.venv` altında arar.

## Geliştirme

```powershell
.\tts\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
node --check arayuz/app.js
```

- `uygulama.py` ve `arayuz/` yerel FastAPI panelini oluşturur.
- `panel.py` gelişmiş Gradio araçlarını `/uzman/` altında sunar.
- `uretim/` senaryo, seslendirme, klip, montaj ve kalite kontrolünü yürütür.

Bu depo Windows için kaynak kodu ve kurulum betiklerini içerir. Model ağırlıkları kurulum sırasında indirilir. Kullanılan üçüncü taraf modellerin koşulları kendi model kartlarında yer alır.
