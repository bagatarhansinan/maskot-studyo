"""Maskotlu anlatım videosu (Reels tarzı): üstte animasyonlu kart, ortada kelime kelime altyazı, altta poz
değiştiren maskot. Çizim HyperFrames (Apache-2.0) ile, animasyonlar saf CSS (GSAP yok).

python uretim/anlatim.py senaryo.json cikti_klasoru

senaryo.json:
{
  "ses": "tts/sesler/01_sicak_derin_erkek.wav",   # anlatıcı klonu
  "maskot": "maskot",                             # poz png'lerinin klasörü (maskot/<ad> de olur)
  "muzik": "hazir.wav" | "muzik_tarifi": "...",   # ikisi de yoksa müziksiz
  "muzik_seviye": 0.10,
  "tema": "krem" | "koyu" | "pastel",
  "altyazi_konum": "orta" | "ust" | "alt", "altyazi_boyut": 52,
  "maskot_konum": "orta" | "sag",
  "telaffuz_kontrol": true,
  "sahneler": [{"metin": "Anlatım cümlesi.", "poz": "saskin", "kart": {"tur": "baslik", "yazi": "Mac'te *48 saat*"}}]
}
Kart türleri ve alanları KART_ALANLARI'nda. Kart yazılarında *yıldız* arası vurgulanır.
"""
import difflib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from uretim.ortak import ACE_PY, KOK, TTS_PY, ffmpeg_yolu, sonuc_oku  # noqa: E402
from uretim.maskot_gorsel import maskot_katmani  # noqa: E402
from uretim.qa import video_bilgisi  # noqa: E402

_TR_ESLEME = str.maketrans("ıİ", "ii")
_SAYI_SOZLERI = dict(zip(
    ("sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz",
     "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan", "yüz"),
    (*range(10), *range(10, 101, 10)),
))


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
SON_PAY = 0.8  # son sahne bitince kısa bekleme (sn)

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
    "krem": ("#FBF1E3", "#FFFDF8", "#2A1E1A", "#2A1E1A", "#C0392B", "#2B6CB0"),
    "koyu": ("#17171F", "#24242F", "#F4F1EA", "#000000", "#FF6B5B", "#6CB4FF"),
    "pastel": ("#EAF4F4", "#FFFFFF", "#23313D", "#23313D", "#E26D5C", "#3D7FB8"),
}
MUZIK_TARZLARI = {  # panelde örneği dinlenen hazır fon müzikleri (ACE-Step tarifi)
    "Neşeli lo-fi": "light playful lo-fi beat, soft plucked synths, warm and upbeat, no vocals",
    "Merak / gizem": "mysterious ambient pads, slow pulsing bass, curious and suspenseful, no vocals",
    "Enerjik pop": "energetic modern pop instrumental, punchy drums, bright synths, motivating, no vocals",
    "Sakin piyano": "calm soft piano, gentle and warm, slow tempo, minimal, no vocals",
    "Belgesel orkestral": "cinematic documentary orchestral, light strings and soft percussion, inspiring, no vocals",
}
ORNEKLER = os.path.join(KOK, "animasyon", "ornekler")  # müzik ve tema örnek dosyaları
ALTYAZI_KONUM = {"ust": "top:110px", "orta": "top:860px", "alt": "top:auto; bottom:110px"}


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
        return f'<div class="kart adimlar" style="--d:{d}">{baslik}<ol>{satirlar}</ol>{devam}</div>'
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
    """Whisper kelime zamanlarını senaryo kelimelerine taşır: altyazı senaryoyla birebir aynı olur
    (Whisper'ın 'FLUX'u 'Effluax' duyması ya da sessizlikte uydurduğu cümle ekrana çıkmaz)."""
    hedef = metin.split()
    if not kelimeler or not hedef:
        return []
    es = difflib.SequenceMatcher(a=[_esleme_metni(w) for w, _, _ in kelimeler],
                                 b=[_esleme_metni(w) for w in hedef], autojunk=False)
    sonuc = []
    for islem, a1, a2, b1, b2 in es.get_opcodes():
        if b1 == b2:  # yalnız Whisper'da olan kelime: at
            continue
        if islem == "equal":
            sonuc.extend((hedef[k], bas, bit)
                         for k, (_, bas, bit) in zip(range(b1, b2), kelimeler[a1:a2]))
            continue
        if a1 == a2:  # Whisper duymamış: bir öncekinin bitişine yapıştır
            bas = bit = sonuc[-1][2] if sonuc else kelimeler[0][1]
        else:
            bas, bit = kelimeler[a1][1], kelimeler[a2 - 1][2]
        adim = (bit - bas) / (b2 - b1)
        sonuc += [(hedef[k], bas + adim * (k - b1), bas + adim * (k - b1 + 1)) for k in range(b1, b2)]
    return sonuc


