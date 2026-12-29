"""Uji asisten menu (chatbox "Tanya menu"). Jalankan: python manage.py test rekomendasi"""

from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from meja.models import Meja
from menu.models import Menu

from . import asisten

CUACA_HUJAN = {"ok": True, "kondisi": "hujan", "suhu": 25, "deskripsi": "Hujan", "lokasi": "Batam"}

# (nama, kategori, subkategori, harga, suhu, tag, alergen) — potongan menu asli Treehouse
MENU_UJI = [
    ("Coffee Latte", "minuman", "Coffee Hot / Ice", 34000, "fleksibel", ["kopi", "susu"], ["susu"]),
    ("Caramel Latte", "minuman", "Coffee Hot / Ice", 34000, "fleksibel", ["kopi", "susu", "manis"], ["susu"]),
    ("Almond Coffee Latte", "minuman", "Signature Rettecoffee", 39000, "fleksibel", ["kopi", "susu", "manis"], ["susu", "kacang"]),
    ("Americano", "minuman", "Coffee Hot / Ice", 29000, "fleksibel", ["kopi", "pahit"], []),
    ("V60", "minuman", "Manual Brew", 39000, "fleksibel", ["kopi", "pahit"], []),
    ("Lemon Tea", "minuman", "Flavored Tea", 39000, "dingin", ["teh", "segar", "asam"], []),
    ("Ginger Honey Tea", "minuman", "Flavored Tea", 44000, "hangat", ["teh", "jahe", "manis"], []),
    ("Mango Juice", "minuman", "Juice", 44000, "dingin", ["segar", "buah", "sehat"], []),
    ("Matcha Blend", "minuman", "Flavored Blend", 44000, "dingin", ["manis", "susu", "creamy"], ["susu"]),
    ("Mineral Water", "minuman", "Soft Drink", 19000, "dingin", ["segar"], []),
    ("Ramen by Tree House", "makanan", "Wok Fried Rice and Noodle", 69000, "hangat", ["sapi", "mie", "berkuah"], ["telur", "gluten"]),
    ("Seafood Sambal Noodle", "makanan", "Wok Fried Rice and Noodle", 54000, "netral", ["seafood", "mie", "pedas"], ["seafood", "gluten"]),
    ("Tree House Chicken Curry Udon", "makanan", "Wok Fried Rice and Noodle", 64000, "hangat", ["ayam", "mie", "berkuah", "kari"], ["gluten"]),
    ("Nasi Goreng Ayam Cabai Hijau", "makanan", "Wok Fried Rice and Noodle", 54000, "netral", ["ayam", "nasi", "pedas"], []),
    ("Nasi Goreng Yong Chow", "makanan", "Wok Fried Rice and Noodle", 54000, "netral", ["seafood", "nasi"], ["seafood"]),
    ("Mongolia Chicken Rice Bowl", "makanan", "Asian Delight", 49000, "netral", ["ayam", "nasi"], ["telur"]),
    ("Gyu Curry Rice", "makanan", "Asian Delight", 64000, "hangat", ["sapi", "nasi", "berat", "kari"], ["telur"]),
    ("Beef Creamy Carbonara", "makanan", "Pasta Selection", 64000, "hangat", ["sapi", "pasta", "creamy"], ["susu", "telur", "gluten"]),
    ("Pesto Herb Pasta", "makanan", "Pasta Selection", 64000, "netral", ["vegetarian", "pasta"], ["susu", "kacang", "gluten"]),
    ("Tom Yam Goong", "makanan", "Soup", 69000, "hangat", ["seafood", "berkuah", "pedas", "asam"], ["seafood"]),
    ("Tahu Cabe Garam", "makanan", "Light Bites", 44000, "hangat", ["vegetarian", "snack", "pedas", "gorengan"], []),
    ("Pisang Goreng", "makanan", "Light Bites", 39000, "hangat", ["vegetarian", "snack", "manis", "gorengan"], ["gluten"]),
    ("Tree House Platter", "makanan", "Light Bites", 109000, "netral", ["berbagi", "gorengan", "snack"], []),
    ("Royal Sirloin Steak", "makanan", "Steak", 199000, "hangat", ["sapi", "berat", "premium"], []),
    ("Tiramisu", "dessert", "Taste of Sweetness", 59000, "dingin", ["manis", "kopi", "creamy"], ["susu", "telur"]),
    ("Matcha Lava Cake", "dessert", "Taste of Sweetness", 59000, "hangat", ["manis", "matcha"], ["gluten"]),
    ("Driftwood Chocolate Parfait", "dessert", "Taste of Sweetness", 59000, "dingin", ["manis", "cokelat"], []),
    ("Bintang Can", "alkohol", "Beer", 44000, "dingin", [], []),
]


