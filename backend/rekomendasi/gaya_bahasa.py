"""Gaya bahasa asisten: ramah dan santai seperti waiter Treehouse.

Isi modul ini:
- deteksi salam, kata kasar, keluhan, pertanyaan di luar menu, dan pertanyaan soal pemesanan;
- kalimat balasan salam (mengikuti salam tamu & jam sekarang), pembuka yang menanggapi permintaan
  sebelum memberi rekomendasi, dan penutup yang mengajak lanjut ngobrol.

Prinsip: tamu dipanggil "Kak", selalu sopan, kata kasar TIDAK pernah diulang, tidak pernah membalas kasar.
Variasi kalimat dipilih dari isi pesan (deterministik), jadi jawaban tidak terasa kaku tapi tetap bisa diuji.
"""

import re

LABEL_WAKTU_SALAM = {"pagi": "pagi", "siang": "siang", "sore": "sore", "malam": "malam"}

# ---------------------------------------------------------------------------
# Deteksi
# ---------------------------------------------------------------------------

POLA_SALAM = re.compile(
    r"^\W*(assalamu\s?'?alaikum(?:\s+wr\.?\s*wb\.?)?|ass?alamualaikum|asw|selamat\s+(pagi|siang|sore|malam)|"
    r"good\s+(morning|afternoon|evening)|halo+|hal+o|hallo|helo|hai+|hi+|hello|hey|permisi|misi|"
    r"pagi|siang|sore|malam)\b"
)

# Kata kasar/makian. Dicocokkan per kata utuh supaya "cokelat" tidak dianggap "cok".
KATA_KASAR = {
    "anjing", "anjg", "anjeng", "anjink", "bangsat", "bgst", "bangsad", "babi", "bajingan", "brengsek", "kampret",
    "kontol", "kntl", "memek", "mmk", "ngentot", "ngntd", "entot", "jancok", "jancuk", "cok", "cuk", "asu", "tai",
    "taik", "goblok", "goblog", "gblk", "tolol", "tll", "bego", "bodoh", "idiot", "dungu", "sialan", "keparat",
    "setan", "iblis", "fuck", "fck", "fak", "shit", "bitch", "damn", "stupid", "dumb", "bastard", "asshole", "wtf",
    "sampah", "jembut", "pepek", "pukimak", "puki", "lonte", "perek", "kimak", "bacot", "bacod",
}
# Ungkapan kaget yang lazim dipakai santai: tidak dianggap kasar, cukup diabaikan
SERUAN = {"anjir", "anjay", "njir", "anjrit", "buset", "busett", "astaga", "waduh", "wah", "wow", "omg", "gila", "gilak"}
POLA_KELUHAN = re.compile(
    r"\b(kok|koq)\s+(gak|ga|nggak|tidak|ngga)\s+(nyambung|ngerti|paham|bener|benar|sesuai)|\bgak nyambung\b|"
    r"\b(salah|keliru)\s+(terus|mulu|lagi)\b|\bbukan itu\b|\b(lemot|payah|gak berguna|ga guna|tidak berguna|useless)\b|"
    r"\b(jelek|buruk)\s+(banget|amat|sekali)\b|\bnot what i (asked|meant)\b"
)

