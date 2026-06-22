import os
import requests
from datetime import datetime, date
import sys

# Permet d'importer database.py situé dans le dossier parent
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database as db

# Récupération des clés d'API depuis l'environnement Docker / .env
FS_CLIENT_ID = os.getenv("FATSECRET_CLIENT_ID")
FS_CLIENT_SECRET = os.getenv("FATSECRET_CLIENT_SECRET")

def obtenir_token_oauth2():
    """Génère un token d'accès temporaire via OAuth 2.0."""
    if not FS_CLIENT_ID or not FS_CLIENT_SECRET:
        print("[FatSecret] Clés API manquantes dans le fichier .env")
        return None
        
    url = "https://oauth.fatsecret.com/connect/token"
    data = {
        "grant_type": "client_credentials",
        "scope": "basic"
    }
    try:
        response = requests.post(url, auth=(FS_CLIENT_ID, FS_CLIENT_SECRET), data=data, timeout=10)
        if response.status_code == 200:
            return response.json().get("access_token")
        else:
            print(f"[FatSecret Auth Error] Code {response.status_code} : {response.text}")
    except Exception as e:
        print(f"[FatSecret Auth Exception] {e}")
    return None

def sync_nutrition_du_jour(date_cible=None):
    """
    Récupère le détail des repas pour une date donnée, calcule les glucides nets 
    et enregistre le cumul global ou le détail dans la base SQLite locale.
    """
    import datetime
    if date_cible is None:
        date_cible = datetime.date.today()
    elif isinstance(date_cible, str):
        date_cible = datetime.datetime.strptime(date_cible, "%Y-%m-%d").date()
        
    print(f"\n[FatSecret Debug] === DÉBUT DE SYNCHRONISATION ===")
    print(f"[FatSecret Debug] Date cible demandée : {date_cible}")
        
    token = obtenir_token_oauth2()
    print(f"[FatSecret Debug] Token OAuth obtenu : {'OUI (Masqué)' if token else 'NON (Échec)'}")
    if not token:
        return False, "Impossible de s'authentifier auprès de l'API FatSecret."
        
    url = "https://platform.fatsecret.com/rest/server.api"
    headers = {"Authorization": f"Bearer {token}"}
    
    # Calcul strict du jour Unix Epoch
    epoch = datetime.date(1970, 1, 1)
    jours_depuis_epoch = (date_cible - epoch).days
    print(f"[FatSecret Debug] Jours depuis l'Epoch calculés pour FatSecret : {jours_depuis_epoch}")
    
    params = {
        "method": "food_entries.get.v2",
        "format": "json",
        "date": jours_depuis_epoch
    }
    
    try:
        print(f"[FatSecret Debug] Envoi de la requête GET à {url}...")
        response = requests.get(url, headers=headers, params=params, timeout=15)
        print(f"[FatSecret Debug] Statut HTTP de la réponse : {response.status_code}")
        
        if response.status_code != 200:
            print(f"[FatSecret Debug] Erreur API : {response.text}")
            return False, f"Erreur API FatSecret ({response.status_code})"
            
        data = response.json()
        print(f"[FatSecret Debug] Réponse JSON brute reçue : {data}")
        
        entries_container = data.get("food_entries", {})
        if not entries_container or "food_entry" not in entries_container:
            print(f"[FatSecret Debug] Aucun aliment trouvé dans la réponse pour cette journée.")
            return True, f"Aucune donnée nutritionnelle enregistrée sur FatSecret pour le {date_cible}."
            
        entries = entries_container["food_entry"]
        if not isinstance(entries, list):
            entries = [entries]
            
        print(f"[FatSecret Debug] Nombre d'aliments à insérer : {len(entries)}")
        
        conn = db.get_connection()
        cursor = conn.cursor()
        
        # Nettoyage des anciennes entrées locales pour cette date spécifique
        cursor.execute("DELETE FROM nutrition_consommee WHERE date_consommation = ?;", (date_cible.strftime("%Y-%m-%d"),))
        
        lignes_ajoutees = 0
        for entry in entries:
            nom = entry.get("food_entry_name", "Aliment inconnu")
            calories = int(entry.get("calories", 0))
            prot = float(entry.get("protein", 0.0))
            lip = float(entry.get("fat", 0.0))
            
            glucides_totaux = float(entry.get("carbohydrate", 0.0))
            fibres = float(entry.get("fiber", 0.0))
            glucides_nets = max(0.0, glucides_totaux - fibres)
            
            cursor.execute("""
                INSERT INTO nutrition_consommee 
                (date_consommation, nom_aliment_ou_recette, calories, proteines_g, lipides_g, glucides_g, source_api)
                VALUES (?, ?, ?, ?, ?, ?, 'FatSecret');
            """, (date_cible.strftime("%Y-%m-%d"), nom, calories, prot, lip, glucides_nets))
            lignes_ajoutees += 1
            
        conn.commit()
        conn.close()
        print(f"[FatSecret Debug] === FIN DE SYNCHRONISATION RÉUSSIE : {lignes_ajoutees} lignes insérées ===")
        return True, f"Succès : {lignes_ajoutees} lignes d'aliments synchronisées pour le {date_cible}."
        
    except Exception as e:
        print(f"[FatSecret Debug] EXCEPTION RENCONTRÉE : {str(e)}")
        import traceback
        print(traceback.format_exc())
        return False, f"Échec de la récupération des données : {str(e)}"