def isi_menu():
    for i, (nama, kat, sub, harga, suhu, tag, alergen) in enumerate(MENU_UJI):
        Menu.objects.create(
            nama=nama, kategori=kat, subkategori=sub, harga=harga, suhu=suhu, tag=tag, alergen=alergen,
            beralkohol=kat == "alkohol", urutan=i,
        )


class PemahamanTest(SimpleTestCase):
    """NLU tanpa database."""

    def test_harga(self):
        self.assertEqual(asisten.pahami("di bawah 50rb").harga_maks, 50000)
        self.assertEqual(asisten.pahami("budget 45.000").harga_maks, 45000)
        p = asisten.pahami("antara 30-50rb")
        self.assertEqual((p.harga_min, p.harga_maks), (30000, 50000))
        self.assertEqual(asisten.pahami("di atas 150rb").harga_min, 150000)

    def test_slang_dan_negasi(self):
        g = asisten.pahami("es kopi gak pake susu").grup[0]
        self.assertEqual((g.bentuk, g.suhu, g.kecuali_pref), (["kopi"], "dingin", ["susu"]))
        g = asisten.pahami("ga suka sama seafood, mau nasi").grup[0]
        self.assertEqual((g.bentuk, g.kecuali_konsep), (["nasi"], ["seafood"]))

    def test_salah_ketik(self):
        self.assertEqual(asisten.pahami("kopii").grup[0].bentuk, ["kopi"])
        self.assertEqual(asisten.pahami("cofee").grup[0].bentuk, ["kopi"])

    def test_dua_permintaan(self):
        g = asisten.pahami("nasi goreng pedas sama es teh").grup
        self.assertEqual([x.bentuk for x in g], [["nasi_goreng"], ["teh"]])
        self.assertEqual((g[0].pref, g[1].suhu), (["pedas"], "dingin"))

    def test_maksud(self):
        self.assertEqual(asisten.pahami("halo kak").maksud, "sapaan")
        self.assertEqual(asisten.pahami("makasih ya").maksud, "terima_kasih")
        self.assertEqual(asisten.pahami("password wifi apa").maksud, "luar_topik")
        self.assertEqual(asisten.pahami("aku alergi kacang").alergi, ["kacang"])

    def test_suasana(self):
        self.assertEqual(asisten.pahami("ngantuk banget").grup[0].bentuk, ["kopi"])
        g = asisten.pahami("lagi panas banget pengen yang seger").grup[0]
        self.assertEqual(g.suhu, "dingin")
        g = asisten.pahami("haus banget").grup[0]
        self.assertEqual((g.kategori, g.suhu), ("minuman", "dingin"))

    def test_bahasa_inggris(self):
        p = asisten.pahami("iced coffee without milk please")
        self.assertEqual(p.bahasa, "en")
        self.assertEqual((p.grup[0].bentuk, p.grup[0].kecuali_pref), (["kopi"], ["susu"]))

    def test_konteks_dari_browser_disaring(self):
        g = asisten.Grup.dari_dict({"bentuk": ["kopi", "<script>"], "pref": ["pedas", 1], "suhu": "lava", "kategori": "x"})
        self.assertEqual((g.bentuk, g.pref, g.suhu, g.kategori), (["kopi"], ["pedas"], "", ""))


