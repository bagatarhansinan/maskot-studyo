import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama


class TestKurguAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(uygulama.app)
        self.maskot = uygulama.maskotlar()[0]
        self.payload = {"konu": "Arılar", "maskot": self.maskot["klasor"],
                        "saglayici": "Gemini", "sahne_sayisi": 4}

    @patch("uygulama.kurgu.ollama_modeli", return_value=None)
    @patch("uygulama.kurgu.anahtar_oku", return_value=None, create=True)
    def test_eksik_anahtar(self, _anahtar, _ollama):
        # Faz 0: anahtar yoksa 409 yerine anahtarsız şablona düşülür
        r = self.client.post("/api/kurgu", json=self.payload)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["saglayici"], "Sablon")

    def test_bilinmeyen_saglayici(self):
        response = self.client.post("/api/kurgu", json=dict(self.payload, saglayici="Bilinmiyor"))
        self.assertEqual(response.status_code, 422)

    def test_yapay_zeka_turkce_yazimi_yeniden_duzeltir(self):
        ilk = {"baslik": "Ucretsiz", "sahneler": [{"metin": "Hic para yok.", "poz": "anlatiyor",
               "kart_turu": "baslik", "kart_icerigi": "Sifir lira"}]}
        ikinci = {"baslik": "Ücretsiz", "sahneler": [{"metin": "Hiç para yok.", "poz": "anlatiyor",
                  "kart_turu": "baslik", "kart_icerigi": "Sıfır lira"}]}
        with patch("uretim.kurgu._gemini", side_effect=[ilk, ikinci]) as model:
            sonuc = uygulama.kurgu.kurgu_uret("Bütçe", ["anlatiyor"], saglayici="Gemini")
        self.assertEqual(sonuc, {**ikinci, "muzik_tarifi": ""})
        self.assertIn("Şüpheli kelimeler", model.call_args.args[0])

    def test_sayi_verilmezse_modelin_sahneleri_korunur(self):
        payload = {k: v for k, v in self.payload.items() if k != "sahne_sayisi"}
        payload["hedef_sure_sn"] = 180
        poz = self.maskot["pozlar"][0]["ad"]
        taslak = {"baslik": "Arılar", "sahneler": [
            {"metin": f"Sahne {i}", "poz": poz, "kart_turu": "baslik", "kart_icerigi": "Arılar"}
            for i in range(35)
        ]}
        with patch("uygulama.kurgu.anahtar_oku", return_value="test"), \
             patch("uygulama.kurgu.kurgu_uret", return_value=taslak) as uret:
            response = self.client.post("/api/kurgu", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["sahneler"]), 35)
        self.assertIsNone(uret.call_args.args[2])
        self.assertEqual(uret.call_args.kwargs["hedef_sure_sn"], 180)

    def test_noktalama_icin_modelden_duzeltme_ister(self):
        sahne = {"metin": "Peki bu nasıl olur", "poz": "anlatiyor", "kart_turu": "baslik",
                 "kart_icerigi": "Arıların dansı"}
        ilk = {"baslik": "Arılar", "sahneler": [sahne]}
        ikinci = {**ilk, "sahneler": [{**sahne, "metin": "Peki, bu nasıl olur?"}]}
        with patch("uretim.kurgu._gemini", side_effect=[ilk, ikinci]) as model:
            sonuc = uygulama.kurgu.kurgu_uret("Arılar", ["anlatiyor"], saglayici="Gemini")
        self.assertEqual(sonuc["sahneler"], ikinci["sahneler"])
        self.assertIn("noktalama", model.call_args.args[0].lower())

    def test_noktalama_duzeltmesi_yanit_vermezse_cumleleri_kapatir(self):
        ilk = {"baslik": "Arılar", "sahneler": [
            {"metin": metin, "poz": "anlatiyor", "kart_turu": "baslik", "kart_icerigi": "Arıların dansı"}
            for metin in ("Dönüyor ,sonra duruyor,", "Bu bir dans mı", "Bu ilginç !")
        ]}
        with patch("uretim.kurgu._gemini", side_effect=[ilk, RuntimeError("bağlantı")]):
            sonuc = uygulama.kurgu.kurgu_uret("Arılar", ["anlatiyor"], saglayici="Gemini")
        self.assertEqual([s["metin"] for s in sonuc["sahneler"]],
                         ["Dönüyor, sonra duruyor.", "Bu bir dans mı?", "Bu ilginç!"])
        self.assertEqual(sonuc["sahneler"][0]["kart_icerigi"], "Arıların dansı")

    def test_istek_anahtari_kayitli_anahtar_olmadan_kullanilir(self):
        poz = self.maskot["pozlar"][0]["ad"]
        taslak = {"baslik": "Arılar", "sahneler": [{"metin": "Arılar iz sürer.",
                  "poz": poz, "kart_turu": "baslik", "kart_icerigi": "Arılar"}]}
        with patch("uygulama.kurgu.anahtar_oku", return_value=None), \
             patch("uygulama.kurgu.kurgu_uret", return_value=taslak) as uret:
            response = self.client.post("/api/kurgu", json=self.payload,
                                        headers={"X-Kurgu-Anahtari": "test-key"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(uret.call_args.kwargs["api_anahtari"], "test-key")
        self.assertNotIn("test-key", response.text)

    def test_taslak_duzenleyici_biciminde(self):
        poz = self.maskot["pozlar"][0]["ad"]
        veri = {"baslik": "Arılar", "sahneler": [
            {"metin": "Arılar birlikte karar verir.", "poz": poz,
             "kart_turu": "liste", "kart_icerigi": "Nasıl? | Keşif | Seçim"}
        ]}
        with patch("uygulama.kurgu.anahtar_oku", return_value="test"), \
             patch("uygulama.kurgu.kurgu_uret", return_value=veri):
            response = self.client.post("/api/kurgu", json=self.payload)
        self.assertEqual(response.status_code, 200, response.text)
        sahne = response.json()["sahneler"][0]
        self.assertEqual(sahne["poz"], poz)
        self.assertEqual(sahne["kart"]["maddeler"], ["Keşif", "Seçim"])
