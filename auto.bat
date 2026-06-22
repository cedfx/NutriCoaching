@echo off
title Lancement windows de Nutricoach
echo ===================================================
echo   LANCEMENT DU SYSTEME NUTRICOACH
echo ===================================================
echo.

:: 1. Deplacement dans le dossier du projet
cd /d "P:\NutriCoaching"

:: 2. Activation de l'environnement virtuel et lancement du script
echo [Systeme] Initialisation de l'environnement Python...
call .venv\Scripts\activate.bat && python dyson_cardio_auto.py

echo.
echo [Systeme] Programme arrete.
pause