def altyazi_klipleri(kelimeler, parca=3):
    """Her kelime için bir klip: o anki 2-3 kelimelik grup, konuşulan kelime vurgulu."""
    klipler = []
    for g in range(0, len(kelimeler), parca):
        grup = kelimeler[g:g + parca]
        for j, (_, bas, _) in enumerate(grup):
            k = g + j
            bit = kelimeler[k + 1][1] if k + 1 < len(kelimeler) else grup[-1][2] + 0.3
            sozler = " ".join(f"<em>{html.escape(w)}</em>" if i == j else html.escape(w)
                              for i, (w, _, _) in enumerate(grup))
            klipler.append(f'<div id="a{k}" class="clip altyazi" data-start="{bas:.3f}" '
                           f'data-duration="{max(bit - bas, 0.05):.3f}" data-track-index="3"><span>{sozler}</span></div>')
    return "\n".join(klipler)


def altyazi_srt_yaz(kelimeler, yol):
    def zaman(sn):
        ms = max(0, round(sn * 1000))
        saat, ms = divmod(ms, 3600000)
        dakika, ms = divmod(ms, 60000)
        saniye, ms = divmod(ms, 1000)
        return f"{saat:02}:{dakika:02}:{saniye:02},{ms:03}"

    with open(yol, "w", encoding="utf-8") as f:
        for i in range(0, len(kelimeler), 4):
            grup = kelimeler[i:i + 4]
            bas, bit = grup[0][1], max(grup[0][1] + .05, grup[-1][2])
            if i + 4 < len(kelimeler):
                bit = max(bas + .001, min(bit, kelimeler[i + 4][1]))
            f.write(f"{i // 4 + 1}\n{zaman(bas)} --> {zaman(bit)}\n"
                    + " ".join(w for w, _, _ in grup) + "\n\n")


def html_yaz(sahneler, zamanlar, kelimeler, sure, muzik_var, ayar=None, anlatim_suresi=None):
    ayar = ayar or {}
    mod = ayar.get("mod", "maskot")
    govde = []
    for i, (sahne, (bas, uz)) in enumerate(zip(sahneler, zamanlar)):
        poz = sahne.get("poz", "anlatiyor")
        klip = sahne.get("_klip") if mod != "maskot" else None
        arka = (f'<video id="v{i}" class="clip sahne-klip" src="{html.escape(klip)}" '
                f'data-start="{bas:.3f}" data-duration="{uz:.3f}" data-track-index="0" muted playsinline></video>'
                if klip else "")
        if mod == "video":
            govde.append(arka)
            continue
        poz_src = sahne.get("_maskot_src") or f"assets/{poz}{'_seffaf' if mod == 'karma' else ''}.png"
        isik = '<div class="clip sahne-isik" aria-hidden="true"></div>' if mod == "karma" and klip else ""
        govde.append(
            arka +
            f'<div id="s{i}" class="clip sahne" data-start="{bas:.3f}" data-duration="{uz:.3f}" data-track-index="1">'
            f'{isik}'
            f'{kart_html(sahne.get("kart", {}), bas, sahne.get("_gorsel"))}'
            f'<div class="maskot" style="--d:{0 if bas else -1}s"><img src="{html.escape(poz_src)}" alt="Maskot"></div></div>')
    muzik = (f'<audio id="muzik" src="assets/muzik.wav" data-start="0" data-duration="{sure:.3f}" data-track-index="6" '
             f'data-volume="{float(ayar.get("muzik_seviye", 0.10)):.2f}"></audio>' if muzik_var else "")
    zemin, kart, yazi, cizgi, vurgu_r, mavi = TEMALAR[ayar.get("tema", "krem")]
    maskot_sag = mod == "karma" or ayar.get("maskot_konum", "orta") == "sag"
    return SABLON.format(
        sure=f"{sure:.3f}", mod=mod, anlatim_suresi=f"{sure if anlatim_suresi is None else anlatim_suresi:.3f}",
        sahneler="\n".join(govde), altyazi=altyazi_klipleri(kelimeler), muzik=muzik,
        zemin=zemin, kart=kart, yazi=yazi, cizgi=cizgi, vurgu=vurgu_r, mavi=mavi,
        altyazi_konum=ALTYAZI_KONUM[ayar.get("altyazi_konum", "orta")], altyazi_boyut=int(ayar.get("altyazi_boyut", 52)),
        maskot_yer=("right:50px; bottom:120px; width:560px; height:560px;" if maskot_sag
                    else "left:50%; translate:-50% 0; bottom:150px; width:800px; height:800px;"))


