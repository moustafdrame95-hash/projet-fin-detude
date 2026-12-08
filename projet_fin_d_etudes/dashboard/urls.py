from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("dashboard/", views.index, name="dashboard"),
    path("historique/", views.historique, name="historique"),
    path("export/<str:code>/", views.export_csv, name="export_csv"),
    path("api/etat/", views.api_etat, name="api_etat"),
    path("api/ecg/", views.api_ecg, name="api_ecg"),
    path("api/alerte/<int:alerte_id>/acquitter/", views.acquitter_alerte, name="acquitter_alerte"),
]