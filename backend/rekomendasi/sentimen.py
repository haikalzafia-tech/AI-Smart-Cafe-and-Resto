"""Analisis sentimen ulasan.

- Utama: model machine learning hasil latihan (sentimen_ml.py: Sastrawi + TF-IDF + Naive Bayes/LogReg).
- Cadangan & pembanding: kamus kata (Bahasa Indonesia + Inggris) + rating bintang, dipakai kalau
  model belum dilatih atau komentarnya kosong.
- Topik ulasan (pelayanan, harga, rasa, dst.) dideteksi dengan kata kunci.
"""

import re

POSITIF = {
    "enak", "lezat", "mantap", "mantul", "sedap", "nikmat", "bagus", "suka", "ramah", "cepat", "nyaman", "bersih",
    "rekomen", "recommended", "keren", "puas", "terbaik", "segar", "seger", "cantik", "indah", "worth", "top",
    "oke", "ok", "best", "love", "nice", "good", "great", "amazing", "delicious", "tasty", "murah", "asik", "asyik",
    "sejuk", "adem", "memuaskan", "pas", "juara", "favorit", "betah", "sopan", "friendly", "lengkap", "luas",
    "estetik", "aesthetic", "instagramable", "romantis", "menarik", "wangi", "lembut", "renyah", "crispy", "fresh",
}
NEGATIF = {
    "lama", "lambat", "mahal", "kotor", "asin", "hambar", "jutek", "kecewa", "buruk", "jelek", "basi", "berisik",
    "mengecewakan", "parah", "bad", "slow", "worst", "rude", "overpriced", "alot", "keras", "gosong", "amis",
    "pahit", "bau", "sempit", "pengap", "kasar", "cuek", "lelet", "nyamuk", "salah", "kurang", "terlalu", "zonk",
    "kemahalan", "lalat", "rusak", "telat", "antri", "antre", "ribet",
}
PENYANGKAL = {"tidak", "gak", "ga", "nggak", "enggak", "tak", "kurang", "bukan", "belum", "not", "no", "never"}


def analisis_kamus(komentar: str, rating: int) -> str:
    kata = re.findall(r"[a-zA-Z]+", (komentar or "").lower())
    skor = 0.0
    for i, k in enumerate(kata):
        tanda = 1 if k in POSITIF else -1 if k in NEGATIF and k != "kurang" else 0
        if not tanda:
            continue
        sebelum = kata[max(0, i - 2):i]
        if any(s in PENYANGKAL for s in sebelum):
            tanda = -tanda  # "tidak enak" → negatif, "nggak lama" → positif
        skor += tanda
    if "kurang" in kata and not any(k in POSITIF for k in kata[kata.index("kurang") + 1:kata.index("kurang") + 3]):
        skor -= 1  # "kurang" berdiri sendiri, misal "porsinya kurang"
    skor += (int(rating) - 3) * 1.5
    if skor > 0.5:
        return "positif"
    if skor < -0.5:
        return "negatif"
    return "netral"


# ---------- Topik ulasan (kata kunci) ----------

TOPIK = {
    "pelayanan": {"layan", "pelayan", "pelayanan", "pelayanannya", "staf", "staff", "waiter", "waitress", "ramah",
                  "jutek", "cuek", "sopan", "kasar", "service", "kasir", "senyum"},
    "waktu tunggu": {"lama", "lambat", "tunggu", "nunggu", "menunggu", "antri", "antre", "telat", "lelet", "cepat"},
    "harga": {"mahal", "murah", "harga", "harganya", "worth", "kemahalan", "overpriced", "terjangkau", "pricey"},
    "rasa": {"rasa", "rasanya", "enak", "lezat", "hambar", "asin", "manis", "pedas", "basi", "gosong", "matang",
             "mentah", "gurih", "nikmat", "makanan", "makanannya", "minuman", "minumannya", "porsi", "porsinya"},
    "kebersihan": {"kotor", "bersih", "lalat", "bau", "nyamuk", "jorok", "toilet", "wc", "sampah", "higienis"},
    "suasana": {"tempat", "tempatnya", "view", "pemandangan", "nyaman", "berisik", "parkir", "sempit", "adem",
                "sejuk", "suasana", "suasananya", "musik", "estetik", "romantis", "sunset", "laut"},
}


def deteksi_topik(komentar):
    kata = set(re.findall(r"[a-z]+", (komentar or "").lower()))
    return [t for t, kunci in TOPIK.items() if kata & kunci]


# Rating bintang sebagai bukti tambahan: probabilitas teks dikali bobot ini lalu dinormalkan
BOBOT_RATING = {
    1: {"negatif": 3.0, "netral": 1.0, "positif": 0.3},
    2: {"negatif": 2.0, "netral": 1.0, "positif": 0.5},
    3: {"negatif": 1.0, "netral": 1.5, "positif": 1.0},
    4: {"negatif": 0.5, "netral": 1.0, "positif": 2.0},
    5: {"negatif": 0.3, "netral": 1.0, "positif": 3.0},
}


def gabung_rating(prob_teks, rating):
    bobot = BOBOT_RATING.get(int(rating), BOBOT_RATING[3])
    mentah = {k: p * bobot[k] for k, p in prob_teks.items()}
    total = sum(mentah.values()) or 1
    return {k: round(v / total, 4) for k, v in mentah.items()}


def analisis_lengkap(komentar, rating):
    """→ {'label', 'metode': 'ml'|'kamus'|'rating', 'keyakinan', 'probabilitas', 'prob_teks', 'topik'}.

    Model ML membaca teks, lalu rating bintang menggeser probabilitasnya (BOBOT_RATING).
    """
    rating = min(max(int(rating), 1), 5)
    topik = deteksi_topik(komentar)
    jumlah_kata = len(re.findall(r"[a-zA-Z]+", komentar or ""))
    if jumlah_kata == 0:
        label = "positif" if rating >= 4 else "negatif" if rating <= 2 else "netral"
        return {"label": label, "metode": "rating", "keyakinan": None, "probabilitas": None, "prob_teks": None, "topik": topik}

    try:
        from .sentimen_ml import prediksi

        hasil = prediksi(komentar)
    except Exception:  # Sastrawi/scikit-learn tidak tersedia, model rusak, dll.
        hasil = None
    if hasil:
        prob = gabung_rating(hasil["probabilitas"], rating)
        label = max(prob, key=prob.get)
        return {"label": label, "metode": "ml", "keyakinan": prob[label], "probabilitas": prob,
                "prob_teks": hasil["probabilitas"], "topik": topik}

    return {"label": analisis_kamus(komentar, rating), "metode": "kamus", "keyakinan": None,
            "probabilitas": None, "prob_teks": None, "topik": topik}


def analisis(komentar: str, rating: int) -> str:
    """Label sentimen saja (dipakai di tempat lama)."""
    return analisis_lengkap(komentar, rating)["label"]
