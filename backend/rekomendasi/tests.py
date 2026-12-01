"""Uji PLG-06 / PLG-07 (content-based filtering). Jalankan: python manage.py test rekomendasi"""

from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from menu.models import Menu, Reaksi

from . import cbf

CUACA_PALSU = {"ok": True, "kondisi": "hujan", "suhu": 26, "deskripsi": "Hujan ringan", "lokasi": "Batam"}


def menu_dict(id, nama, kategori, sub, tag, suhu="netral", harga=35000, deskripsi=""):
    return {"id": id, "nama": nama, "kategori": kategori, "subkategori": sub, "tag": tag,
            "suhu": suhu, "harga": harga, "deskripsi": deskripsi}


CONTOH = [
    menu_dict(1, "Kopi Susu Aren", "minuman", "Signature", ["kopi", "susu", "manis"], "dingin"),
    menu_dict(2, "Caramel Latte", "minuman", "Coffee Hot / Ice", ["kopi", "susu", "manis"], "fleksibel"),
    menu_dict(3, "Americano", "minuman", "Coffee Hot / Ice", ["kopi", "pahit"], "fleksibel"),
    menu_dict(4, "Mie Goreng Pedas", "makanan", "Noodle", ["mie", "pedas", "berat"], "hangat", 45000),
    menu_dict(5, "Nasi Goreng Sambal", "makanan", "Fried Rice", ["nasi", "pedas", "berat"], "hangat", 48000),
    menu_dict(6, "Lemon Tea", "minuman", "Flavored Tea", ["teh", "segar", "asam"], "dingin", 25000),
]


class ModelCBFTest(SimpleTestCase):
    def setUp(self):
        self.model = cbf.ModelCBF(CONTOH)

    def test_menu_mirip_paling_atas_masuk_akal(self):
        hasil = self.model.mirip(1, jumlah=2)
        self.assertEqual(hasil[0][0], 2)  # Kopi Susu Aren paling mirip Caramel Latte
        self.assertNotIn(1, [i for i, _ in hasil])  # menu itu sendiri tidak ikut

    def test_skor_kemiripan_antara_0_dan_1(self):
        for _, skor in self.model.mirip(4, jumlah=5):
            self.assertGreaterEqual(skor, 0)
            self.assertLessEqual(skor, 1 + 1e-9)

    def test_filter_boleh(self):
        hasil = self.model.mirip(1, jumlah=5, boleh={3, 6})
        self.assertTrue({i for i, _ in hasil} <= {3, 6})

    def test_menu_tidak_dikenal(self):
        self.assertEqual(self.model.mirip(999), [])
        self.assertEqual(self.model.skor_profil([999]), {})

    def test_profil_pedas_mengutamakan_menu_pedas(self):
        skor = self.model.skor_profil([4])
        self.assertGreater(skor[5], skor[2])

    def test_dislike_menurunkan_skor(self):
        tanpa = self.model.skor_profil([1])[2]
        dengan = self.model.skor_profil([1], tidak_suka_ids=[2])[2]
        self.assertLess(dengan, tanpa)

    def test_penjelas(self):
        self.assertEqual(self.model.penjelas(2, [1, 4]), 1)

    def test_gabung_skor_hybrid(self):
        akhir = cbf.gabung_skor({1: 1.0, 2: 0.0}, {1: 0, 2: 50}, bobot_cbf=0.6)
        self.assertAlmostEqual(akhir[1], 0.6)
        self.assertAlmostEqual(akhir[2], 0.4)


class EndpointCBFTest(TestCase):
    def setUp(self):
        cbf.reset_model()
        self.menu = {}
        for d in CONTOH:
            d = dict(d)
            d.pop("id")
            nama = d.pop("nama")
            self.menu[nama] = Menu.objects.create(nama=nama, **d)
        Menu.objects.create(nama="Bir", kategori="alkohol", subkategori="Beer", harga=50000,
                            tag=["kopi", "susu"], beralkohol=True)

    def test_menu_mirip(self):
        kopi = self.menu["Kopi Susu Aren"]
        r = self.client.get(f"/api/menu/{kopi.id}/mirip/?jumlah=3")
        self.assertEqual(r.status_code, 200)
        nama = [m["nama"] for m in r.json()["menu"]]
        self.assertEqual(len(nama), 3)
        self.assertEqual(nama[0], "Caramel Latte")
        self.assertNotIn("Bir", nama)  # menu beralkohol tidak direkomendasikan

    def test_menu_habis_tidak_muncul(self):
        latte = self.menu["Caramel Latte"]
        latte.tersedia = False
        latte.save()
        kopi = self.menu["Kopi Susu Aren"]
        nama = [m["nama"] for m in self.client.get(f"/api/menu/{kopi.id}/mirip/").json()["menu"]]
        self.assertNotIn("Caramel Latte", nama)

    def test_model_dibangun_ulang_saat_menu_baru(self):
        kopi = self.menu["Kopi Susu Aren"]
        self.client.get(f"/api/menu/{kopi.id}/mirip/")
        baru = Menu.objects.create(nama="Es Kopi Susu Gula Aren", kategori="minuman", subkategori="Signature",
                                   harga=30000, tag=["kopi", "susu", "manis"], suhu="dingin")
        nama = [m["nama"] for m in self.client.get(f"/api/menu/{kopi.id}/mirip/").json()["menu"]]
        self.assertIn(baru.nama, nama)

    @patch("rekomendasi.views.cuaca_terkini", return_value=CUACA_PALSU)
    def test_personal_cold_start(self, _):
        r = self.client.get("/api/rekomendasi/personal/?pemilih=pelanggan-baru")
        self.assertTrue(r.json()["cold_start"])
        self.assertEqual(r.json()["menu"], [])

    @patch("rekomendasi.views.cuaca_terkini", return_value=CUACA_PALSU)
    def test_personal_dari_like_dan_keranjang(self, _):
        pemilih = "pelanggan-uji-01"
        Reaksi.objects.create(menu=self.menu["Mie Goreng Pedas"], pemilih=pemilih, nilai=1)
        Reaksi.objects.create(menu=self.menu["Lemon Tea"], pemilih=pemilih, nilai=-1)
        keranjang = self.menu["Kopi Susu Aren"].id
        r = self.client.get(f"/api/rekomendasi/personal/?pemilih={pemilih}&keranjang={keranjang}").json()
        self.assertFalse(r["cold_start"])
        nama = [m["nama"] for m in r["menu"]]
        self.assertIn("Nasi Goreng Sambal", nama)
        for sudah in ("Mie Goreng Pedas", "Lemon Tea", "Kopi Susu Aren"):
            self.assertNotIn(sudah, nama)  # yang sudah disukai / ditolak tidak disarankan lagi
        self.assertTrue(all(m["alasan"] for m in r["menu"]))
