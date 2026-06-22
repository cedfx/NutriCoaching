import os
import shutil

# Configuration
SOURCE_DIR = "."  # Racine du projet
DEST_DIR = "ngrok_share"
# Liste des fichiers/dossiers à NE JAMAIS copier
EXCLUDE = {'.env', '.git', 'database.db', '__pycache__', 'prepare_ngrok.py', 'ngrok_share'}

def prepare_share():
    # 1. Création ou nettoyage du dossier de partage
    if os.path.exists(DEST_DIR):
        shutil.rmtree(DEST_DIR)
    os.makedirs(DEST_DIR)
    
    # 2. Copie récursive
    for item in os.listdir(SOURCE_DIR):
        if item in EXCLUDE:
            continue
            
        s = os.path.join(SOURCE_DIR, item)
        d = os.path.join(DEST_DIR, item)
        
        try:
            if os.path.isdir(s):
                shutil.copytree(s, d, ignore=shutil.ignore_patterns(*EXCLUDE))
            else:
                shutil.copy2(s, d)
        except Exception as e:
            print(f"Erreur lors de la copie de {item}: {e}")

    print(f"Dossier {DEST_DIR} prêt. Sécurité appliquée.")

if __name__ == "__main__":
    prepare_share()