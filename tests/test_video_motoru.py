"""Video motoru yolu: lisans etiketleri, toplu ilk kare/istem hazırlığı ve bellek hatasında düşük profil."""
import json
import os
import tempfile
import unittest

from uretim import anlatim, ek_motor


class LisansTesti(unittest.TestCase):
    def test_yerel_motorlarin_lisansi_etiketli(self):
        self.assertTrue(ek_motor.MOTOR_BILGI["wan"]["ticari_serbest"])
        self.assertEqual(ek_motor.MOTOR_BILGI["wan"]["lisans"], "Apache-2.0")
        for m in ("ltx", "framepack"):
            self.assertIs(ek_motor.MOTOR_BILGI[m]["ticari_serbest"], False)
            self.assertIn("Ticari kullanım lisansı kısıtlı", ek_motor.MOTOR_BILGI[m]["lisans_uyari"])
        for g in ("flux", "longcat"):
            self.assertEqual(ek_motor.GORSEL_MOTOR_BILGI[g]["lisans"], "Apache-2.0")

    def test_kisitli_motor_plan_uyarisi_verir(self):
        durumlar = ek_motor.motor_durumlari()
        senaryo = {"mod": "video", "varsayilan_motor": "ltx",
                   "sahneler": [{"metin": "a", "ilk_kare_dosya": __file__}]}
        uyarilar = ek_motor.gereksinim_kontrol(senaryo, durumlar)["uyarilar"]
        self.assertTrue(any("lisans" in u.lower() for u in uyarilar))
        senaryo["varsayilan_motor"] = "wan"
        uyarilar = ek_motor.gereksinim_kontrol(senaryo, durumlar)["uyarilar"]
        self.assertFalse(any("lisans" in u.lower() for u in uyarilar))


class BellekProfiliTesti(unittest.TestCase):
    def test_bellek_hatasi_taninir(self):
        self.assertTrue(anlatim.bellek_hatasi_mi("torch.OutOfMemoryError: CUDA out of memory. Tried to allocate"))
        self.assertTrue(anlatim.bellek_hatasi_mi("RuntimeError: DefaultCPUAllocator: not enough memory"))
        self.assertFalse(anlatim.bellek_hatasi_mi("FileNotFoundError: resim yok"))
        self.assertIsNone(anlatim.dusuk_bellek_profili("wan", "ValueError: x"))
        self.assertEqual(anlatim.dusuk_bellek_profili("wan", "CUDA out of memory", "9:16")["wan_coz"], "480x832")
        self.assertIsNone(anlatim.dusuk_bellek_profili("blender", "CUDA out of memory"))


