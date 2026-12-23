# AI-Smart-Cafe-and-Resto
AI Smart Cafe and Resto adalah sistem berbasis AI untuk meningkatkan pelayanan cafe dan restoran. Fitur utamanya meliputi analisis ulasan pelanggan dengan NLP, rekomendasi menu berdasarkan waktu, cuaca, dan preferensi, serta rekomendasi meja reservasi berdasarkan jumlah pelanggan, area, lokasi, dan view yang diinginkan.

## Menjalankan di laptop

**Backend (Django)**, dari folder `backend` dengan venv aktif:

```powershell
pip install -r requirements.txt
python manage.py migrate
python manage.py impor_menu        # isi 224 menu + 47 foto (aman diulang)
python manage.py contoh_aturan     # opsional: contoh aturan rekomendasi cuaca/waktu
python manage.py createsuperuser   # akun admin
python manage.py latih_sentimen     # latih model sentimen ML (unduh dataset SmSA ±2,4 MB, ±10–30 detik)
python manage.py runserver
```

**Frontend (Next.js)**, dari folder `frontend`:

```powershell
npm install
npm run dev
```

| Alamat | Isi |
|---|---|
| `localhost:3001/admin/login` | Panel admin: menu, aturan rekomendasi, statistik, ulasan, meja & QR, pengaturan |
| `localhost:3001/scan/<kode>` | Pintu masuk pelanggan (dari QR meja) |
| `127.0.0.1:8000/admin/` | Admin bawaan Django |

## Fitur per backlog

| Kode | Fitur | Lokasi |
|---|---|---|
| PLG-01 | Akses menu lewat QR per meja | `meja`, `frontend/app/scan` |
| PLG-02 | Rekomendasi menu sesuai cuaca & waktu (+ cadangan kalau API gagal) | `rekomendasi/mesin.py`, `frontend/app/menu` |
| PLG-03 | Cari, filter kategori & harga | `frontend/app/menu` |
| PLG-04 | Like/dislike anonim, tercatat dengan kondisi cuaca & waktu | `menu.Reaksi` |
| PLG-05 | Ulasan bintang + komentar, sentimen otomatis | `rekomendasi.Ulasan`, `frontend/app/review` |
| ADM-01/02 | Kelola menu + foto, toggle tersedia & best seller | `frontend/app/admin/menu` |
| ADM-03 | Aturan menu per cuaca/waktu + pratinjau | `frontend/app/admin/aturan` |
| ADM-04 | Statistik rekomendasi & like, harian/mingguan | `frontend/app/admin/statistik` |
| ADM-05 | Konfigurasi & tes koneksi API cuaca | `frontend/app/admin/pengaturan` |
| Tambahan | Chatbox rekomendasi (Claude/Gemini/OpenAI atau tanpa AI), keranjang | `rekomendasi/chat.py`, `components/ChatBox.tsx` |

## AI yang dibangun sendiri (halaman admin **Lab AI**)

| Model | Teknik | Materi kuliah | Lokasi |
|---|---|---|---|
| Analisis sentimen ulasan | Supervised learning: Sastrawi + penanganan negasi + TF-IDF (1–2 gram) → Naive Bayes vs Logistic Regression, yang terbaik dipakai. Dievaluasi dengan akurasi, F1 makro, recall per kelas, confusion matrix, dibandingkan dengan kamus kata dan baseline | P5–P7 | `rekomendasi/sentimen_ml.py`, `sentimen.py` |
| Sistem pakar rekomendasi | Forward chaining + certainty factor (rumus MYCIN), aturan admin + aturan pakar bawaan, mekanisme penjelasan per menu | P4 | `rekomendasi/mesin.py` |
| Rekomendasi personal & menu mirip | Content-based filtering: TF-IDF + cosine similarity, hybrid 60/40 dengan sistem pakar, dievaluasi precision/recall/nDCG@5 | P5–P7 | `rekomendasi/cbf.py`, `evaluasi/` |
| Keamanan alergi | Alergen menu dideteksi otomatis lalu bisa dikoreksi admin; menu beralergen disaring dari semua rekomendasi dan chat | P10 | `menu/alergen.py` |
| Chatbox (opsional) | LLM lewat API dengan batasan dan validasi server; tanpa API key memakai pencocokan kata kunci | P7 | `rekomendasi/chat.py` |

Model sentimen disimpan di `backend/model_ai/` (tidak ikut Git). Latih dari Lab AI (tombol **Latih model sekarang**)
atau `python manage.py latih_sentimen`. Sebelum dilatih, ulasan dianalisis dengan kamus kata.
Dataset: SmSA dari IndoNLU (Wilie dkk., 2020), 11.000 ulasan latih dan 1.260 ulasan uji.
