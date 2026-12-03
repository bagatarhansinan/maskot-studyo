"""Faz 2 — yerel ve API altyapısı. Gerçek ağ isteği atılmaz: tüm bulut/LLM/TTS yolları sahte yanıtla."""
import base64
import io
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

import uygulama
from uretim import bulut_motor, kurgu, ortam_yonetim, ses
from uretim.donanim import profil_onerisi


class _Yanit(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http_hata(kod):
    return urllib.error.HTTPError("u", kod, "x", {}, io.BytesIO(b"{}"))


class TestBulutAdaptoru(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.hedef = os.path.join(self.d, "klip_0.mp4")
        self.indir = patch.object(bulut_motor, "_dosya_indir", side_effect=lambda url, h, headers=None: h)
        self.indir.start()
        self.addCleanup(self.indir.stop)

    def test_gorev_diske_yazilir_ve_yeniden_baslayinca_surdurulur(self):
        gonder = MagicMock(return_value={"id": "g1"})
        durumlar = iter([("bekle", None, None)])

        def sorgula_bekliyor(g):
            return next(durumlar, ("bekle", None, None))

        with patch.object(bulut_motor, "_bekle"), self.assertRaises(RuntimeError):
            bulut_motor._gorev_bekle(self.hedef, "imza1", gonder, sorgula_bekliyor, zaman_asimi=0.05)
        kayit = json.loads(open(os.path.join(self.d, bulut_motor.GOREV_DOSYA), encoding="utf-8").read())
        self.assertEqual(kayit["klip_0.mp4"]["gorev"], {"id": "g1"})  # zaman aşımında görev silinmez
        # Yeniden başlatma: aynı imza → gönderilmez, sorgulanır
        gonder2 = MagicMock()
        sonuc = bulut_motor._gorev_bekle(self.hedef, "imza1", gonder2, lambda g: ("bitti", "http://x/v.mp4", None))
        gonder2.assert_not_called()
        self.assertEqual(sonuc, self.hedef)
        self.assertFalse(os.path.exists(os.path.join(self.d, bulut_motor.GOREV_DOSYA)))

    def test_farkli_istem_yeni_gorev_acar_ve_hata_kaydi_siler(self):
        bulut_motor._gorev_yaz(self.hedef, {"imza": "eski", "gorev": {"id": "x"}})
        gonder = MagicMock(return_value={"id": "yeni"})
        with self.assertRaises(RuntimeError):
            bulut_motor._gorev_bekle(self.hedef, "baska", gonder, lambda g: ("hata", "olmadı", None))
        gonder.assert_called_once()
        self.assertFalse(os.path.exists(os.path.join(self.d, bulut_motor.GOREV_DOSYA)))

    def test_http_429_ve_get_5xx_uc_deneme_post_5xx_tekrarlanmaz(self):
        with patch.object(bulut_motor, "_bekle") as bekle, \
                patch("urllib.request.urlopen", side_effect=[_http_hata(429), _http_hata(503), _Yanit(b'{"ok": 1}')]):
            self.assertEqual(bulut_motor._http_json("https://x"), {"ok": 1})
        self.assertEqual([c.args[0] for c in bekle.call_args_list], [2, 4])  # üstel bekleme
        with patch.object(bulut_motor, "_bekle"), patch("urllib.request.urlopen", side_effect=[_http_hata(500)]) as u:
            with self.assertRaises(RuntimeError):
                bulut_motor._http_json("https://x", method="POST", body={})
        self.assertEqual(u.call_count, 1)  # ödenmiş görev iki kez açılmasın
        with patch.object(bulut_motor, "_bekle"), patch("urllib.request.urlopen", side_effect=[_http_hata(429)] * 3) as u:
            with self.assertRaises(RuntimeError):
                bulut_motor._http_json("https://x")
        self.assertEqual(u.call_count, 3)

    def test_fal_akisi_sahte_yanitla_ve_harcama_kaydi(self):
        yanitlar = {
            "https://queue.fal.run/fal-ai/bytedance/seedance/v1.5/pro/text-to-video": {"status_url": "S", "response_url": "R"},
            "S": {"status": "COMPLETED"},
            "R": {"video": {"url": "http://cdn/v.mp4"}},
        }
        harcama = os.path.join(self.d, "h.json")
        with patch.object(bulut_motor, "anahtar_oku", return_value="sahte"), \
                patch.object(bulut_motor, "studyo_ayar_oku", return_value={}), \
                patch.object(bulut_motor, "HARCAMA_YOL", harcama), \
                patch.object(bulut_motor.harcama_ekle, "__defaults__", (harcama,)), \
                patch.object(bulut_motor, "_http_json", side_effect=lambda url, **k: yanitlar[url]):
            self.assertEqual(bulut_motor.bulut_video_uret("fal_seedance2", "deniz", self.hedef, sure_sn=5), self.hedef)
            bulut_motor.harcama_ekle(0.5, harcama)
        ay = json.loads(open(harcama, encoding="utf-8").read())[time.strftime("%Y-%m")]
        self.assertEqual(ay["is_sayisi"], 2)
        self.assertAlmostEqual(ay["tahmini_usd"], 0.6 + 0.5)
        self.assertEqual(bulut_motor.bu_ay_harcama(harcama)["is_sayisi"], 2)

    def test_bulut_kapaliyken_istek_atilmaz(self):
        with patch.object(bulut_motor, "studyo_ayar_oku", return_value={"bulut_kapali": "1"}), \
                patch.object(bulut_motor, "_http_json") as h:
            with self.assertRaises(RuntimeError):
                bulut_motor.bulut_video_uret("fal_kling", "x", self.hedef)
        h.assert_not_called()

    def test_kling_ve_byteplus_dogrudan_kaldirildi_fiyat_tarihi_var(self):
        self.assertNotIn("kling_direct", bulut_motor.BULUT_MOTORLAR)
        self.assertNotIn("byteplus_seedance", bulut_motor.BULUT_MOTORLAR)
        self.assertIn("fal_kling", bulut_motor.BULUT_MOTORLAR)
        self.assertTrue(all("dogrulama_tarihi" in m for m in bulut_motor.BULUT_MOTORLAR.values()))


class TestGeminiSes(unittest.TestCase):
    def test_gemini_ses_interactions_yaniti_coz(self):
        tampon = io.BytesIO()
        sf.write(tampon, np.zeros(2400, dtype=np.float32), 24000, format="WAV", subtype="PCM_16")
        yanit = {"steps": [{"type": "model_output", "content": [
            {"type": "audio", "data": base64.b64encode(tampon.getvalue()).decode()}]}]}
        istekler = []

        def sahte(req):
            istekler.append(json.loads(req.data))
            return json.dumps(yanit).encode()

        wav = ses.GeminiSes("anahtar", istek=sahte).generate(text="Merhaba", cfg_value=2.0, reference_wav_path="x.wav")
        self.assertEqual(len(wav), 2400)
        self.assertEqual(istekler[0]["model"], ses.GEMINI_TTS_MODEL)
        self.assertEqual(istekler[0]["response_format"], {"type": "audio"})
        with self.assertRaises(RuntimeError):
            ses.GeminiSes("a", istek=lambda r: b'{"steps": []}').generate(text="x")

    def test_ses_uret_gemini_ile_ayni_cikti_bicimi(self):
        with tempfile.TemporaryDirectory() as d, \
                patch("uretim.ayarlar.anahtar_oku", return_value="sahte"), \
                patch.object(ses.GeminiSes, "generate", return_value=np.full(24000, 0.1, dtype=np.float32)):
            sonuc = ses.ses_uret("Bir.\n\nİki.", os.path.join(d, "a.wav"), motor="gemini", parca_klasor=os.path.join(d, "p"))
        self.assertEqual(sonuc["motor"], "gemini")
        self.assertEqual(sonuc["parca_sayisi"], 2)
        self.assertEqual(sonuc["ornekleme_hizi"], 24000)

    def test_ses_motoru_secimi_bulut_kapaliysa_yerel(self):
        with patch("uretim.ayarlar.studyo_ayar_oku", return_value={"ses_motoru": "gemini"}):
            self.assertEqual(ses.ses_motoru_sec(), "gemini")
        with patch("uretim.ayarlar.studyo_ayar_oku", return_value={"ses_motoru": "gemini", "bulut_kapali": "1"}):
            self.assertEqual(ses.ses_motoru_sec(), "voxcpm")

    def test_bulut_profili_gemini_ses_ve_ollama_modeli(self):
        self.assertEqual(profil_onerisi("Bulut", 0, {}, {})["ses"], "gemini")
        o = profil_onerisi("Yerel", 8, {}, {}, ["llama3.2:3b"])
        self.assertEqual((o["ses"], o["saglayici"], o["llm_model"]), ("voxcpm", "Ollama", "llama3.2:3b"))


class TestLlmDayaniklilik(unittest.TestCase):
    def test_gecici_hata(self):
        self.assertTrue(kurgu.gecici_hata_mi(TimeoutError()))
        self.assertTrue(kurgu.gecici_hata_mi(RuntimeError("HTTP 503 Service Unavailable")))
        self.assertFalse(kurgu.gecici_hata_mi(RuntimeError("401 yetkisiz")))
        self.assertFalse(kurgu.gecici_hata_mi(ValueError("JSON bozuk, 1500 karakter")))

    def test_birincil_bir_kez_yeniden_denenir_sonra_yedek_sonra_sablon(self):
        cagrilar = []

        def cagir(sag, model):
            cagrilar.append(sag)
            if sag == "Sablon":
                return "sablon"
            raise RuntimeError("HTTP 503")

        sonuc, kullanilan, hatalar = kurgu.dayanikli_cagir([("Gemini", None), ("Ollama", None), ("Sablon", None)], cagir)
        self.assertEqual((sonuc, kullanilan), ("sablon", "Sablon"))
        self.assertEqual(cagrilar, ["Gemini", "Gemini", "Ollama", "Sablon"])
        self.assertEqual(len(hatalar), 3)

    def test_kalici_hatada_yeniden_denenmez(self):
        cagrilar = []

        def cagir(sag, model):
            cagrilar.append(sag)
            if sag == "Gemini":
                raise RuntimeError("401")
            return "ok"

        self.assertEqual(kurgu.dayanikli_cagir([("Gemini", None), ("Claude", None)], cagir)[1], "Claude")
        self.assertEqual(cagrilar, ["Gemini", "Claude"])

    def test_ollama_models_yoklamasi(self):
        with patch("urllib.request.urlopen", return_value=_Yanit(b'{"data": [{"id": "qwen2.5:7b"}, {"id": "llama3"}]}')) as u:
            self.assertEqual(kurgu.ollama_modelleri(), ["qwen2.5:7b", "llama3"])
        self.assertTrue(u.call_args.args[0].endswith("/v1/models"))
        self.assertEqual(u.call_args.kwargs["timeout"], 1.0)
        with patch("urllib.request.urlopen", side_effect=OSError("kapalı")):
            self.assertEqual(kurgu.ollama_modelleri(), [])
            self.assertIsNone(kurgu.ollama_modeli())

    def test_api_kurgu_birincil_coker_sablona_duser(self):
        c = TestClient(uygulama.app)
        bilgi = c.get("/api/bilgi").json()
        gercek = kurgu.kurgu_uret

        def sahte(konu, pozlar, sayi, sag, **k):
            if sag == "Ollama":
                raise TimeoutError("timed out")
            return gercek(konu, pozlar, sayi, sag, **k)

        with patch.object(kurgu, "kurgu_uret", side_effect=sahte), \
                patch.object(kurgu, "ollama_modeli", return_value="qwen2.5:7b"), \
                patch("uretim.ayarlar.studyo_ayar_oku", return_value={"yedek_saglayici": ""}):
            r = c.post("/api/kurgu", json={"konu": "Arılar", "saglayici": "Ollama", "motor": "blender", "mod": "maskot",
                                           "maskot": bilgi["maskotlar"][0]["klasor"]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["saglayici"], "Sablon")
        self.assertIn("yanıt vermedi", r.json()["yedek_notu"])


class TestButce(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(uygulama.app)
        bilgi = self.c.get("/api/bilgi").json()
        self.govde = {
            "mod": "video", "varsayilan_motor": "fal_seedance2", "maskot": bilgi["maskotlar"][0]["klasor"],
            "konu": "Bütçe", "ses": bilgi["sesler"][0]["etiket"],
            "sahneler": [{"metin": "Bu sahne bulutta üretilecek kısa bir test cümlesidir.", "poz": "anlatiyor", "motor": "fal_seedance2"}],
        }

    def test_plan_butce_asimi_imza_maliyeti_icerir_ve_bulut_kapali_engel(self):
        with patch("uretim.ayarlar.studyo_ayar_oku", return_value={"butce_ust_usd": "0.01"}):
            p1 = self.c.post("/api/plan", json=self.govde).json()
        self.assertTrue(p1["butce_asimi"])
        with patch("uretim.ayarlar.studyo_ayar_oku", return_value={"bulut_kapali": "1"}):
            p2 = self.c.post("/api/plan", json=self.govde).json()
        self.assertTrue(any("Bulut üretimi" in e for e in p2["engeller"]))
        with patch.object(uygulama, "tahmini_maliyet_usd", return_value=9.0):
            p3 = self.c.post("/api/plan", json=self.govde).json()
        self.assertNotEqual(p3["plan_imza"], self.c.post("/api/plan", json=self.govde).json()["plan_imza"])

    def test_uret_butce_asiminda_409_onayla_baslar(self):
        sahte_plan = {"engeller": [], "plan_imza": "i", "butce_asimi": True, "toplam_maliyet_usd": 3.0, "butce_ust_usd": 1.0,
                      "islem_turu": "yeni", "proje_klasor": None, "yeniden_dene_sahne": None, "asama_plani": []}
        with patch.object(uygulama, "uretim_plani_olustur", return_value=sahte_plan), \
                patch.object(uygulama, "is_baslat", return_value={"id": "x"}) as ib, \
                patch.object(uygulama, "_video_uret"):
            r = self.c.post("/api/uret", json=self.govde)
            self.assertEqual(r.status_code, 409)
            self.assertTrue(r.json()["butce_asimi"])
            ib.assert_not_called()
            r2 = self.c.post("/api/uret", json={**self.govde, "butce_onay": True})
        self.assertEqual(r2.status_code, 200)
        ib.assert_called_once()


class TestIndirmeYoneticisi(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.manifest = patch.dict(ortam_yonetim.INDIRME_MANIFEST, {"deneme": {
            "ad": "Deneme", "repo": "x/y", "boyut_gb": 1e-6, "min_vram_gb": 0, "secenek": {"local_dir": self.d}}})
        self.manifest.start()
        self.addCleanup(self.manifest.stop)
        self.log = MagicMock()
        self.log.is_ = {"id": "is1"}

    def test_izinli_liste_disi_reddedilir_ve_on_kontrol(self):
        with self.assertRaises(ValueError):
            ortam_yonetim.indirme_on_kontrol("rastgele/depo")
        o = ortam_yonetim.indirme_on_kontrol("deneme")
        self.assertTrue(o["yer_yetiyor"])
        self.assertEqual(TestClient(uygulama.app).get("/api/ortam/indir/yok").status_code, 400)
        for k in ("flux", "wan", "fastwan", "acestep"):
            self.assertIn(k, ortam_yonetim.INDIRME_MANIFEST)
        self.assertIn("snapshot_download", " ".join(ortam_yonetim.indirme_komutu("wan")))

    def test_kucuk_dosya_indirme_ilerleme_yazar(self):
        hedef = os.path.join(self.d, "a.bin")
        komut = [sys.executable, "-c", f"import time; open(r'{hedef}','wb').write(b'x'*2048); time.sleep(0.3)"]
        sonuc = ortam_yonetim.indirme_calistir("deneme", self.log, komut=komut, aralik=0.05)
        self.assertEqual(sonuc["id"], "deneme")
        self.assertTrue(self.log.guncelle.called)
        self.assertIn("GB indi", self.log.guncelle.call_args.kwargs["asama_aciklama"])

    def test_iptal_sureci_durdurur(self):
        import threading
        komut = [sys.executable, "-c", "import time; time.sleep(30)"]
        isler = {"is1": self.log.is_}
        threading.Timer(0.3, lambda: ortam_yonetim.indirme_iptal("is1", isler)).start()
        t0 = time.time()
        with self.assertRaises(ortam_yonetim.IndirmeIptal):
            ortam_yonetim.indirme_calistir("deneme", self.log, komut=komut, aralik=0.05)
        self.assertLess(time.time() - t0, 10)
        self.assertFalse(ortam_yonetim.indirme_iptal("is1", isler))  # artık süren yok


if __name__ == "__main__":
    unittest.main()
