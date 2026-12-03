import tempfile
from pathlib import Path
import unittest
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

import uygulama
from uretim import anlatim, kurgu


class TestUretimModlari(unittest.TestCase):
    def test_maskot_gorunumunun_modlara_gore_degismesi(self):
        sahne = {"metin": "Bir sahne.", "poz": "anlatiyor",
                 "kart": {"tur": "baslik", "yazi": "Başlık"}, "_klip": "assets/klip_0.mp4"}
        for mod in ("maskot", "video", "karma"):
            with self.subTest(mod=mod):
                sonuc = anlatim.html_yaz([sahne], [(0, 2)], [], 2, False, {"mod": mod})
                self.assertEqual('<video id="v0"' in sonuc, mod != "maskot")
                self.assertEqual('<div class="maskot"' in sonuc, mod != "video")
                self.assertEqual('>Başlık</div>' in sonuc, mod != "video")

    def test_yuklenen_klipte_motorlar_cagrilmaz(self):
        komutlar = []
        sahne = {"klip": "blender.mp4"}
        def calistir(komut):
            komutlar.append(komut)
            Path(komut[-1]).write_bytes(b"test klibi")
        with tempfile.TemporaryDirectory() as assets:
            anlatim.sahne_kliplerini_hazirla([sahne], [(0, 2)], assets, "Konu", calistirici=calistir,
                                             klip_bilgisi=lambda _: {"sure_sn": .5, "video_var": True})
        self.assertEqual(len(komutlar), 1)
        self.assertIn("blender.mp4", komutlar[0])
        self.assertIn("-an", komutlar[0])
        self.assertNotIn("-stream_loop", komutlar[0])
        self.assertIn("tpad=stop_mode=clone", komutlar[0][komutlar[0].index("-vf") + 1])
        self.assertEqual(sahne["_klip"], "assets/klip_0.mp4")

    def test_karmada_maskot_seffaf_ve_orijinal_kalir(self):
        istemci = TestClient(uygulama.app)
        r = istemci.get("/api/maskot-katmani/maskot/anlatiyor")
        self.assertEqual(r.status_code, 200)
        with Image.open(BytesIO(r.content)) as im:
            self.assertEqual(im.mode, "RGBA")
            self.assertEqual(im.getchannel("A").getextrema(), (0, 255))
        with Image.open(uygulama.KOK + "/maskot/anlatiyor.png") as orijinal:
            self.assertEqual(orijinal.mode, "RGB")

    def test_video_modunda_gecersiz_klip_ve_yukleme_reddedilir(self):
        with self.assertRaisesRegex(ValueError, "klibi bulunamadı"):
            uygulama.senaryo_dogrula({"mod": "video", "maskot": "maskot",
                                      "sahneler": [{"metin": "Anlatım.", "klip": "gecersiz.mp4"}]})
        r = TestClient(uygulama.app).post("/api/klip-yukle", files={"dosya": ("sahne.mp4", b"video", "video/mp4")})
        self.assertEqual(r.status_code, 400)

    def test_yapay_zeka_sinematik_tarif_alani(self):
        self.assertIn("video_istemi", kurgu.sema(["anlatiyor"], True)["properties"]["sahneler"]["items"]["required"])
        self.assertNotIn("video_istemi", kurgu.sema(["anlatiyor"])["properties"]["sahneler"]["items"]["required"])
