/* Maskot Stüdyo arayüzü: 4 adımlı sihirbaz. */
"use strict";

const BEKLENEN_SURUM = "0.4.11";

const YARDIM = {
  sablon: ["Şablon", "Hazır video kalıbı: sahne sırası, kart türleri ve anlatım tonu. Yapay zekâ bağlıysa kurgu bu kalıba göre yazılır; bağlı değilse kalıbın iskeleti gelir, metinleri sen doldurursun."],
  kanca: ["Kanca puanı", "İzleyici ilk 3 saniyede kalıp kalmayacağına karar verir. Puan; soru, merak kelimesi, somut sayı, izleyiciye hitap ve kısa ilk cümleye bakar. 'Merhaba, bugün…' gibi girişler puan düşürür. Yapay zekâ bağlıysa 3 alternatif açılış önerilir (bu bir yapay zekâ isteği gönderir); değilse hazır kalıplar gösterilir."],
  komut: ["Komutla düzenleme", "Kurguyu yazarak değiştir. Yapay zekâ olmadan şu komutlar çalışır: '3. sahneyi kısalt', '2. sahneyi sil', '4. sahneyi başa / sona taşı', '1. sahneyi 3. sıraya taşı'. 'Daha esprili yap' gibi serbest komutlar için yapay zekâ gerekir. Her değişiklik 'Geri al' ile döner."],
  "marka-kit": ["Marka kiti", "Araçlar › Marka kiti'nde kaydettiğin logo, ana renk, yazı tipi ve giriş/çıkış kartı bu videoya uygulanır. Logo sol üst köşede durur; seçiliyken yazı filigranı gösterilmez."],
  "yedek-saglayici": ["Yedek servis", "Seçili yapay zekâ servisi hata verir ya da yanıt vermezse önce bir kez daha denenir, sonra buradaki servis kullanılır. O da olmazsa hazır şablonla bir iskelet kurulur; metinleri kendin düzenlersin."],
  "ses-motoru": ["Anlatıcı sesi", "Yerel (VoxCPM2): bilgisayarında çalışır, ekran kartı ister, seçtiğin sesi klonlar. Gemini: Google bulutunda çalışır, ekran kartı gerekmez, GEMINI_API_KEY ister; ses klonlamaz, hazır bir Türkçe ses kullanır. Telaffuz kontrolü ikisinde de çalışır."],
  "butce": ["Bütçe sınırı", "Bir videonun tahmini bulut video maliyeti bu tutarı aşarsa üretimden önce onay istenir. Boş bırakırsan sınır yok. Tutarlar tahmindir, gerçek fatura değildir."],
  maskot: ["Maskot nedir?", "Videonu anlatan sevimli karakter. Her sahnede ekranın altında, o sahnenin duygusuna uygun bir pozla görünür."],
  poz: ["Poz nedir?", "Maskotun o sahnedeki hâli: şaşkın, düşünen, kutlayan gibi. Kurgu adımında her sahne için ayrı poz seçersin."],
  kurgu: ["Kurgu nedir?", "Videonun planı. Her sahnede anlatıcının cümlesini, kartı, pozu ve görsel/hareket kararını seslendirmeden önce kontrol edersin."],
  konu: ["Konu", "Videonun adı ve kurgu konusu."],
  metin: ["Anlatım metni", "Anlatıcının okuyacağı ve altyazıya yansıyacak onaylı metin. Yaklaşık 2,3 kelime bir saniye sürer."],
  hareket: ["Çekim hareketi (LTX / FramePack / Wan)", "Video motorları doğrudan bu alandaki eylemi canlandırır. Yalnız 'yavaşça yaklaşsın' yerine sahnede gerçekten ne olacağını yaz: ör. 'toz tanecikleri havalanır', 'gölge soldan sağa kayar', 'su damlası sıçrar'."],
  kart: ["Bilgi kartı", "Ekranın üst kısmında çıkan hareketli kart. *yıldız* içindeki kelimeler kırmızı vurgulanır."],
  canli: ["Canlı önizleme", "Seçili sahnenin yerleşim önizlemesi. Ses ve altyazı senkronu 3. adımdaki provada test edilir."],
  taslak: ["Bütün sahneler", "Bütün sahnelerden birer kareyi tek resimde gösterir."],
  anlatici: ["Anlatıcı sesi", "Videoyu okuyacak ses. ▶ ile dinle, beğendiğine tıkla."],
  "ses-tarif": ["Kendi anlatıcın", "Yaş, cinsiyet ve ton tarif et; 10 sn örnek üretilir."],
  muzik: ["Fon müziği", "Anlatımın arkasında kısık sesle çalan sözsüz müzik."],
  "muzik-kendi": ["Kendi müziğin", "Türkçe ya da İngilizce tarifle müzik ürettirebilir ya da dosya yükleyebilirsin (ör. sakin akustik gitar, sıcak)."],
  seviye: ["Müzik seviyesi", "0 yaparsan final videoda fon müziği hiç çalmaz; yalnız anlatım kalır."],
  tema: ["Renk teması", "Videonun arka planı ve kart renkleri."],
  altyazi: ["Altyazı", "Konuşulan kelimeler 3'erli gruplarla vurgulanır."],
  "maskot-yer": ["Maskot yeri", "Ortada büyük, sağda ya da solda küçük. Maskot + video türünde maskot her seçimde telefon uygulamasının düğmelerine ve alttaki açıklama yazısına değmeyecek yükseklikte durur; konuşurken kelimelerle birlikte hafifçe zıplar."],
  "anahtar-al": ["Ücretsiz yapay zekâ anahtarı", "Anahtar olmadan da kurgu hazırlanır: bilgisayarında Ollama çalışıyorsa o kullanılır, yoksa hazır şablonla bir iskelet kurulur. Daha akıcı metin için Google AI Studio'dan ücretsiz bir Gemini anahtarı al (Google hesabıyla giriş → 'Create API key'), sonra üstteki Ayarlar › API Anahtarları'na yapıştır.", "https://aistudio.google.com/apikey"],
  telaffuz: ["Telaffuz kontrolü", "Açıksa her sahne okunduktan sonra konuşma tanıma ile dinlenip kontrol edilir; yanlış okunan sahne yeniden seslendirilir, şüpheli sözcükler bildirilir. Kontrol, ekran kartı sıradaki sahneyi okurken işlemcide yapılır, bu yüzden üretimi pek yavaşlatmaz."],
  "wan-turbo": ["Turbo nedir?", "Turbo, Wan 2.2'nin hızlandırılmış sürümüyle (FastWan, Apache-2.0, ticari kullanım serbest) her sahneyi 12-16 yerine 3 adımda çizer. Dengeli (720p) modda sahne başına süre ≈3,5 kat, Hızlı (480p) modda ≈1,5 kat kısalır (ilk kare çizimi ve videonun kod çözme süresi değişmez). Bedeli: renkler ve ışık biraz daha sert/kontrastlı olur, nesne ilk karedeki hâlinden biraz farklı görünebilir ve 'kamera sabit' gibi talimatlara daha az uyar. Taslak ve hızlı deneme için idealdir; son sürümü Turbo kapalıyken üret. Kutuyu değiştirince sahneler yeniden üretilir."],
  "video-motor": ["Hangi motoru seçmeliyim?", "Emin değilsen Wan 2.2'yi seç: lisansı ticari kullanıma serbest (Apache-2.0) ve kalitesi yüksek. Her sahne önce tek bir resim (ilk kare) olarak çizilir, sonra motor bu resmi birkaç saniyelik harekete çevirir. Süre ekran kartına bağlıdır; 8 GB kartta sahne başına birkaç dakika sürer (Hızlı ~3 dk, Dengeli ~8 dk). Hızlı mod taslak içindir; son sürümü Dengeli ile üret. ⚠ işaretli motorların lisansı ticari kullanımda kısıtlıdır. Ekran kartı belleği yetmezse uygulama otomatik olarak daha hafif ayarla tekrar dener."],
  blender: ["Blender 3B Stüdyo", "Robot kediyi ya da kendi maskotunu ücretsiz Blender programıyla 3B sahnede çizer. Önce bir hazır sahne seç, 'Hızlı 3B Kare Önizle' ile birkaç saniyede bak; beğenmezsen Türkçe yaz (ör. 'ışığı ısıt, zıplasın') ve tekrar önizle. Beğenince klibi üret ya da 'Sahnelere uygula' ile videoda kullan. Konuşma hareketinde robot kedinin ağzı anlatımın sesine göre açılıp kapanır."],
  "blender-hazir": ["Hazır sahneler", "Tek tıkla ışık, arka plan, dekor ve kamerayı birlikte ayarlar. 'Video üstü' seçeneği arka planı şeffaf yapar: karakter başka bir videonun ya da temanın üstünde durur."],
  "blender-bicim": ["Şeffaf klip biçimi", "Arka plan şeffafken klip iki biçimde kaydedilebilir. WebM küçüktür, tarayıcıda ve bu uygulamada çalışır. MOV (ProRes 4444) büyüktür ama Premiere, DaVinci Resolve ve CapCut masaüstünde şeffaf katman olarak sorunsuz açılır."],
  pa: ["Prompt Atölyesi", "Bir fikri tek görsele ya da kısa videoya çevirir. 1) Türkçe yaz, 2) 'Promptu optimize et'e bas, 3) puana ve eksiklere bak, istersen düzenle, 4) Üret. Beğendiğin istemi şablon olarak saklayabilir ya da kurgudaki bir sahneye tek tıkla aktarabilirsin."],
  "pa-llm": ["İyileştirme yöntemi", "Hızlı kurallar: anahtar ve internet gerekmez; eksik kamera, ışık, lens ve hareketi motorun tarifine göre İngilizce ekler, senin sözlerine dokunmaz. Yerel çeviri: FLUX ile zaten bilgisayarına inen Qwen3 modeli Türkçeni ücretsiz İngilizceye çevirir (~40 sn, ekran kartı boşken). Gemini, Claude gibi yapay zekâlar en akıcı sonucu verir ama anahtar ister; anahtar yoksa ya da hata verirse otomatik olarak hızlı kurallara geçilir."],
  "pa-formul": ["İyi istem nasıl yazılır?", "Önce ne göründüğünü yaz (özne), sonra nerede olduğunu (mekân), ne olduğunu (hareket), kamerayı (yakın plan, geniş plan, yavaşça yaklaşan kamera) ve ışığı (altın saat, neon, pencere ışığı). Örnek: 'Sisli gölde ahşap bir kayık, su hafifçe dalgalanıyor, gün doğumu ışığı, geniş plan.' FLUX ilk kelimelere daha çok önem verir: en önemli şeyi başa yaz."],
  "pa-puan": ["İstem puanı", "0-100 arası bir kontrol listesi puanıdır: özne, hareket (videoda), kamera, ışık ve görünüm var mı, uzunluk uygun mu, bozulma yapan kalıplar (ani kamera, gündüzden geceye geçiş gibi) var mı. Yüksek puan iyi sonucu garanti etmez ama eksik parçaları hatırlatır. İstemi düzenledikçe puan yenilenir."],
  "pa-sablon": ["Şablonlar", "Beğendiğin istemleri ad vererek bu tarayıcıda saklar. Sonra listeden seçip 'Şablonu aç' ile Türkçe fikri ve hazır istemleri geri getirirsin."],
  "pa-sahne": ["Sahneye uygula", "Hazırladığın ilk kare ve hareket istemini kurgudaki (2. adım) seçtiğin sahneye kopyalar. Önce bir kurgu oluşturmuş olman gerekir."],
  uret: ["Üretim", "Her şey bilgisayarında hazırlanır. Tamamlanan klipler bitmeden izlenebilir, hata olursa yalnız başarısız sahne tekrar denenir."],
};
const KELIME_SN = 2.3;
const SAKLAMA = "maskot-studyo-taslak";

const D = {
  mod: "maskot",
  arac: "serbest",
  varsayilanMotor: "wan",
  hedefSure: 45,
  bilgi: null,
  adim: 1,
  maskot: "maskot",
  konu: "",
  sahneler: [],
  secili: 0,
  ses: null,
  muzik: { tur: "hazir", ad: null },
  muzikSeviye: 0.10,
  tema: "krem",
  enBoy: "9:16",
  altyaziStil: "kutu",
  markaYazi: "",
  fps: 30,
  ducking: true,
  ciktiKok: "",
  projeKlasorAdi: "",
  llmSaglayici: "Gemini",
  llmModel: "",
  altyaziKonum: "orta",
  altyaziBoyut: 52,
  maskotKonum: "orta",
  telaffuz: true,
  isId: null,
  sonProjeKlasor: null,
  islemTuru: "yeni",
  hizModu: "dengeli",
  wanTurbo: null, // null: kullanıcı seçmedi → varsayılan (turboVarsayilan)
  sonPlan: null,
  blenderAyar: {
    karakter_turu: "maskot_sahne",
    poz: "anlatiyor",
    hareket: "konusma",
    kamera: "yavas_gecis",
    isik_modu: "studyo",
    arka_plan: "studyo_koyu",
    dekor: "podyum",
    isik_siddet: 1.0,
    kamera_lens: 54,
    kamera_hiz: 1.0,
    govde_renk: "#F7FAFA",
    vurgu_renk: "#249E94",
    atki_renk: "#D9A838",
    goz_renk: "#1FD6CC",
    ana_isik_renk: "",
    kenar_isik_renk: "",
  },
};
// LTX-Video, FramePack ve LongCat yalnız Detaylı modda listelenir (seçili olan her zaman görünür)
const DETAYLI_MOTORLAR = new Set(["ltx", "framepack", "longcat"]);
const detaySinif = (k, secili) => (DETAYLI_MOTORLAR.has(k) && k !== secili ? ' class="detay"' : "");
const MOD_ADLARI = { maskot: "Maskotlu anlatım", video: "Video motoru", karma: "Maskot + video motoru" };

