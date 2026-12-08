import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .management.commands.ecouter_mqtt import liste_topics
from .models import Alerte, EcgSegment, Mesure, Patient
from .mqtt_handler import traiter_message


class TraitementMqttTests(TestCase):
    def test_mesure_normale(self):
        traiter_message("hms/patient01/vitals", json.dumps({"temp": 36.8, "bpm": 75, "spo2": 97}).encode())
        m = Mesure.objects.get()
        self.assertEqual((m.temperature, m.bpm, m.spo2), (36.8, 75, 97))
        self.assertEqual(Alerte.objects.count(), 0)
        self.assertTrue(Patient.objects.get(code="patient01").en_ligne)

    def test_valeurs_nulles_acceptees(self):
        traiter_message("hms/patient01/vitals", '{"temp": 36.5, "bpm": null, "spo2": null}')
        m = Mesure.objects.get()
        self.assertIsNone(m.bpm)
        self.assertEqual(m.temperature, 36.5)

    def test_message_vide_ignore(self):
        traiter_message("hms/patient01/vitals", '{"temp": null, "bpm": null, "spo2": null}')
        self.assertEqual(Mesure.objects.count(), 0)
        self.assertTrue(Patient.objects.get(code="patient01").en_ligne)

    def test_alertes_et_anti_doublon(self):
        msg = json.dumps({"temp": 38.9, "bpm": 128, "spo2": 89})
        traiter_message("hms/patient01/vitals", msg)
        traiter_message("hms/patient01/vitals", msg)
        niveaux = {(a.parametre, a.niveau) for a in Alerte.objects.all()}
        self.assertEqual(niveaux, {("temperature", "critique"), ("bpm", "critique"), ("spo2", "critique")})
        self.assertEqual(Alerte.objects.count(), 3)   # pas de doublon

    def test_ecg_et_electrode(self):
        traiter_message("hms/patient01/ecg", json.dumps({"valeurs": [2000, 2100, 2500]}))
        self.assertEqual(EcgSegment.objects.get().valeurs, [2000.0, 2100.0, 2500.0])
        traiter_message("hms/patient01/alerte", json.dumps({"parametre": "ecg", "niveau": "critique", "valeur": 0}))
        self.assertTrue(Alerte.objects.filter(parametre="ecg").exists())

    def test_statut(self):
        traiter_message("hms/patient01/statut", b"en_ligne")
        self.assertTrue(Patient.objects.get().connecte)
        traiter_message("hms/patient01/statut", b"hors_ligne")
        self.assertFalse(Patient.objects.get().connecte)

    def test_ancien_format(self):
        traiter_message("hopital/salle1/mesures", json.dumps({"bpm": 78, "spo2": 96, "ecg": 1.25, "temperature": 37.1}))
        self.assertEqual(Mesure.objects.get().bpm, 78)
        self.assertEqual(Patient.objects.get().code, "salle1")

    def test_topics_invalides(self):
        self.assertIsNone(traiter_message("hms/p!/vitals", "{}"))
        self.assertIsNone(traiter_message("autre/chose", "{}"))
        self.assertEqual(Patient.objects.count(), 0)

    def test_liste_topics(self):
        t = [x[0] for x in liste_topics({"PATIENTS": ["a"], "LEGACY": True})]
        self.assertIn("hms/a/vitals", t)
        self.assertIn("hopital/+/mesures", t)


class PagesTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("soignant", password="x12345678")
        traiter_message("hms/patient01/statut", b"en_ligne")
        traiter_message("hms/patient01/vitals", json.dumps({"temp": 38.0, "bpm": 72, "spo2": 97}))
        traiter_message("hms/patient01/ecg", json.dumps({"valeurs": [2000, 2200, 1900]}))

    def test_login_obligatoire(self):
        for nom in ("dashboard", "api_etat", "api_ecg", "historique"):
            r = self.client.get(reverse(nom))
            self.assertEqual(r.status_code, 302)
            self.assertIn("/accounts/login/", r["Location"])

    def test_api_etat(self):
        self.client.force_login(self.user)
        d = self.client.get(reverse("api_etat"), {"patient": "patient01"}).json()
        self.assertEqual(d["statut"], "en_ligne")
        self.assertEqual(d["actuel"]["bpm"], 72)
        self.assertEqual(d["actuel"]["temp"], 38.0)
        self.assertEqual(len(d["historique"]["bpm"]), 1)
        self.assertEqual(d["alertes"][0]["niveau"], "attention")

    def test_api_ecg(self):
        self.client.force_login(self.user)
        d = self.client.get(reverse("api_ecg"), {"patient": "patient01"}).json()
        self.assertTrue(d["electrode_ok"])
        self.assertEqual(d["samples"], [2000.0, 2200.0, 1900.0])

    def test_api_sans_donnees(self):
        Patient.objects.all().delete()
        self.client.force_login(self.user)
        d = self.client.get(reverse("api_etat")).json()
        self.assertEqual(d["statut"], "hors_ligne")
        self.assertIsNone(d["actuel"]["bpm"])

    def test_pages_et_export(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        r = self.client.get(reverse("historique"))
        self.assertContains(r, "38,0")
        csv = self.client.get(reverse("export_csv", args=["patient01"]))
        self.assertEqual(csv.status_code, 200)
        self.assertIn("38,0", csv.content.decode("utf-8-sig"))

    def test_acquitter(self):
        self.client.force_login(self.user)
        a = Alerte.objects.first()
        url = reverse("acquitter_alerte", args=[a.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 200)
        a.refresh_from_db()
        self.assertTrue(a.acquittee)
