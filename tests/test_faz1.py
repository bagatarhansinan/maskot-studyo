"""Faz 1 bilgi mimarisi: tek LLM giriş noktası, ilk kurulum profili, Projelerim, Ollama yedeği, çöp kutusu."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama
from uretim import ayarlar, kurgu
from uretim.donanim import profil_onerisi

SAG = {
    "Gemini": {"hazir": False, "anahtar_gerekli": True, "yerel": False},
    "NVIDIA": {"hazir": True, "anahtar_gerekli": True, "yerel": False},
    "Ollama": {"hazir": True, "anahtar_gerekli": False, "yerel": True},
}


class TestLlmCagir(unittest.TestCase):
    def test_dallanma_tek_yerde(self):
        with patch.object(kurgu, "_gemini", return_value={"g": 1}) as g, \
             patch.object(kurgu, "_claude", return_value={"c": 1}) as c, \
             patch.object(kurgu, "_openai_uyumlu", return_value={"o": 1}) as o:
            self.assertEqual(kurgu.llm_cagir("Gemini", "i", {}, sistem="s"), {"g": 1})
            self.assertEqual(kurgu.llm_cagir("Claude", "i", {}), {"c": 1})
            self.assertEqual(kurgu.llm_cagir("DeepSeek", "i", {}, base_url="http://x"), {"o": 1})
        self.assertEqual(g.call_args.kwargs["sistem"], "s")
        self.assertEqual(o.call_args.args[0], "DeepSeek")
        self.assertEqual(c.call_count, 1)

    def test_eski_alanlar_kalkti(self):
        self.assertFalse(hasattr(kurgu, "SAGLAYICILAR"))
        self.assertNotIn("WAVESPEED_API_KEY", ayarlar.GIZLI_ANAHTARLAR)
        self.assertNotIn("LLM_VARSAYILAN_SAGLAYICI", ayarlar.ACIK_ENV_ANAHTARLARI)
        self.assertNotIn("llm_saglayici", ayarlar.VARSAYILAN_STUDYO_AYAR)

    def test_durumlar_anahtar_adini_verir_degerini_vermez(self):
        with patch.object(kurgu, "anahtar_oku", return_value="gizli-deger"):
            d = kurgu.saglayici_durumlari()
        self.assertEqual(d["Gemini"]["anahtar"], "GEMINI_API_KEY")
        self.assertEqual(d["Ollama"]["url_env"], "OLLAMA_BASE_URL")
        self.assertNotIn("gizli-deger", json.dumps({k: {a: b for a, b in v.items() if a != "base_url"} for k, v in d.items()}))


class TestProfil(unittest.TestCase):
    def test_vram_yeterliyse_wan(self):
        o = profil_onerisi("Yerel", 8, SAG)
        self.assertEqual((o["motor"], o["mod"], o["saglayici"]), ("wan", "karma", "Ollama"))

    def test_vram_azsa_maskotlu_blender(self):
        o = profil_onerisi("Karma", 4, SAG)
        self.assertEqual((o["motor"], o["mod"]), ("blender", "maskot"))
        self.assertEqual(o["saglayici"], "NVIDIA")  # anahtarı kayıtlı bulut LLM

    def test_bulut_hazir_motoru_secer(self):
        o = profil_onerisi("Bulut", 4, SAG, {"seedance": {"bulut": True, "uretime_hazir": True}})
        self.assertEqual((o["motor"], o["mod"]), ("seedance", "karma"))
        self.assertEqual(profil_onerisi("Bulut", 12, {}, {})["saglayici"], "Gemini")

    def test_bilgi_profil_ve_cop_kutusu_verir(self):
        b = TestClient(uygulama.app).get("/api/bilgi").json()
        self.assertEqual(set(b["profil_onerileri"]), {"Yerel", "Bulut", "Karma"})
        self.assertIn("cop_kutusu", b)
        self.assertNotIn("kurgu_saglayicilari", b)


class TestOllamaYedek(unittest.TestCase):
    @patch("uygulama.kurgu.ollama_modeli", return_value=None)
    def test_ollama_kapaliysa_sablon(self, _o):
        c = TestClient(uygulama.app)
        maskot = uygulama.maskotlar()[0]["klasor"]
        r = c.post("/api/kurgu", json={"konu": "Arılar", "maskot": maskot, "saglayici": "Ollama", "hedef_sure_sn": 30})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["saglayici"], "Sablon")


class TestProjelerim(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.mkdtemp()
        self.yamalar = [patch.object(uygulama, "CIKTI", self.gecici)]
        for y in self.yamalar:
            y.start()
        self.proje = os.path.join(self.gecici, "2026_test")
        os.makedirs(self.proje)
        kare = os.path.join(self.proje, "ilk.png")
        open(kare, "wb").write(b"png")
        with open(os.path.join(self.proje, "senaryo.json"), "w", encoding="utf-8") as f:
            json.dump({"konu": "Test", "mod": "karma", "sahneler": [{"metin": "a", "ilk_kare_dosya": kare}]}, f)
        self.c = TestClient(uygulama.app)

    def tearDown(self):
        for y in self.yamalar:
            y.stop()

    def test_videosuz_projede_kapak_ilk_kare(self):
        p = self.c.get("/api/projeler").json()[0]
        self.assertFalse(p["video_var"])
        self.assertTrue(p["kapak"])
        self.assertIsNone(p["youtube"])

    def test_sil_cop_kutusu_varsa_ona_gider(self):
        cop = []
        with patch.object(uygulama, "send2trash", side_effect=cop.append):
            r = self.c.delete("/api/projeler/2026_test")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["cop_kutusu"])
        self.assertEqual(cop, [self.proje])
        self.assertTrue(os.path.isdir(self.proje))  # sahte çöp kutusu dokunmadı

    def test_sil_cop_kutusu_yoksa_kalici(self):
        with patch.object(uygulama, "send2trash", None):
            r = self.c.delete("/api/projeler/2026_test")
        self.assertFalse(r.json()["cop_kutusu"])
        self.assertFalse(os.path.isdir(self.proje))


if __name__ == "__main__":
    unittest.main()