const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => [...k.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const kelimeSay = (m) => (String(m || "").trim().match(/\S+/g) || []).length;
const sahneSn = (s) => (s.olculenSure ? Number(s.olculenSure) : kelimeSay(s.metin) / KELIME_SN + 0.35);
const taslakSn = (sahneler) => sahneler.reduce((t, s) => t + (kelimeSay(s.metin) / KELIME_SN + 0.35), 0) + 0.8;
const sureYaz = (sn) => {
  const y = Math.round(sn);
  return y < 60 ? `${y} sn` : `${Math.floor(y / 60)} dk ${y % 60} sn`;
};

async function api(yol, govde, yontem) {
  const secenek = govde instanceof FormData ? { method: yontem || "POST", body: govde }
    : govde !== undefined ? { method: yontem || "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) }
    : (yontem ? { method: yontem } : {});
  let c;
  try {
    c = await fetch(yol, secenek);
  } catch {
    const err = new Error("Sunucu bağlantısı yok. Maskot Studio.exe ile stüdyoyu başlat (http://127.0.0.1:7860) ve sayfayı yenile.");
    err.agHatasi = true;
    throw err;
  }
  const tur = c.headers.get("content-type") || "";
  const veri = tur.includes("json") ? await c.json() : await c.text();
  if (!c.ok) {
    let mesaj = `Sunucu hatası (${c.status})`;
    if (typeof veri === "string" && veri.trim()) {
      mesaj = veri.trim().slice(0, 240);
    } else if (veri && typeof veri.detail === "string") {
      mesaj = veri.detail;
    } else if (veri && Array.isArray(veri.detail)) {
      mesaj = veri.detail
        .map((x) => {
          const alan = Array.isArray(x?.loc) ? x.loc[x.loc.length - 1] : "";
          return alan ? `${alan}: ${x.msg || "geçersiz değer"}` : (x?.msg || JSON.stringify(x));
        })
        .join(" · ");
    } else if (veri && veri.detail && typeof veri.detail === "object") {
      mesaj = JSON.stringify(veri.detail);
    }
    const err = new Error(mesaj);
    err.status = c.status;
    err.veri = veri;
    throw err;
  }
  return veri;
}
let planSira = 0;
function planGecersizKil() { D.sonPlan = null; planSira++; }

let bildirimSayac;
function bildir(m, hata = false) {
  const b = $("#bildirim");
  b.textContent = m; b.classList.toggle("hata", hata); b.hidden = false;
  clearTimeout(bildirimSayac); bildirimSayac = setTimeout(() => (b.hidden = true), hata ? 7000 : 3500);
}
function kaydet() {
  planGecersizKil();
  const { bilgi, isId, sonPlan, ...taslak } = D;
  try { localStorage.setItem(SAKLAMA, JSON.stringify(taslak)); } catch { /* yok say */ }
}
function yukle() {
  try { return JSON.parse(localStorage.getItem(SAKLAMA) || "null"); } catch { return null; }
}

/** Geçici ağ hatalarını üretim hatası saymaz; bağlantı gelince yeniden bağlanır. */
async function isBekle(id, ilerle, agCb) {
  let hataSay = 0;
  for (;;) {
    let is;
    try {
      is = await api(`/api/is/${id}`);
    } catch (err) {
      if (err.status === 404) throw err;
      hataSay++;
      if (agCb) agCb(`Geçici bağlantı kesintisi (deneme ${hataSay}) — üretim arka planda sürüyor, yeniden bağlanılıyor…`);
      await new Promise((r) => setTimeout(r, Math.min(8000, 1500 * hataSay)));
      continue;
    }
    if (hataSay && agCb) agCb("");
    hataSay = 0;
    if (ilerle) ilerle(is);
    if (is.durum !== "calisiyor") return is;
    await new Promise((r) => setTimeout(r, 1500));
  }
}

const maskotBilgi = () => D.bilgi.maskotlar.find((m) => m.klasor === D.maskot) || D.bilgi.maskotlar[0];
const pozBilgi = (ad) => maskotBilgi().pozlar.find((p) => p.ad === ad) || maskotBilgi().pozlar[0];
const kartBilgi = (tur) => D.bilgi.kartlar.find((k) => k.tur === tur) || D.bilgi.kartlar[0];
const etkinMotor = (s) => (s.motorOzel ? s.motor : (s.motor || D.varsayilanMotor || "wan"));
const yeniSahne = () => ({
  motor: D.varsayilanMotor || "wan",
  motorOzel: false,
  metin: "",
  poz: pozBilgi("anlatiyor").ad,
  kart: { tur: "baslik", yazi: "" },
  ilk_kare: "",
  hareket: "",
  video_istemi: "",
  blender_poz: "anlatiyor",
  blender_hareket: "konusma",
  blender_kamera: "yavas_gecis",
  koru: false,
});

// ── adımlar ──────────────────────────────────────────────────────────────────────────────────────
function adimaGit(n) {
  if (D.adim === 3 && n !== 3) provaTemizle();
  D.adim = n;
  $("#adimlar").closest(".ust-ic").hidden = n === 0 || n === 5;
  if (n === 0) { $("#hizli-konu").value = D.konu || ""; $("#hizli-sure").value = D.hedefSure; modCiz(); }
  if (n === 5) aracCiz();
  if (n === 0) $("#menu-olustur").setAttribute("aria-current", "page"); else $("#menu-olustur").removeAttribute("aria-current");
  $$(".bolum").forEach((b) => (b.hidden = +b.dataset.bolum !== n));
  $$(".adim").forEach((a) => {
    a.classList.toggle("etkin", +a.dataset.adim === n);
    a.classList.toggle("tamam", +a.dataset.adim < n);
    if (+a.dataset.adim === n) a.setAttribute("aria-current", "step"); else a.removeAttribute("aria-current");
  });
  if (n === 1) { cizMotorlar(); modCiz(); }
  if (n === 2) { cizSahneler(); kareGuncelle(); }
  if (n === 3) { cizSesler(); cizMuzikler(); cizTemalar(); cizProvaSecici(); document.dispatchEvent(new Event("gorunum-acildi")); }
  if (n === 4) konuUyarisiCiz();
  window.scrollTo({ top: 0, behavior: "smooth" });
  kaydet();
  if (n === 4) return cizOzet();
}

// ── 1 · üretim türü ve maskot ────────────────────────────────────────────────────────────────────
function cizMotorlar() {
  const durumlar = D.bilgi?.motor_durumlari || {};
  const don = D.bilgi?.donanim;
  const donEl = $("#donanim-ozet");
  if (donEl && don) {
    donEl.textContent = `Algılanan donanım: ${don.gpu_ad} (${don.vram_gb} GB ekran kartı belleği, ${don.ram_gb} GB RAM) · Otomatik profil: ${don.etiket}${don.wan ? ` · Wan: ${({group:"blok aktarımı",model:"model aktarımı",gpu:"tam GPU"})[don.wan.offload]}` : ""}`;
  }
  const kap = $("#motor-durum-liste");
  if (!kap) return;
  const yerel = ["wan", "ltx", "framepack", "blender"].filter((k) => durumlar[k]);
  const bulut = Object.keys(durumlar).filter((k) => durumlar[k]?.bulut);
  const kartHtml = (k) => {
    const m = durumlar[k];
    const rozetSinif = m.uretime_hazir ? (m.bulut ? "bulut" : "hazir") : (m.kurulu && !m.bulut ? "uyari" : "eksik");
    const asamaEtiketler = m.bulut
      ? `Bulut API · Tahmini ~$${Number(m.maliyet_sn_usd || 0).toFixed(2)}/sn · Yerel GPU kullanmaz`
      : [
          m.dosyalar_indirildi ? "✓ Dosyalar indirildi" : "○ Dosyalar eksik",
          m.ortam_hazir ? "✓ Ortam hazır" : "○ Ortam eksik",
          m.cihazda_dogrulandi ? "✓ Bu cihazda üretim doğrulandı" : "○ Bu cihazda doğrulanmadı",
        ].join(" · ");
    return `<button type="button" class="motor-kart${DETAYLI_MOTORLAR.has(k) && D.varsayilanMotor !== k ? " detay" : ""}" data-varsayilan-motor="${k}" aria-pressed="${D.varsayilanMotor === k}">
      <div class="motor-bas"><strong>${esc(m.ad)}</strong><span class="durum-rozet ${rozetSinif}">${esc(m.durum_etiket)}</span></div>
      <small>${esc(m.aciklama)}</small>
      ${m.ozet ? `<small class="motor-ozet">${esc(m.ozet)}</small>` : ""}
      ${m.lisans ? `<small class="motor-lisans${m.ticari_serbest === false ? " kisitli" : ""}">${m.ticari_serbest === false ? "⚠ " : ""}Lisans: ${esc(m.lisans)}${m.lisans_uyari ? ` — ${esc(m.lisans_uyari)}` : ""}</small>` : ""}
      <small class="motor-asama">${esc(asamaEtiketler)}</small>
      ${m.gereksinimler ? `<small class="motor-gereksinim">${esc(m.gereksinimler)}</small>` : ""}
      ${m.eksikler?.length ? `<small class="motor-eksik">Eksik: ${esc(m.eksikler.join(", "))}</small>` : ""}
    </button>`;
  };
  const turboAlan = $("#wan-turbo-alan");
  const wan = durumlar.wan || {};
  turboAlan.hidden = !wan.turbo_hazir; // FastWan ağırlığı yoksa seçenek görünmez, üretim normal Wan'la yapılır
  $("#wan-turbo").checked = turboAcik();
  $("#wan-turbo-yazi").textContent = `Turbo (≈${String(wan.turbo_kat || 3.5).replace(".", ",")} kat hızlı)`;
  kap.innerHTML =
    `<div class="motor-bolum-bas">Yerel Motorlar (Ücretsiz · Bilgisayarında çalışır)</div>` +
    yerel.map(kartHtml).join("") +
    (bulut.length ? `<div class="motor-bolum-bas">Bulut Video API Motorları (Seedance 1.5/2, Kling, Veo 3.1, Hailuo)</div>` + bulut.map(kartHtml).join("") : "");
}

const seffafPoz = (klasor, poz) => "/api/maskot-katmani/" + klasor.split("/").map(encodeURIComponent).join("/") + "/" + encodeURIComponent(poz);
function pozCanliCiz(ad) {
  const maskot = maskotBilgi(), poz = maskot?.pozlar.find(p => p.ad === ad) || maskot?.pozlar[0];
  if (!poz) return;
  $("#poz-canli-resim").src = seffafPoz(maskot.klasor, poz.ad);
  $("#poz-canli-ad").textContent = `${maskot.ad} · ${poz.etiket}`;
  $$("#poz-seridi button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.canliPoz === poz.ad)));
}
$("#poz-seridi").addEventListener("click", e => {
  const b = e.target.closest("[data-canli-poz]");
  if (b) pozCanliCiz(b.dataset.canliPoz);
});
function cizMaskotlar() {
  const kutuphane = D.bilgi.maskot_kutuphanesi || [];
  $("#maskotlar").innerHTML = D.bilgi.maskotlar.map((m) =>
    `<button class="maskot-kart" data-maskot="${esc(m.klasor)}" aria-pressed="${m.klasor === D.maskot}">
       <img src="${esc(m.pozlar.length ? seffafPoz(m.klasor, m.pozlar[0].ad) : m.resim)}" alt="">${esc(m.ad)}<small>${m.pozlar.length} poz hazır</small></button>`).join("");
  $("#poz-seridi").innerHTML = (maskotBilgi()?.pozlar || []).map((p) =>
    `<button type="button" class="dugme poz-ornek" data-canli-poz="${esc(p.ad)}" aria-pressed="false"><img src="${esc(seffafPoz(maskotBilgi().klasor, p.ad))}" alt="" loading="lazy"><span>${esc(p.etiket)}</span></button>`).join("");
  pozCanliCiz(D.sahneler[D.secili]?.poz);
  const eksikler = kutuphane.filter((m) => m.hazir < m.toplam);
  $("#eksik-maskotlar").hidden = !eksikler.length;
  $("#eksik-maskot-liste").innerHTML = eksikler.map((m) =>
    `<div class="kutu eksik-maskot-kart"><img src="${esc(m.resim)}" alt="" loading="lazy">
       <strong>${esc(m.ad)}</strong><span class="not">${m.hazir} / ${m.toplam} poz hazır</span>
       <button type="button" class="dugme" data-maskot-tamamla="${esc(m.klasor)}">Eksik pozları tamamla</button></div>`).join("");
}

function modCiz() {
  if (!["maskot", "video", "karma"].includes(D.mod)) D.mod = "maskot";
  const videoMod = D.mod !== "maskot";
  $$("#uretim-turleri [data-mod]").forEach((d) => d.setAttribute("aria-pressed", String((d.dataset.mod === "video") === videoMod)));
  $$("[data-hizli-mod]").forEach((d) => d.setAttribute("aria-pressed", String(d.dataset.hizliMod === D.mod)));
  $("#maskot-gorunsun").checked = D.mod === "karma";
  $("#maskot-secim-bolumu").hidden = D.mod === "video" && D.varsayilanMotor !== "blender";
  $("#motor-secim-kutu").hidden = !videoMod;
  cizMotorlar();
}

// "karma" ayrı bir tür değil: Video modunda "Maskot görünsün" anahtarı (API'ye yine mod: "karma" gider)
function modSec(mod) {
  D.mod = mod;
  D.sahneler.forEach((s) => { if (!s.motorOzel && !s.klip) s.motor = D.varsayilanMotor; });
  modCiz(); kaydet();
}
$("#uretim-turleri").addEventListener("click", (e) => {
  const secim = e.target.closest("[data-mod]");
  if (secim) modSec(secim.dataset.mod === "video" ? ($("#maskot-gorunsun").checked ? "karma" : "video") : "maskot");
});
$("#maskot-gorunsun").addEventListener("change", (e) => modSec(e.target.checked ? "karma" : "video"));

const TURBO_VARSAYILAN = false;
function turboAcik() {
  if (!D.bilgi?.motor_durumlari?.wan?.turbo_hazir) return false;
  return D.wanTurbo === null || D.wanTurbo === undefined ? TURBO_VARSAYILAN : !!D.wanTurbo;
}
$("#wan-turbo").addEventListener("change", (e) => { D.wanTurbo = e.target.checked; kaydet(); cizOzet(); });

$("#motor-durum-liste").addEventListener("click", (e) => {
  const k = e.target.closest("[data-varsayilan-motor]");
  if (!k) return;
  D.varsayilanMotor = k.dataset.varsayilanMotor;
  D.sahneler.forEach((s) => { if (!s.motorOzel && !s.klip) s.motor = D.varsayilanMotor; });
  modCiz(); kaydet();
});

function maskotSec(klasor) {
  D.maskot = klasor;
  const pozlar = maskotBilgi().pozlar.map((p) => p.ad);
  D.sahneler.forEach((s) => { if (!pozlar.includes(s.poz)) s.poz = pozBilgi("anlatiyor").ad; });
  if (klasor !== "maskot" && D.blenderAyar) D.blenderAyar.karakter_turu = "maskot_sahne";
  cizMaskotlar();
  if (typeof window._blenderFormYenile === "function") window._blenderFormYenile();
  kaydet();
}
$("#maskotlar").addEventListener("click", (e) => {
  const k = e.target.closest("[data-maskot]");
  if (k) maskotSec(k.dataset.maskot);
});

let maskotIsi;
async function maskotIsiniYurut(govde, mevcutIsId) {
  if (maskotIsi) return;
  const durum = $("#maskot-uretim-durum"), iptal = $("#maskot-iptal");
  const dugmeler = [$("#maskot-uret"), ...$$("[data-maskot-tamamla]")];
  dugmeler.forEach((d) => (d.disabled = true));
  maskotIsi = true;
  durum.hidden = false; durum.textContent = "Maskot üretimi başlatılıyor…";
  try {
    const id = mevcutIsId || (await api("/api/maskot-uret", govde)).id;
    try { localStorage.setItem(SAKLAMA + "-maskot-is", id); } catch { /* yok say */ }
    maskotIsi = id; iptal.disabled = false; iptal.hidden = false;
    const is = await isBekle(id, (k) => {
      const son = k.log.findLast((l) => /^(Maskot|Poz|Çizim)|^\s*\d+%\|/.test(l));
      if (!son || iptal.disabled) return;
      const yuzde = son.match(/^\s*(\d+)%\|/);
      durum.textContent = yuzde ? `Bir poz çiziliyor · %${yuzde[1]}` : son;
    });
    if (is.durum === "bitti") {
      D.bilgi.maskotlar = is.sonuc.maskotlar;
      D.bilgi.maskot_kutuphanesi = is.sonuc.kutuphane;
      maskotSec(is.sonuc.klasor);
      durum.textContent = "Maskot hazır ve seçili. Kurguya geçebilirsin.";
    } else {
      const yeni = await api("/api/bilgi");
      D.bilgi.maskotlar = yeni.maskotlar;
      D.bilgi.maskot_kutuphanesi = yeni.maskot_kutuphanesi;
      cizMaskotlar();
      durum.textContent = is.durum === "iptal" ? "Üretim durdu. Tamamlanan pozlar kütüphanede saklandı."
        : (is.hata || "Maskot üretilemedi.");
    }
  } catch (err) {
    durum.textContent = err.message;
  } finally {
    maskotIsi = null; iptal.hidden = true;
    try { localStorage.removeItem(SAKLAMA + "-maskot-is"); } catch { /* yok say */ }
    dugmeler.forEach((d) => (d.disabled = false));
  }
}
$("#maskot-uret").addEventListener("click", () => {
  const ad = $("#maskot-ad").value.trim(), tarif = $("#maskot-tarif").value.trim();
  if (!ad || !tarif) {
    bildir("Maskot adı ve görünüm tarifi yaz.", true); $(ad ? "#maskot-tarif" : "#maskot-ad").focus(); return;
  }
  maskotIsiniYurut({ ad, tarif });
});
$("#maskot-tarif-ornekleri").addEventListener("click", (e) => {
  const d = e.target.closest("[data-ornek-tarif]");
  if (!d) return;
  const tarif = $("#maskot-tarif");
  if (tarif.value.trim() && tarif.value !== d.dataset.ornekTarif && !window.confirm("Mevcut tarif örnek tarifle değişsin mi?")) return;
  if (!$("#maskot-ad").value.trim()) $("#maskot-ad").value = d.dataset.ornekAd;
  tarif.value = d.dataset.ornekTarif; tarif.focus();
});
$("#eksik-maskot-liste").addEventListener("click", (e) => {
  const d = e.target.closest("[data-maskot-tamamla]");
  if (d) maskotIsiniYurut({ mevcut: d.dataset.maskotTamamla });
});
$("#maskot-iptal").addEventListener("click", async (e) => {
  if (typeof maskotIsi !== "string") return;
  e.target.disabled = true;
  try {
    await api(`/api/maskot-uret/${maskotIsi}/iptal`, {});
    $("#maskot-uretim-durum").textContent = "Maskot üretimi durduruluyor…";
  } catch (err) { e.target.disabled = false; bildir(err.message, true); }
});

// ── 2 · kurgu ────────────────────────────────────────────────────────────────────────────────────
function sahneUyarilari(s, i) {
  const u = [];
  const n = kelimeSay(s.metin);
  if (!n) u.push("Anlatıcının bu sahnede söyleyeceği metni yaz.");
  if (n > 28) u.push(`Bu sahne uzun (~${Math.round(sahneSn(s))} sn). İkiye bölmek izleyiciyi daha iyi tutar.`);
  if (/\d/.test(s.metin)) u.push("Metinde rakam var. Yazıyla yaz (ör. 8 → sekiz); anlatıcı daha doğal okur.");
  if (D.mod !== "video") {
    const kartObj = s.kart || { tur: "baslik" };
    const kb = kartBilgi(kartObj.tur || "baslik");
    const uzun = kb.alanlar.some((a) => !a.liste && a.anahtar !== "istem" && String(kartObj[a.anahtar] || "").length > (kartObj.tur === "alinti" ? 90 : 34));
    if (uzun) u.push("Kart yazısı uzun, ekrana sığmayabilir.");
  }
  if (D.mod !== "maskot" && !s.klip && etkinMotor(s) !== "blender") {
    const ik = (s.ilk_kare || "").trim(), hr = (s.hareket || "").trim();
    if (hr && /^(slow(?:ly)?\s+)?(cinematic\s+)?(camera\s+)?(zoom(?:s|ing)?\s+(in|out)|pan(?:s|ning)?|push(?:es|ing)?\s+in)[\s.,!]*$/i.test(hr))
      u.push("Çekim hareketi yalnız kamera yakınlaşması içeriyor; sahnede gerçekleşen somut bir fiziksel olay ekle.");
    if (hr && /\b(rapidly|quickly|sharply|whip\s+pan|fast\s+zoom)\b/i.test(hr))
      u.push("Hızlı/ani kamera hareketi ('rapidly', 'quickly', 'sharply') klipte bulanıklık yapabilir; yumuşak hız kullan.");
    if (/\b(thousands\s+of\s+tiny|neural\s+network|interconnected\s+nodes|data\s+points|wireframe)\b/i.test(`${ik} ${hr}`))
      u.push("Binlerce minik piksel veya ince ağ şeması düşük çözünürlükte titreme yapar; büyük, net nesne seç.");
    if (hr && /\b(day\s+to\s+dusk|day\s+to\s+night|morph\s+into|transform\s+into|converge\s+to\s+form|time[- ]?lapse)\b/i.test(hr))
      u.push("Gündüz→gece atlaması veya şekil değişimi 2-4 sn klipte kırılır; ilk karenin doğal devamını yaz.");
    if (hr && kelimeSay(hr) > 38)
      u.push("Çekim hareketi çok uzun; 1 ana fiziksel eylem ve 1 yumuşak kamera hareketiyle 1-2 cümlede tut.");
  }
  if (i === D.sahneler.length - 1 && D.sahneler.length > 1 && n && !s.metin.includes("?"))
    u.push("İpucu: son sahneyi bir soruyla bitirmek yorum getirir.");
  return u;
}
function kartOzet(k) {
  if (!k || !k.tur) return "Video sahnesi";
  const kb = kartBilgi(k.tur);
  const ilk = kb.alanlar.map((a) => (a.liste ? (k[a.anahtar] || []).join(", ") : k[a.anahtar])).find((v) => v);
  return `${kb.ad}${ilk ? ": " + String(ilk).replace(/\*/g, "") : ""}`;
}
function sahneKaynakEtiket(s) {
  if (D.mod === "maskot") return "Maskot";
  if (s.klip) return "MP4";
  const m = etkinMotor(s);
  const bilgi = D.bilgi?.motor_durumlari?.[m];
  if (bilgi?.ad) return bilgi.ad;
  return m === "blender" ? "Blender 3B" : m === "ltx" ? "LTX-Video 2B" : m === "framepack" ? "FramePack" : "Wan 2.2";
}

function cizSahneler() {
  const ol = $("#sahneler");
  ol.innerHTML = D.sahneler.map((s, i) => {
    const sec = i === D.secili, uyari = sahneUyarilari(s, i);
    const kaynak = sahneKaynakEtiket(s);
    const sureBilgi = s.olculenSure ? `ölçülen ${Number(s.olculenSure).toFixed(1)} sn` : `tahmini ~${Math.round(sahneSn(s))} sn`;
    return `<li class="sahne${sec ? " secili" : ""}" data-i="${i}">
      <div class="sahne-ozet" data-sec="${i}">
        <button type="button" class="sahne-no" aria-label="${i + 1}. sahneyi düzenle" aria-expanded="${sec}">${i + 1}</button>
        ${D.mod === "video" ? "" : `<img src="${esc(pozBilgi(s.poz).resim)}" alt="">`}
        <span class="sahne-metin">${esc(s.metin) || "<em>Metin yok</em>"}
          <small>${D.mod === "maskot" ? esc(kartOzet(s.kart)) : `[${esc(kaynak)}] ${D.mod === "karma" ? esc(kartOzet(s.kart)) : ""}`} · ${sureBilgi}${s.koru ? " · 🔒" : ""}${s.onayli_ses ? " · ✓ Ses onaylı" : ""}${uyari.length ? " · ⚠ " + uyari.length : ""}</small>
        </span>
        <span class="sahne-isler">
          <button class="ikon" data-is="yenile-ai" title="Bu sahneyi yapay zekâ ile yenile" aria-label="${i + 1}. sahneyi yapay zekâ ile yenile">✨</button>
          <button class="ikon" data-is="yukari" title="Yukarı taşı" aria-label="${i + 1}. sahneyi yukarı taşı" ${i ? "" : "disabled"}>↑</button>
          <button class="ikon" data-is="asagi" title="Aşağı taşı" aria-label="${i + 1}. sahneyi aşağı taşı" ${i < D.sahneler.length - 1 ? "" : "disabled"}>↓</button>
          <button class="ikon" data-is="kopyala" title="Çoğalt" aria-label="${i + 1}. sahneyi çoğalt">⧉</button>
          <button class="ikon sil" data-is="sil" title="Sil" aria-label="${i + 1}. sahneyi sil">✕</button>
        </span>
      </div>
      ${sec ? sahneGovde(s, i, uyari) : ""}
    </li>`;
  }).join("");
  ozetGuncelle();
}

function sahneGovde(s, i, uyari) {
  const kb = kartBilgi(s.kart?.tur || "baslik");
  const m = etkinMotor(s);
  const bSec = D.bilgi.blender_secenekleri || { pozlar: [], hareketler: [], kameralar: [] };
  const alanlar = kb.alanlar.map((a) => {
    const id = `k-${i}-${a.anahtar}`;
    if (a.liste) return `<label class="alan genis"><span class="etiket">${esc(a.etiket)}</span>
      <textarea id="${id}" data-alan="${a.anahtar}" data-liste="1" rows="4" placeholder="${esc(a.ornek)}">${esc((s.kart[a.anahtar] || []).join("\n"))}</textarea></label>`;
    const yukle = s.kart.tur === "gorsel" && a.anahtar === "istem"
      ? `<label class="yazi-dugme kucuk detay">ya da resim yükle<input type="file" accept="image/*" data-resim hidden></label>` : "";
    return `<label class="alan${a.anahtar === "istem" ? " genis" : ""}"><span class="etiket">${esc(a.etiket)} ${yukle}</span>
      <input type="text" id="${id}" data-alan="${a.anahtar}" maxlength="200" placeholder="${esc(a.ornek)}" value="${esc(s.kart[a.anahtar] || "")}"></label>`;
  }).join("");

  const gm = D.bilgi?.gorsel_motor_durumlari || {};
  const ikMotor = s.ilk_kare_motor || "flux";
  const ikSecenekler = [
    ["flux", `FLUX.2 klein 4B${gm.flux?.cihazda_dogrulandi ? " (doğrulandı)" : ""}`],
    ["longcat", `LongCat-Image-Dev${gm.longcat?.cihazda_dogrulandi ? " (doğrulandı)" : ""}`],
    ["yukle", "Kendi görselini yükle (PNG/JPG)"],
  ];
  const onayliKareHtml = s.ilk_kare_url ? `
    <div class="ilk-kare-onizleme">
      <img src="${esc(s.ilk_kare_url)}" alt="Onaylı ilk kare" data-buyut="${esc(s.ilk_kare_url)}" title="Büyük görmek için tıkla" style="cursor:zoom-in">
      <div>
        <span class="rozet-yumusak">✓ Onaylı ilk kare (büyütmek için görsele tıkla)</span>
        <div class="satir">
          ${ikMotor !== "yukle" ? `<button type="button" class="dugme" data-is="ilk-kare-uret">↻ Yalnız ilk kareyi yenile</button>` : ""}
          <button type="button" class="dugme" data-is="ilk-kare-sil">Kareyi kaldır</button>
        </div>
      </div>
    </div>` : "";
  const bAyar = { ...(D.blenderAyar || {}), ...(s.blender_ayar || {}) };
  const blenderKontroller = m === "blender" ? `
    <p class="not">Blender 3B Stüdyo seçili maskotunla (${esc(maskotBilgi()?.ad || "Maskot")}) veya 3B robot kediyle render eder; Türkçe prompt ile bu sahneyi hemen düzeltebilirsin.</p>
    <div class="anahtar-satir" style="margin-bottom:8px">
      <input type="text" data-bl-sahne-prompt maxlength="400" placeholder="Bu Blender sahnesini prompt ile düzelt (ör. neon halka ekle, zıplasın, gün batımı ışığı)">
      <button type="button" class="dugme kucuk" data-is="bl-sahne-duzelt">✨ Düzelt</button>
    </div>
    <div class="ayar-izgara">
      <label class="alan"><span class="etiket">3B Poz</span><select data-blender-poz>${bSec.pozlar.map((p) => `<option value="${p.ad}" ${(s.blender_poz || bAyar.poz || "anlatiyor") === p.ad ? "selected" : ""}>${esc(p.etiket)}</option>`).join("")}</select></label>
      <label class="alan"><span class="etiket">3B Hareket</span><select data-blender-hareket>${bSec.hareketler.map((h) => `<option value="${h.ad}" ${(s.blender_hareket || bAyar.hareket || "konusma") === h.ad ? "selected" : ""}>${esc(h.etiket)}</option>`).join("")}</select></label>
      <label class="alan"><span class="etiket">Kamera</span><select data-blender-kamera>${bSec.kameralar.map((k) => `<option value="${k.ad}" ${(s.blender_kamera || bAyar.kamera || "yavas_gecis") === k.ad ? "selected" : ""}>${esc(k.etiket)}</option>`).join("")}</select></label>
    </div>
    <details class="ic-kutu acilir detay" style="margin-top:8px">
      <summary><strong>Blender 3B Sahne Detayları</strong> (sunum tarzı, ışık, arka plan, dekor)</summary>
      <div class="ayar-izgara" style="margin-top:8px">
        <label class="alan"><span class="etiket">Sunum tarzı</span><select data-bl-karakter>${(bSec.karakter_turleri || []).map((x) => `<option value="${x.ad}" ${(bAyar.karakter_turu || "maskot_sahne") === x.ad ? "selected" : ""}>${esc(x.etiket)}</option>`).join("")}</select></label>
        <label class="alan"><span class="etiket">Işık</span><select data-bl-isik>${(bSec.isik_modlari || []).map((x) => `<option value="${x.ad}" ${(bAyar.isik_modu || "studyo") === x.ad ? "selected" : ""}>${esc(x.etiket)}</option>`).join("")}</select></label>
        <label class="alan"><span class="etiket">Arka plan${D.mod === "karma" ? " <small>(Maskot + video türünde hep şeffaf: robot videonun üstünde durur)</small>" : ""}</span><select data-bl-arka${D.mod === "karma" ? " disabled" : ""}>${(bSec.arka_planlar || []).map((x) => `<option value="${x.ad}" ${(bAyar.arka_plan || "seffaf") === x.ad ? "selected" : ""}>${esc(x.etiket)}</option>`).join("")}</select></label>
        <label class="alan"><span class="etiket">3B Dekor</span><select data-bl-dekor>${(bSec.dekorlar || []).map((x) => `<option value="${x.ad}" ${(bAyar.dekor || "yok") === x.ad ? "selected" : ""}>${esc(x.etiket)}</option>`).join("")}</select></label>
      </div>
    </details>` : `
    <div class="ilk-kare-bolum">
      <label class="alan"><span class="etiket">İlk kare kaynağı</span>
        <select data-ilk-kare-motor>
          ${ikSecenekler.map(([k, v]) => `<option value="${k}"${detaySinif(k, ikMotor)} ${ikMotor === k ? "selected" : ""}>${esc(v)}</option>`).join("")}
        </select></label>
      ${ikMotor === "yukle"
        ? `<label class="alan"><span class="etiket">İlk kare görseli yükle (PNG/JPG)</span><input type="file" data-ilk-kare-yukle accept="image/png,image/jpeg,image/webp"></label>`
        : `<label class="alan"><span class="etiket">İlk kare tarifi (ne görünecek?)</span>
            <textarea rows="2" data-ilk-kare maxlength="300" placeholder="Ör. Astronotun botu ince gri toz üzerinde, yakın plan">${esc(s.ilk_kare || "")}</textarea></label>
          <div class="satir">
            <button type="button" class="dugme" data-is="ilk-kare-uret">${s.ilk_kare_url ? "↻ Yalnız ilk kareyi yenile" : "🖼 İlk kareyi üret ve gör"}</button>
            <label class="dugme cizgili">veya PNG yükle<input type="file" data-ilk-kare-yukle accept="image/png,image/jpeg,image/webp" hidden></label>
          </div>`}
      ${onayliKareHtml}
    </div>
    <label class="alan"><span class="etiket">Çekim hareketi (sahnede ne olacak?) <button class="soru" data-yardim="hareket" aria-label="Yardım: çekim hareketi">?</button></span>
      <textarea rows="2" data-hareket maxlength="300" placeholder="Ör. Bot kalkarken gri toz tanecikleri havada süzülür, gölge krater boyunca uzar (yalnız 'yavaş zoom' yazma)">${esc(s.hareket || "")}</textarea>
      <span class="not">LTX, FramePack ve Wan buradaki olayı canlandırır. Sadece kamera yaklaşması yerine sahnede gerçekten ne olacağını (hareket, ışık/gölge, nesne tepkisi) yaz; Gemini/Claude da buna göre üretir.</span></label>
    <label class="alan detay"><span class="etiket">Birleşik çekim tarifi (opsiyonel)</span>
      <textarea rows="2" data-video-istem maxlength="400">${esc(s.video_istemi || "")}</textarea></label>${(() => {
        const don = D.bilgi?.donanim || {};
        const md = D.bilgi?.motor_durumlari || {};
        const bloklar = [];
        // 1) İlk kare motoru ayarları (FLUX / LongCat — onaylı ilk kare üretmek için yerel ve bulut I2V'de erişilebilir)
        if (ikMotor === "flux" || ikMotor === "longcat") {
          const isLc = ikMotor === "longcat";
          const ikAdim = s.ik_adim ?? (isLc ? 20 : 4);
          const ikRehber = s.ik_rehber ?? (isLc ? 4.5 : 1.0);
          const ikTohum = s.ik_tohum ?? (isLc ? 42 : -1);
          const ikCoz = s.ik_coz || (isLc ? "576x1024" : "432x768");
          const cozSec = isLc
            ? [["448x768", "448×768 (Hızlı dikey)"], ["576x1024", "576×1024 (Standart dikey)"], ["1024x576", "1024×576 (Yatay 16:9)"], ["768x768", "768×768 (Kare 1:1)"]]
            : [["432x768", "432×768 (Hızlı dikey)"], ["576x1024", "576×1024 (Yüksek dikey)"], ["768x1344", "768×1344 (HD dikey)"], ["1024x576", "1024×576 (Yatay 16:9)"], ["768x768", "768×768 (Kare 1:1)"]];
          const ikNot = isLc
            ? `LongCat-Image-Dev · FP8=${don.longcat?.fp8 ? "Açık" : "Kapalı"} · Mod: ${don.longcat?.transformer_mod || "oto"} · Prompt önbelleği aktif`
            : `FLUX.2 klein 4B · Offload: ${don.flux?.offload || "model"} · TF32 aktif · 4 adım distilled`;
          bloklar.push(`<details class="ic-kutu acilir detay" style="margin-top:8px">
            <summary><strong>${isLc ? "LongCat-Image-Dev" : "FLUX.2 klein 4B"} İlk Kare Ayarları</strong> (çözünürlük, adım, CFG, tohum)</summary>
            <p class="not" style="margin:6px 0 8px">${esc(ikNot)}</p>
            <div class="ayar-izgara">
              <label class="alan"><span class="etiket">Çözünürlük</span>
                <select data-ik-coz>${cozSec.map(([v, t]) => `<option value="${v}" ${ikCoz === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></label>
              <label class="alan"><span class="etiket">Adım sayısı (${isLc ? "8-35" : "2-12"})</span>
                <input type="number" data-ik-adim min="2" max="35" step="1" value="${ikAdim}"></label>
              <label class="alan"><span class="etiket">Rehber / CFG (1-12)</span>
                <input type="number" data-ik-rehber min="1" max="12" step="0.5" value="${ikRehber}"></label>
              <label class="alan"><span class="etiket">Tohum / Seed (-1 rastgele)</span>
                <input type="number" data-ik-tohum min="-1" max="2147483647" step="1" value="${ikTohum}"></label>
            </div>
          </details>`);
        }
        // 2) Video motoru ayarları
        if (m === "framepack") {
          const fpDon = don.framepack || {};
          const fpSure = s.fp_sure ?? 1.0, fpAdim = s.fp_adim ?? 16, fpGs = s.fp_gs ?? 10.0;
          const fpTohum = s.fp_tohum ?? 42, fpKoru = s.fp_koru_gb ?? -1, fpCrf = s.fp_crf ?? 18;
          const fpTea = s.fp_teacache !== false;
          const donNot = `FramePack (HunyuanVideo I2V) · FP8=${fpDon.fp8 ? "Açık" : "Kapalı"} · SageAttention + TF32 · Oto VRAM koruma: ${fpDon.preserved_memory_gb ?? 4.4} GB · 30 fps`;
          bloklar.push(`<details class="ic-kutu acilir detay" style="margin-top:8px" open>
            <summary><strong>FramePack Ayarları ve Detayları</strong> (süre, adım, CFG, tohum, TeaCache, VRAM)</summary>
            <p class="not" style="margin:6px 0 8px">${esc(donNot)}</p>
            <div class="ayar-izgara">
              <label class="alan"><span class="etiket">Klip süresi (sn, 1-10)</span>
                <input type="number" data-fp-sure min="1" max="10" step="0.5" value="${fpSure}"></label>
              <label class="alan"><span class="etiket">Adım sayısı (8-35)</span>
                <input type="number" data-fp-adim min="8" max="35" step="1" value="${fpAdim}"></label>
              <label class="alan"><span class="etiket">Distilled CFG (1-20)</span>
                <input type="number" data-fp-gs min="1" max="20" step="0.5" value="${fpGs}"></label>
              <label class="alan"><span class="etiket">Tohum / Seed (-1 rastgele)</span>
                <input type="number" data-fp-tohum min="-1" max="2147483647" step="1" value="${fpTohum}"></label>
              <label class="alan"><span class="etiket">VRAM koruma GB (-1 oto)</span>
                <input type="number" data-fp-koru min="-1" max="16" step="0.2" value="${fpKoru}"></label>
              <label class="alan"><span class="etiket">MP4 CRF (14 net - 24 küçük)</span>
                <input type="number" data-fp-crf min="12" max="28" step="1" value="${fpCrf}"></label>
              <label class="alan onay-kutu"><span class="etiket">TeaCache hızlandırma</span>
                <span class="onay"><input type="checkbox" data-fp-teacache ${fpTea ? "checked" : ""}><span>Aktif (~%40 hızlı)</span></span></label>
            </div>
          </details>`);
        } else if (m === "ltx") {
          const ltxDon = don.ltx || {};
          const ltxKare = s.ltx_kare ?? 49, ltxFps = s.ltx_fps ?? 24, ltxCoz = s.ltx_coz || "288x512", ltxTohum = s.ltx_tohum ?? 42;
          const donNot = `LTX-Video 2B (8 adım distilled) · T5 kodlayıcı: ${ltxDon.t5_mod || "gpu_group"} · Prompt önbelleği aktif · 8 GB VRAM uyumlu`;
          bloklar.push(`<details class="ic-kutu acilir detay" style="margin-top:8px" open>
            <summary><strong>LTX-Video 2B Ayarları ve Detayları</strong> (kare, çözünürlük, FPS, tohum)</summary>
            <p class="not" style="margin:6px 0 8px">${esc(donNot)}</p>
            <div class="ayar-izgara">
              <label class="alan"><span class="etiket">Kare sayısı (8k+1)</span>
                <select data-ltx-kare>${[[25, "25 kare (~1 sn, çok hızlı)"], [49, "49 kare (~2 sn, önerilen)"], [73, "73 kare (~3 sn)"], [97, "97 kare (~4 sn)"]].map(([v, t]) => `<option value="${v}" ${+ltxKare === v ? "selected" : ""}>${t}</option>`).join("")}</select></label>
              <label class="alan"><span class="etiket">Çözünürlük (32'nin katı)</span>
                <select data-ltx-coz>${[["288x512", "288×512 (Dikey, hızlı)"], ["384x640", "384×640 (Dikey, net)"], ["512x288", "512×288 (Yatay 16:9)"], ["512x512", "512×512 (Kare 1:1)"]].map(([v, t]) => `<option value="${v}" ${ltxCoz === v ? "selected" : ""}>${t}</option>`).join("")}</select></label>
              <label class="alan"><span class="etiket">FPS (12-30)</span>
                <input type="number" data-ltx-fps min="12" max="30" step="1" value="${ltxFps}"></label>
              <label class="alan"><span class="etiket">Tohum / Seed (-1 rastgele)</span>
                <input type="number" data-ltx-tohum min="-1" max="2147483647" step="1" value="${ltxTohum}"></label>
            </div>
          </details>`);
        } else if (m === "wan") {
          const wanKare = s.wan_kare ?? 49, wanAdim = s.wan_adim ?? 20, wanRehber = s.wan_rehber ?? 5.0;
          const wanFps = s.wan_fps ?? 24, wanTohum = s.wan_tohum ?? -1, wanOff = s.wan_offload || "auto";
          const donNot = "Wan 2.2 TI2V-5B · FP8 layerwise casting + blok bazlı GPU/CPU offload · İzole UMT5 metin kodlama · 8 GB VRAM uyumlu";
          bloklar.push(`<details class="ic-kutu acilir detay" style="margin-top:8px">
            <summary><strong>Wan 2.2 gelişmiş ayarlar</strong> (isteğe bağlı · önerilen değerler hazır)</summary>
            <p class="not" style="margin:6px 0 8px">${esc(donNot)}</p>
            <div class="ayar-izgara">
              <label class="alan"><span class="etiket">Kare sayısı (4k+1)</span>
                <select data-wan-kare>${[[17, "17 kare (~0.7 sn)"], [33, "33 kare (~1.4 sn, hızlı)"], [49, "49 kare (~2 sn, dengeli)"], [65, "65 kare (~2.7 sn)"], [81, "81 kare (~3.4 sn)"]].map(([v, t]) => `<option value="${v}" ${+wanKare === v ? "selected" : ""}>${t}</option>`).join("")}</select></label>
              <label class="alan"><span class="etiket">Adım sayısı (8-35)</span>
                <input type="number" data-wan-adim min="8" max="35" step="1" value="${wanAdim}"></label>
              <label class="alan"><span class="etiket">CFG / Rehber (1-12)</span>
                <input type="number" data-wan-rehber min="1" max="12" step="0.5" value="${wanRehber}"></label>
              <label class="alan"><span class="etiket">FPS</span>
                <select data-wan-fps><option value="24" ${+wanFps === 24 ? "selected" : ""}>24 fps (sinematik)</option><option value="16" ${+wanFps === 16 ? "selected" : ""}>16 fps (hızlı)</option></select></label>
              <label class="alan"><span class="etiket">Bellek aktarım (Offload)</span>
                <select data-wan-offload><option value="auto" ${wanOff === "auto" ? "selected" : ""}>Otomatik (donanıma göre)</option><option value="group" ${wanOff === "group" ? "selected" : ""}>Blok bazlı (8 GB önerilen)</option><option value="model" ${wanOff === "model" ? "selected" : ""}>Model bazlı (yalnız 12+ GB VRAM; 8 GB'ta çok yavaş)</option></select></label>
              <label class="alan"><span class="etiket">Tohum / Seed (-1 rastgele)</span>
                <input type="number" data-wan-tohum min="-1" max="2147483647" step="1" value="${wanTohum}"></label>
            </div>
          </details>`);
        } else if (md[m]?.bulut) {
          const bm = md[m];
          const veoMu = m === "veo_direct";
          const kisaSn = veoMu ? 6 : 5;
          const uzunSn = veoMu ? 8 : 10;
          const bSure = s.bulut_sure ?? kisaSn;
          const faturaliSn = Number(bSure) <= 6.5 ? kisaSn : uzunSn;
          const maliyet = (Number(bm.maliyet_sn_usd || 0) * faturaliSn).toFixed(2);
          bloklar.push(`<details class="ic-kutu acilir detay" style="margin-top:8px" open>
            <summary><strong>${esc(bm.ad)} Bulut Ayarları ve Maliyet</strong> (~$${maliyet} USD)</summary>
            <p class="not" style="margin:6px 0 8px">${esc(bm.gereksinimler || "")} · Bilgisayarının ekran kartını kullanmaz · Onaylı ilk kare varsa ondan, yoksa yalnız yazıdan video üretir.</p>
            <div class="ayar-izgara">
              <label class="alan"><span class="etiket">Bulut klip süresi</span>
                <select data-bulut-sure><option value="${kisaSn}" ${+bSure <= 6.5 ? "selected" : ""}>${kisaSn} saniye (~$${(Number(bm.maliyet_sn_usd || 0) * kisaSn).toFixed(2)})</option><option value="${uzunSn}" ${+bSure > 6.5 ? "selected" : ""}>${uzunSn} saniye (~$${(Number(bm.maliyet_sn_usd || 0) * uzunSn).toFixed(2)})</option></select></label>
            </div>
          </details>`);
        }
        return bloklar.join("");
      })()}`;

  return `<div class="sahne-govde">
    <div class="satir">
      <label class="alan onay"><input type="checkbox" data-koru ${s.koru ? "checked" : ""}><span>Bu sahneyi koru (taslak aktarırken üzerine yazma)</span></label>
    </div>
    <label class="alan"><span class="etiket">Anlatıcı ne desin? <button class="soru" data-yardim="metin" aria-label="Yardım: anlatım metni">?</button></span>
      <textarea id="metin-${i}" data-metin rows="3" maxlength="600" placeholder="ör. Aynı ışıkta çektiğin görüntü değişti mi?">${esc(s.metin)}</textarea>
      <span class="sayac" id="sayac-${i}">${kelimeSay(s.metin)} kelime · ${s.olculenSure ? `ölçülen ${Number(s.olculenSure).toFixed(1)} sn` : `tahmini ~${Math.round(sahneSn(s))} sn`}</span></label>
    <div class="uyarilar" id="uyari-${i}">${uyari.map((u) => `<div class="uyari">${esc(u)}</div>`).join("")}</div>
    ${D.mod === "maskot" ? "" : `<div class="alan klip-alan">
      <div class="satir">
        <label class="alan" style="flex:1"><span class="etiket">Hareket motoru ${s.motorOzel ? "(sahneye özel)" : "(proje varsayılanı)"}</span>
          <select data-motor ${s.klip ? "disabled" : ""}>
            ${(() => {
              const md = D.bilgi?.motor_durumlari || {};
              const yerel = [["wan", "Wan 2.2 · görselden video"], ["ltx", "LTX-Video 2B · hızlı, görselden video"], ["framepack", "FramePack · akıcı, görselden video"], ["blender", "Blender · 3B robot kedi"]];
              const bulut = Object.entries(md).filter(([, v]) => v?.bulut).map(([k, v]) => [k, `${v.ad} (Bulut)`]);
              return yerel.concat(bulut).map(([k, v]) => `<option value="${k}"${detaySinif(k, m)} ${m === k ? "selected" : ""}>${esc(v)}${md[k]?.ticari_serbest === false ? " · ⚠ lisans kısıtlı" : ""}</option>`).join("");
            })()}
          </select></label>
      </div>
      ${s.klip ? `<div class="satir"><span class="rozet-yumusak">Yüklenmiş MP4 kullanılacak (video motoru çalışmaz)</span><button type="button" class="dugme" data-is="klip-kaldir">Klibi kaldır</button></div>`
        : `${blenderKontroller}<label class="alan"><span class="etiket">Veya hazır klip yükle (MP4)</span><input type="file" data-klip accept="video/mp4,.mp4"></label>`}
    </div>`}
    <div class="alan" ${D.mod === "video" ? "hidden" : ""}>
      <div class="alan"><span class="etiket">Maskotun pozu <button class="soru" data-yardim="poz" aria-label="Yardım: poz">?</button></span>
        <div class="poz-sec">${maskotBilgi().pozlar.map((p) =>
          `<button data-poz="${esc(p.ad)}" aria-pressed="${p.ad === s.poz}"><img src="${esc(p.resim)}" alt="" loading="lazy">${esc(p.etiket)}</button>`).join("")}</div></div>
      <div class="alan"><span class="etiket">Ekranda çıkacak kart <button class="soru" data-yardim="kart" aria-label="Yardım: kart">?</button></span>
        <div class="kart-sec">${D.bilgi.kartlar.map((k) =>
          `<button data-kart="${k.tur}" aria-pressed="${k.tur === s.kart.tur}" title="${esc(k.aciklama)}">${esc(k.ad)}</button>`).join("")}</div>
        <p class="kart-aciklama">${esc(kb.aciklama)}</p>
        <div class="kart-alanlar">${alanlar}</div>
        <span class="vurgu-ipucu">Bir kelimeyi kırmızı yapmak için yıldız içine al: <code>*48 saat*</code></span></div>
    </div>
  </div>`;
}

function ozetGuncelle() {
  const tahmini = taslakSn(D.sahneler);
  const olculen = D.sahneler.every((s) => s.olculenSure)
    ? D.sahneler.reduce((t, s) => t + Number(s.olculenSure), 0) + 0.8 : null;
  $("#sure-ozet").textContent = `${D.sahneler.length} sahne · Hedef ${sureYaz(D.hedefSure)} · Taslak ~${sureYaz(tahmini)}`
    + (olculen ? ` · Ölçülen ${sureYaz(olculen)}` : "");
}

function sahneSatiriniTazele(i) {
  const s = D.sahneler[i], li = $(`.sahne[data-i="${i}"]`);
  if (!li) return;
  const uyari = sahneUyarilari(s, i);
  const kaynak = sahneKaynakEtiket(s);
  $(".sahne-metin", li).innerHTML = `${esc(s.metin) || "<em>Metin yok</em>"}<small>${D.mod === "maskot" ? esc(kartOzet(s.kart)) : `[${esc(kaynak)}] ${D.mod === "karma" ? esc(kartOzet(s.kart)) : ""}`} · ~${Math.round(sahneSn(s))} sn${s.koru ? " · 🔒" : ""}${uyari.length ? " · ⚠ " + uyari.length : ""}</small>`;
  const sayac = $(`#sayac-${i}`);
  if (sayac) sayac.textContent = `${kelimeSay(s.metin)} kelime · ~${Math.round(sahneSn(s))} sn`;
  const ul = $(`#uyari-${i}`);
  if (ul) ul.innerHTML = uyari.map((u) => `<div class="uyari">${esc(u)}</div>`).join("");
  ozetGuncelle();
}

