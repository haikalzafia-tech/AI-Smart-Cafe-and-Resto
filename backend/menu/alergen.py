"""Data alergen menu (materi Pertemuan 10: keamanan alergi).

Alergen diisi otomatis dari nama, deskripsi, dan tag menu dengan kata kunci, lalu bisa dikoreksi admin.
PENTING: hasil deteksi otomatis bukan pengganti resep resmi. Web selalu menampilkan pengingat
agar tamu tetap mengonfirmasi ke pelayan.
"""

import re

ALERGEN = {
    "susu": {
        "label": "Susu",
        "kata": ["milk", "susu", "cheese", "keju", "butter", "mentega", "cream", "krim", "latte", "cappuccino",
                 "mozzarella", "parmesan", "yogurt", "yoghurt", "gelato", "ice cream", "es krim", "creamy",
                 "mascarpone", "tiramisu", "carbonara", "alfredo", "cheesecake", "macchiato", "frappe", "milkshake"],
    },
    "telur": {
        "label": "Telur",
        "kata": ["egg", "telur", "mayo", "mayonnaise", "omelette", "omelet", "carbonara", "benedict", "custard",
                 "sunny side", "tiramisu", "aioli"],
    },
    "kacang": {
        "label": "Kacang",
        "kata": ["peanut", "kacang", "almond", "hazelnut", "walnut", "cashew", "mete", "pistachio", "satay",
                 "sate", "pecel", "gado", "nutella", "praline", "pesto"],
    },
    "seafood": {
        "label": "Seafood",
        "kata": ["seafood", "udang", "shrimp", "prawn", "cumi", "squid", "calamari", "scallop", "kerang", "clam",
                 "mussel", "crab", "kepiting", "lobster", "ikan", "fish", "salmon", "tuna", "dory", "kakap", "teri",
                 "anchovy", "anchovies", "oyster", "tiram", "sotong", "otak"],
    },
    "gluten": {
        "label": "Gluten",
        "kata": ["bread", "roti", "toast", "pasta", "spaghetti", "fettuccine", "penne", "mie", "noodle", "ramen",
                 "udon", "pizza", "burger", "sandwich", "croissant", "cake", "waffle", "pancake", "crispy",
                 "tepung", "flour", "dumpling", "pisang goreng", "cookies", "brownie", "lasagna", "bun", "crouton"],
    },
}


def deteksi_alergen(nama="", deskripsi="", tag=None):
    teks = " " + " ".join([str(nama or ""), str(deskripsi or ""), " ".join(tag or [])]).lower() + " "
    teks = re.sub(r"[^a-z]+", " ", teks)
    hasil = []
    for kode, data in ALERGEN.items():
        if any(f" {k} " in teks or f" {k}s " in teks for k in data["kata"]):
            hasil.append(kode)
    return hasil


def baca_alergi(teks):
    """'susu,kacang' (dari query string) → ['susu', 'kacang'] (hanya kode yang dikenal)."""
    return [a for a in dict.fromkeys(str(teks or "").lower().replace(" ", "").split(",")) if a in ALERGEN][:5]
