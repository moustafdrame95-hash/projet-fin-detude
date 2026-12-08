"""Simule le boîtier ESP32 : envoie de fausses mesures sur le broker MQTT.

Utilisation (le serveur Django et 'python manage.py ecouter_mqtt' doivent tourner) :
    python simuler_esp32.py                 # envoie une mesure toutes les 3 secondes
    python simuler_esp32.py --anomalie      # envoie aussi des valeurs hors seuil (alertes)
Arrêt : Ctrl + C
"""
import argparse
import json
import math
import os
import random
import time

import paho.mqtt.client as mqtt

HOST = os.environ.get("MQTT_HOST", "172.20.10.3")
PORT = int(os.environ.get("MQTT_PORT", "1883"))
USER = os.environ.get("MQTT_USER", "")
PASSWORD = os.environ.get("MQTT_PASSWORD", "")


def segment_ecg(decalage, n=50, bpm=72):
    """50 points à 100 Hz d'un ECG fictif (valeurs brutes 0-4095 comme l'ADC de l'ESP32)."""
    periode = 6000 / bpm            # échantillons entre deux battements
    valeurs = []
    for i in range(n):
        phase = ((decalage + i) % periode) / periode
        v = 2000 + random.uniform(-15, 15)
        v += 120 * math.exp(-((phase - 0.20) / 0.05) ** 2)      # onde P/T douce
        v += 1100 * math.exp(-((phase - 0.45) / 0.010) ** 2)    # pic R
        v -= 250 * math.exp(-((phase - 0.42) / 0.012) ** 2)     # creux Q
        valeurs.append(int(v))
    return valeurs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--patient", default="patient01", help="code du patient (comme PATIENT dans le firmware)")
    ap.add_argument("--anomalie", action="store_true", help="envoie périodiquement des valeurs hors seuil")
    ap.add_argument("--pause", type=float, default=3.0, help="secondes entre deux envois")
    args = ap.parse_args()

    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:
        client = mqtt.Client()
    if USER:
        client.username_pw_set(USER, PASSWORD)
    base = f"hms/{args.patient}"
    client.will_set(f"{base}/statut", "hors_ligne", qos=1, retain=True)
    client.connect(HOST, PORT, 60)
    client.loop_start()
    client.publish(f"{base}/statut", "en_ligne", qos=1, retain=True)
    print(f"Simulation du {args.patient} sur {HOST}:{PORT} (Ctrl+C pour arrêter)")

    temp, bpm, spo2, n, decalage = 36.8, 74.0, 97.0, 0, 0
    try:
        while True:
            n += 1
            temp = min(37.3, max(36.3, temp + random.uniform(-0.1, 0.1)))
            bpm = min(95, max(62, bpm + random.uniform(-3, 3)))
            spo2 = min(99, max(95, spo2 + random.uniform(-0.8, 0.8)))
            t, b, s = round(temp, 1), round(bpm), round(spo2)
            if args.anomalie and n % 6 == 0:
                t, b, s = 38.9, 128, 89                      # valeurs critiques
            elif args.anomalie and n % 6 == 3:
                t, b, s = 37.8, 104, 93                      # valeurs d'attention
            msg = {"patient": args.patient, "temp": t, "bpm": b, "spo2": s}
            client.publish(f"{base}/vitals", json.dumps(msg))
            client.publish(f"{base}/ecg", json.dumps({"patient": args.patient, "valeurs": segment_ecg(decalage)}))
            decalage += 50
            print("envoyé :", msg)
            time.sleep(args.pause)
    except KeyboardInterrupt:
        client.publish(f"{base}/statut", "hors_ligne", qos=1, retain=True).wait_for_publish()
        client.loop_stop()
        client.disconnect()
        print("Simulation arrêtée.")


if __name__ == "__main__":
    main()
