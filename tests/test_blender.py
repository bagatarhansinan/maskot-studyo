"""Blender 3B Stüdyo: ses zarfı (dudak senkronu), Blender yolu, zaman aşımı, şeffaf MOV ve önbellek testleri."""
import array
import os
import tempfile
import unittest
import wave
from unittest import mock

from uretim import anlatim, ek_motor


def _wav(yol, parcalar, hz=16000):
    """parcalar: [(saniye, genlik)] — sessizlik ve sabit genlikli kare dalga dilimleri."""
    veri = array.array("h")
    for sn, genlik in parcalar:
        veri.extend((genlik if (k // 20) % 2 else -genlik) for k in range(int(sn * hz)))
    with wave.open(yol, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(hz)
        w.writeframes(veri.tobytes())


class TestBlender(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_ses_zarfi_konusmada_acik_sessizlikte_kapali(self):
        yol = os.path.join(self.tmp.name, "a.wav")
        _wav(yol, [(1.0, 0), (1.0, 12000), (1.0, 0)])
        z = ek_motor.ses_zarfi(yol)
        self.assertAlmostEqual(len(z), 72, delta=1)  # 3 sn x 24 fps
        self.assertTrue(all(0.0 <= v <= 1.0 for v in z))
        self.assertEqual(max(z[:23]), 0.0)
        self.assertGreater(min(z[26:47]), 0.9)
        self.assertLess(z[-1], 0.05)  # kapanış yumuşak ama sonunda kapalı
        # Dilim: yalnız 1..2 sn arası (sahne başlangıcı ve süresi)
        dilim = ek_motor.ses_zarfi(yol, 1.0, 1.0)
        self.assertAlmostEqual(len(dilim), 24, delta=1)
        self.assertGreater(min(dilim), 0.9)

    def test_blender_yolu_ortam_degiskeni(self):
        exe = os.path.join(self.tmp.name, "blender.exe")
        open(exe, "w").close()
        with mock.patch.dict(os.environ, {"BLENDER_YOLU": exe}):
            self.assertEqual(ek_motor.blender_yolu(), exe)

    def test_blender_yok_ise_anlasilir_hata(self):
        with mock.patch.object(ek_motor, "blender_yolu", return_value=None):
            with self.assertRaisesRegex(ValueError, "blender.org"):
                ek_motor.blender_uret(lambda c: None, "x.mp4", 2, "anlatiyor", "ffmpeg")

    def test_zaman_asimi_anlasilir_hata(self):
        def calis(cmd):
            raise RuntimeError("Alt süreç hata kodu 124 ile çıktı:\nBLENDER_ZAMAN_ASIMI 30s")
        with mock.patch.object(ek_motor, "blender_yolu", return_value="blender.exe"):
            with self.assertRaisesRegex(RuntimeError, "sınırını aştı"):
                ek_motor.blender_uret(calis, os.path.join(self.tmp.name, "k.mp4"), 2, "anlatiyor", "ffmpeg")

    def test_seffaf_mov_prores4444_ve_ayarlar(self):
        komutlar, cfgler = [], []

        def calis(cmd):
            komutlar.append(cmd)
            if cmd[0] == "blender.exe":
                import json
                with open(cmd[-1], encoding="utf-8") as f:
                    cfgler.append(json.load(f))
                self.assertIn("-noaudio", cmd)
            else:
                open(cmd[-1], "wb").close()
        hedef = os.path.join(self.tmp.name, "k.mov")
        with mock.patch.object(ek_motor, "blender_yolu", return_value="blender.exe"):
            ek_motor.blender_uret(calis, hedef, 2.0, "anlatiyor", "ffmpeg", ayar={"arka_plan": "seffaf"})
        self.assertTrue(os.path.isfile(hedef))
        ff = komutlar[-1]
        self.assertIn("prores_ks", ff)
        self.assertIn("yuva444p10le", ff)
        self.assertEqual(cfgler[0]["ornek"], 16)
        self.assertEqual(cfgler[0]["zaman_siniri"], 90 + 2.0 * 24 * 1.5)

    def test_parmak_izi_blender_metne_bagli_digerleri_degil(self):
        b1 = {"metin": "Merhaba", "motor": "blender"}
        b2 = {"metin": "Güle güle", "motor": "blender"}
        self.assertNotEqual(anlatim.klip_parmak_izi(b1, 2, "video"), anlatim.klip_parmak_izi(b2, 2, "video"))
        w1 = {"metin": "Merhaba", "motor": "wan"}
        w2 = {"metin": "Güle güle", "motor": "wan"}
        self.assertEqual(anlatim.klip_parmak_izi(w1, 2, "video"), anlatim.klip_parmak_izi(w2, 2, "video"))


if __name__ == "__main__":
    unittest.main()
