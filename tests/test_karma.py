"""Karma mod (video arka planı + yardımcı anlatıcı maskot) yerleşim ve animasyon testleri."""
import unittest

from uretim import anlatim


def _karma(sahneler, zamanlar, kelimeler, **ayar):
    return anlatim.html_yaz(sahneler, zamanlar, kelimeler, zamanlar[-1][0] + zamanlar[-1][1], False,
                            {"mod": "karma", "tema": "gece", **ayar})


class TestKarma(unittest.TestCase):
    def test_konusma_animasyonu_kelimelere_bagli(self):
        kelimeler = [("bir", 0.1, 0.4), ("iki", 0.5, 0.9), ("üç", 2.2, 2.6), ("dört", 2.7, 3.0)]
        ilk = anlatim.konusma_animasyonu(kelimeler, 0.0, 2.0)
        self.assertEqual(ilk, "konus-a .26s ease-out 0.10s, konus-b .26s ease-out 0.50s")
        ikinci = anlatim.konusma_animasyonu(kelimeler, 2.0, 1.5, poz_degisti=True)
        self.assertTrue(ikinci.startswith("poz-al "))
        self.assertIn("konus-a .26s ease-out 0.20s", ikinci)  # gecikme sahne başına göre
        self.assertEqual(anlatim.konusma_animasyonu([], 0, 2), "none")
        # Altyazı grupları (dict) da kabul edilir
        gruplar = [{"kelimeler": [{"w": "a", "bas": 0.3, "bit": 0.5}]}]
        self.assertEqual(anlatim.konusma_animasyonu(gruplar, 0, 1), "konus-a .26s ease-out 0.30s")

    def test_karma_maskotu_konusurken_ziplar(self):
        sahneler = [{"metin": "Bir iki.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "B"}, "_klip": "assets/klip_0.mp4"},
                    {"metin": "Üç.", "poz": "kutluyor", "kart": {"tur": "baslik", "yazi": "C"}, "_klip": "assets/klip_1.mp4"}]
        sayfa = _karma(sahneler, [(0, 1.5), (1.5, 1.5)], [("Bir", 0.1, 0.5), ("iki.", 0.6, 1.0), ("Üç.", 1.7, 2.2)])
        self.assertIn('style="animation:konus-a .26s ease-out 0.10s, konus-b .26s ease-out 0.60s"', sayfa)
        self.assertIn("poz-al .42s cubic-bezier(.3,1.4,.5,1) backwards, konus-a .26s ease-out 0.20s", sayfa)
        self.assertIn("@keyframes konus-a", sayfa)
        self.assertNotIn("infinite", sayfa)
        # Maskot modunda konuşma zıplaması eklenmez (nefes animasyonu korunur)
        maskot = anlatim.html_yaz(sahneler, [(0, 1.5), (1.5, 1.5)], [("Bir", 0.1, 0.5)], 3, False, {"mod": "maskot"})
        self.assertNotIn("konus-a .26s", maskot)

    def test_karma_maskotu_guvenli_alanda_ve_gecisli(self):
        import re
        sahne = {"metin": "Bir.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "B"}, "_klip": "assets/klip_0.mp4"}
        for konum in ("orta", "sag", "sol"):
            with self.subTest(konum=konum):
                sayfa = _karma([sahne, dict(sahne)], [(0, 1), (1, 1)], [], maskot_konum=konum)
                yer = anlatim.KARMA_MASKOT_YER[konum]
                self.assertIn(yer, sayfa)
                g = int(re.search(r"width:(\d+)px", yer)[1])
                alt = int(re.search(r"bottom:(\d+)px", yer)[1])
                sol = 540 - g // 2 if "left:50%" in yer else (int(re.search(r"left:(\d+)px", yer)[1]) if "left:" in yer
                                                            else 1080 - int(re.search(r"right:(\d+)px", yer)[1]) - g)
                # 9:16 güvenli alan: yatayda 120-888 px; alttaki açıklama/düğme bandının (~300 px) üstünde
                self.assertGreaterEqual(sol, 120)
                self.assertLessEqual(sol + g, 888)
                self.assertGreaterEqual(alt, 300)
        self.assertIn('class="clip sahne-klip" src="assets/klip_0.mp4"', sayfa)
        self.assertIn('class="clip sahne-klip gecis"', sayfa)  # yalnız ikinci sahneden itibaren
        self.assertNotIn("z-index:-1", sayfa)
        # Koyu altyazı kutusu yalnız 'kutu' stilinde; arka plansız stillerde bulanık kutu izi kalmaz
        self.assertIn(".karma.stil-kutu .altyazi span", sayfa)
        self.assertNotIn(".karma .altyazi span", sayfa)

    def test_blender_anlatici_seffaf_ve_video_fonlu(self):
        import uygulama
        senaryo = uygulama.senaryo_dogrula({"mod": "karma", "maskot": "maskot", "sahneler": [
            {"metin": "Bir.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "B"}, "motor": "blender", "blender_ayar": {"karakter_turu": "3d_robot"}}]})
        self.assertEqual(senaryo["sahneler"][0]["blender_ayar"]["arka_plan"], "seffaf")
        video = uygulama.senaryo_dogrula({"mod": "video", "maskot": "maskot", "sahneler": [
            {"metin": "Bir.", "motor": "blender", "blender_ayar": {"karakter_turu": "3d_robot"}}]})
        self.assertNotEqual(video["sahneler"][0]["blender_ayar"]["arka_plan"], "seffaf")  # saf Blender modu değişmez

        kart = {"tur": "baslik", "yazi": "B"}
        sahneler = [{"metin": "Bir.", "poz": "anlatiyor", "kart": kart, "_klip": "assets/klip_0.mp4", "_klip_motor": "mp4"},
                    {"metin": "İki.", "poz": "anlatiyor", "kart": kart, "_klip": "assets/klip_1.webm", "_klip_motor": "blender"},
                    {"metin": "Üç.", "poz": "anlatiyor", "kart": kart, "_klip": "assets/klip_2.mp4", "_klip_motor": "wan"}]
        sayfa = _karma(sahneler, [(0, 1), (1, 1), (2, 1)], [], maskot_konum="sol")
        self.assertIn('<video id="f1" class="clip sahne-klip arka-fon" src="assets/klip_0.mp4"', sayfa)
        self.assertIn('class="clip maskot-blender-sol"', sayfa)
        # 3B anlatıcıdan sonra 2B maskot yeniden girer (devam sınıfı almaz)
        self.assertRegex(sayfa, r'id="s2"[^>]*>.*?<div class="maskot" ')
        self.assertEqual(anlatim._yakin_arka_klip(sahneler[1:], 0), "assets/klip_2.mp4")  # önce yoksa sonraki


if __name__ == "__main__":
    unittest.main()
