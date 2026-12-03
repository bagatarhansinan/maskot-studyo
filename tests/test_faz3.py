"""Faz 3 — büyüme özellikleri + Faz 2'den kalan iki hata. Gerçek LLM/TTS/ağ isteği yok; hepsi sahte."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama
from uretim import anlatim, buyume, kurgu, ortam_yonetim

POZLAR = ["anlatiyor", "saskin", "selam", "dusunuyor", "kutluyor"]


class TestFaz2Hatalari(unittest.TestCase):
    def test_ses_onbellegi_motoru_ayirt_eder_voxcpm_eski_biciminde(self):
        vox = anlatim.ses_parca_parmak_izi("Merhaba.", "ses.wav", "voxcpm")
        self.assertEqual(vox, anlatim._parmak_izi({"metin": "Merhaba.", "ses": "ses.wav"}))  # eski önbellekler geçerli
        self.assertNotEqual(vox, anlatim.ses_parca_parmak_izi("Merhaba.", "ses.wav", "gemini"))

    def test_ses_motoru_bulut_kapaliysa_yerel(self):
        with patch("uretim.ayarlar.studyo_ayar_oku", return_value={"ses_motoru": "gemini", "bulut_kapali": "1"}):
            self.assertEqual(anlatim._ses_motoru(), "voxcpm")
        with patch("uretim.ayarlar.studyo_ayar_oku", return_value={"ses_motoru": "gemini"}):
            self.assertEqual(anlatim._ses_motoru(), "gemini")

    def test_acestep_kodu_sabit_surume_klonlanir(self):
        with tempfile.TemporaryDirectory() as d:
            kok = os.path.join(d, "ACE-Step-1.5")
            calisan = []
            with patch.object(ortam_yonetim, "ACE_KOK", kok), patch("shutil.which", return_value=None):
                komutlar = ortam_yonetim.acestep_kod_hazirla(calistir=calisan.append)
                self.assertEqual(komutlar[0], ["git", "clone", ortam_yonetim.ACE_GIT_URL, kok])
                self.assertEqual(komutlar[-1][-1], ortam_yonetim.ACE_GIT_SURUM)
                # ağırlık önce inmişse (yalnız checkpoints/) boş olmayan klasöre init+fetch
                os.makedirs(os.path.join(kok, "checkpoints"))
                komutlar = ortam_yonetim.acestep_kod_hazirla(calistir=calisan.append)
                self.assertEqual(komutlar[0][-1], "init")
                os.makedirs(os.path.join(kok, "acestep"))
                self.assertEqual(ortam_yonetim.acestep_kod_hazirla(calistir=calisan.append), [])  # kurulu: dokunma
        self.assertIn("acestep_kod_hazirla", " ".join(ortam_yonetim.indirme_komutu("acestep")))
        self.assertNotIn("acestep_kod_hazirla", " ".join(ortam_yonetim.indirme_komutu("whisper")))

    def test_rhubarb_istege_bagli_zip_bileseni(self):
        k = ortam_yonetim.indirme_komutu("rhubarb")
        self.assertTrue(k[3].startswith("https://github.com/DanielSWolf/rhubarb-lip-sync/"))
        self.assertIn("'..' not in", k[2])  # zip yol kaçışı denetimi
        self.assertTrue(ortam_yonetim.indirme_hedef_klasoru("rhubarb").as_posix().endswith("motorlar/rhubarb"))


class TestSablon(unittest.TestCase):
    def test_her_sablon_iskeleti_gecerli_kurgu(self):
        for sid in buyume.SABLONLAR:
            t = kurgu.kurgu_uret("Arılar", POZLAR, saglayici="Sablon", sablon=sid, hedef_sure_sn=45)
            self.assertGreaterEqual(len(t["sahneler"]), 3, sid)
            for s in t["sahneler"]:
                anlatim.kart_coz(s["kart_turu"], s["kart_icerigi"])
        bes = kurgu.kurgu_uret("Arılar", POZLAR, saglayici="Sablon", sablon="bes_bilgi")
        self.assertEqual(sum(s["kart_turu"] == "sayi" for s in bes["sahneler"]), 5)

    def test_llm_istemine_sablon_girer(self):
        istekler = []

        def sahte(sag, istek, sema_, **k):
            istekler.append(istek)
            return {"baslik": "x", "muzik_tarifi": "y", "sahneler": [{"metin": "Bir. İki.", "poz": "anlatiyor",
                                                                     "kart_turu": "baslik", "kart_icerigi": "x"}]}
        with patch.object(kurgu, "llm_cagir", side_effect=sahte):
            kurgu.kurgu_uret("Arılar", POZLAR, saglayici="Gemini", sablon="efsane_gercek")
        self.assertIn("Efsane mi gerçek mi?", istekler[0])

    def test_api_kurgu_sablonla_anahtarsiz(self):
        c = TestClient(uygulama.app)
        maskot = c.get("/api/bilgi").json()["maskotlar"][0]["klasor"]
        with patch.object(kurgu, "anahtar_oku", return_value=None), patch.object(kurgu, "ollama_modeli", return_value=None):
            r = c.post("/api/kurgu", json={"konu": "Kahve", "maskot": maskot, "saglayici": "Gemini",
                                           "sablon": "nasil_yapilir", "hedef_sure_sn": 40})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(any(s["kart"]["tur"] == "adimlar" for s in r.json()["sahneler"]))


class TestKancaVeKomut(unittest.TestCase):
    def test_kanca_puani(self):
        guclu = buyume.kanca_puani("Kahve aslında beynini nasıl kandırıyor?")
        zayif = buyume.kanca_puani("Merhaba arkadaşlar, bugün kahveden bahsedeceğiz ve uzun uzun konuşacağız tamam mı.")
        self.assertGreater(guclu["puan"], zayif["puan"])
        self.assertEqual(guclu["etiket"], "Güçlü")
        self.assertTrue(zayif["oneriler"])

    def test_api_kanca_llmsiz_ve_sahte_llm(self):
        c = TestClient(uygulama.app)
        with patch.object(uygulama, "_llm_hazir", return_value=None):
            r = c.post("/api/kanca", json={"metin": "Merhaba, bugün kahve.", "konu": "Kahve", "alternatif": True}).json()
        self.assertEqual((r["kaynak"], len(r["alternatifler"])), ("kural", 3))
        with patch.object(uygulama, "_llm_hazir", return_value=("Gemini", None)), \
                patch.object(kurgu, "llm_cagir", return_value={"kancalar": ["Bir?", "İki!", "Üç."]}):
            r = c.post("/api/kanca", json={"metin": "x", "konu": "Kahve", "alternatif": True}).json()
        self.assertEqual(r["kaynak"], "Gemini")
        self.assertEqual({a["metin"] for a in r["alternatifler"]}, {"Bir?", "İki!", "Üç."})

    def test_komut_kurallari(self):
        s = [{"metin": f"Sahne {i}. Uzun ikinci cümle burada."} for i in range(1, 5)]
        yeni, _ = buyume.komut_kural(s, "3. sahneyi kısalt")
        self.assertEqual(yeni[2]["metin"], "Sahne 3.")
        yeni, _ = buyume.komut_kural(s, "ikinci sahneyi sil")
        self.assertEqual([x["metin"][:7] for x in yeni], ["Sahne 1", "Sahne 3", "Sahne 4"])
        yeni, _ = buyume.komut_kural(s, "4. sahneyi başa taşı")
        self.assertEqual(yeni[0]["metin"][:7], "Sahne 4")
        yeni, _ = buyume.komut_kural(s, "1. sahneyi 3. sıraya taşı")
        self.assertEqual(yeni[2]["metin"][:7], "Sahne 1")
        with self.assertRaises(ValueError):
            buyume.komut_kural(s, "9. sahneyi sil")
        with self.assertRaises(ValueError):
            buyume.komut_kural([{"metin": "Kısa."}, {"metin": "İki."}], "1. sahneyi kısalt")
        self.assertIsNone(buyume.komut_kural(s, "2. sahneyi daha esprili yap")[0])

    def test_api_komut_serbest_komut_llm_ile_kuralsiz_400(self):
        c = TestClient(uygulama.app)
        sahneler = [{"metin": "Bir.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "x"}}]
        with patch.object(uygulama, "_llm_hazir", return_value=None):
            self.assertEqual(c.post("/api/komut", json={"komut": "1. sahneyi esprili yap", "sahneler": sahneler}).status_code, 400)
        cevap = {"baslik": "", "muzik_tarifi": "", "sahneler": [{"metin": "Şaka gibi bir.", "poz": "anlatiyor",
                                                                  "kart_turu": "vurgu", "kart_icerigi": "Ha | *ha*"}]}
        with patch.object(uygulama, "_llm_hazir", return_value=("Gemini", None)), \
                patch.object(kurgu, "llm_cagir", return_value=cevap):
            r = c.post("/api/komut", json={"komut": "1. sahneyi esprili yap", "sahneler": sahneler}).json()
        self.assertEqual(r["sahneler"][0]["metin"], "Şaka gibi bir.")
        self.assertEqual(r["sahneler"][0]["kart"]["tur"], "vurgu")


class TestEmojiSfxMarka(unittest.TestCase):
    def test_emoji_bul_kisa_kok_tam_eslesir(self):
        self.assertEqual(buyume.emoji_bul("Kahveyi"), "☕")
        self.assertEqual(buyume.emoji_bul("ay"), "🌙")
        self.assertIsNone(buyume.emoji_bul("aynı"))

    def test_html_emoji_sfx_ve_marka_kiti(self):
        kelimeler = [("Kahve", 0.0, 0.4), ("çok", 0.4, 0.8), ("güzel.", 0.8, 1.2), ("Uzay", 2.0, 2.4), ("bekliyor.", 2.4, 2.9)]
        sahneler = [{"metin": "Kahve çok güzel.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "x"}},
                    {"metin": "Uzay bekliyor.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "y"}}]
        kit = {"renk": "#123456", "logo": "x.png", "yazi_tipi": "georgia", "giris": "Merhaba", "cikis": "Takip et"}
        h = anlatim.html_yaz(sahneler, [(0.0, 1.8), (1.8, 2.0)], kelimeler, 4.0, False,
                             {"altyazi_stil": "emoji", "_sfx_hazir": True, "marka_kit": kit, "marka_yazi": "@x"})
        self.assertIn('class="emo"', h)
        self.assertIn("☕", h)
        self.assertIn("sfx_whoosh.wav", h)
        self.assertIn("NotoEmoji.ttf", h)
        self.assertIn("--kirmizi:#123456", h)
        self.assertIn("marka-giris", h)
        self.assertIn("marka-cikis", h)
        self.assertNotIn("marka-filigran\"", h)
        duz = anlatim.html_yaz(sahneler, [(0.0, 1.8), (1.8, 2.0)], kelimeler, 4.0, False, {})
        self.assertNotIn('class="emo"', duz)
        self.assertNotIn("sfx_", duz)

    def test_sfx_zamanlari_ve_komut(self):
        gruplar = [{"bas": 0.1, "kelimeler": [{"w": "kahve"}]}, {"bas": 2.0, "kelimeler": [{"w": "deneme"}]}]
        olaylar = buyume.sfx_zamanlari([(0.0, 2.0), (2.0, 2.0)], gruplar)
        self.assertEqual([a for a, _ in olaylar], ["pop", "whoosh"])
        self.assertIn("anoisesrc", " ".join(buyume.sfx_komutu("ffmpeg", "whoosh", "a.wav")))

    def test_marka_kiti_kaydet_dogrula_sil(self):
        with tempfile.TemporaryDirectory() as d, patch.object(buyume, "MARKA_DOSYA", os.path.join(d, "kitler.json")):
            with self.assertRaises(ValueError):
                buyume.marka_kit_kaydet({"ad": "A", "renk": "kirmizi"})
            with self.assertRaises(ValueError):
                buyume.marka_kit_kaydet({"ad": "A", "logo": "C:/Windows/notepad.exe"})
            kit = buyume.marka_kit_kaydet({"ad": "Kanalım", "renk": "#AA0000", "yazi_tipi": "yok"})
            self.assertEqual(kit["yazi_tipi"], "varsayilan")
            self.assertEqual(buyume.marka_kit_bul(kit["id"])["ad"], "Kanalım")
            self.assertTrue(buyume.marka_kit_sil(kit["id"]))
            self.assertIsNone(buyume.marka_kit_bul(kit["id"]))


class TestRhubarbVeShorts(unittest.TestCase):
    def test_vizem_kareleri(self):
        js = {"mouthCues": [{"start": 0.0, "end": 0.5, "value": "X"}, {"start": 0.5, "end": 1.0, "value": "D"}]}
        k = buyume.vizem_kareleri(js, fps=10, sure=1.0)
        self.assertEqual(len(k), 10)
        self.assertEqual(k[0], list(buyume.VIZEM_OLCEK["X"]))
        self.assertEqual(k[7], list(buyume.VIZEM_OLCEK["D"]))

    def test_rhubarb_yoksa_genlik_yontemi(self):
        with patch.object(buyume, "rhubarb_yolu", return_value=None):
            self.assertIsNone(buyume.rhubarb_vizemleri("a.wav", 0, 1))

    def test_shorts_an_secimi(self):
        kelimeler = []
        t = 0.0
        for i in range(60):  # 60 cümle x ~2 sn
            metin = ["Bu", "sıradan", "bir", "cümle."] if i not in (30, 31) else ["Neden", "yüzde", "doksan?", "İnanılmaz!"]
            for w in metin:
                kelimeler.append((w, t, t + 0.4))
                t += 0.5
        cumleler = buyume.cumlelere_bol(kelimeler)
        self.assertEqual(len(cumleler), 62)  # "doksan?" ve "İnanılmaz!" ayrı cümle
        an = buyume.en_iyi_anlar(cumleler, adet=2)
        self.assertEqual(len(an), 2)
        self.assertTrue(all(30 <= a["bit"] - a["bas"] <= 60 for a in an))
        self.assertTrue(an[0]["bit"] <= an[1]["bas"])
        self.assertTrue(any(a["bas"] <= 60 <= a["bit"] for a in an))  # soru/ünlem içeren an seçildi
        k = buyume.kirp_komutu("ffmpeg", "in.mp4", 1, 31, "s.ass", "o.mp4")
        self.assertIn("crop=1080:1920", " ".join(k))


class TestKuyruk(unittest.TestCase):
    def test_konu_ayiklama_csv_ve_satir(self):
        self.assertEqual(buyume.konulari_ayikla("konu,not\nArılar,x\n\"Kahve, çay\",y\nArılar\n"), ["Arılar", "Kahve, çay"])
        self.assertEqual(len(buyume.aynisindan_konular("Arılar")), 10)

    def test_yeniden_baslangicta_yarim_oge_bekliyor_olur(self):
        k = buyume.kuyruk_olustur(["a", "b"], {})
        k["ogeler"][0].update(durum="calisiyor", is_id="x")
        self.assertEqual(buyume.kuyruk_yeniden_baslangic(k)["ogeler"][0]["durum"], "bekliyor")

    def test_isci_sirayla_uretir_kalici_ve_iptal(self):
        with tempfile.TemporaryDirectory() as d, patch.object(buyume, "KUYRUK_DOSYA", os.path.join(d, "k.json")):
            buyume.kuyruk_yaz(buyume.kuyruk_olustur(["Arılar", "Kahve"], {"kurgu": {"maskot": "maskot"}, "uret": {}}))
            sira = []

            def sahte_uret(g):
                sira.append(g["konu"])
                is_id = f"is{len(sira)}"
                uygulama.ISLER[is_id] = {"durum": "bitti", "sonuc": {"video": f"/v{len(sira)}.mp4"}}
                return {"id": is_id}
            with patch.object(uygulama, "kurgu_tasarla", return_value={"sahneler": [{"metin": "x"}]}), \
                    patch.object(uygulama, "uret", side_effect=sahte_uret):
                uygulama._KUYRUK["iptal"].clear()
                uygulama._kuyruk_isci(bekle=0.01)
            k = buyume.kuyruk_oku()
            self.assertEqual(sira, ["Arılar", "Kahve"])
            self.assertEqual(k["durum"], "bitti")
            self.assertEqual([o["video"] for o in k["ogeler"]], ["/v1.mp4", "/v2.mp4"])
            c = TestClient(uygulama.app)
            buyume.kuyruk_yaz(buyume.kuyruk_olustur(["X", "Y"], {}))
            with patch.object(uygulama, "kuyruk_isci_baslat"):
                self.assertEqual(c.post("/api/kuyruk", json={"konular": "Z"}).status_code, 409)
                r = c.post("/api/kuyruk/iptal").json()
                self.assertEqual({o["durum"] for o in r["ogeler"]}, {"iptal"})
                self.assertEqual(c.post("/api/kuyruk/devam").json()["durum"], "calisiyor")
            uygulama._KUYRUK["iptal"].clear()


if __name__ == "__main__":
    unittest.main()
