# Utilisation de l'image Linux Debian optimisée pour Python 3.12
FROM python:3.12-slim

# Définition du dossier de travail à l'intérieur du conteneur
WORKDIR /app

# Installation des dépendances système de base
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copie et installation des dépendances Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copie du dossier src
COPY src/ ./src/

# Exposition du port de Streamlit
EXPOSE 8501

# Commande de démarrage de l'application avec support du Reverse Proxy et sous-chemin
CMD ["streamlit", "run", "src/app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.baseUrlPath=nutricoach", \
     "--server.enableCORS=false", \
     "--server.enableXsrfProtection=false"]