class TopluHazirlikTesti(unittest.TestCase):
    def _calistir(self, toplu_hatasi):
        """İki Wan sahnesi; toplu_hatasi verilirse toplu Wan bellek hatası verir ve sahneler tek tek denenir."""
        tmp = tempfile.mkdtemp()
        varlik = os.path.join(tmp, "assets")
        os.makedirs(varlik)
        cagrilar = []
        gorsel_isleri = []
        tek_deneme = {"n": 0}

        def yaz(yol, n=4096):
            with open(yol, "wb") as o:
                o.write(b"0" * n)

        def sahte_calis(cmd, **_kw):
            cmd = [str(x) for x in cmd]
            cagrilar.append(cmd)
            betik = os.path.basename(cmd[1]) if len(cmd) > 1 else ""
            if betik == "gorsel.py":
                with open(cmd[cmd.index("--toplu") + 1], encoding="utf-8") as f:
                    isler = json.load(f)
                gorsel_isleri.extend(isler)
                for is_ in isler:
                    yaz(is_["cikti_yolu"], 2048)
            elif betik == "video.py" and "--kodla" in cmd:
                pass
            elif betik == "video.py" and "--toplu" in cmd:
                import inspect
                from uretim import video
                with open(cmd[cmd.index("--toplu") + 1], encoding="utf-8") as f:
                    for is_ in json.load(f):  # işler video.video_uret'e birebir geçebilmeli
                        inspect.signature(video.video_uret).bind(pipe=None, **is_)
                if toplu_hatasi:
                    raise RuntimeError("video.py hata verdi: torch.OutOfMemoryError: CUDA out of memory.")
                with open(cmd[cmd.index("--toplu") + 1], encoding="utf-8") as f:
                    for is_ in json.load(f):
                        yaz(is_["cikti_yolu"])
            elif betik == "video.py":
                tek_deneme["n"] += 1
                if tek_deneme["n"] == 1:
                    raise RuntimeError("video.py hata verdi: torch.OutOfMemoryError: CUDA out of memory.")
                yaz(cmd[cmd.index("--cikti") + 1])
            else:
                yaz(cmd[-1])  # ffmpeg
            return ""

        sahneler = [{"metin": "Bir.", "ilk_kare": "cup", "hareket": "steam rises"},
                    {"metin": "İki.", "ilk_kare": "hand", "hareket": "hand lifts cup"}]
        anlatim.sahne_kliplerini_hazirla(
            sahneler, [(0.0, 2.0), (2.0, 2.0)], varlik, "Kahve", calistirici=sahte_calis,
            klip_bilgisi=lambda _: {"video_var": True, "sure_sn": 2.0},
            mod="video", varsayilan_motor="wan", onbellek={"klip": {}}, klasor=tmp,
        )
        self.assertEqual([s["_klip"] for s in sahneler], ["assets/klip_0.mp4", "assets/klip_1.mp4"])
        self._gorsel_toplu_imzasi(gorsel_isleri)
        return cagrilar

    def _gorsel_toplu_imzasi(self, isler):
        """anlatim'in yazdığı FLUX işleri gorsel.toplu_uret'e birebir geçebilmeli (tek yüklemeli gerçek kod yolu)."""
        from unittest.mock import patch
        from uretim import gorsel

        class SahteResim:
            def save(self, yol):
                with open(yol, "wb") as o:
                    o.write(b"0" * 2048)

        class SahtePipe:
            def __call__(self, **kw):
                return type("C", (), {"images": [SahteResim()]})()

        with patch.object(gorsel, "_pipe_yukle", return_value=SahtePipe()) as yukle:
            sonuc = gorsel.toplu_uret(isler)
        self.assertEqual(yukle.call_count, 1)
        self.assertEqual([r["genislik"] for r in sonuc], [704, 704])

    def test_toplu_tek_yukleme(self):
        cagrilar = self._calistir(toplu_hatasi=False)
        betikler = [os.path.basename(c[1]) for c in cagrilar if len(c) > 1 and c[1].endswith(".py")]
        self.assertEqual(betikler, ["gorsel.py", "video.py", "video.py"])  # FLUX toplu, istem kodlama, Wan toplu
        kodla = next(c for c in cagrilar if "--kodla" in c)
        with open(kodla[kodla.index("--kodla") + 1], encoding="utf-8") as f:
            istemler = json.load(f)
        self.assertEqual(istemler[0], "steam rises. cup")  # Wan istemi sahne tarifini de içerir

    def test_toplu_bellek_hatasinda_tek_tek_ve_dusuk_profil(self):
        cagrilar = self._calistir(toplu_hatasi=True)
        tek = [c for c in cagrilar if c[1].endswith("video.py") and "--resim" in c]
        self.assertEqual(len(tek), 3)  # 1. sahne: bellek hatası + düşük profil, 2. sahne: normal
        self.assertEqual(tek[0][tek[0].index("--genislik") + 1], "704")  # dengeli: 720p
        self.assertEqual(tek[1][tek[1].index("--genislik") + 1], "480")  # bellek hatası: 480p
        self.assertEqual(tek[1][tek[1].index("--kare") + 1], "33")
        self.assertEqual(tek[2][tek[2].index("--genislik") + 1], "704")


if __name__ == "__main__":
    unittest.main()
