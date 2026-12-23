"""PLG-02: SISTEM PAKAR rekomendasi menu (materi Pertemuan 4) dengan certainty factor (CF).

Komponen sistem pakar di file ini:
- Knowledge base : aturan dari admin (tabel AturanRekomendasi) + pengetahuan domain di ATURAN_PAKAR
                   (suhu menu vs cuaca, menu vs waktu) + bukti dari like/dislike tamu.
- Inference      : forward chaining. Fakta (cuaca, waktu) → setiap aturan yang cocok "menyala" dan
                   memberi bukti ber-CF untuk sebuah menu → CF digabung dengan rumus MYCIN.
- Explanation    : setiap menu menyimpan daftar bukti (kode aturan, alasan, CF), jadi web bisa
                   menjelaskan "kenapa menu ini disarankan" dan seberapa yakin sistemnya.

Rumus penggabungan CF (MYCIN):
  CF1, CF2 ≥ 0      → CF1 + CF2 × (1 − CF1)
  CF1, CF2 < 0      → CF1 + CF2 × (1 + CF1)
  tanda berbeda     → (CF1 + CF2) / (1 − min(|CF1|, |CF2|))

Bagian `hitung_skor` dan `pilih` tidak menyentuh database supaya mudah diuji.
"""

from dataclasses import dataclass, field

from .cuaca import LABEL_CUACA, LABEL_WAKTU

JUMLAH_DEFAULT = 5

# Pengetahuan pakar (forward chaining): kondisi → CF untuk menu dengan suhu tertentu
ATURAN_PAKAR = {
    # kode: (cuaca, suhu menu, CF, alasan)
    "C1": ("hujan", "hangat", 0.6, "Hangat, pas dinikmati saat hujan"),
    "C2": ("hujan", "fleksibel", 0.2, "Bisa dipesan hangat saat hujan"),
    "C3": ("hujan", "dingin", -0.6, "Kurang cocok, terlalu dingin saat hujan"),
    "C4": ("panas", "dingin", 0.6, "Segar untuk cuaca panas"),
    "C5": ("panas", "fleksibel", 0.2, "Bisa dipesan dingin saat panas"),
    "C6": ("panas", "hangat", -0.5, "Kurang cocok, terlalu panas untuk cuaca terik"),
    "C7": ("cerah", "dingin", 0.3, "Segar di hari yang cerah"),
    "C8": ("cerah", "hangat", -0.15, "Kurang pas di hari yang cerah"),
    "C9": ("berawan", "hangat", 0.15, "Hangat untuk langit berawan"),
}
CF_WAKTU = {
    # kode: (waktu, syarat, CF, alasan)
    "W1": ("pagi", "kopi/sarapan/roti", 0.4, "Teman pagi yang pas"),
    "W2": ("siang", "makanan berat/nasi", 0.3, "Makan siang yang mengenyangkan"),
    "W3": ("sore", "camilan/kopi/dessert", 0.3, "Cocok buat santai sore"),
    "W4": ("malam", "menu hangat", 0.2, "Hangat untuk malam hari"),
}
CF_BEST_SELLER = 0.3


def gabung_cf(cf1, cf2):
    """Penggabungan dua certainty factor dengan rumus MYCIN (hasil tetap di −1..1)."""
    if cf1 >= 0 and cf2 >= 0:
        return cf1 + cf2 * (1 - cf1)
    if cf1 < 0 and cf2 < 0:
        return cf1 + cf2 * (1 + cf1)
    pembagi = 1 - min(abs(cf1), abs(cf2))
    return (cf1 + cf2) / pembagi if pembagi else 0.0


def cf_aturan_admin(prioritas, spesifik):
    """Prioritas 1–5 dan jumlah syarat spesifik (cuaca/waktu, 0–2) → CF 0,58–0,95."""
    return min(0.95, 0.5 + 0.08 * prioritas + 0.05 * spesifik)


