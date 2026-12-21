"""Uji keamanan sesi meja, rate limit, login admin, dan reset model CBF. Jalankan: python manage.py test"""

from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token

from menu.models import Menu, Reaksi
from rekomendasi import cbf

from .models import Meja
from .sesi import buat_token, meja_dari_token

CUACA_PALSU = {"ok": True, "kondisi": "hujan", "suhu": 26, "deskripsi": "Hujan", "lokasi": "Batam"}


class DasarTest(TestCase):
    def setUp(self):
        cache.clear()
        self.meja = Meja.objects.create(nomor=1)
        self.menu = Menu.objects.create(nama="Lemon Tea", kategori="minuman", subkategori="Tea", harga=25000)

    def scan(self, kode=None):
        return self.client.post("/api/meja/scan/", {"kode": kode or self.meja.kode}, content_type="application/json")

    def token(self):
        return self.scan().json()["kode"]

    def like(self, kode, pemilih="pemilih-uji-001", nilai=1):
        return self.client.post(
            f"/api/menu/{self.menu.id}/reaksi/", {"kode": kode, "pemilih": pemilih, "nilai": nilai},
            content_type="application/json",
        )


@patch("rekomendasi.views.cuaca_terkini", return_value=CUACA_PALSU)
@patch("rekomendasi.cuaca.cuaca_terkini", return_value=CUACA_PALSU)
class SesiMejaTest(DasarTest):
    def test_scan_memberi_token_bukan_kode_qr(self, *_):
        d = self.scan().json()
        self.assertEqual(d["nomor"], 1)
        self.assertNotEqual(d["kode"], self.meja.kode)
        self.assertEqual(d["berlaku_detik"], 120 * 60)

    def test_token_sesi_bisa_dipakai(self, *_):
        self.assertEqual(self.like(self.token()).status_code, 200)
        self.assertEqual(Reaksi.objects.count(), 1)

    def test_kode_qr_mentah_ditolak(self, *_):
        self.assertEqual(self.like(self.meja.kode).status_code, 403)
        r = self.client.post("/api/ulasan/", {"kode": self.meja.kode, "rating": 5}, content_type="application/json")
        self.assertEqual(r.status_code, 403)
        r = self.client.post("/api/chat/", {"kode": self.meja.kode, "pesan": "halo"}, content_type="application/json")
        self.assertEqual(r.status_code, 403)

    def test_token_palsu_ditolak(self, *_):
        t = self.token()
        self.assertIsNone(meja_dari_token(t[:-3] + "abc"))
        self.assertIsNone(meja_dari_token("asal-asalan"))
        self.assertIsNone(meja_dari_token(""))

    def test_token_kedaluwarsa(self, *_):
        t = buat_token(self.meja)
        self.assertEqual(meja_dari_token(t), self.meja)
        with override_settings(SESI_MEJA_MENIT=0):
            with patch("django.core.signing.time.time", return_value=timezone.now().timestamp() + 5):
                self.assertIsNone(meja_dari_token(t))

    def test_meja_dinonaktifkan_membatalkan_token(self, *_):
        t = self.token()
        self.meja.aktif = False
        self.meja.save()
        self.assertEqual(self.like(t).status_code, 403)

    def test_rate_limit_reaksi(self, *_):
        t = self.token()
        kode = [self.like(t, pemilih=f"pemilih-palsu-{i:04d}").status_code for i in range(65)]
        self.assertEqual(kode[:60], [200] * 60)
        self.assertEqual(kode[-1], 429)  # spam like dengan ID pemilih acak dihentikan

    def test_rate_limit_scan_dan_kunjungan(self, *_):
        from analytics.models import Kunjungan

        hasil = [self.scan().status_code for _ in range(21)]
        self.assertEqual(hasil[:20], [200] * 20)
        self.assertEqual(hasil[-1], 429)
        self.assertEqual(Kunjungan.objects.count(), 1)  # scan berulang dari IP sama dihitung sekali

    def test_chat_riwayat_bukan_list_tidak_error(self, *_):
        r = self.client.post(
            "/api/chat/", {"kode": self.token(), "pesan": "halo", "riwayat": {"x": 1}}, content_type="application/json"
        )
        self.assertEqual(r.status_code, 200)


class LoginAdminTest(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("admin", password="rahasia-panjang-123", is_staff=True)

    def login(self, password="rahasia-panjang-123", username="admin"):
        return self.client.post("/api/admin/login/", {"username": username, "password": password})

    def test_login_berhasil(self):
        self.assertIn("token", self.login().json())

    def test_lima_kali_salah_dikunci(self):
        for _ in range(5):
            self.assertEqual(self.login("salah").status_code, 400)
        self.assertEqual(self.login().status_code, 429)  # password benar pun ditahan sementara

    def test_token_kedaluwarsa(self):
        token = self.login().json()["token"]
        auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
        self.assertEqual(self.client.get("/api/admin/statistik/", **auth).status_code, 200)
        Token.objects.filter(key=token).update(created=timezone.now() - timedelta(hours=13))
        self.assertEqual(self.client.get("/api/admin/statistik/", **auth).status_code, 401)
        self.assertFalse(Token.objects.filter(key=token).exists())
        self.assertNotEqual(self.login().json()["token"], token)  # login ulang dapat token baru


class ModelCBFLintasWorkerTest(TestCase):
    def setUp(self):
        cache.clear()
        cbf.reset_model()

    def test_model_dibangun_ulang_kalau_versi_berubah(self):
        m1 = cbf.model_terkini()
        self.assertIs(cbf.model_terkini(), m1)
        # Simulasi worker lain yang mengubah menu: hanya versi di cache bersama yang berubah
        cache.set(cbf.KUNCI_VERSI, "versi-dari-worker-lain", None)
        self.assertIsNot(cbf.model_terkini(), m1)
