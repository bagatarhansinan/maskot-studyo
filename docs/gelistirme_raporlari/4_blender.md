# 4 — Blender 3B Stüdyo: kadraj, gölge kalitesi, dudak senkronu, hata yönetimi, acemi dostu arayüz

Tarih: 2026-12-02 · Dal: `studyo-gelistirme` · Donanım: RTX 4060 Laptop 8 GB, 16 GB RAM, Blender 5.3.0
Kapsam: "Blender 3B Stüdyo" sekmesi ve üretim hattındaki Blender sahneleri. 1–3. raporların işine dokunulmadı. Karma modun Blender'ı şeffaf fonla kullanması (`uygulama.py:326-327`) aynen duruyor. Yeni bağımlılık yok, ücretli API çağrılmadı. Blender harici süreç olarak çağrılıyor, eklenti kodu kopyalanmadı.

## Özet

| | Önce (tur 1) | Sonra (son test) |
|---|---|---|
| Kadraj | 54 mm ve sabit 6,15 m mesafe. 9:16'da kulaklık, kulak ve anten kenardan kesiliyor, ampul üst kenara değiyor | Kamera mesafesi en-boy oranına göre hesaplanıyor (%10 pay). 9:16, 16:9 ve 1:1'de karakter tam kadrajda |
| Gölgeler | Yumuşak alan ışığı gölgelerinde belirgin kumlanma var (32 örnekte bile) | Işıklarda `use_shadow_jitter`. Gölgeler pürüzsüz. Kare önizleme 32 örnek, klip 16 örnek, "Hızlı" mod 8 örnek |
| Neon halka / podyum | Emisyon 5,5 ve kalın torus: karakterin arkasında bembeyaz dev disk | İnce halka, emisyon 1,6–2,2. Renk görünüyor, patlama yok |
| Konuşma | Ağız sabit (5 nokta) | Robot kedide ağız ve dil anlatım sesinin genliğiyle açılıp kapanıyor (WAV'dan kare başına RMS). Ses yoksa hece ritminde yapay zarf. Maskot PNG kartı genlikle hafifçe esniyor |
| Şeffaf çıktı | Yalnız WebM VP9 alfa | WebM ya da **MOV ProRes 4444** (`yuva444p10le`). Premiere, DaVinci ve CapCut masaüstü için |
| Hata yönetimi | Blender bulunamazsa kısa mesaj. Zaman aşımı yok. Önizleme klibi başka GPU işiyle aynı anda çalışabiliyor | `BLENDER_YOLU` ortam değişkeni, sürüme göre sıralama, Türkçe yönlendirici mesaj. Zaman sınırı (90 sn + 1,5 sn/kare) aşılınca süreç durur ve anlaşılır hata verir. Klip önizlemesi GPU kilidini alıyor |
| Arayüz | Hazır sahne yok, yardım yok, ilerleme yalnız saniye | 6 hazır sahne çipi, 3 "?" yardımı, "kare 48/84" ilerlemesi, 8 sn seçeneği, şeffaf biçim seçimi |
| Günlük | Blender çıktısı ayrıntılı | `-q -noaudio`, 12 karede bir ilerleme satırı, Blender 5 `use_nodes` uyarıları susturuldu |
| Testler | 83 | **89** (yeni `tests/test_blender.py`, 6 test), hepsi geçiyor. `node --check` temiz |

## Değişiklikler (dosya:satır)

- `uretim/blender_sahne.py:41-44` yeni cfg alanları: `ornek` (4–64), `zaman_siniri`, `agiz_zarf` (kare başına 0..1). `:85-93` ses yoksa "konusma" hareketinde yapay hece ritmi ve `zarf(frame)`. `:75` örnek sayısı cfg'den.
- `:125,133` `add_mesh(..., minor=)` ile ince torus. `:237-242` maskot PNG kartında genlikle esneme. `:309-317` konuşan ağız (mat koyu ağız içi ve dil, her karede ölçek anahtarı). Ses zarfı yoksa eski nokta ağız kalıyor.
- `:427-434` podyum halkası ve neon halkalar (ince, düşük emisyon). `:460-461` alan ışıklarında gölge titreşimi (jitter).
- `:524-532` en-boy oranına göre kadraj katsayısı `_k` ve `_cam()`. `:543-557` bütün kamera yolları `_cam` üzerinden ölçekleniyor (kare 1:1, 512 px üretimde eskisine çok yakın: ×1,07).
- `:566-576` `render_write` işleyicisi: 12 karede bir `BLENDER_KARE n/N`, sınır aşılınca `BLENDER_ZAMAN_ASIMI` ve `os._exit(124)` (animasyon render hızı korunuyor). `:6-10` DeprecationWarning filtresi.
- `uretim/ek_motor.py:204-212` `blender_yolu`: `BLENDER_YOLU` ve sürüme göre sıralama ("4.10" > "4.9"). `:215-241` `ses_zarfi(wav, bas, sure, fps)`: yalnız stdlib (`wave` + `array`). Sessizlik eşiği %8, hızlı açılma ve yavaş kapanma.
- `ek_motor.py:743-751` anlaşılır "Blender bulunamadı" mesajı, varsayılan `ornek` (kare 32, klip 16) ve `zaman_siniri`. `:765` `-noaudio -q`. `:775-783` zaman aşımı hatasını Türkçe mesaja çeviriyor. `:793-803` `.mov` ise ProRes 4444 alfa.
- `uretim/anlatim.py:609-610` Blender klibinin parmak izine `metin` eklendi (yalnız Blender, diğer motorların önbelleği bozulmuyor). `:945-953` sahne Blender ise anlatım WAV'ından o sahnenin ses zarfı çıkıyor, `hiz_modu=hizli` ise 8 örnek. `:1316-1317` sesli üretimde sahnelere `_ses` yolu veriliyor.
- `uygulama.py:2241-2242` Blender yok mesajı. `:2259-2260` `bicim: "mov"` seçeneği. `:2283-2284` klip önizlemesi `kilit=True` (tek kare serbest).
- `arayuz/index.html:141` başlıkta "?". `:176-185` "Hazır sahneler" şeridi (Temiz stüdyo, Sıcak krem, Neon gece, Gün batımı, Uzay, Video üstü). `:226-238` 8 sn süre, şeffaf biçim seçimi (WebM / MOV ProRes 4444) ve "?". Kare önizleme etiketi "~4 sn" (ölçülen süre).
- `arayuz/app.js:26-28` yardım metinleri (`blender`, `blender-hazir`, `blender-bicim`). `:2563-2571` `BL_HAZIR`. `:2640-2646` hazır sahne tıklaması. `:2699-2705` `bicim` gönderimi ve günlükten kare ilerlemesi. `:2717-2723` MOV sonucu için indirme kartı (tarayıcı MOV oynatamaz).
- `tests/test_blender.py` (yeni, 6 test): ses zarfının sessizlikte kapalı, konuşmada açık olması ve dilim alma; `BLENDER_YOLU`; Blender yok ve zaman aşımı mesajları; MOV/ProRes komutu, `-noaudio`, varsayılan örnek ve sınır; Blender parmak izinin metne bağlı olması (Wan'ın olmaması).

## Ölçümler (gerçek render, `cikti/gelistirme_testleri/blender/`)

Uç nokta süresi = `POST /api/blender-onizle` isteğinden iş bitene kadar (Blender açılışı ~2 sn + render + ffmpeg).

| Tur | Senaryo | Süre | Çıktı (ffprobe) | Bulgu → yapılan |
|---|---|---|---|---|
| 1 (eski kod) | Robot kare, 9:16, koyu stüdyo + podyum | 3,6 sn | PNG 540×960 | Kenarlardan kesik, gölgede kumlanma, podyum halkası beyaz patlıyor |
| 1 | Robot klip 3,5 sn, stüdyo | 15,2 sn | h264 540×960, 84 kare, 24 fps | Ağız hareketsiz |
| 1 | Robot klip 3,5 sn, şeffaf | 14,7 sn | VP9 `alpha_mode=1` | Anten ve kulak kesik |
| 1 | Maskot kartı kare, neon oda + neon halka | 4,2 sn | PNG | Neon halka dev beyaz disk |
| Deney | Gölge kumlanması (tek kare, CLI) | 2,9–3,4 sn | `tur1/deney_*.png` | 8/16/32/64 örnek, dither 0, fast GI kapalı, gölge ışını 3: kumlanma kalıyor. Gölgeler kapalıyken temiz (kaynak gölge). **Jitter açık + 16 örnek temiz**. Kare başına sabit maliyet ~0,077 sn, örnek başına ~6 ms (540×960) |
| 2 | Aynı senaryolar + MOV + 16:9 uzay | kare 3,6 / klip stüdyo 17,8 / şeffaf 14,3 / MOV 2,5 sn 11,2 / maskot 4,1 / 16:9 3,6 sn | ProRes `yuva444p12le` (alfa), 60 kare | Kadraj ve halka düzeldi. Jitter stüdyo klibine ~2,5 sn ekledi (karşılığında temiz gölge). Ağız çok küçük ve parlak → büyütüldü, mat koyu yapıldı, yapay ritim sürekli |
| 3 | **Gerçek üretim** `POST /api/uret`, video modu, 2 Blender sahnesi (stüdyo/yakınlaş, neon/orbit), VoxCPM sesi | **133 sn** toplam. Blender klibi 101 kare 13,0 sn (512², 0,13 sn/kare) | 1080×1920, 30 fps, 7,7 sn, h264+aac | Ağız sesle eşleşiyor: zarf `0,0 0,0 0,73 0,52 0,68 0,54 0,14 0,03 0,01 0,26 …` ile kareler uyumlu (`tur3/kk/agiz_klip0.png`). Göz kırpma çalışıyor. Günlük kalabalık → 12 karede bir |
| Son | Kare 9:16, stüdyo klip, şeffaf klip, maskot neon orbit klip, 1:1 krem kare | 3,6 / 17,8 / 14,3 / 16,9 / 3,5 sn | Tümü beklenen boyut, kare sayısı ve alfa | Görsel kontrol temiz (`son/*.png`, `*_serit.png`) |

Ek: zaman aşımı gerçek Blender ile denendi (`zaman_siniri=3`, 6 sn klip). Süreç 5,0 sn'de durdu ve Türkçe "sınırını aştı" mesajı geldi.
GPU: Blender arka plan modunda **NVIDIA RTX 4060 + Vulkan** kullanıyor (`gpu.platform` ile doğrulandı). Tümleşik GPU'ya düşmüyor.

## Araştırma ve kaynaklar

- EEVEE (Blender 4.2+ "EEVEE Next", 5.x'te adı `BLENDER_EEVEE`): yumuşak gölgeler için ışık başına "Jitter" seçeneği, gölgeyi render örneklerine yayarak kumlanmayı giderir. Bedeli her örnekte gölge haritasının yenilenmesi. Kaynak: Blender kılavuzu, EEVEE › Light settings ve Render › Shadows (`docs.blender.org/manual/en/latest/render/eevee/`). Ölçümle doğrulandı.
- OptiX/CUDA yalnız Cycles içindir. EEVEE rasterleştirici, GPU'yu OpenGL/Vulkan üzerinden kendiliğinden kullanır. Bu yüzden ayar eklenmedi. Cycles bu stilize sahne için 10× daha yavaş olurdu, denenmedi.
- Blender CLI: `-b --factory-startup -noaudio -q --python-exit-code 1` (Blender `--help` çıktısıyla doğrulandı).
- ProRes 4444 alfa: ffmpeg `prores_ks -profile:v 4444 -pix_fmt yuva444p10le`. WebM VP9 alfa `yuva420p` (mevcut).
- Dudak senkronu: Rhubarb Lip Sync (MIT) incelendi. Ayrı ikili ve fonem tanıma gerektiriyor, 8 ağız şekli ister. Robotun tek elipsoid ağzı için genlik zarfı yeterli, ek indirme ve lisans yükü yok. Bu yüzden eklenmedi. Whisper kelime zamanları üretimde kliplerden **sonra** hesaplandığı için kullanılamadı. Anlatım WAV'ı kliplerden önce hazır, genlik oradan alınıyor.
- Blender MCP eklentisi ve kodu projeye alınmadı.

## Riskler ve atlananlar

- **Video modunda altyazı robotun yüzüne biniyor** (tur 3, `tur3/kk/serit_tum.png`: "Merhaba!" gözlerin üstünde). Bu, 1. ve 3. raporun yerleşim alanında (`anlatim.py` altyazı yeri), dokunulmadı. "Altyazı yeri: alt" ile çözülür. Varsayılanın değişmesi ayrı karar.
- Stüdyo fonlu klip, jitter yüzünden ~%15 yavaşladı (15,2 → 17,8 sn / 3,5 sn klip). "Hızlı" üretim modu 8 örneğe iniyor. Kare atlama (12 fps render + kopya) uygulanmadı: kamera hareketlerinde takılma yapar, kazanç en fazla yarı.
- Kadraj değişikliği ve dudak senkronu, mevcut Blender klip önbelleğini bir kez geçersiz kılar (parmak izine `metin` eklendi). Diğer motorlar etkilenmez.
- Ağız yalnız genliğe bakıyor, fonem şekli yok ("o" ile "i" aynı görünür). Maskot PNG kartında ağız yok, yalnız esneme var.
- Zaman sınırı `render_write` anında denetleniyor. Tek bir karede takılan sürücü (GPU donması) yakalanmaz. Genel iptal düğmesi süreci yine öldürür.
- Blender 4.2 altı sürüm denetimi yapılmıyor (yalnız 5.3 test edildi). `blend_method` 5.x'te kullanımdan kalkacak, şimdilik çalışıyor.
- Tarayıcıda arayüz tıklanarak denenmedi. JS sözdizimi denetlendi, uç noktalar API ile test edildi.
- Test sürücüsü `cikti/gelistirme_testleri/blender/bl_test.py`, senaryolar `senaryo*.json`, ölçümler `tur1|tur2|son/olcum.json`.