# Pertanyaan di luar menu → arahkan ke waiter terdekat
TOPIK_LUAR = [
    (r"\b(wifi|wi-fi|password|kata sandi|internet)\b", "Wi-Fi", "the Wi-Fi"),
    (r"\b(toilet|wc|kamar mandi|kamar kecil|restroom|washroom|bathroom)\b", "toilet", "the restroom"),
    (r"\b(parkir|parkiran|parking)\b", "parkir", "parking"),
    (r"\b(musholla|mushola|musala|mushalla|sholat|shalat|salat|tempat ibadah|prayer room)\b", "musala", "the prayer room"),
    (r"\b(alamat|lokasi|lokasinya|maps|google maps|share ?loc|arah ke|rute|cara ke sini|di ?mana (ini|tempatnya|treehouse|lokasinya)|where is)\b",
     "lokasi", "our location"),
    (r"\b(jam (buka|tutup|operasional)|buka (sampai|hingga|jam)|tutup (jam|kapan)|buka (gak|ga|tidak|nggak)|"
     r"opening hours|open until|what time .*(open|close))\b", "jam operasional", "opening hours"),
    (r"\b(reservasi|booking|book|pesan tempat|pesan meja|reserve|reservation)\b", "reservasi tempat", "reservations"),
    (r"\b(live music|band|musik|acara|event|ulang tahun|ultah|birthday|dekorasi|private party|nobar)\b",
     "acara dan live music", "events and live music"),
    (r"\b(merokok|rokok|smoking|vape|asbak)\b", "area merokok", "the smoking area"),
    (r"\b(colokan|charger|cas hp|ngecas|stop kontak|power bank)\b", "colokan listrik", "power outlets"),
    (r"\b(pindah meja|tambah kursi|kursi bayi|baby chair|high chair|kursi tambahan|meja kosong)\b",
     "meja dan kursi", "seating"),
    (r"\b(ac|kipas|kedinginan ac|terlalu dingin ruangannya)\b", "suhu ruangan", "the room temperature"),
    (r"\b(promo|diskon|potongan|voucher|member|membership|cashback)\b", "promo", "promotions"),
    (r"\b(lowongan|loker|kerja di sini|melamar|hiring)\b", "lowongan kerja", "job openings"),
    (r"\b(delivery|gofood|grabfood|shopeefood|diantar ke rumah|antar ke rumah|take ?away|bungkus|dibungkus)\b",
     "take away dan delivery", "take away and delivery"),
    (r"\b(owner|pemilik|manager|manajer|chef)\b", "hal tersebut", "that"),
    (r"\b(view|pemandangan|sunset|spot foto|foto(an)?)\b", "spot dan pemandangan", "the view and photo spots"),
]
# Tempat memberi ulasan/komentar (web punya halaman "Beri Ulasan / Review")
POLA_ULASAN = re.compile(r"\b(komentar|komen|ulasan|review|kritik|testimoni|keluhan|kasih (rating|bintang|nilai)|beri (rating|bintang|nilai)|"
                         r"rating|feedback|masukan untuk|nilai tempat)\b")
# Umur & anak-anak (untuk menu beralkohol)
POLA_UMUR = re.compile(r"\b(?:umur|umurku|usia|usiaku|age|i am|i'm|im|aku|saya|gue|gua)\s*(?:ku|saya|aku|masih|baru|sudah|udah)?\s*(\d{1,2})\s*(?:th|thn|tahun|tahunan|years?|y\.?o)?\b"
                       r"|\b(\d{1,2})\s*(?:th|thn|tahun|years? old|y\.?o)\b")
POLA_ANAK = re.compile(r"\b(anak|anak-anak|anak2|anakku|anak saya|bocil|bocah|balita|bayi|kids?|child|children|remaja|"
                       r"di ?bawah umur|belum 21|belum cukup umur|masih (sd|smp|sma)|under ?age|minor)\b")
POLA_PAJAK = re.compile(r"\b(pajak|service charge|servis|tax|ppn|sudah termasuk)\b")

# Pertanyaan soal pemesanan/pembayaran (web ini belum melayani pemesanan langsung)
POLA_PESAN_STATUS = re.compile(
    r"\bpesanan\s*(saya|aku|ku|gue|gua|kami|kita)?\s*(mana|lama|belum|kapan|sudah|udah|kok)\b|"
    r"\b(sudah|udah)\s+(pesan|order)\b.*\b(belum|lama|kapan)\b|\b(lama banget|kok lama)\b|\bwhere is my order\b"
)
POLA_BAYAR = re.compile(r"\b(bayar(nya)?|pembayaran|qris|kasir|struk|bill|tagihan|split bill|debit|kartu kredit|cash|tunai|pay)\b")
POLA_CARA_PESAN = re.compile(
    r"\b(cara|gimana|bagaimana|gmn)\s+(cara\s+)?(pesan|order|memesan|mesen|pesennya|pesannya|ordernya)\b|"
    r"\b(pesan|order|mesen)\s+(lewat|via|dari|pakai|pake)\s+(sini|web|website|aplikasi|chat|hp|ini)\b|"
    r"\b(bisa|boleh)\s+(langsung\s+)?(pesan|order|mesen)\s+(di ?sini|lewat|dari sini|langsung)\b|"
    r"\b(checkout|check out|kirim pesanan|konfirmasi pesanan|panggil (waiter|pelayan|mas|mbak))\b|"
    r"\bhow (do|can) i order\b|\bcan i order (here|online)\b"
)


