"""Uji fitur AI: sistem pakar + certainty factor, filter alergi, sentimen ML, dan Lab AI.

Jalankan: python manage.py test rekomendasi
"""

import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from rest_framework.authtoken.models import Token

from menu.alergen import baca_alergi, deteksi_alergen
from menu.models import Menu

from . import cbf, mesin, sentimen, sentimen_ml
from .models import AturanRekomendasi

def masuk_admin(client):
    """API admin memakai token, bukan sesi login."""
    user = User.objects.create_user("admin", password="x-panjang-123", is_staff=True)
    client.defaults["HTTP_AUTHORIZATION"] = f"Token {Token.objects.create(user=user).key}"


CUACA_HUJAN = {"ok": True, "kondisi": "hujan", "suhu": 25, "deskripsi": "Hujan", "lokasi": "Batam"}


def kandidat(id, suhu, kategori="minuman", tag=(), **kw):
    return mesin.Kandidat(id=id, nama=f"Menu {id}", kategori=kategori, subkategori=f"Sub {id}", suhu=suhu, tag=list(tag), **kw)


class CertaintyFactorTest(SimpleTestCase):
    def test_gabung_cf_rumus_mycin(self):
        self.assertAlmostEqual(mesin.gabung_cf(0.6, 0.4), 0.6 + 0.4 * 0.4)
        self.assertAlmostEqual(mesin.gabung_cf(-0.6, -0.4), -0.6 - 0.4 * 0.4)
        self.assertAlmostEqual(mesin.gabung_cf(0.6, -0.4), 0.2 / 0.6)

    def test_cf_selalu_di_rentang(self):
        cf = 0.0
        for b in [0.9, 0.9, 0.9, -0.5, 0.95, -0.9]:
            cf = mesin.gabung_cf(cf, b)
            self.assertTrue(-1 <= cf <= 1)

    def test_hujan_mengutamakan_menu_hangat(self):
        hangat = mesin.hitung_skor(kandidat(1, "hangat"), "hujan", "malam", [])
        dingin = mesin.hitung_skor(kandidat(2, "dingin"), "hujan", "malam", [])
        self.assertGreater(hangat.cf, 0)
        self.assertLess(dingin.cf, 0)
        self.assertIn("C1", [b["kode"] for b in hangat.bukti])
        self.assertEqual(hangat.alasan_utama, "Hangat, pas dinikmati saat hujan")

    def test_aturan_admin_menaikkan_cf(self):
        tanpa = mesin.hitung_skor(kandidat(1, "netral"), "cerah", "siang", [])
        dengan = mesin.hitung_skor(kandidat(1, "netral"), "cerah", "siang", [("cerah", "semua", 5)])
        self.assertGreater(dengan.cf, tanpa.cf)
        self.assertEqual(dengan.kecocokan, round(mesin.cf_aturan_admin(5, 1) * 100))

    def test_langkah_cf_berakhir_di_cf_akhir(self):
        k = mesin.hitung_skor(kandidat(1, "hangat", best_seller=True, suka=5), "hujan", "malam", [("hujan", "semua", 4)])
        langkah = mesin.langkah_cf(k.bukti)
        self.assertAlmostEqual(langkah[-1]["sesudah"], k.cf, places=3)
        self.assertEqual(len(langkah), len(k.bukti))


class AlergenTest(SimpleTestCase):
    def test_deteksi(self):
        self.assertEqual(deteksi_alergen("Almond Coffee Latte", "Espresso, Fresh Milk, Almond Syrup"), ["susu", "kacang"])
        self.assertIn("seafood", deteksi_alergen("Seafood Sambal Noodle", "Udang, cumi"))
        self.assertEqual(deteksi_alergen("Lemon Tea", "Black tea, lemon"), [])

    def test_baca_alergi_mengabaikan_kode_asing(self):
        self.assertEqual(baca_alergi("susu, KACANG,racun,susu"), ["susu", "kacang"])


