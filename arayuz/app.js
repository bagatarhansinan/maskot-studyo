/* Maskot Stüdyo arayüzü: 4 adımlı sihirbaz. Taslak tarayıcıda saklanır; üretim sunucudaki /api uçlarıyla yapılır. */
"use strict";

const YARDIM = {
  maskot: ["Maskot nedir?", "Videonu anlatan sevimli karakter. Her sahnede ekranın altında, o sahnenin duygusuna uygun bir pozla görünür. Seçtiğin maskot bütün videoda aynı kalır."],
  poz: ["Poz nedir?", "Maskotun o sahnedeki hâli: şaşkın, düşünen, kutlayan gibi. Kurgu adımında her sahne için ayrı poz seçersin."],
  "yeni-maskot": ["Yeni maskot", "Karakterini tarif et. Stüdyo maskotu ve farklı sahne pozlarını hazırlar."],
  kurgu: ["Kurgu nedir?", "Videonun planı. Video sahnelerden oluşur; her sahnede anlatıcının söyleyeceği cümleyi, maskotun pozunu ve ekranın üstünde çıkacak bilgi kartını seçersin. Sahneler yukarıdan aşağıya sırayla oynar."],
  konu: ["Konu", "Videonun adı. Sadece kayıt klasörünün adı için kullanılır, videoda görünmez."],
  metin: ["Anlatım metni", "Anlatıcının bu sahnede sesli okuyacağı cümle. Altyazı da bu metinden çıkar. 1-2 kısa cümle idealdir; yaklaşık 2,3 kelime bir saniye sürer."],
  kart: ["Bilgi kartı", "Ekranın üst kısmında çıkan hareketli kart. Anlatılanı görselleştirir: büyük bir sayı, bir liste, bir karşılaştırma gibi. Kartın yazısında *yıldız* arasına aldığın kelimeler kırmızı vurgulanır."],
  canli: ["Canlı önizleme", "Seçili sahnenin videoda nasıl görüneceği. Yazdıkça güncellenir, kart animasyonu da oynar. Ses ve müzik burada yoktur, videoda eklenir."],
  taslak: ["Bütün sahneler", "Bütün sahnelerden birer kareyi tek resimde gösterir. Videonun genel akışını görmek için. Yaklaşık bir dakika sürer, ses üretmez."],
  anlatici: ["Anlatıcı sesi", "Videoyu okuyacak ses. ▶ ile dinle, beğendiğine tıkla. Aynı ses bütün sahnelerde aynı kişi gibi kalır."],
  "ses-tarif": ["Kendi anlatıcın", "Nasıl bir ses istediğini yaz (yaş, cinsiyet, ton). Yaklaşık bir dakikada 10 saniyelik örnek çıkar. Her denemede farklı bir ses gelir; beğenmezsen tekrar dene."],
  muzik: ["Fon müziği", "Anlatımın arkasında kısık sesle çalan sözsüz müzik. ▶ ile dinle, beğendiğine tıkla. Videoda tam olarak dinlediğin müzik kullanılır."],
  "muzik-kendi": ["Kendi müziğin", "İngilizce bir tarifle yeni müzik ürettirebilir ya da bilgisayarındaki bir müzik dosyasını yükleyebilirsin. Telif hakkı olan müzikleri yüklememeye dikkat et."],
  seviye: ["Müzik seviyesi", "Müziğin anlatıcıya göre ne kadar yüksek çalacağı. 10 civarı çoğu video için iyidir; anlatıcı net duyulmalı."],
  tema: ["Renk teması", "Videonun arka planı ve kart renkleri. Örnek resimlere bakarak seç."],
  altyazi: ["Altyazı", "Konuşulan kelimeler ekranda 3'erli gruplar hâlinde, okunan kelime renkli görünür. Burada yerini ve boyutunu değiştirebilirsin."],
  "maskot-yer": ["Maskot yeri", "Maskot ekranın altında ortada büyük ya da sağda küçük durabilir. Sağda küçük, kartlara daha çok yer açar."],
  telaffuz: ["Telaffuz kontrolü", "Açıksa her sahne okunduktan sonra bilgisayar dinleyip kontrol eder; yanlış okunan kelime varsa o sahneyi yeniden okutur. Biraz süre ekler, ama hatalı kelime kalmaz."],
  uret: ["Üretim", "Her şey bu bilgisayarda hazırlanır: önce seslendirme, sonra altyazı, müzik ve animasyon. Bu sırada bilgisayarı kapatma. Bitince videoyu buradan izleyip indirebilirsin."],
};
const REHBER = [
  ["Hoş geldin!", "Maskot Stüdyo ile birkaç dakikada, bir maskotun anlattığı dikey videolar (Reels, Shorts, TikTok) hazırlarsın. Teknik bilgi gerekmez.", "selam"],
  ["1 · Maskotunu seç", "Videonu anlatacak karakteri seç. Her sahnede farklı bir pozla görünür.", "anlatiyor"],
  ["2 · Kurguyu yaz", "Videonu sahnelere böl: anlatıcının söyleyeceği cümleyi yaz, maskotun pozunu ve ekranda çıkacak kartı seç. Sağdaki telefonda sahneyi anında görürsün.", "laptop"],
  ["3 · Sesi ve görünümü seç", "Anlatıcı sesini, fon müziğini ve renkleri dinleyerek, bakarak seç.", "kahve"],
  ["4 · Üret", "Tek tuşa bas, video bilgisayarında hazırlanır. Takıldığın her yerde sarı ? işaretine tıkla.", "kutluyor"],
];
const KELIME_SN = 2.3;          // VoxCPM ölçümü: ~2,3 kelime/sn
const SAKLAMA = "maskot-studyo-taslak";