def deteksi(teks):
    """→ dict: salam, kasar, keluhan, topik_luar (id, en), pajak, pemesanan ('cara'|'status'|'bayar'|'')"""
    t = teks.lower()
    hasil = {"salam": "", "kasar": False, "keluhan": False, "topik_luar": None, "pajak": False, "pemesanan": "",
             "ulasan": False, "umur": 0, "anak": False}
    m = POLA_SALAM.search(t)
    if m:
        hasil["salam"] = m.group(1)
        # "halo selamat malam ..." → pakai "selamat malam" milik tamu
        sm = re.search(r"\bselamat\s+(pagi|siang|sore|malam)\b", t[:40])
        if sm:
            hasil["salam"] = sm.group(0)
    t = re.sub(r"\b(\w{3,}?)(nya|nyaa)\b", r"\1", t)  # toiletnya → toilet, wifinya → wifi
    kata = re.findall(r"[a-z]+", t)
    hasil["kasar"] = any(k in KATA_KASAR for k in kata)
    hasil["keluhan"] = bool(POLA_KELUHAN.search(t))
    for pola, id_, en in TOPIK_LUAR:
        if re.search(pola, t):
            hasil["topik_luar"] = (id_, en)
            break
    hasil["pajak"] = bool(POLA_PAJAK.search(t))
    hasil["ulasan"] = bool(POLA_ULASAN.search(t))
    m = POLA_UMUR.search(t)
    if m:
        n = int(m.group(1) or m.group(2))
        if 5 <= n <= 99:
            hasil["umur"] = n
    hasil["anak"] = bool(POLA_ANAK.search(t))
    if POLA_PESAN_STATUS.search(t):
        hasil["pemesanan"] = "status"
    elif POLA_CARA_PESAN.search(t):
        hasil["pemesanan"] = "cara"
    elif POLA_BAYAR.search(t):
        hasil["pemesanan"] = "bayar"
    return hasil


def bersihkan(teks):
    """Buang kata kasar & seruan dari teks sebelum dipahami (tidak pernah diulang dalam balasan)."""
    return re.sub(r"[a-z]+", lambda m: " " if m.group(0) in KATA_KASAR or m.group(0) in SERUAN else m.group(0), teks.lower())


# ---------------------------------------------------------------------------
# Kalimat
# ---------------------------------------------------------------------------

def variasi(opsi, kunci):
    """Pilih satu kalimat dari beberapa pilihan berdasarkan isi pesan (deterministik)."""
    return opsi[sum(map(ord, kunci or "")) % len(opsi)]


def balas_salam(salam, waktu, en=False):
    s = (salam or "").lower()
    if en:
        if s.startswith("good"):
            return s.capitalize() + "!"
        return "Hi there!"
    if s.startswith(("ass", "asw")):
        return "Waalaikumsalam, Kak!"
    m = re.search(r"(pagi|siang|sore|malam)", s)
    if m:
        return f"Selamat {m.group(1)}, Kak!"
    if s in ("permisi", "misi"):
        return "Iya, Kak, silakan!"
    return f"Halo, Kak! Selamat {LABEL_WAKTU_SALAM.get(waktu, 'datang')}."


def sambutan(en=False, kunci=""):
    if en:
        return "Welcome to Treehouse! What would you like to eat or drink? I'm happy to help you choose."
    return variasi([
        "Selamat datang di Treehouse. Lagi pengen makan atau minum apa nih? Aku bantu carikan ya.",
        "Selamat datang di Treehouse, senang bisa bantu. Mau cari makanan, minuman, atau dessert?",
        "Selamat datang di Treehouse! Cerita aja lagi pengen apa, nanti aku carikan yang paling pas.",
    ], kunci)


