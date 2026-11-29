import unittest

from uretim import anlatim, kurgu


class TestYeniKartlar(unittest.TestCase):
    def test_model_sozlesmesi_ve_panel_ayristirma(self):
        ornekler = [
            ("adimlar", ["baslik", "*maddeler"], " Kurulum | İndir || Çalıştır ",
             {"tur": "adimlar", "baslik": "Kurulum", "maddeler": ["İndir", "Çalıştır"]}),
            ("vurgu", ["ust", "yazi"], " Önemli | *Yedek* al ",
             {"tur": "vurgu", "ust": "Önemli", "yazi": "*Yedek* al"}),
        ]
        ozellikler = kurgu.sema(["anlatiyor"])["properties"]["sahneler"]["items"]["properties"]
        for tur, alanlar, icerik, beklenen in ornekler:
            with self.subTest(tur=tur):
                self.assertEqual(anlatim.KART_ALANLARI[tur], alanlar)
                self.assertIn(tur, ozellikler["kart_turu"]["enum"])
                self.assertIn(f"- {tur}:", kurgu.SISTEM)
                sahne = {"metin": "Dinle.", "poz": "anlatiyor", "kart_turu": tur, "kart_icerigi": icerik}
                temiz = kurgu.duzelt({"sahneler": [sahne]}, ["anlatiyor"])["sahneler"][0]
                self.assertEqual(anlatim.kart_coz(temiz["kart_turu"], temiz["kart_icerigi"]), beklenen)

    def test_adimlar_sirali_ve_kapak_karede_gorunur(self):
        kart = anlatim.kart_coz("adimlar", "Kurulum | <indir> | *Çalıştır*")
        sonuc = anlatim.kart_html(kart, 2)
        self.assertIn('<ol>', sonuc)
        self.assertLess(sonuc.index("&lt;indir&gt;"), sonuc.index("<em>Çalıştır</em>"))
        self.assertIn("--adim-d:0.10s", sonuc)
        self.assertIn("--adim-d:0.22s", sonuc)
        self.assertEqual(anlatim.kart_html(kart, 0).count("--adim-d:-1.00s"), 2)

    def test_vurgu_klibe_eklenir_ve_metin_kacirilir(self):
        kart = anlatim.kart_coz("vurgu", "<Önemli> | *Yedek* & kontrol")
        sonuc = anlatim.html_yaz([{"kart": kart}], [(0, 2)], [], 2, False)
        self.assertIn('class="kart vurgu"', sonuc)
        self.assertIn("&lt;Önemli&gt;", sonuc)
        self.assertIn("<em>Yedek</em> &amp; kontrol", sonuc)
        self.assertIn("@keyframes vurgu-cizgisi", sonuc)

    def test_uzun_icerik_kart_bolgesine_sinirlanir(self):
        uzun = "Ç" * 1000
        kartlar = [{"tur": "adimlar", "baslik": uzun, "maddeler": [uzun] * 9},
                   {"tur": "vurgu", "ust": uzun, "yazi": uzun}]
        sonuc = anlatim.html_yaz([{"kart": kart} for kart in kartlar],
                                 [(0, 2), (2, 2)], [], 4, False)
        self.assertEqual(sonuc.count("<li "), 6)
        self.assertIn("+3 adım", sonuc)
        self.assertIn("overflow-wrap:anywhere", sonuc)
        self.assertIn("-webkit-line-clamp:2", sonuc)
        self.assertIn("-webkit-line-clamp:4", sonuc)