$("#sahneler").addEventListener("click", (e) => {
  const li = e.target.closest(".sahne");
  if (!li || e.target.closest(".soru")) return;
  const i = +li.dataset.i, s = D.sahneler[i];
  const is = e.target.closest("[data-is]")?.dataset.is;
  if (is) {
    e.stopPropagation();
    if (is === "yenile-ai") { kurguIstegiGonder("tek_sahne", i); return; }
    if (is === "yukari" || is === "asagi") {
      const j = is === "yukari" ? i - 1 : i + 1;
      [D.sahneler[i], D.sahneler[j]] = [D.sahneler[j], D.sahneler[i]]; D.secili = j;
    } else if (is === "kopyala") {
      D.sahneler.splice(i + 1, 0, JSON.parse(JSON.stringify(s))); D.secili = i + 1;
    } else if (is === "klip-kaldir") {
      delete s.klip;
    } else if (is === "bl-sahne-duzelt") {
      const inp = $("[data-bl-sahne-prompt]", li);
      const pr = (inp?.value || "").trim();
      if (!pr) return bildir("Önce bu Blender sahnesi için bir düzeltme prompt'u yaz.", true);
      const btn = e.target.closest("[data-is]");
      if (btn) btn.disabled = true;
      api("/api/blender-prompt", {
        prompt: pr,
        maskot: D.maskot,
        saglayici: $("#kurgu-saglayici").value || D.llmSaglayici || "Gemini",
        mevcut_ayar: { ...(D.blenderAyar || {}), ...(s.blender_ayar || {}), poz: s.blender_poz || "anlatiyor", hareket: s.blender_hareket || "konusma", kamera: s.blender_kamera || "yavas_gecis" },
      })
        .then((r) => {
          s.blender_ayar = r.ayar;
          s.blender_poz = r.ayar.poz;
          s.blender_hareket = r.ayar.hareket;
          s.blender_kamera = r.ayar.kamera;
          cizSahneler(); kaydet();
          bildir(`Sahne ${i + 1} Blender ayarı güncellendi: ${r.ozet}`);
        })
        .catch((err) => bildir(err.message, true))
        .finally(() => { if (btn) btn.disabled = false; });
      return;
    } else if (is === "ilk-kare-sil") {
      delete s.ilk_kare_dosya; delete s.ilk_kare_url;
    } else if (is === "ilk-kare-uret") {
      const motor = s.ilk_kare_motor === "longcat" ? "longcat" : "flux";
      const istem = (s.ilk_kare || s.video_istemi || s.metin || "").trim();
      if (!istem) return bildir("Önce ilk kare tarifini veya sahne metnini yaz.", true);
      const isDugme = e.target.closest("[data-is]");
      if (isDugme) isDugme.disabled = true;
      bildir(`${i + 1}. sahne için ilk kare üretiliyor (${motor})…`);
      api("/api/ilk-kare-uret", {
        motor, istem, en_boy: D.enBoy || "9:16",
        ik_adim: s.ik_adim, ik_rehber: s.ik_rehber, ik_tohum: s.ik_tohum, ik_coz: s.ik_coz,
      })
        .then(({ id }) => isBekle(id))
        .then((son) => {
          if (son.durum !== "bitti") throw new Error(son.hata || "İlk kare üretilemedi.");
          s.ilk_kare_dosya = son.sonuc.yol;
          s.ilk_kare_url = son.sonuc.url;
          cizSahneler(); kareGuncelle(); kaydet(); bildir(`${i + 1}. sahnenin ilk karesi hazır — önizlemede görebilir, büyütmek için tıklayabilirsin.`);
        })
        .catch((err) => { bildir(err.message, true); cizSahneler(); });
      return;
    } else if (is === "sil") {
      if (D.sahneler.length === 1) return bildir("En az bir sahne kalmalı.", true);
      D.sahneler.splice(i, 1); D.secili = Math.min(D.secili, D.sahneler.length - 1);
      bildir(`${i + 1}. sahne silindi.`);
    }
    cizSahneler(); kareGuncelle(); kaydet(); return;
  }
  const poz = e.target.closest("[data-poz]");
  if (poz) { s.poz = poz.dataset.poz; cizSahneler(); kareGuncelle(); kaydet(); return; }
  const kart = e.target.closest("[data-kart]");
  if (kart && kart.dataset.kart !== s.kart.tur) {
    const ornek = kartBilgi(kart.dataset.kart);
    s.kart = { tur: ornek.tur };
    ornek.alanlar.forEach((a) => (s.kart[a.anahtar] = a.liste ? [] : ""));
    cizSahneler(); kareGuncelle(); kaydet(); return;
  }
  if (e.target.closest(".sahne-ozet") && i !== D.secili) { D.secili = i; cizSahneler(); kareGuncelle(); kaydet(); }
});

function sahneSayiOku(el, varsayilan) {
  const ham = String(el.value ?? "").trim();
  if (ham === "") return varsayilan;
  const n = Number(ham);
  return Number.isFinite(n) ? n : varsayilan;
}

function sahneAlanDegisti(e) {
  if (e.target.type === "file") return;
  const li = e.target.closest(".sahne");
  if (!li) return;
  const i = +li.dataset.i, s = D.sahneler[i];
  if (!s) return;
  if (e.target.matches("[data-metin]")) {
    s.metin = e.target.value;
    delete s.onayli_ses; delete s.onayli_ses_fp; delete s.olculenSure;
  } else if (e.target.matches("[data-motor]")) {
    s.motor = e.target.value; s.motorOzel = true; cizSahneler(); kareGuncelle(); kaydet(); return;
  } else if (e.target.matches("[data-ilk-kare-motor]")) {
    s.ilk_kare_motor = e.target.value;
    delete s.ik_adim; delete s.ik_rehber; delete s.ik_coz; delete s.ik_tohum;
    cizSahneler(); kaydet(); return;
  } else if (e.target.matches("[data-ilk-kare]")) { s.ilk_kare = e.target.value; sahneSatiriniTazele(i); kaydet(); return; }
  else if (e.target.matches("[data-hareket]")) { s.hareket = e.target.value; sahneSatiriniTazele(i); kaydet(); return; }
  else if (e.target.matches("[data-video-istem]")) { s.video_istemi = e.target.value; kaydet(); return; }
  else if (e.target.matches("[data-blender-poz]")) { s.blender_poz = e.target.value; if (s.blender_ayar) s.blender_ayar.poz = e.target.value; kaydet(); return; }
  else if (e.target.matches("[data-blender-hareket]")) { s.blender_hareket = e.target.value; if (s.blender_ayar) s.blender_ayar.hareket = e.target.value; kaydet(); return; }
  else if (e.target.matches("[data-blender-kamera]")) { s.blender_kamera = e.target.value; if (s.blender_ayar) s.blender_ayar.kamera = e.target.value; kaydet(); return; }
  else if (e.target.matches("[data-bl-karakter]")) { s.blender_ayar = { ...(D.blenderAyar || {}), ...(s.blender_ayar || {}), karakter_turu: e.target.value }; kaydet(); return; }
  else if (e.target.matches("[data-bl-isik]")) { s.blender_ayar = { ...(D.blenderAyar || {}), ...(s.blender_ayar || {}), isik_modu: e.target.value }; kaydet(); return; }
  else if (e.target.matches("[data-bl-arka]")) { s.blender_ayar = { ...(D.blenderAyar || {}), ...(s.blender_ayar || {}), arka_plan: e.target.value }; kaydet(); return; }
  else if (e.target.matches("[data-bl-dekor]")) { s.blender_ayar = { ...(D.blenderAyar || {}), ...(s.blender_ayar || {}), dekor: e.target.value }; kaydet(); return; }
  else if (e.target.matches("[data-fp-sure]")) { s.fp_sure = sahneSayiOku(e.target, 1.0); kaydet(); return; }
  else if (e.target.matches("[data-fp-adim]")) { s.fp_adim = sahneSayiOku(e.target, 16); kaydet(); return; }
  else if (e.target.matches("[data-fp-gs]")) { s.fp_gs = sahneSayiOku(e.target, 10.0); kaydet(); return; }
  else if (e.target.matches("[data-fp-tohum]")) { s.fp_tohum = sahneSayiOku(e.target, -1); kaydet(); return; }
  else if (e.target.matches("[data-fp-koru]")) { s.fp_koru_gb = sahneSayiOku(e.target, -1); kaydet(); return; }
  else if (e.target.matches("[data-fp-crf]")) { s.fp_crf = sahneSayiOku(e.target, 18); kaydet(); return; }
  else if (e.target.matches("[data-fp-teacache]")) { s.fp_teacache = e.target.checked; kaydet(); return; }
  else if (e.target.matches("[data-ltx-kare]")) { s.ltx_kare = sahneSayiOku(e.target, 49); kaydet(); return; }
  else if (e.target.matches("[data-ltx-coz]")) { s.ltx_coz = e.target.value; kaydet(); return; }
  else if (e.target.matches("[data-ltx-fps]")) { s.ltx_fps = sahneSayiOku(e.target, 24); kaydet(); return; }
  else if (e.target.matches("[data-ltx-tohum]")) { s.ltx_tohum = sahneSayiOku(e.target, -1); kaydet(); return; }
  else if (e.target.matches("[data-wan-kare]")) { s.wan_kare = sahneSayiOku(e.target, 49); kaydet(); return; }
  else if (e.target.matches("[data-wan-adim]")) { s.wan_adim = sahneSayiOku(e.target, 20); kaydet(); return; }
  else if (e.target.matches("[data-wan-rehber]")) { s.wan_rehber = sahneSayiOku(e.target, 5.0); kaydet(); return; }
  else if (e.target.matches("[data-wan-fps]")) { s.wan_fps = sahneSayiOku(e.target, 24); kaydet(); return; }
  else if (e.target.matches("[data-wan-offload]")) { s.wan_offload = e.target.value; kaydet(); return; }
  else if (e.target.matches("[data-wan-tohum]")) { s.wan_tohum = sahneSayiOku(e.target, -1); kaydet(); return; }
  else if (e.target.matches("[data-ik-coz]")) { s.ik_coz = e.target.value; kaydet(); return; }
  else if (e.target.matches("[data-ik-adim]")) { s.ik_adim = sahneSayiOku(e.target, s.ilk_kare_motor === "longcat" ? 20 : 4); kaydet(); return; }
  else if (e.target.matches("[data-ik-rehber]")) { s.ik_rehber = sahneSayiOku(e.target, s.ilk_kare_motor === "longcat" ? 4.5 : 1.0); kaydet(); return; }
  else if (e.target.matches("[data-ik-tohum]")) { s.ik_tohum = sahneSayiOku(e.target, -1); kaydet(); return; }
  else if (e.target.matches("[data-bulut-sure]")) { s.bulut_sure = sahneSayiOku(e.target, 5); cizSahneler(); kaydet(); return; }
  else if (e.target.matches("[data-koru]")) { s.koru = e.target.checked; sahneSatiriniTazele(i); kaydet(); return; }
  else if (e.target.dataset.alan) {
    s.kart[e.target.dataset.alan] = e.target.dataset.liste ? e.target.value.split("\n").map((x) => x.trim()).filter(Boolean) : e.target.value;
  } else return;
  sahneSatiriniTazele(i); kareGuncelle(); kaydet();
}

$("#sahneler").addEventListener("input", sahneAlanDegisti);

$("#sahneler").addEventListener("change", async (e) => {
  if (e.target.type !== "file") {
    sahneAlanDegisti(e);
    return;
  }
  if (e.target.matches("[data-ilk-kare-yukle]") && e.target.files[0]) {
    const sahne = D.sahneler[+e.target.closest(".sahne").dataset.i];
    const fd = new FormData(); fd.append("dosya", e.target.files[0]);
    e.target.disabled = true;
    try {
      const r = await api("/api/ilk-kare-yukle", fd);
      sahne.ilk_kare_dosya = r.yol;
      sahne.ilk_kare_url = r.url;
      cizSahneler(); kareGuncelle(); kaydet(); bildir("İlk kare görseli yüklendi ve önizlemeye eklendi.");
    } catch (err) { bildir(err.message, true); }
    e.target.disabled = false;
    return;
  }
  if (e.target.matches("[data-klip]") && e.target.files[0]) {
    const sahne = D.sahneler[+e.target.closest(".sahne").dataset.i];
    const fd = new FormData(); fd.append("dosya", e.target.files[0]);
    e.target.disabled = true;
    try {
      const r = await api("/api/klip-yukle", fd);
      if (!D.sahneler.includes(sahne)) return;
      sahne.klip = r.yol; cizSahneler(); kareGuncelle(); kaydet(); bildir("Sahne klibi yüklendi.");
    } catch (err) { e.target.value = ""; bildir(err.message, true); }
    finally { e.target.disabled = false; }
  }
  if (e.target.matches("[data-resim]") && e.target.files[0]) {
    const i = +e.target.closest(".sahne").dataset.i, fd = new FormData();
    fd.append("dosya", e.target.files[0]);
    try {
      const r = await api("/api/yukle", fd);
      D.sahneler[i].kart.istem = r.yol; cizSahneler(); kareGuncelle(); kaydet(); bildir("Resim yüklendi.");
    } catch (err) { bildir(err.message, true); }
  }
});

$("#sahne-ekle").addEventListener("click", () => {
  D.sahneler.push(yeniSahne()); D.secili = D.sahneler.length - 1;
  cizSahneler(); kareGuncelle(); kaydet();
  setTimeout(() => $(`#metin-${D.secili}`)?.focus(), 50);
});
$("#ornek-yukle").addEventListener("click", () => {
  if (D.sahneler.some((s) => s.metin.trim()) && !window.confirm("Mevcut sahnelerin yerine örnek kurgu yüklensin mi?")) return;
  ornekKurgu(); cizSahneler(); kareGuncelle(); kaydet(); bildir("Örnek kurgu yüklendi.");
});
$("#kurgu-temizle").addEventListener("click", () => {
  if (D.sahneler.some((s) => s.metin.trim()) && !window.confirm("Bütün sahneler temizlensin mi?")) return;
  D.sahneler = [yeniSahne()]; D.secili = 0; D.konu = ""; D.kurguKonu = ""; $("#konu").value = "";
  cizSahneler(); kareGuncelle(); kaydet();
});
$("#konu").addEventListener("input", (e) => { D.konu = e.target.value; kaydet(); });
$("#kurgu-hedef-sure").addEventListener("input", (e) => {
  const sure = e.target.valueAsNumber;
  if (Number.isSafeInteger(sure) && sure > 0) { D.hedefSure = sure; ozetGuncelle(); kaydet(); }
});

let aiTaslagi = null;
let kurguBekleniyor = false;
const kurguBaglami = () => JSON.stringify([
  D.konu, D.maskot, D.mod, D.varsayilanMotor, D.sablon,
  $("#kurgu-hedef-sure").value, $("#kurgu-saglayici").value,
  $("#kurgu-model")?.value, D.sahneler,
]);
function kurguHarmanla(eski, yeni, odak) {
  if (!eski) return {...yeniSahne(), ...yeni};
  if (eski.koru) return eski;
  if (odak === "metin") {
    const sahne = {...eski, metin: yeni.metin};
    if (sahne.metin !== eski.metin) {
      delete sahne.onayli_ses; delete sahne.onayli_ses_fp; delete sahne.olculenSure;
    }
    return sahne;
  }
  const sahne = {...eski};
  const alanlar = ["poz", "kart", "ilk_kare", "hareket", "video_istemi",
    "blender_poz", "blender_hareket", "blender_kamera"];
  for (const alan of alanlar) if (yeni[alan] !== undefined) sahne[alan] = yeni[alan];
  if (odak !== "gorsel") return kurguHarmanla(sahne, yeni, "metin");
  return sahne;
}
async function kurguIstegiGonder(odak = "tumu", sahneIndeks = null) {
  const dugme = $("#kurgu-ai"), durum = $("#kurgu-ai-durum");
  const konu = D.konu.trim(), maskot = D.maskot;
  const mod = ["maskot", "video", "karma"].includes(D.mod) ? D.mod : "maskot";
  if (!konu) { durum.textContent = "Önce videonun konusunu yaz."; $("#konu").focus(); return; }
  const hedef = $("#kurgu-hedef-sure").valueAsNumber;
  if (!Number.isSafeInteger(hedef) || hedef < 1) {
    durum.textContent = "Hedef süreyi saniye olarak pozitif bir tam sayı gir."; $("#kurgu-hedef-sure").focus(); return;
  }
  const saglayici = $("#kurgu-saglayici").value || D.llmSaglayici || "Gemini";
  const llm_model = ($("#kurgu-model")?.value || (saglayici === D.llmSaglayici ? D.llmModel : "") || "").trim() || null;
  // Anahtar yoksa sunucu kendisi Ollama'ya ya da hazır şablona düşer
  const sagBilgi = D.bilgi?.llm_saglayicilari?.[saglayici];
  const etiket = sagBilgi && sagBilgi.anahtar_gerekli && !sagBilgi.hazir ? "anahtarsız" : saglayici;
  if (kurguBekleniyor) return;
  const baslangic = kurguBaglami();
  kurguBekleniyor = true;
  aiTaslagi = null; dugme.disabled = true;
  $("#kurgu-taslak-icerik").hidden = true;
  const basMs = Date.now();
  const bazMetin = odak === "tek_sahne" ? `${sahneIndeks + 1}. sahne yenileniyor (${etiket})` : `Taslak hazırlanıyor (${etiket})`;
  durum.textContent = `${bazMetin}…`;
  const sayac = setInterval(() => {
    durum.textContent = `${bazMetin} · ${Math.round((Date.now() - basMs) / 1000)} sn…`;
  }, 1000);
  try {
    const aktifSahne = sahneIndeks !== null ? D.sahneler[sahneIndeks] : D.sahneler[D.secili];
    const motor = sahneIndeks !== null && D.sahneler[sahneIndeks] ? etkinMotor(D.sahneler[sahneIndeks]) : D.varsayilanMotor;
    const ilk_kare_motor = aktifSahne?.ilk_kare_motor || "flux";
    const sonuc = await api("/api/kurgu", {
      konu, maskot, mod, motor, ilk_kare_motor, saglayici, llm_model, hedef_sure_sn: hedef, odak,
      mevcut_sahneler: odak !== "tumu" ? D.sahneler : null, sahne_indeks: sahneIndeks, sablon: D.sablon || null,
    });
    if (baslangic !== kurguBaglami()) {
      durum.textContent = "Kurgu hazırlanırken ayarlar veya sahneler değişti. Yeni bir istek başlat.";
      return;
    }
    if (odak !== "tumu" && sonuc.saglayici === "Sablon") {
      durum.textContent = "Bu düzenleme için çalışan bir yapay zekâ sağlayıcısı gerekiyor. Mevcut sahneler korundu.";
      return;
    }
    if (odak === "tek_sahne" && sahneIndeks !== null && sonuc.sahneler[0]) {
      geriAlYedek = {sahneler: structuredClone(D.sahneler), secili: D.secili, kurguKonu: D.kurguKonu};
      D.sahneler[sahneIndeks] = kurguHarmanla(D.sahneler[sahneIndeks], sonuc.sahneler[0], odak);
      $("#kurgu-geri-al").hidden = false;
      cizSahneler(); kareGuncelle(); kaydet();
      durum.textContent = [`${sahneIndeks + 1}. sahne işlendi.`, ...(sonuc.gorsel_uyarilar?.[1] || [])].join(" ");
      return;
    }
    aiTaslagi = { ...sonuc, maskot, konu, hedef, mod, odak };
    const ozetMetin = `${sonuc.sahneler.length} sahne · Hedef ${sureYaz(hedef)} · Taslak ~${sureYaz(sonuc.taslak_tahmini_sn || taslakSn(sonuc.sahneler))}`;
    $("#kurgu-taslak-sahneler").replaceChildren(...sonuc.sahneler.map((s, idx) => {
      const li = document.createElement("li");
      const detaylar = [
        `Anlatım: ${s.metin}`,
        D.mod !== "video" ? `Kart: ${kartOzet(s.kart)} · Poz: ${s.poz}` : "",
        D.mod !== "maskot" && s.ilk_kare ? `İlk kare: ${s.ilk_kare}` : "",
        D.mod !== "maskot" && s.hareket ? `Hareket: ${s.hareket}` : "",
        D.mod !== "maskot" && s.blender_poz ? `Blender: ${s.blender_poz} / ${s.blender_hareket || "konusma"} / ${s.blender_kamera || "yavas_gecis"}` : "",
        ...(sonuc.gorsel_uyarilar?.[idx + 1] || []),
      ].filter(Boolean);
      li.innerHTML = `<strong>Sahne ${idx + 1}</strong><br>${detaylar.map(esc).join("<br>")}`;
      return li;
    }));
    $("#kurgu-taslak-icerik").hidden = false;
    taslakAktar();
    durum.textContent = `${ozetMetin} · Sahnelere aktarıldı. ${[sonuc.yedek_notu, ...(sonuc.anlati_uyarilari || [])].filter(Boolean).join(" ")}`.trim();
    return sonuc;
  } catch (err) {
    durum.textContent = err.message;
  } finally { clearInterval(sayac); dugme.disabled = false; kurguBekleniyor = false; }
}

$("#kurgu-ai").addEventListener("click", () => kurguIstegiGonder("tumu"));
$("#kurgu-metin-yenile").addEventListener("click", () => kurguIstegiGonder("metin"));
$("#kurgu-gorsel-yenile").addEventListener("click", () => kurguIstegiGonder("gorsel"));

// K2: taslak doğrudan editöre gelir; bir önceki hâl "Geri al" ile döner
let geriAlYedek = null;
function taslakAktar() {
  if (!aiTaslagi) return;
  geriAlYedek = { sahneler: structuredClone(D.sahneler), secili: D.secili, kurguKonu: D.kurguKonu };
  D.kurguKonu = aiTaslagi.konu;
  const yeni = aiTaslagi.sahneler.map((s, idx) => {
    const eski = D.sahneler[idx];
    if (aiTaslagi.odak !== "tumu") return kurguHarmanla(eski, s, aiTaslagi.odak);
    if (eski && eski.koru) return eski;  // korunan sahneye dokunma
    const harman = { ...yeniSahne(), ...s };
    if (eski?.ilk_kare_dosya) {
      for (const alan of ["ilk_kare_dosya", "ilk_kare_url", "ilk_kare_motor"]) harman[alan] = eski[alan];
    }
    if (eski?.klip) harman.klip = eski.klip;  // yüklenmiş klibi sakla
    if (eski?.motorOzel) { harman.motor = eski.motor; harman.motorOzel = true; }
    else { harman.motor = D.varsayilanMotor; harman.motorOzel = false; }
    return harman;
  });
  D.sahneler = [...yeni, ...D.sahneler.slice(yeni.length).filter(s => s.koru || s.klip || s.ilk_kare_dosya)];
  D.secili = 0;
  aiTaslagi = null;
  $("#kurgu-geri-al").hidden = false;
  cizSahneler(); kareGuncelle(); kaydet(); kancaPuanla();
}
$("#kurgu-geri-al").addEventListener("click", () => {
  if (!geriAlYedek) return;
  D.sahneler = geriAlYedek.sahneler; D.secili = geriAlYedek.secili; D.kurguKonu = geriAlYedek.kurguKonu;
  geriAlYedek = null;
  $("#kurgu-geri-al").hidden = true; $("#kurgu-taslak-icerik").hidden = true;
  $("#kurgu-ai-durum").textContent = "Önceki sahneler geri getirildi.";
  cizSahneler(); kareGuncelle(); kaydet(); kancaPuanla();
});
function konuUyarisi(konu, kurguKonu) {
  const k = (konu || "").trim();
  return k && k !== (kurguKonu || "").trim()
    ? `Konuyu “${k}” olarak değiştirdin ama sahneler bu konu için hazırlanmadı. 2. adımda “Kurguyu hazırla”ya bas; sahneleri elle yazdıysan bu uyarıyı yok sayabilirsin.`
    : "";
}
function konuUyarisiCiz() {
  const u = $("#konu-uyari"), m = konuUyarisi(D.konu, D.kurguKonu);
  u.textContent = m; u.hidden = !m;
}

let sonTurkceOneriler = [];
$("#turkce-denetle").addEventListener("click", async () => {
  try {
    const r = await api("/api/turkce-denetle", { sahneler: D.sahneler });
    sonTurkceOneriler = r.oneriler || [];
    const kutu = $("#turkce-oneri-kutu"), liste = $("#turkce-oneri-liste");
    if (!sonTurkceOneriler.length) {
      kutu.hidden = true; bildir("Türkçe yazım ve noktalama temiz görünüyor."); return;
    }
    liste.innerHTML = sonTurkceOneriler.map((o) => {
      const satirlar = [];
      if (o.metin?.degisiklikler?.length) {
        satirlar.push(`<div><b>Sahne ${o.sahne} anlatım:</b><br><s>${esc(o.metin.orijinal)}</s> → <strong>${esc(o.metin.onerilen)}</strong></div>`);
      }
      Object.entries(o.kart || {}).forEach(([k, v]) => {
        satirlar.push(`<div><b>Sahne ${o.sahne} kart (${esc(k)}):</b> ${esc(JSON.stringify(v.onerilen))}</div>`);
      });
      return satirlar.join("");
    }).join("<hr>");
    kutu.hidden = false;
  } catch (err) { bildir(err.message, true); }
});
$("#turkce-uygula").addEventListener("click", () => {
  sonTurkceOneriler.forEach((o) => {
    const s = D.sahneler[o.sahne - 1];
    if (!s) return;
    if (o.metin?.onerilen) { s.metin = o.metin.onerilen; delete s.onayli_ses; delete s.onayli_ses_fp; }
    Object.entries(o.kart || {}).forEach(([k, v]) => { if (s.kart) s.kart[k] = v.onerilen; });
  });
  $("#turkce-oneri-kutu").hidden = true;
  cizSahneler(); kareGuncelle(); kaydet();
  bildir("Türkçe düzeltmeler uygulandı; seslendirme, kart ve altyazı bu metni kullanacak.");
});
$("#turkce-kapat").addEventListener("click", () => { $("#turkce-oneri-kutu").hidden = true; });

function ornekKurgu() {
  const o = D.bilgi.ornek;
  D.konu = o.konu; D.kurguKonu = o.konu; $("#konu").value = o.konu;
  const pozlar = maskotBilgi().pozlar.map((p) => p.ad);
  D.sahneler = o.sahneler.map((s) => ({
    ...yeniSahne(),
    metin: s.metin,
    poz: pozlar.includes(s.poz) ? s.poz : pozBilgi("anlatiyor").ad,
    kart: { ...s.kart },
  }));
  D.secili = 0;
}

// canlı sahne önizlemesi
let kareSayac, kareSira = 0;
function gorunum() {
  return {
    tema: D.tema,
    en_boy: D.enBoy || "9:16",
    altyazi_konum: D.altyaziKonum,
    altyazi_boyut: D.altyaziBoyut,
    altyazi_stil: D.altyaziStil || "kutu",
    marka_yazi: D.markaYazi || "",
    marka_kit: D.markaKit || "",
    maskot_konum: D.maskotKonum,
    fps: Number(D.fps || 30),
    ducking: D.ducking !== false,
  };
}
function kareGuncelle() {
  clearTimeout(kareSayac);
  if (D.adim !== 2) return;
  const sira = ++kareSira;
  kareSayac = setTimeout(async () => {
    const s = D.sahneler[D.secili];
    if (!s) {
      $("#kare").srcdoc = "";
      $("#onizleme-baslik").textContent = "Sahne yok";
      $("#kare-durum").textContent = "Önizleme için bir sahne ekle.";
      return;
    }
    $("#onizleme-baslik").textContent = `Sahne ${D.secili + 1} / ${D.sahneler.length}`;
    try {
      const html = await api("/api/kare", { mod: D.mod === "serbest" ? "maskot" : D.mod, maskot: D.maskot, sahne: s, gorunum: gorunum() });
      if (sira === kareSira && D.adim === 2) {
        $("#kare").srcdoc = html;
        $("#kare-durum").textContent = s.klip ? "Hazır klip ve canlı yerleşim."
          : s.ilk_kare_dosya && D.mod !== "maskot" ? "Onaylı ilk kare ve canlı yerleşim. Hareket üretimde eklenir."
          : D.mod !== "maskot" ? `Yerleşim önizlemesi · ${sahneKaynakEtiket(s)} henüz üretilmedi.`
          : "Canlı yerleşim. Ses ve altyazı zamanlamasını sonraki adımda prova edebilirsin.";
      }
    } catch {
      if (sira === kareSira && D.adim === 2) { $("#kare").srcdoc = ""; $("#kare-durum").textContent = "Önizleme yüklenemedi."; }
    }
  }, 150);
}
function kareOlcekle() {
  const oran = D.enBoy || "9:16";
  const w = oran === "16:9" ? 1920 : 1080;
  const h = oran === "9:16" ? 1920 : 1080;
  $$(".telefon").forEach((k) => {
    k.classList.toggle("oran-16x9", oran === "16:9");
    k.classList.toggle("oran-1x1", oran === "1:1");
    const ifr = $("iframe", k);
    if (ifr && k.clientWidth) {
      ifr.style.width = `${w}px`;
      ifr.style.height = `${h}px`;
      ifr.style.transform = `scale(${k.clientWidth / w})`;
    }
  });
}
const _telIzleyici = new ResizeObserver(kareOlcekle);
$$(".telefon").forEach((k) => _telIzleyici.observe(k));
$("#kare-yenile").addEventListener("click", () => { kareSira++; kareGuncelle(); });

