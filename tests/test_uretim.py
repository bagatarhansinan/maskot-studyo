"""Üretim hattı (ortak, ses, gorsel, video, muzik, montaj, qa, hat, panel) testleri.

Hızlı birim + sentetik FFmpeg entegrasyon testleri içerir (GPU modeli yüklemez).
"""
import json
import os
import sys
import tempfile
import threading
import unittest

import numpy as np
from PIL import Image
import soundfile as sf

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KOK not in sys.path:
    sys.path.insert(0, KOK)

from uretim import anlatim, gorsel, hat, montaj, muzik, ortak, qa, ses, video  # noqa: E402


def _sentetik_wav_yaz(yol, sure_sn=2.0, sr=24000, sessiz=False):
    n = int(sure_sn * sr)
    t = np.linspace(0, sure_sn, n, endpoint=False, dtype=np.float32)
    if sessiz:
        wav = np.zeros(n, dtype=np.float32)
    else:
        # Yarısı konuşma benzeri sinyal, yarısı düşük gürültülü duraklama -> temizlik_db yüksek
        sinyal = 0.25 * np.sin(2 * np.pi * 220 * t) + 0.1 * np.sin(2 * np.pi * 440 * t)
        zarf = np.where((t % 0.6) < 0.4, 1.0, 0.001).astype(np.float32)
        wav = (sinyal * zarf).astype(np.float32)
    os.makedirs(os.path.dirname(os.path.abspath(yol)), exist_ok=True)
    sf.write(yol, wav, sr)
    return yol


def _sentetik_png_yaz(yol, gen=768, yuk=1344, renk=(40, 120, 200)):
    os.makedirs(os.path.dirname(os.path.abspath(yol)), exist_ok=True)
    Image.new("RGB", (gen, yuk), renk).save(yol)
    return yol


class TestOrtak(unittest.TestCase):
    def test_slugify_turkce(self):
        self.assertEqual(ortak.slugify("Arıların Demokrasisi! (ÇĞÖŞÜ)"), "arilarin_demokrasisi_cgosu")
        self.assertEqual(ortak.slugify("   "), "proje")
        self.assertLessEqual(len(ortak.slugify("a" * 80, max_len=20)), 20)

    def test_temizlik_db(self):
        sr = 24000
        temiz = np.r_[np.full(sr, 0.3, dtype=np.float32), np.full(sr, 0.0003, dtype=np.float32)]
        self.assertGreater(ortak.temizlik_db(temiz, sr), 55.0)
        gurultulu = np.full(sr * 2, 0.1, dtype=np.float32)
        self.assertLess(ortak.temizlik_db(gurultulu, sr), 5.0)
        self.assertEqual(ortak.temizlik_db(np.zeros(10, dtype=np.float32), sr), 0.0)

    def test_sonuc_oku(self):
        metin = "satir 1\nSONUC_JSON:{\"dosya\": \"a.wav\", \"sure_sn\": 3.2}\nbitis"
        self.assertEqual(ortak.sonuc_oku(metin), {"dosya": "a.wav", "sure_sn": 3.2})
        self.assertIsNone(ortak.sonuc_oku("bos"))

    def test_ffmpeg_yolu_bulunur(self):
        yol = ortak.ffmpeg_yolu()
        self.assertTrue(os.path.isfile(yol))

    def test_sesler_ve_parcalar(self):
        sesler = ortak.sesleri_oku()
        self.assertGreaterEqual(len(sesler), 10)
        parcalar = ortak.parca_durumlari()
        adlar = {p["ad"] for p in parcalar}
        self.assertIn("VoxCPM2", adlar)
        self.assertIn("FFmpeg", adlar)


class TestModullerCLI(unittest.TestCase):
    def test_gorsel_arguman_ve_yuvarlama(self):
        self.assertEqual(gorsel._yuvarla_16(775), 768)
        self.assertEqual(gorsel._yuvarla_16(10), 64)
        a1 = gorsel._argumanlari_oku(["test prompt", "out.png", "512", "768"])
        self.assertEqual((a1.istem, a1.cikti, a1.genislik, a1.yukseklik), ("test prompt", "out.png", 512, 768))
        a2 = gorsel._argumanlari_oku(["--istem", "abc", "--cikti", "x.png", "--adim", "6"])
        self.assertEqual((a2.istem, a2.adim), ("abc", 6))

    def test_video_kare_ve_arguman(self):
        for k in (5, 17, 33, 49, 81):
            self.assertTrue(video.kare_gecerli_mi(k))
        for k in (0, 4, 16, 48, 50):
            self.assertFalse(video.kare_gecerli_mi(k))
        a1 = video._argumanlari_oku(["a.png", "move", "a.mp4", "33"])
        self.assertEqual((a1.resim, a1.kare, a1.kodla), ("a.png", 33, False))
        a2 = video._argumanlari_oku(["--kodla", "move", "tmp.pt"])
        self.assertTrue(a2.kodla)

    def test_muzik_arguman(self):
        a1 = muzik._argumanlari_oku(["ambient piano", "18", "m.wav"])
        self.assertEqual((a1.tarif, a1.sure, a1.cikti), ("ambient piano", 18.0, "m.wav"))
        a2 = muzik._argumanlari_oku(["--tarif", "lofi", "--sure", "15", "--cikti", "x.wav"])
        self.assertEqual(a2.sure, 15.0)

    def test_ses_arguman(self):
        a = ses._argumanlari_oku(["--metin", "Merhaba", "--cikti", "a.wav", "--deneme", "2"])
        self.assertEqual((a.metin, a.cikti, a.deneme), ("Merhaba", "a.wav", 2))


