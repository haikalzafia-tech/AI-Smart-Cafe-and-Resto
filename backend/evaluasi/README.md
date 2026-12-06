# Evaluasi Rekomendasi Content-Based Filtering (T-32 / ADM-10)

| File | Fungsi |
|---|---|
| `buat_dataset_dummy.py` | Membuat **data simulasi** like/dislike dari 150 pelanggan buatan (6 persona selera + unsur acak) |
| `evaluasi_cbf.py` | Menghitung precision@5, recall@5, F1@5, hit rate@5, dan nDCG@5 untuk CBF vs Populer vs Acak |
| `data/interaksi_dummy.csv` | Hasil `buat_dataset_dummy.py` (seed 42) |
| `hasil/hasil_evaluasi_dummy.md` | Tabel hasil evaluasi untuk laporan (Subbab 4.2) |

```bash
cd backend
python evaluasi/buat_dataset_dummy.py          # 1. buat data simulasi
python evaluasi/evaluasi_cbf.py                # 2. hitung metrik
python manage.py impor_reaksi_dummy            # 3. (opsional) masukkan ke database untuk demo
python manage.py impor_reaksi_dummy --hapus    #    bersihkan lagi sebelum aplikasi dipakai sungguhan
python manage.py ekspor_reaksi                 # 4. setelah ada data asli: ekspor lalu evaluasi
python evaluasi/evaluasi_cbf.py --data evaluasi/data/reaksi_asli.csv
```

**Catatan kejujuran data:** `interaksi_dummy.csv` adalah data buatan, bukan data pelanggan Treehouse.
Saat melaporkan metriknya, tulis "data simulasi". Metrik di lapangan baru bisa diukur dari data asli.