function senaryo() {
  return {
    mod: D.mod === "serbest" ? "maskot" : D.mod,
    varsayilan_motor: D.varsayilanMotor,
    hiz_modu: D.hizModu || "dengeli",
    wan_turbo: turboAcik(),
    maskot: D.maskot,
    konu: D.konu,
    sahneler: D.sahneler.map((s) => ({ ...s, motor: etkinMotor(s) })),
    gorunum: gorunum(),
    ses: D.ses,
    muzik: D.muzik,
    muzik_seviye: D.muzikSeviye,
    telaffuz: D.telaffuz,
  };
}

$("#tum-onizle").addEventListener("click", async (e) => {
  if (e.target.closest(".soru-ic")) return;
  const alan = $("#taslak-alan"), dugme = $("#tum-onizle");
  alan.hidden = false; alan.innerHTML = `<p class="yukleniyor">Sahneler çiziliyor, yaklaşık bir dakika…</p>`;
  dugme.disabled = true;
  try {
    const { id } = await api("/api/onizleme", senaryo());
    const is = await isBekle(id);
    if (is.durum !== "bitti") throw new Error(is.hata || "Önizleme yapılamadı.");
    alan.innerHTML = `<a href="${esc(is.sonuc.resim)}" target="_blank" rel="noopener"><img src="${esc(is.sonuc.resim)}?${Date.now()}" alt="Bütün sahnelerden birer kare"></a>`;
  } catch (err) { alan.innerHTML = `<div class="hata-kutu">${esc(err.message)}</div>`; }
  dugme.disabled = false;
});

// ── 3 · ses, görünüm ve sahne provası ────────────────────────────────────────────────────────────
const calar = $("#calar");
let calanDugme = null;
function cal(dugme, kaynak) {
  if (calanDugme === dugme && !calar.paused) { calar.pause(); return; }
  calar.src = kaynak; calar.play().catch(() => bildir("Ses çalınamadı.", true));
  calanDugme?.classList.remove("caliyor"); calanDugme = dugme; dugme.classList.add("caliyor");
}
["pause", "ended"].forEach((o) => calar.addEventListener(o, () => calanDugme?.classList.remove("caliyor")));
calar.addEventListener("play", () => calanDugme?.classList.add("caliyor"));

function cizSesler() {
  const sessizKart = `<div class="secim" role="button" tabindex="0" data-ses="yok" aria-pressed="${D.ses === "yok"}">
      <button class="cal" disabled aria-label="Sessiz">🔇</button>
      <span class="secim-ad">Anlatıcı sesi yok<small>Sessiz / sadece müzik + altyazı</small></span></div>`;
  // Aynı adlı İngilizce stil sesler kafa karıştırıyor: seçili değilse yalnız Detaylı modda görünür
  const grupAd = { "Türkçe stil": "Türkçe", "İngilizce stil": "İngilizce aksanlı", "Özel": "Senin sesin" };
  $("#sesler").innerHTML = sessizKart + D.bilgi.sesler.map((s) =>
    `<div class="secim${s.grup === "İngilizce stil" && s.etiket !== D.ses ? " detay" : ""}" role="button" tabindex="0" data-ses="${esc(s.etiket)}" aria-pressed="${s.etiket === D.ses}">
      <button class="cal" data-cal="${esc(s.ornek)}" aria-label="${esc(s.ad)} (${esc(grupAd[s.grup] || s.grup)}) sesini dinle">▶</button>
      <span class="secim-ad">${esc(s.ad)}<small>${esc(grupAd[s.grup] || s.grup)}</small></span></div>`).join("");
}
function cizMuzikler() {
  const kart = (ad, alt, secili, ornek, veri) => `<div class="secim" role="button" tabindex="0" ${veri} aria-pressed="${secili}">
      <button class="cal" ${ornek ? `data-cal="${esc(ornek)}"` : "disabled"} aria-label="${esc(ad)} dinle">${ornek ? "▶" : "–"}</button>
      <span class="secim-ad">${esc(ad)}<small>${esc(alt)}</small></span></div>`;
  let h = D.bilgi.muzikler.map((m) => kart(m.ad, m.ornek ? "60 sn örnek" : "videoda üretilir",
    D.muzik.tur === "hazir" && D.muzik.ad === m.ad, m.ornek, `data-muzik="${esc(m.ad)}"`)).join("");
  if (D.muzik.tur === "dosya") h += kart("Kendi müziğin", "yüklenen / üretilen", true, D.muzik.ornek, `data-muzik-kendi="1"`);
  h += kart("Müziksiz", "sadece anlatıcı", D.muzik.tur === "yok", null, `data-muzik-yok="1"`);
  $("#muzikler").innerHTML = h;
}
function cizTemalar() {
  $("#temalar").innerHTML = D.bilgi.temalar.map((t) => {
    const [zemin, kart, yazi, cizgi, vurgu, mavi] = t.renkler;
    return `<button type="button" class="tema" data-tema="${esc(t.ad)}" aria-pressed="${t.ad === D.tema}">
      <span class="tema-onizleme" style="--tz:${esc(zemin)};--tk:${esc(kart)};--ty:${esc(yazi)};--tc:${esc(cizgi)};--tv:${esc(vurgu)};--tm:${esc(mavi)}">
        <span class="tema-kart">Örnek <b>başlık</b></span>
        <span class="tema-altyazi">Altyazı <i>vurgusu</i></span>
        <span class="tema-maskot"></span>
      </span>
      ${esc(t.ad[0].toUpperCase() + t.ad.slice(1))}</button>`;
  }).join("");
  $("#altyazi-konum").value = D.altyaziKonum; $("#altyazi-boyut").value = D.altyaziBoyut;
  const boyutYazi = $("#altyazi-boyut-yazi"); if (boyutYazi) boyutYazi.textContent = `${D.altyaziBoyut} px`;
  if ($("#en-boy")) $("#en-boy").value = D.enBoy || "9:16";
  if ($("#altyazi-stil")) $("#altyazi-stil").value = D.altyaziStil || "kutu";
  if ($("#marka-yazi")) $("#marka-yazi").value = D.markaYazi || "";
  $("#maskot-konum").value = D.maskotKonum; $("#telaffuz").checked = D.telaffuz;
  $("#muzik-seviye").value = D.muzikSeviye; $("#seviye-yazi").textContent = Math.round(D.muzikSeviye * 100);
  $("#muzik-sifir-not").hidden = D.muzikSeviye > 0;
}
function secimTikla(kap, isle) {
  const f = (e) => {
    if (e.type === "keydown" && e.target.closest("button")) return;
    const c = e.target.closest("[data-cal]");
    if (c) { e.stopPropagation(); return cal(c, c.dataset.cal); }
    const kart = e.target.closest(".secim, .tema");
    if (kart && (e.type === "click" || e.key === "Enter" || e.key === " ")) { e.preventDefault(); isle(kart); kaydet(); }
  };
  kap.addEventListener("click", f); kap.addEventListener("keydown", f);
}
secimTikla($("#sesler"), (k) => {
  if (D.ses !== k.dataset.ses) {
    D.ses = k.dataset.ses;
    provaTemizle();
    D.sahneler.forEach((s) => { delete s.onayli_ses; delete s.onayli_ses_fp; delete s.olculenSure; });
  }
  cizSesler();
});
secimTikla($("#muzikler"), (k) => {
  if (k.dataset.muzik) D.muzik = { tur: "hazir", ad: k.dataset.muzik };
  else if (k.dataset.muzikYok) D.muzik = { tur: "yok" };
  cizMuzikler();
});
secimTikla($("#temalar"), (k) => {
  D.tema = k.dataset.tema;
  cizTemalar();
  document.dispatchEvent(new Event("gorunum-acildi"));
  provaGorunumTazele(true);
});
$("#altyazi-konum").addEventListener("change", (e) => { D.altyaziKonum = e.target.value; kaydet(); provaGorunumTazele(false); });
$("#altyazi-boyut").addEventListener("input", (e) => {
  D.altyaziBoyut = +e.target.value;
  const boyutYazi = $("#altyazi-boyut-yazi"); if (boyutYazi) boyutYazi.textContent = `${D.altyaziBoyut} px`;
  kaydet();
  provaGorunumTazele(false);
});
$("#maskot-konum").addEventListener("change", (e) => { D.maskotKonum = e.target.value; kaydet(); provaGorunumTazele(true); });
$("#telaffuz").addEventListener("change", (e) => { D.telaffuz = e.target.checked; kaydet(); });
$("#muzik-seviye").addEventListener("input", (e) => {
  D.muzikSeviye = Number(e.target.value);
  $("#seviye-yazi").textContent = Math.round(D.muzikSeviye * 100);
  $("#muzik-sifir-not").hidden = D.muzikSeviye > 0;
  kaydet();
});

let sonProvaSonuc = null;
let provaSira = 0, provaKareSira = 0;
function provaTemizle() {
  provaSira++;
  sonProvaSonuc = null;
  $("#prova-ses").pause();
  $("#prova-muzik").pause();
  $("#prova-alan").hidden = true;
  $("#prova-altyazi-katman").hidden = true;
  $("#prova-telaffuz-uyari").hidden = true;
  $("#prova-yeniden").hidden = true;
  $("#prova-onayla").hidden = true;
  $("#prova-durum").textContent = "";
  $("#prova-baslat").disabled = !D.sahneler.length;
  $("#prova-yeniden").disabled = false;
}
function cizProvaSecici() {
  const sec = $("#prova-sahne-sec");
  if (!sec) return;
  provaTemizle();
  sec.innerHTML = D.sahneler.map((s, i) => `<option value="${i}" ${i === D.secili ? "selected" : ""}>Sahne ${i + 1}: ${esc((s.metin || "").slice(0, 42))}</option>`).join("");
}
function provaKareYaz(html) {
  $("#prova-kare").srcdoc = html.replace("</style>", ".altyazi{display:none!important;}</style>");
}
function provaAltyaziGuncelle(zamanSn) {
  const katman = $("#prova-altyazi-katman");
  if (!katman) return;
  const gruplar = sonProvaSonuc?.gruplar || [];
  if (!gruplar.length) { katman.hidden = true; return; }
  // Final MP4 ve SRT ile birebir aynı kanonik grupları kullan
  const grp = gruplar.find((g) => zamanSn >= g.bas && zamanSn <= g.bit);
  if (!grp) { katman.hidden = true; return; }
  const kList = grp.kelimeler || [];
  let aktif = kList.findIndex((kw) => zamanSn >= kw.bas && zamanSn <= kw.bit);
  if (aktif < 0) aktif = 0;
  const icerik = kList.map((kw, j) => (j === aktif ? `<em>${esc(kw.w)}</em>` : esc(kw.w))).join(" ");
  const span = $("span", katman);
  span.innerHTML = icerik;
  const tel = $(".prova-telefon");
  const tabanW = D.enBoy === "16:9" ? 1920 : 1080;
  const olcek = tel ? tel.clientWidth / tabanW : 0.2;
  span.style.fontSize = `${Math.max(10, Math.round(D.altyaziBoyut * olcek))}px`;
  if (D.altyaziKonum === "ust") { katman.style.top = "6%"; katman.style.bottom = "auto"; }
  else if (D.altyaziKonum === "alt") { katman.style.top = "auto"; katman.style.bottom = "5%"; }
  else { katman.style.top = "44%"; katman.style.bottom = "auto"; }
  katman.hidden = false;
}
function provaGorunumTazele(kareYenile = false) {
  const alan = $("#prova-alan");
  if (!alan || alan.hidden) return;
  const sesEl = $("#prova-ses");
  if (sonProvaSonuc) {
    const t = sesEl && sesEl.currentTime > 0 ? sesEl.currentTime : ((sonProvaSonuc.gruplar?.[0]?.bas || 0) + 0.05);
    provaAltyaziGuncelle(t);
  }
  if (kareYenile && sonProvaSonuc) {
    const sonuc = sonProvaSonuc;
    const sira = ++provaKareSira;
    api("/api/kare", { mod: D.mod === "serbest" ? "maskot" : D.mod, maskot: D.maskot, sahne: sonuc.sahne, gorunum: gorunum() })
      .then((html) => {
        if (sonuc === sonProvaSonuc && sira === provaKareSira) provaKareYaz(html);
      })
      .catch(() => {});
  }
}
function provaMuzikKonumla(sesEl, muzEl) {
  if (!muzEl.src || D.muzikSeviye <= 0) return;
  const sure = muzEl.duration;
  if (Number.isFinite(sure) && sure > 0) {
    muzEl.currentTime = sesEl.currentTime % sure;
  } else {
    muzEl.currentTime = sesEl.currentTime;
  }
}
async function sahneProvaCalistir(yeniden = false) {
  const idx = Number($("#prova-sahne-sec").value || 0);
  const s = D.sahneler[idx];
  if (!s || !s.metin.trim()) return bildir("Seçili sahnenin metni boş.", true);
  provaTemizle();
  const sira = provaSira;
  const durum = $("#prova-durum"), uyari = $("#prova-telaffuz-uyari"), alan = $("#prova-alan");
  $("#prova-baslat").disabled = true; $("#prova-yeniden").disabled = true;
  durum.textContent = "Seçili sahne seslendiriliyor ve altyazı hizalanıyor (Wan/LTX çalıştırılmaz)…";
  uyari.hidden = true;
  try {
    const hizliProva = !($("#prova-tam-kalite")?.checked);
    const provaYanit = await api("/api/sahne-prova", {
      metin: s.metin, ses: D.ses, telaffuz: D.telaffuz && !hizliProva,
      altyazi_boyut: D.altyaziBoyut, yeniden, hizli: hizliProva,
    });
    if (sira !== provaSira) return;
    let sonuc = provaYanit.hazir ? provaYanit.sonuc : null;
    if (!sonuc) {
      const is = await isBekle(provaYanit.id);
      if (is.durum !== "bitti") throw new Error(is.hata || "Prova tamamlanamadı.");
      sonuc = is.sonuc;
    }
    if (sira !== provaSira) return;
    const kareHtml = await api("/api/kare", { mod: D.mod === "serbest" ? "maskot" : D.mod, maskot: D.maskot, sahne: s, gorunum: gorunum() });
    if (sira !== provaSira) return;
    sonProvaSonuc = { ...sonuc, idx, sahne: s };
    s.olculenSure = sonuc.sure_sn;
    // Iframe içindeki statik altyazıyı gizle ki canlı senkron altyazı katmanı tek başına görünsün
    provaKareYaz(kareHtml);
    $("#prova-metin-goster").textContent = s.metin;
    const sesEl = $("#prova-ses"), muzEl = $("#prova-muzik");
    sesEl.pause(); muzEl.pause();
    sesEl.src = sonuc.ses_url + "?" + Date.now();
    const muzikOrnek = D.muzik.tur === "dosya" ? D.muzik.ornek
      : (D.muzik.tur === "hazir" ? D.bilgi.muzikler.find((m) => m.ad === D.muzik.ad)?.ornek : null);
    if (D.muzikSeviye > 0 && muzikOrnek) {
      muzEl.src = muzikOrnek;
      muzEl.loop = true;
      muzEl.volume = D.muzikSeviye;
      sesEl.onplay = () => { provaMuzikKonumla(sesEl, muzEl); muzEl.play().catch(() => {}); };
      sesEl.onpause = () => muzEl.pause();
      sesEl.onended = () => { muzEl.pause(); provaAltyaziGuncelle(sesEl.duration || 0); };
      sesEl.onseeked = () => { provaMuzikKonumla(sesEl, muzEl); provaAltyaziGuncelle(sesEl.currentTime); };
    } else {
      muzEl.removeAttribute("src"); muzEl.load();
      sesEl.onplay = null;
      sesEl.onpause = null;
      sesEl.onended = () => provaAltyaziGuncelle(sesEl.duration || 0);
      sesEl.onseeked = () => provaAltyaziGuncelle(sesEl.currentTime);
    }
    sesEl.ontimeupdate = () => provaAltyaziGuncelle(sesEl.currentTime);
    $("#prova-bilgi").textContent = `Ölçülen süre: ${sonuc.sure_sn} sn · Müzik seviyesi: ${Math.round(D.muzikSeviye * 100)}`
      + (D.muzikSeviye <= 0 ? " (fon müziği kapalı)" : "")
      + (s.onayli_ses_fp === sonuc.ses_fp ? " · Final için onaylı" : "");
    const tel = sonuc.telaffuz || {};
    if (tel.supheli || (tel.eksik && tel.eksik.length)) {
      uyari.textContent = `Sahne ${idx + 1} telaffuz uyarısı (%${Math.round((tel.oran || 0) * 100)}): şüpheli sözcükler → ${(tel.eksik || []).join(", ")}. Yeniden seslendirebilir veya bu sesi onaylayabilirsin.`;
      uyari.hidden = false;
    }
    alan.hidden = false;
    kareOlcekle();
    provaAltyaziGuncelle(0);
    $("#prova-yeniden").hidden = false;
    $("#prova-onayla").hidden = false;
    durum.textContent = "Prova hazır. Oynat/durdur/sar sırasında altyazı ve fon müziği anlatıcı sesiyle senkron kalır.";
    kaydet();
  } catch (err) {
    if (sira === provaSira) { durum.textContent = err.message; bildir(err.message, true); }
  } finally {
    if (sira === provaSira) {
      $("#prova-baslat").disabled = false;
      $("#prova-yeniden").disabled = false;
    }
  }
}
$("#prova-baslat").addEventListener("click", () => sahneProvaCalistir(false));
$("#prova-sahne-sec").addEventListener("change", provaTemizle);
$("#prova-yeniden").addEventListener("click", () => sahneProvaCalistir(true));
$("#prova-onayla").addEventListener("click", () => {
  if (!sonProvaSonuc) return;
  const s = D.sahneler[sonProvaSonuc.idx];
  if (s !== sonProvaSonuc.sahne || String(sonProvaSonuc.idx) !== $("#prova-sahne-sec").value) return;
  s.onayli_ses = sonProvaSonuc.ses_yol;
  s.onayli_ses_fp = sonProvaSonuc.ses_fp;
  s.olculenSure = sonProvaSonuc.sure_sn;
  kaydet();
  bildir(`Sahne ${sonProvaSonuc.idx + 1} sesi onaylandı; final üretimde tekrar kullanılacak.`);
});

async function uzunIs(dugme, durumAlan, yol, govde, mesaj) {
  dugme.disabled = true; durumAlan.className = "not yukleniyor"; durumAlan.textContent = mesaj;
  try {
    const { id } = await api(yol, govde);
    const is = await isBekle(id);
    if (is.durum !== "bitti") throw new Error(is.hata || "İşlem tamamlanamadı.");
    durumAlan.className = "not"; durumAlan.textContent = "Hazır.";
    return is.sonuc;
  } catch (err) { durumAlan.className = "not"; durumAlan.textContent = err.message; bildir(err.message, true); }
  finally { dugme.disabled = false; }
}
$("#ses-tasarla").addEventListener("click", async () => {
  const r = await uzunIs($("#ses-tasarla"), $("#ses-durum"), "/api/ses-tasarla",
    { tarif: $("#ses-tarif").value, ad: $("#ses-ad").value }, "Ses tasarlanıyor, yaklaşık bir dakika…");
  if (!r) return;
  D.bilgi.sesler = r.sesler; D.ses = r.etiket; cizSesler(); kaydet();
  const d = $(`[data-ses="${CSS.escape(r.etiket)}"] .cal`); if (d) cal(d, r.ornek);
});
$("#muzik-uret").addEventListener("click", async () => {
  const r = await uzunIs($("#muzik-uret"), $("#muzik-durum"), "/api/muzik-uret", { tarif: $("#muzik-tarif").value },
    "Müzik üretiliyor, yaklaşık bir dakika…");
  if (!r) return;
  D.muzik = { tur: "dosya", yol: r.yol, ornek: r.ornek }; cizMuzikler(); kaydet();
});
$("#muzik-dosya").addEventListener("change", async (e) => {
  if (!e.target.files[0]) return;
  const fd = new FormData(); fd.append("dosya", e.target.files[0]);
  try {
    const r = await api("/api/yukle", fd);
    D.muzik = { tur: "dosya", yol: r.yol, ornek: r.url }; cizMuzikler(); kaydet(); bildir("Müzik yüklendi.");
  } catch (err) { bildir(err.message, true); }
});

// ── 4 · üret ─────────────────────────────────────────────────────────────────────────────────────

function planGovdesi(islemTuru, projeKlasor, yenidenSahne) {
  const etkinTur = islemTuru || (D.sonProjeKlasor ? D.islemTuru : "yeni");
  const etkinKlasor = etkinTur === "yeni" ? null : (projeKlasor || D.sonProjeKlasor || null);
  return {
    ...senaryo(),
    islem_turu: etkinTur,
    proje_klasor: etkinKlasor,
    cikti_kok: (D.ciktiKok || "").trim() || null,
    proje_klasor_adi: (D.projeKlasorAdi || "").trim() || null,
    yeniden_dene_sahne: etkinTur === "sahne_yeniden_dene" ? yenidenSahne : null,
  };
}

function planiEkranaCiz(plan) {
  const ozet = $("#ozet"), uyari = $("#uret-uyari"), dugme = $("#uret");
  D.sonPlan = plan;
  const ses = D.bilgi.sesler.find((s) => s.etiket === D.ses);
  const sahneSatirlari = plan.sahneler.map((sp) => `
    <li><strong>Sahne ${sp.no}:</strong> ${esc(sadeAd(sp.etiket))}${sp.tahmini_maliyet_usd > 0 ? ` <span class="durum-rozet bulut">~$${sp.tahmini_maliyet_usd.toFixed(2)}</span>` : ""}
      ${sp.gerekce ? `<br><small>Durum: ${esc(sp.gerekce)}</small>` : ""}
      ${sp.yeni.length ? `<br><small>Yeni üretilecek: ${esc(sadeAd(sp.yeni.join(", ")))}</small>` : ""}
      ${sp.tekrar.length ? `<br><small>Tekrar kullanılacak: ${esc(sadeAd(sp.tekrar.join(", ")))}</small>` : ""}
    </li>`).join("");
  const maliyetBlok = plan.toplam_maliyet_usd > 0
    ? `<div class="maliyet-kutu"><strong>Tahmini Bulut API Maliyeti: ~$${plan.toplam_maliyet_usd.toFixed(2)} USD</strong> (yalnız seçili bulut sahneleri için; yerel motorlar ücretsizdir).</div>`
    : "";
  const baglamSecici = D.sonProjeKlasor ? `
    <div class="proje-baglam" role="radiogroup" aria-label="Üretim bağlamı">
      <label><input type="radio" name="islem-turu" value="guncelle" ${plan.islem_turu === "guncelle" ? "checked" : ""}>
        <span>Mevcut projedeki değişiklikleri üret (değişmeyen sahneleri koru)</span></label>
      <label><input type="radio" name="islem-turu" value="yeni" ${plan.islem_turu === "yeni" ? "checked" : ""}>
        <span>Yeni video projesi olarak sıfırdan oluştur (önceki çıktıyı koru)</span></label>
    </div>` : "";
  ozet.innerHTML = `<h2>Bu videoda ne çalışacak?</h2>
    ${baglamSecici}
    <dl>
      <dt>Konu</dt><dd>${esc(D.konu || "—")}</dd>
      <dt>Üretim türü</dt><dd>${MOD_ADLARI[plan.mod]} ${plan.mod !== "maskot" ? `(varsayılan: ${esc(plan.varsayilan_motor)})` : ""}</dd>
      <dt>Anlatıcı</dt><dd>${D.ses === "yok" ? "Anlatıcı sesi yok (sessiz)" : esc(ses ? ses.ad : "—")}</dd>
      <dt>Müzik</dt><dd>${esc(sadeAd(plan.muzik_ozet))}</dd>
      <dt>Süre tahmini</dt><dd>${esc(plan.tahmin.aciklama)}</dd>
    </dl>
    ${maliyetBlok}
    <h3>Sahne planı</h3>
    <ol class="plan-liste">${sahneSatirlari}</ol>
    ${plan.uyarilar.length ? `<div class="uyari">${plan.uyarilar.map(esc).join("<br>")}</div>` : ""}
    <div class="satir"><button class="yazi-dugme" data-git="2">Kurguyu düzenle</button><button class="yazi-dugme" data-git="3">Sesi değiştir</button></div>`;
  dugme.disabled = !!plan.engeller.length;
  dugme.textContent = plan.islem_turu === "guncelle" ? "🎬 Değişiklikleri üret" : "🎬 Yeni video üret";
  uyari.innerHTML = plan.engeller.length ? plan.engeller.map(esc).join("<br>") : "";
}

$("#ozet").addEventListener("change", (e) => {
  if (!e.target.matches('input[name="islem-turu"]')) return;
  D.islemTuru = e.target.value;
  kaydet();
  cizOzet();
});

async function cizOzet() {
  planGecersizKil();
  const sira = planSira;
  const ozet = $("#ozet"), dugme = $("#uret");
  dugme.disabled = true;
  ozet.innerHTML = `<h2>Bu videoda ne çalışacak?</h2><p class="not">Sunucu planı hesaplanıyor…</p>`;
  try {
    const govde = planGovdesi(null, null, null);
    const plan = await api("/api/plan", govde);
    if (sira !== planSira) return; // eski yavaş yanıt yeni özeti ezmesin
    planiEkranaCiz(plan);
    return plan;
  } catch (err) {
    if (sira !== planSira) return;
    ozet.innerHTML = `<h2>Bu videoda ne çalışacak?</h2><div class="hata-kutu">${esc(err.message)}</div>`;
    dugme.disabled = true;
  }
}

const DURUM_SINIF = {
  bekliyor: "",
  calisiyor: "suruyor",
  tamamlandi: "bitti",
  onbellek: "onbellek",
  atlandi: "atlandi",
  hata: "hata",
};
const DURUM_ETIKET = {
  bekliyor: "Bekliyor",
  calisiyor: "Çalışıyor",
  tamamlandi: "Tamamlandı",
  onbellek: "Önbellekten kullanıldı",
  atlandi: "Atlandı",
  hata: "Hata",
};

// Ham motor adları yalnız Detaylı modda görünür
const sadeAd = (t) => document.body.classList.contains("detayli") ? (t || "")
  : String(t || "").replace(/\s*\((FLUX|VoxCPM2?|Whisper|HyperFrames|ACE-Step|Wan[^)]*)\)/g, "");
// Plan tahmininden toplam yüzde ve kalan süre (tahmin yoksa null)
function toplamIlerleme(gecenSn, tahminiSn, bitti) {
  if (bitti) return { yuzde: 100, kalanSn: 0 };
  if (!tahminiSn || tahminiSn <= 0) return null;
  return { yuzde: Math.min(99, Math.round((gecenSn / tahminiSn) * 100)), kalanSn: Math.max(0, Math.round(tahminiSn - gecenSn)) };
}
const SEKME_BASLIK = document.title;
function asamaCiz(is) {
  if (!is) {
    $("#uretim-ilerleme").removeAttribute("value");
    $("#bitis-tahmini").textContent = "Üretim başlatılıyor…";
    $("#gecen").textContent = "";
    return;
  }
  const liste = is.asama_durumlari || [];
  $("#asamalar").innerHTML = liste.map((a) => {
    const sinif = DURUM_SINIF[a.durum] ?? "";
    const etiket = DURUM_ETIKET[a.durum] || a.durum;
    const ek = a.gerekce ? ` · ${esc(a.gerekce)}` : "";
    return `<li class="${sinif}"><span>${esc(sadeAd(a.ad))} <small class="not">(${esc(etiket)}${ek})</small></span></li>`;
  }).join("");

  const bar = $("#uretim-ilerleme"), bitis = $("#bitis-tahmini");
  if (typeof is.olculmus_yuzde === "number") {
    bar.value = is.olculmus_yuzde;
  } else if (is.durum === "bitti") {
    bar.value = 100;
  } else {
    bar.removeAttribute("value");
  }

  const sahneBilgi = is.sahne_no && is.toplam_sahne ? ` · Sahne ${is.sahne_no}/${is.toplam_sahne}` : "";
  const motorBilgi = is.motor && document.body.classList.contains("detayli") ? ` · Motor: ${is.motor}` : "";
  const yuzdeBilgi = typeof is.olculmus_yuzde === "number" ? ` · bu adım %${is.olculmus_yuzde}` : "";
  const s = is.gecen_sn || 0;
  const toplam = toplamIlerleme(s, D.sonPlan?.tahmin?.tahmini_sn, is.durum === "bitti");
  const kalanBilgi = toplam && toplam.kalanSn > 0 ? ` · Kalan ~${Math.max(1, Math.round(toplam.kalanSn / 60))} dk` : "";
  bitis.textContent = sadeAd(is.asama_aciklama || "İşleniyor…") + sahneBilgi + motorBilgi + yuzdeBilgi
    + (toplam ? ` · Toplam %${toplam.yuzde}` : "") + kalanBilgi;
  const basParca = [toplam ? `%${toplam.yuzde}` : (typeof is.olculmus_yuzde === "number" ? `%${is.olculmus_yuzde}` : ""),
    is.sahne_no && is.toplam_sahne ? `Sahne ${is.sahne_no}/${is.toplam_sahne}` : ""].filter(Boolean).join(" · ");
  document.title = `${basParca || "Üretiliyor"} — ${SEKME_BASLIK}`;

  $("#gecen").textContent = `Geçen süre: ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  $("#gunluk").textContent = (is.log || []).slice(-80).join("\n");

  const galeri = $("#tamamlanan-klipler");
  const klipler = is.tamamlanan_klipler || [];
  if (klipler.length) {
    galeri.hidden = false;
    const mevcut = galeri.dataset.imza || "";
    const yeniImza = klipler.map((k) => `${k.sahne}:${k.url}:${k.onbellek}`).join("|");
    if (mevcut !== yeniImza) {
      galeri.dataset.imza = yeniImza;
      galeri.innerHTML = `<h3>Tamamlanan klipler (önizle)</h3><div class="klip-satir">` + klipler.map((k) =>
        `<div class="klip-kart"><small>Sahne ${k.sahne} · ${esc(k.motor)}${k.onbellek ? " (önbellekten)" : ""}</small>
          <video src="${esc(k.url)}" controls muted playsinline preload="metadata"></video></div>`).join("") + `</div>`;
    }
  }
}

// 5) Ham hata metnini sade "ne oldu / ne yapmalı" özetine çevirir
function hataOzeti(ham) {
  const h = String(ham || "");
  if (/out of memory|CUDA error|OutOfMemory|bellek taş/i.test(h))
    return { sade: "Ekran kartı belleği yetmedi. Ne yapmalı: “Daha hızlı” modu seç, diğer programları (oyun, tarayıcı sekmeleri) kapat ve kaldığı yerden devam et.", dugme: "devam" };
  if (/bulunamad|not found|No such file|model.*(eksik|yok)/i.test(h))
    return { sade: "Gerekli bir dosya ya da model eksik. Ne yapmalı: Motorlar penceresinden eksik bileşeni kontrol et.", dugme: "motorlar" };
  if (/bağlantı|connection|timed? ?out|zaman aşımı|HTTP \d/i.test(h))
    return { sade: "Bir bağlantı zaman aşımına uğradı. Ne yapmalı: internetini kontrol edip kaldığı yerden devam et.", dugme: "devam" };
  return { sade: "Bir adım hata verdi; tamamlanan sahneler korundu. Ne yapmalı: “Kaldığı yerden devam et”i dene, sorun sürerse ayrıntıyı kopyala.", dugme: "devam" };
}
function hataGoster(kutu, baslik, ham) {
  const o = hataOzeti(ham);
  kutu.innerHTML = `<p class="hata-sade">${esc(baslik)} ${esc(o.sade)}</p>`
    + (o.dugme === "motorlar" ? `<button type="button" class="dugme kucuk" data-hata-motorlar>Motorları aç</button>` : "")
    + (ham ? `<details><summary>Ayrıntı</summary><pre>${esc(ham)}</pre></details>` : "");
  $("[data-hata-motorlar]", kutu)?.addEventListener("click", () => window.ayarlariAc("motor"));
  kutu.hidden = false;
}

function uretGorunum(hal) {
  ["hazir", "suruyor", "bitti"].forEach((h) => ($(`#uret-${h}`).hidden = h !== hal));
}

