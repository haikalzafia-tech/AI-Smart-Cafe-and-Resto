"""Sesi meja: token bertanda tangan yang dibuat server saat pelanggan scan QR.

Kode QR di meja bersifat permanen, jadi kode itu sendiri tidak boleh dipakai
sebagai "kunci" untuk like/dislike, ulasan, atau chat. Saat scan, server
memberikan token sesi yang:
- ditandatangani dengan SECRET_KEY (tidak bisa dipalsukan),
- punya masa berlaku (SESI_MEJA_MENIT, bawaan 120 menit),
- otomatis tidak berlaku kalau meja dinonaktifkan atau QR-nya diganti.
"""

from django.conf import settings
from django.core import signing
from django.core.cache import cache

SALT = "meja.sesi"


def durasi_detik():
    return int(getattr(settings, "SESI_MEJA_MENIT", 120)) * 60


def buat_token(meja):
    # Kode QR ikut ditandatangani: kalau QR meja diganti, token lama ikut mati.
    return signing.dumps({"m": meja.pk, "k": meja.kode}, salt=SALT, compress=True)


def meja_dari_token(token):
    """Meja aktif milik token, atau None kalau token palsu, kedaluwarsa, atau mejanya nonaktif."""
    from .models import Meja

    token = str(token or "").strip()
    if not token or len(token) > 300:
        return None
    try:
        data = signing.loads(token, salt=SALT, max_age=durasi_detik())
    except signing.BadSignature:  # termasuk SignatureExpired
        return None
    if not isinstance(data, dict):
        return None
    return Meja.objects.filter(pk=data.get("m"), kode=data.get("k"), aktif=True).first()


def ip_klien(request):
    """IP pengirim. X-Forwarded-For hanya dipercaya kalau PAKAI_PROXY=True (server di belakang nginx dll.)."""
    if getattr(settings, "PAKAI_PROXY", False):
        xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if xff:
            return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or "tanpa-ip"


def batasi(kunci, maks, detik):
    """Rate limit sederhana berbasis cache. True kalau masih boleh."""
    cache.add(kunci, 0, detik)
    try:
        jumlah = cache.incr(kunci)
    except ValueError:  # kunci kedaluwarsa di antara add dan incr
        cache.set(kunci, 1, detik)
        jumlah = 1
    return jumlah <= maks
