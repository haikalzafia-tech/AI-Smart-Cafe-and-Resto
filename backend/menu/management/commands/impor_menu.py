import json
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction

from menu.alergen import deteksi_alergen
from menu.models import Menu

FOLDER_DATA = Path(__file__).resolve().parents[2] / "data"


class Command(BaseCommand):
    help = ("Masukkan / perbarui data menu dan foto dari folder data (aman dijalankan berulang kali). "
            "Pakai --hapus-lama untuk menghapus menu yang sudah tidak ada di buku menu.")

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(FOLDER_DATA / "menu_treehouse.json"))
        parser.add_argument("--hapus-lama", action="store_true",
                            help="Hapus menu di database yang tidak ada di file (beserta like/dislike-nya).")

    @transaction.atomic
    def handle(self, *args, **opts):
        data = json.loads(Path(opts["file"]).read_text(encoding="utf-8"))
        baru = foto_baru = ganti_nama = 0
        nama_file = set()
        for item in data:
            nama = item.pop("nama")
            nama_lama = item.pop("nama_lama", None)
            file_foto = item.pop("foto", None)
            nama_file.add(nama)

            # menu yang hanya berganti nama (contoh "Seafood Sambal Noodle" → "Seafood Sambal Indomie Goreng"):
            # baris lamanya dipakai lagi supaya foto, like/dislike, dan riwayatnya tidak hilang
            if nama_lama and not Menu.objects.filter(nama=nama).exists():
                ganti_nama += Menu.objects.filter(nama=nama_lama).update(nama=nama)

            sebelum = Menu.objects.filter(nama=nama).first()
            alergen_otomatis_lama = (sebelum is not None and sorted(sebelum.alergen or [])
                                     == sorted(deteksi_alergen(nama_lama or nama, sebelum.deskripsi, sebelum.tag)))
            # tersedia & foto yang sudah diganti admin tidak ditimpa; best_seller ikut buku menu terbaru
            menu, dibuat = Menu.objects.update_or_create(nama=nama, defaults=item)
            baru += dibuat
            # alergen dideteksi otomatis untuk menu baru, atau saat deskripsi berubah dan admin belum mengoreksinya
            if "alergen" not in item and (dibuat or alergen_otomatis_lama):
                menu.alergen = deteksi_alergen(nama, menu.deskripsi, menu.tag)
                menu.save(update_fields=["alergen"])
            path = FOLDER_DATA / "foto" / file_foto if file_foto else None
            if path and path.exists() and not menu.foto:
                with path.open("rb") as f:
                    menu.foto.save(file_foto, File(f), save=True)
                foto_baru += 1

        pesan = f"Selesai: {len(data)} menu ({baru} baru, {ganti_nama} ganti nama), {foto_baru} foto ditambahkan."
        sisa = Menu.objects.exclude(nama__in=nama_file)
        if opts["hapus_lama"] and sisa.exists():
            daftar = ", ".join(sisa.values_list("nama", flat=True))
            jumlah = sisa.count()
            sisa.delete()
            pesan += f" {jumlah} menu lama dihapus: {daftar}."
        elif sisa.exists():
            pesan += (f" Ada {sisa.count()} menu di database yang tidak ada di file "
                      f"(jalankan lagi dengan --hapus-lama untuk menghapusnya).")
        self.stdout.write(self.style.SUCCESS(pesan))