function sonucuGoster(sonuc) {
  ciktiKaydet("proje", sonuc.video, sonuc.ad || "video.mp4");
  uretGorunum("bitti");
  $("#sonuc-video").src = sonuc.video; $("#indir").href = sonuc.video;
  $("#indir").download = sonuc.ad || "video.mp4";
  const oranEtiket = D.enBoy === "16:9" ? "Yatay 1920×1080 MP4" : (D.enBoy === "1:1" ? "Kare 1080×1080 MP4" : "Dikey 1080×1920 MP4");
  $("#sonuc-video").style.aspectRatio = D.enBoy === "16:9" ? "16 / 9" : (D.enBoy === "1:1" ? "1 / 1" : "9 / 16");
  $("#sonuc-bilgi").textContent = sonuc.sure_sn ? `Gerçek süre: ${sureYaz(sonuc.sure_sn)} · ${oranEtiket}` : oranEtiket;
  const altyazi = $("#altyazi-indir");
  altyazi.hidden = !sonuc.altyazi;
  if (sonuc.altyazi) altyazi.href = sonuc.altyazi; else altyazi.removeAttribute("href");
  $("#sonuc-yol").textContent = `Kaydedildi: ${sonuc.klasor}`;
  D.sonKlasor = sonuc.klasor; $("#klasor-ac").hidden = !sonuc.klasor;
  const telBox = $("#sonuc-telaffuz");
  const supheliler = (sonuc.parca_telaffuz || []).filter((t) => t.supheli);
  if (supheliler.length) {
    telBox.textContent = "Telaffuz uyarısı: " + supheliler.map((t) => `Sahne ${t.sahne} (${(t.eksik || []).join(", ")})`).join(" · ");
    telBox.hidden = false;
  } else { telBox.hidden = true; }
  const yt = sonuc.youtube;
  const ytKutu = $("#yt-paket");
  if (ytKutu) {
    if (yt && (yt.baslik || yt.aciklama)) {
      $("#yt-baslik").value = yt.baslik || "";
      $("#yt-aciklama").value = yt.aciklama || "";
      $("#yt-tur-rozet").textContent = yt.shorts ? "YouTube Shorts" : "YouTube Video";
      ytKutu.hidden = false;
    } else {
      ytKutu.hidden = true;
    }
  }
}

async function panoyaKopyala(metin, etiket) {
  if (!metin) return;
  try {
    await navigator.clipboard.writeText(metin);
    bildir(`${etiket} kopyalandı.`);
  } catch {
    bildir("Panoya kopyalanamadı, metni seçip Ctrl+C yapabilirsin.", true);
  }
}
$("#yt-baslik-kopyala")?.addEventListener("click", () => panoyaKopyala($("#yt-baslik")?.value, "Başlık"));
$("#yt-aciklama-kopyala")?.addEventListener("click", () => panoyaKopyala($("#yt-aciklama")?.value, "Açıklama"));

function kurtarmaDugmeleriniCiz(projeKlasor) {
  const alan = $("#kurtarma-alan");
  if (!projeKlasor) { alan.hidden = true; return; }
  alan.hidden = false;
  const sahneDugmeleri = D.sahneler.map((_, i) =>
    `<button type="button" class="dugme" data-yeniden-sahne="${i + 1}">${i + 1}. sahneyi yeniden dene</button>`).join("");
  alan.innerHTML = `<button type="button" class="dugme ana" data-devam-et="1">Kaldığı yerden devam et (tamamlananları koru)</button>${sahneDugmeleri}`;
}

$("#kurtarma-alan").addEventListener("click", (e) => {
  const d = e.target.closest("[data-yeniden-sahne]");
  if (d) { uretimBaslat("sahne_yeniden_dene", D.sonProjeKlasor, Number(d.dataset.yenidenSahne), null); return; }
  if (e.target.closest("[data-devam-et]")) { uretimBaslat("guncelle", D.sonProjeKlasor, null, null); }
});

async function uretimiIzle(id) {
  D.isId = id; uretGorunum("suruyor"); $("#uret-hata").hidden = true; $("#ag-uyari").hidden = true;
  $("#tamamlanan-klipler").hidden = true; $("#tamamlanan-klipler").dataset.imza = "";
  asamaCiz(null);
  try { localStorage.setItem(SAKLAMA + "-is", id); } catch { /* yok say */ }
  try {
    const is = await isBekle(id, (k) => {
      if (k.proje_klasor) { D.sonProjeKlasor = k.proje_klasor; D.islemTuru = "guncelle"; kaydet(); }
      asamaCiz(k);
    }, (agMsg) => {
      const a = $("#ag-uyari");
      a.textContent = agMsg; a.hidden = !agMsg;
    });
    if (is.proje_klasor) { D.sonProjeKlasor = is.proje_klasor; D.islemTuru = "guncelle"; kaydet(); }
    if (is.durum === "bitti") {
      sonucuGoster(is.sonuc);
      kurtarmaDugmeleriniCiz(null);
      bildir("Video hazır!");
      bitisBildir("Videon hazır!", true);
    } else {
      uretGorunum("hazir");
      const h = $("#uret-hata");
      if (is.durum === "iptal") { h.textContent = "Üretim durduruldu. Tamamlanan sahneler korundu."; h.hidden = false; }
      else hataGoster(h, `Üretim “${sadeAd(is.asama_aciklama || is.asama || "bilinmeyen")}” adımında durdu.`, is.hata || "");
      kurtarmaDugmeleriniCiz(D.sonProjeKlasor);
      bitisBildir(is.durum === "iptal" ? "Üretim durduruldu." : "Üretim hata verdi.", false);
    }
  } catch (err) {
    uretGorunum("hazir"); bildir(err.message, true);
  }
  try { localStorage.removeItem(SAKLAMA + "-is"); } catch { /* yok say */ }
  D.isId = null; D.bilgi.mesgul = false; cizOzet();
  document.title = SEKME_BASLIK;
}

// Bitince tarayıcı bildirimi + kısa ses (sekme arka plandaysa da duyulsun)
function bitisBildir(metin, basarili) {
  try {
    const ctx = new AudioContext(), o = ctx.createOscillator(), g = ctx.createGain();
    o.frequency.value = basarili ? 880 : 330; g.gain.value = 0.08;
    o.connect(g).connect(ctx.destination); o.start(); o.stop(ctx.currentTime + 0.25);
  } catch { /* ses yok */ }
  if (document.hidden && "Notification" in window && Notification.permission === "granted")
    new Notification("Maskot Stüdyo", { body: metin });
}

async function uretimBaslat(islemTuru, projeKlasor, yenidenSahne, beklenenImza, butceOnay = false) {
  const dugme = $("#uret");
  dugme.disabled = true;
  try {
    const govde = planGovdesi(islemTuru, projeKlasor, yenidenSahne);
    if (beklenenImza) govde.beklenen_plan_imza = beklenenImza;
    if (butceOnay) govde.butce_onay = true;
    const { id } = await api("/api/uret", govde);
    uretimiIzle(id);
  } catch (err) {
    if (err.status === 409 && err.veri?.butce_asimi && !butceOnay) {
      const p = err.veri.plan;
      if (window.confirm(`${err.message}\n\nYine de üretilsin mi? (Tahmini tutardır; bulut servisi ayrıca ücret keser.)`)) {
        return uretimBaslat(p.islem_turu, p.proje_klasor, p.yeniden_dene_sahne, p.plan_imza, true);
      }
      dugme.disabled = false;
      return;
    }
    if (err.status === 409 && err.veri?.plan) {
      planiEkranaCiz(err.veri.plan);
      bildir(err.message, true);
      return;
    }
    bildir(err.message, true);
    cizOzet();
  }
}

$("#hiz-secici").addEventListener("click", (e) => {
  const d = e.target.closest("[data-hiz]");
  if (!d) return;
  D.hizModu = d.dataset.hiz;
  $$("[data-hiz]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.hiz === D.hizModu)));
  kaydet();
  cizOzet();
});

$("#uret").addEventListener("click", () => {
  const p = D.sonPlan;
  if (!p || p.engeller.length) { cizOzet(); return; }
  if ("Notification" in window && Notification.permission === "default") Notification.requestPermission().catch(() => {});
  uretimBaslat(p.islem_turu, p.proje_klasor, p.yeniden_dene_sahne, p.plan_imza);
});
$("#iptal").addEventListener("click", async () => {
  if (!window.confirm("Üretim durdurulsun mu? Tamamlanan sahneler korunur, sonra kaldığı yerden devam edebilirsin.")) return;
  await api("/api/iptal", {}); bildir("Durduruluyor…");
});
$("#klasor-ac").addEventListener("click", async () => {
  try { await api("/api/klasor-ac", { klasor: D.sonKlasor }); } catch (err) { bildir(err.message, true); }
});
$("#yeni-video").addEventListener("click", () => { uretGorunum("hazir"); adimaGit(2); });
$("#ayni-formatta").addEventListener("click", async () => {
  try {
    const r = await api(`/api/kuyruk/oner?konu=${encodeURIComponent(D.konu || "")}`);
    D.arac = "toplu"; adimaGit(5);
    $("#toplu-konular").value = r.konular.join("\n");
    $("#toplu-konular").focus();
    bildir("Konuları düzenle, sonra 'Sıraya al ve başlat'a bas. Videolar şu anki ayarlarla üretilir.");
  } catch (err) { bildir(err.message, true); }
});

let etiketSayac = 0;
function etiketleriAyir(kok) {
  const liste = [...(kok.matches?.("label:has(.soru)") ? [kok] : []), ...(kok.querySelectorAll?.("label:has(.soru)") || [])];
  for (const l of liste) {
    const alan = l.querySelector("input, select, textarea");
    const div = document.createElement("div");
    for (const a of l.attributes) div.setAttribute(a.name, a.value);
    div.append(...l.childNodes);
    l.replaceWith(div);
    const et = div.querySelector(".etiket"), soru = div.querySelector(".soru");
    if (!alan || !et || !et.contains(soru)) continue;
    if (!alan.id) alan.id = `alan-${++etiketSayac}`;
    const yeni = document.createElement("label");
    yeni.htmlFor = alan.id;
    yeni.append(...[...et.childNodes].filter((n) => n !== soru));
    et.prepend(yeni);
  }
}
etiketleriAyir(document);
new MutationObserver((kayitlar) => kayitlar.forEach((k) => k.addedNodes.forEach((n) => n.nodeType === 1 && etiketleriAyir(n))))
  .observe(document.body, { childList: true, subtree: true });

// ── yardım baloncukları, detaylı mod ve rehber ───────────────────────────────────────────────────
const baloncuk = $("#baloncuk");
let baloncukSahibi = null;
document.addEventListener("click", (e) => {
  const s = e.target.closest(".soru, .soru-ic");
  if (s) {
    e.preventDefault(); e.stopPropagation();
    if (baloncukSahibi === s && !baloncuk.hidden) { baloncukKapat(); return; }
    const [b, m, link] = YARDIM[s.dataset.yardim] || ["Yardım", ""];
    $("h4", baloncuk).textContent = b; $("p", baloncuk).textContent = m;
    if (link) {
      const a = document.createElement("a");
      a.href = link; a.target = "_blank"; a.rel = "noopener noreferrer"; a.textContent = " Anahtar alma sayfasını aç ↗";
      $("p", baloncuk).append(a);
    }
    baloncukSahibi?.setAttribute("aria-expanded", "false");
    baloncuk.hidden = false; baloncukSahibi = s; s.setAttribute("aria-expanded", "true");
    const r = s.getBoundingClientRect(), g = baloncuk.offsetWidth;
    baloncuk.style.left = `${Math.max(12, Math.min(window.scrollX + r.left - 12, window.scrollX + innerWidth - g - 12))}px`;
    baloncuk.style.top = `${window.scrollY + r.bottom + 8}px`;
    return;
  }
  if (!e.target.closest("#baloncuk") && !baloncuk.hidden) baloncukKapat();
  const git = e.target.closest("[data-git]");
  if (git) adimaGit(+git.dataset.git);
}, true);
function baloncukKapat() { baloncuk.hidden = true; baloncukSahibi?.setAttribute("aria-expanded", "false"); }
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !baloncuk.hidden) { baloncukKapat(); baloncukSahibi?.focus(); }
  if ((e.key === "Enter" || e.key === " ") && e.target.matches(".soru-ic")) e.target.click();
});
$$(".adim").forEach((a) => a.addEventListener("click", () => adimaGit(+a.dataset.adim)));
function detayCiz(acik) {
  document.body.classList.toggle("detayli", acik);
  $("#detay-modu").checked = acik;
  $("#detay-kisayol").setAttribute("aria-pressed", String(acik));
}
function detaySec(acik) {
  detayCiz(acik);
  try { localStorage.setItem(SAKLAMA + "-detay", acik ? "1" : ""); } catch { /* yok say */ }
  cizMotorlar(); if (D.adim === 2) cizSahneler();
}
$("#detay-modu").addEventListener("change", e => detaySec(e.target.checked));
$("#detay-kisayol").addEventListener("click", () => detaySec(!$("#detay-modu").checked));
$("#hizli-duzenle").addEventListener("click", () => { detaySec(true); adimaGit(1); });

// ── ilk açılış sihirbazı ────────────────────────────────────────────────────────────────────────
function kurulumGorulduYaz() { try { localStorage.setItem(SAKLAMA + "-kurulum", "1"); } catch { /* yok say */ } }
const secilenProfil = () => $('input[name="kurulum-profil"]:checked')?.value || "Karma";
function profilUygula() {
  const o = D.bilgi?.profil_onerileri?.[secilenProfil()];
  if (!o) return;
  D.mod = o.mod; D.varsayilanMotor = o.motor; D.llmSaglayici = o.saglayici; D.llmModel = o.llm_model || "";
  api("/api/ayarlar", { studyo: { ses_motoru: o.ses === "gemini" ? "gemini" : "" } }).catch((err) => bildir(err.message, true));
  D.sahneler.forEach((s) => { if (!s.motorOzel && !s.klip) s.motor = D.varsayilanMotor; });
  modCiz(); llmSecicileriDoldur(); kaydet();
}
function profilOzetiCiz() {
  const o = D.bilgi?.profil_onerileri?.[secilenProfil()];
  const md = D.bilgi?.motor_durumlari || {}, sg = D.bilgi?.llm_saglayicilari || {};
  if (o) $("#kurulum-profil-ozet").textContent =
    `Bu seçimle: ${MOD_ADLARI[o.mod]} · video motoru ${md[o.motor]?.ad || o.motor} · metin yazarı ${sg[o.saglayici]?.etiket || o.saglayici}${o.llm_model ? ` (${o.llm_model})` : ""} · anlatıcı sesi ${o.ses === "gemini" ? "Gemini (bulut)" : "yerel VoxCPM2"}.`;
}
async function kurulumAc() {
  const don = D.bilgi?.donanim || {};
  $("#kurulum-donanim").innerHTML = `
    <div class="ortam-kart"><small>Ekran kartı</small><strong>${esc(don.gpu_ad || "Bulunamadı")}</strong><small>${don.vram_gb || 0} GB bellek</small></div>
    <div class="ortam-kart"><small>Bellek (RAM)</small><strong>${don.ram_gb || 0} GB</strong><small>${esc(don.etiket || "")}</small></div>`;
  const bulutlar = Object.entries(D.bilgi?.llm_saglayicilari || {}).filter(([, v]) => v.anahtar_gerekli);
  $("#kurulum-anahtar-saglayici").innerHTML = bulutlar.map(([ad, v]) => `<option value="${esc(ad)}">${esc(v.etiket)}</option>`).join("");
  $("#kurulum-anahtar").value = ""; $("#kurulum-anahtar-sonuc").textContent = "";
  profilOzetiCiz();
  if (!$("#kurulum").open) $("#kurulum").showModal();
  try {
    const o = await api("/api/ortam/ozet");
    $("#kurulum-modeller").innerHTML = (o.bilesenler || []).map((b) => `
      <div class="modal-satir"><div class="modal-satir-bilgi"><strong>${esc(b.ad)}</strong><small>${esc(b.uyum || "")}</small></div>
        <span class="durum-rozet ${b.kurulu ? "hazir" : "uyari"}">${b.kurulu ? `✓ Kurulu · ${b.boyut_gb} GB` : "Eksik"}</span></div>`).join("")
      + `<p class="not">Toplam ${o.toplam_model_gb} GB model kurulu.</p>`;
  } catch (err) { $("#kurulum-modeller").textContent = `Modeller taranamadı: ${err.message}`; }
}
async function kurulumBitir() {
  const anahtar = $("#kurulum-anahtar").value.trim();
  if (anahtar) {
    const ad = $("#kurulum-anahtar-saglayici").value;
    const env = D.bilgi.llm_saglayicilari[ad]?.anahtar;
    try { await api("/api/ayarlar", { anahtarlar: { [env]: anahtar }, uc_noktalar: {} }); D.bilgi = await api("/api/bilgi"); }
    catch (err) { bildir(err.message, true); return false; }
  }
  profilUygula(); kurulumGorulduYaz();
  if ($("#kurulum").open) $("#kurulum").close();
  return true;
}
$("#kurulum").addEventListener("cancel", kurulumGorulduYaz); // Escape'i tarayıcı kapatır
$("#kurulum").addEventListener("change", (e) => { if (e.target.name === "kurulum-profil") profilOzetiCiz(); });
$("#kurulum-atla").addEventListener("click", () => { kurulumGorulduYaz(); $("#kurulum").close(); });
$("#kurulum-bitir").addEventListener("click", async () => { if (await kurulumBitir()) bildir("Ayarlar kaydedildi. Konunu yazıp başlayabilirsin."); });
$("#kurulum-ornek").addEventListener("click", async () => {
  if (!(await kurulumBitir())) return;
  ornekKurgu(); D.konu = D.bilgi.ornek.konu; D.kurguKonu = D.konu; D.sonProjeKlasor = null; D.islemTuru = "yeni";
  $("#konu").value = D.konu; kaydet();
  adimaGit(4); uretimBaslat("yeni", null, null, null);
});
$("#kurulum-anahtar-test").addEventListener("click", async () => {
  const sonuc = $("#kurulum-anahtar-sonuc"), anahtar = $("#kurulum-anahtar").value.trim();
  if (!anahtar) { sonuc.textContent = "Önce anahtarı yapıştır."; return; }
  sonuc.textContent = "Test ediliyor…";
  try {
    const r = await api("/api/ayarlar/test", { saglayici: $("#kurulum-anahtar-saglayici").value, api_anahtari: anahtar });
    sonuc.textContent = (r.tamam ? "✓ " : "✗ ") + r.mesaj;
  } catch (err) { sonuc.textContent = "✗ " + err.message; }
});

// ── hızlı yol (tek ekran) ve araçlar ────────────────────────────────────────────────────────────
$("#hizli-sure").addEventListener("input", (e) => {
  const sure = e.target.valueAsNumber;
  if (!Number.isSafeInteger(sure) || sure < 1) return;
  D.hedefSure = sure;
  $("#kurgu-hedef-sure").value = sure;
  kaydet();
});
$("#hizli-konu").addEventListener("input", (e) => { D.konu = e.target.value; $("#konu").value = D.konu; kaydet(); });
$$("[data-hizli-mod]").forEach((d) => d.addEventListener("click", () => modSec(d.dataset.hizliMod)));
$("#menu-olustur").addEventListener("click", () => adimaGit(0));
$("#hizli-olustur").addEventListener("click", async () => {
  const dugme = $("#hizli-olustur"), durum = $("#hizli-durum");
  D.konu = $("#hizli-konu").value.trim(); $("#konu").value = D.konu;
  if (!D.konu) { durum.textContent = "Önce videonun konusunu yaz."; $("#hizli-konu").focus(); return; }
  if (!$("#hizli-sure").reportValidity() || !$("#hizli-sure").value) {
    durum.textContent = "Video süresini saniye olarak gir."; $("#hizli-sure").focus(); return;
  }
  if (D.isId) { durum.textContent = "Bir video üretiliyor. Üretim ekranından takip edebilirsin."; adimaGit(4); return; }
  dugme.disabled = true;
  durum.textContent = "Kurgu hazırlanıyor…";
  try {
    const taslak = await kurguIstegiGonder("tumu");
    if (!taslak) { durum.textContent = $("#kurgu-ai-durum").textContent || "Kurgu hazırlanamadı."; return; }
    if (taslak.saglayici === "Sablon" || taslak.anlati_uyarilari?.length ||
        Object.keys(taslak.gorsel_uyarilar || {}).length) {
      const not = taslak.yedek_notu || "Taslakta gözden geçirilecek sahneler var.";
      adimaGit(2);
      $("#kurgu-ai-durum").textContent += ` ${not} Kurguyu kontrol edip Ses ve görünüm adımına geçebilirsin.`;
      return;
    }
    D.sonProjeKlasor = null; D.islemTuru = "yeni";
    const plan = await adimaGit(4);
    if (plan && plan === D.sonPlan && D.adim === 4 && !plan.engeller.length && !(plan.toplam_maliyet_usd > 0)) await uretimBaslat(plan.islem_turu, plan.proje_klasor, plan.yeniden_dene_sahne, plan.plan_imza);
  } catch (err) {
    durum.textContent = err.message;
    bildir(err.message, true);
  } finally { dugme.disabled = false; }
});

const CIKTI_ANAHTARI = SAKLAMA + "-ciktilar";
let atolyeReferans = null;
function ciktiListesi() {
  try { return JSON.parse(localStorage.getItem(CIKTI_ANAHTARI) || "[]"); }
  catch { return []; }
}
function ciktiKaydet(tur, url, ad) {
  if (!url || !/^\/(?:dosya|api\/dosya-dis)\//.test(url)) return;
  const yeni = {tur, url, ad, zaman: Date.now()};
  try { localStorage.setItem(CIKTI_ANAHTARI, JSON.stringify([yeni, ...ciktiListesi().filter(x => x.url !== url)].slice(0, 80))); }
  catch { /* Tarayıcı depolaması kapalı olabilir. */ }
  if (D.arac === "ciktilar") ciktiKutuphanesiCiz();
}
function ciktiKutuphanesiCiz() {
  const liste = ciktiListesi();
  $("#cikti-kutuphanesi").innerHTML = liste.length ? liste.map((s, i) => `<article class="ic-kutu">
    <strong>${esc(s.ad)}</strong><p class="not">${esc(({gorsel:"Görsel", video:"Klip", anlatim:"Anlatım", muzik:"Fon müziği", proje:"Video projesi"})[s.tur])} · ${esc(new Date(s.zaman).toLocaleString("tr-TR"))}</p>
    <div class="satir"><button class="dugme" type="button" data-cikti-onizle="${i}">Önizle</button>
    <a class="dugme" href="${esc(s.url)}" download="${esc(s.ad)}">İndir</a>
    ${s.tur === "gorsel" || s.tur === "video" || s.tur === "muzik" ? `<button class="dugme" data-cikti-aktar="${i}">${s.tur === "gorsel" ? "Klipte kullan" : s.tur === "muzik" ? "Projeye ekle" : "Seçili sahneye ekle"}</button>` : ""}</div>
  </article>`).join("") : '<p class="not">Tamamlanan dosyalar burada görünecek.</p>';
}
function atolyeReferansCiz() {
  $("#serbest-referans").hidden = $("#serbest-tur").value !== "video";
  $("#serbest-referans-durum").textContent = atolyeReferans ? `İlk kare hazır: ${atolyeReferans.ad}` : "İsteğe bağlı. Boş bırakırsan ilk kareyi seçtiğin model çizer.";
  $("#serbest-referans-kaldir").hidden = !atolyeReferans;
  const resim = $("#serbest-referans-resim");
  resim.hidden = !atolyeReferans?.url;
  if (atolyeReferans?.url) resim.src = atolyeReferans.url;
  else resim.removeAttribute("src");
}
async function dosyaAktar(dosya, uc, ad) {
  const form = new FormData();
  form.append("dosya", dosya, ad);
  return api(uc, form);
}
async function ciktiAktar(s) {
  if (!s) return;
  const sahne = D.sahneler[D.secili];
  if (s.tur === "video" && (!sahne || D.mod === "maskot" || sahne.koru)) {
    throw new Error("Video veya karma modda düzenlenebilir bir sahne seç.");
  }
  if (s.tur === "video" && sahne.klip && !confirm("Seçili sahnenin mevcut klibi değiştirilsin mi?")) return;
  const yanit = await fetch(s.url);
  if (!yanit.ok) throw new Error("Çıktı dosyası bulunamadı.");
  const dosya = await yanit.blob();
  if (s.tur === "gorsel") {
    const r = await dosyaAktar(dosya, "/api/ilk-kare-yukle", s.ad);
    atolyeReferans = {...r, ad: s.ad};
    atolyeAc("serbest", "video"); atolyeReferansCiz();
    $("#serbest-ik-edit").value = "";
    $("#serbest-hr-edit").value = "Natural motion in the scene, steady camera.";
    $("#serbest-duzenle-alan").hidden = false;
    $("#serbest-hr-edit").focus();
  } else if (s.tur === "video") {
    const r = await dosyaAktar(dosya, "/api/klip-yukle", s.ad);
    if (D.sahneler[D.secili] !== sahne || sahne.koru) throw new Error("Seçili sahne değişti. Klip eklenmedi.");
    sahne.klip = r.yol; kaydet(); adimaGit(2);
  } else if (s.tur === "muzik") {
    const r = await dosyaAktar(dosya, "/api/yukle", s.ad);
    D.muzik = {tur:"dosya", yol:r.yol, ornek:r.url}; kaydet(); adimaGit(3);
  }
}
async function ciktiAktarDugmesi(btn, cikti) {
  btn.disabled = true;
  try { await ciktiAktar(cikti); }
  catch (err) { bildir(err.message, true); }
  finally { btn.disabled = false; }
}
$("#cikti-kutuphanesi").addEventListener("click", e => {
  const sec = e.target.closest("[data-cikti-onizle]");
  if (sec) {
    const cikti = ciktiListesi()[Number(sec.dataset.ciktiOnizle)];
    if (!cikti || !/^\/(?:dosya|api\/dosya-dis)\//.test(cikti.url)) return;
    const kutu = $("#cikti-canli");
    const baslik = document.createElement("h3");
    baslik.textContent = cikti.ad;
    const eleman = document.createElement(cikti.tur === "gorsel" ? "img" :
      ["muzik", "anlatim"].includes(cikti.tur) ? "audio" : "video");
    eleman.src = cikti.url;
    if (eleman.tagName === "IMG") eleman.alt = cikti.ad;
    else { eleman.controls = true; eleman.preload = "metadata"; eleman.playsInline = true; }
    kutu.replaceChildren(baslik, eleman);
    kutu.hidden = false;
    kutu.scrollIntoView({block:"nearest"});
    return;
  }
  const btn = e.target.closest("[data-cikti-aktar]");
  if (btn) ciktiAktarDugmesi(btn, ciktiListesi()[Number(btn.dataset.ciktiAktar)]);
});
$("#serbest-referans-dosya").addEventListener("change", async e => {
  const input = e.target, dosya = input.files[0];
  if (!dosya) return;
  input.disabled = true;
  try { atolyeReferans = {...await dosyaAktar(dosya, "/api/ilk-kare-yukle", dosya.name), ad:dosya.name}; atolyeReferansCiz(); }
  catch (err) { bildir(err.message, true); }
  finally { input.disabled = false; input.value = ""; }
});
$("#serbest-referans-kaldir").addEventListener("click", () => { atolyeReferans = null; atolyeReferansCiz(); });

const ARAC_ADLARI = { ciktilar:"Çıktı kütüphanesi", ses: "Ses Atölyesi", blender: "Blender 3B Stüdyo", serbest: "Prompt Atölyesi", maskot: "Yeni maskot tasarla",
  toplu: "Toplu üretim", shorts: "Uzun videodan Shorts", marka: "Marka kiti" };
function aracCiz() {
  $$("[data-arac-panel]").forEach((p) => (p.hidden = p.dataset.aracPanel !== D.arac));
  if (D.arac === "ciktilar") ciktiKutuphanesiCiz();
  if (D.arac === "serbest") atolyeReferansCiz();
  if (D.arac === "ses") {
    const sec = $("#atolye-ses-sec"), onceki = sec.value || D.ses;
    const sesler = (D.bilgi?.sesler || []).filter(s => s.etiket && !["yok", "__YOK__"].includes(s.etiket));
    sec.replaceChildren(...sesler.map(s => new Option(s.ad || s.etiket, s.etiket)));
    if (sesler.some(s => s.etiket === onceki)) sec.value = onceki;
    $("#atolye-anlatim button").disabled = !sesler.length;
  }
  if (D.arac === "toplu") topluYenile();
  if (D.arac === "marka") markaKitleriCiz();
  if (D.arac === "blender" && typeof window._blenderFormYenile === "function") window._blenderFormYenile();
}
function aracMenuKapat() { $("#araclar-menu").hidden = true; $("#araclar-ac").setAttribute("aria-expanded", "false"); }
$("#araclar-ac").addEventListener("click", () => {
  const ac = $("#araclar-menu").hidden;
  $("#araclar-menu").hidden = !ac; $("#araclar-ac").setAttribute("aria-expanded", String(ac));
  if (ac) $("#araclar-menu button").focus();
});
function atolyeAc(arac, tur) {
  if (tur) {
    const sec = $("#serbest-tur");
    if (sec.value !== tur) {
      sec.value = tur;
      sec.dispatchEvent(new Event("change"));
    }
  }
  D.arac = arac; aracMenuKapat(); adimaGit(5);
  const baslik = $(`[data-arac-panel="${arac}"] h2`);
  if (baslik) { baslik.tabIndex = -1; baslik.focus({ preventScroll: true }); }
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-atolye-ac], #araclar-menu [data-arac]");
  if (b) atolyeAc(b.dataset.atolyeAc || b.dataset.arac, b.dataset.atolyeTur);
});
function atolyeSesSonucu(tur, adres) {
  const kutu = $(`#atolye-${tur}-sonuc`);
  kutu.querySelector("audio").src = adres;
  kutu.querySelector("a").href = adres;
  kutu.hidden = false;
  ciktiKaydet(tur, adres, tur === "anlatim" ? "anlatim.wav" : "fon-muzigi.wav");
}
$("#atolye-anlatim").addEventListener("submit", async e => {
  e.preventDefault();
  const btn = e.submitter, durum = $("#atolye-anlatim-durum");
  btn.disabled = true; durum.textContent = "Anlatım üretiliyor…";
  try {
    const cevap = await api("/api/sahne-prova", {
      ses: $("#atolye-ses-sec").value, metin: $("#atolye-metin").value.trim(), hizli: false, telaffuz: false,
    });
    const is = cevap.hazir ? null : await isBekle(cevap.id);
    if (is && is.durum !== "bitti") throw new Error(is.hata || "Anlatım tamamlanamadı.");
    atolyeSesSonucu("anlatim", (cevap.sonuc || is.sonuc).ses_url);
    durum.textContent = "Anlatım hazır.";
  } catch (err) { durum.textContent = err.message; }
  finally { btn.disabled = false; }
});
$("#atolye-muzik").addEventListener("submit", async e => {
  e.preventDefault();
  const sonuc = await uzunIs(e.submitter, $("#atolye-muzik-durum"), "/api/muzik-uret",
    {tarif: $("#atolye-muzik-tarif").value.trim()}, "Fon müziği üretiliyor…");
  if (sonuc?.ornek) atolyeSesSonucu("muzik", sonuc.ornek);
});
$("#araclar-menu").addEventListener("keydown", (e) => {
  const d = $$("#araclar-menu button"), i = d.indexOf(document.activeElement);
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); d[(i + (e.key === "ArrowDown" ? 1 : d.length - 1)) % d.length].focus(); }
  if (e.key === "Escape") { aracMenuKapat(); $("#araclar-ac").focus(); }
});
document.addEventListener("click", (e) => { if (!e.target.closest(".menu-kap")) aracMenuKapat(); });

