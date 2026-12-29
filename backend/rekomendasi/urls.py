from django.urls import path
from rest_framework.routers import SimpleRouter

from . import lab_ai, views

router = SimpleRouter()
router.register("admin/aturan", views.AturanViewSet, basename="aturan")

urlpatterns = [
    path("cuaca/", views.cuaca),
    path("rekomendasi/", views.rekomendasi),
    path("rekomendasi/personal/", views.rekomendasi_personal),
    path("menu/<int:pk>/mirip/", views.menu_mirip),
    path("chat/", views.chat),
    path("ulasan/", views.kirim_ulasan),
    path("admin/rekomendasi/simulasi/", views.simulasi),
    path("admin/konfigurasi/cuaca/", views.konfigurasi_cuaca),
    path("admin/konfigurasi/cuaca/tes/", views.tes_cuaca),
    path("admin/konfigurasi/ai/", views.konfigurasi_ai),
    path("admin/konfigurasi/ai/tes/", views.tes_ai),
    path("admin/statistik-menu/", views.statistik_menu),
    path("admin/ulasan/", views.daftar_ulasan),
    path("admin/ulasan/<int:pk>/", views.hapus_ulasan),
    path("admin/lab-ai/", lab_ai.ringkasan),
    path("admin/lab-ai/sentimen/latih/", lab_ai.latih_sentimen),
    path("admin/lab-ai/sentimen/status/", lab_ai.status_latih),
    path("admin/lab-ai/sentimen/coba/", lab_ai.coba_sentimen),
    path("admin/lab-ai/jelaskan/", lab_ai.jelaskan),
    path("admin/lab-ai/asisten/", lab_ai.uji_asisten),
    path("admin/lab-ai/asisten/coba/", lab_ai.coba_asisten),
] + router.urls
