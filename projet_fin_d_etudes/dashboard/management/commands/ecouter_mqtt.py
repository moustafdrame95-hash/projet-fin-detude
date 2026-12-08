import logging

import paho.mqtt.client as mqtt
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections

from dashboard.mqtt_handler import traiter_message

log = logging.getLogger(__name__)


def liste_topics(cfg):
    topics = []
    codes = cfg.get("PATIENTS") or ["+"]
    for code in codes:
        topics += [(f"hms/{code}/vitals", 0), (f"hms/{code}/ecg", 0),
                   (f"hms/{code}/alerte", 1), (f"hms/{code}/statut", 1)]
    if cfg.get("LEGACY"):
        topics += [("hopital/+/mesures", 0), ("hopital/+/capteurs", 0)]
    return topics


class Command(BaseCommand):
    help = "Écoute le broker MQTT et enregistre les mesures des patients en base de données"

    def handle(self, *args, **options):
        cfg = settings.MQTT
        topics = liste_topics(cfg)

        def on_connect(client, userdata, flags, reason_code, properties=None):
            if reason_code == 0:
                self.stdout.write(self.style.SUCCESS("Connecté au broker MQTT."))
                client.subscribe(topics)
                for t, _ in topics:
                    self.stdout.write(f"  abonné à {t}")
            else:
                self.stdout.write(self.style.ERROR(f"Connexion refusée : {reason_code}"))

        def on_disconnect(client, userdata, *args):
            self.stdout.write(self.style.WARNING("Déconnecté du broker, nouvelle tentative..."))

        def on_message(client, userdata, msg):
            close_old_connections()
            try:
                resume = traiter_message(msg.topic, msg.payload)
                if resume:
                    self.stdout.write(self.style.SUCCESS(resume))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Message ignoré ({msg.topic}) : {e}"))

        try:   # paho-mqtt 2.x
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="")
        except AttributeError:   # paho-mqtt 1.x
            client = mqtt.Client()
        if cfg["USER"]:
            client.username_pw_set(cfg["USER"], cfg["PASSWORD"])
        client.on_connect = on_connect
        client.on_disconnect = on_disconnect
        client.on_message = on_message
        client.reconnect_delay_set(min_delay=1, max_delay=30)

        self.stdout.write(f"Connexion au broker {cfg['HOST']}:{cfg['PORT']}...")
        try:
            client.connect(cfg["HOST"], cfg["PORT"], keepalive=60)
        except OSError as e:
            self.stdout.write(self.style.ERROR(
                f"Impossible de joindre le broker ({e}). Vérifiez Internet / l'adresse dans settings.py."))
            return
        try:
            client.loop_forever(retry_first_connection=True)
        except KeyboardInterrupt:
            self.stdout.write("Arrêt de l'écouteur.")
