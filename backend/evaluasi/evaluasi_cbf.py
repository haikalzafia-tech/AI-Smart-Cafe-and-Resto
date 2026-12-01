"""Evaluasi offline rekomendasi content-based filtering (ADM-10 / T-32).

Metode (hold-out per pelanggan):
  1. Untuk setiap pelanggan yang punya minimal 3 like, sekitar 30% like-nya disembunyikan (data uji).
  2. Sisa like + semua dislike dipakai untuk membentuk profil selera (data latih).
  3. Setiap metode menyarankan 5 menu dari menu yang belum pernah dinilai pelanggan itu.
  4. Rekomendasi dianggap BENAR kalau menu tersebut ada di like yang disembunyikan.

Metode yang dibandingkan:
  - CBF     : content-based filtering (TF-IDF + cosine similarity), sama dengan rekomendasi/cbf.py
  - Populer : menu dengan like terbanyak dari semua pelanggan (tidak personal)
  - Acak    : menu dipilih acak (batas bawah)
  - Batas atas (ideal): nilai tertinggi yang mungkin dicapai. Karena tiap pelanggan hanya punya
    1-3 like tersembunyi, precision@5 maksimal pun jauh di bawah 1.

Metrik @5: precision, recall, F1, hit rate (minimal 1 tebakan benar), dan nDCG.

Cara pakai (dari folder backend):
    python evaluasi/evaluasi_cbf.py                                   # pakai data simulasi
    python evaluasi/evaluasi_cbf.py --data evaluasi/data/reaksi_asli.csv   # data asli hasil ekspor_reaksi
"""

import argparse
import csv
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parent))
from rekomendasi.cbf import ModelCBF  # noqa: E402  (modul ini tidak butuh Django)

MENU_JSON = FOLDER.parent / "menu" / "data" / "menu_treehouse.json"
K = 5


def baca_menu():
    data = json.loads(MENU_JSON.read_text(encoding="utf-8"))
    menu = [dict(m, id=m["nama"]) for m in data if not m.get("beralkohol") and m["kategori"] not in ("alkohol", "lainnya")]
    return menu


def baca_interaksi(path, nama_menu):
    per_pelanggan = defaultdict(lambda: {"suka": [], "tidak": []})
    with open(path, encoding="utf-8") as f:
        for b in csv.DictReader(f):
            if b["menu"] not in nama_menu:
                continue
            kunci = "suka" if int(b["nilai"]) == 1 else "tidak"
            per_pelanggan[b["pemilih"]][kunci].append(b["menu"])
    return per_pelanggan


def metrik(rekomendasi, relevan):
    benar = [1 if r in relevan else 0 for r in rekomendasi[:K]]
    tp = sum(benar)
    p = tp / K
    r = tp / len(relevan) if relevan else 0
    f1 = 2 * p * r / (p + r) if p + r else 0
    dcg = sum(b / math.log2(i + 2) for i, b in enumerate(benar))
    idcg = sum(1 / math.log2(i + 2) for i in range(min(len(relevan), K)))
    return {"precision@5": p, "recall@5": r, "f1@5": f1, "hit_rate@5": 1.0 if tp else 0.0, "ndcg@5": dcg / idcg if idcg else 0}


