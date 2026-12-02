"""5 güvenilirlik bulgusunun regresyon testleri."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama
from uretim import anlatim, ek_motor


class TestGuvenilirlik(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(uygulama.app)
        self.ses = next(iter(uygulama.P.SESLER))

    def test_1_yeni_proje_eski_klasoru_ezmez_ve_plan_sapmasi_409_dondurur(self):
        with tempfile.TemporaryDirectory() as gecici:
            proje = Path(gecici, "eski_proje")
            (proje / "assets" / "ses_parcalari").mkdir(parents=True)
            govde = {
                "konu": "Test",
                "mod": "video",
                "varsayilan_motor": "blender",
                "ses": self.ses,
                "muzik": {"tur": "yok"},
                "muzik_seviye": 0,
                "islem_turu": "yeni",
                "proje_klasor": str(proje),
                "sahneler": [{"metin": "Birinci sahne.", "motor": "blender"}],
            }
            with patch.object(uygulama, "CIKTI", gecici):
                r = self.client.post("/api/plan", json=govde)
                self.assertEqual(r.status_code, 200, r.text)
                plan = r.json()
                # islem_turu="yeni" iken eski proje_klasor asla devralınmamalı
                self.assertIsNone(plan["proje_klasor"])
                self.assertEqual(plan["islem_turu"], "yeni")

                # Plan ile üretim arasında beklenen imza uyuşmazsa 409 + güncel plan dönmeli
                r_sapma = self.client.post("/api/uret", json={**govde, "beklenen_plan_imza": "eski_imza_000"})
                self.assertEqual(r_sapma.status_code, 409)
                veri = r_sapma.json()
                self.assertIn("plan", veri)
                self.assertEqual(veri["plan"]["plan_imza"], plan["plan_imza"])

    def test_2_klip_karari_belirsiz_sure_ve_kamera_degisimini_dogru_ayirir(self):
        with tempfile.TemporaryDirectory() as gecici:
            varlik = Path(gecici, "assets")
            varlik.mkdir()
            s1 = {"metin": "Birinci.", "motor": "blender", "blender_kamera": "yakinlas"}
            s2 = {"metin": "İkinci.", "motor": "blender", "blender_kamera": "orbit"}

            # Ses süresi henüz bilinmiyorsa tekrar kullanım garantisi verilmemeli
            karar_belirsiz = anlatim.klip_karari(s1, 0, None, "video", "blender", str(varlik), {})
            self.assertFalse(karar_belirsiz["tekrar_kullan"])
            self.assertTrue(karar_belirsiz["belirsiz"])
            self.assertEqual(karar_belirsiz["gerekce"], "Ses süresi ölçülünce kesinleşecek")

            # İki sahne önbelleğe alındıktan sonra yalnız 2. sahnenin kamerasını değiştir
            fp1, d1 = anlatim.klip_parmak_izi_detay(s1, 3.0, "video", "blender")
            fp2, d2 = anlatim.klip_parmak_izi_detay(s2, 3.0, "video", "blender")
            (varlik / "klip_0.mp4").write_bytes(b"\x00" * 2048)
            (varlik / "klip_1.mp4").write_bytes(b"\x00" * 2048)
            onbellek = {
                "klip": {
                    "0": {"fp": fp1, "detay": d1, "dosya": "klip_0.mp4"},
                    "1": {"fp": fp2, "detay": d2, "dosya": "klip_1.mp4"},
                }
            }
            s2_yeni = {**s2, "blender_kamera": "sabit"}
            sahte_bilgi = lambda _: {"video_var": True, "sure_sn": 3.0}
            k1 = anlatim.klip_karari(s1, 0, 3.0, "video", "blender", str(varlik), onbellek, klip_bilgisi=sahte_bilgi)
            k2 = anlatim.klip_karari(s2_yeni, 1, 3.0, "video", "blender", str(varlik), onbellek, klip_bilgisi=sahte_bilgi)
            self.assertTrue(k1["tekrar_kullan"])
            self.assertEqual(k1["gerekce"], "Onaylı klip kullanılacak")
            self.assertFalse(k2["tekrar_kullan"])
            self.assertEqual(k2["gerekce"], "Blender kamerası değişti")

            # Bozuk/yarım MP4 hazır sayılmamalı
            k_bozuk = anlatim.klip_karari(s1, 0, 3.0, "video", "blender", str(varlik), onbellek,
                                          klip_bilgisi=lambda _: {"video_var": False, "sure_sn": None})
            self.assertFalse(k_bozuk["tekrar_kullan"])
            self.assertIn("bozuk", k_bozuk["gerekce"].lower())

    def test_3_ltx_hazirlik_eksik_paket_eksik_parca_ve_yarim_modeli_yakalar(self):
        with tempfile.TemporaryDirectory() as gecici:
            repo = Path(gecici, "LTX-Video")
            (repo / ".venv" / "Scripts").mkdir(parents=True)
            (repo / ".venv" / "Scripts" / "python.exe").write_bytes(b"py")
            (repo / "inference.py").write_text("# ltx", encoding="utf-8")
            (repo / "configs").mkdir()
            (repo / "configs" / "ltxv-2b-0.9.6-distilled.yaml").write_text(
                'checkpoint_path: "ltxv-2b-0.9.6-distilled-04-25.safetensors"\n'
                'text_encoder_model_name_or_path: "PixArt-alpha/PixArt-XL-2-1024-MS"\n',
                encoding="utf-8",
            )
            hf = Path(gecici, "hf")

            # Durum A: imageio paketi eksik -> kurulum_eksik
            d_pkt = ek_motor.ltx_hazirlik_denetle(
                repo=repo, hf_hub=hf, calistirici=lambda _: '["imageio"]', flux_ok=True
            )
            self.assertEqual(d_pkt["durum"], "kurulum_eksik")
            self.assertEqual(d_pkt["eksik_paketler"], ["imageio"])
            self.assertIn("imageio", d_pkt["yapilacak"])

            # Durum B: paketler tamam ama ana model çok küçük (yarım) ve text_encoder 2. parça eksik
            ltx_snap = hf / "models--Lightricks--LTX-Video" / "snapshots" / "s1"
            ltx_snap.mkdir(parents=True)
            (ltx_snap / "ltxv-2b-0.9.6-distilled-04-25.safetensors").write_bytes(b"yarim")  # <100 MB

            te_snap = hf / "models--PixArt-alpha--PixArt-XL-2-1024-MS" / "snapshots" / "s1"
            (te_snap / "tokenizer").mkdir(parents=True)
            (te_snap / "tokenizer" / "tokenizer_config.json").write_text("{}", encoding="utf-8")
            (te_snap / "tokenizer" / "spiece.model").write_bytes(b"x" * 2048)
            (te_snap / "text_encoder").mkdir(parents=True)
            (te_snap / "text_encoder" / "model.safetensors.index.json").write_text(
                json.dumps({"weight_map": {"a": "model-00001-of-00002.safetensors", "b": "model-00002-of-00002.safetensors"}}),
                encoding="utf-8",
            )
            (te_snap / "text_encoder" / "model-00001-of-00002.safetensors").write_bytes(b"x" * (2 * 1024 * 1024))
            # model-00002-of-00002.safetensors bilerek yok!

            d_eksik = ek_motor.ltx_hazirlik_denetle(
                repo=repo, hf_hub=hf, calistirici=lambda _: "[]", flux_ok=True
            )
            self.assertEqual(d_eksik["durum"], "ilk_indirme_gerekli")
            self.assertTrue(any("ltxv-2b-0.9.6-distilled-04-25.safetensors" in m for m in d_eksik["eksik_modeller"]))
            self.assertTrue(any("model-00002-of-00002.safetensors" in m for m in d_eksik["eksik_modeller"]))

    def test_4_blender_planinda_indirme_asamasi_yoktur(self):
        r = self.client.post("/api/plan", json={
            "konu": "Yalnız Blender",
            "mod": "video",
            "varsayilan_motor": "blender",
            "ses": self.ses,
            "muzik": {"tur": "yok"},
            "muzik_seviye": 0,
            "sahneler": [
                {"metin": "Birinci sahne.", "motor": "blender"},
                {"metin": "İkinci sahne.", "motor": "blender"},
            ],
        })
        self.assertEqual(r.status_code, 200, r.text)
        asama_idleri = [a["id"] for a in r.json()["asama_plani"]]
        self.assertNotIn("indirme", asama_idleri)
        self.assertNotIn("muzik", asama_idleri)
        self.assertIn("klip_1", asama_idleri)
        self.assertIn("klip_2", asama_idleri)


if __name__ == "__main__":
    unittest.main()
