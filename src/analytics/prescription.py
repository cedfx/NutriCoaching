import sqlite3
from datetime import datetime, date
import database as db

def generer_prescription_du_jour(seance_prevue="Aucune (Repos)", date_cible=None):
    profil = db.lire_profil()
    if not profil:
        return None
    
    poids = profil[2]
    masse_grasse = profil[3] if profil[3] is not None else 15.0
    bmr = profil[4]
    taux_sudation_lh = profil[7] if len(profil) > 7 else 1.0
    sodium_sueur_mgl = profil[8] if len(profil) > 8 else 900.0
    
    masse_maigre_kg = poids * (1 - (masse_grasse / 100))
    
    # Gestion de la date cible dynamique
    if date_cible is None:
        date_cible = date.today().strftime("%Y-%m-%d")
    elif isinstance(date_cible, (date, datetime)):
        date_cible = date_cible.strftime("%Y-%m-%d")

    # 1. Analyse SQLite de l'effort pour LA DATE CIBLE
    conn = db.get_connection()
    query = """
        SELECT 
            COALESCE(SUM(CASE WHEN est_planifie = 0 THEN charge_relative_score END), 0) as charge_reelle,
            COALESCE(SUM(CASE WHEN est_planifie = 1 THEN charge_relative_score END), 0) as charge_planifiee,
            COALESCE(SUM(CASE WHEN est_planifie = 0 THEN duree_secondes END), 0) as duree_reelle,
            COALESCE(SUM(CASE WHEN est_planifie = 1 THEN duree_secondes END), 0) as duree_planifiee,
            GROUP_CONCAT(id_sport) as tous_les_sports
        FROM activites 
        WHERE date(date_debut) = date(?);
    """
    cursor = conn.cursor()
    cursor.execute(query, (date_cible,))
    charge_reelle, charge_planifiee, duree_reelle, duree_planifiee, sports = cursor.fetchone()
    conn.close()
    
    sports = sports if sports else ""
    charge_max = max(charge_reelle, charge_planifiee)
    duree_max_sec = max(duree_reelle, duree_planifiee)
    duree_heures = duree_max_sec / 3600.0
    
    # Détermination du contexte temporel
    est_aujourdhui = (date_cible == date.today().strftime("%Y-%m-%d"))
    
    if duree_heures == 0 and est_aujourdhui:
        if seance_prevue == "Endurance / Intensif (Cyclisme long...)":
            duree_heures = 1.5  
        elif seance_prevue == "Force / Intensité faible (Musculation...)":
            duree_heures = 1.0
            
    # 2. Logique Carb Cycling
    is_endurance_critique = charge_max >= 50 or (est_aujourdhui and seance_prevue == "Endurance / Intensif (Cyclisme long...)")
    is_force_ou_low_intensity = charge_max > 0 or 'STRENGTH' in sports or (est_aujourdhui and seance_prevue == "Force / Intensité faible (Musculation...)")
    
    if is_endurance_critique:
        type_jour = "HAUT (Endurance critique / Glycolytique)"
        facteur_cho = 3.0  
        facteur_lip = 0.9
    elif is_force_ou_low_intensity:
        type_jour = "MODÉRÉ (Intensité faible ou Force)"
        facteur_cho = 1.5  
        facteur_lip = 1.1
    else:
        type_jour = "BAS (Repos / Récupération)"
        facteur_cho = 0.6  
        facteur_lip = 1.2

    # Estimation de l'effort métabolique
    if charge_max > 0:
        depense_extra_kcal = charge_max * 7.5  
    elif est_aujourdhui and seance_prevue == "Endurance / Intensif (Cyclisme long...)":
        depense_extra_kcal = 600.0  
    elif est_aujourdhui and seance_prevue == "Force / Intensité faible (Musculation...)":
        depense_extra_kcal = 300.0  
    else:
        depense_extra_kcal = 0.0

    proteines_g = masse_maigre_kg * 2.2
    lipides_g = poids * facteur_lip
    glucides_g = masse_maigre_kg * facteur_cho
    
    total_kcal_cible = (proteines_g * 4) + (lipides_g * 9) + (glucides_g * 4) + depense_extra_kcal
    
    # 3. CALCUL HYDRIQUE & ÉLECTROLYTIQUES
    perte_liquide_totale = duree_heures * taux_sudation_lh
    eau_a_compenser = perte_liquide_totale * 1.2  
    sodium_perdu_mg = perte_liquide_totale * sodium_sueur_mgl
    
    alerte_hyponatremie = False
    severite_alerte = "OK"
    commentaire_hydrique = "Hydratation standard."
    
    if duree_heures > 0:
        if sodium_perdu_mg >= 1500 or (duree_heures >= 2.0 and sodium_sueur_mgl > 800):
            alerte_hyponatremie = True
            severite_alerte = "CRITIQUE"
            commentaire_hydrique = "🚨 RISQUE D'HYPONATRÉMIE ÉLEVÉ. Volume de sueur important ou forte concentration en Na+. L'ajout d'électrolytes (min. 600-1000mg Na+/L) est MANDATOIRE. Évitez l'eau pure."
        elif sodium_perdu_mg >= 700:
            alerte_hyponatremie = True
            severite_alerte = "MODÉRÉE"
            commentaire_hydrique = "⚠️ Ajout d'électrolytes conseillé (Isotonique ou pastille de sel) pour maintenir l'osmolarité plasmatique."
        else:
            commentaire_hydrique = "Hydratation à l'eau claire suffisante, pertes minérales limitées."

    # --- LOGIQUE : APPORT EN ACIDES AMINÉS (PÉRI-ENTRAÎNEMENT) ---
    apport_aa_requis = False
    strategie_aa = "Pas de supplémentation spécifique requise hors repas."
    strategie_aa_titre = "Statut Peri-Workout"
    strategie_aa_mecanisme = "Aucun effort significatif n'appelle de cinétique d'acides aminés isolée."
    options_alimentaires = []
    
    if 'STRENGTH' in sports or (est_aujourdhui and seance_prevue == "Force / Intensité faible (Musculation...)"):
        apport_aa_requis = True
        strategie_aa_titre = "💪 Anabolisme musculaire & Stimulation mTORC1"
        strategie_aa_mecanisme = "Saturer le pool intracellulaire et stimuler la voie mTORC1."
        strategie_aa = "Anabolisme musculaire : Apport de 10-15g d'EAA (Acides Aminés Essentiels) riches en Leucine en pré/intra ou post-effort immédiat pour saturer le pool intracellulaire et stimuler la voie mTORC1."
        
        # Traduction en aliments simples (Seuil de leucine cible ~ 3g)
        options_alimentaires = [
            "🧪 Option Supplément : 10 à 15g d'EAA (riches en Leucine) ou 1 scoop (30g) de Whey Isolate en post-effort immédiat.",
            "🍳 Option Solide (Post-effort) : 3 à 4 œufs entiers (haute valeur biologique, phospholipides optimisant l'assimilation).",
            "🥛 Option Alternative : 250g de Skyr ou de Yaourt Grec 0% (apport de caséine et whey pour un flux d'acides aminés prolongé)."
        ]
        
    elif duree_heures >= 1.5 or charge_max >= 60 or (est_aujourdhui and seance_prevue == "Endurance / Intensif (Cyclisme long...)"):
        apport_aa_requis = True
        strategie_aa_titre = "🧠 Anti-catabolisme & Système Nerveux Central"
        strategie_aa_mecanisme = "Limite la dégradation des protéines structurelles et atténue la fatigue centrale en régulant le passage du tryptophane à travers la barrière hémato-encéphalique."
        strategie_aa = "Anti-catabolisme & Système Nerveux Central : Intégrer 5 à 10g de BCAA (ratio 2:1:1 ou 4:1:1) dans la boisson d'effort. Limite la dégradation des protéines structurelles et atténue la fatigue centrale en régulant le passage du tryptophane à travers la barrière hémato-encéphalique."
        
        # Traduction en aliments/boissons d'effort simples
        options_alimentaires = [
            "🧪 Option Hydratation : Intégrer 5 à 10g de BCAA en poudre (ratio 2:1:1 ou 4:1:1) directement dans votre gourde d'effort.",
            "🥛 Option Assimilation Rapide : 15 à 20g de Whey Isolate diluée dans de l'eau, à consommer juste avant ou par petites gorgées en début d'effort (source naturelle de BCAA libres).",
            "🍳 Option Pre-workout (30-60 min avant) : 3 à 4 blancs d'œufs cuits (acides aminés circulants protecteurs sans lipides pour éviter tout conflit digestif)."
        ]

    source_decision = "Détection Automatique (API)" if charge_max > 0 or 'STRENGTH' in sports else "Forçage Manuel (Interface)"

    return {
        "type_jour": type_jour,
        "charge_detectee": charge_max,
        "depense_extra_kcal": int(depense_extra_kcal),
        "prot_g": int(proteines_g),
        "lip_g": int(lipides_g),
        "glu_g": int(glucides_g),
        "total_kcal": int(total_kcal_cible),
        "duree_effort_h": round(duree_heures, 2),
        "eau_l": round(eau_a_compenser, 2),
        "sodium_mg": int(sodium_perdu_mg),
        "alerte_hyponatremie": alerte_hyponatremie,
        "severite_alerte": severite_alerte,
        "commentaire_hydrique": commentaire_hydrique,
        "source_decision": source_decision,
        "apport_aa_requis": apport_aa_requis,
        "strategie_aa": strategie_aa, # Chaîne d'origine conservée intacte
        "strategie_aa_titre": strategie_aa_titre,
        "strategie_aa_mecanisme": strategie_aa_mecanisme,
        "options_alimentaires": options_alimentaires
    }