// ── tek "Yapay zekâ" ayarı: bütün seçiciler /api/bilgi'deki llm_saglayicilari'ndan dolar ─────────
function llmSecenekleri(sinif = "") {
  return Object.entries(D.bilgi?.llm_saglayicilari || {}).map(([ad, v]) =>
    `<option value="${esc(ad)}"${sinif ? ` class="${sinif}"` : ""}>${esc(v.etiket)}${v.anahtar_gerekli && !v.hazir ? " · anahtar yok" : ""}</option>`).join("");
}
function llmSecicileriDoldur() {
  const sg = D.bilgi?.llm_saglayicilari || {};
  if (!sg[D.llmSaglayici]) D.llmSaglayici = "Gemini";
  const ayardaki = `Ayardaki: ${sg[D.llmSaglayici]?.etiket || D.llmSaglayici}`;
  const doldur = (sel, html) => {
    const el = $(sel), eski = el.options.length ? el.value : null; // ilk dolumda ilk seçenek (Atölye: anahtarsız kurallar)
    el.innerHTML = html; el.value = [...el.options].some((o) => o.value === eski) ? eski : el.options[0].value;
  };
  doldur("#kurgu-saglayici", `<option value="">${esc(ayardaki)}</option>` + llmSecenekleri());
  doldur("#bl-llm", `<option value="">${esc(ayardaki)}</option>` + llmSecenekleri());
  doldur("#serbest-llm", `<option value="Kural">Hızlı kurallar (anahtarsız, anında)</option>
    <option value="Yerel">Yerel çeviri + kurallar (ücretsiz, ~40 sn, ekran kartı)</option>
    <option value="">Yapay zekâ ayarı (${esc(sg[D.llmSaglayici]?.etiket || D.llmSaglayici)})</option>` + llmSecenekleri("detay"));
  $("#ayar-llm-saglayici").innerHTML = llmSecenekleri();
  $("#ayar-llm-saglayici").value = D.llmSaglayici;
  $("#ayar-llm-model").value = D.llmModel || "";
  $("#ayar-llm-model").placeholder = `Ör. ${sg[D.llmSaglayici]?.varsayilan_model || ""}`;
  const s = sg[D.llmSaglayici];
  $("#ayar-llm-durum").textContent = !s ? "" : s.yerel ? "Bilgisayarındaki servis kullanılır; kapalıysa hazır şablonla başlanır."
    : s.hazir ? "✓ Anahtar kayıtlı."
    : "Anahtar yok: kurgu bilgisayarındaki Ollama ya da hazır şablonla hazırlanır. Aşağıdan anahtar ekleyebilirsin.";
}
$("#ayar-llm-saglayici").addEventListener("change", (e) => { D.llmSaglayici = e.target.value; D.llmModel = ""; llmSecicileriDoldur(); kaydet(); });
$("#ayar-llm-model").addEventListener("input", (e) => { D.llmModel = e.target.value; kaydet(); });

// ── açılış ───────────────────────────────────────────────────────────────────────────────────────
(async function baslat() {
  try { D.bilgi = await api("/api/bilgi"); }
  catch (err) { document.querySelector("main").innerHTML = `<div class="hata-kutu">Sunucuya ulaşılamadı: ${esc(err.message)}</div>`; return; }

  if (D.bilgi.surum !== BEKLENEN_SURUM) {
    const u = $("#surum-uyari");
    u.textContent = `Açık panel sunucusu eski sürümde (${D.bilgi.surum || "eski"}). Yeni özellikleri kullanmak için aktif üretim yoksa Başlat.bat veya Maskot Studio.exe ile paneli yeniden aç.`;
    u.hidden = false;
  }

  const t = yukle();
  if (t && t.sahneler?.length) {
    Object.assign(D, t);
    if (!["maskot", "video", "karma"].includes(D.mod)) D.mod = "maskot";
    delete D.serbestAcik; // eski kayıt alanı
    D.muzikSeviye = t.muzikSeviye ?? 0.10; // 0 değerini koru!
  }
  if (!D.bilgi.maskotlar.some((m) => m.klasor === D.maskot)) D.maskot = D.bilgi.maskotlar[0].klasor;
  if (!D.sahneler.length) ornekKurgu();
  if (D.kurguKonu === undefined) // eski kayıt: örnek sahneler duruyorsa konu örneğin konusudur
    D.kurguKonu = D.sahneler[0]?.metin === D.bilgi.ornek?.sahneler?.[0]?.metin ? D.bilgi.ornek.konu : D.konu;
  if (D.ses !== "yok" && !D.bilgi.sesler.some((s) => s.etiket === D.ses))
    D.ses = (D.bilgi.sesler.find((s) => s.ad.startsWith("Sıcak, derin erkek")) || D.bilgi.sesler[0])?.etiket;
  if (D.muzik.tur === "hazir" && !D.bilgi.muzikler.some((m) => m.ad === D.muzik.ad)) {
    const ornek = D.bilgi.muzikler.find((m) => m.ornek);
    D.muzik = ornek ? { tur: "hazir", ad: ornek.ad } : { tur: "yok" };
  }
  if (!D.bilgi.temalar.some((x) => x.ad === D.tema)) D.tema = "krem";
  D.secili = Math.min(D.secili, D.sahneler.length - 1);
  $("#konu").value = D.konu || "";
  $("#kurgu-hedef-sure").value = D.hedefSure;

  let detay = "", kurulumGoruldu = "", isId = null, maskotIsId = null;
  try {
    detay = localStorage.getItem(SAKLAMA + "-detay");
    kurulumGoruldu = localStorage.getItem(SAKLAMA + "-kurulum");
    isId = localStorage.getItem(SAKLAMA + "-is");
    maskotIsId = localStorage.getItem(SAKLAMA + "-maskot-is");
  } catch { /* yok say */ }

  detayCiz(!!detay);
  cizMaskotlar(); modCiz(); llmSecicileriDoldur(); faz3Hazirla();
  adimaGit(0);

  const baglanId = D.bilgi.aktif_is || isId;
  if (baglanId) { adimaGit(4); uretimiIzle(baglanId); }
  if (maskotIsId) maskotIsiniYurut(null, maskotIsId);
  if (!kurulumGoruldu && !baglanId) kurulumAc();
})();

// ── v0.4.0: LLM seçici, Storyboard, Mikrofon, En-Boy/Stil/Marka, Modallar ve Güncelleme ──────────
(() => {
  // En-boy, altyazı stili, marka filigranı
  $("#en-boy")?.addEventListener("change", (e) => { D.enBoy = e.target.value; kareOlcekle(); kaydet(); kareGuncelle(); provaGorunumTazele(true); });
  $("#altyazi-stil")?.addEventListener("change", (e) => { D.altyaziStil = e.target.value; kaydet(); kareGuncelle(); provaGorunumTazele(true); });
  $("#marka-yazi")?.addEventListener("input", (e) => { D.markaYazi = e.target.value; kaydet(); kareGuncelle(); });


  // Storyboard / Liste görünümü geçişi
  $("#storyboard-mod")?.addEventListener("click", (e) => {
    const liste = $("#sahneler");
    const aktif = !liste.classList.contains("storyboard");
    liste.classList.toggle("storyboard", aktif);
    e.currentTarget.setAttribute("aria-pressed", String(aktif));
    e.currentTarget.textContent = aktif ? "☰ Liste görünümü" : "⊞ Storyboard görünümü";
  });

  // Tarayıcı mikrofonuyla ses kaydı (MediaRecorder -> /api/ses-kaydet)
  let mikKayit = null, mikParcalar = [];
  $("#mik-kayit-dugme")?.addEventListener("click", async () => {
    const dugme = $("#mik-kayit-dugme"), durum = $("#mik-durum");
    if (mikKayit && mikKayit.state === "recording") {
      mikKayit.stop();
      dugme.textContent = "🎙 Mikrofonla 8-15 sn kaydet";
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      durum.textContent = "Bu tarayıcı mikrofon kaydını desteklemiyor.";
      return;
    }
    try {
      const akis = await navigator.mediaDevices.getUserMedia({ audio: true });
      mikParcalar = [];
      mikKayit = new MediaRecorder(akis);
      mikKayit.ondataavailable = (ev) => { if (ev.data.size > 0) mikParcalar.push(ev.data); };
      mikKayit.onstop = async () => {
        akis.getTracks().forEach((t) => t.stop());
        const blob = new Blob(mikParcalar, { type: mikKayit.mimeType || "audio/webm" });
        const fd = new FormData();
        fd.append("dosya", blob, "kayit.webm");
        fd.append("ad", ($("#mik-ad")?.value || "Kendi Sesim").trim());
        durum.textContent = "Ses kaydı WAV'a dönüştürülüp kaydediliyor…";
        try {
          const r = await api("/api/ses-kaydet", fd);
          D.bilgi.sesler = r.sesler; D.ses = r.etiket; cizSesler(); kaydet();
          durum.textContent = `Kaydedildi: ${r.etiket}`;
          bildir("Mikrofon sesin kaydedildi ve seçildi.");
        } catch (err) {
          durum.textContent = err.message;
          bildir(err.message, true);
        }
      };
      mikKayit.start();
      dugme.textContent = "⏹ Kaydı durdur ve kaydet";
      durum.textContent = "Kayıt sürüyor… 8-15 saniye doğal konuşup tekrar tıkla.";
    } catch (err) {
      durum.textContent = `Mikrofon izni alınamadı: ${err.message}`;
    }
  });

  // Modal kapatma düğmeleri
  $$("[data-modal-kapat]").forEach((btn) => {
    btn.addEventListener("click", () => document.getElementById(btn.dataset.modalKapat)?.close());
  });

  // ── Ayarlar & API Anahtarları Modalı ───────────────────────────────────────────────────────────
  const BULUT_ANAHTARLAR = [
    ["FAL_KEY", "fal.ai API Key (Seedance 1.5/2, Kling, Veo 3.1, Hailuo)", "FAL_KEY"],
    ["VEO_API_KEY", "Google Veo API Key (boşsa GEMINI_API_KEY kullanılır)", "VEO_API_KEY"],
  ];

  function sekmeSec(ad) {
    $$('#modal-ayarlar [role="tab"]').forEach((t) => {
      const etkin = t.dataset.sekme === ad;
      t.setAttribute("aria-selected", String(etkin)); t.tabIndex = etkin ? 0 : -1;
    });
    $$("#modal-ayarlar [data-panel]").forEach((p) => (p.hidden = p.dataset.panel !== ad));
    if (ad === "motor") ortamiAc();
  }
  $(".sekmeler").addEventListener("click", (e) => { const t = e.target.closest("[data-sekme]"); if (t) sekmeSec(t.dataset.sekme); });
  $(".sekmeler").addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const t = $$('#modal-ayarlar [role="tab"]'), i = t.indexOf(document.activeElement);
    const y = t[(i + (e.key === "ArrowRight" ? 1 : t.length - 1)) % t.length];
    sekmeSec(y.dataset.sekme); y.focus();
  });
  window.ayarlariAc = ayarlariAc;
  async function ayarlariAc(sekme = "yz") {
    const modal = $("#modal-ayarlar");
    $("#ayar-kaydet-durum").textContent = "";
    $("#ayar-test-sonuc").textContent = "";
    const sg = Object.entries(D.bilgi?.llm_saglayicilari || {});
    const LLM_ANAHTARLAR = sg.filter(([, v]) => v.anahtar).map(([ad, v]) => [v.anahtar, `${v.etiket} anahtarı`, ad]);
    const URL_ALANLAR = sg.filter(([, v]) => v.url_env).map(([ad, v]) => [v.url_env, `${v.etiket} adresi`, v.base_url || "https://.../v1", ad]);
    $("#ayar-test-saglayici").innerHTML = URL_ALANLAR.map((u) => `<option value="${esc(u[3])}">${esc(sg.find(([ad]) => ad === u[3])[1].etiket)}</option>`).join("");
    llmSecicileriDoldur();
    try {
      const veri = await api("/api/ayarlar");
      const an = veri.anahtarlar || {}, uc = veri.uc_noktalar || {}, st = veri.studyo || {};
      const gizliInput = ([k, et, testHedef]) => {
        const d = an[k] || {};
        const ph = d.tanimli ? `Kayıtlı (${d.onizleme}) — değiştirmek için yaz` : "Anahtarı yapıştır";
        return `<div class="alan">
          <span class="etiket">${esc(et)} ${d.tanimli ? '<span class="durum-rozet hazir">Kayıtlı</span>' : ""}</span>
          <div class="anahtar-satir">
            <input type="password" data-env-gizli="${k}" placeholder="${esc(ph)}" autocomplete="off">
            <button type="button" class="dugme kucuk" data-anahtar-test="${esc(testHedef)}" data-anahtar-alan="${k}">Bağlantıyı test et</button>
            ${d.tanimli ? `<button type="button" class="dugme tehlike kucuk" data-anahtar-sil="${k}" title="Kayıtlı anahtarı sil">Sil</button>` : ""}
          </div>
          <small class="not anahtar-test-sonuc" data-test-cikti="${k}"></small>
        </div>`;
      };
      $("#ayar-llm-alanlar").innerHTML = LLM_ANAHTARLAR.map(gizliInput).join("");
      $("#ayar-bulut-alanlar").innerHTML = BULUT_ANAHTARLAR.map(gizliInput).join("");
      $("#ayar-url-alanlar").innerHTML = URL_ALANLAR.map(([k, et, ph]) =>
        `<label class="alan"><span class="etiket">${esc(et)}</span>
          <input type="text" data-env-acik="${k}" value="${esc(uc[k] || "")}" placeholder="${esc(ph)}"></label>`
      ).join("");
      $("#ayar-yedek-saglayici").innerHTML = `<option value="">Yok (doğrudan hazır şablon)</option>`
        + sg.map(([ad, v]) => `<option value="${esc(ad)}">${esc(v.etiket)}</option>`).join("");
      $$("[data-studyo]", modal).forEach((el) => { el.value = st[el.dataset.studyo] || ""; });
      $("#ayar-bulut-kapali").checked = st.bulut_kapali === "1";
      const om = D.bilgi?.ollama_modelleri || [];
      $("#ayar-ollama-durum").textContent = om.length
        ? `Ollama çalışıyor · kurulu modeller: ${om.join(", ")}`
        : "Ollama bulunamadı (kurulu değil ya da kapalı). Ücretsiz yerel yapay zekâ için ollama.com'dan kurabilirsin.";
      const h = D.bilgi?.bu_ay_harcama || {};
      $("#ayar-harcama").textContent = `Bu ay tahmini bulut harcaması: $${(h.tahmini_usd || 0).toFixed(2)} (${h.is_sayisi || 0} iş). Gerçek fatura değildir; fiyatlar doğrulanmamış tahmindir.`;
      if (!modal.open) modal.showModal();
      sekmeSec(sekme);
    } catch (err) {
      bildir(err.message, true);
    }
  }
  $("#ayarlar-ac").addEventListener("click", () => ayarlariAc());
  $("#kurulum-ac").addEventListener("click", () => { $("#modal-ayarlar").close(); kurulumAc(); });

  // Her API anahtarı satırındaki "Bağlantıyı test et" ve "Sil" düğmeleri
  $("#modal-ayarlar")?.addEventListener("click", async (e) => {
    const silBtn = e.target.closest("[data-anahtar-sil]");
    if (silBtn) {
      const k = silBtn.dataset.anahtarSil;
      if (!window.confirm(`${k} anahtarı .env dosyasından silinsin mi?`)) return;
      try {
        await api("/api/ayarlar", { anahtarlar: { [k]: "__SIL__" } });
        D.bilgi = await api("/api/bilgi");
        cizMotorlar();
        ayarlariAc();
        bildir(`${k} silindi.`);
      } catch (err) { bildir(err.message, true); }
      return;
    }
    const btn = e.target.closest("[data-anahtar-test]");
    if (!btn) return;
    const hedef = btn.dataset.anahtarTest;
    const alan = btn.dataset.anahtarAlan;
    const inp = $(`[data-env-gizli="${alan}"]`, $("#modal-ayarlar"));
    const cikti = $(`[data-test-cikti="${alan}"]`, $("#modal-ayarlar"));
    const yazilan = (inp?.value || "").trim();
    const baseUrl = hedef === "Ozel" ? ($('[data-env-acik="CUSTOM_LLM_BASE_URL"]', $("#modal-ayarlar"))?.value || "").trim() : "";
    btn.disabled = true;
    if (cikti) { cikti.textContent = "Test ediliyor…"; cikti.className = "not anahtar-test-sonuc"; }
    try {
      const r = await api("/api/ayarlar/test", {
        saglayici: hedef,
        api_anahtari: yazilan || null,
        base_url: baseUrl || null,
      });
      if (cikti) {
        cikti.textContent = (r.tamam ? "✓ " : "✗ ") + r.mesaj;
        cikti.className = "not anahtar-test-sonuc " + (r.tamam ? "basarili" : "hatali");
      }
    } catch (err) {
      if (cikti) { cikti.textContent = "✗ " + err.message; cikti.className = "not anahtar-test-sonuc hatali"; }
    } finally {
      btn.disabled = false;
    }
  });

  $("#ayar-test-dugme")?.addEventListener("click", async () => {
    const sag = $("#ayar-test-saglayici").value;
    const sonucEl = $("#ayar-test-sonuc");
    sonucEl.textContent = `${sag} test ediliyor…`;
    try {
      const r = await api("/api/ayarlar/test", { saglayici: sag });
      sonucEl.textContent = (r.tamam ? "✓ " : "✗ ") + r.mesaj;
    } catch (err) {
      sonucEl.textContent = "✗ " + err.message;
    }
  });

  $("#ayar-kaydet-dugme")?.addEventListener("click", async () => {
    const anahtarlar = {}, uc_noktalar = {};
    $$("[data-env-gizli]").forEach((inp) => {
      const v = inp.value.trim();
      if (v) anahtarlar[inp.dataset.envGizli] = v;
    });
    $$("[data-env-acik]").forEach((inp) => {
      uc_noktalar[inp.dataset.envAcik] = inp.value.trim();
    });
    const studyo = { bulut_kapali: $("#ayar-bulut-kapali").checked ? "1" : "" };
    $$("[data-studyo]", $("#modal-ayarlar")).forEach((el) => { studyo[el.dataset.studyo] = el.value.trim(); });
    try {
      await api("/api/ayarlar", { anahtarlar, uc_noktalar, studyo });
      D.bilgi = await api("/api/bilgi");
      cizMotorlar(); llmSecicileriDoldur();
      $("#ayar-kaydet-durum").textContent = "Kaydedildi.";
      bildir("Ayarlar kaydedildi.");
    } catch (err) {
      $("#ayar-kaydet-durum").textContent = err.message;
    }
  });

  // ── Proje Kütüphanesi Modalı ───────────────────────────────────────────────────────────────────
  let projeListesi = [];
  async function projeleriAc() {
    const modal = $("#modal-projeler"), liste = $("#projeler-liste");
    liste.innerHTML = "<p class='not'>Yükleniyor…</p>";
    if (!modal.open) modal.showModal();
    try {
      projeListesi = await api("/api/projeler");
      if (!projeListesi.length) {
        liste.innerHTML = "<p class='not'>Henüz proje yok. Üstten <b>Video oluştur</b>'a bas.</p>";
        return;
      }
      liste.innerHTML = projeListesi.map((p) => {
        const ad = esc(p.ad), b = esc(p.baslik);
        const kapak = p.video
          ? `<video src="${esc(p.video)}#t=0.5" preload="metadata" muted playsinline tabindex="-1" aria-hidden="true"></video>`
          : p.kapak ? `<img src="${esc(p.kapak)}" alt="" loading="lazy">` : `<span class="proje-kapak-bos" aria-hidden="true">🎬</span>`;
        return `<article class="proje-kart" aria-label="${b}">
          <div class="proje-kapak">${kapak}</div>
          <strong>${b}</strong>
          <small>${esc(p.tarih)} · ${esc(MOD_ADLARI[p.mod] || p.mod)} · ${p.sahne_sayisi} sahne · ${p.video_var ? "Video hazır" : "Yarım"}</small>
          <div class="proje-eylem">
            ${p.video ? `<button type="button" class="dugme ana kucuk" data-proje-izle="${ad}" aria-label="${b}: izle">İzle</button>` : ""}
            <button type="button" class="dugme kucuk" data-proje-ac="${ad}" aria-label="${b}: düzenlemek için aç">Aç</button>
            <button type="button" class="dugme kucuk" data-proje-kopya="${ad}" aria-label="${b}: kopyasını düzenle">Kopyala</button>
            <button type="button" class="dugme kucuk" data-proje-yeniden="${ad}" aria-label="${b}: yeniden üret">Yeniden üret</button>
            <button type="button" class="dugme kucuk" data-proje-klasor="${ad}" aria-label="${b}: klasörünü aç">Klasör</button>
            <button type="button" class="dugme tehlike kucuk" data-proje-sil="${ad}" aria-label="${b}: sil">Sil</button>
          </div>
        </article>`;
      }).join("");
    } catch (err) {
      liste.innerHTML = `<p class='not'>${esc(err.message)}</p>`;
    }
  }
  // kip: "ac" aynı projeyi günceller, "kopya" yeni proje olarak açar, "yeniden" 4. adıma gider
  async function projeYukle(ad, kip) {
    const p = await api(`/api/projeler/${encodeURIComponent(ad)}`);
    const s = p.senaryo || {};
    D.konu = s.konu || ""; D.kurguKonu = D.konu;
    D.mod = ["maskot", "video", "karma"].includes(s.mod) ? s.mod : "maskot";
    D.varsayilanMotor = s.varsayilan_motor || "wan";
    D.hizModu = s.hiz_modu || "dengeli";
    D.wanTurbo = typeof s.wan_turbo === "boolean" ? s.wan_turbo : null;
    if (s.maskot && D.bilgi.maskotlar.some((m) => m.klasor === s.maskot)) D.maskot = s.maskot;
    D.tema = s.tema || "krem";
    D.enBoy = s.en_boy || "9:16";
    D.altyaziKonum = s.altyazi_konum || "orta";
    D.altyaziBoyut = Number(s.altyazi_boyut || 52);
    D.altyaziStil = s.altyazi_stil || "kutu";
    D.markaYazi = s.marka_yazi || "";
    D.maskotKonum = s.maskot_konum || "orta";
    D.fps = Number(s.fps || 30);
    D.ducking = s.ducking !== false;
    D.telaffuz = s.telaffuz_kontrol !== false;
    D.muzikSeviye = s.muzik_seviye ?? 0.10;
    if (s.muzik) D.muzik = { tur: "dosya", yol: s.muzik, ornek: "" };
    else if (s.muzik_tarifi) D.muzik = { tur: "tarif", tarif: s.muzik_tarifi };
    else D.muzik = { tur: "yok" };
    if (p.ses_etiket) D.ses = p.ses_etiket;
    D.sonProjeKlasor = kip === "kopya" ? null : p.klasor;
    D.islemTuru = kip === "kopya" ? "yeni" : "guncelle";
    D.sahneler = (s.sahneler || []).map((x) => ({
      ...yeniSahne(), ...x,
      motorOzel: Boolean(x.motor && x.motor !== D.varsayilanMotor),
    }));
    D.secili = 0;
    $("#konu").value = D.konu;
    if ($("#video-fps")) $("#video-fps").value = String(D.fps);
    if ($("#ses-ducking")) $("#ses-ducking").checked = D.ducking;
    modCiz(); cizTemalar(); cizSesler(); cizMuzikler(); kareOlcekle();
    $("#modal-projeler").close();
    kaydet();
    uretGorunum("hazir");
    adimaGit(kip === "yeniden" ? 4 : 2);
    bildir(kip === "kopya" ? `Kopya açıldı: üretince yeni klasöre kaydedilir.` : `Proje yüklendi: ${D.konu || p.ad}`);
  }
  $("#projeler-ac").addEventListener("click", projeleriAc);
  $("#projeler-liste").addEventListener("click", async (e) => {
    const d = e.target.closest("button");
    if (!d) return;
    const p = projeListesi.find((x) => Object.values(d.dataset)[0] === x.ad);
    if (!p) return;
    try {
      if (d.dataset.projeIzle) {
        if (D.isId) return bildir("Üretim sürüyor.");
        $("#modal-projeler").close(); adimaGit(4);
        sonucuGoster({ ...p, ad: `${p.ad}.mp4` });
      } else if (d.dataset.projeAc) await projeYukle(p.ad, "ac");
      else if (d.dataset.projeKopya) await projeYukle(p.ad, "kopya");
      else if (d.dataset.projeYeniden) await projeYukle(p.ad, "yeniden");
      else if (d.dataset.projeKlasor) await api("/api/klasor-ac", { klasor: p.klasor });
      else if (d.dataset.projeSil) {
        const cop = D.bilgi?.cop_kutusu;
        if (!window.confirm(`"${p.baslik}" silinsin mi? ${cop ? "Geri Dönüşüm Kutusu'na taşınır." : "Bu işlem geri alınamaz."}`)) return;
        await api(`/api/projeler/${encodeURIComponent(p.ad)}`, {}, "DELETE");
        bildir(cop ? "Proje Geri Dönüşüm Kutusu'na taşındı." : "Proje silindi.");
        projeleriAc();
      }
    } catch (err) { bildir(err.message, true); }
  });

  // ── Motorlar, Depolama & Güncelleme Modalı ─────────────────────────────────────────────────────
  async function ortamiAc() {
    const ozetEl = $("#ortam-ozet-kutu"), listeEl = $("#ortam-bilesen-liste");
    listeEl.innerHTML = "<p class='not'>Disk ve modeller taranıyor…</p>";
    try {
      const o = await api("/api/ortam/ozet");
      const diskKartlari = (o.diskler || []).map((d) =>
        `<div class="ortam-kart"><small>Disk ${esc(d.surucu)}</small><strong>${d.bos_gb} GB boş</strong><small>Toplam ${d.toplam_gb} GB</small></div>`
      ).join("");
      ozetEl.innerHTML = `
        <div class="ortam-kart"><small>Sürüm</small><strong>v${esc(o.surum)}</strong><small>${esc(o.donanim?.etiket || "")}</small></div>
        <div class="ortam-kart"><small>GPU / RAM</small><strong>${esc(o.donanim?.gpu_ad || "CPU")}</strong><small>${o.donanim?.vram_gb || 0} GB VRAM · ${o.donanim?.ram_gb || 0} GB RAM</small></div>
        ${diskKartlari}
        <div class="ortam-kart"><small>Model Toplamı / Önbellek</small><strong>${o.toplam_model_gb} GB</strong><small>Geçici önbellek: ${o.onbellek_mb} MB</small></div>`;
      listeEl.innerHTML = (o.bilesenler || []).map((b) => `
        <div class="modal-satir">
          <div class="modal-satir-bilgi">
            <strong>${esc(b.ad)} <span class="durum-rozet ${b.kurulu ? "hazir" : "uyari"}">${b.kurulu ? `${b.boyut_gb} GB` : "İnmedi"}</span></strong>
            <small>${esc(b.uyum)}${b.not ? ` · ${esc(b.not)}` : ""}</small>
          </div>
          <div class="modal-satir-eylem">
            ${b.indir_gb && (b.boyut_gb < b.indir_gb * 0.9 || !b.kurulu) ? `<button type="button" class="dugme kucuk" data-bilesen-indir="${esc(b.id)}">${b.kurulu ? "İndirmeye devam et" : "İndir"} (~${b.indir_gb} GB)</button>` : ""}
            ${b.silinebilir ? `<button type="button" class="dugme tehlike kucuk" data-bilesen-sil="${esc(b.id)}">Ağırlığı sil</button>` : ""}
          </div>
          <div class="indirme-ilerleme" data-indirme-kutu="${esc(b.id)}" role="status" aria-live="polite" hidden>
            <progress max="100" aria-label="${esc(b.ad)} indirme ilerlemesi"></progress>
            <small class="not" data-indirme-yazi></small>
            <button type="button" class="dugme kucuk" data-indirme-iptal>İptal</button>
          </div>
        </div>`).join("");
      if (indirmeIsi) indirmeIzle(indirmeIsi.id, indirmeIsi.bilesen);
    } catch (err) {
      listeEl.innerHTML = `<p class='not'>${esc(err.message)}</p>`;
    }
  }
  let indirmeIsi = null;  // { id, bilesen } — pencere kapanıp açılsa da izlemeye devam edilir
  async function indirmeIzle(id, bilesen) {
    const kutu = $(`[data-indirme-kutu="${bilesen}"]`);
    if (!kutu) return;
    kutu.hidden = false;
    $(`[data-bilesen-indir="${bilesen}"]`)?.setAttribute("disabled", "");
    const yazi = $("[data-indirme-yazi]", kutu), cubuk = $("progress", kutu);
    $("[data-indirme-iptal]", kutu).onclick = async () => {
      if (!window.confirm("İndirme durdurulsun mu? İnen kısım silinmez; sonra kaldığı yerden devam edebilirsin.")) return;
      try { await api(`/api/ortam/indir-iptal/${id}`, {}); } catch (err) { bildir(err.message, true); }
    };
    for (;;) {
      let is_;
      try { is_ = await api(`/api/is/${id}`); } catch (err) { yazi.textContent = err.message; break; }
      if (is_.olculmus_yuzde != null) cubuk.value = is_.olculmus_yuzde;
      yazi.textContent = is_.asama_aciklama || "Başlıyor…";
      if (is_.durum !== "calisiyor") {
        indirmeIsi = null;
        const mesaj = is_.durum === "bitti" ? "İndirme tamamlandı." : is_.durum === "iptal" ? "İndirme durduruldu." : `İndirme yarıda kaldı: ${is_.hata || ""}`;
        bildir(mesaj, is_.durum === "hata");
        if (is_.durum === "bitti") { D.bilgi = await api("/api/bilgi"); cizMotorlar(); }
        ortamiAc();
        break;
      }
      await new Promise((r) => setTimeout(r, 1500));
      if (!document.body.contains(kutu)) break;  // liste yeniden çizildi; yeni kutu izlemeyi sürdürür
    }
  }
  $("#ortam-bilesen-liste")?.addEventListener("click", async (e) => {
    const indir = e.target.closest("[data-bilesen-indir]");
    if (indir) {
      const bilesen = indir.dataset.bilesenIndir;
      try {
        const o = await api(`/api/ortam/indir/${encodeURIComponent(bilesen)}`);
        if (!o.yer_yetiyor) return bildir(`Diskte yer yetmiyor: ~${o.kalan_gb} GB gerekli, ${o.bos_gb} GB boş.`, true);
        if (!window.confirm(`${o.ad} indirilsin mi?\n\nİnecek: ~${o.kalan_gb} GB (diskte ${o.bos_gb} GB boş)\nDonanımın: ${o.uyum}\n\nİnternet hızına göre uzun sürebilir; bu sırada video üretebilirsin.`)) return;
        const { id } = await api(`/api/ortam/indir/${encodeURIComponent(bilesen)}`, {});
        indirmeIsi = { id, bilesen };
        indirmeIzle(id, bilesen);
      } catch (err) { bildir(err.message, true); }
      return;
    }
    const sil = e.target.closest("[data-bilesen-sil]");
    if (!sil) return;
    if (!window.confirm("Bu modelin diskteki ağırlık dosyaları silinsin mi? İhtiyaç olursa tekrar indirilebilir.")) return;
    try {
      const r = await api(`/api/ortam/kaldir/${encodeURIComponent(sil.dataset.bilesenSil)}`, {}, "DELETE");
      bildir(`${r.silinen_gb} GB yer açıldı.`);
      ortamiAc();
    } catch (err) { bildir(err.message, true); }
  });
  $("#ortam-onbellek-temizle")?.addEventListener("click", async () => {
    try {
      const r = await api("/api/ortam/onbellek-temizle", {});
      $("#ortam-durum").textContent = `Önbellek temizlendi (${r.temizlenen_mb} MB).`;
      ortamiAc();
    } catch (err) { bildir(err.message, true); }
  });

  // Güncelleme kontrolü (sessiz açılış + manuel kontrol)
  let sonGuncelleme = null;
  async function guncellemeKontrolEt(zorla = false) {
    try {
      const g = await api(`/api/guncelleme-kontrol${zorla ? "?zorla=true" : ""}`);
      sonGuncelleme = g;
      if (zorla && $("#ortam-durum")) $("#ortam-durum").textContent = g.mesaj || "";
      if (g.guncelleme_var) {
        $("#guncelleme-metin").textContent = `Yeni Maskot Stüdyo sürümü hazır: v${g.guncel_surum} (mevcut v${g.mevcut_surum}).`;
        $("#guncelleme-seridi").hidden = false;
      }
    } catch { /* çevrimdışı sessiz */ }
  }
  $("#ortam-guncelleme-kontrol")?.addEventListener("click", () => guncellemeKontrolEt(true));
  $("#guncelleme-gizle")?.addEventListener("click", () => { $("#guncelleme-seridi").hidden = true; });
  $("#guncelle-simdi")?.addEventListener("click", async () => {
    if (!window.confirm("Maskot Stüdyo güncelleme penceresi açılıp sunucu yeniden başlatılacak. Devam edilsin mi?")) return;
    try {
      await api("/api/guncelle", { zip_url: sonGuncelleme?.zip_url || "" });
      bildir("Güncelleme başlatıldı. Yeni pencerede ilerlemeyi takip et.");
    } catch (err) { bildir(err.message, true); }
  });

  // Açılışta LLM seçiciyi ve sessiz güncelleme kontrolünü senkronize et
  setTimeout(() => {
    guncellemeKontrolEt(false);
  }, 600);
})();

