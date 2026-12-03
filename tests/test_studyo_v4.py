"""Faz 1-5 kapsamlı testleri: Ayarlar, Projeler, Evrensel LLM, Bulut Video API, Depolama/Güncelleme, En-Boy/Stil/Marka."""
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import uygulama
from uretim import anlatim, ayarlar, bulut_motor, kurgu, ortam_yonetim
from uretim.ortak import hf_hub_yolu, surum_oku


class TestStudyoV4(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(uygulama.app)

    def test_1_ayarlar_maskeleme_ve_atomik_env(self):
        with tempfile.TemporaryDirectory() as d:
            env_yol = os.path.join(d, ".env")
            ayar_yol = os.path.join(d, "ayar.json")
            with open(env_yol, "w", encoding="utf-8") as f:
                f.write("# kullanici notu\nOZEL_BILINMEYEN=korunmali\n")
            ayarlar.env_guncelle({"FAL_KEY": "fal_test_secret_123456"}, env_yol=env_yol)
            ozet = ayarlar.guvenli_ayar_ozeti(env_yol=env_yol, ayar_yol=ayar_yol)
            self.assertTrue(ozet["anahtarlar"]["FAL_KEY"]["tanimli"])
            # Ham sır asla dönmemeli
            self.assertNotIn("fal_test_secret_123456", json.dumps(ozet))
            self.assertEqual(ozet["anahtarlar"]["FAL_KEY"]["onizleme"], "fal_…3456")
            # Bilinmeyen .env satırı korunmalı
            with open(env_yol, encoding="utf-8") as f:
                icerik = f.read()
            self.assertIn("OZEL_BILINMEYEN=korunmali", icerik)
            # Temizleme
            ayarlar.env_guncelle({"FAL_KEY": None}, env_yol=env_yol)
            self.assertIsNone(ayarlar.anahtar_oku("FAL_KEY", env_yol=env_yol))

    def test_2_evrensel_llm_json_ayiklama_ve_saglayicilar(self):
        for ad in ("Gemini", "NVIDIA", "Claude", "OpenAI", "OpenRouter", "DeepSeek", "Ollama", "LM Studio", "Ozel"):
            self.assertIn(ad, kurgu.LLM_SAGLAYICILAR)
        self.assertIn("NVIDIA_API_KEY", ayarlar.GIZLI_ANAHTARLAR)
        self.assertEqual(kurgu._json_ayikla('{"a": 1}'), {"a": 1})
        self.assertEqual(kurgu._json_ayikla('Ön yazı\n```json\n{"baslik": "Test"}\n```\nSon'), {"baslik": "Test"})
        self.assertEqual(kurgu._json_ayikla('Cevap: {"x": 42} bitti'), {"x": 42})

        durumlar = kurgu.saglayici_durumlari()
        self.assertTrue(durumlar["Ollama"]["yerel"])
        self.assertFalse(durumlar["Ollama"]["anahtar_gerekli"])

    def test_3_bulut_motorlar_jwt_ve_maliyet_plani(self):
        for bm in ("fal_seedance2", "fal_seedance25", "fal_kling", "fal_veo3", "veo_direct", "fal_hailuo"):
            self.assertTrue(bulut_motor.bulut_motor_mu(bm))
            self.assertGreater(bulut_motor.tahmini_maliyet_usd(bm, 5.0), 0.0)

        self.assertFalse(bulut_motor.bulut_motor_mu("kling_direct"))
        self.assertFalse(bulut_motor.bulut_motor_mu("byteplus_seedance"))

        # /api/plan bulut maliyeti hesaplamalı
        bilgi = self.client.get("/api/bilgi").json()
        ses = bilgi["sesler"][0]["etiket"]
        plan_resp = self.client.post("/api/plan", json={
            "mod": "video",
            "varsayilan_motor": "fal_seedance2",
            "maskot": bilgi["maskotlar"][0]["klasor"],
            "konu": "Bulut testi",
            "ses": ses,
            "sahneler": [{"metin": "Bu sahne bulutta üretilecek kısa bir test cümlesidir.", "poz": "anlatiyor", "motor": "fal_seedance2"}],
            "gorunum": {"tema": "krem", "en_boy": "16:9", "altyazi_stil": "hormozi", "marka_yazi": "@testkanal"},
        })
        self.assertEqual(plan_resp.status_code, 200)
        plan = plan_resp.json()
        self.assertGreater(plan["toplam_maliyet_usd"], 0.0)
        self.assertTrue(plan["sahneler"][0]["bulut"])

    def test_4_surum_hf_hub_ve_ortam_ozeti(self):
        self.assertRegex(surum_oku(), r"^\d+\.\d+\.\d+")
        with patch.dict(os.environ, {"HF_HOME": "D:\\HFCache"}, clear=False):
            os.environ.pop("HF_HUB_CACHE", None)
            self.assertEqual(hf_hub_yolu(), os.path.join("D:\\HFCache", "hub"))

        self.assertTrue(ortam_yonetim._semver_tuple("0.5.0") > ortam_yonetim._semver_tuple("0.4.0"))
        r = self.client.get("/api/ortam/ozet")
        self.assertEqual(r.status_code, 200)
        ozet = r.json()
        self.assertEqual(ozet["surum"], surum_oku())
        self.assertTrue(ozet["diskler"])
        self.assertTrue(ozet["bilesenler"])

        # Temel bileşen (voxcpm) silinememeli
        sil = self.client.delete("/api/ortam/kaldir/voxcpm")
        self.assertEqual(sil.status_code, 400)

    def test_5_en_boy_altyazi_stili_ve_marka_filigrani(self):
        for oran, (w, h) in (("9:16", (1080, 1920)), ("16:9", (1920, 1080)), ("1:1", (1080, 1080))):
            sayfa = anlatim.html_yaz(
                [{"metin": "Merhaba dünya", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "Test"}}],
                [(0.0, 2.0)],
                [("Merhaba", 0.0, 1.0), ("dünya", 1.0, 2.0)],
                2.0,
                False,
                {"mod": "maskot", "tema": "gece", "en_boy": oran, "altyazi_stil": "hormozi", "marka_yazi": "@maskot<test>"},
            )
            self.assertIn(f'data-width="{w}" data-height="{h}"', sayfa)
            self.assertIn("stil-hormozi", sayfa)
            # XSS koruması: <test> kaçışlı olmalı
            self.assertIn("@maskot&lt;test&gt;", sayfa)

    def test_6_projeler_ve_ayarlar_api(self):
        self.assertEqual(self.client.get("/api/projeler").status_code, 200)
        r = self.client.get("/api/ayarlar")
        self.assertEqual(r.status_code, 200)
        self.assertIn("anahtarlar", r.json())
        self.assertEqual(self.client.get("/api/guncelleme-kontrol").status_code, 200)

    def test_7_sessiz_mod_prova_hyperframes_ve_prompt_atolyesi(self):
        from uretim.ortak import hyperframes_yolu
        self.assertIsNotNone(hyperframes_yolu())

        # Sessiz anlatıcı ile /api/plan ve anında /api/sahne-prova
        bilgi = self.client.get("/api/bilgi").json()
        plan_r = self.client.post("/api/plan", json={
            "mod": "maskot",
            "maskot": bilgi["maskotlar"][0]["klasor"],
            "konu": "Sessiz test",
            "ses": "yok",
            "sahneler": [{"metin": "Bu sessiz bir test sahnesidir.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "Test"}}],
        })
        self.assertEqual(plan_r.status_code, 200)
        self.assertFalse(plan_r.json()["yerel_gpu_gerekli"])

        prova_r = self.client.post("/api/sahne-prova", json={"metin": "Sessiz prova testi.", "ses": "yok", "hizli": True})
        self.assertEqual(prova_r.status_code, 200)
        self.assertTrue(prova_r.json()["hazir"])
        self.assertEqual(prova_r.json()["sonuc"]["ses_fp"], "sessiz")

        # Prompt Atölyesi optimize (sahte LLM ile)
        with patch("uretim.kurgu._gemini", return_value={
            "ilk_kare": "Steaming Turkish tea glass on a rainy Istanbul cobblestone street at night, neon reflections, 85mm macro",
            "hareket": "Warm steam curls upward while rain drops ripple puddles and tram lights glide smoothly in the background.",
            "aciklama": "Sahneye fiziksel buhar ve yağmur damlası hareketi eklendi.",
        }):
            opt = kurgu.prompt_optimize_et("yağmurlu İstanbul gecesinde çay bardağı", "ltx", saglayici="Gemini", tur="video")
            self.assertIn("Turkish tea", opt["ilk_kare"])
            self.assertEqual(opt["uyarilar"], [])

    def test_8_framepack_ayarlari_dogrulama_ve_onbellek_parmak_izi(self):
        s1 = uygulama.senaryo_dogrula({
            "mod": "video",
            "varsayilan_motor": "framepack",
            "sahneler": [{
                "metin": "Test sahne.",
                "motor": "framepack",
                "fp_sure": 3.5,
                "fp_adim": 24,
                "fp_gs": 12.5,
                "fp_tohum": -1,
                "fp_teacache": False,
                "fp_koru_gb": 5.0,
                "fp_crf": 16,
            }],
        })
        sahne = s1["sahneler"][0]
        self.assertEqual(sahne["fp_sure"], 3.5)
        self.assertEqual(sahne["fp_adim"], 24)
        self.assertEqual(sahne["fp_gs"], 12.5)
        self.assertEqual(sahne["fp_tohum"], -1)
        self.assertFalse(sahne["fp_teacache"])
        self.assertEqual(sahne["fp_koru_gb"], 5.0)
        self.assertEqual(sahne["fp_crf"], 16)
        # Ayar değişince klip parmak izi değişmeli
        fp1 = anlatim.klip_parmak_izi(sahne, 3.0, "video", "framepack")
        sahne2 = {**sahne, "fp_adim": 16}
        fp2 = anlatim.klip_parmak_izi(sahne2, 3.0, "video", "framepack")
        self.assertNotEqual(fp1, fp2)

    def test_9_tum_motor_ayarlari_ltx_wan_ilkkare_bulut(self):
        s_ltx = uygulama.senaryo_dogrula({
            "mod": "video", "varsayilan_motor": "ltx",
            "sahneler": [{"metin": "LTX test.", "motor": "ltx", "ltx_kare": 73, "ltx_coz": "384x640", "ltx_fps": 30, "ltx_tohum": -1,
                          "ik_coz": "576x1024", "ik_adim": 6, "ik_rehber": 2.0, "ik_tohum": 7}],
        })["sahneler"][0]
        self.assertEqual((s_ltx["ltx_kare"], s_ltx["ltx_coz"], s_ltx["ltx_fps"], s_ltx["ltx_tohum"]), (73, "384x640", 30, -1))
        self.assertEqual((s_ltx["ik_coz"], s_ltx["ik_adim"], s_ltx["ik_rehber"], s_ltx["ik_tohum"]), ("576x1024", 6, 2.0, 7))

        s_wan = uygulama.senaryo_dogrula({
            "mod": "video", "varsayilan_motor": "wan",
            "sahneler": [{"metin": "Wan test.", "motor": "wan", "wan_kare": 65, "wan_adim": 24, "wan_rehber": 6.5, "wan_fps": 16, "wan_offload": "model", "wan_tohum": 99}],
        })["sahneler"][0]
        self.assertEqual((s_wan["wan_kare"], s_wan["wan_adim"], s_wan["wan_rehber"], s_wan["wan_fps"], s_wan["wan_offload"], s_wan["wan_tohum"]), (65, 24, 6.5, 16, "model", 99))
        self.assertNotEqual(anlatim.klip_parmak_izi(s_wan, 3.0, "video", "wan"), anlatim.klip_parmak_izi({**s_wan, "wan_adim": 12}, 3.0, "video", "wan"))

        s_bulut = uygulama.senaryo_dogrula({
            "mod": "video", "varsayilan_motor": "fal_seedance2",
            "sahneler": [{"metin": "Bulut test.", "motor": "fal_seedance2", "bulut_sure": 10}],
        })["sahneler"][0]
        self.assertEqual(s_bulut["bulut_sure"], 10.0)

    def test_10_guvenlik_path_traversal_csrf_ssrf_ve_guncelleme(self):
        # 1) Path traversal via backslash / dot-dot (.env sızıntısı kesinlikle engellenmeli)
        for kotu_yol in (
            "/dosya/tts/x%5C..%5C..%5C.env",
            "/dosya/tts/../.env",
            "/dosya/cikti/..%2F.env",
            "/dosya/tts/.hidden",
        ):
            r = self.client.get(kotu_yol)
            self.assertEqual(r.status_code, 404, f"{kotu_yol} 404 dönmeliydi, {r.status_code} döndü")

        # 2) CSRF: yabancı Origin yazma isteği 403 dönmeli
        r_csrf = self.client.post("/api/ayarlar", json={"anahtarlar": {}}, headers={"Origin": "https://evil.example"})
        self.assertEqual(r_csrf.status_code, 403)

        # 3) SSRF: file:// URL hem /api/ayarlar hem _saglayici_url tarafından reddedilmeli
        r_ssrf = self.client.post("/api/ayarlar", json={"uc_noktalar": {"CUSTOM_LLM_BASE_URL": "file:///C:/Windows/win.ini"}})
        self.assertEqual(r_ssrf.status_code, 400)
        with self.assertRaises(ValueError):
            kurgu._saglayici_url("Ozel", "file:///etc/passwd")

        # 4) Güvenilmeyen güncelleme ZIP adresi reddedilmeli
        r_upd = self.client.post("/api/guncelle", json={"zip_url": "https://evil.example/payload.zip"})
        self.assertEqual(r_upd.status_code, 400)

        # 5) Doğrulanmamış cikti_kok reddedilmeli
        r_kok = self.client.post("/api/serbest-uret", json={
            "tur": "gorsel", "motor": "flux", "ilk_kare": "test", "cikti_kok": "C:\\Windows\\Temp",
        })
        self.assertEqual(r_kok.status_code, 400)

    def test_11_boru_hatti_enboy_maliyet_framepack_depolama_ve_kare(self):
        # 1) en_boy ve hiz_modu klip parmak izini değiştirmeli
        s = {"metin": "Test.", "motor": "ltx"}
        fp_dikey = anlatim.klip_parmak_izi(s, 3.0, "video", "ltx", en_boy="9:16", hiz_modu="dengeli")
        fp_yatay = anlatim.klip_parmak_izi(s, 3.0, "video", "ltx", en_boy="16:9", hiz_modu="dengeli")
        fp_hizli = anlatim.klip_parmak_izi(s, 3.0, "video", "ltx", en_boy="9:16", hiz_modu="hizli")
        self.assertNotEqual(fp_dikey, fp_yatay)
        self.assertNotEqual(fp_dikey, fp_hizli)

        # 2) bulut_sure=10 plan maliyetini bulut_sure=5'in 2 katına çıkarmalı
        bilgi = self.client.get("/api/bilgi").json()
        p5 = self.client.post("/api/plan", json={
            "mod": "video", "varsayilan_motor": "fal_seedance2", "maskot": bilgi["maskotlar"][0]["klasor"],
            "konu": "Maliyet 5", "ses": "yok",
            "sahneler": [{"metin": "Test sahnesi.", "motor": "fal_seedance2", "bulut_sure": 5}],
        }).json()
        p10 = self.client.post("/api/plan", json={
            "mod": "video", "varsayilan_motor": "fal_seedance2", "maskot": bilgi["maskotlar"][0]["klasor"],
            "konu": "Maliyet 10", "ses": "yok",
            "sahneler": [{"metin": "Test sahnesi.", "motor": "fal_seedance2", "bulut_sure": 10}],
        }).json()
        self.assertGreater(p10["toplam_maliyet_usd"], p5["toplam_maliyet_usd"])
        # Sessiz modda VoxCPM2 ve Whisper aşamaları plana eklenmemeli
        asama_idler = [a["id"] for a in p5["asama_plani"]]
        self.assertNotIn("ses", asama_idler)
        self.assertNotIn("altyazi", asama_idler)

        # 3) /api/kare canlı önizleme tek altyazı klibi göstermeli (çakışma koruması)
        r_kare = self.client.post("/api/kare", json={
            "mod": "maskot", "maskot": bilgi["maskotlar"][0]["klasor"],
            "sahne": {"metin": "Ay yüzeyinde yürümek zordur.", "poz": "anlatiyor", "kart": {"tur": "baslik", "yazi": "Ay"}},
            "gorunum": {"tema": "krem", "en_boy": "16:9", "altyazi_stil": "hormozi"},
        })
        self.assertEqual(r_kare.status_code, 200)
        self.assertIn(".altyazi:not(#a0){display:none!important;}", r_kare.text)
        self.assertIn('id="a0" class="clip altyazi"', r_kare.text)
        self.assertIn("/api/maskot-katmani/", r_kare.text)
        self.assertIn("oran-16x9", r_kare.text)

        # 4) FramePack depolama kataloğu yerel motorlar/FramePack/hf_download/hub yolunu içermeli
        fp_item = next(x for x in ortam_yonetim._bilesen_katalogu() if x["id"] == "framepack")
        self.assertTrue(any("FramePack" in str(p) and "hf_download" in str(p) for p in fp_item["yollar"]))

    def test_12_blender_studyo_prompt_ve_sahne_ayarlari(self):
        # 1) Yerel yedek çözümleyici Türkçe promptu doğru Blender ayarlarına çevirmeli ve mevcut ayarı koruyarak düzeltmeli
        ilk, ozet1 = kurgu._blender_prompt_yerel("Neon stüdyoda podyum üstünde el sallasın, kamera dönsün")
        self.assertEqual(ilk["isik_modu"], "neon")
        self.assertEqual(ilk["dekor"], "podyum")
        self.assertEqual(ilk["hareket"], "el_salla")
        self.assertEqual(ilk["kamera"], "orbit")
        self.assertTrue(ozet1)

        ikinci, _ = kurgu._blender_prompt_yerel("Işığı gün batımı yap, neon halka ekle", mevcut=ilk)
        self.assertEqual(ikinci["isik_modu"], "gun_batimi")
        self.assertEqual(ikinci["dekor"], "neon_halka")
        # Önceki değişiklikler korunmalı
        self.assertEqual(ikinci["hareket"], "el_salla")
        self.assertEqual(ikinci["kamera"], "orbit")

        # 2) /api/blender-prompt ucu çalışmalı
        with patch("uretim.kurgu.anahtar_oku", return_value=None):
            r = self.client.post("/api/blender-prompt", json={
                "prompt": "Uzayda yıldızlar arasında sevinçle zıplasın",
                "maskot": "maskot",
                "saglayici": "Gemini",
            })
        self.assertEqual(r.status_code, 200)
        veri = r.json()
        self.assertEqual(veri["ayar"]["arka_plan"], "uzay")
        self.assertEqual(veri["ayar"]["dekor"], "yildizlar")
        self.assertEqual(veri["ayar"]["hareket"], "zipla")

        # 3) senaryo_dogrula blender_ayar'ı korumalı ve klip_parmak_izi değişimi yakalamalı
        s_bl = uygulama.senaryo_dogrula({
            "mod": "video", "varsayilan_motor": "blender",
            "sahneler": [{"metin": "Blender testi.", "motor": "blender", "blender_ayar": {"isik_modu": "neon", "dekor": "neon_halka", "isik_siddet": 1.4}}],
        })["sahneler"][0]
        self.assertEqual(s_bl["blender_ayar"]["isik_modu"], "neon")
        self.assertEqual(s_bl["blender_ayar"]["dekor"], "neon_halka")
        self.assertNotEqual(
            anlatim.klip_parmak_izi(s_bl, 3.0, "video", "blender"),
            anlatim.klip_parmak_izi({**s_bl, "blender_ayar": {**s_bl["blender_ayar"], "dekor": "podyum"}}, 3.0, "video", "blender"),
        )


if __name__ == "__main__":
    unittest.main()
