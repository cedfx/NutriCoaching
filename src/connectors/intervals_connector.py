import os
import requests
import sqlite3
import json  # Inclus pour la manipulation et l'écriture des dumps JSON
from datetime import datetime, timedelta
import sys

# Permet d'importer database.py situé dans le dossier parent
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database as db

# Récupération stricte de vos variables via Docker
ATHLETE_ID = os.getenv("INTERVALS_ATHLETE_ID")
API_KEY = os.getenv("INTERVALS_API_KEY")
BASE_URL = f"https://intervals.icu/api/v1/athlete/{ATHLETE_ID}"

def fetch_and_sync_activities(days_back=90):
    """
    Aspire l'intégralité du profil de l'athlète, sa composition corporelle 
    quotidienne (Wellness) ainsi que les activités réelles et planifiées 
    depuis Intervals.icu, puis synchronise la base SQLite et exporte les JSON bruts.
    """
    if not ATHLETE_ID or not API_KEY:
        return False, "Identifiants Intervals.icu manquants dans le fichier .env"
    
    # Configuration dynamique du dossier d'export au sein de l'application (Docker-safe)
    dossier_script = os.path.dirname(os.path.abspath(__file__))
    dossier_export = os.path.join(dossier_script, "exports_json")
    try:
        os.makedirs(dossier_export, exist_ok=True)
    except Exception as e:
        print(f"[Init Warning] Impossible de créer le dossier d'export : {e}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # -------------------------------------------------------------------------
    # PARTIE 0 : IMPORTATION ET MISE À JOUR DU PROFIL DE BASE (ATHLETE)
    # -------------------------------------------------------------------------
    nom_athlete = "Athlète Sync"
    naissance_athlete = "1985-01-01"  
    
    try:
        athlete_endpoint = f"https://intervals.icu/api/v1/athlete/{ATHLETE_ID}"
        a_response = requests.get(athlete_endpoint, auth=('API_KEY', API_KEY), timeout=15)
        
        if a_response.status_code == 200:
            athlete_data = a_response.json()
            nom_athlete = athlete_data.get("name", nom_athlete)
            
            bio = athlete_data.get("bio", {})
            if bio and bio.get("dob"):
                naissance_athlete = bio["dob"]
            elif athlete_data.get("dob"):
                naissance_athlete = athlete_data["dob"]
            elif bio and bio.get("age"):
                try:
                    age = int(bio["age"])
                    annee_naissance = datetime.now().year - age
                    naissance_athlete = f"{annee_naissance}-01-01"
                except:
                    pass
                    
            print(f"[API Athlete] Profil identifié : {nom_athlete} (Date de naissance retenue : {naissance_athlete})")
    except Exception as e:
        print(f"[API Athlete Error] Impossible de récupérer l'état civil : {e}")

    # -------------------------------------------------------------------------
    # PARTIE 1 : ASPIRATION ET RECALCUL DE LA COMPOSITION CORPORELLE (WELLNESS)
    # -------------------------------------------------------------------------
    oldest_wellness = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
    today_wellness = datetime.now().strftime("%Y-%m-%d")
    
    wellness_endpoint = f"{BASE_URL}/wellness"
    wellness_params = {
        "oldest": oldest_wellness,
        "newest": today_wellness
    }
    
    poids_le_plus_recent = None
    fat_le_plus_recent = None
    
    try:
        w_response = requests.get(wellness_endpoint, auth=('API_KEY', API_KEY), params=wellness_params, timeout=15)
        
        if w_response.status_code == 200:
            wellness_data = w_response.json()
            
            if isinstance(wellness_data, list) and len(wellness_data) > 0:
                for record in reversed(wellness_data):
                    if poids_le_plus_recent is None and record.get("weight") is not None:
                        poids_le_plus_recent = float(record["weight"])
                    if fat_le_plus_recent is None and record.get("bodyFat") is not None:
                        fat_le_plus_recent = float(record["bodyFat"])
                    
                    if poids_le_plus_recent is not None and fat_le_plus_recent is not None:
                        break
            
            print(f"[Debug Wellness] Poids intercepté : {poids_le_plus_recent} kg, Masse grasse : {fat_le_plus_recent} %")
            
            profil_actuel = db.lire_profil()
            id_nut = 1
            id_obj = 1
            
            try:
                conn = db.get_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT id_nutrition FROM types_nutrition LIMIT 1;")
                row_nut = cursor.fetchone()
                if row_nut:
                    id_nut = row_nut[0]
                
                try:
                    cursor.execute("SELECT id_objectif FROM types_objectif LIMIT 1;")
                    row_obj = cursor.fetchone()
                    if row_obj:
                        id_obj = row_obj[0]
                except sqlite3.OperationalError:
                    try:
                        cursor.execute("SELECT id_objectif FROM types_objectifs LIMIT 1;")
                        row_obj = cursor.fetchone()
                        if row_obj:
                            id_obj = row_obj[0]
                    except sqlite3.OperationalError:
                        id_obj = 1
                        
                conn.close()
            except Exception as sql_err:
                print(f"[Connecteur SQL Warning] Échec récupération ID dictionnaires : {sql_err}")

            poids_final = poids_le_plus_recent if poids_le_plus_recent is not None else 70.0
            fat_final = fat_le_plus_recent if fat_le_plus_recent is not None else 15.0
            sudation = 1.0
            sodium = 900.0

            if profil_actuel:
                nom_athlete = profil_actuel[0] if profil_actuel[0] else nom_athlete
                if profil_actuel[1] and profil_actuel[1] != "1985-01-01":
                    naissance_athlete = profil_actuel[1]
                    
                fat_final = fat_le_plus_recent if fat_le_plus_recent is not None else profil_actuel[3]
                id_nut = profil_actuel[5]
                id_obj = profil_actuel[6]
                sudation = profil_actuel[7] if len(profil_actuel) > 7 else 1.0
                sodium = profil_actuel[8] if len(profil_actuel) > 8 else 900.0

            masse_maigre_kg = poids_final * (1 - (fat_final / 100))
            nouveau_bmr = int(370 + (21.6 * masse_maigre_kg))
            
            db.sauvegarder_profil(
                nom_athlete, naissance_athlete, poids_final, fat_final,
                nouveau_bmr, id_nut, id_obj, sudation, sodium
            )
        else:
            print(f"[Wellness Error] Code erreur API : {w_response.status_code} - {w_response.text}")
            
    except Exception as e:
        print(f"[Wellness Sync Error] Données corporelles non mises à jour : {e}")

    # -------------------------------------------------------------------------
    # PARTIE 2 : ASPIRATION, EXPORT JSON ET INGESTION DES ÉVÉNEMENTS PLANIFIÉS
    # -------------------------------------------------------------------------
    oldest_date = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
    now_date = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")

    events_endpoint = f"{BASE_URL}/events"
    params_events = {
        "oldest": oldest_date,
        "newest": now_date
    }
    
    count_planifiees = 0
    
    try:
        print(f"[Debug API] Requête sur {events_endpoint} avec params: {params_events}")
        response_events = requests.get(events_endpoint, auth=('API_KEY', API_KEY), params=params_events, timeout=15)
        
        if response_events.status_code != 200:
            return False, f"Erreur API Intervals.icu /events (Code {response_events.status_code}) : {response_events.text}"
        
        events = response_events.json()
        
        # --- EXPORT DU FICHIER JSON DES ÉVÉNEMENTS PLANIFIÉS ---
        try:
            chemin_events_json = os.path.join(dossier_export, f"intervals_events_{timestamp}.json")
            with open(chemin_events_json, "w", encoding="utf-8") as f_ev:
                json.dump(events, f_ev, indent=4, ensure_ascii=False)
            print(f"[JSON Export] Events planifiés stockés sous : {chemin_events_json}")
        except Exception as json_err:
            print(f"[JSON Export Warning] Échec écriture des events : {json_err}")
        # -------------------------------------------------------
        
        conn = db.get_connection()
        cursor = conn.cursor()
        
        if isinstance(events, list):
            for ev in events:
                if ev.get("category") != "WORKOUT":
                    continue
                    
                est_planifie = 1
                
                raw_type = (ev.get("type") or "").upper()
                if 'CYCL' in raw_type or 'RIDE' in raw_type or 'BIKE' in raw_type:
                    sport_id = 'CYCLING'
                elif 'RUN' in raw_type or 'TREADMILL' in raw_type:
                    sport_id = 'RUNNING'
                else:
                    sport_id = 'STRENGTH'
                    
                id_brut = ev.get("id")
                if not id_brut:
                    continue
                    
                id_source_externe = str(id_brut)
                id_activite = f"plan_{id_source_externe}"
                
                duree = int(ev.get("moving_time") or 0)
                relative_score = float(ev.get("icu_training_load") or 0.0)
                kcal = int(ev.get("calories") or 0)
                date_debut = ev.get("start_date_local")
                titre_seance = ev.get("name", "Séance Planifiée")
                description_notes = ev.get("description", "")
                
                cursor.execute("""
                INSERT OR REPLACE INTO activites (
                    id_activite, id_profil, source_plateforme, id_source_externe, id_sport,
                    date_debut, duree_secondes, charge_cardiaque_trimp, charge_relative_score,
                    depense_energetique_joules, depense_energetique_kcal, fc_moyenne, fc_maximale,
                    puissance_moyenne_w, puissance_normalisee_w, titre, description_notes, est_planifie
                ) VALUES (?, 1, 'INTERVALS.ICU', ?, ?, ?, ?, ?, ?, 0, ?, NULL, NULL, NULL, NULL, ?, ?, ?);
                """, (
                    id_activite, id_source_externe, sport_id,
                    date_debut, duree, 0.0, relative_score,
                    kcal, titre_seance, description_notes, est_planifie
                ))
                count_planifiees += 1
                
        conn.commit()
        conn.close()
        
    except Exception as e:
        if 'conn' in locals():
            conn.close()
        return False, f"Erreur lors de l'ingestion de l'agenda prévisionnel : {str(e)}"

    # -------------------------------------------------------------------------
    # PARTIE 3 : ASPIRATION, EXPORT JSON ET INGESTION DES ACTIVITÉS RÉELLES
    # -------------------------------------------------------------------------
    activities_endpoint = f"{BASE_URL}/activities"
    params_activities = {
        "oldest": oldest_date,
        "newest": datetime.now().strftime("%Y-%m-%d")
    }
    
    count_reelles = 0
    
    try:
        print(f"[Debug API] Requête sur {activities_endpoint} avec params: {params_activities}")
        response_act = requests.get(activities_endpoint, auth=('API_KEY', API_KEY), params=params_activities, timeout=15)
        
        if response_act.status_code != 200:
            return False, f"Erreur API Intervals.icu /activities (Code {response_act.status_code}) : {response_act.text}"
        
        activities = response_act.json()
        
        # --- EXPORT DU FICHIER JSON DES ACTIVITÉS RÉELLES ---
        try:
            chemin_activities_json = os.path.join(dossier_export, f"intervals_activities_{timestamp}.json")
            with open(chemin_activities_json, "w", encoding="utf-8") as f_act:
                json.dump(activities, f_act, indent=4, ensure_ascii=False)
            print(f"[JSON Export] Activités réelles stockées sous : {chemin_activities_json}")
        except Exception as json_err:
            print(f"[JSON Export Warning] Échec écriture des activités : {json_err}")
        # ----------------------------------------------------

        conn = db.get_connection()
        cursor = conn.cursor()
        
        if isinstance(activities, list):
            for ac in activities:
                est_planifie = 0  
                
                raw_type = (ac.get("type") or "").upper()
                if 'CYCL' in raw_type or 'RIDE' in raw_type or 'BIKE' in raw_type:
                    sport_id = 'CYCLING'
                elif 'RUN' in raw_type or 'TREADMILL' in raw_type:
                    sport_id = 'RUNNING'
                else:
                    sport_id = 'STRENGTH'
                    
                id_brut = ac.get("id")
                if not id_brut:
                    continue
                    
                id_source_externe = str(id_brut)
                id_activite = f"real_{id_source_externe}"
                
                duree = int(ac.get("moving_time") or 0)
                relative_score = float(ac.get("icu_training_load") or ac.get("icu_hr_load") or 0.0)
                kcal = int(ac.get("calories") or 0)
                date_debut = ac.get("start_date_local") or ac.get("start_date")
                titre_seance = ac.get("name", "Séance Réelle")
                description_notes = ac.get("description", "")
                
                fc_moy = ac.get("average_heartrate")
                fc_max = ac.get("max_heartrate")
                pwr_moy = ac.get("average_watts")
                pwr_np = ac.get("normalised_watts")
                
                cursor.execute("""
                INSERT OR REPLACE INTO activites (
                    id_activite, id_profil, source_plateforme, id_source_externe, id_sport,
                    date_debut, duree_secondes, charge_cardiaque_trimp, charge_relative_score,
                    depense_energetique_joules, depense_energetique_kcal, fc_moyenne, fc_maximale,
                    puissance_moyenne_w, puissance_normalisee_w, titre, description_notes, est_planifie
                ) VALUES (?, 1, 'INTERVALS.ICU', ?, ?, ?, ?, 0.0, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    id_activite, id_source_externe, sport_id,
                    date_debut, duree, relative_score, kcal,
                    fc_moy, fc_max, pwr_moy, pwr_np,
                    titre_seance, description_notes, est_planifie
                ))
                count_reelles += 1
                
        conn.commit()
        conn.close()
        return True, f"Succès : {count_reelles} activités réelles et {count_planifiees} planifiées synchronisées (JSON sauvegardés)."
        
    except Exception as e:
        if 'conn' in locals():
            conn.close()
        return False, f"Erreur lors de l'ingestion des activités réelles : {str(e)}"