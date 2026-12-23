from django.core.management.base import BaseCommand, CommandError

from rekomendasi import sentimen_ml
from rekomendasi.models import Ulasan
from rekomendasi.sentimen import analisis_lengkap


class Command(BaseCommand):
    help = (
        "Latih model sentimen ulasan (Sastrawi + TF-IDF + Naive Bayes/Logistic Regression) dari dataset SmSA, "
        "tampilkan metriknya, lalu analisis ulang semua ulasan."
    )

    def add_arguments(self, parser):
        parser.add_argument("--data-latih", help="TSV sendiri: teks<TAB>positive|neutral|negative")
        parser.add_argument("--data-uji", help="TSV data uji dengan format yang sama")

    def handle(self, *args, **opts):
        if bool(opts["data_latih"]) != bool(opts["data_uji"]):
            raise CommandError("--data-latih dan --data-uji harus diisi bersama.")
        try:
            hasil = sentimen_ml.latih(opts["data_latih"], opts["data_uji"], log=self.stdout.write)
        except Exception as e:
            raise CommandError(f"Gagal melatih: {e}") from e

        self.stdout.write("")
        self.stdout.write(f"Dataset   : {hasil['data']['sumber']} – {hasil['data']['latih']} latih, {hasil['data']['uji']} uji")
        self.stdout.write(f"Fitur     : {hasil['fitur']['jenis']} ({hasil['fitur']['jumlah']} fitur)")
        self.stdout.write(f"Dipakai   : {hasil['model']}")
        self.stdout.write("")
        self.stdout.write(f"{'Metode':38} {'Akurasi':>8} {'F1 makro':>9} {'Recall neg':>11}")
        for p in hasil["pembanding"]:
            self.stdout.write(f"{p['metode']:38} {p['akurasi']:>8.3f} {p['f1_makro']:>9.3f} {p['recall_negatif']:>11.3f}")
        self.stdout.write("")
        self.stdout.write("Confusion matrix (baris = label asli, kolom = tebakan) – negatif, netral, positif:")
        for kelas, baris in zip(hasil["kelas"], hasil["metrik"]["confusion"]):
            self.stdout.write(f"  {kelas:8} {baris}")

        n = 0
        for u in Ulasan.objects.all():
            h = analisis_lengkap(u.komentar, u.rating)
            Ulasan.objects.filter(pk=u.pk).update(
                sentimen=h["label"], metode_sentimen=h["metode"], keyakinan=h["keyakinan"], topik=h["topik"]
            )
            n += 1
        self.stdout.write(self.style.SUCCESS(f"\nSelesai. {n} ulasan dianalisis ulang dengan model baru."))