@patch("rekomendasi.cuaca.cuaca_terkini", return_value=CUACA_HUJAN)
class AsistenTest(TestCase):
    def setUp(self):
        cache.clear()
        isi_menu()

    def tanya(self, pesan, **kw):
        kw.setdefault("kondisi", "hujan")
        kw.setdefault("waktu", "malam")
        r = asisten.proses(pesan, jam=20, **kw)
        return r, [Menu.objects.get(id=i) for i in r["menu_ids"]]

    def test_minta_kopi_hanya_kopi(self, *_):
        for kalimat in ("kopi", "pengen ngopi", "kopii dong", "coffee please", "ngantuk nih"):
            _, menu = self.tanya(kalimat)
            self.assertTrue(menu, kalimat)
            for m in menu:
                self.assertEqual(m.kategori, "minuman", kalimat)
                self.assertIn("kopi", m.tag, f"{kalimat} → {m.nama}")

    def test_kopi_tanpa_susu(self, *_):
        _, menu = self.tanya("es kopi tanpa susu")
        self.assertEqual({m.nama for m in menu}, {"Americano", "V60"})

    def test_mie_tidak_keluar_nasi(self, *_):
        _, menu = self.tanya("mie pedas")
        self.assertEqual([m.nama for m in menu], ["Seafood Sambal Noodle"])
        _, menu = self.tanya("mi kuah")
        self.assertTrue(all("mie" in m.tag and "berkuah" in m.tag for m in menu))

    def test_alergi_dari_web_dan_kalimat(self, *_):
        r, menu = self.tanya("mau pasta", alergi_ui=["kacang"])
        self.assertEqual([m.nama for m in menu], ["Beef Creamy Carbonara"])
        self.assertIn("alergimu", r["balasan"])
        _, menu = self.tanya("aku alergi susu, mau kopi")
        self.assertTrue(menu and all("susu" not in m.alergen for m in menu))

    def test_batas_harga(self, *_):
        _, menu = self.tanya("nasi ayam di bawah 50rb")
        self.assertEqual([m.nama for m in menu], ["Mongolia Chicken Rice Bowl"])

    def test_alkohol_hanya_kalau_diminta(self, *_):
        _, menu = self.tanya("minuman dingin")
        self.assertFalse(any(m.beralkohol for m in menu))
        r, menu = self.tanya("bir dong")
        self.assertEqual([m.nama for m in menu], ["Bintang Can"])
        self.assertIn("21+", r["balasan"])

    def test_dua_permintaan_sekaligus(self, *_):
        _, menu = self.tanya("kopi sama kue")
        self.assertEqual({m.kategori for m in menu}, {"minuman", "dessert"})
        self.assertNotIn("Tiramisu", [m.nama for m in menu if m.kategori == "minuman"])

    def test_lanjutan_lebih_murah_dan_lainnya(self, *_):
        r, menu = self.tanya("kopi")
        termurah = min(m.harga for m in menu)
        r2, menu2 = self.tanya("yang lebih murah", konteks=r["konteks"])
        self.assertTrue(menu2 and all("kopi" in m.tag for m in menu2))
        if min(m.harga for m in Menu.objects.filter(kategori="minuman") if "kopi" in m.tag) < termurah:
            self.assertTrue(all(m.harga < termurah for m in menu2))
        else:  # yang ditampilkan sudah termasuk yang termurah → asisten bilang terus terang
            self.assertIn("paling murah", r2["balasan"])
        r3, menu3 = self.tanya("lainnya", konteks=r["konteks"])
        self.assertFalse({m.id for m in menu3} & set(r["menu_ids"]))
        self.assertTrue(all("kopi" in m.tag for m in menu3))

    def test_lanjutan_suhu(self, *_):
        r, _ = self.tanya("teh")
        _, menu = self.tanya("yang hangat aja", konteks=r["konteks"])
        self.assertEqual([m.nama for m in menu], ["Ginger Honey Tea"])

    def test_info_menu(self, *_):
        r, menu = self.tanya("tom yam pedas ga?")
        self.assertEqual(r["maksud"], "info")
        self.assertEqual([m.nama for m in menu], ["Tom Yam Goong"])
        self.assertIn("pedas", r["balasan"])
        self.assertIn("seafood", r["balasan"])

    def test_menu_disebut_plus_mirip(self, *_):
        r, menu = self.tanya("mau carbonara")
        self.assertEqual(r["maksud"], "spesifik")
        self.assertEqual(menu[0].nama, "Beef Creamy Carbonara")

    def test_menu_tidak_ada(self, *_):
        r, _ = self.tanya("mau bakso")
        self.assertEqual(r["maksud"], "tidak_dikenal")
        self.assertIn("bakso", r["balasan"])
        r, menu = self.tanya("bubur ayam ada?")
        self.assertIn("bubur ayam", r["balasan"])
        self.assertTrue(all("ayam" in m.tag for m in menu))

    def test_jenis_tidak_tersedia_tidak_diganti_jenis_lain(self, *_):
        Menu.objects.filter(nama__in=["Seafood Sambal Noodle"]).update(tersedia=False)
        cache.clear()
        r, menu = self.tanya("mie pedas")
        self.assertTrue(all("mie" in m.tag for m in menu))   # tidak boleh keluar nasi/menu lain

    def test_pilih_dari_daftar_tadi(self, *_):
        r, menu = self.tanya("yang pedas")
        for kalimat in ("dari ke 4 tadi mana yang paling enak", "kasi tau dong dari tadi paling kamu rekomendasikan",
                        "mana yang paling recommended?"):
            r2, menu2 = self.tanya(kalimat, konteks=r["konteks"])
            self.assertEqual(r2["maksud"], "pilih", kalimat)
            self.assertIn(menu2[0].id, r["menu_ids"], kalimat)       # dipilih DARI daftar tadi, bukan rekomendasi baru
            self.assertIn("rekomendasikan", r2["balasan"])
        r3, menu3 = self.tanya("yang paling murah dari tadi", konteks=r["konteks"])
        self.assertEqual(menu3[0].harga, min(m.harga for m in menu))

    def test_nomor_urut_kenapa_dan_keranjang(self, *_):
        r, menu = self.tanya("kopi")
        r2, menu2 = self.tanya("yang kedua gimana?", konteks=r["konteks"])
        self.assertEqual((r2["maksud"], menu2[0].id), ("urutan", r["menu_ids"][1]))
        r3, _ = self.tanya("kenapa?", konteks=r2["konteks"])
        self.assertEqual(r3["maksud"], "kenapa")
        r4, _ = self.tanya("masukin ke keranjang", konteks=r2["konteks"])
        self.assertEqual(r4["aksi"], {"tambah": r["menu_ids"][1]})
        r5, _ = self.tanya("masukin yang pertama ke keranjang", konteks=r["konteks"])
        self.assertEqual(r5["aksi"], {"tambah": r["menu_ids"][0]})

    def test_keranjang_menolak_alergen(self, *_):
        r, _ = self.tanya("mau carbonara")
        r2, _ = self.tanya("masukin ke keranjang", konteks=r["konteks"], alergi_ui=["susu"])
        self.assertEqual(r2["aksi"], {})
        self.assertIn("alergen", r2["balasan"])

    def test_obrolan(self, *_):
        self.assertEqual(self.tanya("kamu siapa")[0]["maksud"], "obrolan")
        self.assertEqual(self.tanya("wkwk")[0]["maksud"], "obrolan")
        self.assertEqual(self.tanya("bingung mau makan apa")[0]["maksud"], "bingung")
        r, _ = self.tanya("kasi tau dong menu yang enak")
        self.assertNotEqual(r["maksud"], "luar_topik")       # "kasi" bukan "kasir"

    def test_paling_murah_tanpa_konteks(self, *_):
        _, menu = self.tanya("kopi yang paling murah")
        self.assertEqual(menu[0].nama, "Americano")

    def test_salam_dibalas_dulu(self, *_):
        r, menu = self.tanya("halo selamat malam aku mau minta menu yang paling di rekomendasikan dong ?")
        self.assertTrue(r["balasan"].startswith("Selamat malam, Kak!"))
        self.assertIn("paling direkomendasikan", r["balasan"])
        self.assertTrue(menu)
        self.assertTrue(self.tanya("assalamualaikum, mau kopi")[0]["balasan"].startswith("Waalaikumsalam"))
        r, _ = self.tanya("halo")
        self.assertEqual(r["maksud"], "sapaan")
        self.assertIn("Selamat malam", r["balasan"])

    def test_kata_kasar_dibalas_lembut(self, *_):
        r, menu = self.tanya("bot goblok, mau nasi goreng")
        self.assertNotIn("goblok", r["balasan"].lower())
        self.assertIn("Mohon maaf", r["balasan"])
        self.assertTrue(menu and all("nasi goreng" in m.nama.lower() for m in menu))   # tetap dibantu
        r, menu = self.tanya("anjing lu")
        self.assertEqual((r["maksud"], menu), ("kasar", []))
        self.assertNotIn("anjing", r["balasan"].lower())
        self.assertNotIn("Mohon maaf", self.tanya("anjir mau steak")[0]["balasan"])   # seruan santai bukan makian

    def test_di_luar_menu_ke_waiter(self, *_):
        for kalimat in ("wifinya apa", "toiletnya di mana", "lokasi treehouse di mana", "jam buka sampai jam berapa?",
                        "bisa reservasi tempat?", "ada live music?"):
            r, menu = self.tanya(kalimat)
            self.assertEqual((r["maksud"], menu), ("luar_topik", []), kalimat)
            self.assertIn("waiter terdekat", r["balasan"], kalimat)

    def test_pemesanan_diarahkan(self, *_):
        for kalimat, kata in (("gimana cara pesan?", "keranjang"), ("bisa pesan lewat sini?", "keranjang"),
                              ("pesanan saya kok lama", "waiter"), ("bayarnya di mana", "kasir")):
            r, menu = self.tanya(kalimat)
            self.assertEqual((r["maksud"], menu), ("pemesanan", []), kalimat)
            self.assertIn(kata, r["balasan"], kalimat)
        self.assertEqual(self.tanya("harga sudah termasuk pajak?")[0]["maksud"], "pajak")

    def test_permintaan_menu_plus_pertanyaan_lain(self, *_):
        r, menu = self.tanya("mau kopi, sekalian wifinya apa ya")
        self.assertTrue(menu and all("kopi" in m.tag for m in menu))
        self.assertIn("Wi-Fi", r["penutup"])               # info susulan tampil setelah kartu menu
        r, menu = self.tanya("cara pesan nasi goreng gimana")
        self.assertTrue(menu)
        self.assertIn("keranjang", r["penutup"])

    def test_keluhan(self, *_):
        r, menu = self.tanya("kok gak nyambung sih")
        self.assertEqual((r["maksud"], menu), ("keluhan", []))

    def test_terima_kasih_tanpa_menu(self, *_):
        for kalimat in ("terimakasih ya kak", "makasih kak", "trims", "thank you"):
            r, menu = self.tanya(kalimat)
            self.assertEqual((r["maksud"], menu), ("terima_kasih", []), kalimat)

    def test_alkohol_untuk_anak_ditolak(self, *_):
        r, menu = self.tanya("kak minuman alkohol untuk anak anak boleh ga kak")
        self.assertEqual(r["maksud"], "alkohol_ditolak")
        self.assertIn("tidak boleh untuk anak-anak", r["balasan"])
        self.assertTrue(menu and not any(m.beralkohol for m in menu))

    def test_umur_diingat_sepanjang_obrolan(self, *_):
        r, _ = self.tanya("bir dong")
        r2, menu2 = self.tanya("aku umur 19", konteks=r["konteks"])        # nyambung ke permintaan bir tadi
        self.assertEqual(r2["maksud"], "alkohol_ditolak")
        self.assertIn("19 tahun", r2["balasan"])
        self.assertFalse(any(m.beralkohol for m in menu2))
        r3, menu3 = self.tanya("bir dong", konteks=r2["konteks"])          # umur masih diingat
        self.assertEqual(r3["maksud"], "alkohol_ditolak")
        r4, menu4 = self.tanya("umur aku 25 tahun", konteks=r["konteks"])
        self.assertTrue(menu4 and all(m.beralkohol for m in menu4))

    def test_tidak_paham_tanpa_menu(self, *_):
        for kalimat in ("gfxbfxbcfbcf", "!!!!!", "11111", "hmmmm", "apa ya"):
            r, menu = self.tanya(kalimat)
            self.assertEqual((r["maksud"], menu), ("tidak_paham", []), kalimat)
            self.assertIn("Mohon maaf", r["balasan"])
            self.assertNotIn("gfxb", r["balasan"])
        r, menu = self.tanya("mau bakso")
        self.assertEqual(menu, [])                                          # cukup minta maaf, tanpa menu
        self.assertTrue(self.tanya("rekomendasi dong")[1])                 # permintaan umum tetap dijawab menu

    def test_komentar_ke_halaman_ulasan(self, *_):
        for kalimat in ("kalo mau komentar di mana kak", "mau kasih review"):
            r, menu = self.tanya(kalimat)
            self.assertEqual((r["maksud"], menu), ("ulasan", []), kalimat)
            self.assertIn("Beri Ulasan", r["balasan"])

    def test_alergi_daging_dihindari_dan_diingat(self, *_):
        daging = lambda m: bool({"sapi", "ayam", "kambing", "bebek"} & set(m.tag))  # noqa: E731
        r, menu = self.tanya("aku alergi daging tolong rekomendasikan menu lain")
        self.assertIn("tanpa daging", r["balasan"])
        self.assertTrue(menu and not any(daging(m) for m in menu))
        r2, menu2 = self.tanya("mau nasi", konteks=r["konteks"])             # pantangan masih berlaku
        self.assertTrue(menu2 and all("nasi" in m.tag and not daging(m) for m in menu2))
        r3, menu3 = self.tanya("mau beef burger", konteks=r2["konteks"])      # minta yang dipantang → diingatkan
        self.assertEqual(menu3, [])
        self.assertIn("menghindari daging", r3["balasan"])

    def test_pantangan_lain(self, *_):
        for kalimat, cek in (("aku ga makan daging, mau nasi", lambda m: "ayam" not in m.tag and "sapi" not in m.tag),
                             ("aku tidak bisa makan ayam", lambda m: "ayam" not in m.tag),
                             ("pantang seafood, mau nasi goreng", lambda m: "seafood" not in m.tag),
                             ("aku alergi pedas", lambda m: "pedas" not in m.tag)):
            r, menu = self.tanya(kalimat)
            self.assertTrue(menu and all(cek(m) for m in menu), kalimat)
        r, _ = self.tanya("alergi udang")
        self.assertEqual(r["konteks"]["alergi"], ["seafood"])
        self.assertNotIn("seafood, seafood", r["balasan"])

    def test_alergi_di_luar_data_diarahkan_ke_waiter(self, *_):
        for kalimat in ("aku alergi bawang", "aku alergi merica tolong rekomendasikan menu", "ga bisa makan bawang putih",
                        "allergic to garlic", "saya alergi jamur dan nanas"):
            r, menu = self.tanya(kalimat)
            self.assertEqual((r["maksud"], menu), ("alergi_asing", []), kalimat)
            self.assertIn("waiter", r["balasan"], kalimat)
        r, _ = self.tanya("ga bisa makan bawang dan seafood")        # yang dikenal tetap dicatat
        self.assertIn("seafood", r["konteks"]["hindari"])
        self.assertEqual(r["konteks"]["alergi_asing"], ["bawang"])
        r2, menu2 = self.tanya("mau nasi", konteks=r["konteks"])       # pesan berikutnya: menu aman + pengingat
        self.assertTrue(menu2 and not any("seafood" in m.tag for m in menu2))
        self.assertIn("bawang", r2["penutup"])
        r3, menu3 = self.tanya("I am allergic to onion, any coffee?")
        self.assertEqual(r3["maksud"], "alergi_asing")
        self.assertNotIn("kopi", r3["konteks"].get("hindari", []))

    def test_alergi_tanpa_keterangan_ditanya(self, *_):
        r, menu = self.tanya("aku alergi")
        self.assertEqual((r["maksud"], menu), ("alergi_tanya", []))
        r2, menu2 = self.tanya("susu", konteks=r["konteks"])           # jawaban = alergi, bukan minta susu
        self.assertEqual(r2["konteks"]["alergi"], ["susu"])
        self.assertTrue(menu2 and not any("susu" in m.alergen for m in menu2))
        r3, _ = self.tanya("bawang", konteks=self.tanya("aku alergi")[0]["konteks"])
        self.assertEqual(r3["maksud"], "alergi_asing")

    def test_keranjang_tanpa_menu_jelas(self, *_):
        r, menu = self.tanya("masukin ke keranjang")
        self.assertEqual((r["maksud"], menu, r["aksi"]), ("keranjang_bingung", [], {}))

    def test_cepat(self, *_):
        r, _ = self.tanya("kopi dingin di bawah 40rb")
        self.assertLess(r["waktu_ms"], 300)


