"""Seslendirme + görseller/klipler + fon müziği + altyazı -> dikey Reels videosu (1080x1920).

Kullanım:
    python uretim/montaj.py cikti.mp4 anlatim.wav muzik.wav sahne1.mp4 sahne2.png ...
    python uretim/montaj.py --cikti cikti.mp4 --anlatim anlatim.wav [--muzik muzik.wav] --sahneler s1.png s2.png

Her sahne anlatımın eşit bir dilimini kaplar. Görsellere yavaş yakınlaşma, kliplere döngü uygulanır.
Altyazı faster-whisper ile anlatımdan çıkarılır (2-3 kelimelik parçalar, Reels tarzı).
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
from uretim.ortak import ffmpeg_yolu, sonuc_yaz, torch_cuda_dll_ekle  # noqa: E402

G, Y, FPS = 1080, 1920, 30
GORSEL_UZANTILARI = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
WHISPER_MODEL = "deepdml/faster-whisper-large-v3-turbo-ct2"


def zaman(s):
    """Saniyeyi ASS zaman biçimine (H:MM:SS.cc) çevir."""
    s = max(0.0, float(s))
    saat = int(s // 3600)
    dakika = int((s % 3600) // 60)
    saniye = s % 60.0
    return f"{saat}:{dakika:02d}:{saniye:05.2f}"


def _tr_buyuk(metin):
    """Türkçe kurallarına göre büyük harfe çevir (i->İ, ı->I)."""
    return metin.replace("i", "İ").replace("ı", "I").upper()


def _ass_kacis(metin):
    """ASS biçimlendirme etiketlerini bozacak karakterleri temizle."""
    return metin.replace("\\", " ").replace("{", "(").replace("}", ")").replace("\n", " ")


def _ses_16k_coz(ses_yolu):
    """FFmpeg ile sesi 16 kHz mono float32 diziye çevir (PyAV uyumsuzluğunu atlar)."""
    ff = ffmpeg_yolu()
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-i", ses_yolu,
           "-vn", "-ar", "16000", "-ac", "1", "-f", "f32le", "pipe:1"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def ass_yaz(kelimeler, yol, parca=3, gen=G, yuk=Y):
    """[(metin, baslangic, bitis), ...] listesinden Reels tarzı ASS altyazı dosyası yazar."""
    parca = max(1, int(parca))
    satirlar = []
    for i in range(0, len(kelimeler), parca):
        grup = kelimeler[i:i + parca]
        metin = _ass_kacis(_tr_buyuk(" ".join(k[0].strip() for k in grup if k[0].strip())))
        if not metin:
            continue
        bas = grup[0][1]
        bit = max(grup[-1][2], bas + 0.15)
        satirlar.append(f"Dialogue: 0,{zaman(bas)},{zaman(bit)},A,,0,0,0,,{metin}")

    icerik = (
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {gen}\nPlayResY: {yuk}\nWrapStyle: 0\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
        "Style: A,Arial,68,&H00FFFFFF,&H00000000,&H80000000,1,1,6,2,2,70,70,520\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        + "\n".join(satirlar) + "\n"
    )
    with open(yol, "w", encoding="utf-8") as f:
        f.write(icerik)
    return " ".join(k[0].strip() for k in kelimeler if k[0].strip())


def altyazi(ses, yol, parca=3, dil="tr"):
    """faster-whisper ile kelime zamanlarını çıkarıp ASS dosyasına yazar."""
    return ass_yaz(kelime_zamanlari(ses, dil), yol, parca=parca)


def kelime_zamanlari(ses, dil="tr"):
    """faster-whisper ile [(kelime, başlangıç, bitiş), ...] döndürür."""
    torch_cuda_dll_ekle()
    from faster_whisper import WhisperModel

    def _yukle(device, compute_type):
        try:
            return WhisperModel(WHISPER_MODEL, device=device, compute_type=compute_type, local_files_only=True)
        except Exception:
            return WhisperModel(WHISPER_MODEL, device=device, compute_type=compute_type)

    try:
        model = _yukle("cuda", "float16")
    except Exception as err:
        print(f"Whisper CUDA başarısız ({err}), CPU int8 deneniyor...", flush=True)
        model = _yukle("cpu", "int8")

    ses_dizisi = _ses_16k_coz(ses)
    segmentler, _ = model.transcribe(ses_dizisi, language=dil, word_timestamps=True, vad_filter=True)  # sessizlikte uydurma cümleyi önler
    kelimeler = [
        (k.word.strip(), float(k.start), float(k.end))
        for s in segmentler
        for k in (s.words or [])
        if k.word and k.word.strip()
    ]
    return kelimeler


def _gorsel_mi(yol):
    return yol.lower().endswith(GORSEL_UZANTILARI)


def sahne_filtresi(i, yol, sure, fps=FPS):
    """Görsele oran koruyarak Ken Burns zoom, klibe kırpma ve döngü süresi uygular."""
    olcek = f"scale={G}:{Y}:force_original_aspect_ratio=increase,crop={G}:{Y}"
    if _gorsel_mi(yol):
        kare = max(1, int(round(sure * fps)))
        zoom_olcek = f"scale={G * 2}:{Y * 2}:force_original_aspect_ratio=increase,crop={G * 2}:{Y * 2}"
        return (
            f"[{i}:v]{zoom_olcek},zoompan=z='min(zoom+0.0008,1.15)':d={kare}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={G}x{Y}:fps={fps},setsar=1[v{i}]"
        )
    return f"[{i}:v]{olcek},fps={fps},trim=duration={sure:.3f},setpts=PTS-STARTPTS,setsar=1[v{i}]"


def _ffmpeg_calistir(cmd, cwd=None):
    proc = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg hata verdi (kod {proc.returncode}):\n{proc.stderr.strip()}")


def _pingpong_hazirla(ff, klip_yolu, hedef_yolu):
    """Kısa video klibini ileri+geri birleştirerek kesintisiz döngü klibi üretir."""
    cmd = [
        ff, "-y", "-hide_banner", "-loglevel", "error", "-i", klip_yolu,
        "-filter_complex", "[0:v]split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1:a=0[v]",
        "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16",
        "-pix_fmt", "yuv420p", hedef_yolu,
    ]
    _ffmpeg_calistir(cmd)
    return hedef_yolu


def montaj(cikti, anlatim, muzik, sahneler, muzik_ses=0.12, altyazi_acik=True, parca=3,
           fps=FPS, loudnorm=True, nvenc=False, ass_cikti=None, metin_cikti=None,
           altyazi_fn=None, gecis=0.45):
    """Anlatım, sahneler, isteğe bağlı müzik ve altyazıyı 1080x1920 MP4 olarak birleştirir."""
    if not sahneler:
        raise ValueError("En az bir sahne (görsel veya video) gerekli.")
    if not os.path.isfile(anlatim):
        raise FileNotFoundError(f"Anlatım dosyası bulunamadı: {anlatim}")
    for s in sahneler:
        if not os.path.isfile(s):
            raise FileNotFoundError(f"Sahne dosyası bulunamadı: {s}")
    if muzik and not os.path.isfile(muzik):
        raise FileNotFoundError(f"Müzik dosyası bulunamadı: {muzik}")

    t0 = time.time()
    ff = ffmpeg_yolu()
    cikti_abs = os.path.abspath(cikti)
    anlatim_abs = os.path.abspath(anlatim)
    muzik_abs = os.path.abspath(muzik) if muzik else None
    sahneler_abs = [os.path.abspath(s) for s in sahneler]

    ust = os.path.dirname(cikti_abs)
    if ust:
        os.makedirs(ust, exist_ok=True)

    n = len(sahneler_abs)
    sure = sf.info(anlatim_abs).duration + 0.6
    gecis_sn = float(gecis) if (n > 1 and (sure / n) > 2.2 and float(gecis) > 0) else 0.0
    # xfade geçişlerinde toplam süre korunması için her sahne biraz daha uzun üretilir
    dilim = (sure + gecis_sn * (n - 1)) / n if gecis_sn > 0 else (sure / n)

    with tempfile.TemporaryDirectory(prefix="montaj_") as gecici:
        ass_ad = "altyazi.ass"
        ass_yol = os.path.join(gecici, ass_ad)
        yazi = ""
        if altyazi_acik:
            uretici = altyazi_fn or altyazi
            yazi = uretici(anlatim_abs, ass_yol, parca=parca)
            if ass_cikti and os.path.isfile(ass_yol):
                os.makedirs(os.path.dirname(os.path.abspath(ass_cikti)), exist_ok=True)
                shutil.copy2(ass_yol, ass_cikti)
            if metin_cikti:
                os.makedirs(os.path.dirname(os.path.abspath(metin_cikti)), exist_ok=True)
                with open(metin_cikti, "w", encoding="utf-8") as f:
                    f.write(yazi)

        girdiler = []
        etkin_sahneler = []
        for idx, s in enumerate(sahneler_abs):
            if _gorsel_mi(s):
                girdiler += ["-i", s]
                etkin_sahneler.append(s)
            else:
                pp_yol = _pingpong_hazirla(ff, s, os.path.join(gecici, f"pp_{idx}.mp4"))
                girdiler += ["-stream_loop", "-1", "-t", f"{dilim:.3f}", "-i", pp_yol]
                etkin_sahneler.append(pp_yol)

        girdiler += ["-i", anlatim_abs]
        if muzik_abs:
            girdiler += ["-stream_loop", "-1", "-i", muzik_abs]

        video_zincir = [sahne_filtresi(i, s, dilim, fps=fps) for i, s in enumerate(etkin_sahneler)]
        altyazi_ek = f",ass={ass_ad}" if (altyazi_acik and os.path.isfile(ass_yol)) else ""

        if gecis_sn > 0:
            onceki = "[v0]"
            for i in range(1, n):
                ofset = max(0.1, i * (dilim - gecis_sn))
                hedef = f"[xf{i}]" if i < n - 1 else "[vraw]"
                video_zincir.append(
                    f"{onceki}[v{i}]xfade=transition=fade:duration={gecis_sn:.2f}:offset={ofset:.3f}{hedef}"
                )
                onceki = hedef
            video_zincir.append(f"[vraw]vignette=PI/7{altyazi_ek}[v]")
        else:
            concat_girdi = "".join(f"[v{i}]" for i in range(n))
            video_zincir.append(f"{concat_girdi}concat=n={n}:v=1:a=0{altyazi_ek}[v]")

        ses_filtre = "loudnorm=I=-14:TP=-1.5:LRA=11," if loudnorm else ""
        if muzik_abs:
            fade_sure = min(1.5, max(0.2, sure * 0.2))
            fade_bas = max(0.0, sure - fade_sure)
            video_zincir.append(
                f"[{n + 1}:a]volume={float(muzik_ses):.3f},afade=t=in:st=0:d=0.4,"
                f"afade=t=out:st={fade_bas:.2f}:d={fade_sure:.2f}[m]"
            )
            video_zincir.append(
                f"[{n}:a]{ses_filtre}apad[a0];[a0][m]amix=inputs=2:duration=shortest:normalize=0[a]"
            )
        else:
            video_zincir.append(f"[{n}:a]{ses_filtre}apad[a]")

        filtre = ";".join(video_zincir)

        def _kodla(kodek_bayraklari):
            cmd = [
                ff, "-y", "-hide_banner", "-loglevel", "error",
                *girdiler,
                "-filter_complex", filtre,
                "-map", "[v]", "-map", "[a]",
                "-t", f"{sure:.3f}",
                *kodek_bayraklari,
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart",
                cikti_abs,
            ]
            _ffmpeg_calistir(cmd, cwd=gecici)

        if nvenc:
            try:
                _kodla(["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19"])
                kullanilan_kodek = "h264_nvenc"
            except RuntimeError as err:
                print(f"NVENC başarısız ({err}), libx264 kullanılıyor...", flush=True)
                _kodla(["-c:v", "libx264", "-preset", "medium", "-crf", "20"])
                kullanilan_kodek = "libx264"
        else:
            _kodla(["-c:v", "libx264", "-preset", "medium", "-crf", "20"])
            kullanilan_kodek = "libx264"

    uretim_sn = round(time.time() - t0, 1)
    sonuc = {
        "dosya": cikti_abs,
        "sure_sn": round(sure, 2),
        "sahne_sayisi": n,
        "altyazi_metni": yazi,
        "kodek": kullanilan_kodek,
        "uretim_sn": uretim_sn,
    }
    print(f"Video hazır: {cikti_abs} ({sure:.1f} sn, {n} sahne, {kullanilan_kodek}, {uretim_sn} sn)", flush=True)
    return sonuc


def _argumanlari_oku(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and not argv[0].startswith("-"):
        muzik = None if argv[2].lower() in ("none", "yok", "-") else argv[2]
        return argparse.Namespace(
            cikti=argv[0], anlatim=argv[1], muzik=muzik, sahneler=argv[3:],
            muzik_ses=0.12, altyazi_yok=False, kelime=3, fps=FPS,
            loudnorm_yok=False, nvenc=False, ass_cikti=None, metin_cikti=None,
        )
    p = argparse.ArgumentParser(description="Dikey Reels video montaj aracı")
    p.add_argument("--cikti", required=True)
    p.add_argument("--anlatim", required=True)
    p.add_argument("--muzik", default=None)
    p.add_argument("--sahneler", nargs="+", required=True)
    p.add_argument("--muzik-ses", type=float, default=0.12)
    p.add_argument("--altyazi-yok", action="store_true")
    p.add_argument("--kelime", type=int, default=3)
    p.add_argument("--fps", type=int, default=FPS)
    p.add_argument("--loudnorm-yok", action="store_true")
    p.add_argument("--nvenc", action="store_true")
    p.add_argument("--ass-cikti", default=None)
    p.add_argument("--metin-cikti", default=None)
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _argumanlari_oku()
    bilgi = montaj(
        cikti=args.cikti,
        anlatim=args.anlatim,
        muzik=args.muzik,
        sahneler=args.sahneler,
        muzik_ses=args.muzik_ses,
        altyazi_acik=not args.altyazi_yok,
        parca=args.kelime,
        fps=args.fps,
        loudnorm=not args.loudnorm_yok,
        nvenc=args.nvenc,
        ass_cikti=args.ass_cikti,
        metin_cikti=args.metin_cikti,
    )
    sonuc_yaz(bilgi)
