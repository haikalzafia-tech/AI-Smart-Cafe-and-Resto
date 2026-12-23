"""PLG-06 & PLG-07: rekomendasi content-based filtering (CBF).

Cara kerja singkat:
1. Setiap menu diubah menjadi "dokumen" berisi ciri-cirinya: kategori, subkategori,
   tag, suhu, rentang harga, dan kata dari deskripsi.
2. Dokumen diubah menjadi vektor TF-IDF (scikit-learn). Ciri yang jarang muncul
   (misalnya tag "seafood") mendapat bobot lebih besar daripada ciri yang umum.
3. Kemiripan dua menu = cosine similarity antara kedua vektornya (0 sampai 1).
4. Profil selera pelanggan = rata-rata vektor menu yang ia sukai / masukkan ke
   keranjang, dikurangi sebagian vektor menu yang tidak ia sukai. Menu yang paling
   mirip dengan profil itulah yang direkomendasikan.

Bagian `ModelCBF` tidak menyentuh database supaya mudah diuji dan dievaluasi
(lihat backend/evaluasi/). Bagian di bawahnya membaca database Django.
"""

import re
import threading
import uuid

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Bobot = berapa kali ciri diulang di dokumen. Tag paling menggambarkan rasa menu.
BOBOT_TAG = 3
BOBOT_SUBKATEGORI = 2
BOBOT_LAIN = 1
BOBOT_TIDAK_SUKA = 0.5  # seberapa kuat dislike "mendorong menjauh" profil
MIN_RIWAYAT = 2  # minimal menu disukai/di keranjang sebelum rekomendasi personal muncul

KATA_UMUM = {
    "and", "with", "the", "of", "in", "on", "or", "a", "an", "for", "to", "dan", "dengan", "atau",
    "yang", "di", "ke", "pukul", "tersedia", "per", "pcs", "pax", "served", "choice", "your",
}


def _token(teks):
    return re.sub(r"[^a-z0-9]+", "_", str(teks).lower()).strip("_")


def rentang_harga(harga):
    if harga < 40000:
        return "hemat"
    if harga <= 70000:
        return "sedang"
    return "premium"


def ciri_menu(m):
    """Daftar token ciri sebuah menu. `m` boleh dict atau objek Menu."""
    ambil = (lambda k: m.get(k)) if isinstance(m, dict) else (lambda k: getattr(m, k))
    ciri = [f"kategori_{_token(ambil('kategori'))}"] * BOBOT_LAIN
    ciri += [f"sub_{_token(ambil('subkategori'))}"] * BOBOT_SUBKATEGORI
    ciri += [f"suhu_{_token(ambil('suhu'))}"] * BOBOT_LAIN
    ciri += [f"harga_{rentang_harga(ambil('harga') or 0)}"] * BOBOT_LAIN
    for t in ambil("tag") or []:
        ciri += [f"tag_{_token(t)}"] * BOBOT_TAG
    deskripsi = re.sub(r"tersedia pukul.*", "", str(ambil("deskripsi") or "").lower())
    ciri += [w for w in re.findall(r"[a-z]+", deskripsi) if len(w) > 2 and w not in KATA_UMUM]
    return ciri


