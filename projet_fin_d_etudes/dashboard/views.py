import csv
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Alerte, EcgSegment, Mesure, Patient
from .seuils import niveaux as niveaux_vitaux

PATIENT_DEFAUT = "pfe_dione_01"
MESURE_PERIMEE = timedelta(seconds=30)    # au-delà, la valeur n'est plus affichée comme « actuelle »
ECG_PERIME = timedelta(seconds=15)
LIBELLES = {"temperature": "Température", "bpm": "Fréquence cardiaque", "spo2": "SpO₂"}
UNITES = {"temperature": "°C", "bpm": "BPM", "spo2": "%"}


def _code(request):
    return request.GET.get("patient") or PATIENT_DEFAUT


def _message_alerte(a):
    if a.parametre == "ecg":
        return "Électrode ECG détachée (LO+ / LO−)"
    nom = LIBELLES.get(a.parametre, a.parametre)
    valeur = "" if a.valeur is None else f" : {a.valeur:g} {UNITES.get(a.parametre, '')}".rstrip()
    return f"{nom}{valeur} — {a.get_niveau_display().upper()}"


@login_required
def index(request):
    patients = Patient.objects.all()
    code = request.GET.get("patient")
    if not code:
        premier = patients.first()
        code = premier.code if premier else PATIENT_DEFAUT
    return render(request, "dashboard/index.html", {"patients": patients, "patient_actif": code})


@login_required
def historique(request):
    patients = Patient.objects.all()
    code = request.GET.get("patient")
    patient = patients.filter(code=code).first() if code else patients.first()
    contexte = {"patients": patients, "patient": patient, "mesures": [], "alertes": []}
    if patient:
        contexte["mesures"] = patient.mesures.all()[:200]
        contexte["alertes"] = patient.alertes.all()[:50]
    return render(request, "dashboard/historique.html", contexte)


@login_required
def export_csv(request, code):
    patient = get_object_or_404(Patient, code=code)

    def f(x, fmt="{:g}"):
        return "" if x is None else fmt.format(x).replace(".", ",")

    rep = HttpResponse(content_type="text/csv; charset=utf-8")
    rep["Content-Disposition"] = f'attachment; filename="mesures_{patient.code}.csv"'
    rep.write("﻿")   # pour qu'Excel lise bien les accents
    w = csv.writer(rep, delimiter=";")
    w.writerow(["Date et heure", "Température (°C)", "BPM", "SpO2 (%)"])
    for m in patient.mesures.order_by("horodatage"):
        w.writerow([m.horodatage.strftime("%d/%m/%Y %H:%M:%S"), f(m.temperature, "{:.1f}"), f(m.bpm), f(m.spo2)])
    return rep


@login_required
def api_etat(request):
    code = _code(request)
    patient = Patient.objects.filter(code=code).first()
    dernieres = list(Mesure.objects.filter(patient__code=code).order_by("-horodatage")[:20])
    dernieres.reverse()
    derniere = dernieres[-1] if dernieres else None
    recente = derniere is not None and timezone.now() - derniere.horodatage < MESURE_PERIMEE

    temp = derniere.temperature if recente else None
    bpm = derniere.bpm if recente else None
    spo2 = derniere.spo2 if recente else None
    n = niveaux_vitaux(temp, bpm, spo2)
    pire = "critique" if "critique" in n.values() else ("attention" if "attention" in n.values() else "normal")

    alertes = Alerte.objects.filter(patient__code=code, acquittee=False).order_by("-id")[:10]
    return JsonResponse({
        "patient": code,
        "statut": "en_ligne" if patient and patient.connecte else "hors_ligne",
        "actuel": {
            "temp": temp, "bpm": bpm, "spo2": spo2, "niveau": pire,
            "date": derniere.horodatage.astimezone().strftime("%H:%M:%S") if derniere else "--:--:--",
        },
        "historique": {
            "labels": [m.horodatage.astimezone().strftime("%H:%M:%S") for m in dernieres],
            "temp": [m.temperature for m in dernieres],
            "bpm": [m.bpm for m in dernieres],
            "spo2": [m.spo2 for m in dernieres],
        },
        "alertes": [{
            "id": a.id,
            "niveau": a.niveau,
            "message": _message_alerte(a),
            "date": a.horodatage.astimezone().strftime("%d/%m %H:%M:%S"),
        } for a in alertes],
    })


@login_required
def api_ecg(request):
    code = _code(request)
    segments = list(EcgSegment.objects.filter(patient__code=code).order_by("-horodatage")[:5])
    segments.reverse()
    dernier = segments[-1] if segments else None
    maintenant = timezone.now()
    alerte = Alerte.objects.filter(patient__code=code, parametre="ecg").order_by("-horodatage").first()
    detache = bool(alerte and maintenant - alerte.horodatage < ECG_PERIME
                   and (dernier is None or alerte.horodatage > dernier.horodatage))
    frais = dernier is not None and maintenant - dernier.horodatage < ECG_PERIME
    echantillons = [v for s in segments for v in s.valeurs][-750:] if frais and not detache else []
    return JsonResponse({"patient": code, "electrode_ok": not detache, "samples": echantillons})


@login_required
@require_POST
def acquitter_alerte(request, alerte_id):
    alerte = get_object_or_404(Alerte, id=alerte_id)
    alerte.acquittee = True
    alerte.save(update_fields=["acquittee"])
    return JsonResponse({"ok": True})