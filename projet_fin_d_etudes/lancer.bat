@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Suivi medical IoT
if not exist venv\Scripts\python.exe (
  echo Creation de l'environnement Python ^(une seule fois, Internet requis^)...
  python -m venv venv || py -3 -m venv venv
)
call venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt
python manage.py migrate
python manage.py creer_admin
start "Ecouteur MQTT" cmd /k "cd /d %~dp0 && call venv\Scripts\activate.bat && python manage.py ecouter_mqtt"
start "" http://127.0.0.1:8000
echo.
echo Tableau de bord : http://127.0.0.1:8000   ^(Ctrl+C pour arreter^)
python manage.py runserver 127.0.0.1:8000
pause
