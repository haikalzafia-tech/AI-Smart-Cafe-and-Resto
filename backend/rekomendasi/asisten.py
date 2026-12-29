"""Asisten menu Treehouse: chatbot rekomendasi buatan sendiri, berjalan penuh tanpa LLM.

Alur kerja (setiap pesan diproses dalam hitungan milidetik):
1. PEMAHAMAN BAHASA (NLU berbasis aturan + fuzzy matching)
   normalisasi slang → koreksi salah ketik (difflib) → frasa → konsep menu (kopi, mie, ayam, ...),
   preferensi (pedas, hangat, berat, ...), batasan (harga, alergi, "tanpa X") dan maksud
   (sapaan, info menu, permintaan lanjutan seperti "yang lebih murah").
2. PENYARINGAN KETAT
   Jenis menu yang diminta adalah syarat WAJIB: minta kopi → hanya kopi yang boleh keluar.
   Alergi, alkohol, menu habis, batas harga, dan "tanpa X" juga syarat wajib.
3. PEMERINGKATAN
   skor = sistem pakar (CF cuaca + waktu) + kemiripan teks (TF-IDF karakter) + selera tamu (CBF)
          + kecocokan preferensi.
4. JAWABAN + PENJELASAN
   Menyebut apa yang dipahami, alasan tiap menu, menu yang disaring, dan saran lanjutan.

LLM (kalau dikonfigurasi admin) hanya dipakai sebagai cadangan untuk MENERJEMAHKAN kalimat yang
sama sekali tidak dipahami ke konsep di atas. Pemilihan menu tetap 100% oleh mesin ini.
"""

import difflib
import re
import time
from dataclasses import dataclass, field

from menu.alergen import ALERGEN

from . import gaya_bahasa as gaya
from .cuaca import LABEL_WAKTU

MAKS_SATU_GRUP = 4
MAKS_PER_GRUP = 3

# ---------------------------------------------------------------------------
# 1. KAMUS BAHASA
# ---------------------------------------------------------------------------

SLANG = {
    "gak": "tidak", "ga": "tidak", "gk": "tidak", "nggak": "tidak", "ngga": "tidak", "enggak": "tidak", "engga": "tidak",
    "tdk": "tidak", "tak": "tidak", "g": "tidak", "kagak": "tidak", "nda": "tidak", "ndak": "tidak", "no": "tidak",
    "pengen": "mau", "pingin": "mau", "pengin": "mau", "kepengen": "mau", "ingin": "mau", "mo": "mau", "mw": "mau",
    "yg": "yang", "bgt": "banget", "bngt": "banget", "aja": "saja", "ajah": "saja", "doang": "saja",
    "sm": "sama", "ama": "sama", "dgn": "dengan", "dg": "dengan", "pake": "pakai", "pk": "pakai", "pakek": "pakai",
    "anget": "hangat", "angat": "hangat", "pedes": "pedas", "pedess": "pedas", "seger": "segar", "laper": "lapar",
    "laperr": "lapar", "mi": "mie", "mee": "mie", "nasgor": "nasi_goreng", "coklat": "cokelat", "eskrim": "es_krim",
    "esteh": "es teh", "eskopi": "es kopi", "kopsus": "kopi susu", "jg": "juga", "trs": "terus", "tp": "tapi",
    "krn": "karena", "utk": "untuk", "buat": "untuk", "brp": "berapa", "hrg": "harga", "gimana": "bagaimana",
    "gmn": "bagaimana", "dong": "", "donk": "", "deh": "", "sih": "", "nih": "", "ya": "", "yah": "", "kak": "",
    "kakak": "", "min": "", "mas": "", "mbak": "", "bang": "", "bro": "", "sis": "", "loh": "", "lho": "",
    "ice": "es", "iced": "es", "cold": "dingin", "hot": "hangat", "warm": "hangat", "spicy": "pedas", "sweet": "manis",
    "asem": "asam", "kecut": "asam", "sour": "asam", "bitter": "pahit", "fresh": "segar", "cheap": "murah",
    "without": "tanpa", "less": "tanpa", "not": "tidak", "dont": "tidak", "don't": "tidak",
}

FRASA = {
    "nasi goreng": "nasi_goreng", "fried rice": "nasi_goreng", "rice bowl": "rice_bowl", "es krim": "es_krim",
    "ice cream": "es_krim", "air putih": "air_putih", "air mineral": "air_putih", "mineral water": "air_putih",
    "soft drink": "soda", "softdrink": "soda", "snow ice": "snow_ice", "es serut": "snow_ice", "best seller": "terlaris",
    "bestseller": "terlaris", "paling laris": "terlaris", "masuk angin": "masuk_angin",
    "sakit tenggorokan": "masuk_angin", "kurang enak badan": "masuk_angin", "french fries": "kentang",
    "kentang goreng": "kentang", "red velvet": "red_velvet", "green tea": "teh", "makan berat": "berat",
    "porsi besar": "berat", "rendah kalori": "sehat", "low calorie": "sehat", "pencuci mulut": "dessert",
    "minuman bersoda": "soda", "kopi susu": "kopi susu", "lebih murah": "lebih_murah", "lebih mahal": "lebih_mahal",
    "yang lain": "lainnya", "yang lainnya": "lainnya", "selain itu": "lainnya", "something else": "lainnya",
    "other options": "lainnya", "ga suka": "tidak", "tidak suka": "tidak", "kurang suka": "tidak", "nggak suka": "tidak",
    "gak suka": "tidak", "tidak mau": "tidak", "tidak usah": "tidak", "tidak perlu": "tidak", "jangan ada": "tidak",
    "dark chocolate": "cokelat", "lava cake": "lava_cake", "light bites": "snack", "finger food": "snack",
    "pasta carbonara": "carbonara", "tom yum": "tom yam", "intoleran laktosa": "alergi susu",
    "lactose intolerant": "alergi susu", "allergic to": "alergi", "ga jadi": "batal", "gak jadi": "batal",
    "nggak jadi": "batal", "tidak jadi": "batal", "enggak jadi": "batal", "gk jadi": "batal", "g jadi": "batal",
    "show me others": "lainnya", "lihat lainnya": "lainnya", "cheaper ones": "lebih_murah", "cheaper": "lebih_murah",
    "iced please": "es", "hot please": "hangat", "and a drink": "minuman", "any snacks": "snack",
    "something similar": "mirip", "yang mirip": "mirip", "yang serupa": "mirip", "similar": "mirip",
    "sejenis": "mirip", "something fresh": "segar", "best sellers": "terlaris", "menu terlaris": "terlaris",
    "bestseller": "terlaris", "nasi putih": "nasi_putih", "nasi putihnya": "nasi_putih",
    "white rice": "nasi_putih", "plain rice": "nasi_putih", "steamed rice": "nasi_putih",
}

NEGASI = {"tidak", "tanpa", "jangan", "bukan", "non", "anti", "ogah", "kecuali", "selain", "hindari", "skip", "kurang",
          "pantang", "menghindari", "avoid", "except", "no"}
# Kalimat pantangan: semua yang dikecualikan diingat sepanjang obrolan
POLA_PANTANGAN = re.compile(r"\b(alergi|allerg\w*|pantang\w*|hindari|menghindari|avoid|intoleran\w*|"
                            r"tidak (bisa|boleh|dapat|makan|minum|konsumsi|mengonsumsi)|can'?t eat|don'?t eat)\b")
PENGISI_NEGASI = {"terlalu", "pakai", "ada", "yang", "mau", "makan", "minum", "usah", "perlu", "begitu", "suka", "sama",
                  "dengan", "pake", "banyak", "too", "much", "the", "any", "want"}
PEMISAH = {"sama", "dan", "plus", "terus", "lalu", "serta", "and", "with", "juga", "sekalian", "tambah", "trus", "atau", "or"}
SAPAAN = {"halo", "hai", "hi", "hello", "hallo", "helo", "hey", "pagi", "siang", "sore", "malam", "permisi", "assalamualaikum",
          "selamat", "test", "tes", "ping", "p"}
TERIMA_KASIH = {"makasih", "terima", "kasih", "thanks", "thank", "thx", "tengkyu", "makasi", "tq", "mksh", "oke", "ok", "sip",
                "siap", "mantap", "oce", "okay", "okey", "terimakasih", "trimakasih", "trima", "makasii", "makasiih",
                "trims", "thankyou", "tenkyu", "suwun", "nuwun", "matur", "hatur", "nuhun", "tks", "thnks", "ty"}
KATA_MINTA = {"rekomendasi", "rekomendasiin", "rekomen", "rekom", "saran", "saranin", "sarankan", "menu", "pilihin",
              "recommend", "suggest", "enak", "makan", "minum", "mau", "cari", "carikan", "pesan", "order", "lapar", "haus"}
KATA_ADA = {"mau", "ada", "pesan", "order", "minta", "cari", "punya", "jual", "jualan", "sedia", "nyedia"}
KATA_BERTANYA = {"berapa", "harga", "harganya", "isi", "isinya", "apa", "apakah", "mengandung", "kandungan", "bahan",
                 "bahannya", "rasanya", "gimana", "bagaimana", "jelaskan", "ceritakan", "how", "price", "contain",
                 "tersedia", "ready", "habis", "alergen", "aman", "porsinya", "itu"}
KATA_TANYA_INFO = {"berapa", "harga", "harganya", "isi", "isinya", "apa", "apakah", "mengandung", "kandungan", "bahan",
                   "bahannya", "pedas", "pedasnya", "porsinya", "porsi", "rasanya", "rasa", "enak", "tersedia", "ready",
                   "habis", "ada", "bisa", "panas", "hangat", "dingin", "aman", "alergen", "manis", "how", "much",
                   "price", "contain", "itu", "gimana", "bagaimana", "jelaskan", "ceritakan", "kayak"}
LUAR_TOPIK = {
    "wifi": "password Wi-Fi", "password": "password Wi-Fi", "parkir": "parkir", "toilet": "toilet", "wc": "toilet",
    "alamat": "lokasi", "lokasi": "lokasi", "reservasi": "reservasi meja", "booking": "reservasi meja", "promo": "promo",
    "diskon": "promo", "bayar": "pembayaran", "pembayaran": "pembayaran", "qris": "pembayaran", "kasir": "pembayaran",
    "pesanan": "pesanan", "pesanannya": "pesanan", "cara": "cara", "bill": "pembayaran", "struk": "pembayaran",
    "buka": "jam buka", "tutup": "jam buka", "musholla": "musala", "mushola": "musala", "smoking": "area merokok",
    "rokok": "area merokok", "merokok": "area merokok",
}
UMUM = {
    "mau", "batal", "deh", "yaudah", "lauk", "lauknya", "yang", "saja", "dong", "banget", "untuk", "aku", "saya", "gue", "gua", "gw", "kita", "kami", "minta", "tolong",
    "rekomendasi", "rekomendasiin", "rekomen", "rekom", "saranin", "sarankan", "saran", "kasih", "coba", "cari", "carikan",
    "pesan", "order", "menu", "apa", "ada", "punya", "enak", "dengan", "pakai", "cocok", "pas", "sekarang", "lagi", "nih",
    "dulu", "the", "a", "an", "some", "something", "please", "want", "would", "like", "can", "you", "me", "i", "for",
    "of", "is", "it", "to", "any", "have", "get", "recommend", "what", "good", "best", "sama", "dan", "atau", "juga",
    "tapi", "karena", "terus", "biar", "agar", "kalau", "kalo", "bisa", "boleh", "sesuatu", "macam", "jenis", "versi",
    "porsi", "orang", "harga", "rp", "ribu", "rb", "k", "itu", "ini", "tadi", "nya", "deh", "kok", "aja", "yah",
    "lain", "lainnya", "tolong", "rekomendasikan", "sampai", "hingga", "sampe", "jam", "buka", "tutup", "tempat", "tempatnya", "sini", "situ", "mana", "dimana",
    "kasi", "kasih", "tau", "tahu", "kasitau", "kamu", "lu", "lo", "elu", "anda", "dari", "tadi", "mana", "yang",
    "menurut", "menurutmu", "dong", "nya", "aja", "kira", "kirakira", "rekomendasikan", "rekomendasiin",
    "santai", "nongkrong", "ngobrol", "kerja", "nugas", "belajar", "temen", "teman", "pacar", "sendiri",
    "nemenin", "teman", "malam", "siang", "sore", "pagi", "hari", "hujan", "cuaca", "enaknya", "apa", "ya",
    "sangat", "paling", "agak", "sedikit", "lumayan", "terlalu", "tidak", "tanpa", "jangan", "bukan", "kurang", "lebih",
    "yg", "di", "ke", "dari", "pada", "buat", "nyari", "bikin", "biar", "aja", "selamat", "is", "are", "and", "with",
    "my", "on", "in", "at", "that", "this", "eat", "makan",
}

# Kata yang menandakan bahasa Inggris (untuk memilih bahasa balasan)
KATA_INGGRIS = {"i", "want", "something", "please", "recommend", "the", "some", "any", "can", "you", "me", "would",
                "like", "with", "without", "under", "below", "cheap", "drink", "food", "what", "is", "good", "have",
                "and", "or", "spicy", "sweet", "cold", "hot", "coffee", "tea", "need", "hungry", "thirsty", "give",
                "show", "much", "how", "price", "do", "for", "a", "an", "it", "this", "that", "allergic", "allergy",
                "to", "my", "am", "eat", "can't", "don't", "avoid", "garlic", "onion", "pepper"}
KATA_INDONESIA = {"mau", "yang", "aku", "saya", "dong", "pengen", "tidak", "ga", "gak", "minta", "kopi", "teh",
                  "di", "bawah", "harga", "berapa", "ada", "apa", "dan", "sama", "buat", "untuk", "lagi", "nih",
                  "banget", "pedas", "manis", "dingin", "hangat", "murah", "makan", "minum", "kak"}


def _nama(m, *kata):
    return any(k in m.nama_l for k in kata)


def _sub(m, *kata):
    return any(k in m.sub_l for k in kata)


@dataclass(frozen=True)
class Konsep:
    kunci: str
    label: str
    label_en: str
    kelompok: str          # bentuk | bahan | kategori | alkohol
    cocok: object          # fungsi(MenuInfo) -> bool
    kategori: str = ""     # kategori bawaan ("minuman" untuk kopi, dst.)
    rasa: object = None    # versi "rasa" untuk dipadukan dengan bentuk lain (kue matcha, es krim cokelat)


def _rasa_nama(*kata):
    return lambda m: _nama(m, *kata) or bool(set(kata) & m.tag)


