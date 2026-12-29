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
| Tambahan | Chatbox asisten menu buatan sendiri (LLM opsional sebagai cadangan), keranjang | `rekomendasi/asisten.py`, `components/ChatBox.tsx` |

## AI yang dibangun sendiri (halaman admin **Lab AI**)

| Model | Teknik | Materi kuliah | Lokasi |
|---|---|---|---|
| Analisis sentimen ulasan | Supervised learning: Sastrawi + penanganan negasi + TF-IDF (1–2 gram) → Naive Bayes vs Logistic Regression, yang terbaik dipakai. Dievaluasi dengan akurasi, F1 makro, recall per kelas, confusion matrix, dibandingkan dengan kamus kata dan baseline | P5–P7 | `rekomendasi/sentimen_ml.py`, `sentimen.py` |
| Sistem pakar rekomendasi | Forward chaining + certainty factor (rumus MYCIN), aturan admin + aturan pakar bawaan, mekanisme penjelasan per menu | P4 | `rekomendasi/mesin.py` |
| Rekomendasi personal & menu mirip | Content-based filtering: TF-IDF + cosine similarity, hybrid 60/40 dengan sistem pakar, dievaluasi precision/recall/nDCG@5 | P5–P7 | `rekomendasi/cbf.py`, `evaluasi/` |
| Keamanan alergi | Alergen menu dideteksi otomatis lalu bisa dikoreksi admin; menu beralergen disaring dari semua rekomendasi dan chat | P10 | `menu/alergen.py` |
| Asisten menu (chatbox) | NLU buatan sendiri: normalisasi slang, koreksi salah ketik (difflib), negasi ("tanpa susu"), harga, alergi, suasana hati, pesanan ganda, dan konteks percakapan ("yang lebih murah", "lainnya"). Jenis menu jadi syarat wajib, lalu diurutkan sistem pakar + CBF + TF-IDF karakter. LLM hanya cadangan untuk menerjemahkan kalimat yang tidak dipahami | P7 | `rekomendasi/asisten.py`, `rekomendasi/asisten_uji.py` |

Model sentimen disimpan di `backend/model_ai/` (tidak ikut Git). Latih dari Lab AI (tombol **Latih model sekarang**)
atau `python manage.py latih_sentimen`. Sebelum dilatih, ulasan dianalisis dengan kamus kata.
Dataset: SmSA dari IndoNLU (Wilie dkk., 2020), 11.000 ulasan latih dan 1.260 ulasan uji.

### Asisten menu (chatbox)

Pemilihan menu di chatbox 100% oleh mesin sendiri, tanpa API key pun:

1. **Pemahaman bahasa**: slang (`gak`, `pengen`, `pedes`), salah ketik (`kopii` → kopi), frasa (`nasgor`, `es krim`),
   negasi (`tanpa susu`, `ga suka seafood`), harga (`di bawah 50rb`, `30-50rb`, `di atas 150rb`), alergi dalam kalimat,
   suasana hati (`ngantuk` → kopi, `haus` → minuman dingin), pesanan ganda (`nasi goreng pedas sama es teh`), pertanyaan
   info (`tom yam pedas ga?`), dan bahasa Inggris.
2. **Penyaringan ketat**: jenis menu yang diminta wajib dipenuhi (minta kopi → hanya kopi), begitu juga alergi, alkohol
   (hanya bila diminta), menu habis, harga, dan pengecualian.
3. **Pemeringkatan**: CF sistem pakar (cuaca + waktu) + CBF dari like tamu + kemiripan teks TF-IDF karakter + preferensi.
4. **Jawaban**: apa yang dipahami, alasan tiap menu, menu yang disaring karena alergi, dan tombol saran lanjutan.

Uji otomatis ada di Lab AI (bagian Asisten menu) dan di `python manage.py test rekomendasi`.

