@echo off
chcp 65001 >nul
cd /d "%~dp0"
call venv\Scripts\activate.bat
echo Simulation du boitier ESP32 ^(Ctrl+C pour arreter^)
python simuler_esp32.py --anomalie %*
pause