@dataclass
class Kandidat:
    id: int
    nama: str
    kategori: str
    subkategori: str
    suhu: str
    tag: list
    best_seller: bool = False
    suka: int = 0
    tidak_suka: int = 0
    suka_kondisi: int = 0
    tidak_suka_kondisi: int = 0
    skor: float = 0
    cf: float = 0
    alasan: list = field(default_factory=list)  # (cf, teks), untuk kompatibilitas
    bukti: list = field(default_factory=list)  # {"kode", "teks", "cf"} – mekanisme penjelasan

    @property
    def alasan_utama(self):
        positif = [b for b in self.bukti if b["cf"] > 0]
        if not positif:
            return "Pilihan favorit di Treehouse"
        return max(positif, key=lambda b: b["cf"])["teks"]

    @property
    def kecocokan(self):
        """CF akhir sebagai persen (0–100) untuk ditampilkan ke tamu."""
        return round(max(0.0, self.cf) * 100)


def _batas(x, bawah, atas):
    return max(bawah, min(atas, x))


def _teks_aturan(cuaca, waktu):
    c, w = LABEL_CUACA.get(cuaca, ""), LABEL_WAKTU.get(waktu, "").lower()
    if cuaca != "semua" and waktu != "semua":
        return f"Pilihan kami saat {c.lower()} di {w} hari"
    if cuaca != "semua":
        return f"Pas untuk cuaca {c.lower()}"
    if waktu != "semua":
        return f"Cocok dinikmati {w} hari"
    return "Rekomendasi spesial Treehouse"


def kumpulkan_bukti(k, kondisi, waktu, aturan):
    """Forward chaining: semua aturan yang cocok dengan fakta (kondisi, waktu) → daftar bukti ber-CF."""
    bukti = []
    tag = set(k.tag or [])

    # 1. Aturan dari admin (knowledge base yang bisa diubah tanpa kode): ambil yang paling kuat
    terbaik = None
    for a_cuaca, a_waktu, prioritas in aturan:
        if a_cuaca not in ("semua", kondisi) or a_waktu not in ("semua", waktu):
            continue
        spesifik = (a_cuaca != "semua") + (a_waktu != "semua")
        cf = cf_aturan_admin(prioritas, spesifik)
        if terbaik is None or cf > terbaik[0]:
            terbaik = (cf, a_cuaca, a_waktu, prioritas)
    if terbaik:
        cf, a_cuaca, a_waktu, prioritas = terbaik
        bukti.append({"kode": f"A·{a_cuaca}/{a_waktu}/P{prioritas}", "teks": _teks_aturan(a_cuaca, a_waktu), "cf": round(cf, 3)})

    # 2. Pengetahuan pakar: suhu menu vs cuaca
    for kode, (c, suhu, cf, teks) in ATURAN_PAKAR.items():
        if kondisi == c and k.suhu == suhu:
            bukti.append({"kode": kode, "teks": teks, "cf": cf})

    # 3. Pengetahuan pakar: menu vs waktu
    if waktu == "pagi" and tag & {"kopi", "sarapan", "roti"}:
        kode = "W1"
    elif waktu == "siang" and k.kategori == "makanan" and tag & {"berat", "nasi"}:
        kode = "W2"
    elif waktu == "sore" and (tag & {"snack", "kopi"} or k.kategori == "dessert"):
        kode = "W3"
    elif waktu == "malam" and k.suhu == "hangat":
        kode = "W4"
    else:
        kode = None
    if kode:
        bukti.append({"kode": kode, "teks": CF_WAKTU[kode][3], "cf": CF_WAKTU[kode][2]})

    # 4. Bukti dari tamu (PLG-04): like saat kondisi cuaca yang sama lebih kuat daripada like umum
    bersih_kondisi = k.suka_kondisi - k.tidak_suka_kondisi
    if kondisi and bersih_kondisi:
        cf = round(_batas(0.1 * bersih_kondisi, -0.5, 0.6), 3)
        teks = (f"Paling disukai tamu saat {LABEL_CUACA[kondisi].lower()}" if cf > 0
                else f"Kurang disukai tamu saat {LABEL_CUACA[kondisi].lower()}")
        bukti.append({"kode": "L1", "teks": teks, "cf": cf})
    bersih = k.suka - k.tidak_suka
    if bersih:
        cf = round(_batas(0.03 * bersih, -0.3, 0.3), 3)
        bukti.append({"kode": "L2", "teks": "Favorit pengunjung" if cf > 0 else "Sering tidak disukai pengunjung", "cf": cf})

    if k.best_seller:
        bukti.append({"kode": "B1", "teks": "Best seller Treehouse", "cf": CF_BEST_SELLER})
    return bukti