def calistir(cmd, **kw):
    """Alt süreci çalıştırır; çıktısını satır satır aktarır (panelde ilerleme görünsün), tamamını döndürür."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", **kw)
    satirlar = []
    for satir in p.stdout:
        satirlar.append(satir)
        if satir.strip() and not satir.lstrip().startswith(("Loading", "Fetching", "\r")) and "%|" not in satir:
            print("   " + satir.rstrip()[:200], flush=True)
    if p.wait():
        raise RuntimeError(f"{os.path.basename(cmd[1] if len(cmd) > 1 else cmd[0])} hata verdi:\n{''.join(satirlar)[-2000:]}")
    return "".join(satirlar)


def _hazirla(senaryo, klasor):
    """Senaryoyu doğrular, pozları assets/ altına kopyalar, HyperFrames proje dosyalarını yazar."""
    sahneler = senaryo["sahneler"]
    assert sahneler and all(s.get("metin", "").strip() for s in sahneler), "Her sahnenin metni olmalı"
    for s in sahneler:  # sahne içindeki boş satır ses.py'de ayrı parça olur ve zamanlamayı kaydırır
        s["metin"] = " ".join(s["metin"].split())
    assert senaryo.get("tema", "krem") in TEMALAR and senaryo.get("altyazi_konum", "orta") in ALTYAZI_KONUM
    maskot = os.path.join(KOK, senaryo.get("maskot", "maskot"))
    varlik = os.path.join(klasor, "assets")
    os.makedirs(varlik, exist_ok=True)
    mod = senaryo.get("mod", "maskot")
    for ad in dict.fromkeys(s.get("poz", "anlatiyor") for s in sahneler) if mod != "video" else []:
        poz = os.path.join(maskot, ad + ".png")
        if not os.path.isfile(poz):
            raise FileNotFoundError(f"Poz yok: {poz}")
        if mod == "karma":
            with open(os.path.join(varlik, ad + "_seffaf.png"), "wb") as f:
                f.write(maskot_katmani(poz))
        else:
            shutil.copy2(poz, varlik)
    for ad, icerik in (("meta.json", {"id": "anlatim", "name": "anlatim"}),
                       ("hyperframes.json", {"paths": {"assets": "assets"}})):
        with open(os.path.join(klasor, ad), "w", encoding="utf-8") as f:
            json.dump(icerik, f)
    return sahneler, varlik


def sahne_kliplerini_hazirla(sahneler, zamanlar, varlik, konu, uretilebilir=True, calistirici=None,
                            klip_bilgisi=video_bilgisi):
    """Sessiz sahne kliplerini anlatım süresine uydurur."""
    calis = calistirici or calistir
    moduller = os.path.join(KOK, "uretim")
    for i, (sahne, (_, sure)) in enumerate(zip(sahneler, zamanlar)):
        kaynak = sahne.get("klip")
        if kaynak or uretilebilir:
            print(f"Klip {i+1}/{len(sahneler)} hazırlanıyor…", flush=True)
        if not kaynak:
            if not uretilebilir:
                continue
            istem = sahne.get("video_istemi") or f"{konu}. {sahne['metin']}"
            print(f"Klip {i+1}/{len(sahneler)}: görsel çiziliyor (FLUX)…", flush=True)
            resim = os.path.join(varlik, f"klip_{i}_referans.png")
            kaynak = os.path.join(varlik, f"klip_{i}_kaynak.mp4")
            calis([TTS_PY, os.path.join(moduller, "gorsel.py"), "--istem", istem + ", no text",
                   "--cikti", resim, "--genislik", "432", "--yukseklik", "768"])
            print(f"Klip {i+1}/{len(sahneler)}: hareket üretiliyor (Wan)…", flush=True)
            calis([TTS_PY, os.path.join(moduller, "video.py"), "--resim", resim,
                   "--istem", "Subtle natural camera movement, preserve the subject and composition.",
                   "--cikti", kaynak, "--kare", "49", "--adim", "20"])
        klip_suresi = klip_bilgisi(kaynak)["sure_sn"]
        if not klip_suresi or klip_suresi <= 0:
            raise ValueError(f"{i+1}. sahnenin klip süresi okunamadı.")
        yavaslatma = max(1, min(1.8, sure / klip_suresi))
        dolgu = max(0, sure - klip_suresi * yavaslatma) + .1
        kamera = ""
        if dolgu > .2:
            # Klip sahneyi doldurmazsa döngü yerine son karede yumuşak kamera yaklaşması.
            kamera = (f",zoompan=z='1+0.07*min(on/{max(1, round(sure * 30))},1)'"
                      ":x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=30")
        ad = f"klip_{i}.mp4"
        calis([ffmpeg_yolu(), "-y", "-loglevel", "error", "-protocol_whitelist", "file", "-i", kaynak,
               "-t", f"{sure:.3f}", "-map", "0:v:0", "-an",
               "-vf", (f"setpts={yavaslatma:.6f}*(PTS-STARTPTS),"
                       "scale=1080:1920:force_original_aspect_ratio=increase:force_divisible_by=2,crop=1080:1920,"
                       f"setsar=1,fps=30,tpad=stop_mode=clone:stop_duration={dolgu:.3f}{kamera}"),
               "-c:v", "libx264", "-preset", "veryfast", "-g", "30", "-pix_fmt", "yuv420p", os.path.join(varlik, ad)])
        sahne["_klip"] = f"assets/{ad}"


def _hf(klasor, *argumanlar):
    """HyperFrames komutu; panel Node kurulmadan önceki PATH'le açılmış olabilir."""
    return calistir([NPX, "--yes", HF_SURUM, *argumanlar], cwd=klasor,
                    env=dict(os.environ, PATH=os.path.dirname(NPX) + os.pathsep + os.environ.get("PATH", "")))


