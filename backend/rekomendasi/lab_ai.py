"""Lab AI: halaman admin yang menampilkan semua model AI buatan sendiri, metriknya, dan penjelasannya."""

import csv
from pathlib import Path

from django.conf import settings
from django.db.models import Count
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from menu.models import Menu

from . import asisten, asisten_uji, cbf, sentimen_ml
from .cuaca import LABEL_CUACA, LABEL_WAKTU, cuaca_terkini, periode_waktu
from .mesin import ATURAN_PAKAR, CF_WAKTU, _kandidat, jelaskan_menu, pilih
from .models import AturanRekomendasi, KonfigurasiAI, Ulasan
from .sentimen import analisis_kamus, analisis_lengkap

BERKAS_EVAL_CBF = Path(settings.BASE_DIR) / "evaluasi" / "hasil" / "hasil_evaluasi_dummy.csv"


def _ringkas_pakar():
    aturan = AturanRekomendasi.objects.all()
    # Uji cakupan: setiap kombinasi cuaca × waktu harus menghasilkan rekomendasi (celah praktikum: 8/144 kosong)
    konteks, berhasil = 0, 0
    for kondisi in [None, *LABEL_CUACA]:
        for waktu in LABEL_WAKTU:
            konteks += 1
            _, kandidat = _kandidat(kondisi, waktu)
            berhasil += bool(pilih(kandidat))
    return {
        "nama": "Sistem pakar rekomendasi",
        "teknik": "Forward chaining + certainty factor (MYCIN)",
        "materi": "Pertemuan 4 – Expert System",
        "aturan_admin": {"total": aturan.count(), "aktif": aturan.filter(aktif=True).count()},
        "aturan_pakar": [{"kode": k, "cuaca": v[0], "suhu": v[1], "cf": v[2], "teks": v[3]} for k, v in ATURAN_PAKAR.items()]
        + [{"kode": k, "cuaca": "-", "suhu": v[1], "cf": v[2], "teks": v[3], "waktu": v[0]} for k, v in CF_WAKTU.items()],
        "cakupan": {"konteks": konteks, "berhasil": berhasil},
        "rumus": "CF1 + CF2 × (1 − CF1) bila keduanya positif",
    }


def _ringkas_cbf():
    model = cbf.model_terkini()
    evaluasi = []
    if BERKAS_EVAL_CBF.exists():
        with BERKAS_EVAL_CBF.open(encoding="utf-8") as f:
            for baris in csv.DictReader(f):
                evaluasi.append({k: (v if k == "metode" else float(v)) for k, v in baris.items()})
    return {
        "nama": "Rekomendasi personal & menu mirip",
        "teknik": "Content-based filtering: TF-IDF + cosine similarity, hybrid 60/40",
        "materi": "Pertemuan 5–7",
        "menu": len(model),
        "fitur": len(model.vektorizer.vocabulary_) if len(model) else 0,
        "evaluasi": evaluasi,
        "catatan_evaluasi": "Data simulasi 150 tamu (evaluasi/buat_dataset_dummy.py), bukan data pelanggan asli.",
    }


def _ringkas_sentimen():
    metrik = sentimen_ml.metrik_tersimpan()
    per_metode = dict(Ulasan.objects.values_list("metode_sentimen").annotate(n=Count("id")))
    return {
        "nama": "Analisis sentimen ulasan",
        "teknik": "Supervised learning: Sastrawi + TF-IDF + Naive Bayes / Logistic Regression",
        "materi": "Pertemuan 5–7",
        "latih": sentimen_ml.status_latih(),
        "hasil": metrik,
        "ulasan_per_metode": per_metode,
    }


@api_view(["GET"])
@permission_classes([IsAdminUser])
def ringkasan(request):
    konf = KonfigurasiAI.ambil()
    return Response({
        "sentimen": _ringkas_sentimen(),
        "pakar": _ringkas_pakar(),
        "cbf": _ringkas_cbf(),
        "chatbox": {
            "nama": "Asisten menu (chatbox)",
            "teknik": "NLU berbasis aturan + fuzzy matching, disaring ketat lalu diurutkan sistem pakar + CBF",
            "materi": "Pertemuan 7 – NLP",
            "penyedia": konf.get_penyedia_display(),
            "status": konf.status_terakhir,
            "konsep": len(asisten.KONSEP),
            "kosakata": len(asisten.KOSAKATA),
        },
        "menu": list(Menu.objects.filter(beralkohol=False).exclude(kategori__in=["alkohol", "lainnya"])
                     .order_by("nama").values("id", "nama", "kategori", "alergen")),
    })