def hitung_skor(k, kondisi, waktu, aturan, jam=0):
    """Isi k.bukti, k.cf, dan k.skor. `aturan` = list (cuaca, waktu, prioritas) milik menu ini."""
    k.bukti = kumpulkan_bukti(k, kondisi, waktu, aturan)
    cf = 0.0
    for b in k.bukti:
        cf = gabung_cf(cf, b["cf"])
    k.cf = round(cf, 4)
    k.alasan = [(b["cf"], b["teks"]) for b in k.bukti if b["cf"] > 0]
    # Skor urut = CF × 100, ditambah variasi kecil per jam (0–0,8) supaya daftar tidak selalu sama persis
    k.skor = k.cf * 100 + ((k.id * 7 + jam * 13) % 5) * 0.2
    return k


def langkah_cf(bukti):
    """Langkah penggabungan CF satu per satu (untuk halaman Lab AI)."""
    cf, langkah = 0.0, []
    for b in bukti:
        sebelum = cf
        cf = gabung_cf(cf, b["cf"])
        langkah.append({**b, "sebelum": round(sebelum, 4), "sesudah": round(cf, 4)})
    return langkah


def pilih(kandidat, jumlah=JUMLAH_DEFAULT):
    """Ambil skor tertinggi dengan variasi: maks 1 per subkategori, maks 2 per kategori, minimal 1 minuman."""
    urut = sorted(kandidat, key=lambda k: (-k.skor, k.id))
    hasil, per_kat, per_sub = [], {}, set()
    for k in urut:
        if len(hasil) == jumlah:
            break
        if k.subkategori in per_sub or per_kat.get(k.kategori, 0) >= 2:
            continue
        hasil.append(k)
        per_sub.add(k.subkategori)
        per_kat[k.kategori] = per_kat.get(k.kategori, 0) + 1

    if hasil and not any(k.kategori == "minuman" for k in hasil):
        minuman = next((k for k in urut if k.kategori == "minuman" and k not in hasil), None)
        if minuman:
            hasil[-1] = minuman

    # Kalau aturan variasi membuat daftar kurang dari jumlah, isi dengan skor tertinggi berikutnya
    for k in urut:
        if len(hasil) >= jumlah:
            break
        if k not in hasil:
            hasil.append(k)
    return sorted(hasil, key=lambda k: -k.skor)


def judul_rekomendasi(kondisi, waktu):
    if kondisi == "hujan":
        return "Lagi hujan, yang hangat-hangat dulu yuk"
    if kondisi == "panas":
        return "Cuaca lagi panas, yang segar-segar dulu"
    if kondisi == "cerah":
        return "Hari cerah, pas buat yang segar"
    if kondisi == "berawan":
        return "Langit berawan, santai dulu di Treehouse"
    return {
        "pagi": "Selamat pagi, mulai harimu dengan ini",
        "siang": "Waktunya makan siang",
        "sore": "Teman santai sore ini",
        "malam": "Menu hangat untuk malam ini",
    }[waktu]


def _tanpa_alergen(menu_qs, alergi):
    """P10 keamanan alergi: buang menu yang mengandung alergen tamu."""
    if not alergi:
        return list(menu_qs)
    alergi = set(alergi)
    return [m for m in menu_qs if not alergi & set(m.alergen or [])]