class ModelCBF:
    """Model kemiripan menu. Dibangun dari daftar menu (dict atau objek Menu yang punya `id`)."""

    def __init__(self, daftar_menu):
        daftar_menu = list(daftar_menu)
        self.ids = [m["id"] if isinstance(m, dict) else m.id for m in daftar_menu]
        self.posisi = {mid: i for i, mid in enumerate(self.ids)}
        self.vektorizer = TfidfVectorizer(analyzer=ciri_menu, sublinear_tf=True)
        self.X = self.vektorizer.fit_transform(daftar_menu) if daftar_menu else None
        self.kemiripan = cosine_similarity(self.X) if daftar_menu else np.zeros((0, 0))

    def __len__(self):
        return len(self.ids)

    def mirip(self, menu_id, jumlah=4, boleh=None):
        """Menu paling mirip dengan `menu_id`. Hasil: list (id, skor). `boleh` = set id yang boleh muncul."""
        i = self.posisi.get(menu_id)
        if i is None:
            return []
        hasil = []
        for j in np.argsort(-self.kemiripan[i], kind="stable"):
            mid = self.ids[j]
            if mid == menu_id or (boleh is not None and mid not in boleh):
                continue
            hasil.append((mid, float(self.kemiripan[i, j])))
            if len(hasil) == jumlah:
                break
        return hasil

    def vektor_profil(self, suka_ids, tidak_suka_ids=()):
        """Rata-rata vektor menu yang disukai dikurangi sebagian rata-rata yang tidak disukai."""
        suka = [self.posisi[m] for m in suka_ids if m in self.posisi]
        if not suka:
            return None
        profil = np.asarray(self.X[suka].mean(axis=0))
        tidak = [self.posisi[m] for m in tidak_suka_ids if m in self.posisi]
        if tidak:
            profil = profil - BOBOT_TIDAK_SUKA * np.asarray(self.X[tidak].mean(axis=0))
        return profil

    def skor_profil(self, suka_ids, tidak_suka_ids=()):
        """Skor kecocokan setiap menu dengan selera pelanggan: dict id -> skor (-1..1)."""
        profil = self.vektor_profil(suka_ids, tidak_suka_ids)
        if profil is None:
            return {}
        skor = cosine_similarity(profil, self.X)[0]
        return {mid: float(s) for mid, s in zip(self.ids, skor)}

    def penjelas(self, menu_id, suka_ids):
        """Menu yang disukai pelanggan yang paling mirip dengan `menu_id` (untuk teks alasan)."""
        i = self.posisi.get(menu_id)
        kandidat = [m for m in suka_ids if m in self.posisi and m != menu_id]
        if i is None or not kandidat:
            return None
        return max(kandidat, key=lambda m: self.kemiripan[i, self.posisi[m]])


def gabung_skor(skor_cbf, skor_aturan, bobot_cbf=0.6):
    """PLG-07 hybrid: normalisasi kedua skor ke 0..1 lalu dijumlah berbobot."""

    def normal(d):
        if not d:
            return {}
        lo, hi = min(d.values()), max(d.values())
        return {k: (v - lo) / (hi - lo) if hi > lo else 0.0 for k, v in d.items()}

    a, b = normal(skor_cbf), normal(skor_aturan)
    return {k: bobot_cbf * a.get(k, 0) + (1 - bobot_cbf) * b.get(k, 0) for k in set(a) | set(b)}


# ---------- Bagian yang membaca database ----------

_kunci = threading.Lock()
_model = None
_versi_model = None
KUNCI_VERSI = "cbf_versi_model"


def _versi_bersama():
    """Versi model di cache bersama. Berubah setiap kali menu disimpan/dihapus di worker mana pun."""
    from django.core.cache import cache

    versi = cache.get(KUNCI_VERSI)
    if versi is None:
        versi = uuid.uuid4().hex
        cache.add(KUNCI_VERSI, versi, None)
        versi = cache.get(KUNCI_VERSI, versi)
    return versi


def reset_model(**_):
    """Dipanggil saat data menu berubah (lihat apps.py). Semua worker akan membangun ulang modelnya."""
    from django.core.cache import cache

    global _model
    with _kunci:
        _model = None
    cache.set(KUNCI_VERSI, uuid.uuid4().hex, None)


def model_terkini():
    """Model CBF untuk semua menu non-alkohol. Disimpan di memori, dibangun ulang kalau versinya berubah."""
    global _model, _versi_model
    versi = _versi_bersama()
    with _kunci:
        if _model is None or _versi_model != versi:
            from menu.models import Menu

            semua = Menu.objects.filter(beralkohol=False).exclude(kategori__in=["alkohol", "lainnya"])
            _model, _versi_model = ModelCBF(semua), versi
        return _model


def menu_boleh(alergi=()):
    """Id menu yang boleh direkomendasikan: tersedia, tidak beralkohol, dan bebas alergen tamu."""
    from menu.models import Menu

    alergi = set(alergi or ())
    return {
        mid for mid, alergen in Menu.objects.filter(tersedia=True, beralkohol=False)
        .exclude(kategori__in=["alkohol", "lainnya"])
        .values_list("id", "alergen")
        if not alergi & set(alergen or [])
    }


def riwayat_pelanggan(pemilih, keranjang_ids=()):
    """(suka_ids, tidak_suka_ids) dari tabel Reaksi + isi keranjang (dikirim dari browser)."""
    from menu.models import Reaksi

    suka, tidak = [], []
    if pemilih:
        for menu_id, nilai in Reaksi.objects.filter(pemilih=pemilih).values_list("menu_id", "nilai"):
            (suka if nilai == 1 else tidak).append(menu_id)
    suka += [m for m in keranjang_ids if m not in suka and m not in tidak]
    return suka, tidak
