from django.contrib import admin

from .models import Alerte, EcgSegment, Mesure, Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "prenom", "chambre", "en_ligne", "derniere_vue")
    search_fields = ("code", "nom", "prenom")


@admin.register(Mesure)
class MesureAdmin(admin.ModelAdmin):
    list_display = ("patient", "horodatage", "temperature", "bpm", "spo2")
    list_filter = ("patient",)


@admin.register(Alerte)
class AlerteAdmin(admin.ModelAdmin):
    list_display = ("patient", "horodatage", "parametre", "niveau", "valeur", "acquittee")
    list_filter = ("patient", "niveau", "acquittee")


admin.site.register(EcgSegment)
