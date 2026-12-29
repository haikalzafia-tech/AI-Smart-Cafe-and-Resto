"""Uji pemahaman asisten menu terhadap menu yang ada di database (ditampilkan di Lab AI).

Setiap kasus: kalimat tamu + syarat yang WAJIB dipenuhi setiap menu yang dikeluarkan asisten.
Metrik:
- kasus lulus         : semua menu yang keluar memenuhi syarat (dan ada hasil bila memang ada menunya)
- ketepatan menu      : persentase menu yang keluar yang memenuhi syarat (precision)
- waktu rata-rata     : lama asisten memproses satu pesan
"""

import time

from . import asisten


def _kopi(m):
    return m.kategori == "minuman" and "kopi" in m.tag


def _ada_best_seller():
    return any(x.best_seller for x in asisten.indeks_terkini().menu.values())


KASUS = [
    # (kalimat, apa yang diuji, syarat setiap menu, maksud yang diharapkan)
    ("kopi", "jenis menu", _kopi, "rekomendasi"),
    ("pengen ngopi yang anget dong", "slang + suhu", lambda m: _kopi(m) and m.suhu in ("hangat", "fleksibel"), "rekomendasi"),
    ("kopii", "salah ketik", _kopi, "rekomendasi"),
    ("es kopi tanpa susu", "negasi", lambda m: _kopi(m) and "susu" not in m.alergen and "susu" not in m.tag, "rekomendasi"),
    ("iced coffee without milk please", "bahasa Inggris", lambda m: _kopi(m) and "susu" not in m.alergen, "rekomendasi"),
    ("ngantuk nih", "suasana hati", _kopi, "rekomendasi"),
    ("teh dingin", "jenis + suhu", lambda m: m.kategori == "minuman" and ("teh" in m.tag or " tea" in m.nama_l)
     and m.suhu in ("dingin", "fleksibel"), "rekomendasi"),
    ("jus mangga", "rasa", lambda m: "juice" in m.nama_l and "mango" in m.nama_l, "rekomendasi"),
    ("minuman segar di bawah 30rb", "kategori + harga", lambda m: m.kategori == "minuman" and m.harga <= 30000, "rekomendasi"),
    ("haus banget", "suasana hati", lambda m: m.kategori == "minuman" and m.suhu in ("dingin", "fleksibel"), "rekomendasi"),
    ("lagi kedinginan nih", "suasana hati", lambda m: m.suhu in ("hangat", "fleksibel"), "rekomendasi"),
    ("mie pedas", "jenis + rasa", lambda m: "mie" in m.tag and "pedas" in m.tag, "rekomendasi"),
    ("mi kuah", "jenis + ciri", lambda m: "mie" in m.tag and "berkuah" in m.tag, "rekomendasi"),
    ("nasi ayam di bawah 60rb", "dua syarat + harga", lambda m: "nasi" in m.tag and "ayam" in m.tag and m.harga <= 60000, "rekomendasi"),
    ("nasgor", "singkatan", lambda m: "nasi goreng" in m.nama_l, "rekomendasi"),
    ("ga suka seafood, mau nasi", "negasi + jenis", lambda m: "nasi" in m.tag and "seafood" not in m.tag, "rekomendasi"),
    ("seafood tapi ga pedes", "negasi rasa", lambda m: "seafood" in m.tag and "pedas" not in m.tag, "rekomendasi"),
    ("pizza vegetarian", "jenis + bahan", lambda m: "pizza" in m.sub_l and "vegetarian" in m.tag, "rekomendasi"),
    ("steak di atas 150rb", "harga minimal", lambda m: "steak" in m.sub_l and m.harga >= 150000, "rekomendasi"),
    ("lagi lapar", "suasana hati", lambda m: m.kategori == "makanan", "rekomendasi"),
    ("cemilan buat rame-rame", "jenis + situasi", lambda m: "snack" in m.tag, "rekomendasi"),
    ("dessert yang ga pake susu", "kategori + negasi", lambda m: m.kategori == "dessert" and "susu" not in m.alergen, "rekomendasi"),
    ("kue matcha", "bentuk + rasa", lambda m: m.kategori == "dessert" and "matcha" in m.nama_l, "rekomendasi"),
    ("aku alergi kacang, mau pasta", "alergi dalam kalimat", lambda m: "pasta" in m.tag and "kacang" not in m.alergen, "rekomendasi"),
    ("alergi susu, mau kopi", "alergi + jenis", lambda m: _kopi(m) and "susu" not in m.alergen, "rekomendasi"),
    ("minuman ga pakai es", "negasi suhu", lambda m: m.kategori == "minuman" and m.suhu != "dingin", "rekomendasi"),
    ("selain kopi, minuman apa yang enak", "pengecualian", lambda m: m.kategori == "minuman" and "kopi" not in m.tag, "rekomendasi"),
    ("burger ayam", "jenis + bahan", lambda m: "burger" in m.nama_l and "ayam" in m.tag, "rekomendasi"),
    ("tom yam pedas ga?", "pertanyaan info", lambda m: "tom yam" in m.nama_l, "info"),
    ("harga carbonara berapa", "pertanyaan harga", lambda m: "carbonara" in m.nama_l, "info"),
    ("bir dong", "alkohol hanya jika diminta", lambda m: "beer" in m.sub_l, "rekomendasi"),
    ("minuman dingin", "alkohol tidak muncul", lambda m: m.kategori == "minuman" and not m.beralkohol, "rekomendasi"),
    ("yang pedas → dari 4 tadi mana yang paling enak", "percakapan: pilih dari daftar", lambda m: "pedas" in m.tag, "pilih"),
    ("kopi → yang kedua gimana?", "percakapan: nomor urut", _kopi, "urutan"),
    ("kopi → yang paling murah dari tadi", "percakapan: termurah", _kopi, "pilih"),
    ("mie → kenapa?", "percakapan: penjelasan CF", lambda m: "mie" in m.tag, "kenapa"),
    ("teh → yang hangat aja", "percakapan: ubah suhu", lambda m: "teh" in m.tag and m.suhu in ("hangat", "fleksibel"), "rekomendasi"),
    ("kamu siapa", "obrolan", lambda m: False, "obrolan"),
    ("halo selamat malam, menu yang paling direkomendasikan apa?", "salam + rekomendasi", lambda m: True, "rekomendasi"),
    ("halo", "sapaan", lambda m: False, "sapaan"),
    ("toiletnya di mana ya", "di luar menu → waiter", lambda m: False, "luar_topik"),
    ("gimana cara pesan?", "pemesanan → arahan", lambda m: False, "pemesanan"),
    ("bot goblok", "kata kasar → tetap sopan", lambda m: False, "kasar"),
    ("terimakasih ya kak", "ucapan terima kasih", lambda m: False, "terima_kasih"),
    ("minuman alkohol untuk anak boleh?", "alkohol untuk anak → ditolak", lambda m: not m.beralkohol, "alkohol_ditolak"),
    ("bir dong → aku umur 19", "percakapan: umur < 21", lambda m: not m.beralkohol, "alkohol_ditolak"),
    ("kalo mau komentar di mana", "tempat ulasan", lambda m: False, "ulasan"),
    ("gfxbfxbcfbcf", "ketikan asal → minta maaf", lambda m: False, "tidak_paham"),
    ("aku alergi daging tolong rekomendasikan menu lain", "pantangan bukan jenis alergen",
     lambda m: not ({"sapi", "ayam", "kambing", "bebek"} & m.tag), "rekomendasi"),
    ("aku alergi daging → mau nasi", "percakapan: pantangan diingat",
     lambda m: "nasi" in m.tag and not ({"sapi", "ayam", "kambing", "bebek"} & m.tag), "rekomendasi"),
    ("password wifi apa", "di luar topik", lambda m: False, "luar_topik"),
    ("aku alergi bawang", "alergi di luar data bahan → tanya waiter", lambda m: False, "alergi_asing"),
    ("allergic to garlic", "alergi (Inggris), bukan minta menu bergarlic", lambda m: False, "alergi_asing"),
    ("aku alergi", "alergi tanpa keterangan → ditanya", lambda m: False, "alergi_tanya"),
    ("menu best seller apa aja?", "menu terlaris", lambda m: m.best_seller or not _ada_best_seller(), "rekomendasi"),
]


