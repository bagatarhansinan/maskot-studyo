"""4 adım iyileştirmelerinin regresyon testleri."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama
from uretim import anlatim, ek_motor, kurgu


class TestIyilestirmeler(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(uygulama.app)
        self.ses = next(iter(uygulama.P.SESLER))

    def test_1_blender_gereksinimi_flux_ve_wan_istemez(self):
        sahte_durum = {
            "wan": {"kurulu": True, "ilk_indirme_gerekli": True, "uretime_hazir": False, "eksikler": ["FLUX.2 klein 4B", "Wan 2.2 TI2V-5B"]},
            "ltx": {"kurulu": False, "ilk_indirme_gerekli": False, "uretime_hazir": False, "eksikler": ["LTX-Video ortamı"]},
            "blender": {"kurulu": True, "ilk_indirme_gerekli": False, "uretime_hazir": True, "eksikler": []},
            "temel": {"flux": {"uretime_hazir": False}},
        }
        senaryo = uygulama.senaryo_dogrula({
            "mod": "video",
            "varsayilan_motor": "blender",
            "sahneler": [{"metin": "Birinci sahne.", "motor": "blender"}, {"metin": "İkinci sahne.", "motor": "blender"}],
        })
        kontrol = ek_motor.gereksinim_kontrol(senaryo, sahte_durum)
        self.assertEqual(kontrol["engeller"], [])
        self.assertEqual(kontrol["kullanilan_motorlar"], ["blender"])

    def test_2_video_modunda_maskot_zorunlu_degil_ve_karma_plan_dogru(self):
        with tempfile.TemporaryDirectory() as gecici:
            mp4 = Path(gecici, "ornek.mp4")
            mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64)
            with patch.object(uygulama, "YUKLENEN", gecici):
                r = self.client.post("/api/plan", json={
                    "mod": "video",
                    "varsayilan_motor": "blender",
                    "ses": self.ses,
                    "muzik": {"tur": "yok"},
                    "muzik_seviye": 0,
                    "sahneler": [
                        {"metin": "Blender sahnesi.", "motor": "blender"},
                        {"metin": "Hazır klip sahnesi.", "klip": str(mp4), "motor": "wan"},
                        {"metin": "LTX sahnesi.", "motor": "ltx", "ilk_kare": "Astronaut boot on grey dust", "hareket": "Dust arcs up"},
                    ],
                })
        self.assertEqual(r.status_code, 200, r.text)
        plan = r.json()
        self.assertEqual([s["kaynak"] for s in plan["sahneler"]], ["motor", "mp4", "motor"])
        self.assertEqual([s["motor"] for s in plan["sahneler"]], ["blender", None, "ltx"])
        self.assertEqual(plan["muzik_seviye"], 0.0)
        self.assertIn("seviye 0", plan["muzik_ozet"])

    def test_3_turkce_denetim_ozel_adlari_korur_ve_ornek_cumleyi_duzeltir(self):
        d = kurgu.turkce_denetle("Ayni isikta cektigin goruntu degisti mi")
        self.assertEqual(d["onerilen"], "Aynı ışıkta çektiğin görüntü değişti mi?")
        self.assertTrue(len(d["degisiklikler"]) >= 4)
        # Özel adlar bozulmamalı
        ozel = kurgu.turkce_denetle("iPhone ve Instagram ile FLUX kullandim")
        self.assertIn("iPhone", ozel["onerilen"])
        self.assertIn("Instagram", ozel["onerilen"])
        self.assertIn("FLUX", ozel["onerilen"])

    def test_4_muzik_seviye_sifir_korunur_ve_html_muzik_eklemez(self):
        s = uygulama.tam_senaryo({
            "mod": "maskot",
            "maskot": "maskot",
            "ses": self.ses,
            "muzik": {"tur": "hazir", "ad": "Sakin piyano"},
            "muzik_seviye": 0,
            "sahneler": [{"metin": "Test.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "Test"}}],
        })
        self.assertEqual(s["muzik_seviye"], 0.0)
        html_out = anlatim.html_yaz(s["sahneler"], [(0.0, 2.0)], [("Test.", 0.0, 1.5)], 2.0, True, s)
        self.assertNotIn('<audio id="muzik"', html_out)
        self.assertIn('<audio id="anlatim"', html_out)

    def test_5_ikinci_sahne_hatasi_ve_yeniden_deneme_birinciyi_tekrar_uretmez(self):
        with tempfile.TemporaryDirectory() as gecici:
            varlik = Path(gecici, "assets")
            varlik.mkdir()
            sahneler = [
                {"metin": "Birinci sahne.", "motor": "blender", "poz": "anlatiyor"},
                {"metin": "İkinci sahne.", "motor": "blender", "poz": "selam"},
            ]
            zamanlar = [(0.0, 2.0), (2.0, 2.0)]
            cagrilar = []
            deneme = {"n": 0}

            def sahte_calis(cmd, **_kw):
                cagrilar.append(cmd)
                # blender_sahne.py çağrısıysa 2. sahnede ilk seferde hata ver
                if any("blender_sahne.py" in str(x) for x in cmd):
                    poz = cmd[cmd.index("--") + 3]
                    if poz == "selam" and deneme["n"] == 0:
                        deneme["n"] += 1
                        raise RuntimeError("Kontrollü 2. sahne hatası")
                    return ""
                # ffmpeg çıktısını yaz
                hedef = Path(cmd[-1])
                hedef.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 2048)
                return ""

            onbellek = anlatim._onbellek_oku(gecici)
            with patch("uretim.ek_motor.blender_yolu", return_value="blender.exe"):
                with self.assertRaisesRegex(RuntimeError, "Kontrollü 2. sahne hatası"):
                    anlatim.sahne_kliplerini_hazirla(
                        sahneler, zamanlar, str(varlik), "Konu",
                        calistirici=sahte_calis,
                        klip_bilgisi=lambda _: {"video_var": True, "sure_sn": 2.0},
                        mod="video", varsayilan_motor="blender",
                        onbellek=onbellek, klasor=gecici,
                    )
                # 1. sahne önbelleğe yazılmış olmalı
                self.assertIn("0", onbellek["klip"])
                self.assertNotIn("1", onbellek["klip"])
                cagrilar.clear()

                # Şimdi yalnız 2. sahneyi yeniden dene: 1. sahne tekrar üretilmemeli!
                anlatim.sahne_kliplerini_hazirla(
                    sahneler, zamanlar, str(varlik), "Konu",
                    calistirici=sahte_calis,
                    klip_bilgisi=lambda _: {"video_var": True, "sure_sn": 2.0},
                    mod="video", varsayilan_motor="blender",
                    onbellek=onbellek, klasor=gecici, yeniden_dene_sahne=2,
                )
            blender_cagrilar = [c for c in cagrilar if any("blender_sahne.py" in str(x) for x in c)]
            self.assertEqual(len(blender_cagrilar), 1)
            self.assertEqual(blender_cagrilar[0][blender_cagrilar[0].index("--") + 3], "selam")

    def test_6_surum_ve_durum_uclari(self):
        r = self.client.get("/api/durum")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["surum"], uygulama.SUNUCU_SURUM)
        b = self.client.get("/api/bilgi").json()
        self.assertEqual(b["surum"], uygulama.SUNUCU_SURUM)
        self.assertIn("blender", b["motor_durumlari"])
        self.assertIn("pozlar", b["blender_secenekleri"])


if __name__ == "__main__":
    unittest.main()
