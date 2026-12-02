"""Nihai video çıktısı kalitesi: saf Blender vs karma yerleşim ve tek altyazı zaman çizelgesi testleri."""
import os
import re
import tempfile
import unittest

from uretim import anlatim


class TestCiktiKalitesi(unittest.TestCase):
    def test_1_saf_blender_ile_karma_mod_yerlesimi_ayridir(self):
        sahne = {
            "metin": "Aynı ışıkta çektiğin görüntü değişti mi?",
            "poz": "selam",
            "kart": {"tur": "baslik", "yazi": "Aynı nesne, *farklı ışık*"},
            "_klip": "assets/klip_0.webm",
            "_klip_motor": "blender",
        }
        # Saf Blender (mod="video"): ana konu ortada büyük, kart yok
        saf = anlatim.html_yaz([sahne], [(0.0, 3.0)], [("Aynı", 0.0, 0.5)], 3.0, False, {"mod": "video", "tema": "gece"})
        self.assertIn('class="clip maskot-blender-ana"', saf)
        self.assertNotIn('class="clip maskot-blender-video"', saf)
        self.assertNotIn('class="kart baslik"', saf)

        # Karma mod (mod="karma", maskot_konum="sag"): kart var + yardımcı anlatıcı sağ altta
        karma = anlatim.html_yaz([sahne], [(0.0, 3.0)], [("Aynı", 0.0, 0.5)], 3.0, False,
                                 {"mod": "karma", "tema": "gece", "maskot_konum": "sag"})
        self.assertIn('class="clip maskot-blender-video"', karma)
        self.assertNotIn('class="clip maskot-blender-ana"', karma)
        self.assertIn('class="kart baslik"', karma)
        self.assertNotIn('<img src="assets/', karma)

    def test_2_tek_altyazi_zaman_cizelgesi_html_srt_ve_soru_ekini_tutarli_boler(self):
        kelimeler = [
            ("Aynı", 0.0, 0.45),
            ("ışıkta", 0.45, 0.90),
            ("çektiğin", 0.90, 1.35),
            ("görüntü", 1.35, 1.80),
            ("değişti", 1.80, 2.15),
            ("mi?", 2.15, 2.35),
        ]
        gruplar = anlatim.altyazi_grupla(kelimeler, sahne_kelime_sayilari=[6], altyazi_boyut=52)
        # 'değişti mi?' birlikte kalmalı; 'mi?' tek başına yetim kalmamalı
        self.assertTrue(any("değişti mi?" in g["metin"] for g in gruplar), gruplar)
        self.assertFalse(any(g["metin"].strip() == "mi?" for g in gruplar), gruplar)

        # HTML ve SRT birebir aynı metin gruplarını üretmeli
        html_out = anlatim.altyazi_klipleri(gruplar)
        html_metinler = []
        for m in re.findall(r"<span>(.*?)</span>", html_out):
            duz = re.sub(r"<[^>]+>", "", m)
            if not html_metinler or html_metinler[-1] != duz:
                html_metinler.append(duz)

        with tempfile.TemporaryDirectory() as gecici:
            srt_yol = os.path.join(gecici, "altyazi.srt")
            anlatim.altyazi_srt_yaz(gruplar, srt_yol)
            with open(srt_yol, encoding="utf-8") as f:
                srt_icerik = f.read()
            srt_metinler = [blok.splitlines()[2] for blok in srt_icerik.strip().split("\n\n")]

        self.assertEqual(html_metinler, [g["metin"] for g in gruplar])
        self.assertEqual(srt_metinler, [g["metin"] for g in gruplar])

    def test_3_altyazi_sahne_sinirini_asip_iki_sahneyi_karistirmaz(self):
        kelimeler = [
            ("İlk", 0.0, 0.3), ("sahne", 0.3, 0.6),
            ("İkinci", 1.0, 1.3), ("sahne", 1.3, 1.6),
        ]
        gruplar = anlatim.altyazi_grupla(kelimeler, sahne_kelime_sayilari=[2, 2], altyazi_boyut=52)
        self.assertEqual([g["metin"] for g in gruplar], ["İlk sahne", "İkinci sahne"])

    def test_4_youtube_paketi_shorts_ve_bolumler(self):
        import uygulama

        senaryo = {
            "konu": "Aynı ışıkta görüntü neden değişir?",
            "sahneler": [
                {"metin": "Aynı ışıkta çektiğin görüntü değişti mi?", "kart": {"tur": "baslik", "yazi": "Aynı nesne, *farklı ışık*"}},
                {"metin": "Işık rengi değişince karakter bambaşka görünür.", "kart": {"tur": "vurgu", "yazi": "Işık *hikâyeyi* kurar."}},
            ],
        }
        paket = uygulama.youtube_paketi_olustur(senaryo, sure_sn=8.2, parca_sureleri=[2.6, 5.1])
        self.assertTrue(paket["shorts"])
        self.assertIn("#Shorts", paket["baslik"])
        self.assertIn("00:00 Aynı nesne, farklı ışık", paket["aciklama"])
        self.assertIn("00:03 Işık hikâyeyi kurar.", paket["aciklama"])
        self.assertIn("#Shorts", paket["aciklama"])

    def test_5_blender_neon_studyo_ve_videolar_meta(self):
        from fastapi.testclient import TestClient
        import uygulama
        from uretim.ek_motor import BLENDER_SECENEKLERI

        kameralar = [k["ad"] for k in BLENDER_SECENEKLERI["kameralar"]]
        self.assertIn("neon_studyo", kameralar)
        client = TestClient(uygulama.app)
        r = client.get("/api/videolar")
        self.assertEqual(r.status_code, 200)
        videolar = r.json()
        if videolar:
            v = videolar[0]
            for alan in ("mod", "sahne_sayisi", "boyut_mb", "tarih", "youtube"):
                self.assertIn(alan, v)

    def test_6_motor_durumlari_ve_onayli_ilk_kare_korunur(self):
        from fastapi.testclient import TestClient
        import uygulama
        from uretim.ek_motor import gorsel_motor_durumlari, motor_durumlari

        md = motor_durumlari()
        for k in ("wan", "ltx", "framepack", "blender"):
            self.assertIn(k, md)
            for alan in ("dosyalar_indirildi", "ortam_hazir", "cihazda_dogrulandi"):
                self.assertIn(alan, md[k])

        gd = gorsel_motor_durumlari()
        for k in ("flux", "longcat", "yukle"):
            self.assertIn(k, gd)
            for alan in ("dosyalar_indirildi", "ortam_hazir", "cihazda_dogrulandi"):
                self.assertIn(alan, gd[k])

        client = TestClient(uygulama.app)
        bilgi = client.get("/api/bilgi").json()
        self.assertIn("framepack", bilgi["motor_durumlari"])
        self.assertIn("gorsel_motor_durumlari", bilgi)

        # Onaylı ilk kare dosyası verildiğinde hareket motoru değişse bile ilk kare tekrar çizilmez
        with tempfile.TemporaryDirectory() as tmp:
            onayli_png = os.path.join(tmp, "onayli.png")
            with open(onayli_png, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n" + b"0" * 2048)
            varlik = os.path.join(tmp, "assets")
            os.makedirs(varlik, exist_ok=True)
            cagrilan = []

            def sahte_calis(cmd, cwd=None):
                cagrilan.append(" ".join(str(x) for x in cmd))
                # Sahte çıktı MP4 yaz
                for idx, arg in enumerate(cmd):
                    if arg == "--cikti" and idx + 1 < len(cmd):
                        with open(cmd[idx + 1], "wb") as out_f:
                            out_f.write(b"0" * 4096)
                if cmd and str(cmd[0]).lower().endswith("ffmpeg.exe") or (cmd and cmd[0] == "ffmpeg"):
                    with open(cmd[-1], "wb") as out_f:
                        out_f.write(b"0" * 4096)
                return ""

            sahneler = [
                {"metin": "Birinci sahne.", "motor": "ltx", "ilk_kare_motor": "longcat", "ilk_kare_dosya": onayli_png, "hareket": "slow push"},
                {"metin": "İkinci sahne.", "motor": "framepack", "ilk_kare_motor": "longcat", "ilk_kare_dosya": onayli_png, "hareket": "slow push"},
            ]
            anlatim.sahne_kliplerini_hazirla(
                sahneler, [(0.0, 2.0), (2.25, 2.0)], varlik, "Ay",
                calistirici=sahte_calis,
                klip_bilgisi=lambda _: {"video_var": True, "sure_sn": 2.0},
                mod="video", varsayilan_motor="ltx", onbellek={"klip": {}}, klasor=tmp,
            )
            # Ne gorsel.py ne longcat_cli.py çağrılmış olmalı; ltx_cli.py ve framepack_cli.py çağrılmış olmalı
            self.assertFalse(any("gorsel.py" in c or "longcat_cli.py" in c for c in cagrilan))
            self.assertTrue(any("ltx_cli.py" in c for c in cagrilan))
            self.assertTrue(any("framepack_cli.py" in c for c in cagrilan))

    def test_7_gorsel_prompt_denetle_riskleri_yakalar(self):
        from uretim.kurgu import gorsel_prompt_denetle

        self.assertTrue(gorsel_prompt_denetle("", "Slow cinematic zoom in"))
        self.assertTrue(gorsel_prompt_denetle("", "The camera pans backward quickly and zooms rapidly"))
        self.assertTrue(gorsel_prompt_denetle("Thousands of tiny neon pixels and neural network nodes", "Light moves"))
        self.assertTrue(gorsel_prompt_denetle("", "Clouds transition from day to dusk and morph into a cat"))
        self.assertEqual(
            gorsel_prompt_denetle(
                "Macro close-up of cold milk pouring into steaming espresso, vertical 9:16",
                "White milk ribbons swirl smoothly across the dark coffee while the camera glides gently around the rim.",
            ),
            [],
        )

        from uretim.kurgu import _gorsel_talimati
        t_ltx = _gorsel_talimati("ltx", "flux")
        t_fp = _gorsel_talimati("framepack", "longcat")
        self.assertIn("4 adımlı difüzyon", t_ltx)
        self.assertIn("LTX-Video 2B", t_ltx)
        self.assertIn("20 adımlı difüzyon", t_fp)
        self.assertIn("FramePack", t_fp)

    def test_8_donanim_profili_vram_kademeleri_ve_fp8(self):
        from uretim.donanim import donanim_profili_hesapla

        p24 = donanim_profili_hesapla(24.0, 64.0, (8, 9), "RTX 4090")
        self.assertEqual(p24["seviye"], "yuksek")
        self.assertFalse(p24["ltx"]["pipe_offload"])
        self.assertTrue(p24["framepack"]["high_vram"])
        self.assertEqual(p24["flux"]["offload"], "yok")

        p12 = donanim_profili_hesapla(12.0, 32.0, (8, 9), "RTX 4070")
        self.assertEqual(p12["seviye"], "orta")
        self.assertEqual(p12["longcat"]["transformer_mod"], "gpu_fp8")

        p8 = donanim_profili_hesapla(8.0, 16.0, (8, 9), "RTX 4060 Laptop")
        self.assertEqual(p8["seviye"], "standart_8gb")
        self.assertTrue(p8["framepack"]["fp8"])
        self.assertFalse(p8["ltx"]["use_stream"])
        self.assertFalse(p8["longcat"]["use_stream"])

        p4 = donanim_profili_hesapla(4.0, 16.0, (8, 6), "RTX 3050")
        self.assertEqual(p4["seviye"], "dusuk")
        self.assertEqual(p4["ltx"]["t5_mod"], "cpu")
        self.assertEqual(p4["flux"]["offload"], "sequential")


if __name__ == "__main__":
    unittest.main()
