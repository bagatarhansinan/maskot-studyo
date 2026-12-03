"""Maskotlu anlatım videosu (Reels tarzı): üstte animasyonlu kart, ortada kelime kelime altyazı, altta poz
değiştiren maskot. Çizim HyperFrames (Apache-2.0) ile, animasyonlar saf CSS (GSAP yok).

python uretim/anlatim.py senaryo.json cikti_klasoru [--yeniden-dene-sahne N]

Önbellek ve kurtarma:
  - Doğrulanmış ara çıktılar (ses parçaları, görsel kartlar, sahne klipleri, müzik) parmak iziyle saklanır.
  - Yarım yazılmış dosyalar tamamlanmış sayılmaz (atomik .tmp -> os.replace + doğrulama).
  - Metin, motor, görsel veya ses değiştiğinde yalnız bundan etkilenen çıktılar geçersiz kılınır.
"""
import difflib
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uretim.ek_motor import sahne_kaynak_coz  # noqa: E402
from uretim.maskot_gorsel import maskot_katmani  # noqa: E402
from uretim.ortak import ACE_PY, KOK, TTS_PY, ffmpeg_yolu, hyperframes_yolu, sonuc_oku  # noqa: E402
from uretim.qa import video_bilgisi  # noqa: E402
from uretim.buyume import emoji_bul, marka_html_css, sfx_zamanlari  # noqa: E402

DURUM_ONEKI = "DURUM_JSON:"

_TR_ESLEME = str.maketrans("ıİ", "ii")
_SAYI_SOZLERI = dict(zip(
    ("sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz",
     "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan", "yüz"),
    (*range(10), *range(10, 101, 10)),
))


def _durum_yaz(olay, **alanlar):
    print(f"{DURUM_ONEKI}{json.dumps({'olay': olay, **alanlar}, ensure_ascii=False)}", flush=True)


def ses_parca_parmak_izi(metin, ses_kaynak, motor):
    """Ses parçası önbellek anahtarı. VoxCPM'de eski biçim korunur (mevcut önbellekler geçerli kalsın)."""
    veri = {"metin": metin, "ses": ses_kaynak}
    if motor and motor != "voxcpm":
        veri["motor"] = motor
    return _parmak_izi(veri)


def _ses_motoru():
    from uretim.ayarlar import studyo_ayar_oku
    ayar = studyo_ayar_oku()
    return "voxcpm" if ayar.get("bulut_kapali") == "1" else (ayar.get("ses_motoru") or "voxcpm")


def _parmak_izi(veri):
    ham = json.dumps(veri, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(ham).hexdigest()[:20]


def _dosya_surumu(yol):
    try:
        bilgi = os.stat(yol) if yol else None
    except FileNotFoundError:
        return None
    return [bilgi.st_size, bilgi.st_mtime_ns] if bilgi else None


def _altyazi_zamanlarini_al(anlatim, metin, onbellek, zamanlayici):
    """Aynı ses ve metinle yeniden montajda Whisper zamanlarını tekrar kullan."""
    ozet = hashlib.sha256()
    with open(anlatim, "rb") as f:
        for blok in iter(lambda: f.read(1024 * 1024), b""):
            ozet.update(blok)
    fp = _parmak_izi({"surum": 1, "ses": ozet.hexdigest(), "metin": metin})
    kayit = onbellek.get("altyazi") or {}
    if kayit.get("fp") == fp and kayit.get("kelimeler"):
        return kayit["kelimeler"], True
    kelimeler = hizala(zamanlayici(anlatim), metin)
    if kelimeler:
        onbellek["altyazi"] = {"fp": fp, "kelimeler": kelimeler}
    return kelimeler, False


def _onbellek_oku(klasor):
    yol = os.path.join(klasor, "onbellek.json")
    if os.path.isfile(yol):
        try:
            with open(yol, encoding="utf-8") as f:
                veri = json.load(f)
            if isinstance(veri, dict):
                return veri
        except (OSError, ValueError):
            pass
    return {"ses": {}, "gorsel": {}, "klip": {}, "muzik": {}}


def _onbellek_kaydet(klasor, veri):
    yol = os.path.join(klasor, "onbellek.json")
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
    os.replace(gecici, yol)


def _esleme_metni(metin):
    metin = unicodedata.normalize("NFKD", metin.translate(_TR_ESLEME).casefold())
    return re.sub(r"\W", "", metin)


def _yuzde_degeri(deger):
    metin = str(deger).strip("% ").replace(",", ".")
    try:
        return max(0.0, min(100.0, float(metin)))
    except ValueError:
        sozler = metin.split()
        sozler = [s for s in sozler if _esleme_metni(s) != "yuzde"]
        sayilar = {_esleme_metni(s): n for s, n in _SAYI_SOZLERI.items()}
        if 1 <= len(sozler) <= 2 and all(_esleme_metni(s) in sayilar for s in sozler):
            return min(100.0, float(sum(sayilar[_esleme_metni(s)] for s in sozler)))
        return 0.0


NPX = shutil.which("npx.cmd") or os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "nodejs", "npx.cmd")
HF_SURUM = "hyperframes@0.9.102"
SON_PAY = 0.45  # son sahne bitince doğal, tutarlı kapanış payı (sn)

# Panelde "Kart içeriği" alanı | ile bölünür; * ile başlayan alan kalan tüm parçaları liste olarak alır
KART_ALANLARI = {
    "baslik": ["yazi"],
    "sayi": ["ust", "alt", "rozet"],
    "komut": ["yazi"],
    "liste": ["baslik", "*maddeler"],
    "adimlar": ["baslik", "*maddeler"],
    "vurgu": ["ust", "yazi"],
    "karsilastirma": ["sol_baslik", "sol", "sag_baslik", "sag"],
    "ilerleme": ["etiket", "yuzde"],
    "alinti": ["yazi", "kaynak"],
    "gorsel": ["istem", "yazi"],  # istem: FLUX tarifi ya da var olan resim dosyası
}
TEMALAR = {  # zemin, kart, yazı, çizgi/gölge, vurgu, ikincil vurgu
    "krem": ("#FBF1E3", "#FFFDF8", "#221814", "#2A1E1A", "#D93829", "#1D6FB8"),
    "koyu": ("#0F111A", "#1B1E2E", "#F5F3EE", "#08090F", "#FF6358", "#5CC8FF"),
    "pastel": ("#E6F4F3", "#FFFFFF", "#1D2C38", "#23313D", "#E25E4C", "#2B7A9E"),
    "gece": ("#080E1A", "#121C30", "#F0F6FC", "#04070D", "#FF5C8A", "#2CE6C8"),
}
MUZIK_TARZLARI = {  # panelde örneği dinlenen hazır fon müzikleri (ACE-Step tarifi)
    "Neşeli lo-fi": "light playful lo-fi beat, soft plucked synths, warm and upbeat, no vocals",
    "Merak / gizem": "mysterious ambient pads, slow pulsing bass, curious and suspenseful, no vocals",
    "Enerjik pop": "energetic modern pop instrumental, punchy drums, bright synths, motivating, no vocals",
    "Sakin piyano": "calm soft piano, gentle and warm, slow tempo, minimal, no vocals",
    "Belgesel orkestral": "cinematic documentary orchestral, light strings and soft percussion, inspiring, no vocals",
}
ORNEKLER = os.path.join(KOK, "animasyon", "ornekler")  # müzik ve tema örnek dosyaları
ALTYAZI_KONUM = {"ust": "top:120px", "orta": "top:840px", "alt": "top:auto; bottom:210px"}
EN_BOY_ORANLARI = {
    "9:16": {"genislik": 1080, "yukseklik": 1920, "etiket": "9:16 Dikey (Shorts / Reels)", "data_res": "portrait", "sinif": "oran-9x16"},
    "16:9": {"genislik": 1920, "yukseklik": 1080, "etiket": "16:9 Yatay (YouTube)", "data_res": "landscape", "sinif": "oran-16x9"},
    "1:1": {"genislik": 1080, "yukseklik": 1080, "etiket": "1:1 Kare (Instagram / LinkedIn)", "data_res": "square", "sinif": "oran-1x1"},
}
ALTYAZI_STILLERI = {
    "kutu": "Karaoke kutu (varsayılan)",
    "dis_cizgi": "Kalın dış çizgi (arka plansız)",
    "minimal": "Minimal cam",
    "hormozi": "Hormozi vurgu (sarı-kalın)",
    "emoji": "Emoji + ses efekti",
}


def yerlesim_denetle(ayar):
    """Dikey 1080x1920 ekranda altyazı, kart ve maskot örtüşme risklerini döndürür."""
    uyarilar = []
    mod = ayar.get("mod", "maskot")
    altyazi_konum = ayar.get("altyazi_konum", "orta")
    altyazi_boyut = int(ayar.get("altyazi_boyut", 52))
    maskot_konum = ayar.get("maskot_konum", "orta")
    if mod != "video":
        if altyazi_konum == "alt" and maskot_konum == "orta" and mod == "maskot":
            uyarilar.append("Altyazı altta ve maskot ortada: maskot yukarı kaydırılarak çakışma önlendi.")
        if altyazi_boyut >= 68:
            uyarilar.append("Altyazı boyutu çok büyük; uzun kelimeler kart veya maskot bölgesine yaklaşabilir.")
    return uyarilar


def kart_coz(tur, icerik):
    """Panel satırı -> kart sözlüğü. 'liste', 'Başlık | madde 1 | madde 2' gibi."""
    if tur not in KART_ALANLARI:
        raise ValueError(f"Bilinmeyen kart türü: {tur} (geçerli: {', '.join(KART_ALANLARI)})")
    parcalar = [p.strip() for p in (icerik or "").split("|")]
    alanlar = KART_ALANLARI[tur]
    kart = {"tur": tur}
    if alanlar[-1].startswith("*"):
        kart.update(zip(alanlar[:-1], parcalar))
        kart[alanlar[-1][1:]] = [p for p in parcalar[len(alanlar) - 1:] if p]
    else:
        kart.update(zip(alanlar, parcalar))
    return kart


def vurgu(metin):
    """HTML kaçışı + *x* -> <em>x</em>."""
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", html.escape(str(metin)))