// ── Hazır örnek çipleri + sağlayıcı model ipuçları ──────────────────────────────────────────────
(() => {
  // Konu, ses ve müzik hazır örnek çipleri
  document.addEventListener("click", (e) => {
    const konuCip = e.target.closest("[data-ornek-konu]");
    if (konuCip) {
      D.konu = konuCip.dataset.ornekKonu;
      if ($("#konu")) { $("#konu").value = D.konu; $("#konu").focus(); }
      kaydet();
      bildir("Örnek konu dolduruldu — 'Kurguyu hazırla'ya basabilirsin.");
      return;
    }
    const sesCip = e.target.closest("[data-ornek-ses]");
    if (sesCip && $("#ses-tarif")) {
      $("#ses-tarif").value = sesCip.dataset.ornekSes;
      $("#ses-tarif").focus();
      return;
    }
    const muzCip = e.target.closest("[data-ornek-muzik]");
    if (muzCip && $("#muzik-tarif")) {
      $("#muzik-tarif").value = muzCip.dataset.ornekMuzik;
      $("#muzik-tarif").focus();
      return;
    }
  });

})();

// ── v0.4.1: Light/Dark Tema, Gerçek Step 3 Önizleme, Lightbox, Klasör Seçici, Prompt Atölyesi ─────
(() => {
  // 1) Light / Dark arayüz teması
  function arayuzTemasiUygula(tema) {
    const koyu = tema === "dark";
    document.documentElement.dataset.arayuzTema = koyu ? "dark" : "light";
    const btn = $("#tema-gecis");
    if (btn) btn.textContent = koyu ? "☀️ Açık" : "🌙 Koyu";
    try { localStorage.setItem(SAKLAMA + "-arayuz-tema", koyu ? "dark" : "light"); } catch { /* yok say */ }
  }
  if ($("#tema-gecis")) $("#tema-gecis").textContent = document.documentElement.dataset.arayuzTema === "dark" ? "☀️ Açık" : "🌙 Koyu";
  $("#tema-gecis")?.addEventListener("click", () => {
    const simdiKoyu = document.documentElement.dataset.arayuzTema === "dark";
    arayuzTemasiUygula(simdiKoyu ? "light" : "dark");
  });

  // 2) Step 3 gerçek canlı iframe önizlemesi (/api/kare üzerinden tema + altyazı + marka + en-boy)
  const STIL_AD = { kutu: "Karaoke kutu", dis_cizgi: "Kalın dış çizgi", minimal: "Minimal cam", hormozi: "Hormozi vurgu" };
  const ORAN_AD = { "9:16": "9:16 Dikey", "16:9": "16:9 Yatay", "1:1": "1:1 Kare" };
  let gorunumSayac = null, gorunumSira = 0;
  function gorunumCanliYenile() {
    const ifr = $("#gorunum-kare");
    if (!ifr || D.adim !== 3) return;
    const oran = D.enBoy || "9:16";
    const stil = D.altyaziStil || "kutu";
    const baslik = $("#gc-ozet-baslik");
    if (baslik) baslik.textContent = `${ORAN_AD[oran] || oran} · ${STIL_AD[stil] || stil} · ${D.altyaziBoyut}px`;
    kareOlcekle();
    const s = D.sahneler[D.secili] || D.sahneler[0];
    const sira = ++gorunumSira;
    clearTimeout(gorunumSayac);
    if (!s) { ifr.srcdoc = ""; return; }
    gorunumSayac = setTimeout(async () => {
      try {
        const html = await api("/api/kare", { mod: D.mod === "serbest" ? "maskot" : D.mod, maskot: D.maskot, sahne: s, gorunum: gorunum() });
        if (sira === gorunumSira && D.adim === 3) {
          ifr.srcdoc = html;
          setTimeout(kareOlcekle, 40);
        }
      } catch {
        if (sira === gorunumSira && D.adim === 3) ifr.srcdoc = "<p>Önizleme yüklenemedi.</p>";
      }
    }, 180);
  }
  document.addEventListener("gorunum-acildi", gorunumCanliYenile);
  ["#en-boy", "#altyazi-stil", "#altyazi-konum", "#altyazi-boyut", "#maskot-konum", "#marka-yazi"].forEach((sel) => {
    $(sel)?.addEventListener("change", gorunumCanliYenile);
    $(sel)?.addEventListener("input", gorunumCanliYenile);
  });
  document.addEventListener("click", (e) => {
    const markaCip = e.target.closest("[data-ornek-marka]");
    if (markaCip && $("#marka-yazi")) {
      D.markaYazi = markaCip.dataset.ornekMarka;
      $("#marka-yazi").value = D.markaYazi;
      kaydet(); gorunumCanliYenile(); kareGuncelle();
      return;
    }
    // 3) Onaylı ilk kare büyük önizleme (lightbox)
    const buyut = e.target.closest("[data-buyut]");
    if (buyut) {
      const modal = $("#modal-resim-buyut"), img = $("#resim-buyut-img");
      if (modal && img) {
        img.src = buyut.dataset.buyut;
        $("#resim-buyut-baslik").textContent = buyut.alt || "Görsel Önizleme";
        modal.showModal();
      }
    }
  });
  $("#modal-resim-buyut")?.addEventListener("click", (e) => {
    if (e.target === $("#modal-resim-buyut")) $("#modal-resim-buyut").close();
  });

  // 4) Detaylı Mod: FPS, Ducking, Ham Senaryo JSON
  $("#video-fps")?.addEventListener("change", (e) => { D.fps = Number(e.target.value) || 30; kaydet(); });
  $("#ses-ducking")?.addEventListener("change", (e) => { D.ducking = e.target.checked; kaydet(); });
  $("#json-yenile")?.addEventListener("click", () => {
    const pre = $("#senaryo-json-cikti");
    if (pre) pre.textContent = JSON.stringify(planGovdesi(), null, 2);
  });
  $("#json-kopyala")?.addEventListener("click", async () => {
    const pre = $("#senaryo-json-cikti");
    const metin = pre?.textContent || JSON.stringify(planGovdesi(), null, 2);
    if (pre && !pre.textContent) pre.textContent = metin;
    try { await navigator.clipboard.writeText(metin); bildir("Senaryo JSON kopyalandı."); } catch { /* yok say */ }
  });
  $("#senaryo-json-detay")?.addEventListener("toggle", (e) => {
    if (e.target.open && $("#senaryo-json-cikti")) $("#senaryo-json-cikti").textContent = JSON.stringify(planGovdesi(), null, 2);
  });

  // 5) Proje klasörü seçici ve özel klasör adı
  $("#proje-klasor-adi")?.addEventListener("input", (e) => { D.projeKlasorAdi = e.target.value; kaydet(); });
  $("#proje-klasor-sec")?.addEventListener("click", async () => {
    const btn = $("#proje-klasor-sec");
    btn.disabled = true;
    try {
      const r = await api("/api/klasor-sec", {});
      if (r.secildi && r.yol) {
        D.ciktiKok = r.yol;
        if ($("#proje-cikti-kok")) $("#proje-cikti-kok").value = r.yol;
        kaydet();
        bildir(`Çıktı klasörü seçildi: ${r.yol}`);
      }
    } catch (err) { bildir(err.message, true); }
    finally { btn.disabled = false; }
  });
  $("#proje-klasor-sifirla")?.addEventListener("click", () => {
    D.ciktiKok = ""; D.projeKlasorAdi = "";
    if ($("#proje-cikti-kok")) $("#proje-cikti-kok").value = "";
    if ($("#proje-klasor-adi")) $("#proje-klasor-adi").value = "";
    kaydet(); bildir("Varsayılan cikti/ klasörüne dönüldü.");
  });

  // 6) Önceki videoları tek tıkla temizle
  $("#video-gecmisi-temizle")?.addEventListener("click", async () => {
    if (!window.confirm("Önceki tüm tamamlanmış video klasörleri silinsin mi?")) return;
    try {
      const r = await api("/api/videolar", undefined, "DELETE");
      $("#projeler-ac").click();
      bildir(`${r.silinen || 0} eski video temizlendi.`);
    } catch (err) { bildir(err.message, true); }
  });

  // 7) Prompt Atölyesi (Tek Prompt -> Optimize Et & Düzenle -> Görsel / Video Üret)
  function serbestMotorlariDoldur() {
    const tur = $("#serbest-tur")?.value || "video";
    const sel = $("#serbest-motor");
    if (!sel) return;
    const ikAlan = $("#serbest-ilkkare-alan");
    const hrAlan = $("#serbest-hr-alan");
    if (tur === "gorsel") {
      sel.innerHTML = `<option value="flux">FLUX.2 klein 4B (Hızlı, 8 GB VRAM)</option>
        <option value="longcat">LongCat-Image-Dev (Yüksek ayrıntı)</option>`;
      if (ikAlan) ikAlan.hidden = true;
      if (hrAlan) hrAlan.hidden = true;
    } else {
      const md = D.bilgi?.motor_durumlari || {};
      const yerel = [["wan", "Wan 2.2 TI2V-5B (Sinematik yerel · Apache-2.0)"], ["ltx", "LTX-Video 2B (Hızlı yerel · ⚠ lisans kısıtlı)"], ["framepack", "FramePack (Akıcı yerel · ⚠ lisans kısıtlı)"]];
      const bulut = Object.entries(md).filter(([, v]) => v?.bulut).map(([k, v]) => [k, `${v.ad} (~$${Number(v.maliyet_sn_usd || 0).toFixed(2)}/sn)`]);
      sel.innerHTML = `<optgroup label="Yerel Motorlar (Ücretsiz)">${yerel.map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</optgroup>`
        + (bulut.length ? `<optgroup label="Bulut Video API">${bulut.map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</optgroup>` : "");
      if (ikAlan) ikAlan.hidden = false;
      if (hrAlan) hrAlan.hidden = false;
    }
  }
  function serbestFpGorunumGuncelle() {
    const kap = $("#serbest-motor-ayarlar");
    if (!kap) return;
    const tur = $("#serbest-tur")?.value || "video";
    const m = $("#serbest-motor")?.value || (tur === "gorsel" ? "flux" : "ltx");
    const don = D.bilgi?.donanim || {};
    const md = D.bilgi?.motor_durumlari || {};

    if (tur === "gorsel") {
      const isLc = m === "longcat";
      const donNot = isLc
        ? `LongCat-Image-Dev · FP8=${don.longcat?.fp8 ? "Açık" : "Kapalı"} · Mod: ${don.longcat?.transformer_mod || "oto"} · Prompt önbelleği aktif`
        : `FLUX.2 klein 4B · Offload: ${don.flux?.offload || "model"} · TF32 aktif · 4 adım distilled`;
      kap.innerHTML = `<strong style="display:block;margin-bottom:4px;font-size:13px">${isLc ? "LongCat-Image-Dev" : "FLUX.2 klein 4B"} Ayarları ve Detayları</strong>
        <p class="not" style="margin:0 0 8px">${esc(donNot)}</p>
        <div class="ayar-izgara">
          <label class="alan"><span class="etiket">Adım sayısı (${isLc ? "8-35" : "2-12"})</span>
            <input type="number" id="serbest-ik-adim" min="2" max="35" step="1" value="${isLc ? 20 : 4}"></label>
          <label class="alan"><span class="etiket">Rehber / CFG (1-12)</span>
            <input type="number" id="serbest-ik-rehber" min="1" max="12" step="0.5" value="${isLc ? 4.5 : 1.0}"></label>
          <label class="alan"><span class="etiket">Tohum / Seed (-1 rastgele)</span>
            <input type="number" id="serbest-ik-tohum" min="-1" max="2147483647" step="1" value="${isLc ? 42 : -1}"></label>
        </div>`;
      return;
    }
    if (m === "framepack") {
      const fpDon = don.framepack || {};
      kap.innerHTML = `<strong style="display:block;margin-bottom:4px;font-size:13px">FramePack Ayarları ve Detayları (HunyuanVideo I2V · 30 fps)</strong>
        <p class="not" style="margin:0 0 8px">FP8=${fpDon.fp8 ? "Açık" : "Kapalı"} · SageAttention + TF32 · Oto VRAM koruma: ${fpDon.preserved_memory_gb ?? 4.4} GB</p>
        <div class="ayar-izgara">
          <label class="alan"><span class="etiket">Klip süresi (sn, 1-10)</span><input type="number" id="serbest-fp-sure" min="1" max="10" step="0.5" value="1.0"></label>
          <label class="alan"><span class="etiket">Adım sayısı (8-35)</span><input type="number" id="serbest-fp-adim" min="8" max="35" step="1" value="16"></label>
          <label class="alan"><span class="etiket">Distilled CFG (1-20)</span><input type="number" id="serbest-fp-gs" min="1" max="20" step="0.5" value="10.0"></label>
          <label class="alan"><span class="etiket">Tohum / Seed (-1 rastgele)</span><input type="number" id="serbest-fp-tohum" min="-1" max="2147483647" step="1" value="42"></label>
          <label class="alan"><span class="etiket">VRAM koruma GB (-1 oto)</span><input type="number" id="serbest-fp-koru" min="-1" max="16" step="0.2" value="-1"></label>
          <label class="alan"><span class="etiket">MP4 CRF (14 net - 24 küçük)</span><input type="number" id="serbest-fp-crf" min="12" max="28" step="1" value="18"></label>
          <label class="alan onay-kutu"><span class="etiket">TeaCache hızlandırma</span><span class="onay"><input type="checkbox" id="serbest-fp-teacache" checked><span>Aktif (~%40 hızlı)</span></span></label>
        </div>`;
    } else if (m === "ltx") {
      const ltxDon = don.ltx || {};
      const enBoy = $("#serbest-enboy")?.value || "9:16";
      const varsCoz = enBoy === "16:9" ? "512x288" : (enBoy === "1:1" ? "512x512" : "288x512");
      kap.innerHTML = `<strong style="display:block;margin-bottom:4px;font-size:13px">LTX-Video 2B Ayarları ve Detayları (8 adım distilled)</strong>
        <p class="not" style="margin:0 0 8px">T5 kodlayıcı: ${esc(ltxDon.t5_mod || "gpu_group")} · Prompt önbelleği aktif · 8 GB VRAM uyumlu</p>
        <div class="ayar-izgara">
          <label class="alan"><span class="etiket">Kare sayısı</span><select id="serbest-ltx-kare"><option value="25">25 kare (~1 sn)</option><option value="49" selected>49 kare (~2 sn)</option><option value="73">73 kare (~3 sn)</option><option value="97">97 kare (~4 sn)</option></select></label>
          <label class="alan"><span class="etiket">Çözünürlük</span><select id="serbest-ltx-coz"><option value="288x512" ${varsCoz === "288x512" ? "selected" : ""}>288×512 (Dikey hızlı)</option><option value="384x640">384×640 (Dikey net)</option><option value="512x288" ${varsCoz === "512x288" ? "selected" : ""}>512×288 (Yatay 16:9)</option><option value="512x512" ${varsCoz === "512x512" ? "selected" : ""}>512×512 (Kare 1:1)</option></select></label>
          <label class="alan"><span class="etiket">FPS (12-30)</span><input type="number" id="serbest-ltx-fps" min="12" max="30" step="1" value="24"></label>
          <label class="alan"><span class="etiket">Tohum / Seed (-1 rastgele)</span><input type="number" id="serbest-ltx-tohum" min="-1" max="2147483647" step="1" value="42"></label>
        </div>`;
    } else if (m === "wan") {
      kap.innerHTML = `<strong style="display:block;margin-bottom:4px;font-size:13px">Wan 2.2 TI2V-5B Ayarları ve Detayları</strong>
        <p class="not" style="margin:0 0 8px">FP8 layerwise casting + blok offload · İzole UMT5 metin kodlama · 8 GB VRAM uyumlu</p>
        <div class="ayar-izgara">
          <label class="alan"><span class="etiket">Kare sayısı (4k+1)</span><select id="serbest-wan-kare"><option value="17">17 kare</option><option value="33" selected>33 kare (hızlı)</option><option value="49">49 kare (dengeli)</option><option value="65">65 kare</option><option value="81">81 kare</option></select></label>
          <label class="alan"><span class="etiket">Adım sayısı (8-35)</span><input type="number" id="serbest-wan-adim" min="8" max="35" step="1" value="12"></label>
          <label class="alan"><span class="etiket">CFG / Rehber (1-12)</span><input type="number" id="serbest-wan-rehber" min="1" max="12" step="0.5" value="5.0"></label>
          <label class="alan"><span class="etiket">FPS</span><select id="serbest-wan-fps"><option value="24" selected>24 fps</option><option value="16">16 fps</option></select></label>
          <label class="alan"><span class="etiket">Offload</span><select id="serbest-wan-offload"><option value="auto" selected>Otomatik (donanıma göre)</option><option value="group">Blok bazlı (8 GB)</option><option value="model">Model bazlı (12+ GB)</option></select></label>
          <label class="alan"><span class="etiket">Tohum / Seed (-1 rastgele)</span><input type="number" id="serbest-wan-tohum" min="-1" max="2147483647" step="1" value="-1"></label>
        </div>`;
    } else if (md[m]?.bulut) {
      const bm = md[m];
      const kisaSn = m === "veo_direct" ? 6 : 5;
      const uzunSn = m === "veo_direct" ? 8 : 10;
      kap.innerHTML = `<strong style="display:block;margin-bottom:4px;font-size:13px">${esc(bm.ad)} Bulut Video Ayarları</strong>
        <p class="not" style="margin:0 0 8px">${esc(bm.gereksinimler || "")} · Yerel GPU kullanmaz</p>
        <div class="ayar-izgara">
          <label class="alan"><span class="etiket">Bulut klip süresi</span><select id="serbest-bulut-sure"><option value="${kisaSn}" selected>${kisaSn} sn (~$${(Number(bm.maliyet_sn_usd || 0) * kisaSn).toFixed(2)})</option><option value="${uzunSn}">${uzunSn} sn (~$${(Number(bm.maliyet_sn_usd || 0) * uzunSn).toFixed(2)})</option></select></label>
        </div>`;
    } else {
      kap.innerHTML = "";
    }
  }
  $("#serbest-tur")?.addEventListener("change", () => {
    $("#serbest-atolye-baslik").textContent = $("#serbest-tur").value === "gorsel" ? "Görsel Atölyesi" : "Klip Atölyesi";
    $("#serbest-duzenle-alan").hidden = true;
    $("#serbest-sonuc").hidden = true;
    atolyeReferansCiz();
    serbestMotorlariDoldur(); serbestFpGorunumGuncelle();
  });
  $("#serbest-motor")?.addEventListener("change", () => {
    const m = $("#serbest-motor")?.value || "";
    const bulutMu = Boolean(D.bilgi?.motor_durumlari?.[m]?.bulut);
    if ($("#serbest-ilkkare-alan")) $("#serbest-ilkkare-alan").hidden = ($("#serbest-tur")?.value === "gorsel") || bulutMu;
    serbestFpGorunumGuncelle();
  });
  $("#serbest-enboy")?.addEventListener("change", (e) => {
    const ltxCoz = $("#serbest-ltx-coz");
    if (ltxCoz) {
      ltxCoz.value = e.target.value === "16:9" ? "512x288" : (e.target.value === "1:1" ? "512x512" : "288x512");
    }
  });
  document.addEventListener("click", (e) => {
    const ornek = e.target.closest("[data-serbest-ornek]");
    if (ornek && $("#serbest-turkce")) {
      $("#serbest-turkce").value = ornek.dataset.serbestOrnek;
      $("#serbest-turkce").focus();
    }
  });
  $("#serbest-optimize")?.addEventListener("click", async () => {
    const btn = $("#serbest-optimize"), durum = $("#serbest-opt-durum");
    const turkce = ($("#serbest-turkce")?.value || "").trim();
    if (!turkce) { durum.textContent = "Önce Türkçe fikrini yaz."; return; }
    btn.disabled = true;
    const optBas = Date.now();
    const sagAd = $("#serbest-llm").value || D.llmSaglayici;
    durum.textContent = `Prompt optimize ediliyor (${sagAd})…`;
    const optSayac = setInterval(() => {
      durum.textContent = `Prompt optimize ediliyor (${sagAd}) · ${Math.round((Date.now() - optBas) / 1000)} sn…`;
    }, 1000);
    try {
      const r = await api("/api/prompt-optimize", {
        turkce_istem: turkce,
        tur: $("#serbest-tur").value,
        motor: $("#serbest-motor").value,
        ilk_kare_motor: $("#serbest-ilkkare-motor").value,
        en_boy: $("#serbest-enboy").value,
        saglayici: sagAd,
      });
      $("#serbest-ik-edit").value = r.ilk_kare || "";
      $("#serbest-hr-edit").value = r.hareket || "";
      $("#serbest-opt-aciklama").textContent = r.aciklama ? `${r.yontem === "kural" ? "Atölye notu" : "Yapay zekâ notu"}: ${r.aciklama}` : "Prompt optimize edildi; aşağıdan inceleyip düzenleyebilirsin.";
      $("#serbest-once-metin").textContent = turkce + (r.ceviri ? ` → ${r.ceviri}` : "");
      $("#serbest-once-puan").innerHTML = paPuanHtml(r.once);
      paPuanGoster(r.sonra);
      $("#serbest-negatif").textContent = r.negatif_aciklama ? `Negatif istem: ${r.negatif_aciklama}${r.negatif ? ` (${r.negatif})` : ""}` : "";
      const uyariEl = $("#serbest-opt-uyari");
      if (r.uyarilar?.length) {
        uyariEl.textContent = "Prompt denetleyici uyarısı: " + r.uyarilar.join(" · ");
        uyariEl.hidden = false;
      } else {
        uyariEl.hidden = true;
      }
      $("#serbest-duzenle-alan").hidden = false;
      durum.textContent = "Hazır — düzenleyip 'Üret'e basabilirsin.";
    } catch (err) {
      durum.textContent = err.message;
      bildir(err.message, true);
    } finally { clearInterval(optSayac); btn.disabled = false; }
  });

  function paPuanHtml(p) {
    if (!p) return "";
    const renk = p.puan >= 80 ? "iyi" : p.puan >= 50 ? "orta" : "zayif";
    return `<strong class="pa-puan ${renk}">${p.puan}/100</strong> <small>${p.kelime} kelime</small>`;
  }
  function paPuanGoster(p) {
    if (!p) return;
    $("#serbest-sonra-puan").innerHTML = paPuanHtml(p);
    $("#serbest-eksikler").innerHTML = [...(p.eksikler || []).map((e) => e.ipucu), ...(p.uyarilar || [])].map((m) => `<li>${esc(m)}</li>`).join("")
      || "<li>Eksik görünmüyor.</li>";
  }
  let paDenetimSayac;
  ["#serbest-ik-edit", "#serbest-hr-edit"].forEach((sec) => $(sec)?.addEventListener("input", () => {
    clearTimeout(paDenetimSayac);
    paDenetimSayac = setTimeout(async () => {
      try {
        paPuanGoster(await api("/api/prompt-denetle", {
          ilk_kare: $("#serbest-ik-edit").value, hareket: $("#serbest-hr-edit").value,
          tur: $("#serbest-tur").value, motor: $("#serbest-motor").value,
        }));
      } catch { /* puan yalnız bilgi amaçlı */ }
    }, 600);
  }));
  // Şablonlar: yalnız bu tarayıcıda saklanır
  const PA_SABLON = SAKLAMA + "-prompt-sablonlari";
  const paSablonlar = () => { try { return JSON.parse(localStorage.getItem(PA_SABLON) || "[]"); } catch { return []; } };
  function paSablonlariCiz() {
    const liste = paSablonlar();
    $("#serbest-sablon-satir").hidden = !liste.length;
    $("#serbest-sablonlar").innerHTML = liste.map((x, i) => `<option value="${i}">${esc(x.ad)}</option>`).join("");
  }
  $("#serbest-sablon-kaydet")?.addEventListener("click", () => {
    const ad = (window.prompt("Şablona bir ad ver:", ($("#serbest-turkce").value || "").slice(0, 40)) || "").trim();
    if (!ad) return;
    const liste = paSablonlar().filter((x) => x.ad !== ad);
    liste.unshift({ ad, turkce: $("#serbest-turkce").value, ilk_kare: $("#serbest-ik-edit").value, hareket: $("#serbest-hr-edit").value, tur: $("#serbest-tur").value });
    try { localStorage.setItem(PA_SABLON, JSON.stringify(liste.slice(0, 50))); bildir("Şablon kaydedildi."); } catch { bildir("Şablon kaydedilemedi (tarayıcı depolaması kapalı).", true); }
    paSablonlariCiz();
  });
  $("#serbest-sablon-yukle")?.addEventListener("click", () => {
    const x = paSablonlar()[Number($("#serbest-sablonlar").value)];
    if (!x) return;
    $("#serbest-turkce").value = x.turkce || "";
    $("#serbest-ik-edit").value = x.ilk_kare || "";
    $("#serbest-hr-edit").value = x.hareket || "";
    $("#serbest-duzenle-alan").hidden = false;
    $("#serbest-ik-edit").dispatchEvent(new Event("input"));
  });
  $("#serbest-sablon-sil")?.addEventListener("click", () => {
    const liste = paSablonlar();
    liste.splice(Number($("#serbest-sablonlar").value), 1);
    try { localStorage.setItem(PA_SABLON, JSON.stringify(liste)); } catch { /* yok say */ }
    paSablonlariCiz();
  });
  paSablonlariCiz();
  // Tek tıkla kurgudaki sahneye uygula
  function paSahneleriDoldur() {
    const sel = $("#serbest-sahne-sec");
    if (!sel) return;
    sel.innerHTML = D.sahneler.length
      ? D.sahneler.map((s, i) => `<option value="${i}">${i + 1}. ${esc((s.metin || "").slice(0, 30))}</option>`).join("")
      : `<option value="">Henüz kurgu yok</option>`;
  }
  $("#serbest-sahne-sec")?.addEventListener("focus", paSahneleriDoldur);
  paSahneleriDoldur();
  $("#serbest-sahneye-uygula")?.addEventListener("click", () => {
    const s = D.sahneler[Number($("#serbest-sahne-sec").value)];
    if (!s) { bildir("Önce 2. adımda bir kurgu oluştur.", true); return; }
    s.ilk_kare = $("#serbest-ik-edit").value.trim();
    s.hareket = $("#serbest-hr-edit").value.trim();
    s.video_istemi = [s.hareket, s.ilk_kare].filter(Boolean).join(", ");
    kaydet(); cizSahneler();
    bildir(`İstem ${Number($("#serbest-sahne-sec").value) + 1}. sahneye uygulandı.`);
  });

  $("#serbest-uret-dugme")?.addEventListener("click", async () => {
    const btn = $("#serbest-uret-dugme"), durum = $("#serbest-uret-durum"), sonucEl = $("#serbest-sonuc");
    btn.disabled = true;
    durum.textContent = "Üretim başlatılıyor…";
    sonucEl.hidden = true;
    try {
      const { id } = await api("/api/serbest-uret", {
        tur: $("#serbest-tur").value,
        referans: $("#serbest-tur").value === "video" ? atolyeReferans?.yol : null,
        motor: $("#serbest-motor").value,
        ilk_kare_motor: $("#serbest-ilkkare-motor").value,
        en_boy: $("#serbest-enboy").value,
        ilk_kare: $("#serbest-ik-edit").value,
        hareket: $("#serbest-hr-edit").value,
        cikti_kok: (D.ciktiKok || "").trim() || null,
        fp_sure: Number($("#serbest-fp-sure")?.value || 1.0),
        fp_adim: Number($("#serbest-fp-adim")?.value || 16),
        fp_gs: Number($("#serbest-fp-gs")?.value || 10.0),
        fp_tohum: Number($("#serbest-fp-tohum")?.value ?? 42),
        fp_koru_gb: Number($("#serbest-fp-koru")?.value ?? -1),
        fp_crf: Number($("#serbest-fp-crf")?.value || 18),
        fp_teacache: $("#serbest-fp-teacache")?.checked !== false,
        ltx_kare: Number($("#serbest-ltx-kare")?.value || 49),
        ltx_coz: $("#serbest-ltx-coz")?.value || undefined,
        ltx_fps: Number($("#serbest-ltx-fps")?.value || 24),
        ltx_tohum: Number($("#serbest-ltx-tohum")?.value ?? 42),
        wan_kare: Number($("#serbest-wan-kare")?.value || 33),
        wan_adim: Number($("#serbest-wan-adim")?.value || 12),
        wan_rehber: Number($("#serbest-wan-rehber")?.value || 5.0),
        wan_fps: Number($("#serbest-wan-fps")?.value || 24),
        wan_offload: $("#serbest-wan-offload")?.value || "auto",
        wan_tohum: Number($("#serbest-wan-tohum")?.value ?? -1),
        ik_adim: $("#serbest-ik-adim") ? Number($("#serbest-ik-adim").value) : undefined,
        ik_rehber: $("#serbest-ik-rehber") ? Number($("#serbest-ik-rehber").value) : undefined,
        ik_tohum: $("#serbest-ik-tohum") ? Number($("#serbest-ik-tohum").value) : undefined,
        bulut_sure: Number($("#serbest-bulut-sure")?.value || 5),
      });
      const is = await isBekle(id, (g) => {
        const sonLog = (g.log || []).slice(-1)[0] || "Üretiliyor…";
        durum.textContent = `${sonLog} (${g.gecen_sn || 0} sn)`;
      });
      if (is.durum !== "bitti") throw new Error(is.hata || "Üretim tamamlanamadı.");
      const s = is.sonuc;
      durum.textContent = "Tamamlandı!";
      sonucEl.innerHTML = s.tur === "gorsel"
        ? `<h3>Görsel hazır (${esc(s.motor)})</h3>
           <img src="${esc(s.url)}?${Date.now()}" alt="Üretilen görsel" data-buyut="${esc(s.url)}" style="cursor:zoom-in" title="Büyütmek için tıkla">
           <div class="satir"><a class="dugme ana" href="${esc(s.url)}" download="${esc(s.ad)}">PNG indir</a><span class="not">${esc(s.yol)}</span></div>`
        : `<h3>Video hazır (${esc(s.motor)})</h3>
           <video src="${esc(s.url)}?${Date.now()}" controls playsinline loop autoplay muted></video>
           <div class="satir"><a class="dugme ana" href="${esc(s.url)}" download="${esc(s.ad)}">MP4 indir</a>
           ${s.ilk_kare_url ? `<button type="button" class="dugme" data-buyut="${esc(s.ilk_kare_url)}">İlk kareyi büyük gör</button>` : ""}
           <span class="not">${esc(s.yol)}</span></div>`;
      ciktiKaydet(s.tur, s.url, s.ad);
      const aktar = document.createElement("button");
      aktar.className = "dugme";
      aktar.textContent = s.tur === "gorsel" ? "İlk kare olarak kullan" : "Seçili sahneye ekle";
      aktar.addEventListener("click", () => ciktiAktarDugmesi(aktar, s));
      sonucEl.append(aktar);
      sonucEl.hidden = false;
      bildir("Atölye çıktısı hazır.");
    } catch (err) {
      durum.textContent = err.message;
      bildir(err.message, true);
    } finally { btn.disabled = false; }
  });

  // 8) Blender 3B Stüdyo (Maskot seç + Türkçe prompt ile sahne oluştur/düzelt + hızlı 3B önizleme/klip)
  const BL_VARSAYILAN = {
    karakter_turu: "maskot_sahne", poz: "anlatiyor", hareket: "konusma", kamera: "yavas_gecis",
    isik_modu: "studyo", arka_plan: "studyo_koyu", dekor: "podyum",
    isik_siddet: 1.0, kamera_lens: 54, kamera_hiz: 1.0,
    govde_renk: "#F7FAFA", vurgu_renk: "#249E94", atki_renk: "#D9A838", goz_renk: "#1FD6CC",
    ana_isik_renk: "", kenar_isik_renk: "",
  };
  // Hazır sahneler: ışık + arka plan + dekor + kamerayı birlikte ayarlar (acemi için tek tık)
  const BL_HAZIR = {
    studyo: { isik_modu: "studyo", arka_plan: "studyo_koyu", dekor: "podyum", kamera: "yavas_gecis" },
    krem: { isik_modu: "sicak", arka_plan: "studyo_krem", dekor: "yok", kamera: "yakinlas" },
    neon: { isik_modu: "neon", arka_plan: "neon_oda", dekor: "neon_halka", kamera: "orbit" },
    gun_batimi: { isik_modu: "gun_batimi", arka_plan: "studyo_koyu", dekor: "podyum", kamera: "yakinlas" },
    uzay: { isik_modu: "gece", arka_plan: "uzay", dekor: "yildizlar", kamera: "orbit" },
    seffaf: { isik_modu: "studyo", arka_plan: "seffaf", dekor: "yok", kamera: "sabit" },
  };
  function blenderSecenekleriDoldur() {
    const bSec = D.bilgi?.blender_secenekleri;
    if (!bSec) return;
    const doldur = (sel, liste) => {
      const el = $(sel);
      if (!el || !liste?.length) return;
      el.innerHTML = liste.map((x) => `<option value="${esc(x.ad)}">${esc(x.etiket)}</option>`).join("");
    };
    doldur("#bl-poz", bSec.pozlar);
    doldur("#bl-hareket", bSec.hareketler);
    doldur("#bl-kamera", bSec.kameralar);
    doldur("#bl-isik", bSec.isik_modlari);
    doldur("#bl-arka", bSec.arka_planlar);
    doldur("#bl-dekor", bSec.dekorlar);
  }
  function blenderFormYenile() {
    blenderSecenekleriDoldur();
    const a = D.blenderAyar = { ...BL_VARSAYILAN, ...(D.blenderAyar || {}) };
    const mb = maskotBilgi();
    if (mb && $("#bl-maskot-img") && $("#bl-maskot-ad")) {
      $("#bl-maskot-img").src = mb.resim;
      $("#bl-maskot-ad").textContent = mb.ad;
    }
    const ata = (sel, val) => { const el = $(sel); if (el && val !== undefined && val !== null) el.value = String(val); };
    ata("#bl-karakter", a.karakter_turu);
    ata("#bl-enboy", D.enBoy || "9:16");
    ata("#bl-poz", a.poz);
    ata("#bl-hareket", a.hareket);
    ata("#bl-kamera", a.kamera);
    ata("#bl-isik", a.isik_modu);
    ata("#bl-arka", a.arka_plan);
    ata("#bl-dekor", a.dekor);
    ata("#bl-siddet", a.isik_siddet);
    ata("#bl-lens", a.kamera_lens);
    ata("#bl-hiz", a.kamera_hiz);
    ata("#bl-govde-renk", a.govde_renk || "#F7FAFA");
    ata("#bl-vurgu-renk", a.vurgu_renk || "#249E94");
    ata("#bl-atki-renk", a.atki_renk || "#D9A838");
    ata("#bl-goz-renk", a.goz_renk || "#1FD6CC");
  }
  window._blenderFormYenile = blenderFormYenile;

  const blAlanBagla = (sel, anahtar, sayiMi = false) => {
    const fn = (e) => {
      if (!D.blenderAyar) D.blenderAyar = { ...BL_VARSAYILAN };
      D.blenderAyar[anahtar] = sayiMi ? Number(e.target.value) : e.target.value;
      kaydet();
    };
    $(sel)?.addEventListener("change", fn);
    $(sel)?.addEventListener("input", fn);
  };
  blAlanBagla("#bl-karakter", "karakter_turu");
  blAlanBagla("#bl-poz", "poz");
  blAlanBagla("#bl-hareket", "hareket");
  blAlanBagla("#bl-kamera", "kamera");
  blAlanBagla("#bl-isik", "isik_modu");
  blAlanBagla("#bl-arka", "arka_plan");
  blAlanBagla("#bl-dekor", "dekor");
  blAlanBagla("#bl-siddet", "isik_siddet", true);
  blAlanBagla("#bl-lens", "kamera_lens", true);
  blAlanBagla("#bl-hiz", "kamera_hiz", true);
  blAlanBagla("#bl-govde-renk", "govde_renk");
  blAlanBagla("#bl-vurgu-renk", "vurgu_renk");
  blAlanBagla("#bl-atki-renk", "atki_renk");
  blAlanBagla("#bl-goz-renk", "goz_renk");

  document.addEventListener("click", (e) => {
    const hazir = e.target.closest("[data-bl-hazir]");
    if (hazir && BL_HAZIR[hazir.dataset.blHazir]) {
      D.blenderAyar = { ...BL_VARSAYILAN, ...(D.blenderAyar || {}), ...BL_HAZIR[hazir.dataset.blHazir] };
      blenderFormYenile();
      kaydet();
      if ($("#bl-prompt-ozet")) $("#bl-prompt-ozet").textContent = `Hazır sahne uygulandı: ${hazir.textContent.trim()}. Şimdi "Hızlı 3B Kare Önizle" ile bak.`;
    }
    const ornek = e.target.closest("[data-bl-ornek]");
    if (ornek && $("#bl-prompt")) {
      $("#bl-prompt").value = ornek.dataset.blOrnek;
      $("#bl-prompt").focus();
    }
  });

  $("#bl-sifirla")?.addEventListener("click", () => {
    D.blenderAyar = { ...BL_VARSAYILAN, karakter_turu: D.maskot === "maskot" ? "3d_robot" : "maskot_sahne" };
    blenderFormYenile();
    if ($("#bl-prompt-ozet")) $("#bl-prompt-ozet").textContent = "Blender ayarları sıfırlandı.";
    kaydet();
  });

  $("#bl-prompt-uygula")?.addEventListener("click", async () => {
    const btn = $("#bl-prompt-uygula"), ozet = $("#bl-prompt-ozet");
    const prompt = ($("#bl-prompt")?.value || "").trim();
    if (!prompt) { ozet.textContent = "Önce Türkçe sahne veya düzeltme prompt'u yaz."; $("#bl-prompt")?.focus(); return; }
    btn.disabled = true;
    const sag = $("#bl-llm").value || D.llmSaglayici || "Gemini";
    ozet.textContent = `Prompt Blender ayarlarına çevriliyor (${sag})…`;
    try {
      const r = await api("/api/blender-prompt", {
        prompt,
        maskot: D.maskot,
        saglayici: sag,
        mevcut_ayar: D.blenderAyar || BL_VARSAYILAN,
      });
      D.blenderAyar = r.ayar;
      blenderFormYenile();
      ozet.textContent = `✓ ${r.ozet} (${r.kaynak})`;
      kaydet();
      bildir("Blender sahne ayarları güncellendi — 'Hızlı 3B Kare Önizle' ile görebilirsin.");
    } catch (err) {
      ozet.textContent = err.message;
      bildir(err.message, true);
    } finally { btn.disabled = false; }
  });

  async function blenderRenderCalistir(tur) {
    const durum = $("#bl-render-durum"), sonucEl = $("#bl-sonuc");
    const b1 = $("#bl-kare-onizle"), b2 = $("#bl-video-uret");
    if (b1) b1.disabled = true;
    if (b2) b2.disabled = true;
    durum.textContent = tur === "kare" ? "Blender hızlı 3B kare render ediyor (~4 sn)…" : "Blender 3B klip render ediyor…";
    try {
      const { id } = await api("/api/blender-onizle", {
        maskot: D.maskot,
        ayar: D.blenderAyar || BL_VARSAYILAN,
        tur,
        en_boy: $("#bl-enboy")?.value || D.enBoy || "9:16",
        sure_sn: Number($("#bl-sure")?.value || 3.5),
        bicim: $("#bl-bicim")?.value || "webm",
      });
      const is = await isBekle(id, (g) => {
        const kare = [...(g.log || [])].reverse().map((l) => /BLENDER_KARE (\d+)\/(\d+)/.exec(l)).find(Boolean);
        const ilerleme = kare ? ` · kare ${kare[1]}/${kare[2]}` : "";
        durum.textContent = `${tur === "kare" ? "3B kare çiziliyor" : "3B klip render ediliyor"} (${g.gecen_sn || 0} sn${ilerleme})…`;
      });
      if (is.durum !== "bitti") throw new Error(is.hata || "Blender render tamamlanamadı.");
      const s = is.sonuc;
      durum.textContent = tur === "kare" ? "3B önizleme hazır! Beğenmediğin yeri yukarıdan yeni prompt yazarak düzeltebilirsin." : "3B klip hazır!";
      sonucEl.innerHTML = s.tur === "kare"
        ? `<h3>Blender 3B Önizleme (${esc(maskotBilgi()?.ad || "Maskot")})</h3>
           <img src="${esc(s.url)}?${Date.now()}" alt="Blender 3B önizleme" data-buyut="${esc(s.url)}" style="cursor:zoom-in" title="Büyütmek için tıkla">
           <div class="satir">
             <a class="dugme ana" href="${esc(s.url)}" download="${esc(s.ad)}">PNG indir</a>
             <button type="button" class="dugme" id="bl-prompt-odak">✏️ Prompt ile düzelt</button>
             <span class="not">${esc(s.yol)}</span>
           </div>`
        : s.ad.endsWith(".mov")
        ? `<h3>Blender 3B Klip Hazır (MOV · ProRes 4444, şeffaf)</h3>
           <p class="not">Tarayıcı MOV dosyasını gösteremez; indirip Premiere, DaVinci Resolve ya da CapCut'ta aç.</p>
           <div class="satir">
             <a class="dugme ana" href="${esc(s.url)}" download="${esc(s.ad)}">Klibi indir</a>
             <span class="not">${esc(s.yol)}</span>
           </div>`
        : `<h3>Blender 3B Klip Hazır</h3>
           <video src="${esc(s.url)}?${Date.now()}" controls playsinline loop autoplay muted></video>
           <div class="satir">
             <a class="dugme ana" href="${esc(s.url)}" download="${esc(s.ad)}">Klibi indir</a>
             <button type="button" class="dugme" id="bl-prompt-odak">✏️ Prompt ile düzelt</button>
             <span class="not">${esc(s.yol)}</span>
           </div>`;
      sonucEl.hidden = false;
      $("#bl-prompt-odak")?.addEventListener("click", () => { $("#bl-prompt")?.focus(); $("#bl-prompt")?.select(); });
    } catch (err) {
      durum.textContent = err.message;
      bildir(err.message, true);
    } finally {
      if (b1) b1.disabled = false;
      if (b2) b2.disabled = false;
    }
  }
  $("#bl-kare-onizle")?.addEventListener("click", () => blenderRenderCalistir("kare"));
  $("#bl-video-uret")?.addEventListener("click", () => blenderRenderCalistir("video"));

  $("#bl-kurguya-aktar")?.addEventListener("click", () => {
    const a = { ...BL_VARSAYILAN, ...(D.blenderAyar || {}) };
    D.enBoy = $("#bl-enboy")?.value || D.enBoy || "9:16";
    D.varsayilanMotor = "blender";
    if (D.mod === "maskot") D.mod = "video";
    D.sahneler.forEach((s) => {
      if (!s.klip) {
        s.motor = "blender";
        s.motorOzel = false;
        s.blender_poz = a.poz;
        s.blender_hareket = a.hareket;
        s.blender_kamera = a.kamera;
        s.blender_ayar = { ...a };
      }
    });
    kaydet();
    bildir("Blender 3B sahne ayarları tüm sahnelere uygulandı.");
    adimaGit(2);
  });

  // Açılış senkronizasyonu
  setTimeout(() => {
    serbestMotorlariDoldur();
    serbestFpGorunumGuncelle();
    blenderFormYenile();
    if ($("#video-fps")) $("#video-fps").value = String(D.fps || 30);
    if ($("#ses-ducking")) $("#ses-ducking").checked = D.ducking !== false;
    if ($("#proje-cikti-kok") && D.ciktiKok) $("#proje-cikti-kok").value = D.ciktiKok;
    if ($("#proje-klasor-adi") && D.projeKlasorAdi) $("#proje-klasor-adi").value = D.projeKlasorAdi;
    gorunumCanliYenile();
  }, 700);
})();


