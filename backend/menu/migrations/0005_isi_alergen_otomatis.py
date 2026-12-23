"""Isi alergen menu yang sudah ada secara otomatis dari nama, deskripsi, dan tag (bisa dikoreksi admin)."""

from django.db import migrations


def isi_alergen(apps, schema_editor):
    from menu.alergen import deteksi_alergen

    Menu = apps.get_model("menu", "Menu")
    for m in Menu.objects.all():
        if not m.alergen:
            m.alergen = deteksi_alergen(m.nama, m.deskripsi, m.tag)
            m.save(update_fields=["alergen"])


class Migration(migrations.Migration):
    dependencies = [("menu", "0004_menu_alergen")]

    operations = [migrations.RunPython(isi_alergen, migrations.RunPython.noop)]
