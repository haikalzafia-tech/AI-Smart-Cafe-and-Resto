import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from menu.models import Menu, Reaksi


def _item(nama, **kw):
    data = {"nama": nama, "kategori": "makanan", "subkategori": "Tes", "deskripsi": "", "harga": 50000, "varian": [],
            "suhu": "netral", "tag": [], "beralkohol": False, "urutan": 1}
    data.update(kw)
    return data


class ImporMenuTest(TestCase):
    def impor(self, data, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "menu.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            out = StringIO()
            call_command("impor_menu", "--file", str(path), *args, stdout=out)
            return out.getvalue()

    def test_ganti_nama_best_seller_dan_hapus_lama(self):
        lama = Menu.objects.create(nama="Seafood Sambal Noodle", kategori="makanan", subkategori="Wok", harga=54000,
                                   deskripsi="Indomie, Shrimp", alergen=["seafood", "gluten"])
        Reaksi.objects.create(menu=lama, pemilih="a", nilai=1)
        Menu.objects.create(nama="Driftwood Chocolate Parfait", kategori="dessert", subkategori="Tes", harga=59000)

        pesan = self.impor([
            _item("Seafood Sambal Indomie Goreng", nama_lama="Seafood Sambal Noodle", harga=54000, best_seller=True,
                  deskripsi="Indomie, Tauge, Shrimp, Squid"),
            _item("Nasi Lemak", harga=46000, deskripsi="Nasi lemak, Boiled Eggs, Peanuts, Anchovies"),
        ])
        self.assertIn("1 ganti nama", pesan)
        self.assertIn("--hapus-lama", pesan)               # menu lama belum dihapus tanpa izin
        baru = Menu.objects.get(nama="Seafood Sambal Indomie Goreng")
        self.assertEqual(baru.id, lama.id)                 # baris yang sama: like/dislike tidak hilang
        self.assertEqual(baru.reaksi.count(), 1)
        self.assertTrue(baru.best_seller)
        self.assertEqual(set(Menu.objects.get(nama="Nasi Lemak").alergen), {"telur", "kacang", "seafood"})

        pesan = self.impor([_item("Seafood Sambal Indomie Goreng"), _item("Nasi Lemak")], "--hapus-lama")
        self.assertIn("Driftwood Chocolate Parfait", pesan)
        self.assertFalse(Menu.objects.filter(nama="Driftwood Chocolate Parfait").exists())

    def test_alergen_koreksi_admin_tidak_ditimpa(self):
        Menu.objects.create(nama="Cendol", kategori="minuman", subkategori="Tes", harga=55000, deskripsi="Cendol",
                            alergen=["susu"])               # admin menandai susu secara manual
        self.impor([_item("Cendol", kategori="minuman", deskripsi="Cendol, santan, gula aren")])
        self.assertEqual(Menu.objects.get(nama="Cendol").alergen, ["susu"])
