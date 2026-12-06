"""Ekspor like/dislike ASLI dari aplikasi ke CSV untuk dievaluasi (data dummy tidak ikut).

    python manage.py ekspor_reaksi
    python evaluasi/evaluasi_cbf.py --data evaluasi/data/reaksi_asli.csv
"""

import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from menu.models import Reaksi

FILE_BAWAAN = Path(settings.BASE_DIR) / "evaluasi" / "data" / "reaksi_asli.csv"


class Command(BaseCommand):
    help = "Ekspor reaksi asli pelanggan ke CSV (format sama dengan data dummy)."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(FILE_BAWAAN))

    def handle(self, *args, **opts):
        path = Path(opts["file"])
        path.parent.mkdir(parents=True, exist_ok=True)
        data = Reaksi.objects.exclude(pemilih__startswith="dummy-").select_related("menu").order_by("pemilih", "id")
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["pemilih", "persona", "menu", "nilai", "cuaca", "periode", "meja"])
            for r in data:
                w.writerow([r.pemilih, "", r.menu.nama, r.nilai, r.cuaca, r.periode, r.meja or ""])
        pelanggan = data.values("pemilih").distinct().count()
        self.stdout.write(self.style.SUCCESS(f"{data.count()} reaksi dari {pelanggan} pelanggan -> {path}"))