def maaf_kasar(en=False):
    if en:
        return "I'm sorry if something upset you. I'm still here to help."
    return "Mohon maaf ya, Kak, kalau ada yang kurang berkenan. Aku tetap di sini untuk bantu kok."


def maaf_keluhan(en=False):
    if en:
        return "I'm sorry I didn't get that right. Could you tell me again what you'd like, e.g. the type, taste or budget?"
    return ("Mohon maaf ya, Kak, sepertinya aku kurang tepat. Boleh diceritakan lagi mau menu seperti apa? "
            "Misalnya jenisnya, rasanya, atau budget-nya.")


def teks_topik_luar(topik, en=False, susulan=False):
    id_, en_ = topik
    if en:
        return (f"By the way, for {en_} please ask our nearest waiter." if susulan
                else f"I'm sorry, for {en_} please ask our nearest waiter. If it's about the menu, I'm happy to help!")
    if susulan:
        return f"Oh iya, untuk {id_} bisa langsung ditanyakan ke waiter terdekat ya, Kak."
    return f"Mohon maaf, Kak, untuk {id_} bisa langsung ditanyakan ke waiter terdekat ya. Kalau soal menu, aku siap bantu!"


def teks_pajak(en=False):
    if en:
        return "Menu prices don't include tax and service yet. For the details, please ask our waiter or cashier."
    return "Harga di menu belum termasuk pajak dan service ya, Kak. Untuk rinciannya bisa ditanyakan ke waiter atau kasir."


def teks_pemesanan(jenis, en=False, susulan=False):
    if en:
        if jenis == "status":
            return "I'm sorry for the wait. For your order status, please ask our nearest waiter."
        if jenis == "bayar":
            return "Payment is done at the cashier, or you can ask our waiter for the bill."
        return ("Ordering can't be done directly on this website yet. Add the dishes you want to the cart as a list, "
                "then show it to our waiter or call the nearest waiter.")
    if jenis == "status":
        return "Mohon maaf atas waktu tunggunya, Kak. Untuk status pesanan bisa langsung ditanyakan ke waiter terdekat ya."
    if jenis == "bayar":
        return "Untuk pembayaran bisa langsung di kasir, atau minta bill ke waiter ya, Kak."
    awal = "Oh iya, " if susulan else "Mohon maaf, Kak, "
    return (awal + "pemesanan belum bisa langsung lewat web ini ya. Caranya gampang: masukkan menu yang kamu mau ke "
            "keranjang sebagai catatan, lalu tunjukkan ke waiter atau panggil waiter terdekat. Pembayarannya nanti di kasir.")


def penutup(kunci, en=False):
    if en:
        return variasi(["Which one sounds good?", "Tap a dish to see the details.", "Want me to pick one for you?"], kunci)
    return variasi([
        "Mau yang mana, Kak?",
        "Tinggal ketuk menunya kalau mau lihat detail ya.",
        "Kalau bingung, aku bisa pilihin satu yang paling pas.",
        "Ada yang menarik, Kak?",
    ], kunci)


def ngawur(teks):
    """Ketikan asal: hanya simbol/angka, atau kata tanpa pola huruf yang wajar (contoh 'gfxbfxbcfbcf', '!!!!!')."""
    kata = re.findall(r"[a-z]+", teks.lower())
    if not kata:
        return True
    aneh = 0
    for k in kata:
        vokal = sum(1 for c in k if c in "aiueo")
        if len(k) >= 4 and (vokal / len(k) < 0.2 or re.search(r"[^aiueo\s]{5,}", k) or re.search(r"(.)\1{3,}", k)):
            aneh += 1
    return aneh == len(kata)