@patch("rekomendasi.views.cuaca_terkini", return_value=CUACA_HUJAN)
@patch("rekomendasi.cuaca.cuaca_terkini", return_value=CUACA_HUJAN)
class EndpointChatTest(TestCase):
    def setUp(self):
        cache.clear()
        isi_menu()
        meja = Meja.objects.create(nomor=7)
        self.kode = self.client.post("/api/meja/scan/", {"kode": meja.kode}, content_type="application/json").json()["kode"]

    def chat(self, pesan, **kw):
        return self.client.post("/api/chat/", {"kode": self.kode, "pesan": pesan, **kw}, content_type="application/json")

    def test_jawaban_lengkap(self, *_):
        d = self.chat("es kopi tanpa susu", alergi=["kacang"]).json()
        self.assertEqual(d["sumber"], "asisten")
        self.assertTrue(d["menu"])
        self.assertIn("alasan", d["menu"][0])
        self.assertIn("kopi dingin, tanpa susu", d["pemahaman"])
        self.assertEqual(d["konteks"]["alergi"], ["kacang"])
        d2 = self.chat("yang lebih murah", konteks=d["konteks"]).json()
        self.assertIn("paling murah", d2["balasan"])      # Americano 29rb sudah yang termurah
        self.assertEqual(d2["menu"][0]["nama"], "Americano")

    def test_aksi_keranjang_dikirim_ke_browser(self, *_):
        d = self.chat("mie pedas").json()
        d2 = self.chat("masukin ke keranjang", konteks=d["konteks"]).json()
        self.assertEqual(d2["aksi"], {"tambah": d["menu"][0]["id"]})
        self.assertEqual(d2["menu"][0]["id"], d["menu"][0]["id"])
        self.assertIn("penutup", d2)

    def test_konteks_rusak_tidak_error(self, *_):
        self.assertEqual(self.chat("lainnya", konteks={"grup": "x", "tampil": ["a", None]}).status_code, 200)
        self.assertEqual(self.chat("lainnya", konteks=[1, 2]).status_code, 200)

    def test_llm_hanya_menerjemahkan(self, *_):
        from .models import KonfigurasiAI

        konf = KonfigurasiAI.ambil()
        konf.penyedia, konf.api_key = "anthropic", "kunci-uji"
        konf.save()
        balasan = '{"konsep": ["teh", "pizza-ngarang"], "preferensi": ["hangat"], "kecuali": [], "harga_maks": null}'
        with patch("rekomendasi.chat.panggil_ai", return_value=balasan) as llm:
            d = self.chat("sesuatu yang bikin tenggorokan lega").json()
        llm.assert_called_once()
        self.assertEqual(d["sumber"], "asisten+llm")
        self.assertEqual([m["nama"] for m in d["menu"]], ["Ginger Honey Tea"])
        with patch("rekomendasi.chat.panggil_ai") as llm:
            self.chat("kopi")  # dipahami sendiri → LLM tidak dipanggil
        llm.assert_not_called()


@patch("rekomendasi.lab_ai.cuaca_terkini", return_value=CUACA_HUJAN)
@patch("rekomendasi.cuaca.cuaca_terkini", return_value=CUACA_HUJAN)
class LabAsistenTest(TestCase):
    def setUp(self):
        cache.clear()
        isi_menu()

    def test_hanya_admin(self, *_):
        self.assertEqual(self.client.get("/api/admin/lab-ai/asisten/").status_code, 401)

    def test_uji_dan_coba(self, *_):
        from .tests_ai import masuk_admin

        masuk_admin(self.client)
        d = self.client.get("/api/admin/lab-ai/asisten/").json()
        self.assertEqual(d["kasus"], len(__import__("rekomendasi.asisten_uji", fromlist=["KASUS"]).KASUS))
        self.assertEqual(d["ketepatan_menu"], 1.0)   # tidak ada menu salah jenis yang keluar
        d = self.client.post("/api/admin/lab-ai/asisten/coba/", {"pesan": "kopii dingin tanpa susu"},
                             content_type="application/json").json()
        self.assertEqual(d["koreksi"], {"kopii": "kopi"})
        self.assertEqual(d["grup"][0]["ringkas"], "kopi dingin, tanpa susu")
