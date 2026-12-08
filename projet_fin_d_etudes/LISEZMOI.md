# Suivi médical IoT – tableau de bord Django

## Démarrer (Windows)
1. Double-cliquez sur **`lancer.bat`** (la première fois, il crée l’environnement Python et installe
   Django et paho-mqtt : Internet requis).
2. Le navigateur s’ouvre sur http://127.0.0.1:8000. Connexion : **admin** / **admin1234**
   (à changer dans http://127.0.0.1:8000/admin/).
3. Une 2e fenêtre « Ecouteur MQTT » s’ouvre : elle doit rester ouverte, c’est elle qui reçoit les mesures.

## Tester sans l’ESP32
Double-cliquez sur **`simuler_esp32.bat`** : de fausses mesures (et des alertes) arrivent sur le tableau
de bord en quelques secondes.

## Brancher le vrai boîtier (Mosquitto local sur la VM Ubuntu)
Dans le firmware de l'ESP32 (`hms_final_v2.ino`) :
- `MQTT_HOST = "172.20.10.3"` : adresse de la VM (`hostname -I` dans la VM) ; `MQTT_USER = ""` (broker local sans compte) ;
- `PATIENT = "pfe_dione_01"` : ce code doit être **le même** que `MQTT_PATIENTS` dans `monprojet/settings.py`.
- Le PC (Django), la VM (Mosquitto) et l'ESP32 doivent être sur le **même réseau Wi-Fi**.
Côté Django, `MQTT['HOST']` vaut `172.20.10.3` par défaut (modifiable avec la variable d'environnement `MQTT_HOST`).
Pour un broker public (déconseillé pour des données médicales) : `MQTT_HOST=broker.hivemq.com`.

Topics utilisés : `hms/<PATIENT>/vitals`, `ecg`, `alerte`, `statut`.
L’ancien format `{bpm, spo2, ecg, temperature}` sur `hopital/<salle>/mesures` reste accepté.

## Contenu
- `dashboard/` : application (modèles, seuils d’alerte, écouteur MQTT, pages, API).
- `dashboard/management/commands/ecouter_mqtt.py` : écouteur MQTT (`python manage.py ecouter_mqtt`).
- `monprojet/settings.py` : configuration, dont le bloc `MQTT` (broker, patients).
- Autres commandes : `python manage.py test dashboard` (tests), `python manage.py creer_admin`.

## En cas de problème
- « Boîtier hors ligne » : l’ESP32 n’envoie rien (Wi-Fi, broker, code patient différent).
- Erreur au lancement après avoir déplacé le dossier : supprimez le dossier `venv` et relancez `lancer.bat`.
- Autre appareil du réseau : lancez avec la variable `ALLOWED_HOSTS=*` et `runserver 0.0.0.0:8000`.
