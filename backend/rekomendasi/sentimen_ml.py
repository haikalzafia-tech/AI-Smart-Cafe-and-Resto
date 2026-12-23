"""Analisis sentimen ulasan berbasis machine learning (materi Pertemuan 5–7).

Alur (supervised learning, data berlabel):
1. Data latih: SmSA (IndoNLU) – 11.000 ulasan berbahasa Indonesia berlabel positif/netral/negatif,
   data uji terpisah 1.260 ulasan. Diunduh saat pertama kali melatih (tidak disimpan di Git).
2. Pra-pemrosesan: huruf kecil → normalisasi kata gaul ("gak" → "tidak") → buang tanda baca →
   stemming Sastrawi → penanganan negasi ("tidak enak" jadi satu token "tidak_enak").
   Stopword TIDAK dibuang: pada uji kami, membuang stopword menurunkan F1 makro (0,844 → 0,822)
   dan membuat ulasan pendek seperti "tempatnya biasa aja" kosong.
3. Representasi: TF-IDF unigram + bigram (bigram menangkap "tidak enak", "kurang ramah").
4. Dua model dilatih dan dibandingkan: Multinomial Naive Bayes dan Logistic Regression.
   Model dengan F1 makro terbaik pada data uji yang dipakai.
5. Evaluasi (Pertemuan 6): akurasi, precision/recall/F1 per kelas, F1 makro, confusion matrix,
   dibandingkan dengan baseline (tebak kelas terbanyak) dan metode kamus kata lama.

Model disimpan di backend/model_ai/ (tidak ikut Git). Kalau model belum dilatih, sistem otomatis
memakai metode kamus kata (sentimen.py), jadi web tetap jalan.
"""

import json
import re
import threading
import time
import urllib.request
from pathlib import Path

from django.conf import settings

KELAS = ["negatif", "netral", "positif"]
LABEL_DATASET = {"negative": "negatif", "neutral": "netral", "positive": "positif"}
SUMBER_DATA = "SmSA – IndoNLU (Wilie dkk., 2020)"
URL_DATA = {
    "latih": "https://raw.githubusercontent.com/IndoNLP/indonlu/master/dataset/smsa_doc-sentiment-prosa/train_preprocess.tsv",
    "uji": "https://raw.githubusercontent.com/IndoNLP/indonlu/master/dataset/smsa_doc-sentiment-prosa/valid_preprocess.tsv",
}

# Kata gaul / singkatan yang sering muncul di ulasan
NORMALISASI = {
    "gak": "tidak", "ga": "tidak", "nggak": "tidak", "ngga": "tidak", "enggak": "tidak", "gk": "tidak",
    "tdk": "tidak", "tak": "tidak", "kagak": "tidak", "g": "tidak", "bgt": "banget", "bngt": "banget",
    "yg": "yang", "dgn": "dengan", "sy": "saya", "aja": "saja", "udh": "sudah", "udah": "sudah", "blm": "belum",
    "krn": "karena", "tp": "tapi", "tpi": "tapi", "jg": "juga", "bkn": "bukan", "lbh": "lebih", "dr": "dari",
    "utk": "untuk", "bener": "benar", "mantul": "mantap", "mantab": "mantap", "enakk": "enak", "pol": "sekali",
    "bgs": "bagus", "kurg": "kurang", "lmyn": "lumayan", "rekomen": "rekomendasi", "recommended": "rekomendasi",
}
NEGASI = {"tidak", "bukan", "belum", "kurang", "jangan", "tanpa"}

_FOLDER = Path(getattr(settings, "BASE_DIR", Path("."))) / "model_ai"
BERKAS_MODEL = _FOLDER / "sentimen.joblib"
BERKAS_METRIK = _FOLDER / "sentimen_metrik.json"
KUNCI_STATUS = "lab_ai_sentimen_status"

_stemmer = None
_kunci_model = threading.Lock()
_cache_model = {"mtime": None, "data": None}


# ---------- Pra-pemrosesan ----------

def _stemmer_sastrawi():
    global _stemmer
    if _stemmer is None:
        from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

        _stemmer = StemmerFactory().create_stemmer()
    return _stemmer


def gabung_negasi(kata):
    """['makan', 'tidak', 'enak'] → ['makan', 'tidak_enak'] supaya 'enak' tidak terbaca positif."""
    hasil, i = [], 0
    while i < len(kata):
        if kata[i] in NEGASI and i + 1 < len(kata) and kata[i + 1] not in NEGASI:
            hasil.append(f"{kata[i]}_{kata[i + 1]}")
            i += 2
        else:
            hasil.append(kata[i])
            i += 1
    return hasil


def praproses(teks):
    """'Pelayanannya GAK ramah!!' → 'layan tidak_ramah'."""
    kata = re.findall(r"[a-z]+", str(teks or "").lower())
    kata = [NORMALISASI.get(k, k) for k in kata]
    kata = [re.sub(r"(.)\1{2,}", r"\1", k) for k in kata]  # "enaaak" → "enak"
    kata = _stemmer_sastrawi().stem(" ".join(kata)).split()
    return " ".join(gabung_negasi(kata))


