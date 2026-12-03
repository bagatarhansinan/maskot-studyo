import unittest
from unittest.mock import patch

from uretim import kurgu


class KurguDonusTest(unittest.TestCase):
    def test_kamera_klisesini_ikinci_yanitta_duzeltir(self):
        sahne = {"metin": "Toz yere geri düşer.", "poz": "anlatiyor",
                 "kart_turu": "baslik", "kart_icerigi": "Ay tozu",
                 "ilk_kare": "Close-up of grey dust beside an astronaut boot.",
                 "hareket": "Slow cinematic zoom in",
                 "video_istemi": "Unrelated forest"}
        ikinci = {**sahne, "hareket": "Grey dust falls beside the astronaut boot in a shallow arc."}
        with patch.object(kurgu, "llm_cagir", side_effect=[
            {"sahneler": [sahne]}, {"sahneler": [ikinci]}
        ]) as model:
            sonuc = kurgu.kurgu_uret("Ay tozu", ["anlatiyor"], mod="video")
        self.assertEqual(model.call_count, 2)
        self.assertIn("Grey dust falls", sonuc["sahneler"][0]["video_istemi"])
        self.assertNotIn("forest", sonuc["sahneler"][0]["video_istemi"])

    def test_null_metin_sahneye_donusmez(self):
        with self.assertRaises(ValueError):
            kurgu.duzelt({"sahneler": [{"metin": None}]}, ["anlatiyor"])

    def test_yazimi_dogru_ama_tekrarlayan_kurgu_yeniden_yazilir(self):
        def sahne(metin):
            return {"metin": metin, "poz": "anlatiyor", "kart_turu": "baslik", "kart_icerigi": "Ay tozu"}
        ilk = {"sahneler": [sahne("Bugün çok ilginç bir konuya bakıyoruz."),
                             sahne("Bugün çok ilginç bir konuya bakıyoruz."),
                             sahne("Peki, sen ne düşünüyorsun?")]}
        yeni = {"sahneler": [sahne("Ay tozu neden duman gibi havada kalmaz?"),
                              sahne("Ay'da havanın direnci yok denecek kadar azdır."),
                              sahne("Bu yüzden botun kaldırdığı toz yay çizerek yere döner.")]}
        with patch.object(kurgu, "llm_cagir", side_effect=[ilk, yeni]) as model:
            sonuc = kurgu.kurgu_uret("Ay tozu", ["anlatiyor"])
        self.assertEqual(sonuc["sahneler"], yeni["sahneler"])
        self.assertIn("Anlatım akışı", model.call_args.args[1])