def teks_tidak_paham(kata="", en=False, ngawur_=False):
    if en:
        if ngawur_ or not kata:
            return ("I'm sorry, I didn't quite understand that. Could you type it again in other words? "
                    "For example \"iced coffee\" or \"spicy food under 50k\".")
        return (f"I'm sorry, I don't understand \"{kata}\" yet. I'm the menu assistant, so I can help with food, drinks, "
                "prices, taste and allergies. For anything else, please ask our nearest waiter.")
    if ngawur_ or not kata:
        return ("Mohon maaf, Kak, aku kurang paham dengan yang Kakak ketik. Boleh diketik ulang dengan kalimat lain? "
                "Misalnya \"kopi dingin\" atau \"makanan pedas di bawah 50rb\".")
    return (f"Mohon maaf, Kak, aku belum paham maksud \"{kata}\". Aku asisten menu, jadi aku bisa bantu soal makanan, "
            "minuman, harga, rasa, dan alergi. Untuk hal lain bisa ditanyakan ke waiter terdekat ya.")


def teks_menu_tidak_ada(nama, en=False):
    if en:
        return f"I'm sorry, we don't have \"{nama}\" on our menu. Would you like something similar? Tell me the taste or type you want."
    return (f"Mohon maaf, Kak, \"{nama}\" belum ada di menu Treehouse. Kalau mau, ceritakan rasa atau jenis yang Kakak suka, "
            "nanti aku carikan yang mirip.")


def teks_ulasan(en=False):
    if en:
        return ("You can leave a review from the \"Beri Ulasan / Review\" button on the home page. "
                "Your feedback really helps us improve!")
    return ("Kalau mau kasih komentar atau ulasan, bisa lewat tombol \"Beri Ulasan / Review\" di halaman utama ya, Kak. "
            "Masukan dari Kakak sangat membantu kami jadi lebih baik.")


def teks_alkohol_ditolak(umur=0, anak=False, en=False):
    if en:
        if anak:
            return "I'm sorry, alcoholic drinks aren't allowed for children; they're only for guests aged 21+. For the little ones, here are some refreshing alcohol-free options:"
        return f"I'm sorry, since you're {umur}, I can't recommend alcoholic drinks (21+ only). Here are some alcohol-free options instead:"
    if anak:
        return ("Mohon maaf, Kak, minuman beralkohol tidak boleh untuk anak-anak, hanya untuk tamu 21 tahun ke atas. "
                "Untuk si kecil, ada pilihan segar tanpa alkohol nih:")
    return (f"Mohon maaf, Kak, karena Kakak masih {umur} tahun, menu beralkohol belum bisa aku sarankan ya, "
            "khusus untuk 21 tahun ke atas. Sebagai gantinya, ini minuman segar tanpa alkohol:")


def _daftar(xs, en=False):
    xs = list(xs)
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + (" and " if en else " dan ") + xs[-1]


def teks_alergi_asing(bahan, dicatat=(), en=False):
    """Pantangan yang tidak ada di data bahan kita (bawang, merica, ...): jujur, jangan tebak, arahkan ke waiter."""
    b = _daftar(bahan, en)
    if en:
        awal = f"Noted, I'll avoid {_daftar(dicatat, en)}. " if dicatat else "Thanks for telling me. "
        return (awal + f"I'm sorry, I don't have ingredient details down to {b} yet, so I can't guarantee which dishes "
                "are free of it. To be safe, please ask our nearest waiter. They can check with the kitchen for you.")
    awal = f"Baik, Kak, {_daftar(dicatat)} sudah aku catat. " if dicatat else "Terima kasih sudah memberi tahu, Kak. "
    return (awal + f"Mohon maaf, untuk alergi {b} aku belum punya data bahan sampai sedetail itu, jadi aku tidak bisa "
            "memastikan menu mana yang aman. Biar tidak berisiko, tanyakan langsung ke waiter terdekat ya, "
            "mereka bisa cek ke dapur.")


def pengingat_alergi_asing(bahan, en=False):
    b = _daftar(bahan, en)
    if en:
        return f"About your {b} allergy, please confirm with our waiter before ordering."
    return f"Untuk alergi {b}, tetap pastikan ke waiter dulu ya, Kak, sebelum pesan."


def teks_umur(umur, en=False):
    if en:
        return f"Got it, thanks! Since you're {umur}, I won't show alcoholic drinks." if umur < 21 else "Got it, thanks for letting me know."
    if umur < 21:
        return f"Oke, Kak, makasih infonya. Karena Kakak masih {umur} tahun, menu beralkohol tidak aku tampilkan ya."
    return "Oke, Kak, makasih infonya."
