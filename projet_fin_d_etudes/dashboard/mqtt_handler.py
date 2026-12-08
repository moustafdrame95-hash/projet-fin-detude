"""Traitement des messages MQTT reçus du boîtier (ESP32) et enregistrement en base.

Topics publiés par l'ESP32 :
  hms/<PATIENT>/vitals  {"patient":"..","temp":36.8|null,"bpm":75|null,"spo2":97|null}
  hms/<PATIENT>/ecg     {"patient":"..","valeurs":[2000, 2010, ...]}
  hms/<PATIENT>/alerte  {"patient":"..","parametre":"temperature|bpm|spo2|ecg","niveau":"attention|critique","valeur":..}
  hms/<PATIENT>/statut  en_ligne | hors_ligne
Ancien format accepté : hopital/<salle>/mesures  {"bpm":..,"spo2":..,"ecg":..,"temperature":..}
"""
import json
import re
from datetime import timedelta

from django.utils import timezone

from .models import Alerte, EcgSegment, Mesure, Patient
from .seuils import evaluer

TOPIC_HMS = re.compile(r"^hms/([A-Za-z0-9_\-]{1,30})/(vitals|ecg|alerte|statut)$")
TOPIC_ANCIEN = re.compile(r"^hopital/([A-Za-z0-9_\-]{1,30})/(mesures|capteurs)$")
FENETRE_DOUBLON = timedelta(seconds=60)   # une même alerte non acquittée n'est pas répétée pendant 60 s
SEGMENTS_ECG_MAX = 300                    # segments ECG conservés par patient


def _texte(payload):
    if isinstance(payload, (bytes, bytearray)):
        return payload.decode("utf-8", errors="ignore").strip()
    return str(payload).strip()


def _objet_json(texte):
    try:
        d = json.loads(texte)
    except (ValueError, TypeError):
        return None
    return d if isinstance(d, dict) else None


def _nombre(v):
    """Nombre fini ou None (refuse null, texte, booléens, NaN)."""
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and abs(x) != float("inf") else None


def _patient(code, en_ligne=None):
    p, _ = Patient.objects.get_or_create(code=code, defaults={"nom": code})
    p.derniere_vue = timezone.now()
    if en_ligne is not None:
        p.en_ligne = en_ligne
    p.save(update_fields=["derniere_vue", "en_ligne"])
    return p


def _alerte(patient, parametre, niveau, valeur):
    """Crée une alerte, sauf si la même est déjà active (non acquittée) depuis moins de 60 s."""
    if niveau not in ("attention", "critique"):
        niveau = "attention"
    parametre = (parametre or "inconnu")[:20]
    limite = timezone.now() - FENETRE_DOUBLON
    if Alerte.objects.filter(patient=patient, parametre=parametre, niveau=niveau,
                             acquittee=False, horodatage__gte=limite).exists():
        return None
    return Alerte.objects.create(patient=patient, parametre=parametre, niveau=niveau, valeur=valeur)


def _enregistrer_mesure(patient, temp, bpm, spo2):
    if temp is None and bpm is None and spo2 is None:
        return None                                   # message sans aucune valeur : ignoré
    Mesure.objects.create(
        patient=patient,
        temperature=temp,
        bpm=int(round(bpm)) if bpm is not None else None,
        spo2=spo2,
    )
    for parametre, niveau, valeur in evaluer(temp, bpm, spo2):
        _alerte(patient, parametre, niveau, valeur)
    return f"{patient.code} : T={temp} BPM={bpm} SpO2={spo2}"


def traiter_message(topic, payload):
    """Traite un message MQTT. Retourne un court résumé (texte) ou None si rien n'a été enregistré."""
    texte = _texte(payload)

    m = TOPIC_HMS.match(topic or "")
    if m:
        code, suffixe = m.groups()
        if suffixe == "statut":
            _patient(code, en_ligne=(texte == "en_ligne"))
            return f"{code} : {texte}"
        d = _objet_json(texte)
        if d is None:
            return None
        patient = _patient(code, en_ligne=True)
        if suffixe == "vitals":
            return _enregistrer_mesure(patient, _nombre(d.get("temp", d.get("temperature"))),
                                       _nombre(d.get("bpm")), _nombre(d.get("spo2")))
        if suffixe == "ecg":
            brut = d.get("valeurs", d.get("samples"))
            if not isinstance(brut, list):
                return None
            valeurs = [x for x in (_nombre(v) for v in brut) if x is not None]
            if not valeurs:
                return None
            EcgSegment.objects.create(patient=patient, valeurs=valeurs)
            anciens = list(EcgSegment.objects.filter(patient=patient)
                           .order_by("-horodatage").values_list("id", flat=True)[SEGMENTS_ECG_MAX:])
            if anciens:
                EcgSegment.objects.filter(id__in=anciens).delete()
            return f"{code} : ECG {len(valeurs)} points"
        if suffixe == "alerte":
            a = _alerte(patient, str(d.get("parametre", "")), str(d.get("niveau", "attention")),
                        _nombre(d.get("valeur")))
            return f"{code} : alerte {d.get('parametre')} {d.get('niveau')}" if a else None
        return None

    m = TOPIC_ANCIEN.match(topic or "")
    if m:
        salle = m.group(1)
        d = _objet_json(texte)
        if d is None:
            return None
        patient = _patient(salle, en_ligne=True)
        return _enregistrer_mesure(patient, _nombre(d.get("temperature", d.get("temp"))),
                                   _nombre(d.get("bpm")), _nombre(d.get("spo2")))
    return None