class TestMontajVeQA(unittest.TestCase):
    def test_maskot_karti_ve_srt(self):
        uzun = anlatim.kart_html({"tur": "baslik", "yazi": "Uzun başlık " * 12}, 0)
        self.assertIn("--baslik-boyutu:46px", uzun)
        ilerleme = anlatim.kart_html({"tur": "ilerleme", "yuzde": "henüz ölçülmedi"}, 0)
        self.assertIn("--y:0.0%", ilerleme)
        self.assertIn("--y:65.0%", anlatim.kart_html({"tur": "ilerleme", "yuzde": "yüzde altmis beş"}, 0))
        komut = anlatim.kart_html({"tur": "komut", "yazi": "Fikrinizi *yorumlara* yazın"}, 0)
        self.assertIn("<em>yorumlara</em>", komut)
        self.assertNotIn("*yorumlara*", komut)
        self.assertIn("--komut-boyutu:", komut)
        self.assertIn('class="kart baslik"', anlatim.kart_html(
            {"tur": "komut", "yazi": "Bu uzun komut kartı başlık biçiminde satırlara bölünür."}, 0))
        with tempfile.TemporaryDirectory() as klasor:
            yol = os.path.join(klasor, "altyazi.srt")
            anlatim.altyazi_srt_yaz([("İlk", 0.25, 0.5), ("sahne", 0.5, 1.2)], yol)
            with open(yol, encoding="utf-8") as f:
                self.assertEqual(f.read(), "1\n00:00:00,250 --> 00:00:01,200\nİlk sahne\n\n")

    def test_maskot_altyazisi_turkce_metni_ve_zamanlamayi_korur(self):
        ham = [("Isik", 0.0, .4), ("gucu", .55, 1.15), ("olculdu", 1.3, 2.0)]
        self.assertEqual(anlatim.hizala(ham, "Işık gücü ölçüldü."),
                         [("Işık", 0.0, .4), ("gücü", .55, 1.15), ("ölçüldü.", 1.3, 2.0)])

    def test_zaman_ve_ass_yaz(self):
        self.assertEqual(montaj.zaman(0), "0:00:00.00")
        self.assertEqual(montaj.zaman(65.4), "0:01:05.40")
        with tempfile.TemporaryDirectory() as d:
            ass = os.path.join(d, "test.ass")
            metin = montaj.ass_yaz([("Binlerce", 0.0, 0.5), ("arı{test}", 0.5, 1.0), ("uçuyor", 1.0, 1.5)], ass, parca=2)
            self.assertEqual(metin, "Binlerce arı{test} uçuyor")
            with open(ass, encoding="utf-8") as f:
                icerik = f.read()
            self.assertIn("BİNLERCE ARI(TEST)", icerik)
            self.assertNotIn("{test}", icerik)

    def test_sentetik_montaj_ve_qa_gecer(self):
        with tempfile.TemporaryDirectory() as d:
            anlatim = _sentetik_wav_yaz(os.path.join(d, "anlatim.wav"), sure_sn=2.0)
            muzik_w = _sentetik_wav_yaz(os.path.join(d, "muzik.wav"), sure_sn=2.0)
            s1 = _sentetik_png_yaz(os.path.join(d, "s1.png"), renk=(30, 80, 150))
            s2 = _sentetik_png_yaz(os.path.join(d, "s2.png"), renk=(180, 100, 40))
            cikti = os.path.join(d, "out.mp4")
            ass_out = os.path.join(d, "out.ass")
            txt_out = os.path.join(d, "out.txt")

            def sahte_altyazi(ses_yolu, yol, parca=3):
                return montaj.ass_yaz([("Binlerce", 0.1, 0.6), ("arı", 0.6, 1.1), ("uçuyor", 1.1, 1.8)],
                                      yol, parca=parca)

            sonuc = montaj.montaj(
                cikti=cikti, anlatim=anlatim, muzik=muzik_w, sahneler=[s1, s2],
                altyazi_acik=True, parca=2, fps=24, nvenc=False,
                ass_cikti=ass_out, metin_cikti=txt_out, altyazi_fn=sahte_altyazi,
            )
            self.assertTrue(os.path.isfile(cikti))
            self.assertTrue(os.path.isfile(ass_out))
            self.assertEqual(sonuc["sahne_sayisi"], 2)

            rapor = qa.kalite_kontrol(cikti, anlatim, kaynak_metin="Binlerce arı uçuyor.",
                                      transkript=sonuc["altyazi_metni"])
            self.assertTrue(rapor["gecti"], rapor)
            self.assertEqual(rapor["metrikler"]["video"]["genislik"], 1080)
            self.assertEqual(rapor["metrikler"]["video"]["yukseklik"], 1920)
            self.assertIn("✅", qa.rapor_markdown(rapor))

            # Müziksiz ve altyazısız mod da çalışmalı
            cikti2 = os.path.join(d, "out_sessiz_muzik.mp4")
            montaj.montaj(cikti=cikti2, anlatim=anlatim, muzik=None, sahneler=[s1],
                          altyazi_acik=False, fps=24, nvenc=False)
            self.assertTrue(os.path.isfile(cikti2))

    def test_qa_hatali_durumlar(self):
        ort = qa.metin_ortusme("İstanbul'da ışıklar yandı", "istanbulda ışıklar")
        self.assertAlmostEqual(ort["oran"], 2 / 3, places=2)
        self.assertIn("yandı", ort["eksik"])
        # Whisper rakam yazınca yazıyla gelen sayı eksik sayılmaz, ama 'binlerce' yine aranır
        self.assertEqual(qa.metin_ortusme("iki bin yirmi dörtte altı sorudan", "2024'te 6 sorudan")["oran"], 1.0)
        self.assertIn("binlerce", qa.metin_ortusme("binlerce arı 2 km", "bişlerze arı 2 km")["eksik"])
        with tempfile.TemporaryDirectory() as d:
            sessiz = _sentetik_wav_yaz(os.path.join(d, "sessiz.wav"), sure_sn=1.5, sessiz=True)
            s1 = _sentetik_png_yaz(os.path.join(d, "s1.png"))
            cikti = os.path.join(d, "v.mp4")
            montaj.montaj(cikti=cikti, anlatim=sessiz, muzik=None, sahneler=[s1],
                          altyazi_acik=False, loudnorm=False, fps=24)
            rapor = qa.kalite_kontrol(cikti, sessiz, kaynak_metin="uzun bir türkçe cümle", transkript="bambaşka")
            self.assertFalse(rapor["gecti"])
            self.assertGreaterEqual(len(rapor["hatalar"]), 2)


