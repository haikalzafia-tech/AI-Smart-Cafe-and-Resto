from django.apps import AppConfig


class RekomendasiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "rekomendasi"
    verbose_name = "Rekomendasi, Ulasan & AI"

    def ready(self):
        # PLG-06: model CBF dibangun ulang setiap kali data menu berubah
        from django.db.models.signals import post_delete, post_save

        from menu.models import Menu

        from .cbf import reset_model

        post_save.connect(reset_model, sender=Menu, dispatch_uid="cbf_reset_simpan")
        post_delete.connect(reset_model, sender=Menu, dispatch_uid="cbf_reset_hapus")
