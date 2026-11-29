import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama


class TestStudyoAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(uygulama.app)

    def test_kartlar_ve_maskot_kutuphanesi_panelde(self):
        bilgi = self.client.get("/api/bilgi").json()
        kartlar = {k["tur"] for k in bilgi["kartlar"]}
        self.assertTrue({"adimlar", "vurgu"} <= kartlar)
        self.assertTrue(any(m["klasor"] == "maskot" for m in bilgi["maskot_kutuphanesi"]))

    def test_maskot_isi_arayuz_sonucunu_dondurur(self):
        with patch.object(uygulama.P, "maskot_uret", return_value="maskot") as uret:
            r = self.client.post("/api/maskot-uret", json={"ad": "Baykuş", "tarif": "Sarı atkılı baykuş"})
            self.assertEqual(r.status_code, 200)
            is_id = r.json()["id"]
            for _ in range(100):
                sonuc = self.client.get(f"/api/is/{is_id}").json()
                if sonuc["durum"] != "calisiyor":
                    break
                time.sleep(.01)
        self.assertEqual(sonuc["durum"], "bitti", sonuc)
        self.assertEqual(sonuc["sonuc"]["klasor"], "maskot")
        self.assertTrue(sonuc["sonuc"]["kutuphane"])
        self.assertEqual(uret.call_args.args, ("Baykuş", "Sarı atkılı baykuş"))
        self.assertEqual(self.client.post(f"/api/maskot-uret/{is_id}/iptal").status_code, 404)

    def test_kutuphanede_olmayan_maskot_devam_ettirilemez(self):
        r = self.client.post("/api/maskot-uret", json={"mevcut": "maskot/yok"})
        self.assertEqual(r.status_code, 400)

    def test_video_gecmisi_turkce_basligi_ve_indirme_yollarini_dondurur(self):
        with TemporaryDirectory() as gecici, patch.object(uygulama, "CIKTI", gecici):
            proje = Path(gecici, "20261129_123456_ornek")
            proje.mkdir()
            (proje / "senaryo.json").write_text('{"konu":"Işık ve gölge"}', encoding="utf-8")
            (proje / "video.mp4").write_bytes(b"video")
            (proje / "altyazi.srt").write_text("Altyazı", encoding="utf-8")
            sonuc = self.client.get("/api/videolar").json()
        self.assertEqual(len(sonuc), 1)
        self.assertEqual(sonuc[0]["baslik"], "Işık ve gölge")
        self.assertTrue(sonuc[0]["altyazi"].endswith("/altyazi.srt"))

    def test_maskot_iptali_yalniz_is_kimligiyle_yapilir(self):
        def sahte_uret(*_args, iptal, **_kwargs):
            if not iptal.wait(3):
                raise AssertionError("İptal sinyali gelmedi")
            raise uygulama.IptalEdildi()

        with patch.object(uygulama.P, "maskot_uret", side_effect=sahte_uret):
            r = self.client.post("/api/maskot-uret", json={"ad": "Kedi", "tarif": "Mavi kedi"})
            self.assertEqual(r.status_code, 200, r.text)
            is_id = r.json()["id"]
            self.assertEqual(self.client.post("/api/maskot-uret/yanlis/iptal").status_code, 404)
            self.assertEqual(self.client.post(f"/api/maskot-uret/{is_id}/iptal").status_code, 200)
            for _ in range(100):
                durum = self.client.get(f"/api/is/{is_id}").json()["durum"]
                if durum != "calisiyor":
                    break
                time.sleep(.01)
        self.assertEqual(durum, "iptal")
