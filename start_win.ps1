# 1. Nettoyage du répertoire temporaire Windows
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue C:\tmp\NutriCoaching_local

# 2. Création du dossier et copie (Le sytème Windows gère nativement les fichiers cachés comme .env)
New-Item -ItemType Directory -Force -Path C:\tmp\NutriCoaching_local
Copy-Item -Recurse -Force P:\NutriCoaching\* C:\tmp\NutriCoaching_local\

# 3. Placement et Lancement de Docker
cd C:\tmp\NutriCoaching_local
docker compose down
docker compose up --build