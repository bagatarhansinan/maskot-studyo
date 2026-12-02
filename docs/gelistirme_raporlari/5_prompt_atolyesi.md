# 5 — Prompt Atölyesi: anahtarsız iyileştirme, yerel çeviri, puan ve şablonlar

Tarih: 2026-12-02 · Dal: `studyo-gelistirme` · Donanım: RTX 4060 Laptop 8 GB, 16 GB RAM, Windows 11

Kapsam: "Prompt Atölyesi" sekmesi (tek istem → görsel/video). Ücretli API çağrılmadı. Gemini ve NVIDIA anahtarı tanımlı
görünüyordu ama ücretsiz katman olduğu doğrulanamadığı için **hiç LLM çağrısı yapılmadı**; LLM yolu yalnız sahte testlerle doğrulandı.
Yeni bağımlılık ve indirme yok.

## 1. Önceki durum ve sorunlar
- İyileştirme **yalnız LLM ile** çalışıyordu; anahtar yoksa 409 hatası, LLM hata verirse 502. Anahtarsız kullanıcı hiçbir şey yapamıyordu.
- Puan, eksik denetimi, önce/sonra karşılaştırması, negatif istem bilgisi, şablon ve "sahneye uygula" yoktu.
- Varsayılan video motoru `ltx` idi (lisansı kısıtlı; 2. rapor Wan'ı önerilen yaptı).
- Atölyeden Wan'a yalnız hareket istemi gidiyordu; 2. ajanın bulgusu (hareket + ilk kare tarifi birlikte → daha tutarlı) burada uygulanmamıştı.
- `gorsel_prompt_denetle` yalnız İngilizce kalıpları tanıyordu ("hızla yakınlaşıyor", "binlerce küçük nöron" kaçıyordu).

## 2. Araştırma özeti
| Konu | Bulgu | Uygulama |
|---|---|---|
| FLUX.2 istem formülü | Özne + eylem + stil + bağlam; **ilk kelimeler daha ağır**; 30-80 kelime ideal; **negatif istem desteklenmez**; çok dilli | Kullanıcının sözü hep başta kalır, eklemeler sona; negatif yerine "istediğini yaz" açıklaması |
| Wan istem formülü (Alibaba) | Temel: özne + sahne + hareket; ileri: + estetik (ışık kaynağı, plan boyu, lens, kamera hareketi) + stil; **I2V: hareket + kamera** | Eksik kamera/ışık/lens/hareket eklenir; Wan'a hareket + ilk kare birleşik ve tekrarsız gider |
| LTX-Video | Ana eylemi tek cümleyle başlat, ayrıntılar, kamera, ışık; ≤200 kelime | Uzunluk sınırı 200 kelime; LTX negatif istem önerisi bilgi olarak gösterilir |
| Wan negatif istem | Resmî Çince liste (2. ajan ekledi, `video.py` otomatik uygular) | Arayüzde ne işe yaradığı Türkçe gösterilir; düzenlenebilir yapılmadı |
| Türkçe → İngilizce (yerel/ücretsiz) | **FLUX.2 klein'ın metin kodlayıcısı tam bir Qwen3-4B sohbet modeli** (`Qwen3ForCausalLM`, Apache-2.0, zaten diskte, 7.5 GB). Alternatifler: OPUS-MT tr-en (indirme gerekir), Argos Translate (kurulu değil) | **Evet**: `uretim/cevir.py` bu modeli çevirmen olarak kullanır; indirme/anahtar/internet yok |
| Blender sahne parametreleri | Blender sekmesinde zaten LLM'siz yerel çözücü var (`_blender_prompt_yerel`) | Atölyeye eklenmedi (ayrı sekme, 4. ajanın alanı) |

## 3. Değişiklikler (dosya:satır)
- `uretim/kurgu.py:656-659` `_HIZLI_KAMERA_RE`, `_INCE_AG_RE`, `_ZAMAN_ATLAMA_RE` Türkçe karşılıklarla genişletildi (hızla/aniden, binlerce küçük/nöron ağı, gündüzden geceye/dönüşüyor).
- `uretim/kurgu.py:919-987` kural tabanlı altyapı: `_PA_KALIP` (kamera/ışık/stil/hareket, TR+EN), `_PA_TR_RE` (Türkçe algılama; `:939` büyük/küçük duyarlı harf sınıfı — IGNORECASE 'İ'yi 'i' sanıp İngilizceyi Türkçe sayıyordu), `_PA_AGIRLIK`, `_PA_AZAMI_KELIME`, `_PA_EK` (motor başına eklemeler; geniş plan için 24mm + derin odak), `_PA_MANZARA_RE` (`:965`), `_PA_KULTUR` (`:968`, yerel nesne sözlüğü: simit, çay bardağı, Galata, Türk kahvesi, Kapadokya, lokum, nazar, vapur), `NEGATIF_BILGI` (`:978`).
- `uretim/kurgu.py:989` `prompt_puanla` — 0-100 puan, eksik alanlar + Türkçe ipucu, denetim uyarıları (-10/uyarı), Türkçe kaldıysa -15, çok kısa/uzun -10.
- `uretim/kurgu.py:1019` `prompt_kural_iyilestir` — LLM'siz iyileştirme: kullanıcı metni başta, eksik kadraj/ışık/lens/kadraj oranı + videoda hareket/kamera hareketi eklenir; Wan için tekrarsız `video_istemi`; `once`/`sonra` puanı, negatif bilgi.
- `uretim/kurgu.py:1140-1150` LLM sonucu da `yontem`, `once`, `sonra`, `negatif` alanlarını döndürüyor.
- `uretim/cevir.py` (yeni, 66 satır) — Qwen3-4B (FLUX.2 klein önbelleğinden) ile TR→EN çeviri; düşünme modu kapalı, açgözlü çözme, `device_map=auto` ile 8 GB'ta kısmen işlemcide.
- `uygulama.py:2056` `/api/prompt-optimize` — `saglayici`: `Kural` (varsayılan) · `Yerel` (GPU kilidiyle çeviri + kural) · LLM adı. Anahtar yoksa veya LLM hata verirse kural sonucuna düşer ve nedenini açıklamaya yazar. Varsayılan motor `wan`.
- `uygulama.py:2117` `/api/prompt-denetle` — elle düzenlenen istemi puanlar.
- `uygulama.py:2242` Atölyede Wan'a `hareket + ilk kare` birleşik, tekrarsız istem; `serbest-uret` varsayılan motoru `wan`.
- `arayuz/index.html:73-152` "?" yardımları, yöntem seçimi (Hızlı kurallar varsayılan, Yerel çeviri), şablon satırı, önce/sonra karşılaştırma kutusu, negatif istem notu, "Şablon olarak kaydet", "Kurgudaki sahne → Bu sahneye uygula".
- `arayuz/app.js:29-34` 6 yeni yardım metni (`pa`, `pa-llm`, `pa-formul`, `pa-puan`, `pa-sablon`, `pa-sahne`); `:2505-2577` puan gösterimi, 600 ms gecikmeli canlı puan, şablonlar (localStorage, en çok 50), sahneye uygulama (`ilk_kare`, `hareket`, `video_istemi` + `kaydet()` + `cizSahneler()`).
- `arayuz/app.css` sonu: `.pa-karsilastir`, `.pa-puan` (iyi/orta/zayıf, koyu tema), `.pa-eksik`, `#serbest-negatif`.
- `tests/test_prompt_atolyesi.py` (yeni, 12 test): puan/eksik, tam istem değişmez, Türkçe algılama, ani kamera cezası, manzara → geniş açı ve 'bardağında' regresyonu, kültür sözlüğü, tekrarsız Wan istemi, uç nokta: kural, anahtarsız/LLM hatasında yedeğe düşme, yerel çeviri (sahte alt süreç, kilit bırakılıyor), denetle.

## 4. Test turları ve ölçümler
Çıktılar: `cikti/gelistirme_testleri/prompt/` (JSON'lar, PNG'ler, `tur2_karsilastirma.jpg`, `tur3_karsilastirma.jpg`).

### Tur 1 — Kural, 6 konu (kahve buharı, kedi, astronot, Efes, arı, yapay zekâ)
Süre < 0.05 sn/istem. İlk sürümde bütün "sonra" puanları 100 çıktı → puan anlamsızdı. Bulunanlar ve düzeltmeler:
Türkçe kalan istem cezası yok (→ -15 + uyarı); "kamera hızla yakınlaşıyor" ve "binlerce küçük nöron ağı" denetimden kaçıyordu (→ Türkçe kalıplar);
Efes kalıntılarına "medium close-up" ekleniyordu (→ manzara algısı + geniş plan); İngilizce istem Türkçe sanılıyordu ('İ' hatası).
Düzeltme sonrası (son test): 30→85, 25→100, 40→85, 35→85, 45→75 (ani kamera uyarısı), 5→75 (ince ağ uyarısı).

### Tur 2 — Yerel çeviri, 5 konu + 9 FLUX görseli (aynı tohum 42, 432×768)
Çeviri: ilk deneme 37 sn (yükleme 12 + üretim 21), uç noktadan **24-27 sn/istem**. Kalite iyi; hatalar: "tramvay"→"train", "Kapadokya" çevrilmedi, "A old".
Görseller (sütun: ham Türkçe · kural · yerel çeviri+kural), görsel başına 83-123 sn (model her seferinde yükleniyor):
- Daktilo: üçü de doğru; kural/yerel pencere ışığı + sığ alan derinliğiyle daha fotoğrafik. FLUX.2 (Qwen3) sade Türkçeyi anlıyor.
- **Simit + Galata:** ham → pizza + cami; kural → pizza + kubbeli yapı; yerel → Galata'ya benzer kule ama simit yine pizza.
- Deniz/ay ışığı: üçü de iyi; yerel çeviri ayı netleştirdi.
Sonuç → yerel nesne sözlüğü (`_PA_KULTUR`) eklendi; geniş plana derin odak; manzara listesi genişletildi.

### Tur 3 — Kural 4 konu + yerel çeviri 2 konu + 3 FLUX görseli
- Deniz feneri "wide shot" → artık 24mm + derin odak (önce sığ alan derinliği ekleniyordu).
- **Simit + Galata (yerel + sözlük): gerçek susamlı simit + konik çatılı taş kule** (tur 2'de pizza + cami). 86 sn.
- Çay sahnesi, ham Türkçe: "Masada" İsrail'deki Masada kayalıkları olarak çizildi, bardak kulplu. Yerel + sözlük: ince belli bardak, tabak, kırmızı çay, simit — doğru
  (Qwen "demli"yi "milk tea" çevirdi; sözlükteki "red tea" bunu düzeltti).
- Bulunan hata: 'bardağında' içindeki 'dağ' çayı manzara sanıyordu → `\b` eklendi, test eklendi.

### Son test
101/101 birim testi geçti (önceki 89 + 12 yeni); `node --check arayuz/app.js` temiz; sunucu yeniden başlatıldı (127.0.0.1:7860, çalışır),
Kural uç noktası 6 konuda yeniden çalıştırıldı (`son_test_Kural.json`); tarayıcıda atölye açılıp optimize edildi: önce 55/100 → sonra 85/100,
eksikler ve negatif notu görünüyor, yatay taşma yok.

| Yol | Süre | Anahtar | Not |
|---|---|---|---|
| Hızlı kurallar | < 0.05 sn | Yok | Türkçe kalır; FLUX.2/Wan kısmen anlar |
| Yerel çeviri + kurallar | 24-27 sn | Yok | Ekran kartı kilidini alır; üretim sürerken 409 |
| LLM (Gemini vb.) | ölçülmedi | Gerekir | Hata/anahtar yoksa kurallara düşer |
| FLUX görseli (atölye) | 83-123 sn | — | Her görselde model yükleniyor |

## 5. Kaynaklar
- FLUX.2 istem rehberi: https://docs.bfl.ai/guides/prompting_guide_flux2
- Wan istem formülü (Alibaba Model Studio): https://help.aliyun.com/en/model-studio/text-to-video-prompt
- LTX-Video istem önerileri: https://github.com/Lightricks/LTX-Video
- Qwen3-4B (FLUX.2 klein metin kodlayıcısı, Apache-2.0): https://huggingface.co/black-forest-labs/FLUX.2-klein-4B
- Wan resmî negatif istem: https://github.com/Wan-Video/Wan2.2/blob/main/wan/configs/shared_config.py

## 6. Riskler ve atlananlar
- Puan bir kontrol listesidir, kaliteyi ölçmez; özne algısı kaba (kalıp dışı bir kelime yeter: "çok güzel" özne sayılır). Kurallar eksikleri doldurduğu için "sonra" puanı çoğunlukla 85-100.
- Kural modunda metin Türkçe kalır; FLUX.2 sade Türkçeyi anlıyor ama özel adları/yerel nesneleri bilmiyor ("Masada" → kayalık). Sözlük yalnız 8 nesne içeriyor.
- Yerel çeviri 4B modelle yapılıyor: ara sıra yanlış ("demli" → "milk", "tramvay" → "train"); model her çağrıda yeniden yükleniyor (~12 sn). Üretim sürerken kullanılamaz (409).
- Büyük/küçük harf duyarsız Türkçe kalıplarda 'ı'/'i' eşleşmesi kaba (ör. "ışı" kalıbı nadiren başka kelimeye uyabilir).
- Negatif istem yalnız bilgi olarak gösteriliyor; düzenlenebilir yapılmadı (gorsel.py/video.py'ye parametre taşımak gerekirdi; FLUX.2 zaten desteklemiyor).
- Şablonlar tarayıcıda (localStorage) saklanıyor; başka tarayıcıya/bilgisayara taşınmaz, site verisi silinirse kaybolur.
- "Sahneye uygula" tarayıcıda yalnız kod incelemesiyle doğrulandı (kurgu boşken uyarı veriyor); dolu kurguyla elle denenmedi.
- Hiçbir LLM sağlayıcısı gerçek çağrıyla denenmedi (ücretsiz katman doğrulanamadı); LLM yolu birim testlerinde sahte yanıtla doğrulandı.
- Atölyede video (Wan) üretimi bu turda yapılmadı; yalnız FLUX görseli üretildi. Wan birleşik istem değişikliği 2. raporun ölçümüne dayanıyor.