const D = {
  mod: "maskot",
  hedefSure: 45,
  bilgi: null, adim: 1, maskot: "maskot", konu: "", sahneler: [], secili: 0, ses: null,
  muzik: { tur: "hazir", ad: null }, muzikSeviye: 0.10, tema: "krem", altyaziKonum: "orta", altyaziBoyut: 52,
  maskotKonum: "orta", telaffuz: true, isId: null,
};
const MOD_ADLARI = { maskot: "Maskotlu anlatım", video: "Video motoru", karma: "Maskot + video motoru" };

// ── yardımcılar ──────────────────────────────────────────────────────────────────────────────────
const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => [...k.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const kelimeSay = (m) => (m.trim().match(/\S+/g) || []).length;
const sahneSn = (s) => kelimeSay(s.metin) / KELIME_SN + 0.35;
const taslakSn = (sahneler) => sahneler.reduce((t, s) => t + sahneSn(s), 0) + 0.8;
const sureYaz = (sn) => {
  const yuvarlak = Math.round(sn);
  return yuvarlak < 60 ? `${yuvarlak} sn` : `${Math.floor(yuvarlak / 60)} dk ${yuvarlak % 60} sn`;
};

async function api(yol, govde, yontem) {
  const secenek = govde instanceof FormData ? { method: "POST", body: govde }
    : govde ? { method: yontem || "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) } : {};
  const c = await fetch(yol, secenek);
  const tur = c.headers.get("content-type") || "";
  const veri = tur.includes("json") ? await c.json() : await c.text();
  if (!c.ok) throw new Error((veri && veri.detail) || `Sunucu hatası (${c.status})`);
  return veri;
}
let bildirimSayac;
function bildir(m, hata = false) {
  const b = $("#bildirim");
  b.textContent = m; b.classList.toggle("hata", hata); b.hidden = false;
  clearTimeout(bildirimSayac); bildirimSayac = setTimeout(() => (b.hidden = true), hata ? 7000 : 3500);
}
function kaydet() {
  const { bilgi, isId, ...taslak } = D;
  try { localStorage.setItem(SAKLAMA, JSON.stringify(taslak)); } catch { /* gizli pencere: taslak saklanmaz */ }
}
function yukle() {
  try { return JSON.parse(localStorage.getItem(SAKLAMA) || "null"); } catch { return null; }
}
async function isBekle(id, ilerle) {
  for (;;) {
    const is = await api(`/api/is/${id}`);
    if (ilerle) ilerle(is);
    if (is.durum !== "calisiyor") return is;
    await new Promise((r) => setTimeout(r, 1500));
  }
}
const maskotBilgi = () => D.bilgi.maskotlar.find((m) => m.klasor === D.maskot) || D.bilgi.maskotlar[0];
const pozBilgi = (ad) => maskotBilgi().pozlar.find((p) => p.ad === ad) || maskotBilgi().pozlar[0];
const kartBilgi = (tur) => D.bilgi.kartlar.find((k) => k.tur === tur) || D.bilgi.kartlar[0];
const yeniSahne = () => ({ metin: "", poz: pozBilgi("anlatiyor").ad, kart: { tur: "baslik", yazi: "" } });

// ── adımlar ──────────────────────────────────────────────────────────────────────────────────────
function adimaGit(n) {
  D.adim = n;
  $$(".bolum").forEach((b) => (b.hidden = +b.dataset.bolum !== n));
  $$(".adim").forEach((a) => {
    a.classList.toggle("etkin", +a.dataset.adim === n);
    a.classList.toggle("tamam", +a.dataset.adim < n);
    a.setAttribute("aria-current", +a.dataset.adim === n ? "step" : "false");
  });
  if (n === 2) { cizSahneler(); kareGuncelle(); }
  if (n === 3) { cizSesler(); cizMuzikler(); cizTemalar(); }
  if (n === 4) cizOzet();
  window.scrollTo({ top: 0, behavior: "smooth" });
  kaydet();
}

// ── 1 · maskot ───────────────────────────────────────────────────────────────────────────────────
function cizMaskotlar() {
  const kutuphane = D.bilgi.maskot_kutuphanesi || [];
  $("#maskotlar").innerHTML = D.bilgi.maskotlar.map((m) =>
    `<button class="maskot-kart" data-maskot="${esc(m.klasor)}" aria-pressed="${m.klasor === D.maskot}">
       <img src="${esc(m.resim)}" alt="">${esc(m.ad)}<small>${m.pozlar.length} poz hazır</small></button>`).join("");
  $("#poz-seridi").innerHTML = (maskotBilgi()?.pozlar || []).map((p) =>
    `<figure><img src="${esc(p.resim)}" alt="" loading="lazy"><figcaption>${esc(p.etiket)}</figcaption></figure>`).join("");
  const eksikler = kutuphane.filter((m) => m.hazir < m.toplam);
  $("#eksik-maskotlar").hidden = !eksikler.length;
  $("#eksik-maskot-liste").innerHTML = eksikler.map((m) =>
    `<div class="kutu eksik-maskot-kart"><img src="${esc(m.resim)}" alt="" loading="lazy">
       <strong>${esc(m.ad)}</strong><span class="not">${m.hazir} / ${m.toplam} poz hazır</span>
       <button type="button" class="dugme" data-maskot-tamamla="${esc(m.klasor)}">Eksik pozları tamamla</button></div>`).join("");
}
function modCiz() {
  $$("[data-mod]").forEach((d) => d.setAttribute("aria-pressed", String(d.dataset.mod === D.mod)));
  $("#maskot-secim-bolumu").hidden = D.mod === "video";
  $("#video-modu-not").hidden = D.mod === "maskot";
}
$("#uretim-turleri").addEventListener("click", (e) => {
  const secim = e.target.closest("[data-mod]");
  if (!secim) return;
  D.mod = secim.dataset.mod; modCiz(); kaydet();
});
function maskotSec(klasor) {
  D.maskot = klasor;
  const pozlar = maskotBilgi().pozlar.map((p) => p.ad);
  D.sahneler.forEach((s) => { if (!pozlar.includes(s.poz)) s.poz = pozBilgi("anlatiyor").ad; });
  cizMaskotlar(); kaydet();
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
  dugmeler.forEach((d) => d.disabled = true);
  maskotIsi = true;
  durum.hidden = false; durum.textContent = "Maskot üretimi başlatılıyor…";
  try {
    const id = mevcutIsId || (await api("/api/maskot-uret", govde)).id;
    try { localStorage.setItem(SAKLAMA + "-maskot-is", id); } catch { /* saklama isteğe bağlı */ }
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
        : (is.hata || "Maskot üretilemedi. Eksik pozları yeniden deneyebilirsin.");
    }
  } catch (err) {
    durum.textContent = err.message;
  } finally {
    maskotIsi = null; iptal.hidden = true;
    try { localStorage.removeItem(SAKLAMA + "-maskot-is"); } catch { /* yok say */ }
    dugmeler.forEach((d) => d.disabled = false);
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
  tarif.value = d.dataset.ornekTarif;
  tarif.focus();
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
  const kb = kartBilgi(s.kart.tur);
  const uzun = kb.alanlar.some((a) => !a.liste && a.anahtar !== "istem" && String(s.kart[a.anahtar] || "").length > (s.kart.tur === "alinti" ? 90 : 34));
  if (uzun) u.push("Kart yazısı uzun, ekrana sığmayabilir. Kartta kısa tut; ayrıntıyı anlatıcı söylesin.");
  if (i === D.sahneler.length - 1 && D.sahneler.length > 1 && n && !s.metin.includes("?"))
    u.push("İpucu: son sahneyi bir soruyla bitirmek yorum getirir.");
  return u;
}
function kartOzet(k) {
  const kb = kartBilgi(k.tur);
  const ilk = kb.alanlar.map((a) => (a.liste ? (k[a.anahtar] || []).join(", ") : k[a.anahtar])).find((v) => v);
  return `${kb.ad}${ilk ? ": " + String(ilk).replace(/\*/g, "") : ""}`;
}
function cizSahneler() {
  const ol = $("#sahneler");
  ol.innerHTML = D.sahneler.map((s, i) => {
    const sec = i === D.secili, uyari = sahneUyarilari(s, i);
    return `<li class="sahne${sec ? " secili" : ""}" data-i="${i}">
      <div class="sahne-ozet" data-sec="${i}">
        <button type="button" class="sahne-no" aria-label="${i + 1}. sahneyi düzenle" aria-expanded="${sec}">${i + 1}</button>
        <img src="${esc(pozBilgi(s.poz).resim)}" alt="">
        <span class="sahne-metin">${esc(s.metin) || "<em>Metin yok</em>"}<small>${esc(kartOzet(s.kart))} · ~${Math.round(sahneSn(s))} sn${uyari.length ? " · ⚠ " + uyari.length : ""}</small></span>
        <span class="sahne-isler">
          <button class="ikon" data-is="yukari" title="Yukarı taşı" aria-label="Sahneyi yukarı taşı" ${i ? "" : "disabled"}>↑</button>
          <button class="ikon" data-is="asagi" title="Aşağı taşı" aria-label="Sahneyi aşağı taşı" ${i < D.sahneler.length - 1 ? "" : "disabled"}>↓</button>
          <button class="ikon" data-is="kopyala" title="Çoğalt" aria-label="Sahneyi çoğalt">⧉</button>
          <button class="ikon sil" data-is="sil" title="Sil" aria-label="Sahneyi sil">✕</button>
        </span>
      </div>
      ${sec ? sahneGovde(s, i, uyari) : ""}
    </li>`;
  }).join("");
  ozetGuncelle();
}
function sahneGovde(s, i, uyari) {
  const kb = kartBilgi(s.kart.tur);
  const alanlar = kb.alanlar.map((a) => {
    const id = `k-${i}-${a.anahtar}`;
    if (a.liste) return `<label class="alan genis"><span class="etiket">${esc(a.etiket)}</span>
      <textarea id="${id}" data-alan="${a.anahtar}" data-liste="1" rows="4" placeholder="${esc(a.ornek)}">${esc((s.kart[a.anahtar] || []).join("\n"))}</textarea></label>`;
    const yukle = s.kart.tur === "gorsel" && a.anahtar === "istem"
      ? `<label class="yazi-dugme kucuk detay">ya da resim yükle<input type="file" accept="image/*" data-resim hidden></label>` : "";
    return `<label class="alan${a.anahtar === "istem" ? " genis" : ""}"><span class="etiket">${esc(a.etiket)} ${yukle}</span>
      <input type="text" id="${id}" data-alan="${a.anahtar}" maxlength="200" placeholder="${esc(a.ornek)}" value="${esc(s.kart[a.anahtar] || "")}"></label>`;
  }).join("");
  return `<div class="sahne-govde">
    <label class="alan"><span class="etiket">Anlatıcı ne desin? <button class="soru" data-yardim="metin" aria-label="Yardım: anlatım metni">?</button></span>
      <textarea id="metin-${i}" data-metin rows="3" maxlength="600" placeholder="ör. Binlerce arı, tek bir lider olmadan yeni evini seçiyor.">${esc(s.metin)}</textarea>
      <span class="sayac" id="sayac-${i}">${kelimeSay(s.metin)} kelime · ~${Math.round(sahneSn(s))} sn</span></label>
    <div class="uyarilar" id="uyari-${i}">${uyari.map((u) => `<div class="uyari">${esc(u)}</div>`).join("")}</div>
    ${D.mod === "maskot" ? "" : `<div class="alan klip-alan">
      <label class="alan"><span class="etiket">Sinematik sahne tarifi</span>
        <textarea rows="2" data-video-istem maxlength="400" placeholder="Ör. Bulutların arasından doğan güneş, yavaş kamera hareketi">${esc(s.video_istemi || "")}</textarea></label>
      <label class="alan"><span class="etiket">Hazır klip yükle (MP4)</span><input type="file" data-klip accept="video/mp4,.mp4"></label>
      ${s.klip ? `<div class="satir"><span class="not">Klip yüklü</span><button type="button" class="dugme" data-is="klip-kaldir">Klibi kaldır</button></div>
        <p class="not">Kesintisiz hareket için klibin uzunluğunu sahnenin tahmini süresine yakın tut.</p>`
        : '<p class="not">Klip yüklemezsen stüdyo sahneyi tariften veya anlatım metninden üretir.</p>'}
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
  const toplam = taslakSn(D.sahneler);
  $("#sure-ozet").textContent = `${D.sahneler.length} sahne · tahmini ${sureYaz(toplam)}`;
}
function sahneSatiriniTazele(i) {  // yazarken bütün listeyi çizmeden özet satırını ve uyarıları günceller
  const s = D.sahneler[i], li = $(`.sahne[data-i="${i}"]`);
  if (!li) return;
  const uyari = sahneUyarilari(s, i);
  $(".sahne-metin", li).innerHTML = `${esc(s.metin) || "<em>Metin yok</em>"}<small>${esc(kartOzet(s.kart))} · ~${Math.round(sahneSn(s))} sn${uyari.length ? " · ⚠ " + uyari.length : ""}</small>`;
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
    if (is === "yukari" || is === "asagi") {
      const j = is === "yukari" ? i - 1 : i + 1;
      [D.sahneler[i], D.sahneler[j]] = [D.sahneler[j], D.sahneler[i]];
      D.secili = j;
    } else if (is === "kopyala") {
      D.sahneler.splice(i + 1, 0, JSON.parse(JSON.stringify(s))); D.secili = i + 1;
    } else if (is === "klip-kaldir") {
      delete s.klip;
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
$("#sahneler").addEventListener("input", (e) => {
  const li = e.target.closest(".sahne");
  if (!li) return;
  const i = +li.dataset.i, s = D.sahneler[i];
  if (e.target.matches("[data-metin]")) s.metin = e.target.value;
  else if (e.target.matches("[data-video-istem]")) { s.video_istemi = e.target.value; kaydet(); return; }
  else if (e.target.dataset.alan) {
    s.kart[e.target.dataset.alan] = e.target.dataset.liste ? e.target.value.split("\n").map((x) => x.trim()).filter(Boolean) : e.target.value;
  } else return;
  sahneSatiriniTazele(i); kareGuncelle(); kaydet();
});
$("#sahneler").addEventListener("change", async (e) => {
  if (!e.target.matches("[data-klip]") || !e.target.files[0]) return;
  const sahne = D.sahneler[+e.target.closest(".sahne").dataset.i];
  const fd = new FormData(); fd.append("dosya", e.target.files[0]);
  e.target.disabled = true;
  try {
    const r = await api("/api/klip-yukle", fd);
    if (!D.sahneler.includes(sahne)) return;
    sahne.klip = r.yol; cizSahneler(); kareGuncelle(); kaydet(); bildir("Sahne klibi yüklendi.");
  } catch (err) {
    e.target.value = ""; bildir(err.message, true);
  } finally { e.target.disabled = false; }
});
$("#sahneler").addEventListener("change", async (e) => {
  if (!e.target.matches("[data-resim]") || !e.target.files[0]) return;
  const i = +e.target.closest(".sahne").dataset.i, fd = new FormData();
  fd.append("dosya", e.target.files[0]);
  try {
    const r = await api("/api/yukle", fd);
    D.sahneler[i].kart.istem = r.yol; cizSahneler(); kareGuncelle(); kaydet(); bildir("Resim yüklendi.");
  } catch (err) { bildir(err.message, true); }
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
  D.sahneler = [yeniSahne()]; D.secili = 0; D.konu = ""; $("#konu").value = "";
  cizSahneler(); kareGuncelle(); kaydet();
});
$("#konu").addEventListener("input", (e) => { D.konu = e.target.value; kaydet(); });
let aiTaslagi;
$("#kurgu-hedef-sure").addEventListener("input", (e) => {
  const sure = e.target.valueAsNumber;
  if (Number.isSafeInteger(sure) && sure > 0) { D.hedefSure = sure; kaydet(); }
});
$("#kurgu-ai").addEventListener("click", async () => {
  const dugme = $("#kurgu-ai"), durum = $("#kurgu-ai-durum"), uygula = $("#kurgu-ai-uygula");
  const konu = D.konu.trim(), maskot = D.maskot, mod = D.mod;
  if (!konu) { durum.textContent = "Önce videonun konusunu yaz."; $("#konu").focus(); return; }
  const sureAlani = $("#kurgu-hedef-sure"), hedef = sureAlani.valueAsNumber;
  if (!Number.isSafeInteger(hedef) || hedef < 1) {
    durum.textContent = "Hedef süreyi saniye olarak pozitif bir tam sayı gir."; sureAlani.focus(); return;
  }
  if (D.bilgi.kurgu_saglayicilari?.Gemini === false) {
    durum.textContent = "Gemini bağlantısı bu stüdyoda hazır değil. Sahneleri elle düzenleyebilirsin.";
    return;
  }
  aiTaslagi = null; uygula.hidden = true; dugme.disabled = true;
  $("#kurgu-taslak-icerik").hidden = true;
  durum.textContent = "Anlatım metni ve sahneler hazırlanıyor…";
  try {
    const sonuc = await api("/api/kurgu", {
      konu, maskot, mod, saglayici: "Gemini", hedef_sure_sn: hedef,
    });
    aiTaslagi = { ...sonuc, maskot, konu, hedef, mod };
    durum.textContent = `${sonuc.sahneler.length} sahne · Hedef ${sureYaz(hedef)} · Taslak ~${sureYaz(taslakSn(sonuc.sahneler))}`;
    $("#kurgu-taslak-sahneler").replaceChildren(...sonuc.sahneler.map((s) => {
      const satir = document.createElement("li");
      satir.textContent = s.metin;
      return satir;
    }));
    $("#kurgu-taslak-icerik").hidden = false;
    uygula.hidden = false;
  } catch (err) {
    durum.textContent = err.message;
  } finally {
    dugme.disabled = false;
  }
});
$("#kurgu-ai-uygula").addEventListener("click", () => {
  if (!aiTaslagi) return;
  const durum = $("#kurgu-ai-durum");
  if (D.mod !== aiTaslagi.mod || D.maskot !== aiTaslagi.maskot || D.konu.trim() !== aiTaslagi.konu ||
      $("#kurgu-hedef-sure").valueAsNumber !== aiTaslagi.hedef) {
    durum.textContent = "Konu, maskot veya hedef süre değişti. Yeni bir taslak oluştur.";
    return;
  }
  if (D.sahneler.some((s) => s.metin.trim()) && !window.confirm("Mevcut sahnelerin yerine yapay zekâ taslağı aktarılsın mı?")) return;
  D.sahneler = aiTaslagi.sahneler;
  D.secili = 0;
  aiTaslagi = null;
  $("#kurgu-ai-uygula").hidden = true;
  $("#kurgu-taslak-icerik").hidden = true;
  durum.textContent = "Taslak aktarıldı. Anlatım metnini, pozları ve kartları düzenleyebilirsin.";
  cizSahneler(); kareGuncelle(); kaydet();
});
function ornekKurgu() {
  const o = D.bilgi.ornek;
  D.konu = o.konu; $("#konu").value = o.konu;
  const pozlar = maskotBilgi().pozlar.map((p) => p.ad);
  D.sahneler = o.sahneler.map((s) => ({ metin: s.metin, poz: pozlar.includes(s.poz) ? s.poz : pozBilgi("anlatiyor").ad, kart: { ...s.kart } }));
  D.secili = 0;
}

// canlı sahne önizlemesi: videodakiyle aynı HTML, iframe içinde ölçeklenir
let kareSayac, kareSira = 0;
function gorunum() {
  return { tema: D.tema, altyazi_konum: D.altyaziKonum, altyazi_boyut: D.altyaziBoyut, maskot_konum: D.maskotKonum };
}
function kareGuncelle() {
  clearTimeout(kareSayac);
  const sira = ++kareSira;
  kareSayac = setTimeout(async () => {
    const s = D.sahneler[D.secili];
    if (!s) return;
    $("#onizleme-baslik").textContent = `Sahne ${D.secili + 1} / ${D.sahneler.length}`;
    try {
      const html = await api("/api/kare", { mod: D.mod, maskot: D.maskot, sahne: s, gorunum: gorunum() });
      if (sira === kareSira) {
        $("#kare").srcdoc = html;
        $("#kare-durum").textContent = D.mod !== "maskot" && !s.klip
          ? "Sinematik klip, video üretilirken hazırlanacak."
          : "Yerleşim önizlemesi. Ses ve altyazı zamanlaması üretimde eklenir.";
      }
    } catch {
      if (sira === kareSira) {
        $("#kare").srcdoc = "";
        $("#kare-durum").textContent = "Önizleme yüklenemedi. Tekrar oynat düğmesiyle yeniden dene.";
      }
    }
  }, 350);
}
function kareOlcekle() {
  const k = $(".telefon");
  if (k) $("#kare").style.transform = `scale(${k.clientWidth / 1080})`;
}
new ResizeObserver(kareOlcekle).observe($(".telefon"));
$("#kare-yenile").addEventListener("click", () => { kareSira++; kareGuncelle(); });

function senaryo() {
  return { mod: D.mod, maskot: D.maskot, konu: D.konu, sahneler: D.sahneler, gorunum: gorunum(), ses: D.ses, muzik: D.muzik,
           muzik_seviye: D.muzikSeviye, telaffuz: D.telaffuz };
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
    alan.innerHTML = `<a href="${esc(is.sonuc.resim)}" target="_blank" rel="noopener"><img src="${esc(is.sonuc.resim)}?${Date.now()}" alt="Bütün sahnelerden birer kare"></a>
      <p class="not ortali">Büyütmek için resme tıkla.</p>`;
  } catch (err) { alan.innerHTML = `<div class="hata-kutu">${esc(err.message)}</div>`; }
  dugme.disabled = false;
});

// ── 3 · ses ve görünüm ───────────────────────────────────────────────────────────────────────────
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
  $("#sesler").innerHTML = D.bilgi.sesler.map((s) =>
    `<div class="secim" role="button" tabindex="0" data-ses="${esc(s.etiket)}" aria-pressed="${s.etiket === D.ses}">
      <button class="cal" data-cal="${esc(s.ornek)}" aria-label="${esc(s.ad)} sesini dinle">▶</button>
      <span class="secim-ad">${esc(s.ad)}<small>${esc(s.grup)}</small></span></div>`).join("");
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
  $("#temalar").innerHTML = D.bilgi.temalar.map((t) =>
    `<button class="tema" data-tema="${esc(t.ad)}" aria-pressed="${t.ad === D.tema}">
      ${t.ornek ? `<img src="${esc(t.ornek)}" alt="">` : `<span style="aspect-ratio:9/16;border-radius:10px;background:${esc(t.renkler[0])}"></span>`}
      ${esc(t.ad[0].toUpperCase() + t.ad.slice(1))}</button>`).join("");
  $("#altyazi-konum").value = D.altyaziKonum; $("#altyazi-boyut").value = D.altyaziBoyut;
  $("#maskot-konum").value = D.maskotKonum; $("#telaffuz").checked = D.telaffuz;
  $("#muzik-seviye").value = D.muzikSeviye; $("#seviye-yazi").textContent = Math.round(D.muzikSeviye * 100);
}
function secimTikla(kap, isle) {
  const f = (e) => {
    if (e.type === "keydown" && e.target.closest("button")) return;  // düğmede Enter zaten click üretir
    const c = e.target.closest("[data-cal]");
    if (c) { e.stopPropagation(); return cal(c, c.dataset.cal); }
    const kart = e.target.closest(".secim, .tema");
    if (kart && (e.type === "click" || e.key === "Enter" || e.key === " ")) { e.preventDefault(); isle(kart); kaydet(); }
  };
  kap.addEventListener("click", f); kap.addEventListener("keydown", f);
}
secimTikla($("#sesler"), (k) => { D.ses = k.dataset.ses; cizSesler(); });
secimTikla($("#muzikler"), (k) => {
  if (k.dataset.muzik) D.muzik = { tur: "hazir", ad: k.dataset.muzik };
  else if (k.dataset.muzikYok) D.muzik = { tur: "yok" };
  cizMuzikler();
});
secimTikla($("#temalar"), (k) => { D.tema = k.dataset.tema; cizTemalar(); kareGuncelle(); });
$("#altyazi-konum").addEventListener("change", (e) => { D.altyaziKonum = e.target.value; kaydet(); });
$("#altyazi-boyut").addEventListener("input", (e) => { D.altyaziBoyut = +e.target.value; kaydet(); });
$("#maskot-konum").addEventListener("change", (e) => { D.maskotKonum = e.target.value; kaydet(); });
$("#telaffuz").addEventListener("change", (e) => { D.telaffuz = e.target.checked; kaydet(); });
$("#muzik-seviye").addEventListener("input", (e) => {
  D.muzikSeviye = +e.target.value; $("#seviye-yazi").textContent = Math.round(D.muzikSeviye * 100); kaydet();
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
function engeller() {
  const e = [];
  D.sahneler.forEach((s, i) => { if (!s.metin.trim()) e.push(`${i + 1}. sahnenin anlatım metni boş.`); });
  if (!D.ses) e.push("Anlatıcı sesi seçilmedi.");
  return e;
}
function cizOzet() {
  const ses = D.bilgi.sesler.find((s) => s.etiket === D.ses);
  const muzik = D.muzik.tur === "hazir" ? D.muzik.ad : D.muzik.tur === "dosya" ? "Kendi müziğin" : "Müziksiz";
  const toplam = D.sahneler.reduce((t, s) => t + sahneSn(s), 0) + 0.8;
  $("#ozet").innerHTML = `<h2>Özet</h2><dl>
    <dt>Konu</dt><dd>${esc(D.konu || "—")}</dd>
    <dt>Üretim türü</dt><dd>${MOD_ADLARI[D.mod]}</dd>
    ${D.mod === "video" ? "" : `<dt>Maskot</dt><dd>${esc(maskotBilgi().ad)}</dd>`}
    ${D.mod === "maskot" ? "" : `<dt>Yeni klip</dt><dd>${D.sahneler.filter((s) => !s.klip).length} sahne için FLUX ve Wan çalışacak.</dd>`}
    <dt>Sahneler</dt><dd>${D.sahneler.length} sahne, tahmini ${sureYaz(toplam)}</dd>
    <dt>Anlatıcı</dt><dd>${esc(ses ? ses.ad : "—")}</dd>
    <dt>Müzik</dt><dd>${esc(muzik)}</dd>
    <dt>Tema</dt><dd>${esc(D.tema)}</dd></dl>
    <div class="satir"><button class="yazi-dugme" data-git="2">Kurguyu düzenle</button><button class="yazi-dugme" data-git="3">Sesi değiştir</button></div>`;
  const e = engeller();
  $("#uret").disabled = !!e.length;
  $("#uret-uyari").innerHTML = e.length ? e.map(esc).join("<br>")
    : "";
}
const ASAMALAR = [["hazirlik", "Hazırlık"], ["gorsel", "Görsel kartlar çiziliyor"], ["ses", "Seslendirme"],
  ["klip", "Sahne klipleri"], ["altyazi", "Altyazı zamanlaması"], ["muzik", "Fon müziği"], ["animasyon", "Animasyon ve kayıt"]];
const LOG_ASAMA = { 0: "gorsel", 1: "ses", 2: "altyazi", 3: "muzik", 4: "animasyon" };
function asamaCiz(is) {
  const gorselVar = D.mod !== "video" && D.sahneler.some((s) => s.kart.tur === "gorsel" && s.kart.istem && !/^[A-Za-z]:\\/.test(s.kart.istem));
  const liste = ASAMALAR.filter(([k]) => (k !== "gorsel" || gorselVar) && (k !== "klip" || D.mod !== "maskot") && (k !== "muzik" || D.muzik.tur !== "yok"));
  let simdi = "hazirlik";
  (is?.log || []).forEach((l) => {
    const m = /^([0-4])\/4/.exec(l);
    if (m) simdi = LOG_ASAMA[m[1]];
    else if (/^Klip \d+\//.test(l)) simdi = "klip";
  });
  const bitti = is?.durum === "bitti", sira = liste.findIndex(([k]) => k === simdi);
  $("#asamalar").innerHTML = liste.map(([k, ad], i) =>
    `<li class="${bitti || i < sira ? "bitti" : i === sira ? "suruyor" : ""}">${ad}</li>`).join("");
  if (is) {
    const s = is.gecen_sn;
    const parca = [...(is.log || [])].reverse().map((l) => /parça (\d+)\/(\d+)/.exec(l)).find(Boolean);
    $("#gecen").textContent = `Geçen süre: ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`
      + (simdi === "ses" && parca ? ` · ${parca[1]}. sahne okunuyor (toplam ${parca[2]})` : "");
    $("#gunluk").textContent = is.log.slice(-60).join("\n");
  }
}
function uretGorunum(hal) {
  ["hazir", "suruyor", "bitti"].forEach((h) => ($(`#uret-${h}`).hidden = h !== hal));
}
function sonucuGoster(sonuc) {
  uretGorunum("bitti");
  $("#sonuc-video").src = sonuc.video; $("#indir").href = sonuc.video;
  $("#indir").download = sonuc.ad || "video.mp4";
  $("#sonuc-bilgi").textContent = sonuc.sure_sn ? `${sureYaz(sonuc.sure_sn)} · Dikey MP4` : "Dikey MP4";
  const altyazi = $("#altyazi-indir");
  altyazi.hidden = !sonuc.altyazi;
  if (sonuc.altyazi) altyazi.href = sonuc.altyazi;
  else altyazi.removeAttribute("href");
  $("#sonuc-yol").textContent = `Kaydedildi: ${sonuc.klasor}`;
}
$("#video-gecmisi").addEventListener("toggle", async (e) => {
  if (!e.target.open) return;
  const liste = $("#video-gecmisi-liste");
  liste.textContent = "Videolar yükleniyor…";
  try {
    const videolar = await api("/api/videolar");
    if (!videolar.length) { liste.textContent = "Henüz kaydedilmiş video yok."; return; }
    liste.replaceChildren(...videolar.map((v) => {
      const dugme = document.createElement("button");
      dugme.type = "button";
      dugme.className = "dugme";
      dugme.textContent = v.baslik || v.ad.replace(/^\d{8}_\d{6}_/, "").replace(/(?:_[0-9a-f]{8})?\.mp4$/, "").replace(/_/g, " ");
      dugme.addEventListener("click", () => {
        if (D.isId) return bildir("Videonun üretimi devam ediyor. Bitince önceki videoyu açabilirsin.");
        sonucuGoster(v);
      });
      return dugme;
    }));
  } catch { liste.textContent = "Videolar yüklenemedi. Bölümü kapatıp yeniden aç."; }
});
async function uretimiIzle(id) {
  D.isId = id; uretGorunum("suruyor"); $("#uret-hata").hidden = true; asamaCiz(null);
  try { localStorage.setItem(SAKLAMA + "-is", id); } catch { /* yok say */ }
  try {
    const is = await isBekle(id, asamaCiz);
    if (is.durum === "bitti") {
      sonucuGoster(is.sonuc);
      bildir("Video hazır!");
    } else {
      uretGorunum("hazir");
      const h = $("#uret-hata"); h.hidden = false;
      h.textContent = is.durum === "iptal" ? "Üretim durduruldu." : `Üretim tamamlanamadı:\n${(is.hata || "").split("\n").slice(0, 6).join("\n")}`;
    }
  } catch (err) { uretGorunum("hazir"); bildir(err.message, true); }
  try { localStorage.removeItem(SAKLAMA + "-is"); } catch { /* yok say */ }
  D.isId = null; D.bilgi.mesgul = false; cizOzet();
}
$("#uret").addEventListener("click", async () => {
  const dugme = $("#uret");
  dugme.disabled = true;
  try { const { id } = await api("/api/uret", senaryo()); uretimiIzle(id); }
  catch (err) { bildir(err.message, true); }
  finally { cizOzet(); }
});
$("#iptal").addEventListener("click", async () => { await api("/api/iptal", {}); bildir("Durduruluyor…"); });
$("#yeni-video").addEventListener("click", () => { uretGorunum("hazir"); adimaGit(2); });

// ── yardım baloncukları ──────────────────────────────────────────────────────────────────────────
const baloncuk = $("#baloncuk");
let baloncukSahibi = null;
document.addEventListener("click", (e) => {
  const s = e.target.closest(".soru, .soru-ic");
  if (s) {
    e.preventDefault(); e.stopPropagation();
    if (baloncukSahibi === s && !baloncuk.hidden) { baloncuk.hidden = true; return; }
    const [b, m] = YARDIM[s.dataset.yardim] || ["Yardım", ""];
    $("h4", baloncuk).textContent = b; $("p", baloncuk).textContent = m;
    baloncuk.hidden = false; baloncukSahibi = s;
    const r = s.getBoundingClientRect(), g = baloncuk.offsetWidth;
    baloncuk.style.left = `${Math.max(12, Math.min(window.scrollX + r.left - 12, window.scrollX + innerWidth - g - 12))}px`;
    baloncuk.style.top = `${window.scrollY + r.bottom + 8}px`;
    return;
  }
  if (!e.target.closest("#baloncuk")) baloncuk.hidden = true;
  const git = e.target.closest("[data-git]");
  if (git) adimaGit(+git.dataset.git);
}, true);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") baloncuk.hidden = true;
  if ((e.key === "Enter" || e.key === " ") && e.target.matches(".soru-ic")) e.target.click();
});
$$(".adim").forEach((a) => a.addEventListener("click", () => adimaGit(+a.dataset.adim)));

// ── detaylı mod ve rehber ────────────────────────────────────────────────────────────────────────
$("#detay-modu").addEventListener("change", (e) => {
  document.body.classList.toggle("detayli", e.target.checked);
  try { localStorage.setItem(SAKLAMA + "-detay", e.target.checked ? "1" : ""); } catch { /* yok say */ }
});
let rehberSira = 0;
function rehberCiz() {
  const [b, m, poz] = REHBER[rehberSira];
  $("#rehber-baslik").textContent = b; $("#rehber-metin").textContent = m;
  $("#rehber-resim").style.backgroundImage = `url("${pozBilgi(poz).resim}")`;
  $("#rehber-noktalar").innerHTML = REHBER.map((_, i) => `<i class="${i === rehberSira ? "etkin" : ""}"></i>`).join("");
  $("#rehber-ileri").textContent = rehberSira === REHBER.length - 1 ? "Başlayalım" : "İleri";
}
function rehberAc() { rehberSira = 0; rehberCiz(); $("#rehber").hidden = false; $("#rehber-ileri").focus(); }
function rehberKapat() {
  $("#rehber").hidden = true;
  try { localStorage.setItem(SAKLAMA + "-rehber", "1"); } catch { /* yok say */ }
}
$("#rehber-ac").addEventListener("click", rehberAc);
$("#rehber-atla").addEventListener("click", rehberKapat);
$("#rehber-ileri").addEventListener("click", () => {
  if (rehberSira === REHBER.length - 1) return rehberKapat();
  rehberSira++; rehberCiz();
});

// ── açılış ───────────────────────────────────────────────────────────────────────────────────────
(async function baslat() {
  try { D.bilgi = await api("/api/bilgi"); }
  catch (err) { document.querySelector("main").innerHTML = `<div class="hata-kutu">Sunucuya ulaşılamadı: ${esc(err.message)}</div>`; return; }
  const t = yukle();
  if (t && t.sahneler?.length) Object.assign(D, t);
  if (!D.bilgi.maskotlar.some((m) => m.klasor === D.maskot)) D.maskot = D.bilgi.maskotlar[0].klasor;
  if (!D.sahneler.length) ornekKurgu();
  if (!D.bilgi.sesler.some((s) => s.etiket === D.ses))
    D.ses = (D.bilgi.sesler.find((s) => s.ad.startsWith("Sıcak, derin erkek")) || D.bilgi.sesler[0])?.etiket;
  if (D.muzik.tur === "hazir" && !D.bilgi.muzikler.some((m) => m.ad === D.muzik.ad)) {
    const ornek = D.bilgi.muzikler.find((m) => m.ornek);
    D.muzik = ornek ? { tur: "hazir", ad: ornek.ad } : { tur: "yok" };
  }
  if (!D.bilgi.temalar.some((x) => x.ad === D.tema)) D.tema = "krem";
  D.secili = Math.min(D.secili, D.sahneler.length - 1);
  $("#konu").value = D.konu || "";
  $("#kurgu-hedef-sure").value = D.hedefSure;
  let detay = "", rehberGoruldu = "", isId = null, maskotIsId = null;
  try { detay = localStorage.getItem(SAKLAMA + "-detay"); rehberGoruldu = localStorage.getItem(SAKLAMA + "-rehber"); isId = localStorage.getItem(SAKLAMA + "-is"); maskotIsId = localStorage.getItem(SAKLAMA + "-maskot-is"); } catch { /* yok say */ }
  $("#detay-modu").checked = !!detay; document.body.classList.toggle("detayli", !!detay);
  cizMaskotlar(); modCiz();
  adimaGit(D.adim || 1);
  if (isId) { adimaGit(4); uretimiIzle(isId); }
  if (maskotIsId) maskotIsiniYurut(null, maskotIsId);
  if (!rehberGoruldu) rehberAc();
})();