# Konsep jenis menu. Semua dicocokkan ke data menu yang sebenarnya (kategori, subkategori, nama, tag).
DAFTAR_KONSEP = [
    # ---- minuman ----
    Konsep("kopi", "kopi", "coffee", "bentuk", lambda m: m.kategori == "minuman" and "kopi" in m.tag, "minuman",
           rasa=lambda m: "kopi" in m.tag or _nama(m, "coffee", "latte", "tiramisu")),
    Konsep("teh", "teh", "tea", "bentuk", lambda m: m.kategori == "minuman" and ("teh" in m.tag or _nama(m, " tea")), "minuman",
           rasa=lambda m: "teh" in m.tag or _nama(m, " tea")),
    Konsep("matcha", "matcha", "matcha", "bentuk", lambda m: _nama(m, "matcha") or "matcha" in m.tag,
           rasa=lambda m: _nama(m, "matcha") or "matcha" in m.tag),
    Konsep("cokelat", "cokelat", "chocolate", "bentuk", lambda m: _nama(m, "chocolate", "choco") or "cokelat" in m.tag,
           rasa=lambda m: _nama(m, "chocolate", "choco") or "cokelat" in m.tag),
    Konsep("jus", "jus", "juice", "bentuk", lambda m: m.kategori == "minuman" and (_sub(m, "juice") or _nama(m, "juice")), "minuman"),
    Konsep("mocktail", "mocktail", "mocktail", "bentuk", lambda m: _sub(m, "mocktail"), "minuman"),
    Konsep("soda", "soft drink", "soft drink", "bentuk", lambda m: m.kategori == "minuman" and (_sub(m, "soft drink") or "soda" in m.tag), "minuman"),
    Konsep("blend", "blend", "blended drink", "bentuk", lambda m: _sub(m, "blend"), "minuman"),
    Konsep("air_putih", "air mineral", "mineral water", "bentuk", lambda m: _nama(m, "mineral water"), "minuman"),
    # ---- dessert ----
    Konsep("kue", "kue", "cake", "bentuk", lambda m: m.kategori == "dessert" and _sub(m, "sweetness"), "dessert"),
    Konsep("lava_cake", "lava cake", "lava cake", "bentuk", lambda m: _nama(m, "lava cake"), "dessert"),
    Konsep("es_krim", "es krim", "ice cream", "bentuk", lambda m: _nama(m, "gelato") or "es krim" in m.tag, "dessert"),
    Konsep("snow_ice", "snow ice", "snow ice", "bentuk", lambda m: _sub(m, "snow ice"), "dessert"),
    # ---- makanan ----
    Konsep("mie", "mie", "noodles", "bentuk", lambda m: "mie" in m.tag, "makanan"),
    Konsep("nasi_putih", "nasi putih", "white rice", "bentuk", lambda m: _nama(m, "white rice"), "makanan"),
    Konsep("nasi", "nasi", "rice", "bentuk", lambda m: m.kategori == "makanan" and "nasi" in m.tag, "makanan"),
    Konsep("nasi_goreng", "nasi goreng", "fried rice", "bentuk", lambda m: _nama(m, "nasi goreng"), "makanan"),
    Konsep("rice_bowl", "rice bowl", "rice bowl", "bentuk", lambda m: _nama(m, "rice bowl"), "makanan"),
    Konsep("pasta", "pasta", "pasta", "bentuk", lambda m: "pasta" in m.tag, "makanan"),
    Konsep("pizza", "pizza", "pizza", "bentuk", lambda m: _sub(m, "pizza") or _nama(m, "pizza"), "makanan"),
    Konsep("burger", "burger", "burger", "bentuk", lambda m: _nama(m, "burger"), "makanan"),
    Konsep("sandwich", "sandwich", "sandwich", "bentuk", lambda m: _sub(m, "sandwich") or _nama(m, "sandwich", "toast"), "makanan"),
    Konsep("roti", "roti", "bread", "bentuk", lambda m: "roti" in m.tag, "makanan"),
    Konsep("steak", "steak", "steak", "bentuk", lambda m: _sub(m, "steak"), "makanan"),
    Konsep("sup", "sup/berkuah", "soup", "bentuk", lambda m: "berkuah" in m.tag, "makanan"),
    Konsep("salad", "salad", "salad", "bentuk", lambda m: _sub(m, "salad") or _nama(m, "salad"), "makanan"),
    Konsep("snack", "camilan", "snacks", "bentuk", lambda m: "snack" in m.tag, "makanan"),
    Konsep("gorengan", "gorengan", "fried snacks", "bentuk", lambda m: "gorengan" in m.tag, "makanan"),
    Konsep("kentang", "kentang goreng", "french fries", "bentuk", lambda m: _nama(m, "fries"), "makanan"),
    Konsep("nusantara", "masakan nusantara", "Indonesian food", "bentuk", lambda m: "nusantara" in m.tag, "makanan"),
    Konsep("claypot", "claypot", "claypot", "bentuk", lambda m: _nama(m, "claypot"), "makanan"),
    Konsep("kari", "kari", "curry", "bentuk", lambda m: "kari" in m.tag or _nama(m, "curry"), "makanan"),
    # ---- bahan utama ----
    Konsep("ayam", "ayam", "chicken", "bahan", lambda m: "ayam" in m.tag, "makanan"),
    Konsep("sapi", "daging sapi", "beef", "bahan", lambda m: "sapi" in m.tag, "makanan"),
    Konsep("seafood", "seafood", "seafood", "bahan", lambda m: "seafood" in m.tag, "makanan"),
    Konsep("ikan", "ikan", "fish", "bahan", lambda m: "ikan" in m.tag, "makanan"),
    Konsep("kambing", "kambing/domba", "lamb", "bahan", lambda m: "kambing" in m.tag, "makanan"),
    Konsep("bebek", "bebek", "duck", "bahan", lambda m: "bebek" in m.tag, "makanan"),
    Konsep("vegetarian", "vegetarian", "vegetarian", "bahan", lambda m: "vegetarian" in m.tag, ""),
    Konsep("keju", "keju", "cheese", "bahan", lambda m: "keju" in m.tag or _nama(m, "cheese"), ""),
    Konsep("telur", "telur", "egg", "bahan", lambda m: _nama(m, "egg"), ""),
    # hanya dipakai sebagai pantangan ("alergi daging", "ga makan daging"): semua daging hewan darat
    Konsep("daging", "daging", "meat", "bahan", lambda m: bool({"sapi", "ayam", "kambing", "bebek"} & m.tag)
           or _nama(m, "sosis", "sausage", "bacon", "ham ", "pepperoni", "kornet", "smoked beef", "beef", "chicken", "iga",
                    "lamb", "duck", "bebek", "ayam", "floss"), "makanan"),
    # ---- kategori ----
    Konsep("minuman", "minuman", "drinks", "kategori", lambda m: m.kategori == "minuman", "minuman"),
    Konsep("makanan", "makanan", "food", "kategori", lambda m: m.kategori == "makanan", "makanan"),
    Konsep("dessert", "dessert", "dessert", "kategori", lambda m: m.kategori == "dessert", "dessert"),
    # ---- alkohol (hanya jika diminta, 21+) ----
    Konsep("alkohol", "minuman beralkohol", "alcoholic drinks", "alkohol", lambda m: m.kategori == "alkohol" or m.beralkohol, "alkohol"),
    Konsep("bir", "bir", "beer", "alkohol", lambda m: _sub(m, "beer"), "alkohol"),
    Konsep("wine", "wine", "wine", "alkohol", lambda m: _sub(m, "wine", "champagne"), "alkohol"),
    Konsep("cocktail", "cocktail", "cocktail", "alkohol", lambda m: _sub(m, "cocktail"), "alkohol"),
    Konsep("soju", "soju", "soju", "alkohol", lambda m: _sub(m, "soju"), "alkohol"),
    Konsep("whisky", "whisky", "whisky", "alkohol", lambda m: _sub(m, "whisky"), "alkohol"),
]
KONSEP = {k.kunci: k for k in DAFTAR_KONSEP}

# Rasa buah/varian yang muncul di nama menu (dipakai sebagai "rasa", contoh: jus mangga, snow ice stroberi)
RASA_NAMA = {
    "stroberi": ("strawberry",), "mangga": ("mango",), "alpukat": ("avocado",), "semangka": ("watermelon",),
    "jeruk": ("orange",), "apel": ("apple",), "leci": ("lychee",), "markisa": ("passion",), "sirsak": ("soursop",),
    "melon": ("honeydew", "melon"), "kelapa": ("coconut", "kelapa"), "pandan": ("pandan",), "jahe": ("ginger",),
    "lemon": ("lemon",), "vanila": ("vanilla",), "karamel": ("caramel", "butterscotch"), "taro": ("taro",),
    "red_velvet": ("red velvet",), "biscoff": ("biscoff",), "peach": ("peach",), "berry": ("berry", "blueberry"),
    "madu": ("honey", "madu"), "almond": ("almond",), "gula_aren": ("brown sugar", "regal"),
}

# Kata → konsep
KATA_KONSEP = {
    "kopi": "kopi", "coffee": "kopi", "ngopi": "kopi", "kofi": "kopi", "latte": "kopi", "cappuccino": "kopi",
    "capucino": "kopi", "cappucino": "kopi", "kapucino": "kopi", "americano": "kopi", "espresso": "kopi",
    "v60": "kopi", "kopinya": "kopi", "mocca": "kopi", "mocha": "kopi",
    "teh": "teh", "tea": "teh", "tehnya": "teh", "ocha": "teh",
    "matcha": "matcha", "cokelat": "cokelat", "chocolate": "cokelat", "choco": "cokelat", "milo": "cokelat",
    "jus": "jus", "juice": "jus", "jusnya": "jus", "mocktail": "mocktail", "moktail": "mocktail",
    "soda": "soda", "sprite": "soda", "cola": "soda", "coca": "soda", "coke": "soda", "fanta": "soda",
    "blend": "blend", "milkshake": "blend", "shake": "blend", "frappe": "blend", "smoothie": "blend",
    "smoothies": "blend", "air_putih": "air_putih", "nasi_putih": "nasi_putih",
    "kue": "kue", "cake": "kue", "kek": "kue", "lava_cake": "lava_cake", "es_krim": "es_krim", "gelato": "es_krim", "snow_ice": "snow_ice",
    "bingsu": "snow_ice", "bingsoo": "snow_ice",
    "mie": "mie", "noodle": "mie", "noodles": "mie", "ramen": "mie", "udon": "mie", "bakmi": "mie",
    "nasi": "nasi", "rice": "nasi", "nasi_goreng": "nasi_goreng", "rice_bowl": "rice_bowl", "ricebowl": "rice_bowl",
    "pasta": "pasta", "spaghetti": "pasta", "spageti": "pasta",
    "pizza": "pizza", "piza": "pizza", "burger": "burger", "sandwich": "sandwich", "sandwhich": "sandwich",
    "toast": "sandwich", "roti": "roti", "bread": "roti", "steak": "steak", "stik": "steak", "steik": "steak",
    "sup": "sup", "soup": "sup", "sop": "sup", "salad": "salad",
    "snack": "snack", "snacks": "snack", "cemilan": "snack", "camilan": "snack", "ngemil": "snack", "nyemil": "snack",
    "cemil": "snack", "jajan": "snack", "appetizer": "snack", "gorengan": "gorengan", "kentang": "kentang",
    "fries": "kentang", "nusantara": "nusantara", "indonesia": "nusantara", "tradisional": "nusantara",
    "claypot": "claypot", "kari": "kari", "kare": "kari", "curry": "kari",
    "ayam": "ayam", "chicken": "ayam", "sapi": "sapi", "beef": "sapi", "daging": "sapi", "iga": "sapi",
    "wagyu": "sapi", "sirloin": "sapi", "oxtail": "sapi", "buntut": "sapi", "seafood": "seafood", "sifud": "seafood",
    "udang": "seafood", "prawn": "seafood", "shrimp": "seafood", "cumi": "seafood", "sotong": "seafood",
    "squid": "seafood", "calamari": "seafood", "scallop": "seafood", "kerang": "seafood", "ikan": "ikan",
    "fish": "ikan", "salmon": "ikan", "teri": "ikan", "anchovy": "ikan", "kambing": "kambing", "lamb": "kambing",
    "domba": "kambing", "bebek": "bebek", "duck": "bebek", "vegetarian": "vegetarian", "vegan": "vegetarian",
    "veggie": "vegetarian", "sayur": "vegetarian", "sayuran": "vegetarian", "keju": "keju", "cheese": "keju",
    "telur": "telur", "egg": "telur",
    "minuman": "minuman", "minum": "minuman", "drink": "minuman", "drinks": "minuman", "beverage": "minuman",
    "makanan": "makanan", "food": "makanan", "maem": "makanan", "makanannya": "makanan",
    "minumnya": "minuman", "minumannya": "minuman", "dessert": "dessert", "desert": "dessert",
    "penutup": "dessert", "sweets": "dessert",
    "alkohol": "alkohol", "alcohol": "alkohol", "beralkohol": "alkohol", "liquor": "alkohol", "bir": "bir",
    "beer": "bir", "wine": "wine", "anggur": "wine", "champagne": "wine", "sampanye": "wine", "cocktail": "cocktail",
    "koktail": "cocktail", "soju": "soju", "whisky": "whisky", "whiskey": "whisky", "vodka": "alkohol", "gin": "alkohol",
    "rum": "alkohol", "tequila": "alkohol", "cognac": "alkohol", "liqueur": "alkohol",
}
for _k, _v in RASA_NAMA.items():
    KATA_KONSEP.setdefault(_k, "rasa:" + _k)
for _k, _kata in (("strawberry", "stroberi"), ("mango", "mangga"), ("avocado", "alpukat"), ("watermelon", "semangka"),
                  ("orange", "jeruk"), ("apple", "apel"), ("lychee", "leci"), ("passion", "markisa"),
                  ("soursop", "sirsak"), ("coconut", "kelapa"), ("ginger", "jahe"), ("vanilla", "vanila"),
                  ("caramel", "karamel"), ("strawbery", "stroberi"), ("honey", "madu"), ("blueberry", "berry")):
    KATA_KONSEP.setdefault(_k, "rasa:" + _kata)

# Preferensi (bukan jenis menu): dicoba sebagai saringan, dilonggarkan kalau hasilnya kosong
PREFERENSI = {
    "kuah": ("tag", "berkuah"), "berkuah": ("tag", "berkuah"), "kuahnya": ("tag", "berkuah"),
    "pedas": ("tag", "pedas"), "sambal": ("tag", "pedas"), "cabai": ("tag", "pedas"), "cabe": ("tag", "pedas"),
    "manis": ("tag", "manis"), "legit": ("tag", "manis"), "asam": ("tag", "asam"), "gurih": ("tag", "gurih"),
    "asin": ("tag", "gurih"), "savory": ("tag", "gurih"), "creamy": ("tag", "creamy"), "krimi": ("tag", "creamy"),
    "lembut": ("tag", "creamy"), "pahit": ("tag", "pahit"), "strong": ("tag", "pahit"), "segar": ("tag", "segar"),
    "menyegarkan": ("tag", "segar"), "susu": ("tag", "susu"), "milk": ("tag", "susu"), "milky": ("tag", "susu"),
    "berat": ("tag", "berat"), "kenyang": ("tag", "berat"), "mengenyangkan": ("tag", "berat"), "heavy": ("tag", "berat"),
    "ringan": ("tag", "ringan"), "light": ("tag", "ringan"), "sehat": ("tag", "sehat"), "diet": ("tag", "sehat"),
    "healthy": ("tag", "sehat"), "berbagi": ("tag", "berbagi"), "sharing": ("tag", "berbagi"), "share": ("tag", "berbagi"),
    "rame": ("tag", "berbagi"), "ramai": ("tag", "berbagi"), "rombongan": ("tag", "berbagi"),
    "keluarga": ("tag", "berbagi"), "bareng": ("tag", "berbagi"), "premium": ("tag", "premium"),
    "spesial": ("tag", "premium"), "special": ("tag", "premium"), "mewah": ("tag", "premium"),
    "sarapan": ("tag", "sarapan"), "breakfast": ("tag", "sarapan"), "brunch": ("tag", "sarapan"),
    "terlaris": ("laris", True), "favorit": ("laris", True), "populer": ("laris", True), "andalan": ("laris", True),
    "signature": ("laris", True), "juara": ("laris", True),
    "dingin": ("suhu", "dingin"), "es": ("suhu", "dingin"), "adem": ("suhu", "dingin"), "sejuk": ("suhu", "dingin"),
    "hangat": ("suhu", "hangat"), "panas": ("suhu", "hangat"),
    "murah": ("murah", True), "hemat": ("murah", True), "terjangkau": ("murah", True), "affordable": ("murah", True),
}
LABEL_PREF = {
    "pedas": ("pedas", "spicy"), "manis": ("manis", "sweet"), "asam": ("asam", "sour"), "gurih": ("gurih", "savory"),
    "creamy": ("creamy", "creamy"), "pahit": ("pahit/strong", "strong"), "segar": ("segar", "refreshing"),
    "susu": ("pakai susu", "with milk"), "berat": ("mengenyangkan", "filling"), "ringan": ("ringan", "light"),
    "sehat": ("sehat", "healthy"), "berbagi": ("untuk berbagi", "for sharing"), "premium": ("premium", "premium"),
    "sarapan": ("sarapan", "breakfast"), "dingin": ("dingin", "cold"), "hangat": ("hangat", "warm"),
    "berkuah": ("berkuah", "with broth"),
}
# Preferensi rasa yang diminta tegas → dipakai sebagai saringan. Sisanya (berat, berbagi, ...) hanya menaikkan peringkat.
PREF_TEGAS = {"pedas", "manis", "asam", "gurih", "creamy", "pahit", "susu", "berkuah", "keju", "segar"}

# Suasana hati / kondisi → konsep & preferensi
SUASANA = {
    "ngantuk": (["kopi"], []), "begadang": (["kopi"], []), "melek": (["kopi"], []), "lemes": (["kopi"], []),
    "capek": (["kopi"], []), "lelah": (["kopi"], []), "sleepy": (["kopi"], []), "tired": (["kopi"], []),
    "haus": (["minuman"], ["dingin", "segar"]), "thirsty": (["minuman"], ["dingin", "segar"]),
    "gerah": ([], ["dingin", "segar"]), "kepanasan": ([], ["dingin", "segar"]),
    "lapar": (["makanan"], ["berat"]), "kelaparan": (["makanan"], ["berat"]), "hungry": (["makanan"], ["berat"]),
    "sarapan": ([], ["sarapan", "ringan"]), "breakfast": ([], ["sarapan", "ringan"]),
    "kedinginan": ([], ["hangat"]), "masuk_angin": ([], ["hangat"]), "flu": ([], ["hangat"]), "pilek": ([], ["hangat"]),
    "batuk": ([], ["hangat"]), "meriang": ([], ["hangat"]),
    "galau": ([], ["manis"]), "sedih": ([], ["manis"]), "bete": ([], ["manis"]), "stres": ([], ["manis"]),
    "stress": ([], ["manis"]), "badmood": ([], ["manis"]),
}

