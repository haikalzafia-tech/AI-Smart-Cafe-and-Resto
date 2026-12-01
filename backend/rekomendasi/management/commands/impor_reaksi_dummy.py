"""Memasukkan data like/dislike SIMULASI ke database, supaya fitur CBF bisa didemokan.

    python manage.py impor_reaksi_dummy                 # impor evaluasi/data/interaksi_dummy.csv
    python manage.py impor_reaksi_dummy --hapus         # hapus semua data dummy (pemilih diawali "dummy-")

Data dummy ditandai dengan pemilih berawalan "dummy-" sehingga mudah dipisahkan dari data asli.
"""

import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from menu.models import Menu, Reaksi

FILE_BAWAAN = Path(settings.BASE_DIR) / "evaluasi" / "data" / "interaksi_dummy.csv"


class Command(BaseCommand):
    help = "Impor / hapus data like-dislike simulasi (pemilih 'dummy-...')."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(FILE_BAWAAN))
        parser.add_argument("--hapus", action="store_true", help="hapus data dummy saja")

    def handle(self, *args, **opts):
        terhapus, _ = Reaksi.objects.filter(pemilih__startswith="dummy-").delete()
        if opts["hapus"]:
            self.stdout.write(self.style.SUCCESS(f"{terhapus} reaksi dummy dihapus."))
            return

        path = Path(opts["file"])
        if not path.exists():
            raise CommandError(f"{path} tidak ada. Jalankan dulu: python evaluasi/buat_dataset_dummy.py")
        peta = {m.nama: m for m in Menu.objects.all()}
        baru, lewati = [], 0
        with path.open(encoding="utf-8") as f:
            for b in csv.DictReader(f):
                menu = peta.get(b["menu"])
                if menu is None or not b["pemilih"].startswith("dummy-"):
                    lewati += 1
                    continue
                baru.append(Reaksi(menu=menu, pemilih=b["pemilih"], nilai=int(b["nilai"]), meja=int(b["meja"] or 0) or None,
                                   cuaca=b.get("cuaca", ""), periode=b.get("periode", "")))
        Reaksi.objects.bulk_create(baru, ignore_conflicts=True)
        self.stdout.write(self.style.SUCCESS(
            f"{len(baru)} reaksi dummy dimasukkan ({lewati} baris dilewati). Jalankan --hapus untuk membersihkan."
        ))
