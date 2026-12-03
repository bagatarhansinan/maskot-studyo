"""Faz 0 hızlı düzeltmeleri: anahtarsız kurgu, güvenli alt süreç ortamı, müzik tarifi, klasör açma, bulut etiketleri."""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama
from uretim import ayarlar, bulut_motor, kurgu
from uretim.muzik import tarif_ingilizce


class TestAnahtarsizKurgu(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(uygulama.app)
        self.maskot = uygulama.maskotlar()[0]["klasor"]
        self.govde = {"konu": "Arılar nasıl dans eder?", "maskot": self.maskot, "saglayici": "Gemini", "hedef_sure_sn": 45}

    def test_sablon_kurgu_hedef_sureye_gore_sahne_kurar(self):
        t = kurgu.kurgu_uret("Arılar", ["anlatiyor", "saskin"], saglayici="Sablon", hedef_sure_sn=45)
        self.assertGreaterEqual(len(t["sahneler"]), 3)
        self.assertIn("Arılar", t["sahneler"][0]["metin"])
        self.assertTrue(all(s["poz"] in ("anlatiyor", "saskin") for s in t["sahneler"]))
        uzun = kurgu.kurgu_uret("Arılar", ["anlatiyor"], saglayici="Sablon", hedef_sure_sn=90)
        self.assertGreater(len(uzun["sahneler"]), len(t["sahneler"]))

    def test_sablon_sinematik_alanlari_doldurur(self):
        t = kurgu.sablon_kurgu("Kapadokya", ["anlatiyor"], 30, sinematik=True)
        self.assertTrue(all(s.get("ilk_kare") and s.get("hareket") for s in t["sahneler"]))

    @patch("uygulama.kurgu.ollama_modeli", return_value=None)
    @patch("uygulama.kurgu.anahtar_oku", return_value=None)
    def test_anahtar_yoksa_sablona_duser(self, _a, _o):
        r = self.client.post("/api/kurgu", json=self.govde)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["saglayici"], "Sablon")
        self.assertIn("şablon", r.json()["yedek_notu"])

    @patch("uygulama.kurgu.ollama_modeli", return_value="qwen3:8b")
    @patch("uygulama.kurgu.anahtar_oku", return_value=None)
    def test_ollama_calisiyorsa_o_tercih_edilir(self, _a, _o):
        taslak = {"baslik": "Arılar", "muzik_tarifi": "", "sahneler": [{"metin": "Arılar dans eder.", "poz": "anlatiyor",
                                                                         "kart_turu": "baslik", "kart_icerigi": "Arılar"}]}
        with patch("uygulama.kurgu.kurgu_uret", return_value=taslak) as uret:
            r = self.client.post("/api/kurgu", json=self.govde)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(uret.call_args.args[3], "Ollama")
        self.assertEqual(uret.call_args.kwargs["model"], "qwen3:8b")

    def test_ollama_kapaliysa_none(self):
        with patch("uretim.kurgu.urllib.request.urlopen", side_effect=OSError("kapalı")):
            self.assertIsNone(kurgu.ollama_modeli())


class TestGuvenlik(unittest.TestCase):
    def test_alt_surec_ortaminda_gizli_anahtar_yok(self):
        with patch.dict(os.environ, {"FAL_KEY": "x", "GEMINI_API_KEY": "y", "HF_TOKEN": "z", "PATH": "p"}):
            env = ayarlar.guvenli_ortam(birak=("HF_TOKEN",), EK="1")
        self.assertNotIn("FAL_KEY", env)
        self.assertNotIn("GEMINI_API_KEY", env)
        self.assertEqual(env["HF_TOKEN"], "z")
        self.assertEqual(env["EK"], "1")

    def test_bulut_etiketleri_gercek_uca_uyar(self):
        m = bulut_motor.BULUT_MOTORLAR
        self.assertIn("v1.5", m["fal_seedance2"]["fal_i2v"])
        self.assertIn("1.5", m["fal_seedance2"]["ad"])
        self.assertNotIn("2.5", m["fal_seedance25"]["ad"])

    def test_kling_testi_dogrulanamadi_der(self):
        r = TestClient(uygulama.app).post("/api/ayarlar/test", json={
            "saglayici": "KLING_ACCESS_KEY", "api_anahtari": "ak", "ikinci_anahtar": "sk"})
        self.assertFalse(r.json()["tamam"])
        self.assertIn("doğrulanamadı", r.json()["mesaj"])


class TestMuzikVeKlasor(unittest.TestCase):
    def test_turkce_muzik_tarifi_cevrilir(self):
        self.assertEqual(tarif_ingilizce("sakin akustik gitar, sıcak, sözsüz"), "calm acoustic guitar, warm, no vocals")
        self.assertEqual(tarif_ingilizce("calm piano, warm"), "calm piano, warm")

    def test_klasor_ac_yalniz_cikti_altinda(self):
        c = TestClient(uygulama.app)
        with patch("uygulama.os.startfile", create=True) as ac:
            self.assertEqual(c.post("/api/klasor-ac", json={"klasor": os.path.expanduser("~")}).status_code, 400)
            self.assertEqual(c.post("/api/klasor-ac", json={"klasor": "C:\Windows"}).status_code, 400)
            ac.assert_not_called()
            self.assertEqual(c.post("/api/klasor-ac", json={"klasor": uygulama.CIKTI}).status_code, 200)
            ac.assert_called_once()


if __name__ == "__main__":
    unittest.main()