@api_view(["POST"])
@permission_classes([IsAdminUser])
def latih_sentimen(request):
    mulai = sentimen_ml.latih_di_latar()
    return Response({"mulai": mulai, **sentimen_ml.status_latih()}, status=202 if mulai else 409)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def status_latih(request):
    return Response(sentimen_ml.status_latih())


@api_view(["POST"])
@permission_classes([IsAdminUser])
def coba_sentimen(request):
    teks = str(request.data.get("teks", "")).strip()[:1000]
    try:
        rating = min(max(int(request.data.get("rating", 3)), 1), 5)
    except (TypeError, ValueError):
        rating = 3
    if not teks:
        return Response({"detail": "Tulis contoh ulasan dulu."}, status=400)
    hasil = analisis_lengkap(teks, rating)
    hasil["kamus"] = analisis_kamus(teks, rating)
    hasil["teks_bersih"] = sentimen_ml.praproses(teks) if hasil["metode"] == "ml" else None
    hasil["kata_berpengaruh"] = sentimen_ml.kata_berpengaruh(teks, hasil["label"]) if hasil["metode"] == "ml" else []
    return Response(hasil)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def jelaskan(request):
    """Kenapa menu X (tidak) direkomendasikan pada cuaca & waktu tertentu: bukti + langkah CF."""
    try:
        menu_id = int(request.GET.get("menu", ""))
    except ValueError:
        return Response({"detail": "Pilih menu dulu."}, status=400)
    kondisi = request.GET.get("cuaca") or None
    if kondisi == "sekarang":
        kondisi = cuaca_terkini()["kondisi"]
    if kondisi not in LABEL_CUACA:
        kondisi = None
    waktu = request.GET.get("waktu")
    if waktu not in LABEL_WAKTU:
        waktu = periode_waktu()
    hasil = jelaskan_menu(menu_id, kondisi, waktu, timezone.localtime().hour)
    if hasil is None:
        return Response({"detail": "Menu tidak ditemukan atau tidak bisa direkomendasikan (habis / beralkohol)."}, status=404)
    return Response({"cuaca": kondisi, "waktu": waktu, **hasil})


@api_view(["GET"])
@permission_classes([IsAdminUser])
def uji_asisten(request):
    """Jalankan kasus uji asisten menu terhadap menu di database."""
    c = cuaca_terkini()
    sekarang = timezone.localtime()
    return Response(asisten_uji.jalankan(c["kondisi"] or "cerah", periode_waktu(sekarang), sekarang.hour))


@api_view(["POST"])
@permission_classes([IsAdminUser])
def coba_asisten(request):
    """Tampilkan apa yang dipahami asisten dari satu kalimat, dan menu yang dipilihnya."""
    pesan = str(request.data.get("pesan", "")).strip()[:300]
    if not pesan:
        return Response({"detail": "Tulis kalimat dulu."}, status=400)
    c = cuaca_terkini()
    sekarang = timezone.localtime()
    r = asisten.proses(pesan, kondisi=c["kondisi"], waktu=periode_waktu(sekarang), jam=sekarang.hour)
    p = r["_pemahaman"]
    indeks = asisten.indeks_terkini()
    return Response({
        "balasan": r["balasan"],
        "maksud": r["maksud"],
        "bahasa": p.bahasa,
        "grup": [{"ringkas": asisten.label_grup(g, p.bahasa == "en"), **g.ke_dict()} for g in p.grup],
        "harga": {"maks": max(p.harga_maks, 0), "min": p.harga_min, "murah": p.murah},
        "alergi": p.alergi,
        "koreksi": p.koreksi,
        "kata_asing": p.kata_asing,
        "menu_disebut": [indeks.menu[i].nama for i in p.menu_disebut if i in indeks.menu],
        "menu": [
            {"nama": indeks.menu[i].nama, "harga": indeks.menu[i].harga, "alasan": r["alasan"].get(i, ""),
             "kecocokan": r["kecocokan"].get(i)}
            for i in r["menu_ids"] if i in indeks.menu
        ],
        "waktu_ms": r["waktu_ms"],
    })
