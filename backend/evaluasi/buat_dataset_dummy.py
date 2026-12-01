"""Membuat DATASET SIMULASI (dummy) interaksi pelanggan untuk menguji content-based filtering.

PENTING: data ini BUKAN data pelanggan asli Treehouse. Data dibangkitkan dari "persona"
selera buatan (pecinta pedas, pecinta kopi, dst.) ditambah unsur acak. Gunakan untuk
pengujian dan demo, dan tulis "data simulasi" saat melaporkan metriknya.

Cara pakai (dari folder backend):
    python evaluasi/buat_dataset_dummy.py
    python evaluasi/buat_dataset_dummy.py --pelanggan 200 --seed 7 --keluar evaluasi/data/interaksi_dummy.csv
"""

import argparse
import csv
import json
import random
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
MENU_JSON = FOLDER.parent / "menu" / "data" / "menu_treehouse.json"

# Selera tiap persona: tag -> seberapa suka (0..1)
PERSONA = {
    "pecinta_pedas": {"pedas": 1.0, "berat": 0.6, "nasi": 0.5, "mie": 0.5, "ayam": 0.4, "sapi": 0.4, "gurih": 0.4},
    "pecinta_kopi": {"kopi": 1.0, "susu": 0.7, "creamy": 0.5, "manis": 0.4, "roti": 0.3},
    "pecinta_manis": {"manis": 1.0, "creamy": 0.7, "cokelat": 0.7, "buah": 0.5, "es krim": 0.7, "susu": 0.4},
    "sehat_segar": {"sehat": 1.0, "segar": 0.8, "vegetarian": 0.7, "buah": 0.6, "ringan": 0.6, "asam": 0.3},
    "pecinta_seafood": {"seafood": 1.0, "ikan": 0.8, "nasi": 0.4, "berkuah": 0.5, "asam": 0.3},
    "suka_nongkrong": {"snack": 1.0, "gorengan": 0.8, "berbagi": 0.7, "soda": 0.6, "gurih": 0.5, "keju": 0.4},
}
CUACA = ["cerah", "berawan", "hujan", "panas"]
PERIODE = ["pagi", "siang", "sore", "malam"]


def baca_menu():
    data = json.loads(MENU_JSON.read_text(encoding="utf-8"))
    return [m for m in data if not m.get("beralkohol") and m["kategori"] not in ("alkohol", "lainnya")]


def ketertarikan(menu, selera):
    tag = set(menu.get("tag") or [])
    nilai = sum(b for t, b in selera.items() if t in tag)
    return min(nilai, 1.6)


def buat(jumlah_pelanggan=150, seed=42):
    acak = random.Random(seed)
    menu = baca_menu()
    baris = []
    for n in range(1, jumlah_pelanggan + 1):
        utama, kedua = acak.sample(list(PERSONA), 2)
        selera = dict(PERSONA[utama])
        for t, b in PERSONA[kedua].items():  # selera kedua yang lebih lemah, supaya tidak terlalu seragam
            selera[t] = max(selera.get(t, 0), 0.3 * b)
        pemilih = f"dummy-{n:04d}"
        meja = acak.randint(1, 20)
        cuaca, periode = acak.choice(CUACA), acak.choice(PERIODE)

        # Pelanggan lebih sering melihat menu yang sesuai selera, tapi kadang menu acak
        bobot = [0.15 + ketertarikan(m, selera) for m in menu]
        jumlah_interaksi = acak.randint(5, 14)
        dilihat = set()
        while len(dilihat) < jumlah_interaksi:
            m = acak.choices(menu, weights=bobot)[0] if acak.random() > 0.25 else acak.choice(menu)
            dilihat.add(m["nama"])

        for nama in sorted(dilihat):
            m = next(x for x in menu if x["nama"] == nama)
            peluang_suka = 0.15 + 0.55 * ketertarikan(m, selera) + acak.gauss(0, 0.15)  # ada derau (noise)
            nilai = 1 if acak.random() < min(max(peluang_suka, 0.03), 0.95) else -1
            baris.append({
                "pemilih": pemilih, "persona": f"{utama}+{kedua}", "menu": nama, "nilai": nilai,
                "cuaca": cuaca, "periode": periode, "meja": meja,
            })
    return baris


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pelanggan", type=int, default=150)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--keluar", default=str(FOLDER / "data" / "interaksi_dummy.csv"))
    a = ap.parse_args()

    baris = buat(a.pelanggan, a.seed)
    keluar = Path(a.keluar)
    keluar.parent.mkdir(parents=True, exist_ok=True)
    with keluar.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(baris[0]))
        w.writeheader()
        w.writerows(baris)
    suka = sum(b["nilai"] == 1 for b in baris)
    print(f"{len(baris)} interaksi dari {a.pelanggan} pelanggan simulasi "
          f"({suka} like, {len(baris) - suka} dislike) -> {keluar}")


if __name__ == "__main__":
    main()