class TestHatVePanel(unittest.TestCase):
    def test_ayar_dogrulama(self):
        self.assertEqual(hat.sahneleri_ayristir(" # yorum\n\nsahne 1\n  sahne 2 "), ["sahne 1", "sahne 2"])
        bos = hat.ProjeAyari()
        self.assertGreaterEqual(len(hat.ayari_dogrula(bos)), 2)
        kotu_kare = hat.ProjeAyari(metin="a", sahne_istemleri=["x"], hareket_modu="acilis",
                                   hareket_kare=50, muzik_acik=False)
        self.assertTrue(any("4k+1" in h for h in hat.ayari_dogrula(kotu_kare)))

    def test_hat_uctan_uca_ve_devam_et(self):
        with tempfile.TemporaryDirectory() as d:
            proje_dir = os.path.join(d, "demo_proje")
            cagrilanlar = []

            def sahte_calistirici(cmd):
                betik = os.path.basename(cmd[1])
                cagrilanlar.append(betik)
                if betik == "ses.py":
                    cikti = cmd[cmd.index("--cikti") + 1]
                    _sentetik_wav_yaz(cikti, sure_sn=2.0)
                    return 'SONUC_JSON:{"dosya":"' + cikti.replace("\\", "\\\\") + '","sure_sn":2.0,"temizlik_db":55}'
                if betik == "gorsel.py":
                    cikti = cmd[cmd.index("--cikti") + 1]
                    _sentetik_png_yaz(cikti)
                    return 'SONUC_JSON:{"dosya":"' + cikti.replace("\\", "\\\\") + '","genislik":768,"yukseklik":1344}'
                if betik == "video.py":
                    resim = cmd[cmd.index("--resim") + 1]
                    cikti = cmd[cmd.index("--cikti") + 1]
                    # 1 saniyelik gerçek mp4 klibi sentetik üret
                    ses_tmp = _sentetik_wav_yaz(os.path.join(d, "tmp_clip.wav"), sure_sn=1.0)
                    montaj.montaj(cikti=cikti, anlatim=ses_tmp, muzik=None, sahneler=[resim],
                                  altyazi_acik=False, loudnorm=False, fps=24)
                    return 'SONUC_JSON:{"dosya":"' + cikti.replace("\\", "\\\\") + '","kare":17}'
                if betik == "muzik.py":
                    cikti = cmd[cmd.index("--cikti") + 1]
                    _sentetik_wav_yaz(cikti, sure_sn=3.0)
                    return 'SONUC_JSON:{"dosya":"' + cikti.replace("\\", "\\\\") + '","sure_sn":3.0}'
                if betik == "montaj.py":
                    cikti = cmd[cmd.index("--cikti") + 1]
                    anlatim = cmd[cmd.index("--anlatim") + 1]
                    muzik_p = cmd[cmd.index("--muzik") + 1] if "--muzik" in cmd else None
                    s_idx = cmd.index("--sahneler") + 1
                    sahneler = []
                    while s_idx < len(cmd) and not cmd[s_idx].startswith("--"):
                        sahneler.append(cmd[s_idx])
                        s_idx += 1
                    ass_p = cmd[cmd.index("--ass-cikti") + 1] if "--ass-cikti" in cmd else None
                    txt_p = cmd[cmd.index("--metin-cikti") + 1] if "--metin-cikti" in cmd else None
                    res = montaj.montaj(
                        cikti=cikti, anlatim=anlatim, muzik=muzik_p, sahneler=sahneler,
                        altyazi_acik=True, fps=24, ass_cikti=ass_p, metin_cikti=txt_p,
                        altyazi_fn=lambda _s, y, parca=3: montaj.ass_yaz(
                            [("Test", 0.1, 0.7), ("metni", 0.7, 1.5)], y, parca=parca),
                    )
                    return "SONUC_JSON:" + json.dumps(res, ensure_ascii=False)
                raise AssertionError(f"Beklenmeyen betik: {cmd}")

            ayar = hat.ProjeAyari(
                proje_adi="Demo Test",
                metin="Test metni",
                sahne_istemleri=["scene 1", "scene 2"],
                hareket_modu="acilis",
                hareket_kare=17,
                muzik_acik=True,
                muzik_tarifi="soft piano",
                altyazi_acik=True,
                cikti_klasor=proje_dir,
            )
            m = hat.uretim_calistir(ayar, calistirici=sahte_calistirici)
            self.assertEqual(m["durum"], "tamam")
            self.assertTrue(m["qa"]["gecti"])
            self.assertEqual(cagrilanlar, ["ses.py", "gorsel.py", "gorsel.py", "video.py", "muzik.py", "montaj.py"])
            self.assertTrue(os.path.isfile(os.path.join(proje_dir, "kapak.png")))
            self.assertTrue(os.path.isfile(os.path.join(proje_dir, "qa.json")))
            self.assertEqual(len(hat.projeleri_listele(d)), 1)

            # devam_et=True tüm ara aşamaları atlayıp yalnız montajı yeniden çalıştırmalı
            cagrilanlar.clear()
            ayar.devam_et = True
            m2 = hat.uretim_calistir(ayar, calistirici=sahte_calistirici)
            self.assertEqual(m2["durum"], "tamam")
            self.assertEqual(cagrilanlar, ["montaj.py"])

    def test_hat_iptal(self):
        with tempfile.TemporaryDirectory() as d:
            iptal = threading.Event()
            iptal.set()
            ayar = hat.ProjeAyari(
                proje_adi="Iptal", metin="a", sahne_istemleri=["x"], muzik_acik=False,
                cikti_klasor=os.path.join(d, "iptal_proje"),
            )
            with self.assertRaises(hat.IptalEdildi):
                hat.uretim_calistir(ayar, iptal=iptal, calistirici=lambda _c: "")
            with open(os.path.join(d, "iptal_proje", "proje.json"), encoding="utf-8") as f:
                kayit = json.load(f)
            self.assertEqual(kayit["durum"], "iptal")

    def test_panel_yukleme_ve_ornekler(self):
        import panel
        self.assertIn("VoxCPM2", panel.durum_metni())
        ad, metin, sahneler, hareket, muzik_t = panel.ornek_doldur("Arıların Demokrasisi")
        self.assertEqual(ad, "arilarin_demokrasisi")
        self.assertGreaterEqual(len(hat.sahneleri_ayristir(sahneler)), 3)
        self.assertTrue(metin and hareket and muzik_t)
        blok = panel.panel_olustur()
        self.assertIsNotNone(blok)


if __name__ == "__main__":
    unittest.main()