@patch("rekomendasi.views.cuaca_terkini", return_value=CUACA_HUJAN)
class FilterAlergiEndpointTest(TestCase):
    def setUp(self):
        cache.clear()
        cbf.reset_model()
        self.latte = Menu.objects.create(nama="Hot Latte", kategori="minuman", subkategori="Coffee", harga=30000,
                                         suhu="hangat", tag=["kopi", "susu"], alergen=["susu"])
        self.teh = Menu.objects.create(nama="Ginger Tea", kategori="minuman", subkategori="Tea", harga=25000,
                                       suhu="hangat", tag=["teh"], alergen=[])
        self.sup = Menu.objects.create(nama="Oxtail Soup", kategori="makanan", subkategori="Soup", harga=60000,
                                       suhu="hangat", tag=["berkuah"], alergen=[])
        self.udang = Menu.objects.create(nama="Udang Bakar", kategori="makanan", subkategori="Grill", harga=70000,
                                         suhu="hangat", tag=["seafood"], alergen=["seafood"])
        AturanRekomendasi.objects.create(menu=self.latte, cuaca="hujan", prioritas=5)

    def test_rekomendasi_tanpa_alergi_berisi_cf(self, _):
        menu = self.client.get("/api/rekomendasi/").json()["menu"]
        self.assertIn("Hot Latte", [m["nama"] for m in menu])
        self.assertTrue(all(0 <= m["kecocokan"] <= 100 for m in menu))

    def test_rekomendasi_membuang_alergen(self, _):
        nama = [m["nama"] for m in self.client.get("/api/rekomendasi/?alergi=susu,seafood").json()["menu"]]
        self.assertNotIn("Hot Latte", nama)
        self.assertNotIn("Udang Bakar", nama)
        self.assertIn("Ginger Tea", nama)

    def test_menu_mirip_membuang_alergen(self, _):
        nama = [m["nama"] for m in self.client.get(f"/api/menu/{self.teh.id}/mirip/?alergi=susu").json()["menu"]]
        self.assertNotIn("Hot Latte", nama)

    def test_admin_membuat_menu_alergen_terdeteksi(self, _):
        masuk_admin(self.client)
        r = self.client.post("/api/menu/", {"nama": "Cheese Toast", "kategori": "makanan", "subkategori": "Toast",
                                            "harga": 30000, "deskripsi": "Bread, cheese"}, content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(sorted(r.json()["alergen"]), ["gluten", "susu"])


class SentimenTest(SimpleTestCase):
    def test_tanpa_model_pakai_kamus(self):
        with patch("rekomendasi.sentimen_ml.prediksi", return_value=None):
            h = sentimen.analisis_lengkap("pelayanannya lama dan kotor", 2)
        self.assertEqual(h["metode"], "kamus")
        self.assertEqual(h["label"], "negatif")

    def test_komentar_kosong_pakai_rating(self):
        h = sentimen.analisis_lengkap("", 5)
        self.assertEqual((h["metode"], h["label"]), ("rating", "positif"))

    def test_rating_menggeser_probabilitas_model(self):
        ragu = {"label": "positif", "probabilitas": {"negatif": 0.45, "netral": 0.05, "positif": 0.5}}
        with patch("rekomendasi.sentimen_ml.prediksi", return_value=ragu):
            self.assertEqual(sentimen.analisis_lengkap("biasa saja", 1)["label"], "negatif")
            self.assertEqual(sentimen.analisis_lengkap("biasa saja", 5)["label"], "positif")

    def test_gabung_rating_ternormalisasi(self):
        p = sentimen.gabung_rating({"negatif": 0.2, "netral": 0.3, "positif": 0.5}, 4)
        self.assertAlmostEqual(sum(p.values()), 1, places=3)

    def test_topik(self):
        self.assertEqual(sentimen.deteksi_topik("Harganya mahal, pelayan jutek"), ["pelayanan", "harga"])

    def test_praproses_menggabung_negasi(self):
        hasil = sentimen_ml.praproses("Makanannya GAK enaaak!!")
        self.assertIn("tidak_enak", hasil.split())


class LatihSentimenTest(SimpleTestCase):
    def test_latih_dari_data_kecil(self):
        contoh = {
            "positive": ["enak sekali dan murah", "pelayanan ramah cepat", "tempatnya nyaman bersih", "rasanya mantap"],
            "negative": ["makanannya tidak enak", "pelayanan lambat sekali", "tempatnya kotor bau", "mahal dan hambar"],
            "neutral": ["saya datang jam tujuh", "menu ada di meja", "lokasi di jalan raya", "buka setiap hari"],
        }
        with tempfile.TemporaryDirectory() as d:
            latih, uji = Path(d) / "latih.tsv", Path(d) / "uji.tsv"
            baris = [f"{t}\t{l}" for l, daftar in contoh.items() for t in daftar]
            latih.write_text("\n".join(baris * 6), encoding="utf-8")
            uji.write_text("\n".join(baris * 3), encoding="utf-8")
            with patch.object(sentimen_ml, "_FOLDER", Path(d)):
                hasil = sentimen_ml.latih(latih, uji, simpan=False, log=lambda *_: None)
        self.assertIn(hasil["model"], ("Naive Bayes", "Logistic Regression"))
        self.assertEqual(len(hasil["metrik"]["confusion"]), 3)
        self.assertEqual({p["metode"] for p in hasil["pembanding"]} >= {"Kamus kata (metode lama)"}, True)


class LabAITest(TestCase):
    def setUp(self):
        cache.clear()
        cbf.reset_model()
        self.menu = Menu.objects.create(nama="Ginger Tea", kategori="minuman", subkategori="Tea", harga=25000,
                                        suhu="hangat", tag=["teh"])

    def test_hanya_admin(self):
        self.assertIn(self.client.get("/api/admin/lab-ai/").status_code, (401, 403))
        self.assertIn(self.client.post("/api/admin/lab-ai/sentimen/latih/").status_code, (401, 403))

    def test_ringkasan_dan_jelaskan(self):
        masuk_admin(self.client)
        r = self.client.get("/api/admin/lab-ai/").json()
        self.assertEqual(r["pakar"]["cakupan"]["konteks"], r["pakar"]["cakupan"]["berhasil"])
        j = self.client.get(f"/api/admin/lab-ai/jelaskan/?menu={self.menu.id}&cuaca=hujan&waktu=malam").json()
        self.assertIn("C1", [b["kode"] for b in j["langkah"]])
        self.assertGreater(j["kecocokan"], 0)

    def test_coba_sentimen(self):
        masuk_admin(self.client)
        with patch("rekomendasi.sentimen_ml.prediksi", return_value=None):
            r = self.client.post("/api/admin/lab-ai/sentimen/coba/", {"teks": "enak dan ramah", "rating": 5},
                                 content_type="application/json").json()
        self.assertEqual(r["label"], "positif")
        self.assertEqual(r["metode"], "kamus")