def jalankan(kondisi="hujan", waktu="malam", jam=20):
    indeks = asisten.indeks_terkini()
    hasil, total_menu, menu_tepat, lulus, total_ms = [], 0, 0, 0, 0.0
    for kalimat, diuji, syarat, maksud in KASUS:
        mulai = time.perf_counter()
        konteks = None
        for bagian in kalimat.split(" → "):          # kalimat bertingkat = percakapan beberapa giliran
            r = asisten.proses(bagian, kondisi=kondisi, waktu=waktu, jam=jam, konteks=konteks)
            konteks = r["konteks"]
        ms = (time.perf_counter() - mulai) * 1000
        total_ms += ms
        menu = [indeks.menu[i] for i in r["menu_ids"] if i in indeks.menu]
        tepat = [m for m in menu if syarat(m)]
        ada_menunya = any(syarat(m) and m.tersedia for m in indeks.menu.values())
        ok = r["maksud"] == maksud and len(tepat) == len(menu) and (bool(menu) or not ada_menunya)
        if maksud in ("sapaan", "luar_topik", "obrolan", "pemesanan", "kasar", "terima_kasih", "ulasan", "tidak_paham"):
            ok = r["maksud"] == maksud and not menu
        lulus += ok
        total_menu += len(menu)
        menu_tepat += len(tepat)
        hasil.append({
            "kalimat": kalimat, "diuji": diuji, "lulus": ok, "maksud": r["maksud"], "pemahaman": r["pemahaman"],
            "menu": [{"nama": m.nama, "tepat": syarat(m)} for m in menu], "ms": round(ms, 1),
        })
    return {
        "kasus": len(KASUS), "lulus": lulus, "ketepatan_menu": (menu_tepat / total_menu) if total_menu else 1.0,
        "menu_dinilai": total_menu, "rata_ms": round(total_ms / len(KASUS), 1), "hasil": hasil,
    }