ALERGI_KATA = {}
for _kode, _data in ALERGEN.items():
    for _k in [_kode] + list(_data["kata"]):
        if " " not in _k:
            ALERGI_KATA.setdefault(_k, _kode)
ALERGI_KATA.update({"laktosa": "susu", "lactose": "susu", "dairy": "susu", "nut": "kacang", "nuts": "kacang",
                    "shellfish": "seafood", "gandum": "gluten", "terigu": "gluten", "wheat": "gluten"})

# Pantangan di luar data kita (bawang, merica, wijen, ...): tidak bisa dijamin → arahkan ke waiter
PEMICU_PANTANG = {"alergi", "allergy", "allergic", "alergic", "pantang", "pantangan", "hindari", "menghindari", "avoid",
                  "intoleran"}
SAMBUNG_PANTANG = {"sama", "dengan", "terhadap", "ke", "to", "pada", "dan", "atau", "maupun", "and", "or", "juga",
                   "makan", "minum", "konsumsi", "mengonsumsi", "eat", "have", "kena", "punya", "of", "jenis", "semua",
                   "parah", "banget", "sekali", "bgt", "berat", "ringan", "dikit", "sedikit", "akut", "serius", "sangat",
                   "kalau", "kalo", "yang", "ada", "any", "kayak", "seperti"}
INTENSITAS_ALERGI = {"parah", "banget", "sekali", "bgt", "berat", "ringan", "dikit", "sedikit", "akut", "serius", "sangat"}


def _pantangan_asing(token, nama_menu=()):
    """'aku alergi bawang putih dan merica' → ['bawang putih', 'merica'] (bahan yang tidak ada di data alergen kita)."""
    hasil = []
    for i, w in enumerate(token):
        mulai = None
        if w in PEMICU_PANTANG:
            mulai = i + 1
        elif w == "tidak" and i + 1 < len(token) and token[i + 1] in ("bisa", "boleh", "dapat", "makan", "minum", "tahan",
                                                                       "konsumsi", "mengonsumsi"):
            mulai = i + 2
        elif w in ("can't", "cant", "don't", "dont", "cannot") and i + 1 < len(token) and token[i + 1] in ("eat", "have"):
            mulai = i + 2
        if mulai is None:
            continue
        frasa = []
        for x in token[mulai:mulai + 7]:
            dikenal = x in ALERGI_KATA or x in KATA_KONSEP or x in PREFERENSI or x == "daging"
            if x in SAMBUNG_PANTANG or dikenal:
                if frasa:
                    hasil.append(" ".join(frasa))
                    frasa = []
                continue
            berhenti = (x in UMUM or x in SAPAAN or x in TERIMA_KASIH or x in KATA_MINTA or x in NEGASI or x in PEMICU_PANTANG
                        or x.isdigit() or len(x) < 3 or x in PEMISAH)
            if berhenti or len(frasa) >= 2:
                break
            frasa.append(x)
        if frasa:
            hasil.append(" ".join(frasa))
    return list(dict.fromkeys(hasil))


KOSAKATA = (set(KATA_KONSEP) | set(PREFERENSI) | set(SUASANA) | SAPAAN | TERIMA_KASIH | NEGASI | set(LUAR_TOPIK)
            | {"alergi", "lainnya", "lebih_murah", "lebih_mahal", "berapa", "harga", "mirip"})
KOSAKATA_FUZZY = sorted(k for k in set(KATA_KONSEP) | set(PREFERENSI) | set(SUASANA) if len(k) >= 4 and "_" not in k)


# ---------------------------------------------------------------------------
# 2. INDEKS MENU (dibangun sekali, diperbarui otomatis saat menu berubah)
# ---------------------------------------------------------------------------

@dataclass
class MenuInfo:
    id: int
    nama: str
    nama_l: str
    sub_l: str
    kategori: str
    tag: set
    suhu: str
    harga: int
    alergen: set
    best_seller: bool
    tersedia: bool
    beralkohol: bool
    deskripsi: str
    ada_varian: bool = False
    konsep: set = field(default_factory=set)
    token_nama: set = field(default_factory=set)


class IndeksMenu:
    def __init__(self, daftar_menu):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.menu = {}
        for m in daftar_menu:
            info = MenuInfo(
                id=m.id, nama=m.nama, nama_l=" " + m.nama.lower() + " ", sub_l=(m.subkategori or "").lower(),
                kategori=m.kategori, tag=set(m.tag or []), suhu=m.suhu, harga=m.harga, alergen=set(m.alergen or []),
                best_seller=m.best_seller, tersedia=m.tersedia, beralkohol=m.beralkohol, deskripsi=m.deskripsi or "",
                ada_varian=bool(m.varian),
            )
            info.konsep = {k.kunci for k in DAFTAR_KONSEP if k.cocok(info)}
            info.token_nama = set(re.findall(r"[a-z0-9]+", info.nama_l))
            self.menu[m.id] = info
        # frekuensi kata di nama menu → kata langka = pembeda (contoh "carbonara", "tom", "yam")
        df = {}
        for info in self.menu.values():
            for t in info.token_nama:
                df[t] = df.get(t, 0) + 1
        self.df = df
        self.kata_nama = {t for t, n in df.items() if len(t) >= 3}
        self.ids = list(self.menu)
        dok = [
            f"{i.nama} {i.nama} {i.sub_l} {' '.join(i.tag)} {i.deskripsi}".lower() for i in self.menu.values()
        ]
        self.vektorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), sublinear_tf=True)
        self.matriks = self.vektorizer.fit_transform(dok) if dok else None

    def kemiripan(self, teks):
        """Kemiripan teks pesan dengan setiap menu (TF-IDF n-gram karakter, tahan salah ketik)."""
        if self.matriks is None or not teks.strip():
            return {}
        from sklearn.metrics.pairwise import cosine_similarity

        s = cosine_similarity(self.vektorizer.transform([teks.lower()]), self.matriks)[0]
        return dict(zip(self.ids, s))

    def sebut_nama(self, token):
        """Menu yang namanya disebut tamu ('carbonara', 'tom yam goong'). → [(skor, id)]"""
        token = set(token)
        hasil = []
        for info in self.menu.values():
            pembeda = {t for t in info.token_nama if self.df.get(t, 99) <= 3 and len(t) >= 3 and t not in KOSAKATA
                       and t not in ("treehouse", "tree", "house")}
            if not pembeda:
                continue
            kena = pembeda & token
            if not kena:
                continue
            umum_kena = (info.token_nama - pembeda) & token
            rasio = len(kena) / len(pembeda)
            khas = any(self.df.get(t) == 1 and len(t) >= 5 for t in kena)
            if rasio >= 0.99 or len(kena) >= 2 or khas:
                hasil.append((len(kena) * 2 + len(umum_kena) + rasio, info.id))
        hasil.sort(reverse=True)
        if not hasil:
            return []
        terbaik = hasil[0][0]
        return [(s, i) for s, i in hasil if s >= terbaik - 0.01][:3]


_indeks, _versi_indeks = None, None


def indeks_terkini():
    global _indeks, _versi_indeks
    from menu.models import Menu

    from .cbf import _versi_bersama

    versi = _versi_bersama()
    if _indeks is None or _versi_indeks != versi:
        _indeks, _versi_indeks = IndeksMenu(list(Menu.objects.all())), versi
    return _indeks


# ---------------------------------------------------------------------------
# 3. PEMAHAMAN BAHASA
# ---------------------------------------------------------------------------

@dataclass
class Grup:
    """Satu permintaan (contoh: 'nasi ayam pedas'). Satu pesan bisa berisi beberapa grup ('... sama es teh')."""
    bentuk: list = field(default_factory=list)   # OR, contoh kopi ATAU teh
    bahan: list = field(default_factory=list)    # AND, contoh nasi DAN ayam
    kategori: str = ""
    rasa: list = field(default_factory=list)     # AND, rasa:mangga / matcha sebagai rasa
    pref: list = field(default_factory=list)
    suhu: str = ""
    kecuali_konsep: list = field(default_factory=list)
    kecuali_pref: list = field(default_factory=list)

    def kosong(self):
        return not (self.bentuk or self.bahan or self.kategori or self.rasa)

    def ada_isi(self):
        """Ada permintaan apa pun: jenis, sifat, suhu, atau pantangan."""
        return not self.kosong() or bool(self.pref or self.suhu or self.kecuali_konsep or self.kecuali_pref)

    def ke_dict(self):
        return {k: v for k, v in self.__dict__.items() if v}

    @classmethod
    def dari_dict(cls, d):
        """Konteks datang dari browser: hanya nilai yang dikenal kosakata yang dipakai."""
        g = cls()
        if not isinstance(d, dict):
            return g

        def daftar(kunci, sah):
            nilai = d.get(kunci)
            return [str(x) for x in nilai if sah(str(x))][:6] if isinstance(nilai, list) else []

        konsep_sah = lambda x: x in KONSEP or (x.startswith("rasa:") and x[5:] in RASA_NAMA)  # noqa: E731
        g.bentuk = daftar("bentuk", lambda x: x in KONSEP and KONSEP[x].kelompok in ("bentuk", "alkohol"))
        g.bahan = daftar("bahan", lambda x: x in KONSEP and KONSEP[x].kelompok == "bahan")
        g.rasa = daftar("rasa", konsep_sah)
        g.pref = daftar("pref", lambda x: x in LABEL_PREF)
        g.kecuali_konsep = daftar("kecuali_konsep", konsep_sah)
        g.kecuali_pref = daftar("kecuali_pref", lambda x: x in LABEL_PREF or (x.startswith("suhu:") and x[5:] in ("dingin", "hangat")))
        kat = str(d.get("kategori") or "")
        g.kategori = kat if kat in KONSEP and KONSEP[kat].kelompok in ("kategori", "alkohol") else ""
        suhu = str(d.get("suhu") or "")
        g.suhu = suhu if suhu in ("dingin", "hangat") else ""
        return g


@dataclass
class Pemahaman:
    grup: list = field(default_factory=list)
    harga_maks: int = 0
    harga_min: int = 0
    murah: bool = False
    mahal: bool = False
    laris: bool = False
    alergi: list = field(default_factory=list)
    lainnya: bool = False
    maksud: str = "rekomendasi"      # rekomendasi | sapaan | terima_kasih | info | spesifik | luar_topik | tidak_dikenal
    menu_disebut: list = field(default_factory=list)
    kata_asing: list = field(default_factory=list)
    asing_dekat: list = field(default_factory=list)
    luar_topik: str = ""
    bahasa: str = "id"
    koreksi: dict = field(default_factory=dict)
    tanya: list = field(default_factory=list)
    bertanya: bool = False
    mirip: bool = False
    lanjutan: bool = False
    harga_dilepas: bool = False
    superlatif: str = ""
    rujukan: bool = False
    urutan: object = None
    keranjang: bool = False
    kenapa: bool = False
    obrolan: str = ""
    salam: str = ""
    kasar: bool = False
    keluhan: bool = False
    topik_luar: object = None
    pajak: bool = False
    pemesanan: str = ""
    suasana: str = ""
    ulasan: bool = False
    umur: int = 0
    anak: bool = False
    ngawur: bool = False
    minta_menu: bool = False
    tanya_ada: bool = False
    hindari: list = field(default_factory=list)
    hindari_baru: list = field(default_factory=list)
    alergi_asing: list = field(default_factory=list)


def _angka(teks, akhiran):
    n = float(teks.replace(",", "."))
    if akhiran in ("rb", "ribu", "k", "rban", "ribuan", "rbu") or n < 1000:
        n *= 1000
    return int(n)


POLA_RENTANG = re.compile(r"(\d+(?:[.,]\d+)?)\s*(rb|ribu|k)?\s*(?:-|sampai|sd|s/d|hingga|to|ke)\s*(\d+(?:[.,]\d+)?)\s*(rb|ribu|k)\b")
POLA_MAKS = re.compile(
    r"(?:di ?bawah|dibawah|kurang dari|maks(?:imal|imum)?|max|budget|budjet|bujet|anggaran|paling mahal|"
    r"tidak lebih dari|under|below|less than|up to|<|≤)\s*(?:rp\.?\s*)?(\d+(?:[.,]\d+)?)\s*(rb|ribu|k|rbu)?")
POLA_MIN = re.compile(r"(?:di ?atas|diatas|lebih dari|minimal|above|over|>)\s*(?:rp\.?\s*)?(\d+(?:[.,]\d+)?)\s*(rb|ribu|k)?")
POLA_KISARAN = re.compile(r"(?:sekitar|kisaran|around|kurleb|kira kira)?\s*(?:rp\.?\s*)?(\d+(?:[.,]\d+)?)\s*(rban|ribuan|rb an|k an|an)\b")
POLA_POLOS = re.compile(r"(?:rp\.?\s*)(\d+(?:[.,]\d+)?)\s*(rb|ribu|k)?|(\d+(?:[.,]\d+)?)\s*(rb|ribu|k|rbu)\b")
POLA_ORANG = re.compile(r"(\d+)\s*(?:orang|org|people|pax)|ber(dua|tiga|empat|lima|enam)")


ANGKA_KATA = {"pertama": 0, "kesatu": 0, "satu": 0, "first": 0, "kedua": 1, "dua": 1, "second": 1, "ketiga": 2,
              "tiga": 2, "third": 2, "keempat": 3, "empat": 3, "fourth": 3, "kelima": 4, "lima": 4, "fifth": 4,
              "terakhir": -1, "last": -1, "paling bawah": -1, "paling atas": 0}
POLA_SUPERLATIF = [
    (r"\b(paling|the most)\s+(murah|hemat|cheap)\w*|\btermurah\b|\bcheapest\b", "termurah"),
    (r"\b(paling|the most)\s+mahal\w*|\btermahal\b|\bmost expensive\b", "termahal"),
    (r"\b(paling|the most)\s+(laris|favorit|populer|banyak (dipesan|disukai|dibeli))\w*|\bterlaris\b|\bterfavorit\b|\bmost popular\b", "terfavorit"),
    (r"\b(paling|the most)\s+((kamu|lu|lo|anda)\s+)?(di\s*)?(direkomen\w*|enak|bagus|mantap|top|oke|ok|recommended|rekomen\w*|saran\w*|suka|cocok|pas|worth\w*)"
     r"|\bterbaik\b|\bthe best\b|\bbest one\b|\b(pilih|pilihin|pilihkan|pick)\s+(satu|1|one)\b|\bsatu (aja|saja)\b"
     r"|\b(mana|apa|which)\s+(yang\s+)?(paling\s+)?(enak|bagus|mantap|recommended|rekomen\w*|cocok|terbaik|oke|best)\b"
     r"|\b(kamu|lu|lo)\s+(pilih|rekomendasi\w*|saranin|sarankan|rekomen\w*)\b|\brekomendasi (kamu|mu|lu)\b|\brekomendasimu\b"
     r"|\bjadi (kamu|aku)\b|\bjagoan\w*\b|\bandalan\w*\b", "terbaik"),
]
POLA_RUJUKAN = r"\b(dari|di ?antara|antara|of|among)\s+(ke\s*)?(\d{1,2}(?!\s*(?:-|rb|ribu|k\b|000|\d))|dua|tiga|empat|lima|semua|itu|tadi|yang tadi|yang di ?atas|those|these|them)\b|\b(yang|menu) tadi\b|\btadi itu\b"
POLA_URUTAN = re.compile(
    r"(?<!dari )\b(?:yang\s+|menu\s+)?(?:nomor|no\.?|nmr|number|#)\s*(\d)\b|(?<!dari )\byang\s+ke-?\s*(\d)\b"
    r"|\b(?:yang|menu|the)\s+(pertama|kedua|ketiga|keempat|kelima|terakhir|paling atas|paling bawah|first|second|third|fourth|last)\b"
    r"|^\s*(pertama|kedua|ketiga|keempat|kelima|terakhir)\b")