// ── Faz 3: şablon, kanca puanı, komutla düzenleme, marka kiti, toplu üretim, uzun videodan Shorts ─────
function faz3Hazirla() {
  const sablonlar = D.bilgi.sablonlar || [];
  $$(".sablon-secici").forEach((sel) => {
    sel.replaceChildren(new Option("Serbest (şablonsuz)", ""), ...sablonlar.map((x) => new Option(`${x.ad} — ${x.aciklama}`, x.id)));
    sel.value = D.sablon || "";
    sel.addEventListener("change", (e) => {
      D.sablon = e.target.value; kaydet();
      $$(".sablon-secici").forEach((o) => { if (o !== e.target) o.value = D.sablon; });
    });
  });
  markaKitSeciciDoldur();
  kancaPuanla();
  api("/api/kuyruk").then((k) => { if (k.durum === "calisiyor") bildir("Toplu üretim sürüyor (Araçlar › Toplu üretim)."); }).catch(() => {});
}

// Kanca puanı (kural, anında) + alternatifler
let kancaSayac = null;
async function kancaPuanla(alternatif = false) {
  const metin = D.sahneler[0]?.metin?.trim();
  const ozet = $("#kanca-ozet"), liste = $("#kanca-liste");
  if (!metin) { ozet.textContent = "İlk sahneyi yazınca puanı burada görürsün."; liste.hidden = true; return; }
  if (alternatif) ozet.textContent = "Alternatifler hazırlanıyor…";
  try {
    const r = await api("/api/kanca", { metin, konu: D.konu, alternatif, saglayici: D.llmSaglayici });
    const p = r.puan;
    ozet.innerHTML = `<span class="kanca-puan ${p.puan >= 70 ? "guclu" : p.puan < 45 ? "zayif" : ""}">${p.puan}/100 · ${esc(p.etiket)}</span>`
      + (p.oneriler.length ? ` — ${p.oneriler.map(esc).join(" ")}` : "");
    if (!alternatif) return;
    liste.replaceChildren(...r.alternatifler.map((a) => {
      const li = document.createElement("li");
      li.innerHTML = `<span class="kanca-puan">${a.puan}</span> <span>${esc(a.metin)}</span>`;
      const b = document.createElement("button");
      b.type = "button"; b.className = "dugme kucuk"; b.textContent = "İlk sahneye koy";
      b.setAttribute("aria-label", `İlk sahneye koy: ${a.metin}`);
      b.addEventListener("click", () => {
        geriAlYedek = { sahneler: structuredClone(D.sahneler), secili: D.secili, kurguKonu: D.kurguKonu };
        $("#kurgu-geri-al").hidden = false;
        D.sahneler[0].metin = a.metin; cizSahneler(); kareGuncelle(); kaydet(); kancaPuanla();
        bildir("Yeni kanca ilk sahneye kondu. 'Geri al' ile dönebilirsin.");
      });
      li.append(b);
      return li;
    }));
    liste.hidden = false;
    ozet.insertAdjacentText("beforeend", r.kaynak === "kural" ? " · Öneriler hazır kalıplardan." : ` · Öneriler: ${r.kaynak}.`);
  } catch (err) { ozet.textContent = err.message; }
}
$("#kanca-puanla").addEventListener("click", () => kancaPuanla());
$("#kanca-oner").addEventListener("click", () => kancaPuanla(true));
$("#sahneler").addEventListener("input", () => { clearTimeout(kancaSayac); kancaSayac = setTimeout(() => kancaPuanla(), 800); });

// Komutla düzenleme
async function komutUygula() {
  const komut = $("#komut-girdi").value.trim(), durum = $("#komut-durum");
  if (!komut) { durum.textContent = "Bir komut yaz. Ör. 3. sahneyi kısalt"; $("#komut-girdi").focus(); return; }
  $("#komut-uygula").disabled = true; durum.textContent = "Uygulanıyor…";
  try {
    const r = await api("/api/komut", { komut, sahneler: D.sahneler, maskot: D.maskot, saglayici: D.llmSaglayici });
    geriAlYedek = { sahneler: structuredClone(D.sahneler), secili: D.secili, kurguKonu: D.kurguKonu };
    $("#kurgu-geri-al").hidden = false;
    D.sahneler = r.sahneler; D.secili = Math.min(D.secili, D.sahneler.length - 1);
    cizSahneler(); kareGuncelle(); kaydet(); kancaPuanla();
    durum.textContent = `${r.mesaj} 'Geri al' ile dönebilirsin.`;
    $("#komut-girdi").value = "";
  } catch (err) { durum.textContent = err.message; }
  finally { $("#komut-uygula").disabled = false; }
}
$("#komut-uygula").addEventListener("click", komutUygula);
$("#komut-girdi").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); komutUygula(); } });

// Marka kiti
async function markaKitSeciciDoldur() {
  try {
    const r = await api("/api/marka-kitleri");
    const sel = $("#marka-kit");
    sel.replaceChildren(new Option("Yok", ""), ...r.kitler.map((k) => new Option(k.ad, k.id)));
    if (!r.kitler.some((k) => k.id === D.markaKit)) D.markaKit = "";
    sel.value = D.markaKit || "";
    $("#mk-yazi").replaceChildren(...r.yazi_tipleri.map((y) => new Option(y === "varsayilan" ? "Varsayılan (Roboto)" : y[0].toUpperCase() + y.slice(1), y)));
    return r;
  } catch { return { kitler: [] }; }
}
$("#marka-kit").addEventListener("change", (e) => { D.markaKit = e.target.value; kaydet(); });
async function markaKitleriCiz() {
  const r = await markaKitSeciciDoldur();
  $("#mk-liste").replaceChildren(...r.kitler.map((k) => {
    const li = document.createElement("li");
    li.innerHTML = `<span class="mk-renk" style="background:${esc(k.renk)}" aria-hidden="true"></span>`
      + (k.logo_url ? `<img src="${esc(k.logo_url)}" alt="">` : "") + `<strong>${esc(k.ad)}</strong>`;
    const sil = document.createElement("button");
    sil.type = "button"; sil.className = "dugme kucuk tehlike"; sil.textContent = "Sil";
    sil.setAttribute("aria-label", `${k.ad} kitini sil`);
    sil.addEventListener("click", async () => {
      if (!confirm(`"${k.ad}" marka kiti silinsin mi? (Logo dosyası klasörde kalır.)`)) return;
      await api(`/api/marka-kitleri/${encodeURIComponent(k.id)}`, undefined, "DELETE");
      markaKitleriCiz();
    });
    li.append(sil);
    return li;
  }));
}
$("#mk-kaydet").addEventListener("click", async () => {
  const durum = $("#mk-durum");
  try {
    let logo = "";
    const dosya = $("#mk-logo").files[0];
    if (dosya) { const fd = new FormData(); fd.append("dosya", dosya); logo = (await api("/api/marka-logo", fd)).yol; }
    const kit = await api("/api/marka-kitleri", {
      ad: $("#mk-ad").value, renk: $("#mk-renk").value, yazi_tipi: $("#mk-yazi").value, logo,
      giris: $("#mk-giris").value, cikis: $("#mk-cikis").value,
    });
    durum.textContent = `"${kit.ad}" kaydedildi. Ses ve görünüm adımında "Marka kiti"nden seçebilirsin.`;
    markaKitleriCiz();
  } catch (err) { durum.textContent = err.message; }
});

// Toplu üretim kuyruğu
let topluSayac = null;
const TOPLU_DURUM = { bekliyor: "Sırada", calisiyor: "Üretiliyor…", bitti: "Hazır", hata: "Hata", iptal: "Durduruldu" };
async function topluYenile() {
  clearTimeout(topluSayac);
  let k;
  try { k = await api("/api/kuyruk"); } catch (err) { $("#toplu-durum").textContent = err.message; return; }
  const bitenSay = k.ogeler.filter((o) => o.durum === "bitti").length;
  const suruyor = k.durum === "calisiyor";
  $("#toplu-durum").textContent = k.ogeler.length
    ? `${bitenSay}/${k.ogeler.length} video hazır${suruyor ? " · sürüyor" : k.durum === "iptal" ? " · durduruldu" : ""}`
    : "Henüz toplu üretim yok.";
  $("#toplu-iptal").hidden = !suruyor;
  $("#toplu-devam").hidden = suruyor || !k.ogeler.some((o) => ["bekliyor", "iptal"].includes(o.durum));
  $("#toplu-baslat").disabled = suruyor;
  $("#toplu-liste").replaceChildren(...k.ogeler.map((o) => {
    const li = document.createElement("li");
    li.innerHTML = `${esc(o.konu)} <small>· ${TOPLU_DURUM[o.durum] || esc(o.durum)}</small>`
      + (o.video ? ` <a href="${esc(o.video)}" target="_blank" rel="noopener">İzle</a>` : "")
      + (o.hata ? ` <small class="hata">${esc(o.hata)}</small>` : "");
    return li;
  }));
  if (suruyor && D.arac === "toplu" && !document.querySelector('[data-bolum="5"]').hidden) topluSayac = setTimeout(topluYenile, 3000);
}
$("#toplu-csv").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (f) $("#toplu-konular").value = (await f.text()).slice(0, 20000);
});
$("#toplu-baslat").addEventListener("click", async () => {
  const konular = $("#toplu-konular").value.trim();
  if (!konular) { $("#toplu-durum").textContent = "Önce konuları yaz (her satıra bir konu)."; $("#toplu-konular").focus(); return; }
  const { konu, sahneler, ...uret } = senaryo();
  const format = {
    kurgu: { maskot: D.maskot, mod: uret.mod, motor: D.varsayilanMotor || "wan", saglayici: D.llmSaglayici || "Gemini",
             llm_model: D.llmModel || null, hedef_sure_sn: D.hedefSure || 45, sablon: D.sablon || null },
    uret: { ...uret, cikti_kok: (D.ciktiKok || "").trim() || null },
  };
  try { await api("/api/kuyruk", { konular, format }); bildir("Toplu üretim başladı."); topluYenile(); }
  catch (err) { $("#toplu-durum").textContent = err.message; }
});
$("#toplu-iptal").addEventListener("click", async () => {
  if (!confirm("Toplu üretim durdurulsun mu? Süren video da iptal edilir; hazır videolar kalır.")) return;
  try { await api("/api/kuyruk/iptal", {}); topluYenile(); } catch (err) { bildir(err.message, true); }
});
$("#toplu-devam").addEventListener("click", async () => {
  try { await api("/api/kuyruk/devam", {}); topluYenile(); } catch (err) { $("#toplu-durum").textContent = err.message; }
});

// Uzun videodan Shorts
$("#shorts-baslat").addEventListener("click", async () => {
  const dosya = $("#shorts-dosya").files[0], durum = $("#shorts-durum"), dugme = $("#shorts-baslat");
  if (!dosya) { durum.textContent = "Önce bir video seç."; $("#shorts-dosya").focus(); return; }
  dugme.disabled = true;
  try {
    durum.textContent = "Video yükleniyor…";
    const fd = new FormData(); fd.append("dosya", dosya);
    const y = await api("/api/shorts-yukle", fd);
    const { id } = await api("/api/shorts", { yol: y.yol, adet: Number($("#shorts-adet").value), saglayici: D.llmSaglayici });
    const is = await isBekle(id, (x) => { durum.textContent = x.asama_aciklama || "Çalışıyor…"; });
    if (is.durum !== "bitti") throw new Error(is.hata || "Shorts çıkarılamadı.");
    durum.textContent = `${is.sonuc.videolar.length} Short hazır (seçim: ${is.sonuc.kaynak === "kural" ? "kural" : is.sonuc.kaynak}). Kaydedildi: ${is.sonuc.klasor}`;
    $("#shorts-sonuc").innerHTML = is.sonuc.videolar.map((v, i) =>
      `<figure><video src="${esc(v.video)}" controls playsinline preload="metadata" aria-label="Short ${i + 1}" style="max-height:420px"></video>`
      + `<figcaption>${i + 1}. ${sureYaz(v.bas)} – ${sureYaz(v.bit)} · ${esc(v.neden)} · <a href="${esc(v.video)}" download>İndir</a></figcaption></figure>`).join("");
  } catch (err) { durum.textContent = err.message; }
  finally { dugme.disabled = false; }
});
