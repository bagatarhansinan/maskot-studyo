"""Turbo (FastWan2.2-TI2V-5B) yolu: DMD zamanlayıcısı, komut/iş bayrağı, önbellek parmak izi, hazırlık ve plan tahmini."""
import os
import tempfile
import unittest

import torch

from uretim import anlatim, ek_motor, video


class DmdZamanlayiciTesti(unittest.TestCase):
    def test_adimlar_ve_temiz_tahmin(self):
        z = video.DmdZamanlayici()
        z.set_timesteps(3, device="cpu")
        self.assertEqual(z.timesteps.tolist(), [1000.0, 757.0, 522.0])
        x = torch.randn(1, 2, 3, 4, 4, dtype=torch.bfloat16)
        v = torch.randn_like(x)
        # Son adım: yeniden gürültüleme yok, x0 = x - sigma*v (sigma = t/1000)
        son = z.step(v, z.timesteps[2], x, return_dict=False)[0]
        beklenen = (x.float() - 0.522 * v.float()).to(torch.bfloat16)
        self.assertTrue(torch.equal(son, beklenen))
        self.assertEqual(son.dtype, torch.bfloat16)

    def test_ara_adim_taze_gurultuyle_yeniden_gurultuler_ve_tohumla_tekrarlanir(self):
        z = video.DmdZamanlayici()
        z.set_timesteps(3, device="cpu")
        x = torch.zeros(1, 1, 2, 8, 8)
        v = torch.zeros_like(x)  # x0 = 0 → çıktı yalnız 0.757 * gürültü
        z.generator = torch.Generator("cpu").manual_seed(5)
        a = z.step(v, z.timesteps[0], x)[0]
        z.generator = torch.Generator("cpu").manual_seed(5)
        b = z.step(v, z.timesteps[0], x)[0]
        self.assertTrue(torch.equal(a, b))
        self.assertGreater(float(a.abs().mean()), 0.3)
        self.assertLess(float(a.std()), 0.757 * 1.5)


class TurboBayragiTesti(unittest.TestCase):
    def test_wan_isi_ve_komut(self):
        is_ = anlatim._wan_isi({"wan_turbo": True}, "dengeli", "r.png", "istem", "k.mp4")
        self.assertTrue(is_["turbo"])
        self.assertIn("--turbo", anlatim._wan_komutu(is_))
        normal = anlatim._wan_isi({}, "dengeli", "r.png", "istem", "k.mp4")
        self.assertNotIn("turbo", normal)
        self.assertNotIn("--turbo", anlatim._wan_komutu(normal))

    def test_cli_turbo_argumani(self):
        a = video._argumanlari_oku(["--resim", "r.png", "--istem", "x", "--cikti", "c.mp4", "--turbo"])
        self.assertTrue(a.turbo)
        self.assertFalse(video._argumanlari_oku(["--resim", "r.png", "--istem", "x", "--cikti", "c.mp4"]).turbo)

    def test_parmak_izi_turboyla_degisir_kapaliyken_ayni_kalir(self):
        s = {"metin": "a", "ilk_kare": "cup", "motor": "wan"}
        normal = anlatim.klip_parmak_izi(dict(s), 2.0, "video")
        self.assertEqual(normal, anlatim.klip_parmak_izi(dict(s), 2.0, "video"))
        self.assertNotEqual(normal, anlatim.klip_parmak_izi({**s, "wan_turbo": True}, 2.0, "video"))


class HazirlikTesti(unittest.TestCase):
    def test_turbo_hazir_yalniz_agirlik_varsa(self):
        with tempfile.TemporaryDirectory() as hub:
            def dosya(yol):
                tam = os.path.join(hub, yol)
                os.makedirs(os.path.dirname(tam), exist_ok=True)
                open(tam, "wb").close()
            dosya("models--Wan-AI--Wan2.2-TI2V-5B-Diffusers/snapshots/x/transformer/"
                  "diffusion_pytorch_model-00005-of-00005.safetensors")
            self.assertFalse(ek_motor.motor_durumlari(hf_hub=hub)["wan"]["turbo_hazir"])
            dosya("models--FastVideo--FastWan2.2-TI2V-5B-FullAttn-Diffusers/snapshots/x/transformer/"
                  "diffusion_pytorch_model.safetensors")
            self.assertTrue(ek_motor.motor_durumlari(hf_hub=hub)["wan"]["turbo_hazir"])


class AgirlikYokTesti(unittest.TestCase):
    def test_turbo_var_olmayan_model_icin_false(self):
        from unittest.mock import patch
        with patch.object(video, "TURBO_MODEL", "FastVideo/olmayan-model-xyz"):
            self.assertFalse(video.turbo_var())


class TopluOlcumTesti(unittest.TestCase):
    def test_toplu_wan_sahne_basi_sure_kaydeder(self):
        """Toplu Wan'da sahne döngüsü ~0 sn ölçüp atlıyordu; artık sahne başı ortalama 'olcum' olayı yazılır."""
        import contextlib
        import io
        from tests.test_video_motoru import TopluHazirlikTesti

        cikti = io.StringIO()
        with contextlib.redirect_stdout(cikti):
            TopluHazirlikTesti()._calistir(toplu_hatasi=False)
        self.assertIn('"olay": "olcum", "motor": "wan"', cikti.getvalue())


class PlanTahminiTesti(unittest.TestCase):
    def test_turbo_tahmini_wan_olcumunden_ve_kendi_olcumunden(self):
        from unittest.mock import patch
        import uygulama

        senaryo = {"mod": "video", "varsayilan_motor": "wan", "ses": "yok", "wan_turbo": True,
                   "sahneler": [{"metin": "a", "ilk_kare": "cup", "motor": "wan"}]}
        durum = ek_motor.motor_durumlari()
        durum["wan"] = {**durum["wan"], "turbo_hazir": True, "ilk_indirme_gerekli": False}

        def tahmin(gecmis):
            with patch.object(uygulama, "motor_durumlari", return_value=durum), \
                 patch.object(uygulama, "_sure_gecmisi_oku", return_value=gecmis):
                return uygulama.uretim_plani_olustur(dict(senaryo))["tahmin"]["tahmini_sn"]

        kat = ek_motor.WAN_TURBO_HIZ_KATI
        self.assertEqual(tahmin({"wan": [400.0], "montaj": [0.0001]}), round(400 / kat))
        self.assertEqual(tahmin({"wan": [400.0], "wan_turbo": [90.0], "montaj": [0.0001]}), 90)


if __name__ == "__main__":
    unittest.main()