POLA_KERANJANG = r"\b(masukin|masukkan|masukan|tambahin|tambahkan|add|taruh)\b|\b(keranjang|cart)\b|\b(pesan|order|ambil) (yang|itu|ini)\b|\b(oke|ok|sip|yaudah|ya udah|deal) (yang|aku ambil|ambil|pesan) (itu|ini)\b"
POLA_KENAPA = r"\b(kenapa|mengapa|why|alasan\w*|kok bisa|apa alasannya|kok itu)\b"
POLA_OBROLAN = [
    (r"\b(siapa (kamu|lu|lo|anda)|(kamu|lu|lo|anda) siapa|nama (kamu|mu|lu)|who are you|kamu (itu )?(apa|robot|manusia|ai|bot|chatgpt))\b", "identitas"),
    (r"\b(bisa (bantu )?apa( saja| aja)?|bisa ngapain|cara (pakai|pake|make)|what can you do|help|bantuan|fitur)\b", "kemampuan"),
    (r"\b(bingung|terserah|apa aja|apa saja|bebas|random|surprise me|kasih kejutan|gatau|gak tau|ga tau|tidak tau|tidak tahu)\b", "bingung"),
    (r"^\s*((wk)+\w*|(ha)+h?|(he)+h?|(hi)+|lol|xixi\w*|awok\w*|lucu)\s*$", "tertawa"),
    (r"\b(mantap|keren|bagus|nice|good job|pinter|pintar|hebat)\s*(banget|bgt|sekali|deh|ya)?\s*$", "pujian"),
]


def _rujukan(t):
    """Kenali kalimat yang merujuk ke jawaban sebelumnya. Bagian yang dikenali dihapus dari teks."""
    r = {"superlatif": "", "rujukan": False, "urutan": None, "keranjang": False, "kenapa": False, "obrolan": ""}
    for pola, jenis in POLA_SUPERLATIF:
        if re.search(pola, t):
            r["superlatif"] = r["superlatif"] or jenis
            t = re.sub(pola, " ", t)
    if re.search(POLA_RUJUKAN, t):
        r["rujukan"] = True
        t = re.sub(POLA_RUJUKAN, " ", t)
    m = POLA_URUTAN.search(t)
    if m:
        angka = next(g for g in m.groups() if g)
        r["urutan"] = int(angka) - 1 if angka.isdigit() else ANGKA_KATA.get(angka, 0)
        t = t[:m.start()] + " " + t[m.end():]
    if re.search(POLA_KERANJANG, t):
        r["keranjang"] = True
        t = re.sub(POLA_KERANJANG, " ", t)
    if re.search(POLA_KENAPA, t):
        r["kenapa"] = True
        t = re.sub(POLA_KENAPA, " ", t)
    for pola, jenis in POLA_OBROLAN:
        if re.search(pola, t):
            r["obrolan"] = jenis
            if jenis != "bingung":
                t = re.sub(pola, " ", t)
            break
    return r, t


def normalisasi(teks):
    t = teks.lower()
    t = re.sub(r"(\d)\.(\d{3})", r"\1\2", t)            # 50.000 → 50000
    t = re.sub(r"([a-z])\1{2,}", r"\1\1", t)             # bangeeet → bangeet
    t = re.sub(r"\b(\w+)-\1\b", r"\1", t)                # manis-manis → manis
    t = re.sub(r"\b(\w+)2\b", r"\1", t)                  # rame2 → rame
    for a, b in sorted(FRASA.items(), key=lambda x: -len(x[0])):
        t = re.sub(rf"\b{re.escape(a)}\b", b, t)
    return t


def deteksi_bahasa(token):
    en = sum(1 for t in token if t in KATA_INGGRIS)
    idn = sum(1 for t in token if t in KATA_INDONESIA)
    return "en" if en > idn and en >= 2 else "id"


