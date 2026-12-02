import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama
from uretim import kurgu


class TestPromptPuan(unittest.TestCase):
    def test_eksik_parcalar_bulunur_ve_puan_artar(self):
        once = kurgu.prompt_puanla("", "kedi", "video", "wan")
        self.assertEqual({e["alan"] for e in once["eksikler"]}, {"hareket", "kamera", "isik", "stil"})
        r = kurgu.prompt_kural_iyilestir("kedi", "wan", tur="video")
        self.assertGreater(r["sonra"]["puan"], r["once"]["puan"])
        self.assertEqual(r["sonra"]["eksikler"], [])

    def test_tam_istem_yuksek_puan_alir_ve_degismez(self):
        ham = "A red fox walking through snowy forest at dawn, close-up, 85mm lens"
        self.assertEqual(kurgu.prompt_puanla("", ham, "video", "wan")["puan"], 100)
        r = kurgu.prompt_kural_iyilestir(ham, "wan", tur="video")
        self.assertTrue(r["ilk_kare"].startswith(ham))  # kullanıcının sözleri başta kalır (FLUX ilk kelimelere ağırlık verir)
        self.assertFalse(r["turkce_kaldi"])

    def test_turkce_harfler_ve_ingilizce_ayrimi(self):
        self.assertTrue(kurgu._PA_TR_RE.search("İstanbul"))
        self.assertTrue(kurgu._PA_TR_RE.search("kedi ve köpek"))
        self.assertFalse(kurgu._PA_TR_RE.search("A red fox walking at dawn"))

    def test_ani_kamera_puan_dusurur(self):
        sakin = kurgu.prompt_puanla("a cup on a table, close-up, soft light, 35mm", "steam rises, slow dolly in", "video", "wan")
        ani = kurgu.prompt_puanla("a cup on a table, close-up, soft light, 35mm", "steam rises, camera rapidly zooms", "video", "wan")
        self.assertLess(ani["puan"], sakin["puan"])

    def test_manzara_genis_aci_ve_derin_odak_alir(self):
        ik = kurgu.prompt_kural_iyilestir("Sisli dağ gölü", "flux", tur="gorsel")["ilk_kare"]
        self.assertIn("wide establishing shot", ik)
        self.assertIn("deep focus", ik)
        self.assertNotIn("shallow", ik)
        # 'bardağında' içindeki 'dağ' manzara sayılmamalı
        self.assertIn("medium close-up", kurgu.prompt_kural_iyilestir("çay bardağında demli çay", "flux", tur="gorsel")["ilk_kare"])

    def test_yerel_nesne_ingilizce_tarif_edilir(self):
        r = kurgu.prompt_kural_iyilestir("Simit counter, Galata Tower behind", "flux", tur="gorsel", kaynak="Simit tezgahı, Galata kulesi")
        self.assertIn("sesame", r["ilk_kare"])
        self.assertIn("conical", r["ilk_kare"])

    def test_wan_istemi_tekrarsiz_birlesir(self):
        r = kurgu.prompt_kural_iyilestir("leaves falling in a park", "wan", tur="video")
        self.assertEqual(r["video_istemi"].count("leaves falling in a park"), 1)
        self.assertIn("negatif", r)


class TestPromptUcNokta(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(uygulama.app)
        self.g = {"turkce_istem": "sisli gölde kayık", "tur": "video", "motor": "wan"}

    def test_kural_anahtarsiz_calisir(self):
        r = self.client.post("/api/prompt-optimize", json=dict(self.g, saglayici="Kural"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["yontem"], "kural")

    @patch("uygulama.kurgu.anahtar_oku", return_value=None)
    def test_anahtar_yoksa_kurala_duser(self, _a):
        r = self.client.post("/api/prompt-optimize", json=dict(self.g, saglayici="Gemini"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["yontem"], "kural")
        self.assertIn("anahtarı yok", r.json()["aciklama"])

    @patch("uygulama.kurgu.anahtar_oku", return_value="x")
    @patch("uretim.kurgu._gemini", side_effect=RuntimeError("kota"))
    def test_llm_hatasinda_kurala_duser(self, _g, _a):
        r = self.client.post("/api/prompt-optimize", json=dict(self.g, saglayici="Gemini"))
        self.assertEqual(r.json()["yontem"], "kural")

    @patch("uygulama.alt_surec_calistir", return_value='SONUC_JSON:{"ceviri": "a boat on a misty lake"}')
    def test_yerel_ceviri_kurala_verilir(self, _s):
        r = self.client.post("/api/prompt-optimize", json=dict(self.g, saglayici="Yerel")).json()
        self.assertEqual(r["ceviri"], "a boat on a misty lake")
        self.assertTrue(r["ilk_kare"].startswith("a boat on a misty lake"))
        self.assertFalse(uygulama.P._GPU_KILIDI.locked())

    def test_denetle(self):
        r = self.client.post("/api/prompt-denetle", json={"ilk_kare": "kedi", "tur": "gorsel", "motor": "flux"}).json()
        self.assertLess(r["puan"], 50)
        self.assertTrue(r["eksikler"])


if __name__ == "__main__":
    unittest.main()