def kart_html(kart, bas, gorsel_src=None):
    """Sahne kartı. CSS gecikmeleri klibin kendi başlangıcına göredir (HyperFrames böyle sarar)."""
    tur, k = kart.get("tur", "baslik"), lambda a: vurgu(kart.get(a, ""))
    d = "0.15s" if bas else "-1s"  # ilk kare boş kalmasın (sosyal medyada kapak olur)
    if tur == "sayi":
        return (f'<div class="kart sayi" style="--d:{d}"><div class="pencere"><i></i><i></i><i></i></div>'
                f'<div class="ust">{k("ust")}</div><div class="alt">{k("alt")}</div>'
                + (f'<div class="rozet" style="--d:0.7s">{k("rozet")}</div>' if kart.get("rozet") else "") + "</div>")
    if tur == "komut":
        yazi = kart.get("yazi", "")
        uzunluk = max(1, len(yazi.replace("*", "")))
        if uzunluk > 33:
            return kart_html({"tur": "baslik", "yazi": yazi}, bas)
        boyut = min(56, 1050 // uzunluk)
        return (f'<div class="kart komut" style="--d:{d};--komut-boyutu:{boyut}px"><div class="kutu">'
                f'<span class="yaz" style="--n:{uzunluk};--d2:0.5s">{vurgu(yazi)}</span>'
                f'<b class="imlec"></b></div><div class="gonder">↑</div></div>')
    if tur == "liste":
        maddeler = "".join(f'<li style="--d:{0.4 + i * 0.45:.2f}s">{vurgu(m)}</li>'
                           for i, m in enumerate(kart.get("maddeler", [])))
        return f'<div class="kart liste" style="--d:{d}"><h2>{k("baslik")}</h2><ul>{maddeler}</ul></div>'
    if tur == "adimlar":
        maddeler = kart.get("maddeler") or []
        gorunen = 6
        satirlar = "".join(
            f'<li style="--adim-d:{0.10 + i * 0.12 if bas else -1:.2f}s"><span>{vurgu(m)}</span></li>'
            for i, m in enumerate(maddeler[:gorunen])
        )
        baslik = f'<h2>{k("baslik")}</h2>' if kart.get("baslik") else ""
        kalan = len(maddeler) - gorunen
        devam = f'<p class="adim-devam">+{kalan} adım</p>' if kalan > 0 else ""
        boyut = 44 if len(maddeler) <= 3 else 36 if len(maddeler) <= 4 else 30  # az adım büyük, okunur yazılsın
        return f'<div class="kart adimlar" style="--d:{d};--adim-boyut:{boyut}px">{baslik}<ol>{satirlar}</ol>{devam}</div>'
    if tur == "vurgu":
        ust = f'<div class="vurgu-ust">{k("ust")}</div>' if kart.get("ust") else ""
        return (f'<div class="kart vurgu" style="--d:{d};--vurgu-d:{"0.25s" if bas else "-1s"}">'
                f'{ust}<p>{k("yazi")}</p></div>')
    if tur == "karsilastirma":
        return (f'<div class="kart kars" style="--d:{d}">'
                f'<div class="taraf"><small>{k("sol_baslik")}</small><b>{k("sol")}</b></div><div class="ok">→</div>'
                f'<div class="taraf sag" style="--d:0.7s"><small>{k("sag_baslik")}</small><b>{k("sag")}</b></div></div>')
    if tur == "ilerleme":
        yuzde = _yuzde_degeri(kart.get("yuzde", ""))
        return (f'<div class="kart ilerleme" style="--d:{d}"><div class="etiket">{k("etiket")}'
                f'<b>%{yuzde:g}</b></div><div class="cubuk"><i style="--y:{yuzde}%"></i></div></div>')
    if tur == "alinti":
        return (f'<div class="kart alinti" style="--d:{d}"><span class="tirnak">“</span><p>{k("yazi")}</p>'
                + (f'<cite>— {k("kaynak")}</cite>' if kart.get("kaynak") else "") + "</div>")
    if tur == "gorsel" and gorsel_src:
        return (f'<div class="kart gorsel" style="--d:{d}"><img src="{html.escape(gorsel_src)}" alt="">'
                + (f'<p>{k("yazi")}</p>' if kart.get("yazi") else "") + "</div>")
    boyut = 78 if len(kart.get("yazi", "")) <= 35 else 60 if len(kart.get("yazi", "")) <= 80 else 46
    return f'<div class="kart baslik" style="--d:{d};--baslik-boyutu:{boyut}px">{k("yazi")}</div>'


def hizala(kelimeler, metin):
    """Whisper kelime zamanlarını senaryo kelimelerine taşır: altyazı senaryoyla birebir aynı olur."""
    hedef = metin.split()
    if not kelimeler or not hedef:
        return []
    es = difflib.SequenceMatcher(a=[_esleme_metni(w) for w, _, _ in kelimeler],
                                 b=[_esleme_metni(w) for w in hedef], autojunk=False)
    sonuc = []
    for islem, a1, a2, b1, b2 in es.get_opcodes():
        if b1 == b2:
            continue
        if islem == "equal":
            sonuc.extend((hedef[k], bas, bit)
                         for k, (_, bas, bit) in zip(range(b1, b2), kelimeler[a1:a2]))
            continue
        if a1 == a2:
            bas = bit = sonuc[-1][2] if sonuc else kelimeler[0][1]
        else:
            bas, bit = kelimeler[a1][1], kelimeler[a2 - 1][2]
        adim = (bit - bas) / (b2 - b1)
        sonuc += [(hedef[k], bas + adim * (k - b1), bas + adim * (k - b1 + 1)) for k in range(b1, b2)]
    return sonuc


_SORU_PARCACIK_RE = re.compile(r"^(?:mı|mi|mu|mü)(?:sınız|siniz|sunuz|sünüz|sın|sin|sun|sün|yım|yim|yum|yüm|yız|yiz|yuz|yüz)?[?!.,…]*$", re.IGNORECASE)


def altyazi_grupla(kelimeler, sahne_kelime_sayilari=None, altyazi_boyut=52, max_kelime=4):
    """Prova, gömülü MP4 altyazısı ve SRT için tek kanonik altyazı zaman çizelgesi üretir.

    - Sahne sınırlarını asla aşmaz (önceki sahnenin son kelimesi ile sonrakinin ilk kelimesi birleşmez).
    - Noktalama ve Türkçe soru eklerini ('değişti mi?' gibi) mümkünse birlikte tutar.
    - Altyazı boyutuna göre karakter sınırını ayarlar (360x640 telefonda iki satırda temiz okunur).
    """
    if not kelimeler:
        return []
    # Zaten gruplanmış liste verilmişse doğrudan döndür
    if isinstance(kelimeler[0], dict) and "kelimeler" in kelimeler[0]:
        return kelimeler

    max_kar = max(18, min(32, round(28 * 52 / max(36, int(altyazi_boyut or 52)))))
    sinirlar = set()
    if sahne_kelime_sayilari:
        toplam = 0
        for adet in sahne_kelime_sayilari[:-1]:
            toplam += int(adet)
            sinirlar.add(toplam)

    ham_gruplar = []
    mevcut = []
    for idx, (w, bas, bit) in enumerate(kelimeler):
        if idx in sinirlar and mevcut:
            ham_gruplar.append(mevcut)
            mevcut = []

        aday_metin = " ".join([*(x[0] for x in mevcut), w])
        soru_eki = bool(_SORU_PARCACIK_RE.match(w))

        # Yeni gruba geçme koşulu (soru ekini tek başına bırakma)
        if mevcut and not soru_eki and (len(mevcut) >= max_kelime or len(aday_metin) > max_kar):
            # Eğer sıradaki kelime (idx+1) bir soru ekiyse ve mevcut>=2 ise bu kelimeyi soru ekiyle birlikte yeni gruba al
            ham_gruplar.append(mevcut)
            mevcut = []

        mevcut.append((w, float(bas), float(bit)))

        # Cümle sonu noktalama -> grubu hemen kapat
        son_harf = w.rstrip('”"»)]')
        if son_harf.endswith((".", "!", "?", "…")):
            ham_gruplar.append(mevcut)
            mevcut = []
        elif son_harf.endswith((",", ";", ":")) and len(mevcut) >= 2:
            ham_gruplar.append(mevcut)
            mevcut = []
        elif idx + 1 < len(kelimeler) and (idx + 1) not in sinirlar:
            # Sonraki kelime soru eki ve ondan sonraki kelimeyle birleşmeyecekse, mevcut grup doluysa şimdiden bölme
            sonraki_w = kelimeler[idx + 1][0]
            if _SORU_PARCACIK_RE.match(sonraki_w) and len(mevcut) >= 3 and len(mevcut) > 1:
                # Son kelimeyi soru ekiyle eşleştirmek için bir sonraki gruba taşı
                son_kelime = mevcut.pop()
                ham_gruplar.append(mevcut)
                mevcut = [son_kelime]

    if mevcut:
        ham_gruplar.append(mevcut)

    # Tek kelimelik yetim soru ekini bir önceki gruba yapıştır
    temiz_gruplar = []
    for g in ham_gruplar:
        if len(g) == 1 and _SORU_PARCACIK_RE.match(g[0][0]) and temiz_gruplar:
            temiz_gruplar[-1].extend(g)
        else:
            temiz_gruplar.append(g)

    sonuc = []
    for gi, g in enumerate(temiz_gruplar):
        bas = round(g[0][1], 3)
        bit = round(max(bas + 0.08, g[-1][2]), 3)
        if gi + 1 < len(temiz_gruplar):
            sonraki_bas = round(temiz_gruplar[gi + 1][0][1], 3)
            bit = round(max(bas + 0.05, min(bit + 0.12, sonraki_bas)), 3)
        k_list = []
        for j, (w, kb, kbit) in enumerate(g):
            w_bit = round(g[j + 1][1], 3) if j + 1 < len(g) else bit
            w_bit = round(max(kb + 0.04, w_bit), 3)
            k_list.append({"w": w, "bas": round(kb, 3), "bit": w_bit})
        sonuc.append({
            "metin": " ".join(w for w, _, _ in g),
            "bas": bas,
            "bit": bit,
            "kelimeler": k_list,
        })
    return sonuc


def altyazi_klipleri(kelimeler, parca=3, sahne_kelime_sayilari=None, altyazi_boyut=52, emoji=False, gruplar=None):
    """Her altyazı grubu tek klip; konuşulan kelime CSS animasyonuyla (gruba göre gecikmeli) vurgulanır.

    Kelime başına ayrı klip yerine grup başına klip: grup her kelimede yeniden 'zıplamaz', zaman çizelgesi sade kalır
    ve HyperFrames 'check' her kelimeyi ayrı satır sanıp okunamaz uyarısı vermez.
    """
    if gruplar is None:
        gruplar = altyazi_grupla(kelimeler, sahne_kelime_sayilari=sahne_kelime_sayilari, altyazi_boyut=altyazi_boyut, max_kelime=max(3, parca))
    klipler = []
    for gi, grp in enumerate(gruplar):
        sozler = " ".join(
            f'<i style="--a:{kw["bas"] - grp["bas"]:.3f}s;--b:{max(kw["bit"] - kw["bas"], 0.04):.3f}s">{html.escape(kw["w"])}</i>'
            for kw in grp["kelimeler"])
        emo = next((e for e in map(emoji_bul, (kw["w"] for kw in grp["kelimeler"])) if e), None) if emoji else None
        if emo:
            sozler += f' <b class="emo" aria-hidden="true">{emo}</b>'

        klipler.append(
            f'<div id="a{gi}" class="clip altyazi" data-start="{grp["bas"]:.3f}" '
            f'data-duration="{max(grp["bit"] - grp["bas"], 0.04):.3f}" data-track-index="3"><span>{sozler}</span></div>'
        )
    return "\n".join(klipler)


def altyazi_srt_yaz(kelimeler, yol, sahne_kelime_sayilari=None, altyazi_boyut=52):
    """Gömülü altyazı ve prova ile birebir aynı gruplardan SRT yazar."""
    def zaman(sn):
        ms = max(0, round(sn * 1000))
        saat, ms = divmod(ms, 3600000)
        dakika, ms = divmod(ms, 60000)
        saniye, ms = divmod(ms, 1000)
        return f"{saat:02}:{dakika:02}:{saniye:02},{ms:03}"

    gruplar = altyazi_grupla(kelimeler, sahne_kelime_sayilari=sahne_kelime_sayilari, altyazi_boyut=altyazi_boyut)
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        for i, grp in enumerate(gruplar, 1):
            f.write(f"{i}\n{zaman(grp['bas'])} --> {zaman(grp['bit'])}\n{grp['metin']}\n\n")
    os.replace(gecici, yol)


# Karma: yardımcı anlatıcı 9:16 güvenli alanda (x 120-888 px; alttaki açıklama ve sağdaki düğme sütunu dışında).
# --mx görselin yatay hizası ve zıplamanın dayanak noktası.
KARMA_MASKOT_YER = {
    "orta": "left:50%; translate:-50% 0; bottom:300px; width:480px; height:520px; --mx:50%;",
    "sag": "right:200px; bottom:320px; width:400px; height:435px; --mx:100%;",
    "sol": "left:120px; bottom:320px; width:400px; height:435px; --mx:0%;",
}


def _yakin_arka_klip(sahneler, i):
    """i. sahneye en yakın (önce öncekiler) kendi video arka planı olan sahnenin klibi; yoksa None."""
    adaylar = [j for j, s in enumerate(sahneler) if s.get("_klip") and s.get("_klip_motor") != "blender"]
    onceki = [j for j in adaylar if j < i]
    j = onceki[-1] if onceki else next((j for j in adaylar if j > i), None)
    return None if j is None else sahneler[j]["_klip"]


def konusma_animasyonu(kelimeler, bas, uz, poz_degisti=False, en_cok=60):
    """Karma maskotu için konuşmaya bağlı CSS animasyon listesi: her kelimede kısa bir zıplama (squash/stretch).

    Kelime zamanları Whisper'dan gelir, bu yüzden maskot yalnız konuşurken hareket eder ve render belirlenimci kalır.
    İki ayrı genlik sırayla kullanılır (aynı hareketin tekrarı mekanik görünmesin).
    """
    if kelimeler and isinstance(kelimeler[0], dict):
        baslar = [float(k["bas"]) for g in kelimeler for k in g.get("kelimeler", [])]
    else:
        baslar = [float(b) for _, b, _ in (kelimeler or [])]
    sahnede = [b - bas for b in baslar if bas <= b < bas + uz][:en_cok]
    parcalar = ["poz-al .42s cubic-bezier(.3,1.4,.5,1) backwards"] if poz_degisti else []
    parcalar += [f"konus-{'ab'[k % 2]} .26s ease-out {t:.2f}s" for k, t in enumerate(sahnede)]
    return ", ".join(parcalar) or "none"


def html_yaz(sahneler, zamanlar, kelimeler, sure, muzik_var, ayar=None, anlatim_suresi=None):
    ayar = ayar or {}
    mod = ayar.get("mod", "maskot")
    altyazi_konum_ad = ayar.get("altyazi_konum", "orta")
    muzik_seviye = float(ayar["muzik_seviye"]) if ayar.get("muzik_seviye") is not None else 0.10
    muzik_etkin = bool(muzik_var) and muzik_seviye > 0.0

    govde = []
    onceki_src = None
    for i, (sahne, (bas, uz)) in enumerate(zip(sahneler, zamanlar)):
        poz = sahne.get("poz", "anlatiyor")
        klip = sahne.get("_klip") if mod != "maskot" else None
        blender_maskot = bool(klip) and sahne.get("_klip_motor") == "blender"

        if blender_maskot:
            if mod == "video":
                # Saf 'Blender ile üret' modu: 3B karakter sahnenin ana konusu, büyük ve ortada kadrajlanır
                govde.append(
                    f'<video id="v{i}" class="clip maskot-blender-ana" src="{html.escape(klip)}" '
                    f'data-start="{bas:.3f}" data-duration="{uz:.3f}" data-track-index="2" muted playsinline></video>'
                )
            else:
                # Karma mod: bilgi kartı + yardımcı anlatıcı 3B şeffaf maskot (sağ altta veya seçili konumda)
                kart_veri = sahne.get("kart") or {}
                kart_parca = kart_html(kart_veri, bas, sahne.get("_gorsel")) if kart_veri.get("tur") else ""
                konum_sinif = {"orta": "maskot-blender-orta", "sol": "maskot-blender-sol"}.get(ayar.get("maskot_konum"), "maskot-blender-video")
                # Kendi arka planı olmayan 3B anlatıcı sahnesi en yakın video sahnesinin klibini bulanık fon olarak kullanır
                fon = _yakin_arka_klip(sahneler, i)
                if fon:
                    govde.append(f'<video id="f{i}" class="clip sahne-klip arka-fon" src="{html.escape(fon)}" '
                                 f'data-start="{bas:.3f}" data-duration="{uz:.3f}" data-track-index="0" muted playsinline></video>')
                govde.append(
                    f'<div id="s{i}" class="clip sahne blender-sahne" data-start="{bas:.3f}" data-duration="{uz:.3f}" data-track-index="1">'
                    f'{kart_parca}</div>'
                    f'<video id="v{i}" class="clip {konum_sinif}" src="{html.escape(klip)}" '
                    f'data-start="{bas:.3f}" data-duration="{uz:.3f}" data-track-index="2" muted playsinline></video>'
                )
            onceki_src = None  # 3B anlatıcıdan sonra 2B maskot yeniden girişle gelir
            continue

        gecis = " gecis" if i > 0 else ""  # karma: sahne kesmesinde arka plan kısa bir yakınlaşmayla girer
        arka = (f'<video id="v{i}" class="clip sahne-klip{gecis}" src="{html.escape(klip)}" '
                f'data-start="{bas:.3f}" data-duration="{uz:.3f}" data-track-index="0" muted playsinline></video>'
                if klip else (
                    f'<img id="v{i}" class="clip sahne-klip" src="{html.escape(sahne["_ilk_kare_onizleme"])}" alt="Onaylı ilk kare">'
                    if sahne.get("_ilk_kare_onizleme") else ""
                ))
        if mod == "video":
            govde.append(arka)
            continue
        poz_src = sahne.get("_maskot_src") or f"assets/{poz}_seffaf.png"
        isik = '<div class="clip sahne-isik" aria-hidden="true"></div>' if mod == "karma" and klip else ""
        # Maskot çerçevesi yalnız ilk sahnede girer; sonraki sahnelerde yerinde kalır, poz değişimi yumuşak geçer
        # (önceki poz üstte söner, yenisi hafif ezilip yerine oturur). Kart, sahne bitmeden kısa bir çıkışla ayrılır.
        devam = i > 0 and onceki_src is not None
        poz_degisti = devam and onceki_src != poz_src
        maskot_sinif = "maskot" + (" devam" if devam else "") + (" poz-degisti" if poz_degisti else "")
        onceki_img = (f'<img id="o{i}" class="onceki" src="{html.escape(onceki_src)}" alt="" data-start="{bas:.3f}" data-duration="0.25">'
                      if poz_degisti else "")
        img_stil = f' style="animation:{konusma_animasyonu(kelimeler, bas, uz, poz_degisti)}"' if mod == "karma" else ""
        sahne_sinif = "clip sahne" + (" cikis" if i < len(sahneler) - 1 else "")
        govde.append(
            arka +
            f'<div id="s{i}" class="{sahne_sinif}" data-start="{bas:.3f}" data-duration="{uz:.3f}" data-track-index="1"'
            f' style="--son:{max(0.0, uz - 0.22):.2f}s">'
            f'{isik}'
            f'{kart_html(sahne.get("kart", {}), bas, sahne.get("_gorsel"))}'
            f'<div class="{maskot_sinif}" data-layout-allow-overflow style="--d:{0 if bas else -1}s;--t:{bas:.3f}"><img src="{html.escape(poz_src)}" alt="Maskot"{img_stil}>'
            f'{onceki_img}</div></div>')
        onceki_src = poz_src

    muzik = (f'<audio id="muzik" src="assets/muzik.wav" data-start="0" data-duration="{sure:.3f}" data-track-index="6" '
             f'data-volume="{muzik_seviye:.2f}"></audio>' if muzik_etkin else "")
    tema_ad = ayar.get("tema", "krem")
    zemin, kart, yazi, cizgi, vurgu_r, mavi = TEMALAR[tema_ad]
    maskot_sag = ayar.get("maskot_konum", "orta") in ("sag", "sol")

    # Dikey örtüşme koruması: altyazı üstteyse kartı hafif aşağı al, altyazı alttaysa ortadaki maskotu yukarı al
    kart_ust_pay = "90px" if altyazi_konum_ad == "ust" else "0px"
    if mod == "karma":
        maskot_yer = KARMA_MASKOT_YER.get(ayar.get("maskot_konum"), KARMA_MASKOT_YER["orta"])
    elif maskot_sag:
        maskot_yer = "right:50px; bottom:180px; width:520px; height:520px;" if altyazi_konum_ad == "alt" else "right:50px; bottom:120px; width:560px; height:560px;"
        if ayar.get("maskot_konum") == "sol":
            maskot_yer = maskot_yer.replace("right:", "left:")
    else:
        maskot_yer = "left:50%; translate:-50% 0; bottom:240px; width:700px; height:700px;" if altyazi_konum_ad == "alt" else "left:50%; translate:-50% 0; bottom:130px; width:760px; height:760px;"

    sahne_kelime_sayilari = [len(str(s.get("metin", "")).split()) for s in sahneler]
    altyazi_boyut_val = int(ayar.get("altyazi_boyut", 52))
    en_boy_ad = ayar.get("en_boy") if ayar.get("en_boy") in EN_BOY_ORANLARI else "9:16"
    oran = EN_BOY_ORANLARI[en_boy_ad]
    altyazi_stil_ad = ayar.get("altyazi_stil") if ayar.get("altyazi_stil") in ALTYAZI_STILLERI else "kutu"
    marka_yazi = str(ayar.get("marka_yazi") or "").strip()[:48]
    marka_html = f'<div class="marka-filigran" aria-hidden="true">{html.escape(marka_yazi)}</div>' if marka_yazi else ""
    emoji_acik = altyazi_stil_ad == "emoji"
    gruplar = altyazi_grupla(kelimeler, sahne_kelime_sayilari=sahne_kelime_sayilari, altyazi_boyut=altyazi_boyut_val, max_kelime=3)
    ek, ek_css = marka_html_css(ayar.get("marka_kit"), sure)
    if ayar.get("marka_kit"):
        marka_html = ""  # kit logosu filigranın yerini alır (aynı köşede çakışmasın)
    if emoji_acik:
        ek_css += ('@font-face { font-family:"Noto Emoji"; src:url("assets/NotoEmoji.ttf"); }' + chr(10) +
                   '.altyazi .emo { font-family:"Noto Emoji", "Segoe UI Emoji", sans-serif; font-weight:700; display:inline-block;'
                   ' margin-left:.15em; -webkit-text-stroke:0; color:#fff; animation:emo-gir .3s cubic-bezier(.2,.9,.3,1.4) both; }'
                   '@keyframes emo-gir { from { transform:scale(.2) rotate(-20deg); opacity:0; } }'
                   '.stil-emoji .altyazi span { background:transparent !important; border:0 !important; box-shadow:none !important;'
                   ' color:#fff !important; -webkit-text-stroke:3px #0b1020; paint-order:stroke fill; text-shadow:0 6px 18px rgba(0,0,0,.85); }'
                   '.stil-emoji { --alt-vurgu:#FFE033; }')
        if ayar.get("_sfx_hazir"):
            ek += "".join(f'<audio id="sfx{j}" src="assets/sfx_{ad}.wav" data-start="{t:.3f}" data-duration="0.450" '
                          f'data-track-index="7" data-volume="0.35"></audio>'
                          for j, (ad, t) in enumerate(sfx_zamanlari(zamanlar, gruplar)))

    return SABLON.format(
        sure=f"{sure:.3f}", mod=mod, tema=tema_ad, anlatim_suresi=f"{sure if anlatim_suresi is None else anlatim_suresi:.3f}",
        sahneler="\n".join(govde),
        altyazi=altyazi_klipleri(kelimeler, sahne_kelime_sayilari=sahne_kelime_sayilari, altyazi_boyut=altyazi_boyut_val,
                                 emoji=emoji_acik, gruplar=gruplar),
        ek=ek, ek_css=ek_css,
        muzik=muzik,
        marka=marka_html,
        zemin=zemin, kart=kart, yazi=yazi, cizgi=cizgi, vurgu=vurgu_r, mavi=mavi,
        kart_ust_pay=kart_ust_pay,
        altyazi_konum=ALTYAZI_KONUM[altyazi_konum_ad], altyazi_boyut=altyazi_boyut_val,
        maskot_yer=maskot_yer,
        w=oran["genislik"], h=oran["yukseklik"], data_res=oran["data_res"],
        oran_sinif=oran["sinif"], altyazi_stil=altyazi_stil_ad,
    )


def faz3_varliklari(senaryo, varlik):
    """Emoji yazı tipi, sentetik ses efektleri ve marka logosunu assets/ içine koyar (yoksa sessizce atlar)."""
    if senaryo.get("altyazi_stil") == "emoji":
        font = os.path.join(KOK, "arayuz", "fontlar", "NotoEmoji.ttf")
        if os.path.isfile(font):
            shutil.copyfile(font, os.path.join(varlik, "NotoEmoji.ttf"))
        try:
            for ad in ("whoosh", "pop"):
                hedef = os.path.join(varlik, f"sfx_{ad}.wav")
                if not os.path.isfile(hedef):
                    from uretim.buyume import sfx_komutu
                    calistir(sfx_komutu(ffmpeg_yolu(), ad, hedef))
            senaryo["_sfx_hazir"] = True
        except (RuntimeError, OSError) as hata:
            print(f"Ses efektleri üretilemedi, efektsiz devam: {hata}", flush=True)
    logo = (senaryo.get("marka_kit") or {}).get("logo")
    if logo and os.path.isfile(logo):
        shutil.copyfile(logo, os.path.join(varlik, "marka_logo.png"))


def muzik_ham_yolu(varlik):
    return os.path.join(varlik, "muzik_ham.wav")


def muzik_basamagi(sure):
    """Fon müziği uzunluğu: anlatım + 1 sn, 5 sn'lik basamağa yukarı yuvarlanır (önbellek dayanıklılığı)."""
    return int(5 * math.ceil((float(sure) + 1) / 5))


def calistir(cmd, **kw):
    """Alt süreci çalıştırır; çıktısını satır satır aktarır (panelde ilerleme görünsün), tamamını döndürür."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", **kw)
    satirlar = []
    for satir in p.stdout:
        satirlar.append(satir)
        temiz = satir.strip()
        if temiz and not satir.lstrip().startswith(("Loading", "Fetching", "\r")) and "%|" not in satir:
            print("   " + satir.rstrip()[:200], flush=True)
        elif "%|" in satir:
            m = re.search(r"(\d+)%\|", satir)
            if m:
                print(f"   %{m.group(1)}", flush=True)
    if p.wait():
        raise RuntimeError(f"{os.path.basename(cmd[1] if len(cmd) > 1 else cmd[0])} hata verdi:\n{''.join(satirlar)[-2000:]}")
    return "".join(satirlar)


def _hazirla(senaryo, klasor):
    """Senaryoyu doğrular, pozları assets/ altına kopyalar, HyperFrames proje dosyalarını yazar."""
    sahneler = [dict(sahne) for sahne in senaryo["sahneler"]]
    assert sahneler and all(s.get("metin", "").strip() for s in sahneler), "Her sahnenin metni olmalı"
    for s in sahneler:
        s["metin"] = " ".join(s["metin"].split())
    assert senaryo.get("tema", "krem") in TEMALAR and senaryo.get("altyazi_konum", "orta") in ALTYAZI_KONUM
    varlik = os.path.join(klasor, "assets")
    os.makedirs(varlik, exist_ok=True)
    mod = senaryo.get("mod", "maskot")
    if mod != "video":
        maskot = os.path.join(KOK, senaryo.get("maskot", "maskot"))
        for ad in dict.fromkeys(s.get("poz", "anlatiyor") for s in sahneler):
            poz = os.path.join(maskot, ad + ".png")
            if not os.path.isfile(poz):
                raise FileNotFoundError(f"Poz yok: {poz}")
            with open(os.path.join(varlik, ad + "_seffaf.png"), "wb") as f:
                f.write(maskot_katmani(poz))
    for ad, icerik in (("meta.json", {"id": "anlatim", "name": "anlatim"}),
                       ("hyperframes.json", {"paths": {"assets": "assets"}})):
        with open(os.path.join(klasor, ad), "w", encoding="utf-8") as f:
            json.dump(icerik, f)
    return sahneler, varlik


def klip_parmak_izi_detay(sahne, sure, mod, varsayilan_motor="wan", *, en_boy="9:16", hiz_modu="dengeli"):
    """Klip önbelleği için hem parmak izi hem de insan-okunur karşılaştırma detayını döndürür."""
    cozum = sahne_kaynak_coz(sahne, mod, varsayilan_motor)
    detay = {
        "kaynak": cozum["kaynak"],
        "motor": cozum["motor"],
        "klip": cozum["klip"],
        "klip_mtime": 0,  # Dosyasız sahnelerin mevcut önbellek anahtarını korur.
        "en_boy": en_boy or "9:16",
        "hiz_modu": hiz_modu or "dengeli",
        "ilk_kare": sahne.get("ilk_kare", ""),
        "ilk_kare_motor": sahne.get("ilk_kare_motor", "flux"),
        "ilk_kare_dosya": sahne.get("ilk_kare_dosya", ""),
        "hareket": sahne.get("hareket", ""),
        "video_istemi": sahne.get("video_istemi", ""),
        "blender_poz": sahne.get("blender_poz") or sahne.get("poz") or "anlatiyor",
        "blender_hareket": sahne.get("blender_hareket") or "",
        "blender_kamera": sahne.get("blender_kamera") or "yavas_gecis",
        "blender_ayar": sahne.get("blender_ayar") or {},
        "fp_ayar": {
            k: sahne.get(k)
            for k in (
                "fp_sure", "fp_adim", "fp_gs", "fp_tohum", "fp_teacache", "fp_koru_gb", "fp_crf",
                "ltx_kare", "ltx_fps", "ltx_coz", "ltx_tohum",
                "wan_kare", "wan_adim", "wan_rehber", "wan_fps", "wan_tohum", "wan_offload", "wan_coz", "wan_turbo",
                "ik_adim", "ik_rehber", "ik_tohum", "ik_coz", "bulut_sure",
            )
            if k in sahne
        },
        "sure": round(float(sure), 2) if sure is not None else None,
    }
    if cozum["klip"]:
        detay["klip_surumu"] = _dosya_surumu(cozum["klip"])
    if sahne.get("ilk_kare_dosya"):
        detay["ilk_kare_surumu"] = _dosya_surumu(sahne["ilk_kare_dosya"])
    if cozum["motor"] == "blender":
        detay["dudak"] = sahne.get("metin", "")  # ağız senkronu metne/sese bağlı
    return _parmak_izi(detay), detay


def klip_parmak_izi(sahne, sure, mod, varsayilan_motor="wan", *, en_boy="9:16", hiz_modu="dengeli"):
    fp, _ = klip_parmak_izi_detay(sahne, sure, mod, varsayilan_motor, en_boy=en_boy, hiz_modu=hiz_modu)
    return fp


def _degisim_gerekcesi(eski, yeni):
    if not isinstance(eski, dict):
        return "Sahne ayarları değişti"
    if eski.get("kaynak") != yeni.get("kaynak") or eski.get("motor") != yeni.get("motor"):
        return "Sahne motoru değişti"
    if eski.get("en_boy") != yeni.get("en_boy"):
        return "En/boy oranı değişti"
    if eski.get("hiz_modu") != yeni.get("hiz_modu"):
        return "Hız modu değişti"
    if eski.get("klip") != yeni.get("klip") or eski.get("klip_surumu") != yeni.get("klip_surumu"):
        return "Kaynak MP4 değişti"
    if any(eski.get(k) != yeni.get(k) for k in ("ilk_kare_dosya", "ilk_kare_surumu", "ilk_kare_motor")):
        return "İlk kare kaynağı değişti"
    if eski.get("blender_kamera") != yeni.get("blender_kamera"):
        return "Blender kamerası değişti"
    if eski.get("blender_poz") != yeni.get("blender_poz") or eski.get("blender_hareket") != yeni.get("blender_hareket"):
        return "Blender pozu/hareketi değişti"
    if (eski.get("ilk_kare") != yeni.get("ilk_kare")
            or eski.get("hareket") != yeni.get("hareket")
            or eski.get("video_istemi") != yeni.get("video_istemi")):
        return "Görsel/hareket tarifi değişti"
    if eski.get("sure") != yeni.get("sure"):
        return "Sahne süresi değişti"
    return "Sahne ayarları değişti"


def klip_karari(
    sahne,
    sahne_idx,
    sure,
    mod,
    varsayilan_motor,
    varlik,
    onbellek,
    yeniden_dene_sahne=None,
    klip_bilgisi=video_bilgisi,
    en_boy="9:16",
    hiz_modu="dengeli",
):
    """Planlayıcı ve üreticinin ortak kullandığı tek klip yeniden kullanım kararı."""
    cozum = sahne_kaynak_coz(sahne, mod, varsayilan_motor)
    if yeniden_dene_sahne is not None and int(yeniden_dene_sahne) == (sahne_idx + 1):
        fp, detay = klip_parmak_izi_detay(sahne, sure, mod, varsayilan_motor, en_boy=en_boy, hiz_modu=hiz_modu)
        return {"tekrar_kullan": False, "belirsiz": False, "gerekce": "Yeniden deneme istendi", "fp": fp, "detay": detay, "cozum": cozum}

    if sure is None:
        fp, detay = klip_parmak_izi_detay(sahne, None, mod, varsayilan_motor, en_boy=en_boy, hiz_modu=hiz_modu)
        return {"tekrar_kullan": False, "belirsiz": True, "gerekce": "Ses süresi ölçülünce kesinleşecek", "fp": fp, "detay": detay, "cozum": cozum}

    fp, detay = klip_parmak_izi_detay(sahne, sure, mod, varsayilan_motor, en_boy=en_boy, hiz_modu=hiz_modu)
    uzanti = ".webm" if cozum["motor"] == "blender" else ".mp4"
    hedef_klip = os.path.join(varlik, f"klip_{sahne_idx}{uzanti}") if varlik else ""
    if hedef_klip and not os.path.isfile(hedef_klip) and uzanti == ".webm":
        eski_mp4 = os.path.join(varlik, f"klip_{sahne_idx}.mp4")
        if os.path.isfile(eski_mp4):
            hedef_klip = eski_mp4
    kayit = (onbellek or {}).get("klip", {}).get(str(sahne_idx))
    kayit_fp = kayit.get("fp") if isinstance(kayit, dict) else kayit
    kayit_detay = kayit.get("detay") if isinstance(kayit, dict) else None

    if not kayit_fp or not hedef_klip or not os.path.isfile(hedef_klip) or os.path.getsize(hedef_klip) <= 1024:
        return {"tekrar_kullan": False, "belirsiz": False, "gerekce": "Henüz üretilmedi", "fp": fp, "detay": detay, "cozum": cozum}

    if kayit_fp != fp:
        return {"tekrar_kullan": False, "belirsiz": False, "gerekce": _degisim_gerekcesi(kayit_detay, detay), "fp": fp, "detay": detay, "cozum": cozum}

    try:
        bilgi = klip_bilgisi(hedef_klip)
        if not bilgi.get("video_var") or not bilgi.get("sure_sn"):
            return {"tekrar_kullan": False, "belirsiz": False, "gerekce": "Kayıtlı klip bozuk/eksik", "fp": fp, "detay": detay, "cozum": cozum}
    except Exception:
        return {"tekrar_kullan": False, "belirsiz": False, "gerekce": "Kayıtlı klip doğrulanamadı", "fp": fp, "detay": detay, "cozum": cozum}

    return {"tekrar_kullan": True, "belirsiz": False, "gerekce": "Onaylı klip kullanılacak", "fp": fp, "detay": detay, "cozum": cozum}


def _ilk_kare_ayari(sahne, konu, en_boy):
    """Bir sahnenin ilk kare ve hareket istemi ile ilk kare çözünürlüğü (tek doğruluk kaynağı)."""
    ilk_kare_istem = (sahne.get("ilk_kare") or sahne.get("video_istemi") or f"{konu}. {sahne['metin']}").strip()
    motor = sahne.get("ilk_kare_motor") or "flux"
    # FLUX varsayılanı Wan'ın 720p çalışma çözünürlüğü: ilk kare büyütülmeden kullanılır (bulanıklık yok)
    varsayilan = (
        {"9:16": (576, 1024), "16:9": (1024, 576), "1:1": (768, 768)}
        if motor == "longcat"
        else {"9:16": (704, 1280), "16:9": (1280, 704), "1:1": (960, 960)}
    ).get(en_boy, (576, 1024) if motor == "longcat" else (704, 1280))
    ik_coz = str(sahne.get("ik_coz") or "")
    try:
        w, h = (int(x) for x in ik_coz.split("x")) if "x" in ik_coz else varsayilan
    except (ValueError, TypeError):
        w, h = varsayilan
    onayli = str(sahne.get("ilk_kare_dosya") or "").strip()
    if not (onayli and os.path.isfile(onayli) and os.path.getsize(onayli) > 1024):
        onayli = ""
    hareket = (sahne.get("hareket") or sahne.get("video_istemi") or ilk_kare_istem).strip()
    # Wan I2V istemde sahne tarifi de ister (özne + sahne + hareket); yoksa kareye olmayan öğeler (el, insan) ekliyor
    wan = (str(sahne.get("video_istemi") or "").strip()
           or (hareket if ilk_kare_istem in hareket else f"{hareket.rstrip('.')}. {ilk_kare_istem}"))
    return {
        "istem": ilk_kare_istem, "hareket": hareket, "wan_istem": wan,
        "motor": motor, "genislik": w, "yukseklik": h, "onayli": onayli,
    }


_WAN_720P = {"9:16": "704x1280", "16:9": "1280x704", "1:1": "960x960"}


def _wan_isi(sa, hiz_modu, resim, istem, kaynak, en_boy="9:16"):
    """Bir sahnenin Wan ayarları (tek sahne komutu ve toplu iş için ortak)."""
    is_ = {
        "resim_yolu": resim, "istem": istem, "cikti_yolu": kaynak,
        "kare": int(sa.get("wan_kare") or (33 if hiz_modu == "hizli" else 49)),
        "adim": int(sa.get("wan_adim") or (12 if hiz_modu == "hizli" else 16)),
        "rehber": float(sa.get("wan_rehber") if sa.get("wan_rehber") is not None else 5.0),
        "fps": int(sa.get("wan_fps") or 24),
        "tohum": int(sa.get("wan_tohum") if sa.get("wan_tohum") is not None else -1),
        "offload": sa.get("wan_offload") if sa.get("wan_offload") in ("model", "group") else "auto",
    }
    if sa.get("wan_turbo"):
        is_["turbo"] = True
    # Dengeli: TI2V-5B'nin eğitildiği 720p (8 GB'ta ~14 sn/adım, ölçüldü); hızlı: 480p (~5,5 sn/adım)
    coz = str(sa.get("wan_coz") or (_WAN_720P.get(en_boy, "") if hiz_modu != "hizli" else ""))
    if "x" in coz:
        w, h = coz.split("x", 1)
        is_["genislik"], is_["yukseklik"] = int(w), int(h)
    return is_


def _wan_komutu(is_):
    komut = [TTS_PY, os.path.join(KOK, "uretim", "video.py"), "--resim", is_["resim_yolu"],
             "--istem", is_["istem"], "--cikti", is_["cikti_yolu"],
             "--kare", str(is_["kare"]), "--adim", str(is_["adim"]), "--rehber", str(is_["rehber"]),
             "--fps", str(is_["fps"]), "--tohum", str(is_["tohum"]), "--offload", is_["offload"]]
    if "genislik" in is_:
        komut += ["--genislik", str(is_["genislik"]), "--yukseklik", str(is_["yukseklik"])]
    if is_.get("turbo"):
        komut.append("--turbo")
    return komut


def _toplu_on_hazirlik(sahneler, zamanlar, varlik, konu, calis, mod, varsayilan_motor, onbellek,
                       yeniden_dene_sahne, klip_bilgisi, en_boy, hiz_modu):
    """Üretilecek sahnelerin FLUX ilk karelerini tek model yüklemesiyle çizer, Wan istemlerini tek seferde kodlar.

    Her sahnede modeli yeniden yüklemek (FLUX ~1 dk, Wan metin kodlayıcı ~2 dk) asıl darboğazdı.
    Dönüş: ilk karesi hazırlanmış sahne sıra numaraları.
    """
    flux_isler, wan_istemler, sahne_no, wan_adaylar = [], [], [], []
    for i, (sahne, (_, sure)) in enumerate(zip(sahneler, zamanlar)):
        karar = klip_karari(sahne, i, sure, mod, varsayilan_motor, varlik, onbellek,
                            yeniden_dene_sahne=yeniden_dene_sahne, klip_bilgisi=klip_bilgisi,
                            en_boy=en_boy, hiz_modu=hiz_modu)
        motor = karar["cozum"]["motor"]
        if karar["tekrar_kullan"] or karar["cozum"]["kaynak"] != "motor" or motor not in ("wan", "ltx", "framepack"):
            continue
        ik = _ilk_kare_ayari(sahne, konu, en_boy)
        resim = os.path.join(varlik, f"klip_{i}_referans.png")
        if motor == "wan":
            if not wan_istemler:
                wan_ilk = i
            wan_istemler.append(ik["wan_istem"])
            if ik["onayli"] or ik["motor"] == "flux":
                wan_adaylar.append((i, _wan_isi(sahne, hiz_modu, resim, ik["wan_istem"],
                                                os.path.join(varlik, f"klip_{i}_kaynak.mp4"), en_boy)))
        if ik["onayli"] or ik["motor"] != "flux":
            continue
        flux_isler.append({
            "istem": ik["istem"] + ", no text",
            "cikti_yolu": resim,
            "genislik": ik["genislik"], "yukseklik": ik["yukseklik"],
            "adim": int(sahne.get("ik_adim") or 4),
            "rehber": float(sahne.get("ik_rehber") if sahne.get("ik_rehber") is not None else 1.0),
            "tohum": int(sahne.get("ik_tohum") if sahne.get("ik_tohum") is not None else -1),
        })
        sahne_no.append(i)

    if flux_isler:
        _durum_yaz("asama", asama=f"gorsel_{sahne_no[0] + 1}", sahne=sahne_no[0] + 1, toplam=len(sahneler), motor="flux",
                   aciklama=f"{len(flux_isler)} sahnenin ilk karesi çiziliyor (FLUX, tek yükleme)")
        print(f"İlk kareler: {len(flux_isler)} sahne tek FLUX yüklemesiyle çiziliyor…", flush=True)
        is_dosya = os.path.join(varlik, "ilk_kare_isleri.json")
        with open(is_dosya, "w", encoding="utf-8") as f:
            json.dump(flux_isler, f, ensure_ascii=False)
        calis([TTS_PY, os.path.join(KOK, "uretim", "gorsel.py"), "--toplu", is_dosya])
        for i in sahne_no:
            _durum_yaz("asama_sonuc", asama=f"gorsel_{i+1}", durum="tamamlandi", sahne=i + 1, motor="flux")
    if wan_istemler:
        _durum_yaz("asama", asama=f"klip_{wan_ilk + 1}", sahne=wan_ilk + 1, toplam=len(sahneler), motor="wan",
                   aciklama="Hareket tarifleri hazırlanıyor (ilk seferde ~1-2 dk)")
        is_dosya = os.path.join(varlik, "wan_istemler.json")
        with open(is_dosya, "w", encoding="utf-8") as f:
            json.dump(wan_istemler, f, ensure_ascii=False)
        calis([TTS_PY, os.path.join(KOK, "uretim", "video.py"), "--kodla", is_dosya])

    wan_hazir = set()
    if len(wan_adaylar) >= 2:
        # Wan modeli her sahnede yeniden yüklenmesin (~1 dk/sahne); hata olursa sahneler tek tek denenir
        for i, is_ in wan_adaylar:
            ik = _ilk_kare_ayari(sahneler[i], konu, en_boy)
            if ik["onayli"]:
                shutil.copyfile(ik["onayli"], is_["resim_yolu"])
            if os.path.isfile(is_["cikti_yolu"]):
                os.remove(is_["cikti_yolu"])  # eski çalışmadan kalan ham klip "hazır" sayılmasın
        _durum_yaz("asama", asama=f"klip_{wan_adaylar[0][0] + 1}", sahne=wan_adaylar[0][0] + 1, toplam=len(sahneler), motor="wan",
                   aciklama=f"{len(wan_adaylar)} sahne hareketlendiriliyor (Wan 2.2)")
        print(f"Wan: {len(wan_adaylar)} sahne tek model yüklemesiyle üretiliyor…", flush=True)
        is_dosya = os.path.join(varlik, "wan_isler.json")
        with open(is_dosya, "w", encoding="utf-8") as f:
            json.dump([is_ for _, is_ in wan_adaylar], f, ensure_ascii=False)
        t_toplu = time.time()
        try:
            calis([TTS_PY, os.path.join(KOK, "uretim", "video.py"), "--toplu", is_dosya])
        except RuntimeError as hata:
            print(f"Toplu Wan üretimi tamamlanamadı, eksik sahneler tek tek denenecek: {str(hata)[-300:]}", flush=True)
        wan_hazir = {i for i, is_ in wan_adaylar
                     if os.path.isfile(is_["cikti_yolu"]) and os.path.getsize(is_["cikti_yolu"]) > 1024}
        if wan_hazir:  # sahne döngüsündeki ölçüm toplu üretimde ~0 sn kalıp atlanıyordu; sahne başı ortalamayı kaydet
            _durum_yaz("olcum", motor="wan_turbo" if wan_adaylar[0][1].get("turbo") else "wan",
                       sure_sn=round((time.time() - t_toplu) / len(wan_hazir), 1))
    return set(sahne_no), wan_hazir


_BELLEK_HATALARI = ("out of memory", "outofmemoryerror", "cuda error: out of memory", "not enough memory",
                    "defaultcpuallocator", "memoryerror", "paging file is too small", "os error 1455")


def bellek_hatasi_mi(metin):
    """Alt süreç çıktısında ekran kartı/RAM yetersizliği izi var mı?"""
    m = (metin or "").lower()
    return any(k in m for k in _BELLEK_HATALARI)


def dusuk_bellek_profili(motor, hata_metni, en_boy="9:16"):
    """Bellek hatasında tek seferlik yeniden deneme için daha hafif sahne ayarı; uygun değilse None."""
    if not bellek_hatasi_mi(hata_metni):
        return None
    if motor == "wan":
        coz = {"9:16": "480x832", "16:9": "832x480", "1:1": "640x640"}.get(en_boy, "480x832")  # 720p → 480p
        return {"wan_kare": 33, "wan_coz": coz, "wan_offload": "group"}
    if motor == "ltx":
        return {"ltx_kare": 33}
    if motor == "framepack":
        return {"fp_koru_gb": 6.0, "fp_teacache": True}
    return None


_NVENC_VAR = None


def _nvenc_var_mi():
    global _NVENC_VAR
    if _NVENC_VAR is None:
        try:
            p = subprocess.run([ffmpeg_yolu(), "-hide_banner", "-encoders"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5)
            _NVENC_VAR = "h264_nvenc" in p.stdout
        except Exception:
            _NVENC_VAR = False
    return _NVENC_VAR


def _video_kodek_bayraklari():
    if _nvenc_var_mi():
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "19", "-b:v", "0", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", "30", "-pix_fmt", "yuv420p"]


def sahne_kliplerini_hazirla(
    sahneler,
    zamanlar,
    varlik,
    konu,
    uretilebilir=True,
    calistirici=None,
    klip_bilgisi=video_bilgisi,
    mod="video",
    varsayilan_motor="wan",
    onbellek=None,
    klasor=None,
    yeniden_dene_sahne=None,
    hiz_modu="dengeli",
    en_boy="9:16",
):
    """Sessiz sahne kliplerini anlatım süresine uydurur; tek klip_karari mekanizmasıyla önbelleği yönetir."""
    calis = calistirici or calistir
    moduller = os.path.join(KOK, "uretim")
    onbellek_klip = onbellek.setdefault("klip", {}) if onbellek is not None else {}
    oran = EN_BOY_ORANLARI.get(en_boy, EN_BOY_ORANLARI["9:16"])
    hedef_w, hedef_h = oran["genislik"], oran["yukseklik"]

    on_kareler, wan_hazir = (_toplu_on_hazirlik(sahneler, zamanlar, varlik, konu, calis, mod, varsayilan_motor,
                                                onbellek, yeniden_dene_sahne, klip_bilgisi, en_boy, hiz_modu)
                             if uretilebilir else (set(), set()))

    for i, (sahne, (_, sure)) in enumerate(zip(sahneler, zamanlar)):
        karar = klip_karari(
            sahne, i, sure, mod, varsayilan_motor, varlik, onbellek,
            yeniden_dene_sahne=yeniden_dene_sahne, klip_bilgisi=klip_bilgisi,
            en_boy=en_boy, hiz_modu=hiz_modu,
        )
        cozum = karar["cozum"]
        seffaf_blender = cozum["motor"] == "blender"
        ad = f"klip_{i}.webm" if seffaf_blender else f"klip_{i}.mp4"
        hedef_klip = os.path.join(varlik, ad)

        if karar["tekrar_kullan"]:
            if not os.path.isfile(hedef_klip) and seffaf_blender and os.path.isfile(os.path.join(varlik, f"klip_{i}.mp4")):
                ad = f"klip_{i}.mp4"
                hedef_klip = os.path.join(varlik, ad)
            sahne["_klip"] = f"assets/{ad}"
            sahne["_klip_motor"] = cozum["motor"] or "mp4"
            print(f"Klip {i+1}/{len(sahneler)}: önbellekten tekrar kullanılıyor ({cozum['etiket']})", flush=True)
            _durum_yaz("asama_sonuc", asama=f"klip_{i+1}", durum="onbellek", sahne=i + 1,
                       motor=cozum["motor"] or "mp4", gerekce=karar["gerekce"])
            _durum_yaz("klip_hazir", sahne=i + 1, toplam=len(sahneler),
                       motor=cozum["motor"] or "mp4", dosya=os.path.abspath(hedef_klip), onbellek=True)
            continue

        kaynak = cozum["klip"] or None
        if kaynak or uretilebilir:
            print(f"Klip {i+1}/{len(sahneler)} hazırlanıyor…", flush=True)
        if not kaynak:
            if not uretilebilir:
                continue
            motor = cozum["motor"]
            t_klip = time.time()
            print(f"Klip {i+1}/{len(sahneler)}: {motor} hazırlanıyor…", flush=True)
            resim = os.path.join(varlik, f"klip_{i}_referans.png")
            kaynak = os.path.join(varlik, f"klip_{i}_kaynak.webm" if seffaf_blender else f"klip_{i}_kaynak.mp4")

            if motor == "blender":
                _durum_yaz("asama", asama=f"klip_{i+1}", sahne=i + 1, toplam=len(sahneler), motor="blender",
                           aciklama=f"{i+1}. sahne Blender 3B Stüdyo ile render ediliyor")
                from uretim.ek_motor import blender_uret
                b_kw = {"ayar": dict(sahne.get("blender_ayar") or {})}
                if hiz_modu == "hizli":
                    b_kw["ayar"]["ornek"] = 8
                if sahne.get("_ses") and os.path.isfile(sahne["_ses"]):
                    from uretim.ek_motor import ses_zarfi
                    try:
                        b_kw["ayar"]["agiz_zarf"] = ses_zarfi(sahne["_ses"], zamanlar[i][0], sure)
                        from uretim.buyume import rhubarb_vizemleri
                        vizem = rhubarb_vizemleri(sahne["_ses"], zamanlar[i][0], sure)  # Rhubarb yoksa None
                        if vizem:
                            b_kw["ayar"]["agiz_vizem"] = vizem
                    except (OSError, EOFError, ValueError) as hata:
                        print(f"Klip {i+1}: ses zarfı okunamadı, yapay konuşma ritmi kullanılacak ({hata})", flush=True)
                if sahne.get("_maskot"):
                    b_kw["maskot_klasor"] = sahne["_maskot"]
                blender_uret(
                    calis, kaynak, sure,
                    sahne.get("blender_poz") or sahne.get("poz"),
                    ffmpeg_yolu(),
                    hareket=sahne.get("blender_hareket"),
                    kamera=sahne.get("blender_kamera"),
                    **b_kw,
                )
            elif motor in __import__("uretim.bulut_motor", fromlist=["BULUT_MOTORLAR"]).BULUT_MOTORLAR:
                from uretim.bulut_motor import bulut_video_uret
                _durum_yaz("asama", asama=f"klip_{i+1}", sahne=i + 1, toplam=len(sahneler), motor=motor,
                           aciklama=f"{i+1}. sahne bulutta üretiliyor ({cozum['etiket']})")
                onayli_kare = str(sahne.get("ilk_kare_dosya") or "").strip()
                gorsel_arg = onayli_kare if (onayli_kare and os.path.isfile(onayli_kare) and os.path.getsize(onayli_kare) > 1024) else None
                bulut_istem = (sahne.get("video_istemi") or f"{sahne.get('ilk_kare', '')}. {sahne.get('hareket', '')}".strip(". ") or f"{konu}. {sahne['metin']}").strip()
                bulut_sure = float(sahne.get("bulut_sure") or sure)
                bulut_video_uret(
                    motor,
                    bulut_istem,
                    kaynak,
                    gorsel_yol=gorsel_arg,
                    sure_sn=bulut_sure,
                    en_boy=sahne.get("_en_boy") or "9:16",
                    log_cb=lambda m: print(m, flush=True),
                )
            else:
                ik = _ilk_kare_ayari(sahne, konu, en_boy)
                ilk_kare_istem, hareket_istem, onayli_kare = ik["istem"], ik["hareket"], ik["onayli"]
                ilk_kare_motor, ik_w, ik_h = ik["motor"], ik["genislik"], ik["yukseklik"]
                if i in on_kareler:
                    pass  # ilk kare toplu FLUX adımında üretildi
                elif onayli_kare:
                    shutil.copyfile(onayli_kare, resim)
                    _durum_yaz("asama_sonuc", asama=f"gorsel_{i+1}", durum="onbellek", sahne=i + 1,
                               motor=ilk_kare_motor, gerekce="Onaylı ilk kare kullanılacak")
                elif ilk_kare_motor == "longcat":
                    _durum_yaz("asama", asama=f"gorsel_{i+1}", sahne=i + 1, toplam=len(sahneler), motor="longcat",
                               aciklama=f"{i+1}. sahne için ilk kare üretiliyor (LongCat-Image-Dev)")
                    from uretim.ek_motor import longcat_gorsel_uret
                    longcat_gorsel_uret(
                        calis, ilk_kare_istem + ", no text", resim,
                        genislik=ik_w, yukseklik=ik_h,
                        adim=int(sahne.get("ik_adim") or 20),
                        rehber=float(sahne.get("ik_rehber") if sahne.get("ik_rehber") is not None else 4.5),
                        tohum=int(sahne.get("ik_tohum") if sahne.get("ik_tohum") is not None else 42),
                    )
                    _durum_yaz("asama_sonuc", asama=f"gorsel_{i+1}", durum="tamamlandi", sahne=i + 1, motor="longcat")
                elif ilk_kare_motor == "yukle":
                    raise RuntimeError(f"{i+1}. sahne için yüklenmiş ilk kare dosyası bulunamadı.")
                else:
                    _durum_yaz("asama", asama=f"gorsel_{i+1}", sahne=i + 1, toplam=len(sahneler), motor="flux",
                               aciklama=f"{i+1}. sahne için ilk kare üretiliyor (FLUX)")
                    calis([
                        TTS_PY, os.path.join(moduller, "gorsel.py"), "--istem", ilk_kare_istem + ", no text",
                        "--cikti", resim, "--genislik", str(ik_w), "--yukseklik", str(ik_h),
                        "--adim", str(int(sahne.get("ik_adim") or 4)),
                        "--rehber", str(float(sahne.get("ik_rehber") if sahne.get("ik_rehber") is not None else 1.0)),
                        "--tohum", str(int(sahne.get("ik_tohum") if sahne.get("ik_tohum") is not None else -1)),
                    ])
                    _durum_yaz("asama_sonuc", asama=f"gorsel_{i+1}", durum="tamamlandi", sahne=i + 1, motor="flux")

                def _hareketlendir(sa):
                    if motor == "ltx":
                        _durum_yaz("asama", asama=f"klip_{i+1}", sahne=i + 1, toplam=len(sahneler), motor="ltx",
                                   aciklama=f"{i+1}. sahne hareketlendiriliyor (LTX-Video 2B)")
                        from uretim.ek_motor import ltx_uret
                        ltx_vars = {"9:16": (288, 512), "16:9": (512, 288), "1:1": (512, 512)}.get(en_boy, (288, 512))
                        ltx_coz = str(sa.get("ltx_coz") or "")
                        try:
                            lw, lh = (int(x) for x in ltx_coz.split("x")) if "x" in ltx_coz else ltx_vars
                        except (ValueError, TypeError):
                            lw, lh = ltx_vars
                        ltx_uret(
                            calis, resim, hareket_istem, kaynak,
                            genislik=lw, yukseklik=lh,
                            kare=int(sa.get("ltx_kare") or 49),
                            fps=int(sa.get("ltx_fps") or 24),
                            tohum=int(sa.get("ltx_tohum") if sa.get("ltx_tohum") is not None else 42),
                        )
                    elif motor == "framepack":
                        _durum_yaz("asama", asama=f"klip_{i+1}", sahne=i + 1, toplam=len(sahneler), motor="framepack",
                                   aciklama=f"{i+1}. sahne hareketlendiriliyor (FramePack)")
                        from uretim.ek_motor import framepack_uret
                        fp_adim = int(sa.get("fp_adim") or (16 if hiz_modu == "hizli" else 20))
                        fp_sure = float(sa.get("fp_sure") or 1.0)
                        fp_gs = float(sa.get("fp_gs") if sa.get("fp_gs") is not None else 10.0)
                        fp_tohum = int(sa.get("fp_tohum") if sa.get("fp_tohum") is not None else 42)
                        fp_teacache = bool(sa.get("fp_teacache", True))
                        fp_koru_gb = float(sa.get("fp_koru_gb") if sa.get("fp_koru_gb") is not None else -1.0)
                        fp_crf = int(sa.get("fp_crf") or 18)
                        framepack_uret(
                            calis, resim, hareket_istem, kaynak,
                            sure=fp_sure, adim=fp_adim,
                            tohum=fp_tohum, gs=fp_gs, teacache=fp_teacache,
                            bellek_koru_gb=fp_koru_gb, crf=fp_crf,
                        )
                    elif motor == "wan":
                        _durum_yaz("asama", asama=f"klip_{i+1}", sahne=i + 1, toplam=len(sahneler), motor="wan",
                                   aciklama=f"{i+1}. sahne hareketlendiriliyor (Wan 2.2)")
                        print(f"Klip {i+1}/{len(sahneler)}: hareket üretiliyor (Wan)…", flush=True)
                        if i in wan_hazir and os.path.isfile(kaynak) and os.path.getsize(kaynak) > 1024:
                            return  # toplu Wan adımında üretildi
                        calis(_wan_komutu(_wan_isi(sa, hiz_modu, resim, ik["wan_istem"], kaynak, en_boy)))
                    else:
                        raise RuntimeError(f"Desteklenmeyen hareket motoru: {motor}")
                try:
                    _hareketlendir(sahne)
                except RuntimeError as hata:
                    dusuk = dusuk_bellek_profili(motor, str(hata), en_boy)
                    if dusuk is None:
                        raise
                    print(f"Klip {i+1}: ekran kartı belleği yetmedi, daha hafif ayarla yeniden deneniyor ({dusuk}).", flush=True)
                    _durum_yaz("uyari", sahne=i + 1, motor=motor,
                               mesaj=f"{i+1}. sahne: bellek yetmedi, düşük profille yeniden deneniyor")
                    try:
                        _hareketlendir({**sahne, **dusuk})
                    except RuntimeError as hata2:
                        if bellek_hatasi_mi(str(hata2)):
                            raise RuntimeError(
                                f"{i+1}. sahne ({motor}) düşük profilde de belleğe sığmadı. Diğer GPU programlarını "
                                "(oyun, tarayıcı sekmeleri, başka üretim) kapatıp tekrar dene ya da kare sayısını azalt."
                            ) from hata2
                        raise
            # Turbo süresi ayrı tutulur; aksi hâlde plan tahmini iki farklı hızı karıştırır
            olcum_motor = "wan_turbo" if motor == "wan" and sahne.get("wan_turbo") else motor
            _durum_yaz("olcum", motor=olcum_motor, sure_sn=round(time.time() - t_klip, 1), sahne=i + 1)
        else:
            _durum_yaz("asama", asama=f"klip_{i+1}", sahne=i + 1, toplam=len(sahneler), motor="mp4",
                       aciklama=f"{i+1}. sahne için yüklenmiş MP4 hazırlanıyor")

        klip_suresi = klip_bilgisi(kaynak)["sure_sn"]
        if not klip_suresi or klip_suresi <= 0:
            raise ValueError(f"{i+1}. sahnenin klip süresi okunamadı.")
        yavaslatma = max(1, min(1.8, sure / klip_suresi))
        dolgu = max(0, sure - klip_suresi * yavaslatma) + .1
        kamera = ""
        if dolgu > .2:
            hareket_kare = round(klip_suresi * yavaslatma * 30)
            dolgu_kare = max(1, round(dolgu * 30))
            kamera = (f",zoompan=z='1+0.07*min(max(on-{hareket_kare},0)/{dolgu_kare},1)'"
                      f":x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={hedef_w}x{hedef_h}:fps=30")
        gecici_klip = hedef_klip + (".tmp.webm" if seffaf_blender else ".tmp.mp4")
        if os.path.isfile(gecici_klip):
            os.remove(gecici_klip)
        if seffaf_blender:
            # Şeffaf arka planlı 512x512 WebM (alfa kanalı korunur, arka plan kutusu yoktur)
            vf_str = (f"setpts={yavaslatma:.6f}*(PTS-STARTPTS),"
                      "scale=512:512:force_original_aspect_ratio=increase:force_divisible_by=2,crop=512:512,"
                      f"setsar=1,fps=30,tpad=stop_mode=clone:stop_duration={dolgu:.3f}")
            calis([
                ffmpeg_yolu(), "-y", "-loglevel", "error", "-protocol_whitelist", "file",
                "-c:v", "libvpx-vp9", "-i", kaynak,
                "-t", f"{sure:.3f}", "-map", "0:v:0", "-an",
                "-vf", vf_str,
                "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "28",
                "-deadline", "realtime", "-cpu-used", "4", "-auto-alt-ref", "0", gecici_klip,
            ])
        else:
            kodek = _video_kodek_bayraklari() if calistirici is None else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", "30", "-pix_fmt", "yuv420p"]
            vf_str = (f"setpts={yavaslatma:.6f}*(PTS-STARTPTS),"
                      f"scale={hedef_w}:{hedef_h}:force_original_aspect_ratio=increase:force_divisible_by=2:flags=lanczos,crop={hedef_w}:{hedef_h},"
                      f"setsar=1,fps=30,tpad=stop_mode=clone:stop_duration={dolgu:.3f}{kamera}")
            komut = [
                ffmpeg_yolu(), "-y", "-loglevel", "error", "-protocol_whitelist", "file", "-i", kaynak,
                "-t", f"{sure:.3f}", "-map", "0:v:0", "-an", "-vf", vf_str,
            ]
            try:
                calis([*komut, *kodek, gecici_klip])
            except RuntimeError as err:
                if "h264_nvenc" not in kodek or not re.search(
                    r"nvenc|encoder|cuda|driver", str(err), re.IGNORECASE
                ):
                    raise
                print("Donanımlı video kodlama başarısız. Bu klip işlemciyle kodlanıyor.", flush=True)
                calis([*komut, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                       "-g", "30", "-pix_fmt", "yuv420p", gecici_klip])
        if not os.path.isfile(gecici_klip):
            raise RuntimeError(f"{i+1}. sahnenin klibi oluşturulmadı.")
        dogrulama = klip_bilgisi(gecici_klip)
        if not dogrulama.get("video_var") or not dogrulama.get("sure_sn"):
            os.remove(gecici_klip)
            raise RuntimeError(f"{i+1}. sahnenin üretilen klibi doğrulanamadı.")
        os.replace(gecici_klip, hedef_klip)
        sahne["_klip"] = f"assets/{ad}"
        sahne["_klip_motor"] = cozum["motor"] or "mp4"
        if onbellek is not None:
            onbellek_klip[str(i)] = {"fp": karar["fp"], "detay": karar["detay"], "dosya": ad}
            if klasor:
                _onbellek_kaydet(klasor, onbellek)
        _durum_yaz("asama_sonuc", asama=f"klip_{i+1}", durum="tamamlandi", sahne=i + 1, motor=cozum["motor"] or "mp4")
        _durum_yaz("klip_hazir", sahne=i + 1, toplam=len(sahneler),
                   motor=cozum["motor"] or "mp4", dosya=os.path.abspath(hedef_klip), onbellek=False)


def _hf(klasor, *argumanlar):
    """HyperFrames komutu; önce yerel motorlar/hyperframes ikilisini kullanır, yoksa npx'e düşer."""
    from uretim.ayarlar import guvenli_ortam
    hf_bin = hyperframes_yolu()
    node_dir = os.path.dirname(NPX) if NPX else ""
    yol_env = (node_dir + os.pathsep if node_dir else "") + os.environ.get("PATH", "")
    if hf_bin:
        return calistir([hf_bin, *argumanlar], cwd=klasor, env=guvenli_ortam(PATH=yol_env))
    return calistir([NPX, "--yes", HF_SURUM, *argumanlar], cwd=klasor, env=guvenli_ortam(PATH=yol_env))


def onizleme(senaryo, klasor, sahne_sn=3.0):
    """Ses ve müzik üretmeden hızlı taslak: her sahnenin oturmuş halinden bir kare, tek resimde ızgara (~1 dk)."""
    proje = os.path.join(klasor, "onizleme")
    sahneler, varlik = _hazirla(senaryo, proje)
    for i, s in enumerate(sahneler):
        istem = s.get("kart", {}).get("istem", "")
        if s.get("kart", {}).get("tur") == "gorsel" and os.path.isfile(istem):
            ad = f"gorsel_{i}.png"
            shutil.copy2(istem, os.path.join(varlik, ad))
            s["_gorsel"] = f"assets/{ad}"
    zamanlar = [(i * sahne_sn, sahne_sn) for i in range(len(sahneler))]
    if senaryo.get("mod", "maskot") != "maskot":
        sahne_kliplerini_hazirla(
            sahneler, zamanlar, varlik, "", uretilebilir=False,
            mod=senaryo.get("mod", "video"), varsayilan_motor=senaryo.get("varsayilan_motor", "wan"),
            en_boy=senaryo.get("en_boy", "9:16"),
        )
    kelimeler = []
    for (bas, uz), s in zip(zamanlar, sahneler):
        sozler = s["metin"].split()
        adim = (uz - 0.4) / len(sozler)
        kelimeler += [(w, bas + k * adim, bas + (k + 1) * adim) for k, w in enumerate(sozler)]
    sure = len(sahneler) * sahne_sn
    calistir([ffmpeg_yolu(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
              "-t", f"{sure}", os.path.join(varlik, "anlatim.wav")])
    with open(os.path.join(proje, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_yaz(sahneler, zamanlar, kelimeler, sure, False, senaryo))
    cikti = os.path.abspath(os.path.join(klasor, "kareler"))
    anlar = ",".join(f"{bas + uz * 0.8:.2f}" for bas, uz in zamanlar)
    _hf(proje, "snapshot", "--at", anlar, "--no-end", "--output", cikti)
    sayfa = os.path.join(cikti, "contact-sheet.jpg")
    if not os.path.isfile(sayfa):
        raise RuntimeError(f"Önizleme resmi oluşmadı: {cikti}")
    return sayfa


def uret(senaryo, klasor, yeniden_dene_sahne=None):
    sahneler, varlik = _hazirla(senaryo, klasor)
    onbellek = _onbellek_oku(klasor)
    mod = senaryo.get("mod", "maskot")
    varsayilan_motor = senaryo.get("varsayilan_motor", "wan")

    # 0) Görsel kartları: var olan dosya kopyalanır, tarif verilmişse FLUX çizer (önbellekli)
    for i, s in enumerate(sahneler):
        kart = s.get("kart", {})
        if kart.get("tur") != "gorsel" or not kart.get("istem"):
            continue
        hedef = os.path.join(varlik, f"gorsel_{i}.png")
        fp = _parmak_izi({"istem": kart["istem"]})
        if os.path.isfile(kart["istem"]):
            if onbellek.get("gorsel", {}).pop(str(i), None) is not None:
                _onbellek_kaydet(klasor, onbellek)
            shutil.copy2(kart["istem"], hedef)
        elif onbellek.get("gorsel", {}).get(str(i)) == fp and os.path.isfile(hedef) and os.path.getsize(hedef) > 1024:
            print(f"0/4 Görsel kartı {i + 1}: önbellekten kullanılıyor", flush=True)
        else:
            _durum_yaz("asama", asama="gorsel_kart", sahne=i + 1, toplam=len(sahneler), motor="flux",
                       aciklama=f"{i + 1}. sahnenin görsel kartı çiziliyor (FLUX)")
            print(f"0/4 Görsel kartı {i + 1} (FLUX)...", flush=True)
            gecici = hedef + ".tmp.png"
            if os.path.isfile(gecici):
                os.remove(gecici)
            calistir([TTS_PY, os.path.join(KOK, "uretim", "gorsel.py"), "--istem", kart["istem"], "--cikti", gecici,
                      "--genislik", "1024", "--yukseklik", "768"])
            if not os.path.isfile(gecici) or os.path.getsize(gecici) <= 1024:
                raise RuntimeError(f"{i+1}. sahnenin görsel kartı oluşturulmadı veya eksik.")
            os.replace(gecici, hedef)
            onbellek.setdefault("gorsel", {})[str(i)] = fp
            _onbellek_kaydet(klasor, onbellek)
            _durum_yaz("asama_sonuc", asama="gorsel_kart", durum="tamamlandi", sahne=i + 1, motor="flux")
        s["_gorsel"] = f"assets/gorsel_{i}.png"

    # 1) Ses: onaylı prova sesleri + önbellekli parça sesleri tekrar kullanılır
    anlatim = os.path.join(varlik, "anlatim.wav")
    parca_klasor = os.path.join(varlik, "ses_parcalari")
    metin_dosya = os.path.join(klasor, "metin.txt")
    with open(metin_dosya, "w", encoding="utf-8") as f:
        f.write("\n\n".join(s["metin"] for s in sahneler))

    ses_degeri = senaryo.get("ses")
    sessiz_mod = (not ses_degeri) or (str(ses_degeri).strip().lower() == "yok")

    if sessiz_mod:
        _durum_yaz("asama", asama="ses", sahne=1, toplam=len(sahneler), motor="ffmpeg",
                   aciklama="Anlatıcı sesi kapalı — sahne süreleri hesaplanıyor")
        print("1/4 Anlatıcı sesi yok (sessiz mod)...", flush=True)
        parca_sureleri = [round(max(2.5, len(s["metin"].split()) / 2.3), 2) for s in sahneler]
        bosluk_sn = 0.35
        zamanlar, t = [], 0.0
        for i, uz in enumerate(parca_sureleri):
            ek = bosluk_sn if i < len(sahneler) - 1 else SON_PAY
            zamanlar.append((t, uz + ek))
            t += uz + ek
        sure = t
        calistir([
            ffmpeg_yolu(), "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
            "-t", f"{sure:.3f}", "-c:a", "pcm_s16le", anlatim,
        ])
        onbellek["ses_sureleri"] = {str(i): round(uz, 3) for i, (_, uz) in enumerate(zamanlar)}
        _onbellek_kaydet(klasor, onbellek)
        _durum_yaz("asama_sonuc", asama="ses", durum="tamamlandi", motor="ffmpeg")
        _durum_yaz("ses_sureleri", parca_sureleri=parca_sureleri, toplam_sn=round(sure, 2), parca_telaffuz=[])
        hiz_modu = senaryo.get("hiz_modu", "dengeli")
    else:
        ses_kaynak = os.path.join(KOK, ses_degeri) if not os.path.isabs(ses_degeri) else ses_degeri
        onayli_harita = {}
        ses_fp_harita = {}
        ses_motoru = _ses_motoru()  # ses.py'ye de açıkça verilir: parmak izi ile üretilen motor aynı olsun
        for i, s in enumerate(sahneler):
            fp = ses_parca_parmak_izi(s["metin"], ses_kaynak, ses_motoru)
            ses_fp_harita[str(i)] = fp
            # Kullanıcının provada onayladığı kayıt varsa ve parmak izi uyuyorsa onu kullan
            if s.get("onayli_ses") and s.get("onayli_ses_fp") == fp and os.path.isfile(s["onayli_ses"]):
                onayli_harita[str(i)] = s["onayli_ses"]
            elif onbellek.get("ses", {}).get(str(i)) == fp:
                p_yol = os.path.join(parca_klasor, f"parca_{i:02d}.wav")
                if os.path.isfile(p_yol) and os.path.getsize(p_yol) > 44:
                    onayli_harita[str(i)] = p_yol

        onayli_json = os.path.join(klasor, "onayli_sesler.json")
        with open(onayli_json, "w", encoding="utf-8") as f:
            json.dump(onayli_harita, f, ensure_ascii=False)

        _durum_yaz("asama", asama="ses", sahne=1, toplam=len(sahneler), motor="voxcpm",
                   aciklama="Anlatıcı sesi hazırlanıyor")
        print("1/4 Seslendirme...", flush=True)
        t_ses = time.time()
        hiz_modu = senaryo.get("hiz_modu", "dengeli")
        ses_adim = "20" if hiz_modu == "hizli" else "24"
        cmd = [
            TTS_PY, os.path.join(KOK, "uretim", "ses.py"),
            "--metin-dosya", metin_dosya,
            "--ses", ses_kaynak,
            "--cikti", anlatim,
            "--adim", ses_adim,
            "--parca-klasor", parca_klasor,
            "--onayli-sesler", onayli_json,
            "--motor", ses_motoru,
        ]
        bilgi = sonuc_oku(calistir(cmd + (["--kontrol"] if senaryo.get("telaffuz_kontrol", True) else [])))
        assert len(bilgi["parca_sureleri"]) == len(sahneler), "Ses parça sayısı sahne sayısıyla aynı değil"
        onbellek["ses"] = ses_fp_harita
        onbellek["ses_sureleri"] = {
            str(i): round(float(uz) + (bilgi["bosluk_sn"] if i < len(sahneler) - 1 else SON_PAY), 3)
            for i, uz in enumerate(bilgi["parca_sureleri"])
        }
        _onbellek_kaydet(klasor, onbellek)
        ses_durum = "onbellek" if len(onayli_harita) == len(sahneler) else "tamamlandi"
        _durum_yaz("asama_sonuc", asama="ses", durum=ses_durum, motor="voxcpm")
        if len(onayli_harita) < len(sahneler) and bilgi.get("motor", "voxcpm") == "voxcpm":  # bulut sesi yerel ölçümü bozmasın
            _durum_yaz("olcum", motor="voxcpm", sure_sn=round(time.time() - t_ses, 1), sahne=len(sahneler))

        zamanlar, t = [], 0.0
        for i, uz in enumerate(bilgi["parca_sureleri"]):
            ek = bilgi["bosluk_sn"] if i < len(sahneler) - 1 else SON_PAY
            zamanlar.append((t, uz + ek))
            t += uz + ek
        sure = t
        _durum_yaz("ses_sureleri", parca_sureleri=bilgi["parca_sureleri"], toplam_sn=round(sure, 2),
                   parca_telaffuz=bilgi.get("parca_telaffuz", []))

        # Ses yüksekliğini YouTube / Shorts standardına (-16 LUFS, tepe -1.5 dBTP) dengele
        if os.path.isfile(anlatim) and os.path.getsize(anlatim) > 44:
            norm_tmp = anlatim + ".norm.wav"
            try:
                calistir([
                    ffmpeg_yolu(), "-y", "-loglevel", "error", "-i", anlatim,
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                    "-c:a", "pcm_s16le", norm_tmp,
                ])
                if os.path.isfile(norm_tmp) and os.path.getsize(norm_tmp) > 44:
                    os.replace(norm_tmp, anlatim)
            except Exception:
                if os.path.isfile(norm_tmp):
                    os.remove(norm_tmp)

    if mod != "maskot":
        en_boy_sec = senaryo.get("en_boy") if senaryo.get("en_boy") in EN_BOY_ORANLARI else "9:16"
        for s in sahneler:
            s["_en_boy"] = en_boy_sec
            if senaryo.get("wan_turbo"):  # yalnız açıkken yazılır: kapalı projelerin önbellek parmak izi değişmesin
                s["wan_turbo"] = True
            if senaryo.get("maskot"):
                s["_maskot"] = senaryo["maskot"]
            if not sessiz_mod:
                s["_ses"] = anlatim
        sahne_kliplerini_hazirla(
            sahneler, zamanlar, varlik, senaryo.get("konu", ""),
            mod=mod, varsayilan_motor=varsayilan_motor,
            onbellek=onbellek, klasor=klasor,
            yeniden_dene_sahne=yeniden_dene_sahne,
            hiz_modu=hiz_modu,
            en_boy=en_boy_sec,
        )

    # 2) Kelime zamanları: ses varsa Whisper'dan, sessiz modda sahne sürelerine eşit dağılım
    _durum_yaz("asama", asama="altyazi", sahne=len(sahneler), toplam=len(sahneler), motor="whisper",
               aciklama="Altyazı zamanlaması hazırlanıyor")
    print("2/4 Altyazı zamanları...", flush=True)
    altyazi_onbellekten = False
    if sessiz_mod:
        kelimeler = []
        for (bas, uz), s in zip(zamanlar, sahneler):
            sozler = s["metin"].split()
            adim = max(0.05, (uz - 0.35) / max(1, len(sozler)))
            kelimeler += [(w, bas + k * adim, bas + (k + 1) * adim) for k, w in enumerate(sozler)]
    else:
        from uretim.montaj import kelime_zamanlari
        kelimeler, altyazi_onbellekten = _altyazi_zamanlarini_al(
            anlatim, " ".join(s["metin"] for s in sahneler), onbellek, kelime_zamanlari
        )
        if not altyazi_onbellekten:
            _onbellek_kaydet(klasor, onbellek)
    sahne_kelime_sayilari = [len(s["metin"].split()) for s in sahneler]
    altyazi_gruplari = altyazi_grupla(
        kelimeler,
        sahne_kelime_sayilari=sahne_kelime_sayilari,
        altyazi_boyut=int(senaryo.get("altyazi_boyut", 52)),
    )
    altyazi_srt_yaz(altyazi_gruplari, os.path.join(klasor, "altyazi.srt"))
    _durum_yaz("asama_sonuc", asama="altyazi",
               durum="onbellek" if altyazi_onbellekten else "tamamlandi",
               motor=None if sessiz_mod else "whisper")

    # 3) Müzik (opsiyonel — muzik_seviye == 0 ise müzik eklenmez)
    muzik_seviye = float(senaryo["muzik_seviye"]) if senaryo.get("muzik_seviye") is not None else 0.10
    muzik_var = False
    if muzik_seviye > 0.0:
        # Ham müzik ayrı saklanır (muzik.wav her turda ham kayıttan yeniden ducking'lenir; iki kez işlenmez).
        # Süre 5 sn'lik basamağa yuvarlanır: tek sahnenin sesi yenilenince ACE-Step baştan çalışmaz.
        muzik_hedef = muzik_ham_yolu(varlik)
        muzik_uz = muzik_basamagi(sure)
        muzik_kaynak = os.path.join(KOK, senaryo["muzik"]) if senaryo.get("muzik") else None
        muzik_fp = _parmak_izi({
            "muzik": senaryo.get("muzik") or "",
            **({"kaynak_surumu": _dosya_surumu(muzik_kaynak)} if muzik_kaynak else {}),
            "muzik_tarifi": senaryo.get("muzik_tarifi") or "",
            "sure": muzik_uz,
        })
        if (senaryo.get("muzik") or senaryo.get("muzik_tarifi")) and onbellek.get("muzik", {}).get("fp") == muzik_fp and os.path.isfile(muzik_hedef) and os.path.getsize(muzik_hedef) > 44:
            muzik_var = True
            _durum_yaz("asama_sonuc", asama="muzik", durum="onbellek", motor="ffmpeg")
        elif senaryo.get("muzik"):
            _durum_yaz("asama", asama="muzik", sahne=len(sahneler), toplam=len(sahneler), motor="ffmpeg",
                       aciklama="Fon müziği hazırlanıyor")
            muzik_tmp = muzik_hedef + ".tmp.wav"
            calistir([ffmpeg_yolu(), "-y", "-loglevel", "error", "-stream_loop", "-1", "-i",
                      muzik_kaynak, "-t", str(muzik_uz), muzik_tmp])
            os.replace(muzik_tmp, muzik_hedef)
            onbellek["muzik"] = {"fp": muzik_fp}
            _onbellek_kaydet(klasor, onbellek)
            muzik_var = True
            _durum_yaz("asama_sonuc", asama="muzik", durum="tamamlandi", motor="ffmpeg")
        elif senaryo.get("muzik_tarifi"):
            _durum_yaz("asama", asama="muzik", sahne=len(sahneler), toplam=len(sahneler), motor="acestep",
                       aciklama="Fon müziği üretiliyor (ACE-Step)")
            print("3/4 Fon müziği...", flush=True)
            calistir([ACE_PY, os.path.join(KOK, "uretim", "muzik.py"), senaryo["muzik_tarifi"], str(muzik_uz),
                      muzik_hedef])
            onbellek["muzik"] = {"fp": muzik_fp}
            _onbellek_kaydet(klasor, onbellek)
            muzik_var = True
            _durum_yaz("asama_sonuc", asama="muzik", durum="tamamlandi", motor="acestep")
    else:
        print("3/4 Müzik seviyesi 0 — fon müziği eklenmiyor.", flush=True)

    # 3b) Otomatik ses ducking + yumuşak giriş/çıkış (sessiz modda yalnız fade uygulanır)
    ducking_acik = bool(senaryo.get("ducking", True)) and not sessiz_mod
    if muzik_var and os.path.isfile(muzik_ham_yolu(varlik)) and os.path.isfile(anlatim):
        muzik_ham = muzik_ham_yolu(varlik)
        muzik_hedef = os.path.join(varlik, "muzik.wav")
        duck_tmp = muzik_hedef + ".duck.wav"
        fade_out_uz = min(1.2, sure * 0.25)
        fade_out_bas = sure - fade_out_uz
        muzik_islenmis = False
        try:
            if ducking_acik:
                calistir([
                    ffmpeg_yolu(), "-y", "-loglevel", "error",
                    "-i", muzik_ham, "-i", anlatim,
                    "-filter_complex",
                    f"[1:a]apad[yan];[0:a][yan]sidechaincompress=threshold=0.03:ratio=4:attack=35:release=320,"
                    f"afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_bas:.2f}:d={fade_out_uz:.2f}[m]",
                    "-map", "[m]", "-t", f"{sure:.3f}", "-c:a", "pcm_s16le", duck_tmp,
                ])
            else:
                calistir([
                    ffmpeg_yolu(), "-y", "-loglevel", "error", "-i", muzik_ham,
                    "-af", f"afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_bas:.2f}:d={fade_out_uz:.2f}",
                    "-t", f"{sure:.3f}", "-c:a", "pcm_s16le", duck_tmp,
                ])
            if os.path.isfile(duck_tmp) and os.path.getsize(duck_tmp) > 44:
                os.replace(duck_tmp, muzik_hedef)
                muzik_islenmis = True
        except Exception:
            if os.path.isfile(duck_tmp):
                os.remove(duck_tmp)
        if not muzik_islenmis:
            shutil.copyfile(muzik_ham, muzik_hedef)  # ducking başarısızsa işlenmemiş müzikle devam

    # 4) HTML + render
    _durum_yaz("asama", asama="montaj", sahne=len(sahneler), toplam=len(sahneler), motor="hyperframes",
               aciklama="Son montaj ve video kaydı yapılıyor")
    print("4/4 Animasyon çiziliyor...", flush=True)
    faz3_varliklari(senaryo, varlik)
    with open(os.path.join(klasor, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_yaz(sahneler, zamanlar, altyazi_gruplari, sure, muzik_var, senaryo, anlatim_suresi=sure - SON_PAY))
    video = os.path.join(klasor, "video.mp4")
    gecici_video = os.path.join(klasor, "video.tmp.mp4")
    t_montaj = time.time()
    fps = str(int(senaryo.get("fps") or 30))
    if os.path.isfile(gecici_video):
        os.remove(gecici_video)
    _hf(klasor, "render", "--output", gecici_video, "--fps", fps, "--quiet")
    bilgi = video_bilgisi(gecici_video)
    if not bilgi["video_var"] or not bilgi["sure_sn"]:
        raise RuntimeError("Son montaj videosu doğrulanamadı.")
    os.replace(gecici_video, video)
    _durum_yaz("asama_sonuc", asama="montaj", durum="tamamlandi", motor="hyperframes")
    _durum_yaz("olcum", motor="montaj", sure_sn=round(time.time() - t_montaj, 1), sahne=len(sahneler))
    print("Video hazır:", video, flush=True)
    return video


SABLON = """<!doctype html>
<html lang="tr" data-resolution="{data_res}">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width={w}, height={h}">
<style>
:root {{ --zemin:{zemin}; --kart:{kart}; --yazi:{yazi}; --cizgi:{cizgi}; --kirmizi:{vurgu}; --mavi:{mavi}; --kart-ust-pay:{kart_ust_pay}; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:{w}px; height:{h}px; overflow:hidden; background:var(--zemin);
  font-family:Roboto, "Segoe UI", Arial, sans-serif; color:var(--yazi); }}
#root {{ position:relative; width:{w}px; height:{h}px;
  background:radial-gradient(circle at 20% 15%, rgba(255,255,255,.16), transparent 45%),
             radial-gradient(circle at 82% 80%, rgba(44,230,200,.14), transparent 48%), var(--zemin); }}
.video-ilerleme {{ position:absolute; top:0; left:0; right:0; height:10px; z-index:9; background:rgba(127,127,127,.22); }}
.video-ilerleme i {{ display:block; height:100%; width:0; background:linear-gradient(90deg, var(--mavi), var(--kirmizi));
  animation:video-dol {sure}s linear forwards; }}
@keyframes video-dol {{ from {{ width:0%; }} to {{ width:100%; }} }}
@keyframes altyazi-pop {{ from {{ opacity:0; transform:translateY(10px) scale(.94); }} to {{ opacity:1; transform:none; }} }}
.clip {{ position:absolute; inset:0; }}
.sahne-klip {{ width:100%; height:100%; object-fit:cover; }}
.sahne-isik {{ pointer-events:none; background:linear-gradient(180deg, rgba(4,9,20,.64) 0%, transparent 32%, transparent 62%, rgba(4,9,20,.72) 100%); }}
em {{ font-style:normal; color:var(--kirmizi); }}

@keyframes gir {{ from {{ opacity:0; transform:translateY(40px) scale(.92); }} to {{ opacity:1; transform:none; }} }}
@keyframes zipla {{ 0% {{ opacity:0; transform:scale(.6); }} 70% {{ transform:scale(1.06); }} 100% {{ opacity:1; transform:none; }} }}
@keyframes nefes {{ 0%,100% {{ transform:translateY(0) rotate(0); }} 50% {{ transform:translateY(-14px) rotate(-1.2deg); }} }}
@keyframes cik {{ to {{ opacity:0; transform:translateY(-36px) scale(.96); }} }}
@keyframes poz-al {{ 0% {{ transform:scale(1.05,.93) translateY(24px); }} 55% {{ transform:scale(.98,1.03) translateY(-8px); }} 100% {{ transform:none; }} }}
@keyframes son {{ to {{ opacity:0; }} }}
@keyframes konus-a {{ 40% {{ transform:translateY(-14px) scale(.97,1.04); }} 80% {{ transform:scale(1.03,.97); }} }}
@keyframes konus-b {{ 40% {{ transform:translateY(-7px) rotate(-1.5deg) scale(.985,1.02); }} 80% {{ transform:scale(1.015,.985); }} }}
@keyframes yaz {{ from {{ width:0; }} to {{ width:calc(var(--n) * 1ch); }} }}
@keyframes yanip {{ 50% {{ opacity:0; }} }}
@keyframes dol {{ from {{ width:0; }} to {{ width:var(--y); }} }}
@keyframes vurgu-cizgisi {{ from {{ transform:scaleY(0); }} to {{ transform:scaleY(1); }} }}

.kart {{ position:absolute; left:50%; top:calc(330px + var(--kart-ust-pay)); transform-origin:center; translate:-50% 0;
  max-width:900px; overflow-wrap:anywhere;
  animation:gir .5s cubic-bezier(.2,.9,.3,1.2) var(--d) both; }}
.cikis .kart {{ animation:gir .5s cubic-bezier(.2,.9,.3,1.2) var(--d) both, cik .22s ease-in var(--son) forwards; }}
.baslik, .sayi, .liste, .adimlar, .vurgu, .kars .taraf, .ilerleme, .alinti, .gorsel, .kutu {{ background:var(--kart);
  border:6px solid var(--cizgi); border-radius:34px; box-shadow:0 12px 0 var(--cizgi); }}
.baslik {{ top:calc(300px + var(--kart-ust-pay)); width:max-content; padding:34px 50px; font-size:var(--baslik-boyutu);
  font-weight:800; line-height:1.1; text-align:center; text-wrap:balance; }}
.sayi {{ width:860px; padding:40px 48px 48px; text-align:center; top:calc(250px + var(--kart-ust-pay)); }}
.pencere {{ display:flex; gap:12px; margin-bottom:18px; }}
.pencere i {{ width:22px; height:22px; border-radius:50%; background:#E5534B; }}
.pencere i:nth-child(2) {{ background:#E8B339; }} .pencere i:nth-child(3) {{ background:#4CAF50; }}
.sayi .ust {{ font-size:108px; font-weight:900; line-height:1.05; }}
.sayi .alt {{ font-size:56px; font-weight:700; margin-top:10px; }}
.rozet {{ display:inline-block; margin-top:28px; padding:16px 40px; border-radius:22px; background:var(--kirmizi);
  color:#fff; font-size:58px; font-weight:800; animation:zipla .45s ease-out var(--d) both; }}
.rozet em {{ color:#fff; }}
.komut {{ top:calc(420px + var(--kart-ust-pay)); display:flex; gap:20px; align-items:center; }}
.kutu {{ width:760px; height:130px; display:flex; align-items:center; padding:0 40px; border-radius:30px;
  font-family:Consolas, monospace; font-size:var(--komut-boyutu, 56px); }}
.yaz {{ display:inline-block; overflow:hidden; white-space:nowrap; width:0; flex:none;
  animation:yaz calc(var(--n) * .06s) steps(var(--n)) var(--d2) forwards; }}
.imlec {{ width:5px; height:64px; background:var(--yazi); margin-left:6px; animation:yanip 1s steps(1) 40; }}
.gonder {{ width:130px; height:130px; border-radius:50%; background:var(--mavi); color:#fff; font-size:72px;
  font-weight:900; display:flex; align-items:center; justify-content:center; box-shadow:0 10px 0 var(--cizgi); }}
.liste {{ width:880px; top:calc(260px + var(--kart-ust-pay)); padding:44px 54px; }}
.liste h2 {{ font-size:66px; font-weight:900; margin-bottom:20px; }}
.liste li {{ list-style:none; font-size:50px; font-weight:600; padding:12px 0 12px 64px; position:relative;
  animation:gir .4s ease-out var(--d) both; }}
.liste li::before {{ content:"✓"; position:absolute; left:0; color:var(--mavi); font-weight:900; }}
.adimlar {{ width:880px; top:calc(270px + var(--kart-ust-pay)); padding:24px 38px; }}
.adimlar h2, .adimlar li span, .vurgu-ust, .vurgu p {{
  display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2; overflow:hidden; }}
.adimlar h2 {{ font-size:46px; line-height:1.08; margin-bottom:12px; }}
.adimlar ol {{ counter-reset:adim; display:grid; gap:4px; }}
.adimlar li {{ counter-increment:adim; display:grid; grid-template-columns:52px minmax(0,1fr);
  gap:18px; align-items:center; font-weight:650; font-size:var(--adim-boyut, 30px); line-height:1.2;
  animation:gir .3s ease-out var(--adim-d) both; }}
.adimlar li::before {{ content:counter(adim); display:grid; place-items:center; width:46px; height:46px;
  border:3px solid var(--mavi); border-radius:50%; color:var(--yazi); font-weight:800; }}
.adim-devam {{ margin:8px 0 0 70px; font-size:22px; font-weight:700; }}
.vurgu {{ width:880px; top:calc(260px + var(--kart-ust-pay)); padding:42px 52px 42px 76px; }}
.vurgu::before {{ content:""; position:absolute; inset:34px auto 34px 28px; width:12px;
  background:var(--kirmizi); border-radius:12px; transform-origin:top;
  animation:vurgu-cizgisi .45s ease-out var(--vurgu-d) both; }}
.vurgu-ust {{ font-size:36px; font-weight:750; line-height:1.1; margin-bottom:14px; }}
.vurgu p {{ font-size:66px; font-weight:850; line-height:1.12; -webkit-line-clamp:4; }}
.kars {{ top:calc(300px + var(--kart-ust-pay)); display:flex; align-items:center; gap:26px; }}
.kars .taraf {{ width:360px; min-width:0; padding:36px 24px; text-align:center; }}
.kars .sag {{ animation:zipla .45s ease-out var(--d) both; border-color:var(--kirmizi); }}
.kars small {{ display:block; font-size:42px; font-weight:700; opacity:.75; }}
.kars b {{ display:block; font-size:66px; font-weight:900; margin-top:8px; }}
.kars .sag b {{ color:var(--kirmizi); }}
.kars .ok {{ font-size:90px; font-weight:900; color:var(--mavi); }}
.ilerleme {{ width:840px; top:calc(340px + var(--kart-ust-pay)); padding:44px 54px; }}
.ilerleme .etiket {{ display:flex; justify-content:space-between; font-size:56px; font-weight:800; margin-bottom:28px; }}
.ilerleme .etiket b {{ color:var(--kirmizi); }}
.cubuk {{ height:70px; border-radius:35px; background:rgba(127,127,127,.2); overflow:hidden; }}
.cubuk i {{ display:block; height:100%; background:var(--mavi); border-radius:35px; animation:dol 1.2s ease-out .5s both; }}
.alinti {{ width:880px; top:calc(290px + var(--kart-ust-pay)); padding:50px 60px 54px; }}
.alinti .tirnak {{ display:block; font-size:160px; line-height:.6; color:var(--kirmizi); font-family:Georgia, serif; }}
.alinti p {{ font-size:58px; font-weight:700; line-height:1.25; }}
.alinti cite {{ display:block; margin-top:26px; font-size:42px; font-style:normal; opacity:.75; }}
.gorsel {{ width:900px; top:calc(180px + var(--kart-ust-pay)); padding:18px; }}
.gorsel img {{ display:block; width:100%; height:600px; object-fit:cover; border-radius:22px; }}
.gorsel p {{ font-size:48px; font-weight:800; text-align:center; padding:18px 10px 6px; }}

div.maskot {{ position:absolute; {maskot_yer} border-radius:60px; overflow:hidden; border:6px solid var(--cizgi);
  box-shadow:0 14px 0 var(--cizgi); animation:zipla .5s ease-out var(--d) both; }}
div.maskot img {{ width:100%; height:100%; object-fit:contain; scale:1.04; animation:nefes 2.6s ease-in-out calc(var(--t, 0) * -1s) 400 both; }}
div.maskot.devam {{ animation:none; }}
div.maskot.poz-degisti > img:first-child {{ animation:nefes 2.6s ease-in-out calc(var(--t, 0) * -1s) 400 both, poz-al .42s cubic-bezier(.3,1.4,.5,1) backwards; }}
div.maskot .onceki {{ position:absolute; inset:0; animation:son .2s ease-out both; }}
.maskot-blender-ana {{ inset:auto auto 430px 50%; transform:translateX(-50%); width:1020px; height:1020px; object-fit:contain; z-index:2;
  background:transparent; border:0; border-radius:0;
  filter:drop-shadow(0 24px 40px rgba(0,0,0,.45)); }}
.maskot-blender-video {{ inset:auto 192px 300px auto; width:480px; height:480px; object-fit:contain; z-index:3;
  background:transparent; border:0; border-radius:0;
  filter:drop-shadow(0 18px 28px rgba(0,0,0,.45)); }}
.maskot-blender-orta {{ inset:auto auto 300px 50%; transform:translateX(-50%); width:560px; height:560px; object-fit:contain; z-index:3;
  background:transparent; border:0; border-radius:0;
  filter:drop-shadow(0 18px 28px rgba(0,0,0,.45)); }}
.maskot-blender-sol {{ inset:auto auto 300px 120px; width:480px; height:480px; object-fit:contain; z-index:3;
  background:transparent; border:0; border-radius:0; filter:drop-shadow(0 18px 28px rgba(0,0,0,.45)); }}
.tema-krem .maskot-blender-sol, .tema-pastel .maskot-blender-sol,
.tema-krem .maskot-blender-video, .tema-krem .maskot-blender-orta, .tema-krem .maskot-blender-ana,
.tema-pastel .maskot-blender-video, .tema-pastel .maskot-blender-orta, .tema-pastel .maskot-blender-ana {{
  filter:drop-shadow(0 16px 26px rgba(24,30,44,.34)) drop-shadow(0 2px 6px rgba(24,30,44,.22)); }}
.karma .sahne {{ z-index:2; }}
.karma .altyazi {{ z-index:4; }}
.karma .maskot {{ border:0; border-radius:0;
  overflow:visible; box-shadow:none; animation:gir .5s ease-out var(--d) both; }}
.karma .maskot img {{ object-fit:contain; object-position:var(--mx, 100%) 100%; transform-origin:var(--mx, 100%) 100%;
  filter:drop-shadow(0 14px 18px #0008); animation:none; }}
.karma .arka-fon {{ filter:blur(14px) brightness(.6); transform:scale(1.08); }}
/* Arka plansız altyazı stilleri parlak videoda metin boyunda yumuşak bir karartma alır (tam genişlik bant değil) */
.karma.stil-dis_cizgi .altyazi span, .karma.stil-hormozi .altyazi span {{ background:rgba(0,0,0,.3) !important;
  box-shadow:0 0 26px 14px rgba(0,0,0,.3) !important; }}
.karma .sahne-klip.gecis {{ animation:klip-gir .45s cubic-bezier(.2,.8,.2,1) both; }}
@keyframes klip-gir {{ from {{ transform:scale(1.08); filter:brightness(1.35); }} to {{ transform:none; filter:none; }} }}
.karma .kart {{ backdrop-filter:blur(16px); -webkit-backdrop-filter:blur(16px); box-shadow:0 20px 50px rgba(0,0,0,.35); }}
.karma.stil-kutu .altyazi span {{ background:rgba(10,16,28,.88); color:#fff; border:2px solid rgba(255,255,255,.14); }}
.karma {{ --alt-vurgu:#5ef2dc; --alt-golge:0 0 18px rgba(94,242,220,.45); }}

.altyazi {{ bottom:auto; {altyazi_konum}; z-index:4; display:flex; justify-content:center; align-items:flex-start; }}
.altyazi span {{ padding:16px 38px; border-radius:28px; background:var(--kart); font-size:{altyazi_boyut}px;
  max-width:920px; text-align:center; line-height:1.15; overflow-wrap:anywhere;
  font-weight:850; letter-spacing:-.01em; box-shadow:0 12px 32px rgba(0,0,0,.22);
  animation:altyazi-pop .16s cubic-bezier(.2,.9,.3,1.2) both; }}
.altyazi i {{ font-style:normal; display:inline-block; animation:kelime var(--b) steps(1) var(--a); }}
@keyframes kelime {{ from, to {{ color:var(--alt-vurgu, var(--mavi)); transform:scale(var(--alt-olcek, 1.04)); text-shadow:var(--alt-golge, none); }} }}

/* Altyazı stilleri */
.stil-dis_cizgi .altyazi span {{ background:transparent !important; border:0 !important; box-shadow:none !important;
  color:#fff !important; -webkit-text-stroke:3px #0b1020; paint-order:stroke fill; word-spacing:.1em;
  text-shadow:0 6px 18px rgba(0,0,0,.85); }}
.stil-dis_cizgi {{ --alt-vurgu:#FFE033; }}
.stil-minimal .altyazi span {{ background:rgba(12,16,24,.56) !important; color:#fff !important; border:1px solid rgba(255,255,255,.22) !important;
  backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px); font-weight:700; border-radius:18px; padding:12px 30px; }}
.stil-minimal {{ --alt-vurgu:#6EE7F9; }}
.stil-hormozi .altyazi span {{ background:transparent !important; border:0 !important; box-shadow:none !important;
  color:#FFFFFF !important; text-transform:uppercase; font-weight:950; letter-spacing:.03em; word-spacing:.18em;
  -webkit-text-stroke:4px #000000; paint-order:stroke fill;
  text-shadow:0 8px 0 #000, 0 14px 28px rgba(0,0,0,.75); }}
.stil-hormozi {{ --alt-vurgu:#FFE033; --alt-olcek:1.1; }}
.stil-hormozi .altyazi i {{ margin:0 .06em; }}

/* Marka filigranı */
.marka-filigran {{ position:absolute; top:38px; right:42px; z-index:10; pointer-events:none;
  padding:8px 18px; border-radius:999px; background:rgba(12,16,26,.46); color:#fff;
  border:1px solid rgba(255,255,255,.24); backdrop-filter:blur(8px); -webkit-backdrop-filter:blur(8px);
  font-size:28px; font-weight:800; letter-spacing:.01em; text-shadow:0 2px 8px rgba(0,0,0,.5); }}

/* 16:9 Yatay (1920x1080) yerleşimi */
.oran-16x9 .kart {{ left:34%; top:calc(120px + var(--kart-ust-pay) * 0.4); max-width:1080px; }}
.oran-16x9 .baslik, .oran-16x9 .sayi, .oran-16x9 .liste, .oran-16x9 .adimlar,
.oran-16x9 .vurgu, .oran-16x9 .ilerleme, .oran-16x9 .alinti, .oran-16x9 .gorsel {{ top:calc(110px + var(--kart-ust-pay) * 0.4); }}
.oran-16x9 .gorsel img {{ height:420px; }}
.oran-16x9 .maskot {{ left:auto !important; translate:none !important; right:90px; bottom:110px; width:460px; height:460px; }}
.oran-16x9 .maskot-blender-ana {{ bottom:120px; width:760px; height:760px; }}
.oran-16x9 .maskot-blender-video, .oran-16x9 .maskot-blender-orta, .oran-16x9 .maskot-blender-sol {{ left:auto; transform:none; right:80px; bottom:100px; width:460px; height:460px; }}
.oran-16x9 .altyazi {{ top:auto !important; bottom:72px !important; }}
.oran-16x9 .altyazi span {{ max-width:1460px; }}
/* 9:16: altyazı TikTok/Reels/Shorts güvenli alanında kalsın (x 120-888 px; sağdaki düğme sütunu) */
.oran-9x16 .altyazi {{ padding:0 192px 0 120px; }}
.oran-9x16 .altyazi span {{ max-width:768px; }}

/* 1:1 Kare (1080x1080) yerleşimi */
.oran-1x1 .kart {{ top:calc(90px + var(--kart-ust-pay) * 0.35); max-width:920px; }}
.oran-1x1 .baslik, .oran-1x1 .sayi, .oran-1x1 .liste, .oran-1x1 .adimlar,
.oran-1x1 .vurgu, .oran-1x1 .ilerleme, .oran-1x1 .alinti, .oran-1x1 .gorsel {{ top:calc(85px + var(--kart-ust-pay) * 0.35); }}
.oran-1x1 .gorsel img {{ height:380px; }}
.oran-1x1 .maskot {{ width:360px; height:360px; bottom:140px; }}
.oran-1x1 .maskot-blender-ana {{ bottom:140px; width:680px; height:680px; }}
.oran-1x1 .maskot-blender-video, .oran-1x1 .maskot-blender-orta, .oran-1x1 .maskot-blender-sol {{ bottom:140px; width:360px; height:360px; }}
.oran-1x1 .altyazi {{ top:auto !important; bottom:44px !important; }}
{ek_css}
</style>
</head>
<body class="{mod} tema-{tema} {oran_sinif} stil-{altyazi_stil}">
<div id="root" data-composition-id="main" data-start="0" data-duration="{sure}" data-width="{w}" data-height="{h}" data-no-timeline>
<div class="video-ilerleme" aria-hidden="true"><i></i></div>
{marka}
{sahneler}
{altyazi}
<audio id="anlatim" src="assets/anlatim.wav" data-start="0" data-duration="{anlatim_suresi}" data-track-index="5"></audio>
{muzik}
{ek}
</div>
</body>
</html>
"""

if __name__ == "__main__":
    # Doğrudan komut satırından (cp1254 konsol/yönlendirme) çalışınca alt süreç çıktısındaki işaretler çökertmesin
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # alt süreçler (ses.py) de UTF-8 yazsın
    assert vurgu("<b> *48 saat*") == "&lt;b&gt; <em>48 saat</em>"
    assert altyazi_klipleri([("a", 0, .2), ("b", .2, .4), ("c", .4, .6), ("d", .6, .8)]).count('class="clip') == 2
    assert kart_coz("liste", "Dikkat | bir | iki") == {"tur": "liste", "baslik": "Dikkat", "maddeler": ["bir", "iki"]}
    assert kart_coz("sayi", "8 GB | ekran kartı") == {"tur": "sayi", "ust": "8 GB", "alt": "ekran kartı"}
    h = hizala([("görselleri", 0, .5), ("Effluax,", .5, 1), ("müziği", 1, 1.4), ("İzlediğiniz", 3, 3.5)],
               "görselleri FLUX, müziği")
    assert [w for w, _, _ in h] == ["görselleri", "FLUX,", "müziği"] and h[1][1:] == (.5, 1), h
    with open(sys.argv[1], encoding="utf-8") as f:
        senaryo_ = json.load(f)
    if "--onizleme" in sys.argv:
        print("Önizleme hazır:", onizleme(senaryo_, os.path.abspath(sys.argv[2])), flush=True)
    else:
        yeniden = None
        if "--yeniden-dene-sahne" in sys.argv:
            idx_arg = sys.argv.index("--yeniden-dene-sahne")
            if idx_arg + 1 < len(sys.argv):
                yeniden = int(sys.argv[idx_arg + 1])
        uret(senaryo_, os.path.abspath(sys.argv[2]), yeniden_dene_sahne=yeniden)