def _kandidat(kondisi, waktu, jam=0, alergi=()):
    """Hitung CF semua menu yang boleh direkomendasikan. Mengembalikan (peta_menu, kandidat)."""
    from django.db.models import Count, IntegerField, Q, Value

    from menu.models import Menu

    from .models import AturanRekomendasi

    if kondisi:
        per_kondisi = {
            "suka_k": Count("reaksi", filter=Q(reaksi__nilai=1, reaksi__cuaca=kondisi)),
            "tidak_k": Count("reaksi", filter=Q(reaksi__nilai=-1, reaksi__cuaca=kondisi)),
        }
    else:  # cuaca tidak diketahui: like per kondisi tidak dipakai
        per_kondisi = {"suka_k": Value(0, IntegerField()), "tidak_k": Value(0, IntegerField())}
    menu_qs = (
        Menu.objects.filter(tersedia=True, beralkohol=False)
        .exclude(kategori__in=["alkohol", "lainnya"])
        .annotate(
            jml_suka=Count("reaksi", filter=Q(reaksi__nilai=1)),
            jml_tidak_suka=Count("reaksi", filter=Q(reaksi__nilai=-1)),
            **per_kondisi,
        )
    )
    peta_menu = {m.id: m for m in _tanpa_alergen(menu_qs, alergi)}

    aturan = {}
    for a in AturanRekomendasi.objects.filter(aktif=True, menu_id__in=peta_menu.keys()):
        aturan.setdefault(a.menu_id, []).append((a.cuaca, a.waktu, a.prioritas))

    kandidat = [
        hitung_skor(
            Kandidat(
                id=m.id, nama=m.nama, kategori=m.kategori, subkategori=m.subkategori, suhu=m.suhu,
                tag=m.tag, best_seller=m.best_seller, suka=m.jml_suka, tidak_suka=m.jml_tidak_suka,
                suka_kondisi=m.suka_k, tidak_suka_kondisi=m.tidak_k,
            ),
            kondisi, waktu, aturan.get(m.id, []), jam,
        )
        for m in peta_menu.values()
    ]
    return peta_menu, kandidat


def rekomendasikan(kondisi, waktu, jumlah=JUMLAH_DEFAULT, jam=0, alergi=()):
    """Versi yang membaca database. Mengembalikan list (Menu, alasan)."""
    return [(m, k.alasan_utama) for m, k in rekomendasikan_detail(kondisi, waktu, jumlah, jam, alergi)]


def rekomendasikan_detail(kondisi, waktu, jumlah=JUMLAH_DEFAULT, jam=0, alergi=()):
    """Seperti `rekomendasikan`, tetapi mengembalikan (Menu, Kandidat) lengkap dengan CF dan bukti."""
    peta_menu, kandidat = _kandidat(kondisi, waktu, jam, alergi)
    return [(peta_menu[k.id], k) for k in pilih(kandidat, jumlah)]


def jelaskan_menu(menu_id, kondisi, waktu, jam=0):
    """Mekanisme penjelasan untuk satu menu: bukti, langkah CF, peringkat, dan apakah masuk 5 besar."""
    peta_menu, kandidat = _kandidat(kondisi, waktu, jam)
    k = next((x for x in kandidat if x.id == menu_id), None)
    if k is None:
        return None
    urut = sorted(kandidat, key=lambda x: (-x.skor, x.id))
    terpilih = {x.id for x in pilih(kandidat)}
    return {
        "menu": {"id": k.id, "nama": k.nama, "kategori": k.kategori, "suhu": k.suhu},
        "langkah": langkah_cf(k.bukti),
        "cf": k.cf,
        "kecocokan": k.kecocokan,
        "peringkat": urut.index(k) + 1,
        "jumlah_kandidat": len(urut),
        "terpilih": k.id in terpilih,
        "alasan": k.alasan_utama,
    }


def skor_aturan_semua(kondisi, waktu, jam=0, alergi=()):
    """PLG-07: skor aturan waktu/cuaca setiap menu, dipakai untuk rekomendasi hybrid."""
    peta_menu, kandidat = _kandidat(kondisi, waktu, jam, alergi)
    return peta_menu, {k.id: k.skor for k in kandidat}, {k.id: k.alasan_utama for k in kandidat}