def pahami(pesan, indeks=None):
    """Teks tamu → Pemahaman (tanpa menyentuh database selain indeks menu)."""
    p = Pemahaman()
    d = gaya.deteksi(pesan)
    p.salam, p.kasar, p.keluhan = d["salam"], d["kasar"], d["keluhan"]
    p.topik_luar, p.pajak, p.pemesanan = d["topik_luar"], d["pajak"], d["pemesanan"]
    p.ulasan, p.umur, p.anak = d["ulasan"], d["umur"], d["anak"]
    p.ngawur = gaya.ngawur(gaya.bersihkan(pesan)) and not d["kasar"]
    t = normalisasi(gaya.bersihkan(pesan))
    r, t = _rujukan(t)
    for k, v in r.items():
        setattr(p, k, v)

    # --- harga & jumlah orang (diambil dulu supaya angkanya tidak dibaca sebagai kata) ---
    jumlah_orang = 0
    for m in POLA_ORANG.finditer(t):
        jumlah_orang = int(m.group(1)) if m.group(1) else {"dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6}[m.group(2)]
    t = POLA_ORANG.sub(" ", t)
    if (m := POLA_RENTANG.search(t)):
        p.harga_min, p.harga_maks = _angka(m.group(1), m.group(4)), _angka(m.group(3), m.group(4))
        t = t.replace(m.group(0), " ")
    if (m := POLA_MAKS.search(t)):
        p.harga_maks = _angka(m.group(1), m.group(2))
        t = t.replace(m.group(0), " ")
    if (m := POLA_MIN.search(t)):
        p.harga_min = _angka(m.group(1), m.group(2))
        t = t.replace(m.group(0), " ")
    if (m := POLA_KISARAN.search(t)):
        n = _angka(m.group(1), "rb")
        p.harga_maks = p.harga_maks or int(n * 1.15)
        t = t.replace(m.group(0), " ")
    if not p.harga_maks and (m := POLA_POLOS.search(t)):
        p.harga_maks = _angka(m.group(1) or m.group(3), m.group(2) or m.group(4))
        t = t.replace(m.group(0), " ")
    if p.harga_maks and p.harga_maks < 5000:
        p.harga_maks = 0
    if 0 < p.harga_maks < p.harga_min:
        p.harga_min = 0

    mentah = re.findall(r"[a-z0-9_']+", t)
    token = []
    for w in mentah:
        w = SLANG.get(w, w)
        for bagian in w.split():
            if bagian:
                token.append(bagian)
    p.bahasa = deteksi_bahasa(re.findall(r"[a-z']+", pesan.lower()))

    # --- koreksi salah ketik (kopii → kopi, cofee → coffee) ---
    nama_menu = indeks.kata_nama if indeks else set()
    for i, w in enumerate(token):
        if w in KOSAKATA or w in nama_menu or w in UMUM or len(w) < 4 or w.isdigit():
            continue
        cocok = difflib.get_close_matches(w, KOSAKATA_FUZZY, n=1, cutoff=0.85)
        if cocok:
            p.koreksi[w] = cocok[0]
            token[i] = cocok[0]
        elif indeks:
            cocok = difflib.get_close_matches(w, sorted(nama_menu), n=1, cutoff=0.82)
            if cocok:
                token[i] = cocok[0]
    p.tanya = [w for w in token if w in KATA_TANYA_INFO]
    p.minta_menu = any(w in KATA_MINTA for w in token)
    p.tanya_ada = any(w in KATA_ADA for w in token)
    p.bertanya = "?" in pesan or any(w in KATA_BERTANYA for w in token) or (len(token) > 1 and token[-1] == "tidak")

    # --- maksud khusus ---
    isi = [w for w in token if w not in UMUM]
    ada_rujukan = (p.superlatif or p.rujukan or p.urutan is not None or p.keranjang or p.kenapa or p.pemesanan
                   or p.topik_luar or p.pajak or p.keluhan or p.kasar)
    if token and not ada_rujukan and all(w in SAPAAN or w in UMUM for w in token) and any(w in SAPAAN for w in token):
        p.maksud = "sapaan"
        return p
    if token and not ada_rujukan and any(w in TERIMA_KASIH for w in token) \
            and all(w in TERIMA_KASIH or w in UMUM or w in SAPAAN for w in token):
        p.maksud = "terima_kasih"
        return p

    # --- alergi dalam kalimat: "aku alergi kacang", "ga bisa makan udang" ---
    for i, w in enumerate(token):
        if w in ("alergi", "allergy", "allergic", "alergic"):
            for nxt in token[i + 1:i + 4]:
                if nxt in ALERGI_KATA:
                    p.alergi.append(ALERGI_KATA[nxt])
                    break
    p.alergi = list(dict.fromkeys(p.alergi))

    # --- pantangan yang tidak ada di data kita (bawang, merica, ...) ---
    p.alergi_asing = _pantangan_asing(token, nama_menu)
    kata_pantang = {x for f in p.alergi_asing for x in f.split()}

    # --- pecah menjadi segmen permintaan + kenali negasi ---
    grup = [Grup()]
    neg_sisa = 0
    neg_lanjut = False
    setelah_alergi = 0
    for idx_t, w in enumerate(token):
        if w in ("alergi", "allergy", "allergic", "alergic"):
            setelah_alergi = 3
            continue
        if w in kata_pantang:
            neg_sisa, neg_lanjut, setelah_alergi = 0, True, 0   # "bawang dan seafood": seafood tetap pantangan
            continue
        if setelah_alergi:
            setelah_alergi -= 1
            if w in INTENSITAS_ALERGI:
                continue
            if not (w in ALERGI_KATA or w in KATA_KONSEP or w in PREFERENSI or w == "daging" or w in SAMBUNG_PANTANG):
                setelah_alergi = 0          # "alergi bawang, mau kopi": kata setelah bahan asing bukan pantangan lagi
            elif w in ALERGI_KATA:
                setelah_alergi = 0
                continue
            if w in KATA_KONSEP or w in PREFERENSI or w == "daging":
                neg_sisa = max(neg_sisa, 1)       # "alergi daging" = hindari daging, bukan minta daging
                setelah_alergi = 0
        if w in NEGASI:
            neg_sisa, neg_lanjut = 3, False
            continue
        if neg_sisa and w in PENGISI_NEGASI:
            continue
        if neg_lanjut and w in ("dan", "atau", "maupun", "and", "or", "juga"):
            neg_sisa, neg_lanjut = 1, False
            continue
        neg_lanjut = False
        if w in PEMISAH:
            neg_sisa = 0
            if w in ("atau", "or"):
                continue
            if not grup[-1].kosong():
                grup.append(Grup())
            continue
        g = grup[-1]
        negatif = neg_sisa > 0
        if neg_sisa:
            neg_sisa -= 1
            if w in KATA_KONSEP or w in PREFERENSI or w in ALERGI_KATA:
                neg_sisa, neg_lanjut = 0, True
        if w == "lainnya":
            p.lainnya = True
            p.lanjutan = True
        elif w == "mirip":
            p.mirip, p.lanjutan = True, True
        elif w == "lebih_murah":
            p.murah, p.lanjutan = True, True
            p.harga_maks = p.harga_maks or -1          # diisi dari menu yang tadi ditampilkan
        elif w == "lebih_mahal":
            p.mahal, p.lanjutan = True, True
        elif w in SUASANA and not negatif:
            p.suasana = p.suasana or w
            konsep, pref = SUASANA[w]
            for k in konsep:
                _tambah_konsep(g, k, ganti_kategori=False)
            for pr in pref:
                _tambah_pref(g, ("suhu:" + pr) if pr in ("dingin", "hangat") else pr)
        elif w in KATA_KONSEP:
            kunci = "daging" if (w == "daging" and negatif) else KATA_KONSEP[w]
            if negatif:
                if kunci not in g.kecuali_konsep:
                    g.kecuali_konsep.append(kunci)
            else:
                _tambah_konsep(g, kunci)
        elif w in PREFERENSI:
            jenis, nilai = PREFERENSI[w]
            if jenis == "murah":
                p.murah = not negatif
            elif jenis == "laris":
                p.laris = True
            elif negatif:
                kunci = ("suhu:" + nilai) if jenis == "suhu" else nilai
                if kunci not in g.kecuali_pref:
                    g.kecuali_pref.append(kunci)
            else:
                _tambah_pref(g, nilai if jenis == "tag" else ("suhu:" + nilai))
        elif w in ALERGI_KATA and negatif:
            p.alergi.append(ALERGI_KATA[w])
        elif w not in UMUM and w not in SAPAAN and w not in TERIMA_KASIH and w not in KATA_TANYA_INFO and len(w) >= 3 \
                and not w.isdigit() and w not in nama_menu and w not in LUAR_TOPIK:
            p.kata_asing.append(w)
            tetangga = token[max(idx_t - 1, 0):idx_t] + token[idx_t + 1:idx_t + 2]
            if any(x in KATA_KONSEP for x in tetangga):
                p.asing_dekat.append(" ".join(token[idx_t:idx_t + 2]) if idx_t + 1 < len(token) and token[idx_t + 1] in KATA_KONSEP
                                     else " ".join(token[idx_t - 1:idx_t + 1]))

    if POLA_PANTANGAN.search(t) or POLA_PANTANGAN.search(" ".join(token)):   # token: "ga bisa" sudah jadi "tidak bisa"
        for g in grup:
            for x in g.kecuali_konsep + [y for y in g.kecuali_pref if not y.startswith("suhu:")]:
                if x not in p.hindari:
                    p.hindari.append(x)
    # "panas" setelah kata cuaca berarti tamu kepanasan → mau yang dingin
    if re.search(r"\b(lagi|cuaca|udara|hari ini|siang ini)\s+(panas|terik)|\bpanas banget\b|\bpanas sekali\b", t):
        for g in grup:
            if g.suhu == "hangat":
                g.suhu = "dingin"
                if "segar" not in g.pref:
                    g.pref.append("segar")
    if jumlah_orang >= 3:
        for g in grup:
            if "berbagi" not in g.pref:
                g.pref.append("berbagi")
    p.alergi = list(dict.fromkeys(a for a in p.alergi if a in ALERGEN))

    # grup tanpa jenis menu (hanya preferensi) digabung ke grup sebelumnya
    rapi = []
    for g in grup:
        hanya_bahan = g.bahan and not (g.bentuk or g.kategori or g.rasa)
        sebelumnya_makanan = rapi and any(KONSEP[k].kategori == "makanan" for k in rapi[-1].bentuk)
        if rapi and (g.kosong() or (hanya_bahan and sebelumnya_makanan)):
            _gabung(rapi[-1], g)
        else:
            rapi.append(g)
    # grup pertama kosong tapi grup berikutnya punya jenis: pindahkan preferensinya
    if len(rapi) > 1 and rapi[0].kosong():
        _gabung(rapi[1], rapi.pop(0))
    p.grup = [g for g in rapi if not g.kosong() or g.pref or g.suhu or g.kecuali_konsep or g.kecuali_pref] or [Grup()]

    # --- nama menu disebut? ---
    if indeks:
        disebut = indeks.sebut_nama(token)
        if disebut:
            p.menu_disebut = [i for _, i in disebut]
            jenis_umum = {k for g in p.grup for k in g.bentuk + g.bahan}
            dicakup = all(any(KONSEP[k].cocok(indeks.menu[i]) for i in p.menu_disebut) for k in jenis_umum if k in KONSEP)
            if dicakup:
                p.maksud = "info" if p.bertanya else "spesifik"
                p.kata_asing = []
    if p.alergi_asing:
        # "allergic to garlic" bukan berarti minta menu bergarlic; bahan ini tidak ada di data kita → tanya waiter
        p.menu_disebut, p.maksud, p.kata_asing = [], "alergi_asing", []
        return p
    if any(w in ("alergi", "allergy", "allergic", "alergic") for w in token) and not p.alergi and not p.hindari \
            and not any(g.ada_isi() or g.kecuali_konsep or g.kecuali_pref for g in p.grup) and not p.menu_disebut:
        p.maksud, p.kata_asing = "alergi_tanya", []      # "aku alergi" tanpa keterangan → tanya alergi apa
        return p
    tanpa_menu = not any(g.ada_isi() for g in p.grup) and not p.menu_disebut \
        and not (p.harga_maks or p.harga_min or p.murah or p.laris or p.lanjutan or p.superlatif or p.alergi)
    if p.maksud in ("rekomendasi", "kosong", "tidak_dikenal") and tanpa_menu:
        if p.pemesanan:
            p.maksud = "pemesanan"
        elif p.ulasan:
            p.maksud = "ulasan"
        elif p.umur:
            p.maksud = "umur"
        elif p.topik_luar:
            p.maksud = "luar_topik"
        elif p.pajak:
            p.maksud = "pajak"
        elif p.keluhan:
            p.maksud = "keluhan"
        elif p.kasar and not (p.rujukan or p.urutan is not None or p.keranjang or p.kenapa):
            p.maksud = "kasar"
        if p.maksud in ("pemesanan", "luar_topik", "pajak", "keluhan", "kasar", "ulasan", "umur"):
            p.kata_asing = []
    if p.maksud in ("rekomendasi", "kosong", "tidak_dikenal") and p.obrolan in ("identitas", "kemampuan", "tertawa", "pujian") \
            and all(g.kosong() and not g.pref for g in p.grup):
        p.maksud, p.kata_asing = "obrolan", []
    if p.maksud == "rekomendasi" and not p.lanjutan and not any(g.ada_isi() for g in p.grup) \
            and not (p.harga_maks or p.harga_min or p.murah or p.laris or p.alergi):
        if p.kata_asing:
            p.maksud = "tidak_dikenal"
        elif not isi:
            p.maksud = "kosong"
    tanpa_isi = not any(g.ada_isi() for g in p.grup) and not p.menu_disebut and not (
        p.harga_maks or p.harga_min or p.murah or p.laris or p.lanjutan or p.superlatif or p.rujukan or p.alergi
        or p.urutan is not None or p.keranjang or p.kenapa or p.mirip)
    if tanpa_isi and p.maksud in ("kosong", "tidak_dikenal", "rekomendasi") and p.obrolan != "bingung":
        if p.ngawur:
            p.maksud, p.kata_asing = "tidak_paham", []
        elif p.maksud == "kosong" and not p.minta_menu:
            p.maksud = "tidak_paham"
    return p


def _tambah_konsep(g, kunci, ganti_kategori=True):
    if kunci.startswith("rasa:"):
        if kunci not in g.rasa:
            g.rasa.append(kunci)
        return
    k = KONSEP[kunci]
    if k.kelompok == "kategori":
        if ganti_kategori or not g.kategori:
            g.kategori = kunci
    elif k.kelompok == "bahan":
        if kunci not in g.bahan:
            g.bahan.append(kunci)
    elif kunci not in g.bentuk:
        g.bentuk.append(kunci)


def _tambah_pref(g, nilai):
    if nilai.startswith("suhu:"):
        g.suhu = nilai[5:]
    elif nilai not in g.pref:
        g.pref.append(nilai)


def _gabung(tujuan, asal):
    for f in ("bentuk", "bahan", "rasa", "pref", "kecuali_konsep", "kecuali_pref"):
        for x in getattr(asal, f):
            if x not in getattr(tujuan, f):
                getattr(tujuan, f).append(x)
    tujuan.suhu = asal.suhu or tujuan.suhu
    tujuan.kategori = tujuan.kategori or asal.kategori


def gabung_konteks(p, konteks):
    """Pesan lanjutan ('yang lebih murah', 'yang dingin aja', 'lainnya') memakai permintaan sebelumnya."""
    if not isinstance(konteks, dict):
        return p
    alergi_lama = [a for a in konteks.get("alergi", []) if a in ALERGEN]
    p.alergi = list(dict.fromkeys(alergi_lama + p.alergi))
    tanpa_jenis = all(g.kosong() for g in p.grup)
    if p.maksud not in ("rekomendasi",) or not tanpa_jenis or not konteks.get("grup"):
        return p
    ada_perubahan = p.lanjutan or any(g.pref or g.suhu or g.kecuali_konsep or g.kecuali_pref for g in p.grup) \
        or p.harga_maks or p.harga_min or p.murah or p.laris or p.alergi != alergi_lama
    if not ada_perubahan:
        return p
    baru = p.grup[0]
    lama = [Grup.dari_dict(d) for d in konteks["grup"]][:3]
    for g in lama:
        if baru.suhu:
            g.suhu = baru.suhu
            g.kecuali_pref = [x for x in g.kecuali_pref if not x.startswith("suhu:")]
        for x in baru.pref:
            if x not in g.pref:
                g.pref.append(x)
            if x in g.kecuali_pref:
                g.kecuali_pref.remove(x)
        for x in baru.kecuali_pref:
            if x not in g.kecuali_pref:
                g.kecuali_pref.append(x)
            if x in g.pref:
                g.pref.remove(x)
            if x == "suhu:" + g.suhu:
                g.suhu = ""
        for x in baru.kecuali_konsep:
            if x not in g.kecuali_konsep:
                g.kecuali_konsep.append(x)
    p.grup = lama
    p.lanjutan = True
    if not (p.harga_maks or p.harga_min):
        p.harga_maks, p.harga_min = int(konteks.get("harga_maks") or 0), int(konteks.get("harga_min") or 0)
    elif p.harga_maks == -1:
        pass
    p.murah = p.murah or (bool(konteks.get("murah")) and not p.mahal)
    p.harga_maks = max(min(int(p.harga_maks), 5_000_000), -1) if str(p.harga_maks).lstrip("-").isdigit() else 0
    p.harga_min = max(min(int(p.harga_min), 5_000_000), 0) if str(p.harga_min).isdigit() else 0
    return p


# ---------------------------------------------------------------------------
# 4. PENYARINGAN + PEMERINGKATAN
# ---------------------------------------------------------------------------

@dataclass
class HasilGrup:
    grup: Grup
    menu: list            # [(skor, MenuInfo, alasan)]
    total: int
    catatan: list
    disaring_alergi: int = 0


def _konsep_cocok(g, m):
    """Syarat wajib jenis menu."""
    if g.bentuk:
        bisa_rasa = {"kopi", "teh", "matcha", "cokelat"}
        utama = [k for k in g.bentuk if k not in bisa_rasa]
        if utama:  # contoh "kue matcha": kue = bentuk, matcha = rasa
            if not any(KONSEP[k].cocok(m) for k in utama):
                return False
            for k in g.bentuk:
                if k in bisa_rasa and not KONSEP[k].rasa(m):
                    return False
        elif not any(KONSEP[k].cocok(m) for k in g.bentuk):
            return False
    for k in g.bahan:
        if not KONSEP[k].cocok(m):
            return False
    if g.kategori:
        kat = KONSEP[g.kategori]
        if not kat.cocok(m):
            # "minuman kopi" ok; "makanan" + "es krim" → kategori dari bentuk menang
            if not (g.bentuk and all(KONSEP[k].kategori and KONSEP[k].kategori != kat.kategori for k in g.bentuk)):
                return False
    elif g.bahan and not g.bentuk and all(KONSEP[k].kategori == "makanan" for k in g.bahan):
        if m.kategori != "makanan":
            return False
    for r in g.rasa:
        kata = RASA_NAMA.get(r[5:], ())
        if not (any(k in m.nama_l for k in kata) or r[5:] in m.tag):
            return False
    return True


def _melanggar(g, m):
    for k in g.kecuali_konsep:
        if k.startswith("rasa:"):
            if any(x in m.nama_l for x in RASA_NAMA.get(k[5:], ())):
                return True
        elif k in KONSEP and KONSEP[k].cocok(m):
            return True
        elif k in ("telur", "seafood", "ikan") and ({"telur": "telur"}.get(k, "seafood") in m.alergen):
            return True
    for x in g.kecuali_pref:
        if x.startswith("suhu:"):
            if m.suhu == x[5:]:
                return True
        elif x == "susu":
            if "susu" in m.tag or "susu" in m.alergen:
                return True
        elif x in m.tag:
            return True
    return False


def _suhu_cocok(suhu_minta, m):
    return m.suhu == suhu_minta or m.suhu == "fleksibel"


def susun(p, indeks, skor_pakar, skor_cbf, kemiripan, tampil_lama=(), harga_tadi=(), jumlah_suka=None):
    """Jalankan saringan & peringkat untuk setiap grup."""
    alergi = set(p.alergi)
    boleh_alkohol = any(KONSEP[k].kelompok == "alkohol" for g in p.grup for k in g.bentuk + ([g.kategori] if g.kategori else []))
    maks = p.harga_maks
    if maks == -1:
        maks = int(min(harga_tadi) - 1) if harga_tadi else 0
        p.harga_maks = maks
    hasil = []
    for g in p.grup:
        catatan = []
        disaring_alergi = 0
        pool = []
        for m in indeks.menu.values():
            if not m.tersedia or m.kategori == "lainnya":
                continue
            if "pendamping" in m.tag and not (g.bentuk or g.bahan):
                continue    # nasi putih, tumis pokcoy: hanya muncul kalau tamu memang mencari jenisnya
            if (m.beralkohol or m.kategori == "alkohol") and not boleh_alkohol:
                continue
            if not _konsep_cocok(g, m) or _melanggar(g, m):
                continue
            if alergi & m.alergen:
                disaring_alergi += 1
                continue
            pool.append(m)
        sebelum_harga = pool
        if maks or p.harga_min:
            pool = [m for m in pool if (not maks or m.harga <= maks) and m.harga >= p.harga_min]
            if not pool and sebelum_harga:
                termurah = min(sebelum_harga, key=lambda m: m.harga)
                catatan.append(("harga_lepas", termurah.harga))
                pool = sorted(sebelum_harga, key=lambda m: m.harga)[:MAKS_SATU_GRUP]
        # preferensi suhu & rasa: dipakai sebagai saringan kalau masih ada hasilnya
        if g.suhu and pool:
            cocok = [m for m in pool if _suhu_cocok(g.suhu, m)]
            if cocok:
                pool = cocok
            else:
                catatan.append(("suhu_lepas", g.suhu))
        pref_tag = [x for x in g.pref if x in PREF_TEGAS]
        if pref_tag and pool:
            semua = [m for m in pool if all((x in m.tag) or (x == "susu" and "susu" in m.alergen) for x in pref_tag)]
            sebagian = [m for m in pool if any(x in m.tag for x in pref_tag)]
            if semua:
                pool = semua
            elif sebagian:
                pool = sebagian
                catatan.append(("pref_sebagian", pref_tag))
            else:
                catatan.append(("pref_lepas", pref_tag))
        jumlah_suka = jumlah_suka or {}
        if p.laris and any(m.best_seller for m in pool):
            pool = [m for m in pool if m.best_seller]
        elif p.laris and any(jumlah_suka.get(m.id) for m in pool):
            pool = [m for m in pool if jumlah_suka.get(m.id)]
        if p.lainnya and tampil_lama:
            pool = [m for m in pool if m.id not in tampil_lama]
            if not pool:
                catatan.append("habis_lainnya")
        total = len(pool)
        # skor
        dinilai = []
        for m in pool:
            pakar = skor_pakar.get(m.id, (0.5, ""))
            s_pakar = pakar[0]
            s_teks = kemiripan.get(m.id, 0.0)
            s_cbf = skor_cbf.get(m.id)
            s_pref = (sum(1 for x in g.pref if x in m.tag) / len(g.pref)) if g.pref else 0.0
            if s_cbf is None:
                skor = 0.50 * s_pakar + 0.30 * min(s_teks * 2, 1) + 0.20 * s_pref
            else:
                skor = 0.40 * s_pakar + 0.20 * min(s_teks * 2, 1) + 0.25 * s_cbf + 0.15 * s_pref
            if m.best_seller:
                skor += 0.15 if p.laris else 0.03
            if p.laris and not m.best_seller and jumlah_suka:
                skor = 0.3 * skor + 0.7 * (jumlah_suka.get(m.id, 0) / max(max(jumlah_suka.values()), 1))
            dinilai.append((skor, m, _alasan(g, m, p, pakar[1], s_cbf)))
        if p.murah or p.mahal:  # "yang murah" / "paling murah": urut harga dulu, baru skor
            dinilai.sort(key=lambda x: ((x[1].harga if p.murah else -x[1].harga), -x[0], x[1].id))
        else:
            dinilai.sort(key=lambda x: (-x[0], x[1].harga, x[1].id))
        hasil.append(HasilGrup(g, dinilai, total, catatan, disaring_alergi))
    return hasil


def _alasan(g, m, p, alasan_pakar, s_cbf):
    en = p.bahasa == "en"
    bagian = []
    if g.suhu and _suhu_cocok(g.suhu, m):
        if m.suhu == "fleksibel":
            bagian.append(("can be served " + ("hot" if g.suhu == "hangat" else "iced")) if en
                          else ("bisa " + ("hot" if g.suhu == "hangat" else "ice")))
        else:
            bagian.append(LABEL_PREF[g.suhu][1 if en else 0])
    for x in g.pref:
        if x in m.tag and x in LABEL_PREF and x not in ("dingin", "hangat"):
            bagian.append(LABEL_PREF[x][1 if en else 0])
    if s_cbf is not None and s_cbf >= 0.6:
        bagian.append("matches your taste" if en else "sesuai seleramu")
    if m.best_seller:
        bagian.append("best seller")
    if alasan_pakar and len(bagian) < 2 and not en and not g.suhu \
            and not (m.best_seller and "best seller" in alasan_pakar.lower()):
        bagian.append(alasan_pakar[0].lower() + alasan_pakar[1:])
    return ", ".join(dict.fromkeys(bagian))[:90]


# ---------------------------------------------------------------------------
# 5. JAWABAN
# ---------------------------------------------------------------------------

def rupiah(n):
    n = int(n)
    if n % 1000 == 999:  # batas dari "yang lebih murah" (harga termurah tadi − 1)
        n += 1
    return "Rp" + f"{n:,}".replace(",", ".")


def _label_kecuali(x, en):
    if x.startswith("rasa:"):
        return ("no " if en else "tanpa ") + x[5:].replace("_", " ")
    if x.startswith("suhu:"):
        return ("not " if en else "tidak ") + LABEL_PREF[x[5:]][1 if en else 0]
    if x == "susu":
        return "no milk" if en else "tanpa susu"
    if x in KONSEP:
        return ("no " if en else "tanpa ") + (KONSEP[x].label_en if en else KONSEP[x].label)
    return ("not " if en else "tidak ") + LABEL_PREF.get(x, (x, x))[1 if en else 0]


def label_grup(g, en=False):
    """Ringkasan permintaan: 'kopi dingin tanpa susu' / 'iced coffee, no milk'."""
    i = 1 if en else 0
    bisa_rasa = {"kopi", "teh", "matcha", "cokelat"}
    utama = [k for k in g.bentuk if k not in bisa_rasa]
    tambah_rasa = [k for k in g.bentuk if k in bisa_rasa] if utama else []
    jenis = [(KONSEP[k].label_en if en else KONSEP[k].label) for k in (utama or g.bentuk)]
    inti = (" or " if en else " atau ").join(jenis)
    if tambah_rasa:
        r = " ".join(KONSEP[k].label_en if en else KONSEP[k].label for k in tambah_rasa)
        inti = f"{r} {inti}" if en else f"{inti} {r}"
    rasa = [r[5:].replace("_", " ") for r in g.rasa]
    bahan = [(KONSEP[k].label_en if en else KONSEP[k].label) for k in g.bahan]
    kategori = (KONSEP[g.kategori].label_en if en else KONSEP[g.kategori].label) if g.kategori and not g.bentuk else ""
    sifat = ([LABEL_PREF[g.suhu][i]] if g.suhu else []) + [LABEL_PREF[x][i] for x in g.pref if x in LABEL_PREF]
    kecuali = [_label_kecuali(x, en) for x in g.kecuali_konsep + g.kecuali_pref]
    if en:
        benda = " ".join(x for x in rasa + bahan + [inti, kategori] if x) or "options"
        teks = " ".join(sifat + [benda])
    else:
        benda = " ".join(x for x in [inti, kategori] + bahan + rasa if x) or "menu"
        teks = " ".join([benda] + sifat)
    return ", ".join([teks] + kecuali) if kecuali else teks


def chip_pemahaman(p):
    en = p.bahasa == "en"
    chip = []
    for g in p.grup:
        lbl = label_grup(g, en).strip()
        if lbl and lbl not in ("menu", "options"):
            chip.append(lbl)
    if p.harga_maks > 0 and not p.harga_dilepas:
        tanda = "< " if p.harga_maks % 1000 == 999 else "≤ "
        chip.append((tanda if not p.harga_min else f"{rupiah(p.harga_min)}–") + rupiah(p.harga_maks))
    elif p.harga_min:
        chip.append("≥ " + rupiah(p.harga_min))
    if p.murah:
        chip.append("cheapest first" if en else "termurah dulu")
    if p.laris:
        chip.append("guest favorites" if en else "favorit tamu")
    for a in p.alergi:
        chip.append(("no " if en else "tanpa ") + ALERGEN[a]["label"].lower())
    return chip[:6]


def saran_lanjutan(p, hasil):
    en = p.bahasa == "en"
    s = []
    g = hasil[0].grup if hasil else Grup()
    total = sum(h.total for h in hasil)
    tampil = sum(min(len(h.menu), MAKS_PER_GRUP if len(hasil) > 1 else MAKS_SATU_GRUP) for h in hasil)
    if total > tampil:
        s.append("Show me others" if en else "Lihat lainnya")
    ada = [m for h in hasil for _, m, _ in h.menu]
    if any(m.suhu == "fleksibel" for m in ada) and not g.suhu:
        s += ["Iced please", "Hot please"] if en else ["Yang ice", "Yang hot"]
    elif not g.suhu and len({m.suhu for m in ada}) > 1:
        s.append("Something cold" if en else "Yang dingin aja")
    if ada and not p.murah:
        s.append("Cheaper ones" if en else "Yang lebih murah")
    kat = {m.kategori for m in ada}
    if kat == {"makanan"}:
        s.append("And a drink?" if en else "Sekalian minumnya")
    elif kat == {"minuman"}:
        s.append("Any snacks?" if en else "Ada camilan?")
    if not ada:
        s = ["Coffee", "Something fresh", "Under 50k"] if en else ["Kopi", "Yang segar", "Di bawah 50rb"]
    return list(dict.fromkeys(s))[:4]


def _teks_harga(p, en):
    if p.harga_dilepas:
        return ""
    if p.harga_maks > 0 and p.harga_min:
        return f" {rupiah(p.harga_min)}–{rupiah(p.harga_maks)}"
    if p.harga_maks > 0:
        return f" under {rupiah(p.harga_maks)}" if en else f" di bawah {rupiah(p.harga_maks)}"
    if p.harga_min:
        return f" above {rupiah(p.harga_min)}" if en else f" di atas {rupiah(p.harga_min)}"
    return ""


def _label_tampil(p, g, en):
    lbl = label_grup(g, en)
    if p.laris and lbl in ("menu", "options"):
        lbl = "guest favorites" if en else "menu favorit tamu"
    return lbl


DAGING = {"sapi", "ayam", "kambing", "bebek", "daging"}


def _konflik_pantangan(g, hindari):
    """Jenis yang diminta tamu justru ada di daftar pantangannya ('alergi daging' lalu 'mau beef burger')."""
    for k in g.bentuk + g.bahan:
        if k in hindari or (k in DAGING and "daging" in hindari):
            return k if k in hindari else "daging"
    return ""


def _kalimat_hasil(p, hasil):
    """→ (kepala, catatan). Kepala = kalimat jumlah pilihan (bisa diganti pembuka yang lebih santai)."""
    en = p.bahasa == "en"
    kepala, catatan = [], []
    banyak = len(hasil) > 1
    harga_teks = _teks_harga(p, en)
    for h in hasil:
        lbl = _label_tampil(p, h.grup, en)
        n = min(len(h.menu), MAKS_PER_GRUP if banyak else MAKS_SATU_GRUP)
        lepas_harga = next((c[1] for c in h.catatan if isinstance(c, tuple) and c[0] == "harga_lepas"), None)
        if "habis_lainnya" in h.catatan:
            catatan.append(f"That's all the {lbl}{harga_teks} we have." if en
                           else f"Itu sudah semua pilihan {lbl}{harga_teks} yang ada, Kak.")
            continue
        konflik = _konflik_pantangan(h.grup, p.hindari)
        if n == 0 and konflik:
            polos = Grup(bentuk=h.grup.bentuk, bahan=h.grup.bahan, kategori=h.grup.kategori, rasa=h.grup.rasa)
            nama_x = KONSEP[konflik].label_en if en and konflik in KONSEP else KONSEP[konflik].label if konflik in KONSEP else konflik
            catatan.append(f"I'm sorry, you mentioned you need to avoid {nama_x}, so I won't recommend {label_grup(polos, en)}. "
                           "Shall I find something else that's safe?" if en else
                           f"Mohon maaf, Kak, tadi Kakak bilang harus menghindari {nama_x}, jadi {label_grup(polos, en)} tidak aku "
                           "sarankan ya. Mau aku carikan pilihan lain yang aman?")
            continue
        if n == 0:
            if h.disaring_alergi:
                catatan.append(f"I'm sorry, none of our {lbl} is safe for your allergy." if en
                               else f"Mohon maaf, Kak, belum ada {lbl} yang aman untuk alergimu.")
            else:
                catatan.append(f"I'm sorry, we don't have {lbl} on the menu." if en
                               else f"Mohon maaf, Kak, belum ada {lbl} di menu Treehouse.")
            continue
        if lepas_harga is not None and p.harga_maks % 1000 == 999:
            p.harga_dilepas = True
            catatan.append(f"These are already the cheapest {lbl}." if en
                           else f"Ini sudah yang paling murah untuk {lbl}, Kak.")
        elif lepas_harga is not None:
            catatan.append(f"Sorry, no {lbl} fits{harga_teks}; the cheapest starts at {rupiah(lepas_harga)}." if en
                           else f"Mohon maaf, belum ada {lbl}{harga_teks}, yang termurah mulai {rupiah(lepas_harga)}.")
            p.harga_dilepas = True
        else:
            lebih = (f" (out of {h.total})" if en else f" (dari {h.total} yang cocok)") if n < h.total <= 40 else ""
            kepala_en = f"{n} {lbl}" if lbl.endswith("options") else f"{n} option{'s' if n > 1 else ''} for {lbl}"
            kepala.append((f"{kepala_en}{harga_teks}{lebih}." if en else f"{n} pilihan {lbl}{harga_teks}{lebih}."))
        for c in h.catatan:
            if isinstance(c, tuple) and c[0] == "suhu_lepas":
                catatan.append(f"None are served {LABEL_PREF[c[1]][1]}, so these are the closest." if en
                               else f"Yang {LABEL_PREF[c[1]][0]} belum ada, jadi ini yang paling mendekati ya.")
            elif isinstance(c, tuple) and c[0] == "pref_lepas":
                lb = ", ".join(LABEL_PREF[x][1 if en else 0] for x in c[1])
                catatan.append(f"None are {lb}, so these are the closest." if en
                               else f"Yang {lb} belum ada, jadi ini yang paling mendekati ya.")
        if h.disaring_alergi:
            catatan.append(f"I've hidden {h.disaring_alergi} item{'s' if h.disaring_alergi > 1 else ''} because of your allergy." if en
                           else f"{h.disaring_alergi} menu sudah aku sembunyikan karena alergimu.")
    if p.alergi and any(h.menu for h in hasil):
        catatan.append("Please still confirm allergies with our waiter." if en else "Tetap konfirmasi alergi ke waiter ya, Kak.")
    if any(KONSEP[k].kelompok == "alkohol" for h in hasil for k in h.grup.bentuk + ([h.grup.kategori] if h.grup.kategori else [])):
        catatan.append("Alcoholic drinks are for guests aged 21+." if en else "Menu beralkohol khusus untuk tamu 21+ ya.")
    if kepala and not banyak:
        kepala[0] = ("Here are " if en else "Ini ") + kepala[0]
    return kepala, catatan


PEMBUKA_SUASANA = {
    "haus": "Wah, lagi haus ya, Kak. Yang segar-segar ini pas banget:",
    "thirsty": "Thirsty? These refreshing ones are perfect:",
    "lapar": "Waduh, lagi lapar ya, Kak. Ini yang bikin kenyang:",
    "kelaparan": "Waduh, lagi lapar banget ya, Kak. Ini yang bikin kenyang:",
    "hungry": "Hungry? These will fill you up:",
    "ngantuk": "Ngantuk ya, Kak? Ngopi dulu biar melek lagi:",
    "begadang": "Habis begadang ya, Kak? Ngopi dulu biar segar lagi:",
    "capek": "Capek ya, Kak? Ngopi dulu biar semangat lagi:",
    "lelah": "Lagi lelah ya, Kak? Ngopi dulu biar semangat lagi:",
    "lemes": "Lagi lemes ya, Kak? Ngopi dulu biar semangat lagi:",
    "sleepy": "Sleepy? A coffee will help:",
    "tired": "Tired? A coffee will help:",
    "kedinginan": "Lagi kedinginan ya, Kak? Yang hangat-hangat ini pas:",
    "masuk_angin": "Wah, semoga cepat enakan ya, Kak. Yang hangat-hangat ini pas:",
    "flu": "Semoga cepat sembuh ya, Kak. Yang hangat-hangat ini pas:",
    "pilek": "Semoga cepat sembuh ya, Kak. Yang hangat-hangat ini pas:",
    "batuk": "Semoga cepat sembuh ya, Kak. Yang hangat-hangat ini pas:",
    "meriang": "Semoga cepat enakan ya, Kak. Yang hangat-hangat ini pas:",
    "gerah": "Lagi gerah ya, Kak? Yang dingin dan segar ini cocok:",
    "kepanasan": "Lagi kepanasan ya, Kak? Yang dingin dan segar ini cocok:",
    "galau": "Semangat ya, Kak. Yang manis-manis ini biar mood naik lagi:",
    "sedih": "Semangat ya, Kak. Yang manis-manis ini biar mood naik lagi:",
    "bete": "Semangat ya, Kak. Yang manis-manis ini biar mood naik lagi:",
    "stres": "Semangat ya, Kak. Yang manis-manis ini biar lebih rileks:",
    "stress": "Semangat ya, Kak. Yang manis-manis ini biar lebih rileks:",
    "badmood": "Semangat ya, Kak. Yang manis-manis ini biar mood naik lagi:",
    "sarapan": "Sarapan dulu ya, Kak. Ini yang pas buat pagi:",
    "breakfast": "Breakfast time! These are great to start the day:",
}


def pembuka(p, hasil, kondisi, waktu, kunci):
    """Kalimat yang menanggapi permintaan tamu dulu, sebelum daftar rekomendasi."""
    en = p.bahasa == "en"
    if not hasil or not all(h.menu for h in hasil):
        return ""
    if any("habis_lainnya" in h.catatan or any(isinstance(c, tuple) and c[0] == "harga_lepas" for c in h.catatan) for h in hasil):
        return ""
    if len(hasil) > 1:
        lbls = [_label_tampil(p, h.grup, en) for h in hasil]
        return f"Sure! Here are some {' and '.join(lbls)} picks:" if en else f"Siap, Kak! Aku carikan {' dan '.join(lbls)} ya:"
    h = hasil[0]
    g = h.grup
    lbl = _label_tampil(p, g, en)
    generik = g.kosong()   # tidak menyebut jenis menu, hanya sifat (pedas, segar, ...) atau harga
    harga = _teks_harga(p, en)
    n = min(len(h.menu), MAKS_SATU_GRUP)
    if p.lanjutan:
        if p.lainnya:
            return "Sure, here are some other options:" if en else "Siap, Kak, ini pilihan lainnya:"
        if p.murah and p.harga_maks:
            return "Sure, here are some cheaper ones:" if en else "Oke, Kak, ini yang lebih ramah di kantong:"
        if g.suhu:
            return (f"Okay, {LABEL_PREF[g.suhu][1]} ones:" if en
                    else f"Oke, yang {LABEL_PREF[g.suhu][0]} ya, Kak. Ini pilihannya:")
        return "Okay, here's the updated list:" if en else "Oke, Kak, aku sesuaikan ya. Ini pilihannya:"
    if p.suasana in PEMBUKA_SUASANA and (generik or g.kategori) and not g.bentuk:
        return PEMBUKA_SUASANA[p.suasana]
    if generik and (p.alergi or p.hindari_baru) and not (g.pref or g.suhu or harga or p.laris or p.murah):
        nama_h = [(x[5:] if x.startswith("rasa:") else (KONSEP[x].label_en if en else KONSEP[x].label) if x in KONSEP
                   else LABEL_PREF[x][1 if en else 0]) for x in (p.hindari_baru or [])]
        daftar = ", ".join([ALERGEN[a]["label"].lower() for a in p.alergi] + nama_h)
        return (f"Noted, I'll avoid {daftar} for you. Here are some safe picks:" if en
                else f"Noted, Kak, aku pastikan tanpa {daftar} ya. Ini rekomendasi yang aman buat Kakak:")
    if en:
        if p.laris and generik:
            return "Great question! Here are our guests' favorites:"
        return variasi_en(lbl, harga, kunci)
    if p.laris and generik:
        return "Wah, menu yang paling direkomendasikan ya, Kak. Aku ada rekomendasi favorit tamu nih:"
    if p.laris:
        return f"Wah, {lbl} yang paling favorit ya, Kak. Ini yang paling banyak disukai tamu:"
    if p.murah:
        return f"Siap, Kak, aku carikan {lbl} yang ramah di kantong ya:"
    if generik and g.pref:
        sifat = ", ".join(LABEL_PREF[x][0] for x in g.pref if x in LABEL_PREF)
        return f"Suka yang {sifat} ya, Kak? Ini yang paling mantap:"
    if generik and g.suhu:
        return f"Yang {LABEL_PREF[g.suhu][0]} ya, Kak? Ini yang paling pas:"
    if generik and harga:
        return f"Siap, Kak, ini pilihan{harga} yang paling pas:"
    if generik:
        return ""
    cuaca = suasana_frasa(kondisi, waktu)
    ada = f"Ada {h.total} pilihan {lbl}{harga}, ini {n} yang paling pas" if h.total > n else f"Ini {lbl}{harga} yang ada di Treehouse"
    return gaya.variasi([
        f"Siap, Kak! {ada}:",
        f"Boleh banget, Kak. Untuk {lbl}{harga}, ini yang paling pas buat {cuaca}:",
        f"Wah, {lbl}{harga}, pilihan yang enak, Kak! Ini rekomendasiku:",
    ], kunci)


def variasi_en(lbl, harga, kunci):
    return gaya.variasi([f"Sure! Here are some {lbl}{harga} picks:", f"Good choice! Here's what I recommend for {lbl}{harga}:"], kunci)


def jawab_info(p, indeks, alergi):
    """Jawab pertanyaan tentang menu tertentu dengan kalimat natural."""
    en = p.bahasa == "en"
    teks = []
    tanya = set(p.tanya)
    for mid in p.menu_disebut[:2]:
        m = indeks.menu[mid]
        harga = ("starting at " if en else "mulai ") + rupiah(m.harga) if m.ada_varian else rupiah(m.harga)
        sifat = []
        if "pedas" in m.tag:
            sifat.append("spicy" if en else "rasanya pedas")
        elif tanya & {"pedas", "pedasnya"}:
            sifat.append("not spicy" if en else "tidak pedas kok")
        if "manis" in m.tag and tanya & {"manis", "rasanya", "rasa"}:
            sifat.append("sweet" if en else "rasanya manis")
        if m.suhu == "fleksibel":
            sifat.append("available hot or iced" if en else "bisa dipesan hot atau ice")
        elif m.suhu == "hangat":
            sifat.append("served warm" if en else "disajikan hangat")
        elif m.suhu == "dingin":
            sifat.append("served cold" if en else "disajikan dingin")
        if en:
            kalimat = f"{m.nama} is {harga}" + (f", {', '.join(sifat)}." if sifat else ".")
        else:
            kalimat = f"{m.nama} ya, Kak? Harganya {harga}." + (f" Menu ini {', '.join(sifat)}." if sifat else "")
        if m.deskripsi and tanya & {"isi", "isinya", "apa", "itu", "bahan", "bahannya", "rasanya", "jelaskan", "ceritakan", "porsi", "porsinya"}:
            kalimat += " " + m.deskripsi[:160].rstrip(".") + "."
        if m.alergen:
            daftar = ", ".join(ALERGEN[a]["label"].lower() for a in sorted(m.alergen))
            kalimat += f" Note: it contains {daftar}." if en else f" Perlu diketahui, menu ini mengandung {daftar}."
        elif tanya & {"mengandung", "alergen", "aman", "bahan", "bahannya", "kandungan", "contain"}:
            kalimat += " No common allergens detected." if en else " Tidak terdeteksi alergen umum."
        if alergi & m.alergen:
            kalimat += " Careful, it contains your allergen." if en else " Hati-hati ya, ada alergenmu di menu ini."
        if not m.tersedia:
            kalimat += " Sorry, it's sold out right now." if en else " Mohon maaf, saat ini sedang habis."
        teks.append(kalimat)
    return " ".join(teks)


# ---------------------------------------------------------------------------
# 6. ORKESTRASI
# ---------------------------------------------------------------------------

def proses(pesan, *, kondisi, waktu, jam=0, alergi_ui=(), konteks=None, pemilih="", keranjang=(), parser_llm=None):
    """Proses satu pesan tamu. → dict siap dikirim ke frontend (menu berupa id)."""
    from . import cbf
    from .mesin import _kandidat

    mulai = time.perf_counter()
    indeks = indeks_terkini()
    if isinstance(konteks, dict) and konteks.get("menunggu") == "alergi":
        # bot baru saja bertanya "alerginya apa?": jawaban pendek "susu" / "bawang" berarti alergi, bukan pesanan
        kata = re.findall(r"[a-z']+", pesan.lower())
        if 0 < len(kata) <= 5 and not (set(kata) & (KATA_MINTA | NEGASI | TERIMA_KASIH | SAPAAN | PEMICU_PANTANG
                                                     | {"ga", "gak", "nggak", "enggak", "engga", "batal", "jadi"})):
            pesan = "alergi " + pesan
    p = pahami(pesan, indeks)
    p.alergi = list(dict.fromkeys(list(alergi_ui) + p.alergi))
    p = gabung_konteks(p, konteks or {})
    # pantangan dari obrolan sebelumnya ("aku alergi daging") tetap berlaku
    hindari_lama = [x for x in ((konteks or {}).get("hindari") or []) if isinstance(x, str) and (
        x in KONSEP or x in LABEL_PREF or (x.startswith("rasa:") and x[5:] in RASA_NAMA))][:10]
    p.hindari_baru = [x for x in p.hindari if x not in hindari_lama]
    p.hindari = list(dict.fromkeys(hindari_lama + p.hindari))
    for g in p.grup:
        for x in p.hindari:
            daftar = g.kecuali_pref if x in LABEL_PREF else g.kecuali_konsep
            if x not in daftar:
                daftar.append(x)
    asing_lama = [x for x in ((konteks or {}).get("alergi_asing") or []) if isinstance(x, str) and 0 < len(x) <= 40][:5]
    asing_baru = [x for x in p.alergi_asing if x not in asing_lama]
    alergi_asing = list(dict.fromkeys(asing_lama + p.alergi_asing))[:5]
    fokus = (konteks or {}).get("fokus")
    if p.mirip and isinstance(fokus, int) and fokus in indeks.menu and not p.menu_disebut:
        p.menu_disebut, p.maksud = [fokus], "spesifik"
    sumber = "asisten"

    # Cadangan opsional: kalimat yang sama sekali tidak dipahami diterjemahkan LLM ke konsep kita
    if p.maksud in ("tidak_dikenal", "kosong") and parser_llm:
        try:
            tambahan = parser_llm(pesan)
            if tambahan:
                g = Grup()
                for k in tambahan.get("konsep", []):
                    if k in KONSEP:
                        _tambah_konsep(g, k)
                for x in tambahan.get("preferensi", []):
                    if x in LABEL_PREF:
                        _tambah_pref(g, "suhu:" + x if x in ("dingin", "hangat") else x)
                for k in tambahan.get("kecuali", []):
                    if k in KONSEP:
                        g.kecuali_konsep.append(k)
                if not g.kosong() or g.pref or g.suhu:
                    p.grup, p.maksud, p.kata_asing = [g], "rekomendasi", []
                    if isinstance(tambahan.get("harga_maks"), int) and tambahan["harga_maks"] >= 5000:
                        p.harga_maks = tambahan["harga_maks"]
                    sumber = "asisten+llm"
        except Exception:
            pass

    en = p.bahasa == "en"
    hasil_teks, menu_ids, alasan, kecocokan, saran, aksi = "", [], {}, {}, [], {}
    konteks_baru = {"alergi": p.alergi, "bahasa": p.bahasa}
    if p.hindari:
        konteks_baru["hindari"] = p.hindari
    if alergi_asing:
        konteks_baru["alergi_asing"] = alergi_asing
    if p.umur or isinstance((konteks or {}).get("umur") if isinstance(konteks, dict) else None, int):
        konteks_baru["umur"] = p.umur or konteks.get("umur")

    _, kandidat = _kandidat(kondisi, waktu, jam, ())
    skor_pakar = {k.id: ((k.cf + 1) / 2, k.alasan_utama) for k in kandidat}
    persen = {k.id: k.kecocokan for k in kandidat}
    peta_k = {k.id: k for k in kandidat}

    # --- percakapan yang merujuk ke jawaban sebelumnya ---
    konteks = konteks if isinstance(konteks, dict) else {}
    tampil_tadi = [int(i) for i in konteks.get("tampil", []) if str(i).isdigit() and int(i) in indeks.menu][:12]
    fokus = konteks.get("fokus") if isinstance(konteks.get("fokus"), int) and konteks.get("fokus") in indeks.menu else None
    ada_jenis_baru = any(not g.kosong() for g in p.grup) or bool(p.menu_disebut and p.maksud in ("spesifik", "info"))
    target = None
    if p.urutan is not None and tampil_tadi:
        idx = p.urutan if p.urutan >= 0 else len(tampil_tadi) - 1
        target = tampil_tadi[min(idx, len(tampil_tadi) - 1)]
    elif p.menu_disebut and p.maksud in ("spesifik", "info"):
        target = p.menu_disebut[0]
    alur = ""
    if p.keranjang and (target or fokus or (len(tampil_tadi) == 1 and tampil_tadi)):
        alur = "keranjang"
    elif p.keranjang and not ada_jenis_baru:
        alur = "keranjang_bingung"
    elif p.superlatif and tampil_tadi and not ada_jenis_baru and p.urutan is None:
        alur = "pilih"
    elif p.urutan is not None and target and not ada_jenis_baru:
        alur = "urutan"
    elif p.kenapa and (fokus or tampil_tadi) and not ada_jenis_baru:
        alur = "kenapa"
    elif p.superlatif:
        # tidak ada daftar sebelumnya: superlatif jadi preferensi biasa
        p.laris = p.laris or p.superlatif in ("terbaik", "terfavorit")
        p.murah = p.murah or p.superlatif == "termurah"
        p.mahal = p.mahal or p.superlatif == "termahal"
        if p.maksud in ("kosong", "tidak_dikenal"):
            p.maksud, p.kata_asing = "rekomendasi", []
    if p.obrolan == "bingung" and p.maksud in ("kosong", "tidak_dikenal", "rekomendasi") and not ada_jenis_baru and not alur \
            and not (p.laris or p.murah or p.harga_maks):
        p.maksud, p.kata_asing = "bingung", []

    # --- umur & minuman beralkohol (khusus 21+) ---
    def ada_alkohol(grup_list):
        return any(KONSEP[k].kelompok == "alkohol" for g in grup_list for k in g.bentuk + ([g.kategori] if g.kategori else [])
                   if k in KONSEP)
    umur = p.umur or (konteks.get("umur") if isinstance(konteks.get("umur"), int) else 0)
    alkohol_tadi = ada_alkohol([Grup.dari_dict(x) for x in konteks.get("grup", []) if isinstance(x, dict)])
    minta_alkohol = ada_alkohol(p.grup) or (p.maksud == "umur" and alkohol_tadi)
    alkohol_ditolak = minta_alkohol and (p.anak or 0 < umur < 21)
    umur_lanjut = p.maksud == "umur" and alkohol_tadi and umur >= 21
    if alkohol_ditolak:
        p.maksud, p.kata_asing = "alkohol_ditolak", []
        p.grup = [Grup(bentuk=["mocktail", "jus"])]
    elif umur_lanjut:
        p.maksud, p.lanjutan = "rekomendasi", True
        p.grup = [Grup.dari_dict(x) for x in konteks.get("grup", []) if isinstance(x, dict)]

    def nama_harga(i):
        m = indeks.menu[i]
        return f"{m.nama} ({'mulai ' if m.ada_varian and not en else ''}{rupiah(m.harga)})"

    if alur:
        p.maksud = alur
        konteks_baru.update({"tampil": tampil_tadi, "grup": konteks.get("grup", []),
                             "harga_maks": konteks.get("harga_maks", 0), "harga_min": konteks.get("harga_min", 0)})
        alergi = set(p.alergi)
        if alur == "keranjang_bingung":
            hasil_teks = ("Which dish should I add, Kak? Tell me its name, or pick one from my recommendations first." if en
                          else "Menu yang mana, Kak? Sebut nama menunya, atau pilih dulu dari rekomendasiku ya, nanti aku masukin.")
            saran = ["Best sellers", "Coffee"] if en else ["Menu yang paling direkomendasikan", "Kopi buat santai"]
        elif alur == "pilih":
            calon = [i for i in tampil_tadi if indeks.menu[i].tersedia]
            n = len(calon)
            maks_suka = max((peta_k[i].suka for i in calon if i in peta_k), default=0)
            maks_cf = max((peta_k[i].cf for i in calon if i in peta_k), default=0)
            skor_cbf = {}
            suka, tidak = cbf.riwayat_pelanggan(pemilih, keranjang)
            if len(suka) >= 2:
                model = cbf.model_terkini()
                if len(model):
                    skor_cbf = model.skor_profil(suka, tidak)

            def nilai(i):
                k = peta_k.get(i)
                cf = (k.cf + 1) / 2 if k else 0.5
                suka_n = (k.suka / maks_suka) if k and maks_suka else 0
                return 0.45 * cf + 0.30 * suka_n + 0.15 * skor_cbf.get(i, 0) + (0.10 if indeks.menu[i].best_seller else 0)

            if p.superlatif == "termurah":
                urut = sorted(calon, key=lambda i: (indeks.menu[i].harga, -nilai(i)))
            elif p.superlatif == "termahal":
                urut = sorted(calon, key=lambda i: (-indeks.menu[i].harga, -nilai(i)))
            elif p.superlatif == "terfavorit":
                urut = sorted(calon, key=lambda i: (-(peta_k[i].suka if i in peta_k else 0), -nilai(i)))
            else:
                urut = sorted(calon, key=lambda i: -nilai(i))
            terbaik = urut[0]
            k = peta_k.get(terbaik)
            m = indeks.menu[terbaik]
            dari = (f"Of those {n}" if en else f"Dari {n} tadi") if n > 1 else ("That one" if en else "Yang tadi")
            if p.superlatif == "terfavorit":
                jml = k.suka if k else 0
                hrg = rupiah(m.harga)
                hasil_teks = (f"{dari}, the guests' favorite is {m.nama} ({hrg}" + (f", {jml} likes)." if jml else ").") if en
                              else f"{dari}, yang paling disukai tamu {m.nama} ({hrg}" + (f", {jml} like)." if jml else ")."))
            elif p.superlatif == "termurah":
                hasil_teks = f"{dari}, the cheapest is {nama_harga(terbaik)}." if en else f"{dari}, yang paling murah {nama_harga(terbaik)}."
            elif p.superlatif == "termahal":
                hasil_teks = f"{dari}, the priciest is {nama_harga(terbaik)}." if en else f"{dari}, yang paling mahal {nama_harga(terbaik)}."
            else:
                bagian = []
                if k and k.kecocokan >= 40:
                    cuaca = kondisi_label(kondisi, waktu, en)
                    if en:
                        bagian.append(f"{'best' if k.cf >= maks_cf else 'a good'} match for {cuaca} ({k.kecocokan}%)")
                    else:
                        bagian.append(f"{'paling ' if k.cf >= maks_cf and n > 1 else ''}cocok untuk {cuaca} ({k.kecocokan}% cocok)")
                if k and k.suka:
                    bagian.append(f"liked by {k.suka} guests" if en else
                                  f"{'paling banyak ' if k.suka >= maks_suka and n > 1 else ''}disukai tamu ({k.suka} like)")
                if m.best_seller:
                    bagian.append("best seller")
                if skor_cbf.get(terbaik, 0) >= 0.6:
                    bagian.append("close to dishes you liked" if en else "mirip menu yang kamu suka")
                if not bagian:
                    bagian.append("the best overall score from our expert system" if en else "skor tertinggi dari sistem pakar kami")
                if en:
                    hasil_teks = f"{dari}, I'd pick {nama_harga(terbaik)}: {', '.join(bagian)}."
                else:
                    dari_kecil = dari[0].lower() + dari[1:]
                    hasil_teks = gaya.variasi([
                        f"Hmm, kalau {dari_kecil}, aku paling rekomendasikan {nama_harga(terbaik)}: {', '.join(bagian)}.",
                        f"Kalau aku pribadi, {dari_kecil} paling rekomendasikan {nama_harga(terbaik)}: {', '.join(bagian)}.",
                        f"{dari}, jagoanku {nama_harga(terbaik)}, Kak. Aku rekomendasikan karena {', '.join(bagian)}.",
                    ], pesan)
                if len(urut) > 1:
                    hasil_teks += (f" Runner-up: {indeks.menu[urut[1]].nama}." if en
                                   else f" Pilihan kedua: {indeks.menu[urut[1]].nama}.")
            menu_ids = urut[:2]
            konteks_baru["fokus"] = terbaik
            saran = (["Add it to my cart", "Why?", "Show me others"] if en
                     else ["Masukin ke keranjang", "Kenapa?", "Yang kedua gimana?"])
        elif alur == "urutan":
            menu_ids = [target]
            p.menu_disebut = [target]
            hasil_teks = jawab_info(p, indeks, alergi)
            konteks_baru["fokus"] = target
            saran = ["Add it to my cart", "Why?", "Something similar"] if en else ["Masukin ke keranjang", "Kenapa?", "Yang mirip"]
        elif alur == "kenapa":
            tid = fokus or tampil_tadi[0]
            m, k = indeks.menu[tid], peta_k.get(tid)
            if k and k.bukti:
                from .mesin import langkah_cf

                langkah = langkah_cf(k.bukti)
                rinci = "; ".join(f"{b['teks'].rstrip('.').lower()} ({b['cf']:+.2f})".replace(".", ",") for b in langkah[:4])
                if en:
                    hasil_teks = f"{m.nama} fits because of these expert-system rules: {rinci}. Combined with the MYCIN formula that is a {k.kecocokan}% match."
                else:
                    hasil_teks = (f"Tentu, Kak. {m.nama} aku sarankan karena aturan sistem pakar ini menyala: {rinci}. "
                                  f"Digabung dengan rumus MYCIN jadi {k.kecocokan}% cocok.")
                if k.suka:
                    hasil_teks += f" It's also liked by {k.suka} guests." if en else f" Menu ini juga disukai {k.suka} tamu."
            else:
                hasil_teks = (f"{m.nama} matches what you asked for." if en
                              else f"{m.nama} paling sesuai dengan permintaanmu tadi.")
            menu_ids = [tid]
            konteks_baru["fokus"] = tid
            saran = ["Add it to my cart", "Something similar"] if en else ["Masukin ke keranjang", "Yang mirip"]
        elif alur == "keranjang":
            tid = target or fokus or tampil_tadi[0]
            m = indeks.menu[tid]
            konteks_baru["fokus"] = tid
            menu_ids = [tid]
            if not m.tersedia:
                hasil_teks = f"Sorry, {m.nama} is sold out." if en else f"Mohon maaf, Kak, {m.nama} sedang habis."
            elif alergi & m.alergen or _melanggar(Grup(kecuali_konsep=[x for x in p.hindari if x not in LABEL_PREF],
                                                       kecuali_pref=[x for x in p.hindari if x in LABEL_PREF]), m):
                hasil_teks = (f"I didn't add {m.nama} because it contains something you need to avoid." if en
                              else f"Mohon maaf, Kak, {m.nama} tidak aku masukin karena mengandung alergen atau pantanganmu.")
            elif m.ada_varian:
                aksi = {"buka": tid}
                hasil_teks = (f"{m.nama} comes in a few sizes, please pick one first." if en
                              else f"{m.nama} ada pilihan ukurannya, Kak. Pilih dulu ya lewat tombol \"Pilih ukuran\".")
            else:
                aksi = {"tambah": tid}
                hasil_teks = (f"Done, {m.nama} is in your cart. When you're ready, show the cart to our waiter to order." if en
                              else f"Siap, Kak, {m.nama} sudah masuk keranjang. Kalau sudah siap pesan, tunjukkan keranjangnya ke waiter ya.")
            saran = ["And a drink?", "Something sweet"] if en else ["Sekalian minumnya", "Dessert manis"]
        for i in menu_ids:
            alasan.setdefault(i, "")
    elif p.maksud == "obrolan":
        if p.obrolan == "identitas":
            hasil_teks = ("I'm Treehouse's menu assistant, an AI built by our own team. I pick dishes based on what you ask, "
                          "the weather, the time, your taste and your allergies." if en else
                          "Aku asisten menu Treehouse, AI buatan tim Treehouse sendiri. Aku memilihkan menu dari permintaanmu, "
                          "cuaca, jam, seleramu, dan alergimu.")
        elif p.obrolan == "kemampuan":
            hasil_teks = ("Try: \"iced coffee without milk\", \"spicy noodles under 60k\", \"which one is the best?\", "
                          "\"the second one\", \"why?\", or \"add it to my cart\"." if en else
                          "Coba bilang: \"kopi dingin tanpa susu\", \"mie pedas di bawah 60rb\", \"dari tadi mana yang paling enak?\", "
                          "\"yang kedua\", \"kenapa?\", atau \"masukin ke keranjang\".")
        elif p.obrolan == "tertawa":
            hasil_teks = "Haha! Want me to find something to eat or drink?" if en else "Hehe. Mau aku carikan makanan atau minuman apa?"
        else:
            hasil_teks = "Thanks! Anything else I can find for you?" if en else "Makasih! Ada lagi yang mau dicari?"
        saran = ["Coffee", "I'm hungry", "Something sweet"] if en else ["Kopi buat santai", "Lagi lapar banget", "Dessert manis"]
    elif p.maksud == "sapaan":
        hasil_teks = gaya.balas_salam(p.salam or "halo", waktu, en) + " " + gaya.sambutan(en, pesan)
        saran = ["Coffee", "Something fresh", "I'm hungry"] if en else ["Kopi buat santai", "Yang segar dong", "Lagi lapar banget", "Dessert manis"]
    elif p.maksud == "terima_kasih":
        hasil_teks = ("You're welcome! Enjoy your time at Treehouse, and just call me if you need anything." if en
                      else gaya.variasi([
                          "Sama-sama, Kak! Selamat menikmati di Treehouse. Kalau butuh apa-apa, panggil aku lagi ya.",
                          "Sama-sama, Kak, senang bisa bantu! Selamat menikmati ya.",
                      ], pesan))
        saran = ["Something sweet", "Cheaper ones"] if en else ["Dessert manis", "Sekalian minumnya"]
    elif p.maksud == "luar_topik":
        hasil_teks = gaya.teks_topik_luar(p.topik_luar or ("hal tersebut", "that"), en)
        saran = ["Coffee", "Best sellers"] if en else ["Menu yang paling direkomendasikan", "Kopi", "Dessert manis"]
    elif p.maksud == "ulasan":
        hasil_teks = gaya.teks_ulasan(en)
        saran = ["Recommend something", "Coffee"] if en else ["Menu yang paling direkomendasikan", "Kopi buat santai"]
    elif p.maksud == "umur":
        hasil_teks = gaya.teks_umur(umur, en) + (" Is there anything I can find for you?" if en
                                               else " Ada menu yang mau aku carikan?")
        saran = ["Mocktail", "Juice", "Coffee"] if en else ["Mocktail segar", "Jus buah", "Kopi buat santai"]
    elif p.maksud == "alergi_tanya":
        konteks_baru["menunggu"] = "alergi"
        hasil_teks = ("Sure. What are you allergic to? For example milk, egg, nuts, seafood or gluten, and I'll hide dishes "
                      "that contain it." if en else
                      "Boleh, Kak. Alerginya apa ya? Misalnya susu, telur, kacang, seafood, atau gluten, nanti menu yang "
                      "mengandung itu aku sembunyikan.")
        saran = ["Milk allergy", "Nut allergy", "Seafood allergy"] if en else ["Alergi susu", "Alergi kacang", "Alergi seafood"]
    elif p.maksud == "alergi_asing":
        dicatat = [ALERGEN[a]["label"].lower() for a in p.alergi if a in ALERGEN] + [
            LABEL_PREF.get(x, KONSEP[x].label if x in KONSEP else x) for x in p.hindari_baru]
        hasil_teks = gaya.teks_alergi_asing(asing_baru or p.alergi_asing, dicatat, en)
        saran = ["Recommend something", "Coffee"] if en else ["Menu yang paling direkomendasikan", "Kopi buat santai"]
    elif p.maksud == "tidak_paham":
        hasil_teks = gaya.teks_tidak_paham(en=en, ngawur_=True)
        saran = ["Best sellers", "Coffee", "I'm hungry"] if en else ["Menu yang paling direkomendasikan", "Kopi buat santai",
                                                                     "Lagi lapar banget"]
    elif p.maksud == "tidak_dikenal":
        asing = p.kata_asing[0] if p.kata_asing else ""
        hasil_teks = (gaya.teks_menu_tidak_ada(asing, en) if asing and p.tanya_ada else gaya.teks_tidak_paham(asing, en))
        saran = ["Best sellers", "Coffee", "I'm hungry"] if en else ["Menu yang paling direkomendasikan", "Kopi buat santai",
                                                                     "Lagi lapar banget"]
    elif p.maksud == "pemesanan":
        hasil_teks = gaya.teks_pemesanan(p.pemesanan, en)
        saran = ["Recommend something", "Best sellers"] if en else ["Menu yang paling direkomendasikan", "Sekalian minumnya"]
    elif p.maksud == "pajak":
        hasil_teks = gaya.teks_pajak(en)
        saran = ["Something cheap", "Best sellers"] if en else ["Yang murah", "Menu yang paling direkomendasikan"]
    elif p.maksud == "keluhan":
        hasil_teks = gaya.maaf_keluhan(en)
        saran = ["Iced coffee", "Spicy food", "Under 50k"] if en else ["Kopi dingin", "Makanan pedas", "Di bawah 50rb"]
    elif p.maksud == "kasar":
        hasil_teks = gaya.maaf_kasar(en) + (" Is there anything on the menu I can find for you?" if en
                                             else " Ada menu yang bisa aku carikan? Misalnya kopi, makanan berat, atau dessert.")
        saran = ["Coffee", "I'm hungry", "Something sweet"] if en else ["Kopi buat santai", "Lagi lapar banget", "Dessert manis"]
    elif p.maksud in ("info", "spesifik"):
        alergi = set(p.alergi)
        if p.maksud == "info":
            hasil_teks = jawab_info(p, indeks, alergi)
            menu_ids = [i for i in p.menu_disebut[:2] if indeks.menu[i].tersedia]
        else:
            utama = [i for i in p.menu_disebut[:2] if indeks.menu[i].tersedia]
            menu_ids = list(utama)
            model = cbf.model_terkini()
            boleh = cbf.menu_boleh(p.alergi)
            pantang_mirip = Grup(kecuali_konsep=[x for x in p.hindari if x not in LABEL_PREF],
                                 kecuali_pref=[x for x in p.hindari if x in LABEL_PREF])
            boleh = {i for i in boleh if i in indeks.menu and not _melanggar(pantang_mirip, indeks.menu[i])}
            if utama and len(model):
                for mid, _s in model.mirip(utama[0], jumlah=6, boleh=boleh):
                    if mid not in menu_ids and len(menu_ids) < 3:
                        menu_ids.append(mid)
            pantang = Grup(kecuali_konsep=[x for x in p.hindari if x not in LABEL_PREF],
                           kecuali_pref=[x for x in p.hindari if x in LABEL_PREF])
            bahaya = [indeks.menu[i].nama for i in utama if alergi & indeks.menu[i].alergen or _melanggar(pantang, indeks.menu[i])]
            nama = indeks.menu[utama[0]].nama if utama else indeks.menu[p.menu_disebut[0]].nama
            if not utama:
                hasil_teks = (f"Sorry, {nama} is sold out right now. Here are similar options:" if en
                              else f"Mohon maaf, Kak, {nama} lagi habis. Tapi ini ada yang mirip:")
            else:
                hasil_teks = (f"Great choice! Here's {nama}, plus similar options you might like." if en
                              else gaya.variasi([f"Pilihan yang mantap, Kak! Ini {nama}, plus beberapa menu mirip yang mungkin kamu suka.",
                                                 f"Siap, Kak! Ini {nama}. Aku tambahin juga menu yang mirip, siapa tahu cocok."], pesan))
            if bahaya:
                hasil_teks += (f" Careful: {', '.join(bahaya)} contains your allergen." if en
                               else f" Hati-hati, {', '.join(bahaya)} mengandung alergenmu.")
        for i in menu_ids:
            alasan[i] = ""
        utama_id = p.menu_disebut[0]
        bentuk = [k for k in DAFTAR_KONSEP if k.kelompok == "bentuk" and k.kunci in indeks.menu[utama_id].konsep]
        konteks_baru.update({
            "fokus": utama_id, "tampil": menu_ids,
            "grup": [{"bentuk": [bentuk[0].kunci]}] if bentuk else [{"kategori": indeks.menu[utama_id].kategori}]
            if indeks.menu[utama_id].kategori in KONSEP else [],
        })
        saran = ["Something similar", "Cheaper ones"] if en else ["Yang mirip", "Yang lebih murah"]
    else:
        # rekomendasi (termasuk tidak dikenal → tetap beri pilihan terbaik)
        skor_cbf = {}
        suka, tidak = cbf.riwayat_pelanggan(pemilih, keranjang)
        if len(suka) >= 2:
            model = cbf.model_terkini()
            if len(model):
                skor_cbf = model.skor_profil(suka, tidak)
        teks_cari = " ".join(
            [KONSEP[k].label_en for g in p.grup for k in g.bentuk + g.bahan if k in KONSEP]
            + [r[5:] for g in p.grup for r in g.rasa] + [pesan]
        )
        kemiripan = indeks.kemiripan(teks_cari)
        tampil_lama = set(int(i) for i in (konteks or {}).get("sudah", (konteks or {}).get("tampil", [])) if str(i).isdigit())
        harga_tadi = [indeks.menu[i].harga for i in tampil_lama if i in indeks.menu]
        hasil = susun(p, indeks, skor_pakar, skor_cbf, kemiripan, tampil_lama, harga_tadi,
                      {k.id: k.suka for k in kandidat if k.suka})
        banyak = len(hasil) > 1
        for h in hasil:
            for _s, m, a in h.menu[: (MAKS_PER_GRUP if banyak else MAKS_SATU_GRUP)]:
                menu_ids.append(m.id)
                alasan[m.id] = a
        awal = ""
        if p.maksud == "alkohol_ditolak":
            hasil_teks = gaya.teks_alkohol_ditolak(0 if p.anak else umur, p.anak, en)
        elif p.maksud == "bingung":
            hasil_teks = (f"No worries! Here are my picks for now ({kondisi_label(kondisi, waktu, en)}):" if en
                          else f"Gak apa-apa, Kak, aku bantu pilihin ya. Buat {suasana_frasa(kondisi, waktu)}, ini yang paling pas:")
        elif p.maksud == "kosong" or not any(h.grup.ada_isi() for h in hasil) \
                and not (p.harga_maks or p.murah or p.laris or p.alergi):
            hasil_teks = (f"Sure! Here are my top picks for now ({kondisi_label(kondisi, waktu, en)}):" if en
                          else gaya.variasi([f"Boleh, Kak! Ini rekomendasiku untuk {suasana_frasa(kondisi, waktu)}:",
                                             f"Siap, Kak! Buat {suasana_frasa(kondisi, waktu)}, ini yang paling pas:"],
                                            pesan))
        else:
            buka = ""
            if umur_lanjut:
                awal = gaya.teks_umur(umur, en) + " "
            if p.asing_dekat and not p.lanjutan:
                awal = (f"Sorry, we don't have \"{p.asing_dekat[0]}\", but here are similar options. " if en
                        else f"Mohon maaf, Kak, \"{p.asing_dekat[0]}\" belum ada di menu Treehouse, tapi ini yang mendekati. ")
            elif p.kata_asing and not p.lanjutan and all(h.grup.kosong() for h in hasil):
                awal = (f"Sorry, I couldn't find \"{p.kata_asing[0]}\" on our menu. " if en
                        else f"Mohon maaf, aku belum nemu \"{p.kata_asing[0]}\" di menu. ")
            else:
                buka = pembuka(p, hasil, kondisi, waktu, pesan)
            kepala, catatan = _kalimat_hasil(p, hasil)
            if buka and catatan:
                buka = buka.rstrip(":") + "."
            if buka and len(hasil) == 1:
                hasil_teks = " ".join([buka] + catatan)
            elif buka:
                hasil_teks = " ".join([buka] + kepala + catatan)
            else:
                hasil_teks = awal + " ".join(kepala + catatan)
            if umur_lanjut:
                lbl = " dan ".join(_label_tampil(p, h.grup, en) for h in hasil if h.menu)
                hasil_teks = " ".join([gaya.teks_umur(umur, en), (f"Here are the {lbl} options from before." if en
                                       else f"Ini pilihan {lbl} yang tadi ya.")] + catatan)
        saran = saran_lanjutan(p, hasil)
        konteks_baru.update({
            "grup": [h.grup.ke_dict() for h in hasil], "harga_maks": max(p.harga_maks, 0), "harga_min": p.harga_min,
            "murah": p.murah, "tampil": menu_ids,
            "sudah": list(tampil_lama | set(menu_ids))[:40] if p.lainnya else menu_ids,
        })
        if p.koreksi:
            konteks_baru["koreksi"] = p.koreksi

    umum = p.maksud in ("kosong", "bingung") or (
        p.maksud == "rekomendasi" and all(g.kosong() for g in p.grup) and not p.lanjutan
    )
    for i in menu_ids:
        kecocokan[i] = persen.get(i) if umum and (persen.get(i) or 0) >= 40 else None

    # --- gaya pelayan: balas salam dulu, minta maaf bila tamu kesal, susulan info non-menu, lalu penutup ---
    bagian = []
    if p.salam and p.maksud != "sapaan":
        bagian.append(gaya.balas_salam(p.salam, waktu, en))
    if p.kasar and p.maksud != "kasar":
        bagian.append(gaya.maaf_kasar(en))
    bagian.append(hasil_teks)
    susulan = []
    if p.maksud not in ("luar_topik", "pemesanan", "pajak", "kasar", "keluhan"):
        if p.topik_luar:
            susulan.append(gaya.teks_topik_luar(p.topik_luar, en, susulan=True))
        if p.pemesanan:
            susulan.append(gaya.teks_pemesanan(p.pemesanan, en, susulan=True))
        elif p.pajak:
            susulan.append(gaya.teks_pajak(en))
    if menu_ids and alergi_asing and p.maksud != "alergi_asing":
        susulan.append(gaya.pengingat_alergi_asing(alergi_asing, en))
    if not menu_ids:  # tidak ada kartu menu: susulan langsung di balasan
        bagian += susulan
        susulan = []
    teks_penutup = ""
    if menu_ids and p.maksud in ("rekomendasi", "bingung", "kosong", "spesifik", "alkohol_ditolak") and not aksi:
        teks_penutup = gaya.penutup(pesan, en)
    teks_penutup = " ".join(susulan + ([teks_penutup] if teks_penutup and not susulan else []))
    return {
        "balasan": " ".join(x for x in bagian if x),
        "penutup": teks_penutup,
        "menu_ids": menu_ids,
        "alasan": alasan,
        "kecocokan": kecocokan,
        "pemahaman": chip_pemahaman(p) if p.maksud == "rekomendasi" else [],
        "saran": saran,
        "konteks": konteks_baru,
        "aksi": aksi,
        "maksud": p.maksud,
        "sumber": sumber,
        "waktu_ms": round((time.perf_counter() - mulai) * 1000, 1),
        "_pemahaman": p,
    }


def suasana_frasa(kondisi, waktu):
    """'malam yang hujan begini', 'siang yang panas begini', 'sore ini'."""
    adj = {"hujan": "hujan", "panas": "panas", "cerah": "cerah", "berawan": "berawan"}.get(kondisi or "")
    wkt = waktu if waktu in ("pagi", "siang", "sore", "malam") else "hari"
    return f"{wkt} yang {adj} begini" if adj else f"{wkt} ini"


def kondisi_label(kondisi, waktu, en=False):
    from .cuaca import LABEL_CUACA

    if en:
        cuaca = {"hujan": "rainy", "panas": "hot", "cerah": "sunny", "berawan": "cloudy"}.get(kondisi, "")
        wkt = {"pagi": "morning", "siang": "afternoon", "sore": "evening", "malam": "night"}.get(waktu, "")
        return ", ".join(x for x in (cuaca, wkt) if x)
    return ", ".join(x for x in (LABEL_CUACA.get(kondisi, "").lower(), LABEL_WAKTU.get(waktu, "").lower()) if x)


# ---------------------------------------------------------------------------
# 7. CADANGAN LLM (opsional): hanya menerjemahkan kalimat ke konsep, tidak memilih menu
# ---------------------------------------------------------------------------

def prompt_parser():
    konsep = ", ".join(sorted(k for k in KONSEP if KONSEP[k].kelompok != "alkohol"))
    pref = ", ".join(sorted(LABEL_PREF))
    return (
        "Kamu adalah pengurai permintaan menu kafe. Ubah pesan tamu menjadi JSON saja, tanpa teks lain:\n"
        '{"konsep": [...], "preferensi": [...], "kecuali": [...], "harga_maks": angka atau null}\n'
        f"Nilai konsep HANYA dari: {konsep}.\nNilai preferensi HANYA dari: {pref}.\n"
        "kecuali = konsep yang tidak diinginkan tamu. Jangan menyebut nama menu. Kalau tidak ada yang cocok, kembalikan list kosong."
    )


def baca_hasil_parser(teks):
    """Ambil JSON dari balasan LLM dan buang semua nilai yang tidak ada di kosakata kita."""
    import json

    m = re.search(r"\{.*\}", teks or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    harga = d.get("harga_maks")
    return {
        "konsep": [k for k in d.get("konsep") or [] if k in KONSEP and KONSEP[k].kelompok != "alkohol"][:4],
        "preferensi": [x for x in d.get("preferensi") or [] if x in LABEL_PREF][:4],
        "kecuali": [k for k in d.get("kecuali") or [] if k in KONSEP][:4],
        "harga_maks": int(harga) if isinstance(harga, (int, float)) and 5000 <= harga <= 5_000_000 else None,
    }