def satu_putaran(model, menu_ids, data, seed):
    acak = random.Random(seed)
    latih, uji = {}, {}
    for pemilih, d in data.items():
        if len(d["suka"]) < 3:
            continue
        suka = sorted(d["suka"])
        acak.shuffle(suka)
        n_uji = max(1, round(0.3 * len(suka)))
        uji[pemilih] = set(suka[:n_uji])
        latih[pemilih] = {"suka": suka[n_uji:], "tidak": d["tidak"]}

    populer = Counter(m for d in latih.values() for m in d["suka"])
    for d in latih.values():  # dislike mengurangi kepopuleran
        populer.subtract(d["tidak"])

    hasil = {"CBF": [], "Populer": [], "Acak": [], "Batas atas (ideal)": []}
    for pemilih, relevan in uji.items():
        sudah = set(latih[pemilih]["suka"]) | set(latih[pemilih]["tidak"])
        kandidat = [m for m in menu_ids if m not in sudah]

        skor = model.skor_profil(latih[pemilih]["suka"], latih[pemilih]["tidak"])
        cbf = sorted(kandidat, key=lambda m: (-skor.get(m, 0), m))
        pop = sorted(kandidat, key=lambda m: (-populer.get(m, 0), m))
        rnd = acak.sample(kandidat, len(kandidat))

        hasil["CBF"].append(metrik(cbf, relevan))
        hasil["Populer"].append(metrik(pop, relevan))
        hasil["Acak"].append(metrik(rnd, relevan))
        hasil["Batas atas (ideal)"].append(metrik(sorted(relevan) + [m for m in kandidat if m not in relevan], relevan))  # tebakan sempurna

    return {nama: {k: statistics.mean(x[k] for x in daftar) for k in daftar[0]} for nama, daftar in hasil.items()}, len(uji)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(FOLDER / "data" / "interaksi_dummy.csv"))
    ap.add_argument("--ulang", type=int, default=5, help="jumlah pengulangan dengan pembagian data berbeda")
    ap.add_argument("--keluar", default=str(FOLDER / "hasil"))
    a = ap.parse_args()

    menu = baca_menu()
    model = ModelCBF(menu)
    menu_ids = [m["id"] for m in menu]
    data = baca_interaksi(a.data, set(menu_ids))

    putaran = []
    for s in range(a.ulang):
        hasil, n = satu_putaran(model, menu_ids, data, seed=s)
        putaran.append(hasil)
    if not n:
        sys.exit("Tidak ada pelanggan dengan minimal 3 like. Data terlalu sedikit untuk dievaluasi.")

    nama_metrik = list(putaran[0]["CBF"])
    ringkas = {
        metode: {m: (statistics.mean(p[metode][m] for p in putaran), statistics.pstdev(p[metode][m] for p in putaran))
                 for m in nama_metrik}
        for metode in putaran[0]
    }

    jumlah_interaksi = sum(len(d["suka"]) + len(d["tidak"]) for d in data.values())
    simulasi = "dummy" in Path(a.data).name
    baris = [
        "# Hasil Evaluasi Rekomendasi Content-Based Filtering",
        "",
        f"- Tanggal: {datetime.now():%d-%m-%Y %H:%M}",
        f"- Data: `{Path(a.data).name}` " + ("(**DATA SIMULASI / DUMMY, bukan data pelanggan asli**)" if simulasi else "(data reaksi dari aplikasi)"),
        f"- {len(data)} pelanggan, {jumlah_interaksi} interaksi, {n} pelanggan dievaluasi (minimal 3 like)",
        f"- {len(menu)} menu non-alkohol, rekomendasi top-{K}, {a.ulang}x pengulangan (rata-rata ± simpangan baku)",
        "",
        "| Metode | " + " | ".join(nama_metrik) + " |",
        "|---|" + "---|" * len(nama_metrik),
    ]
    for metode, nilai in ringkas.items():
        baris.append(f"| {metode} | " + " | ".join(f"{r:.3f} ± {s:.3f}" for r, s in nilai.values()) + " |")
    if simulasi:
        baris += [
            "",
            "Catatan: data simulasi dibangkitkan dari persona selera berbasis tag menu ditambah unsur acak,",
            "sedangkan CBF juga memakai tag menu. Angka ini menunjukkan CBF bekerja lebih baik daripada",
            "pembanding pada data uji, tetapi BUKAN ukuran akurasi di lapangan. Untuk itu perlu data like",
            "asli pelanggan (jalankan `python manage.py ekspor_reaksi`, lalu evaluasi dengan --data).",
        ]
    teks = "\n".join(baris)
    print(teks)

    keluar = Path(a.keluar)
    keluar.mkdir(parents=True, exist_ok=True)
    nama = "hasil_evaluasi_dummy" if simulasi else "hasil_evaluasi"
    (keluar / f"{nama}.md").write_text(teks + "\n", encoding="utf-8")
    with (keluar / f"{nama}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metode"] + nama_metrik)
        for metode, nilai in ringkas.items():
            w.writerow([metode] + [round(r, 4) for r, _ in nilai.values()])
    print(f"\nTersimpan di {keluar}/{nama}.md dan .csv")


if __name__ == "__main__":
    main()
