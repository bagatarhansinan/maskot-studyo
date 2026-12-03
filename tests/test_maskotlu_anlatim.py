import os
import re
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

from uretim import anlatim, qa, ses


class TestMaskotluAnlatim(unittest.TestCase):
    def test_ozel_adlar_bolunse_de_telaffuz_dogru_sayilir(self):
        ort = qa.metin_ortusme("Sesi VoxCPM, görselleri FLUX. Kurguyu da HyperFrames yapıyor.",
                               "Sesi Vox CPM. Görselleri Eflux. Kurguyu da Hyper Frames yapıyor.")
        self.assertEqual(ort["oran"], 1.0, ort)
        # Gerçekten farklı okunan kelime hâlâ eksik sayılır
        self.assertIn("bilgisayar", qa.metin_ortusme("yeni bilgisayar", "yeni masa")["eksik"])

    def test_muzik_suresi_basamakli_kucuk_ses_degisiminde_ayni_kalir(self):
        self.assertEqual(anlatim.muzik_basamagi(26.65), 30)
        self.assertEqual(anlatim.muzik_basamagi(27.9), 30)
        self.assertEqual(anlatim.muzik_basamagi(29.2), 35)

    def test_maskot_sahneler_arasi_sureklilik_ve_kart_cikisi(self):
        sahneler = [{"metin": "a", "poz": "selam", "kart": {"tur": "baslik", "yazi": "A"}},
                    {"metin": "b", "poz": "selam", "kart": {"tur": "baslik", "yazi": "B"}},
                    {"metin": "c", "poz": "kutluyor", "kart": {"tur": "baslik", "yazi": "C"}}]
        sayfa = anlatim.html_yaz(sahneler, [(0, 2), (2, 2), (4, 2)], [], 6, False)
        siniflar = re.findall(r'<div class="(maskot[^"]*)"', sayfa)
        self.assertEqual(siniflar, ["maskot", "maskot devam", "maskot devam poz-degisti"])
        self.assertEqual(sayfa.count('class="onceki" src="assets/selam_seffaf.png" alt="" data-start="4.000"'), 1)
        # Son sahne dışındakiler kartı kısa bir çıkışla bırakır; ilk karede kart görünür kalır
        self.assertEqual(sayfa.count('class="clip sahne cikis"'), 2)
        self.assertIn("--son:1.78s", sayfa)
        self.assertNotIn("infinite", sayfa)  # HyperFrames: CSS animasyonları sonlu olmalı

    def test_telaffuz_denetimi_uretimle_paralel_ve_sorunlu_parca_yeniden_okunur(self):
        uretilen = []

        class Model:
            tts_model = type("T", (), {"sample_rate": 16000})()

            @classmethod
            def from_pretrained(cls, *_a, **_k):
                return cls()

            def generate(self, text, **_):
                uretilen.append(text)
                return np.ones(1600, dtype=np.float32) * 0.1

        def denetci(wav, sr, metin):
            iyi = not (metin == "iki" and uretilen.count("iki") == 1)
            return {"oran": 1.0 if iyi else 0.5, "eksik": [], "duyulan": metin, "supheli": not iyi}

        sahte_voxcpm = type(sys)("voxcpm")
        sahte_voxcpm.VoxCPM = Model
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(sys.modules, {"voxcpm": sahte_voxcpm}), \
                mock.patch.object(ses, "telaffuz_denetcisi", return_value=denetci), \
                mock.patch.object(ses, "temizlik_db", return_value=60.0):
            sonuc = ses.ses_uret("bir\n\niki\n\nüç", os.path.join(d, "a.wav"), kontrol=True, deneme=3)
        # Önce tüm ilk okumalar art arda (denetim arka planda), sonra yalnız sorunlu parça yeniden okunur
        self.assertEqual(uretilen, ["bir", "iki", "üç", "iki"])
        self.assertEqual([t["oran"] for t in sonuc["parca_telaffuz"]], [1.0, 1.0, 1.0])
        self.assertEqual(sonuc["parca_sayisi"], 3)


if __name__ == "__main__":
    unittest.main()
