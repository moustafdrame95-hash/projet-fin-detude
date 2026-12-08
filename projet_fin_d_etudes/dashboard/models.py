from datetime import timedelta

from django.db import models
from django.utils import timezone


class Patient(models.Model):
    code = models.CharField("Code (topic MQTT)", max_length=30, unique=True)
    nom = models.CharField(max_length=60, blank=True)
    prenom = models.CharField("Prénom", max_length=60, blank=True)
    chambre = models.CharField(max_length=20, blank=True)
    en_ligne = models.BooleanField("Statut MQTT en ligne", default=False)
    derniere_vue = models.DateTimeField("Dernier message reçu", null=True, blank=True)

    class Meta:
        ordering = ["code"]

    @property
    def nom_complet(self):
        return (self.prenom + " " + self.nom).strip() or self.code

    @property
    def connecte(self):
        """Vrai si le boîtier est en ligne et a envoyé un message il y a moins de 60 s."""
        if not self.en_ligne or not self.derniere_vue:
            return False
        return timezone.now() - self.derniere_vue < timedelta(seconds=60)

    def __str__(self):
        return self.nom_complet


class Mesure(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="mesures")
    horodatage = models.DateTimeField(auto_now_add=True)
    temperature = models.FloatField("Température (°C)", null=True, blank=True)
    bpm = models.IntegerField("Fréquence cardiaque (BPM)", null=True, blank=True)
    spo2 = models.FloatField("SpO₂ (%)", null=True, blank=True)

    class Meta:
        ordering = ["-horodatage"]
        indexes = [models.Index(fields=["patient", "-horodatage"])]

    def __str__(self):
        return f"{self.patient} – {self.horodatage:%d/%m/%Y %H:%M:%S}"


class EcgSegment(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="ecgs")
    horodatage = models.DateTimeField(auto_now_add=True)
    valeurs = models.JSONField(default=list)

    class Meta:
        ordering = ["-horodatage"]


class Alerte(models.Model):
    NIVEAUX = [("attention", "Attention"), ("critique", "Critique")]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="alertes")
    horodatage = models.DateTimeField(auto_now_add=True)
    parametre = models.CharField(max_length=20)
    niveau = models.CharField(max_length=10, choices=NIVEAUX)
    valeur = models.FloatField(null=True, blank=True)
    acquittee = models.BooleanField(default=False)

    class Meta:
        ordering = ["-horodatage"]

    def __str__(self):
        return f"{self.patient} – {self.parametre} {self.niveau}"