def onizleme(senaryo, klasor, sahne_sn=3.0):
    """Ses ve müzik üretmeden hızlı taslak: her sahnenin oturmuş halinden bir kare, tek resimde ızgara (~1 dk).
    Altyazı kelimeleri sahne içine eşit dağıtılır; FLUX ile çizilecek görsel kartları burada yalnız yazısıyla görünür."""
    sahneler, varlik = _hazirla(senaryo, klasor)
    for i, s in enumerate(sahneler):
        istem = s.get("kart", {}).get("istem", "")
        if s.get("kart", {}).get("tur") == "gorsel" and os.path.isfile(istem):
            shutil.copy2(istem, os.path.join(varlik, f"gorsel_{i}.png"))
            s["_gorsel"] = f"assets/gorsel_{i}.png"
    zamanlar = [(i * sahne_sn, sahne_sn) for i in range(len(sahneler))]
    if senaryo.get("mod", "maskot") != "maskot":
        sahne_kliplerini_hazirla(sahneler, zamanlar, varlik, "", uretilebilir=False)
    kelimeler = []
    for (bas, uz), s in zip(zamanlar, sahneler):
        sozler = s["metin"].split()
        adim = (uz - 0.4) / len(sozler)
        kelimeler += [(w, bas + k * adim, bas + (k + 1) * adim) for k, w in enumerate(sozler)]
    sure = len(sahneler) * sahne_sn
    calistir([ffmpeg_yolu(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
              "-t", f"{sure}", os.path.join(varlik, "anlatim.wav")])
    with open(os.path.join(klasor, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_yaz(sahneler, zamanlar, kelimeler, sure, False, senaryo))
    cikti = os.path.join(klasor, "kareler")
    anlar = ",".join(f"{bas + uz * 0.8:.2f}" for bas, uz in zamanlar)  # kart animasyonu bitmiş, altyazı ortada
    _hf(klasor, "snapshot", "--at", anlar, "--no-end", "--output", cikti)
    sayfa = os.path.join(cikti, "contact-sheet.jpg")
    if not os.path.isfile(sayfa):
        raise RuntimeError(f"Önizleme resmi oluşmadı: {cikti}")
    return sayfa


def uret(senaryo, klasor):
    sahneler, varlik = _hazirla(senaryo, klasor)

    # 0) Görsel kartları: var olan dosya kopyalanır, tarif verilmişse FLUX çizer
    for i, s in enumerate(sahneler):
        kart = s.get("kart", {})
        if kart.get("tur") != "gorsel" or not kart.get("istem"):
            continue
        hedef = os.path.join(varlik, f"gorsel_{i}.png")
        if os.path.isfile(kart["istem"]):
            shutil.copy2(kart["istem"], hedef)
        else:
            print(f"0/4 Görsel kartı {i + 1} (FLUX)...", flush=True)
            calistir([TTS_PY, os.path.join(KOK, "uretim", "gorsel.py"), "--istem", kart["istem"], "--cikti", hedef,
                      "--genislik", "1024", "--yukseklik", "768"])
        s["_gorsel"] = f"assets/gorsel_{i}.png"

    # 1) Ses: sahneler boş satırla ayrılır, ses.py her parçayı ayrı üretir ve sürelerini döndürür
    anlatim = os.path.join(varlik, "anlatim.wav")
    metin_dosya = os.path.join(klasor, "metin.txt")
    with open(metin_dosya, "w", encoding="utf-8") as f:
        f.write("\n\n".join(s["metin"] for s in sahneler))
    print("1/4 Seslendirme...", flush=True)
    cmd = [TTS_PY, os.path.join(KOK, "uretim", "ses.py"), "--metin-dosya", metin_dosya,
           "--ses", os.path.join(KOK, senaryo["ses"]), "--cikti", anlatim]
    bilgi = sonuc_oku(calistir(cmd + (["--kontrol"] if senaryo.get("telaffuz_kontrol", True) else [])))
    assert len(bilgi["parca_sureleri"]) == len(sahneler), "Ses parça sayısı sahne sayısıyla aynı değil"
    zamanlar, t = [], 0.0
    for i, uz in enumerate(bilgi["parca_sureleri"]):
        ek = bilgi["bosluk_sn"] if i < len(sahneler) - 1 else SON_PAY
        zamanlar.append((t, uz + ek))
        t += uz + ek
    sure = t
    if senaryo.get("mod", "maskot") != "maskot":
        sahne_kliplerini_hazirla(sahneler, zamanlar, varlik, senaryo.get("konu", ""))

    # 2) Kelime zamanları: Whisper'dan, kelimelerin kendisi senaryodan
    print("2/4 Altyazı zamanları...", flush=True)
    from uretim.montaj import kelime_zamanlari
    kelimeler = hizala(kelime_zamanlari(anlatim), " ".join(s["metin"] for s in sahneler))
    altyazi_srt_yaz(kelimeler, os.path.join(klasor, "altyazi.srt"))

    # 3) Müzik (opsiyonel)
    muzik_var = False
    if senaryo.get("muzik"):
        # video süresince döngüye al: kısa müzik videonun ortasında bitmesin
        calistir([ffmpeg_yolu(), "-y", "-loglevel", "error", "-stream_loop", "-1", "-i",
                  os.path.join(KOK, senaryo["muzik"]), "-t", f"{sure:.2f}", os.path.join(varlik, "muzik.wav")])
        muzik_var = True
    elif senaryo.get("muzik_tarifi"):
        print("3/4 Fon müziği...", flush=True)
        calistir([ACE_PY, os.path.join(KOK, "uretim", "muzik.py"), senaryo["muzik_tarifi"], str(round(sure + 1)),
                  os.path.join(varlik, "muzik.wav")])
        muzik_var = True

    # 4) HTML + render
    print("4/4 Animasyon çiziliyor...", flush=True)
    with open(os.path.join(klasor, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_yaz(sahneler, zamanlar, kelimeler, sure, muzik_var, senaryo, anlatim_suresi=sure - SON_PAY))
    video = os.path.join(klasor, "video.mp4")
    _hf(klasor, "render", "--output", video, "--fps", "30", "--quiet")
    print("Video hazır:", video, flush=True)
    return video


SABLON = """<!doctype html>
<html lang="tr" data-resolution="portrait">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<style>
:root {{ --zemin:{zemin}; --kart:{kart}; --yazi:{yazi}; --cizgi:{cizgi}; --kirmizi:{vurgu}; --mavi:{mavi}; }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:1080px; height:1920px; overflow:hidden; background:var(--zemin);
  font-family:"Segoe UI", Arial, sans-serif; color:var(--yazi); }}
#root {{ position:relative; width:1080px; height:1920px; }}
.clip {{ position:absolute; inset:0; }}
.sahne-klip {{ width:100%; height:100%; object-fit:cover; }}
.sahne-isik {{ pointer-events:none; background:linear-gradient(180deg, #02061178, transparent 35%, transparent 65%, #02061182); }}
em {{ font-style:normal; color:var(--kirmizi); }}

@keyframes gir {{ from {{ opacity:0; transform:translateY(40px) scale(.92); }} to {{ opacity:1; transform:none; }} }}
@keyframes zipla {{ 0% {{ opacity:0; transform:scale(.6); }} 70% {{ transform:scale(1.06); }} 100% {{ opacity:1; transform:none; }} }}
@keyframes nefes {{ 0%,100% {{ transform:translateY(0) rotate(0); }} 50% {{ transform:translateY(-14px) rotate(-1.2deg); }} }}
@keyframes yaz {{ from {{ width:0; }} to {{ width:calc(var(--n) * 1ch); }} }}
@keyframes yanip {{ 50% {{ opacity:0; }} }}
@keyframes dol {{ from {{ width:0; }} to {{ width:var(--y); }} }}
@keyframes vurgu-cizgisi {{ from {{ transform:scaleY(0); }} to {{ transform:scaleY(1); }} }}

.kart {{ position:absolute; left:50%; top:330px; transform-origin:center; translate:-50% 0;
  max-width:900px; overflow-wrap:anywhere;
  animation:gir .5s cubic-bezier(.2,.9,.3,1.2) var(--d) both; }}
.baslik, .sayi, .liste, .adimlar, .vurgu, .kars .taraf, .ilerleme, .alinti, .gorsel, .kutu {{ background:var(--kart);
  border:6px solid var(--cizgi); border-radius:34px; box-shadow:0 12px 0 var(--cizgi); }}
.baslik {{ top:300px; width:max-content; padding:34px 50px; font-size:var(--baslik-boyutu);
  font-weight:800; line-height:1.1; text-align:center; text-wrap:balance; }}
.sayi {{ width:860px; padding:40px 48px 48px; text-align:center; top:250px; }}
.pencere {{ display:flex; gap:12px; margin-bottom:18px; }}
.pencere i {{ width:22px; height:22px; border-radius:50%; background:#E5534B; }}
.pencere i:nth-child(2) {{ background:#E8B339; }} .pencere i:nth-child(3) {{ background:#4CAF50; }}
.sayi .ust {{ font-size:108px; font-weight:900; line-height:1.05; }}
.sayi .alt {{ font-size:56px; font-weight:700; margin-top:10px; }}
.rozet {{ display:inline-block; margin-top:28px; padding:16px 40px; border-radius:22px; background:var(--kirmizi);
  color:#fff; font-size:58px; font-weight:800; animation:zipla .45s ease-out var(--d) both; }}
.rozet em {{ color:#fff; }}
.komut {{ top:420px; display:flex; gap:20px; align-items:center; }}
.kutu {{ width:760px; height:130px; display:flex; align-items:center; padding:0 40px; border-radius:30px;
  font-family:Consolas, monospace; font-size:var(--komut-boyutu, 56px); }}
.yaz {{ display:inline-block; overflow:hidden; white-space:nowrap; width:0; flex:none;
  animation:yaz calc(var(--n) * .06s) steps(var(--n)) var(--d2) forwards; }}
.imlec {{ width:5px; height:64px; background:var(--yazi); margin-left:6px; animation:yanip 1s steps(1) infinite; }}
.gonder {{ width:130px; height:130px; border-radius:50%; background:var(--mavi); color:#fff; font-size:72px;
  font-weight:900; display:flex; align-items:center; justify-content:center; box-shadow:0 10px 0 var(--cizgi); }}
.liste {{ width:880px; top:230px; padding:44px 54px; }}
.liste h2 {{ font-size:66px; font-weight:900; margin-bottom:20px; }}
.liste li {{ list-style:none; font-size:50px; font-weight:600; padding:12px 0 12px 64px; position:relative;
  animation:gir .4s ease-out var(--d) both; }}
.liste li::before {{ content:"✓"; position:absolute; left:0; color:var(--mavi); font-weight:900; }}
.adimlar {{ width:880px; top:190px; padding:24px 38px; }}
.adimlar h2, .adimlar li span, .vurgu-ust, .vurgu p {{
  display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2; overflow:hidden; }}
.adimlar h2 {{ font-size:46px; line-height:1.08; margin-bottom:12px; }}
.adimlar ol {{ counter-reset:adim; display:grid; gap:4px; }}
.adimlar li {{ counter-increment:adim; display:grid; grid-template-columns:52px minmax(0,1fr);
  gap:18px; align-items:center; font-weight:650; font-size:30px; line-height:1.05;
  animation:gir .3s ease-out var(--adim-d) both; }}
.adimlar li::before {{ content:counter(adim); display:grid; place-items:center; width:46px; height:46px;
  border:3px solid var(--mavi); border-radius:50%; color:var(--yazi); font-weight:800; }}
.adim-devam {{ margin:8px 0 0 70px; font-size:22px; font-weight:700; }}
.vurgu {{ width:880px; top:260px; padding:42px 52px 42px 76px; }}
.vurgu::before {{ content:""; position:absolute; inset:34px auto 34px 28px; width:12px;
  background:var(--kirmizi); border-radius:12px; transform-origin:top;
  animation:vurgu-cizgisi .45s ease-out var(--vurgu-d) both; }}
.vurgu-ust {{ font-size:36px; font-weight:750; line-height:1.1; margin-bottom:14px; }}
.vurgu p {{ font-size:66px; font-weight:850; line-height:1.12; -webkit-line-clamp:4; }}
.kars {{ top:300px; display:flex; align-items:center; gap:26px; }}
.kars .taraf {{ width:380px; min-width:0; padding:36px 24px; text-align:center; }}
.kars .sag {{ animation:zipla .45s ease-out var(--d) both; border-color:var(--kirmizi); }}
.kars small {{ display:block; font-size:42px; font-weight:700; opacity:.75; }}
.kars b {{ display:block; font-size:66px; font-weight:900; margin-top:8px; }}
.kars .sag b {{ color:var(--kirmizi); }}
.kars .ok {{ font-size:90px; font-weight:900; color:var(--mavi); }}
.ilerleme {{ width:880px; top:340px; padding:44px 54px; }}
.ilerleme .etiket {{ display:flex; justify-content:space-between; font-size:56px; font-weight:800; margin-bottom:28px; }}
.ilerleme .etiket b {{ color:var(--kirmizi); }}
.cubuk {{ height:70px; border-radius:35px; background:rgba(127,127,127,.2); overflow:hidden; }}
.cubuk i {{ display:block; height:100%; background:var(--mavi); border-radius:35px; animation:dol 1.2s ease-out .5s both; }}
.alinti {{ width:880px; top:260px; padding:50px 60px 54px; }}
.alinti .tirnak {{ display:block; font-size:160px; line-height:.6; color:var(--kirmizi); font-family:Georgia, serif; }}
.alinti p {{ font-size:58px; font-weight:700; line-height:1.25; }}
.alinti cite {{ display:block; margin-top:26px; font-size:42px; font-style:normal; opacity:.75; }}
.gorsel {{ width:900px; top:180px; padding:18px; }}
.gorsel img {{ display:block; width:100%; height:600px; object-fit:cover; border-radius:22px; }}
.gorsel p {{ font-size:48px; font-weight:800; text-align:center; padding:18px 10px 6px; }}

.maskot {{ position:absolute; {maskot_yer} border-radius:60px; overflow:hidden; border:6px solid var(--cizgi);
  box-shadow:0 14px 0 var(--cizgi); animation:zipla .5s ease-out var(--d) both; }}
.maskot img {{ width:100%; height:100%; object-fit:cover; animation:nefes 2.6s ease-in-out infinite; }}
.karma .sahne-isik {{ z-index:-1; }}
.karma .sahne {{ z-index:2; }}
.karma .altyazi {{ z-index:3; }}
.karma .maskot {{ right:60px; bottom:160px; width:400px; height:435px; border:0; border-radius:0;
  overflow:visible; box-shadow:none; animation:gir .5s ease-out var(--d) both; }}
.karma .maskot img {{ object-fit:contain; object-position:right bottom; filter:drop-shadow(0 14px 18px #0008);
  animation:none; }}
.karma .altyazi span {{ background:#101722ec; color:#fff; }}
.karma .altyazi em {{ color:#8bf2de; }}

.altyazi {{ bottom:auto; {altyazi_konum}; display:flex; justify-content:center; align-items:flex-start; }}
.altyazi span {{ padding:14px 34px; border-radius:26px; background:var(--kart); font-size:{altyazi_boyut}px;
  max-width:900px; text-align:center; line-height:1.15; overflow-wrap:anywhere;
  font-weight:800; box-shadow:0 6px 18px rgba(0,0,0,.18); }}
.altyazi em {{ color:var(--mavi); }}
</style>
</head>
<body class="{mod}">
<div id="root" data-composition-id="main" data-start="0" data-duration="{sure}" data-width="1080" data-height="1920" data-no-timeline>
{sahneler}
{altyazi}
<audio id="anlatim" src="assets/anlatim.wav" data-start="0" data-duration="{anlatim_suresi}" data-track-index="5"></audio>
{muzik}
</div>
</body>
</html>
"""

if __name__ == "__main__":
    # kendi kendine kontrol: kaçış, altyazı klip sayısı, kart ayrıştırma, senaryoya hizalama
    assert vurgu("<b> *48 saat*") == "&lt;b&gt; <em>48 saat</em>"
    assert altyazi_klipleri([("a", 0, .2), ("b", .2, .4), ("c", .4, .6), ("d", .6, .8)]).count('class="clip') == 4
    assert kart_coz("liste", "Dikkat | bir | iki") == {"tur": "liste", "baslik": "Dikkat", "maddeler": ["bir", "iki"]}
    assert kart_coz("sayi", "8 GB | ekran kartı") == {"tur": "sayi", "ust": "8 GB", "alt": "ekran kartı"}
    h = hizala([("görselleri", 0, .5), ("Effluax,", .5, 1), ("müziği", 1, 1.4), ("İzlediğiniz", 3, 3.5)],
               "görselleri FLUX, müziği")
    assert [w for w, _, _ in h] == ["görselleri", "FLUX,", "müziği"] and h[1][1:] == (.5, 1), h
    # python anlatim.py senaryo.json klasor [--onizleme]
    with open(sys.argv[1], encoding="utf-8") as f:
        senaryo_ = json.load(f)
    if "--onizleme" in sys.argv:
        print("Önizleme hazır:", onizleme(senaryo_, os.path.abspath(sys.argv[2])), flush=True)
    else:
        uret(senaryo_, os.path.abspath(sys.argv[2]))
