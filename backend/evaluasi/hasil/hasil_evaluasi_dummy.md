# Hasil Evaluasi Rekomendasi Content-Based Filtering

- Tanggal: 01-12-2026 10:41
- Data: `interaksi_dummy.csv` (**DATA SIMULASI / DUMMY, bukan data pelanggan asli**)
- 150 pelanggan, 1395 interaksi, 135 pelanggan dievaluasi (minimal 3 like)
- 128 menu non-alkohol, rekomendasi top-5, 5x pengulangan (rata-rata ± simpangan baku)

| Metode | precision@5 | recall@5 | f1@5 | hit_rate@5 | ndcg@5 |
|---|---|---|---|---|---|
| CBF | 0.037 ± 0.002 | 0.100 ± 0.009 | 0.053 ± 0.004 | 0.181 ± 0.010 | 0.069 ± 0.006 |
| Populer | 0.028 ± 0.002 | 0.079 ± 0.009 | 0.040 ± 0.003 | 0.132 ± 0.009 | 0.057 ± 0.005 |
| Acak | 0.013 ± 0.003 | 0.040 ± 0.009 | 0.019 ± 0.004 | 0.067 ± 0.013 | 0.025 ± 0.004 |
| Batas atas (ideal) | 0.347 ± 0.000 | 1.000 ± 0.000 | 0.503 ± 0.000 | 1.000 ± 0.000 | 1.000 ± 0.000 |

Catatan: data simulasi dibangkitkan dari persona selera berbasis tag menu ditambah unsur acak,
sedangkan CBF juga memakai tag menu. Angka ini menunjukkan CBF bekerja lebih baik daripada
pembanding pada data uji, tetapi BUKAN ukuran akurasi di lapangan. Untuk itu perlu data like
asli pelanggan (jalankan `python manage.py ekspor_reaksi`, lalu evaluasi dengan --data).