def _praproses_banyak(daftar):
    return [praproses(t) for t in daftar]


# ---------- Data ----------

def baca_tsv(path):
    teks, label = [], []
    for baris in Path(path).read_text(encoding="utf-8").splitlines():
        if "\t" not in baris:
            continue
        t, l = baris.rsplit("\t", 1)
        if l.strip() in LABEL_DATASET:
            teks.append(t)
            label.append(LABEL_DATASET[l.strip()])
    return teks, label


def unduh_data(folder=None):
    folder = Path(folder or _FOLDER / "data")
    folder.mkdir(parents=True, exist_ok=True)
    hasil = {}
    for nama, url in URL_DATA.items():
        tujuan = folder / f"smsa_{nama}.tsv"
        if not tujuan.exists() or tujuan.stat().st_size < 1000:
            req = urllib.request.Request(url, headers={"User-Agent": "TreehouseCafe/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                tujuan.write_bytes(r.read())
        hasil[nama] = tujuan
    return hasil


# ---------- Latih & evaluasi ----------

def _metrik(y_benar, y_tebak):
    from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

    p, r, f, s = precision_recall_fscore_support(y_benar, y_tebak, labels=KELAS, zero_division=0)
    return {
        "akurasi": round(float(accuracy_score(y_benar, y_tebak)), 4),
        "f1_makro": round(float(sum(f) / len(f)), 4),
        "per_kelas": {
            k: {"precision": round(float(p[i]), 4), "recall": round(float(r[i]), 4), "f1": round(float(f[i]), 4), "jumlah": int(s[i])}
            for i, k in enumerate(KELAS)
        },
        "confusion": confusion_matrix(y_benar, y_tebak, labels=KELAS).tolist(),
    }


def latih(path_latih=None, path_uji=None, simpan=True, log=print):
    """Latih Naive Bayes & Logistic Regression, pilih yang terbaik, simpan model + metrik. Mengembalikan dict metrik."""
    import joblib
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import MultinomialNB
    from sklearn.pipeline import Pipeline

    from .sentimen import analisis_kamus

    mulai = time.time()
    if not (path_latih and path_uji):
        log("Mengunduh dataset SmSA (IndoNLU)...")
        berkas = unduh_data()
        path_latih, path_uji = berkas["latih"], berkas["uji"]
    teks_latih, y_latih = baca_tsv(path_latih)
    teks_uji, y_uji = baca_tsv(path_uji)
    if len(teks_latih) < 50 or len(teks_uji) < 20:
        raise ValueError("Data latih/uji terlalu sedikit atau formatnya salah (butuh TSV: teks<TAB>label).")

    log(f"Pra-pemrosesan {len(teks_latih) + len(teks_uji)} ulasan (Sastrawi)...")
    x_latih = _praproses_banyak(teks_latih)
    x_uji = _praproses_banyak(teks_uji)

    kandidat = {
        "Naive Bayes": MultinomialNB(alpha=0.5),
        "Logistic Regression": LogisticRegression(max_iter=3000, C=4.0, class_weight="balanced"),
    }
    hasil_model, terbaik = {}, None
    for nama, klasifikasi in kandidat.items():
        log(f"Melatih {nama}...")
        pipa = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, max_features=40000)),
            ("model", klasifikasi),
        ])
        pipa.fit(x_latih, y_latih)
        m = _metrik(y_uji, list(pipa.predict(x_uji)))
        m["akurasi_latih"] = round(float((pipa.predict(x_latih) == np.array(y_latih)).mean()), 4)
        hasil_model[nama] = (pipa, m)
        log(f"  {nama}: akurasi {m['akurasi']:.3f}, F1 makro {m['f1_makro']:.3f}")
        if terbaik is None or m["f1_makro"] > hasil_model[terbaik][1]["f1_makro"]:
            terbaik = nama

    # Pembanding (Pertemuan 6: selalu bandingkan dengan baseline sederhana)
    mayoritas = max(set(y_latih), key=y_latih.count)
    m_mayoritas = _metrik(y_uji, [mayoritas] * len(y_uji))
    m_kamus = _metrik(y_uji, [analisis_kamus(t, 3) for t in teks_uji])

    def ringkas(nama, m, catatan=""):
        return {"metode": nama, "akurasi": m["akurasi"], "f1_makro": m["f1_makro"],
                "recall_negatif": m["per_kelas"]["negatif"]["recall"], "catatan": catatan}

    pipa, metrik = hasil_model[terbaik]
    vocab = len(pipa.named_steps["tfidf"].vocabulary_)
    hasil = {
        "model": terbaik,
        "dilatih_pada": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "durasi_detik": round(time.time() - mulai, 1),
        "data": {"sumber": SUMBER_DATA, "latih": len(teks_latih), "uji": len(teks_uji),
                 "sebaran_latih": {k: y_latih.count(k) for k in KELAS}},
        "fitur": {"jenis": "TF-IDF unigram + bigram, negasi digabung", "jumlah": vocab},
        "metrik": metrik,
        "pembanding": [
            ringkas(n, m, "dipakai" if n == terbaik else "") for n, (_, m) in hasil_model.items()
        ] + [
            ringkas("Kamus kata (metode lama)", m_kamus),
            ringkas(f"Baseline: selalu '{mayoritas}'", m_mayoritas),
        ],
        "kelas": KELAS,
    }
    if simpan:
        _FOLDER.mkdir(parents=True, exist_ok=True)
        joblib.dump({"pipa": pipa, "info": hasil}, BERKAS_MODEL)
        BERKAS_METRIK.write_text(json.dumps(hasil, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"Model disimpan: {BERKAS_MODEL}")
    return hasil


# ---------- Prediksi ----------

def muat_model():
    """Model tersimpan (dibaca ulang kalau berkasnya berubah), atau None kalau belum dilatih."""
    if not BERKAS_MODEL.exists():
        return None
    mtime = BERKAS_MODEL.stat().st_mtime
    with _kunci_model:
        if _cache_model["mtime"] != mtime:
            import joblib

            try:
                _cache_model["data"] = joblib.load(BERKAS_MODEL)
                _cache_model["mtime"] = mtime
            except Exception:  # berkas rusak / versi scikit-learn berbeda
                return None
        return _cache_model["data"]


def metrik_tersimpan():
    if not BERKAS_METRIK.exists():
        return None
    try:
        return json.loads(BERKAS_METRIK.read_text(encoding="utf-8"))
    except ValueError:
        return None


def prediksi(teks):
    """→ {'label', 'probabilitas': {kelas: p}} atau None kalau model belum ada."""
    data = muat_model()
    if not data or not str(teks or "").strip():
        return None
    pipa = data["pipa"]
    bersih = praproses(teks)
    if not bersih:
        return None
    prob = pipa.predict_proba([bersih])[0]
    kelas = list(pipa.classes_)
    peta = {k: round(float(prob[kelas.index(k)]), 4) for k in KELAS if k in kelas}
    return {"label": max(peta, key=peta.get), "probabilitas": peta, "teks_bersih": bersih}


def kata_berpengaruh(teks, label, jumlah=6):
    """Kata/frasa yang paling mendorong model ke `label` (explainability untuk Lab AI)."""
    import numpy as np

    data = muat_model()
    if not data:
        return []
    pipa = data["pipa"]
    tfidf, model = pipa.named_steps["tfidf"], pipa.named_steps["model"]
    x = tfidf.transform([praproses(teks)])
    kelas = list(model.classes_)
    if label not in kelas:
        return []
    i = kelas.index(label)
    if hasattr(model, "coef_"):
        bobot = model.coef_[i] if model.coef_.shape[0] > 1 else model.coef_[0]
    else:  # Naive Bayes: log-prob kelas ini dibanding rata-rata kelas lain
        lp = model.feature_log_prob_
        bobot = lp[i] - np.delete(lp, i, axis=0).mean(axis=0)
    nama = tfidf.get_feature_names_out()
    kontribusi = [(nama[j], float(x[0, j] * bobot[j])) for j in x.nonzero()[1]]
    kontribusi.sort(key=lambda a: -a[1])
    return [{"kata": k, "bobot": round(b, 3)} for k, b in kontribusi[:jumlah] if b > 0]


# ---------- Latihan di latar belakang (tombol "Latih ulang" di Lab AI) ----------

def status_latih():
    from django.core.cache import cache

    return cache.get(KUNCI_STATUS) or {"status": "siap" if BERKAS_MODEL.exists() else "belum", "log": []}


def latih_di_latar():
    """Mulai latihan di thread terpisah. False kalau sedang berjalan."""
    from django.core.cache import cache

    if not cache.add(KUNCI_STATUS + ":kunci", 1, 900):
        return False
    log = []

    def catat(pesan):
        log.append(pesan)
        cache.set(KUNCI_STATUS, {"status": "melatih", "log": log[-12:]}, 3600)

    def kerja():
        try:
            catat("Mulai melatih model sentimen...")
            latih(log=catat)
            from .models import Ulasan
            from .sentimen import analisis_lengkap

            n = 0
            for u in Ulasan.objects.all():
                h = analisis_lengkap(u.komentar, u.rating)
                Ulasan.objects.filter(pk=u.pk).update(
                    sentimen=h["label"], metode_sentimen=h["metode"], keyakinan=h["keyakinan"], topik=h["topik"]
                )
                n += 1
            catat(f"Selesai. {n} ulasan dianalisis ulang dengan model baru.")
            cache.set(KUNCI_STATUS, {"status": "siap", "log": log[-12:]}, 3600)
        except Exception as e:  # unduhan gagal, data salah, dll.
            catat(f"Gagal: {e}")
            cache.set(KUNCI_STATUS, {"status": "gagal", "log": log[-12:]}, 3600)
        finally:
            cache.delete(KUNCI_STATUS + ":kunci")

    cache.set(KUNCI_STATUS, {"status": "melatih", "log": ["Menyiapkan..."]}, 3600)
    threading.Thread(target=kerja, daemon=True).start()
    return True
