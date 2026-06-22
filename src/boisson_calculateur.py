def calculer_boisson_effort(sport_id, duree_secondes, charge, type_jour, apport_aa_requis, temperature_ext=20.0):
    """
    Calcule la stratégie d'hydratation (Décathlon) ajustée à la météo et génère la recette 
    du gel de soutien (Tapioca / Amande / Protéines) pour le Carb Cycling.
    """
    duree_heures = duree_secondes / 3600.0
    duree_min = duree_secondes / 60.0

    # =========================================================================
    # 1. PARAMÉTRAGE UNIQUE : PASTILLE DÉCATHLON (SÉCABLE)
    # =========================================================================
    na_par_pastille = 247.6
    glucides_par_pastille = 1.4

    # =========================================================================
    # 2. CINÉTIQUE ET FLUIDES (Ajustement Vidange Gastrique & Facteur Thermique)
    # =========================================================================
    if sport_id == 'RUNNING':
        taux_horaire_ml = 650.0  
    elif sport_id == 'CYCLING':
        taux_horaire_ml = 800.0  
    else:
        taux_horaire_ml = 500.0

    # Facteur d'intensité de la charge
    facteur_intensite = 1.0 + (charge / 100.0) * 0.1
    
    # Facteur Thermique (Météo) : Base 20°C nominal
    if temperature_ext > 20.0:
        facteur_meteo = 1.0 + (temperature_ext - 20.0) * 0.025  # +2.5% de fluide par °C > 20
    elif temperature_ext < 15.0:
        facteur_meteo = max(0.85, 1.0 - (15.0 - temperature_ext) * 0.015) # Réduction max de 15% au froid
    else:
        facteur_meteo = 1.0

    taux_horaire_ajuste = taux_horaire_ml * facteur_intensite * facteur_meteo
    
    volume_theorique_ml = taux_horaire_ajuste * duree_heures
    if sport_id == 'RUNNING' and duree_heures <= 1.25:
        volume_theorique_ml = min(volume_theorique_ml, 750.0)

    # =========================================================================
    # 3. ÉQUILIBRE HYDRO-SODÉ & DOSAGE PASTILLES (Molarité augmentée si chaleur)
    # =========================================================================
    # La cible sodée de base (500 ou 750mg) s'élève si la chaleur accélère les pertes
    concentration_cible_mg_l = 500.0 if charge < 60 else 750.0
    if temperature_ext > 28.0:
        concentration_cible_mg_l += 150.0 # Compensation de la dérive de concentration cutanée
    
    sodium_theorique_requis_mg = (volume_theorique_ml / 1000.0) * concentration_cible_mg_l

    pastilles_theoriques = sodium_theorique_requis_mg / na_par_pastille
    demi_pastilles_requises = round(pastilles_theoriques * 2) / 2
    
    if sodium_theorique_requis_mg > 100 and demi_pastilles_requises == 0:
        demi_pastilles_requises = 0.5

    sodium_reel_mg = demi_pastilles_requises * na_par_pastille

    if sodium_reel_mg > 0:
        volume_eau_l = round(sodium_reel_mg / concentration_cible_mg_l, 2)
    else:
        volume_eau_l = round(volume_theorique_ml / 1000.0, 2)

    # RECALIBRAGE LOGISTIQUE TERRAIN : Base d'une lampée de 125 ml
    taille_lampee_ml = 125.0
    lampees_par_heure = taux_horaire_ajuste / taille_lampee_ml
    
    frequence_gorgee_minutes = int(round((60.0 / lampees_par_heure) / 5.0) * 5.0)
    
    if frequence_gorgee_minutes < 5:  # Tolérance abaissée à 5 min en cas d'extrême chaleur
        frequence_gorgee_minutes = 5
    elif frequence_gorgee_minutes > 20:
        frequence_gorgee_minutes = 20

    autonomie_bidon_500ml_min = round(500.0 / (taux_horaire_ajuste / 60.0))

    # =========================================================================
    # 4. RECETTE DU GEL MAISON (Glucides lents, Lipides, Aminogramme)
    # =========================================================================
    glucides_via_boisson = demi_pastilles_requises * glucides_par_pastille
    est_sortie_longue = (sport_id == "CYCLING" and duree_min >= 120) or (sport_id == "RUNNING" and duree_min >= 90)

    if "HAUT" in type_jour:
        target_g_heure = 40.0
    elif "MODÉRÉ" in type_jour:
        target_g_heure = 20.0
    else:
        target_g_heure = 0.0

    if est_sortie_longue and target_g_heure < 15.0:
        target_g_heure = 15.0

    if sport_id == 'RUNNING' and duree_heures <= 1.0 and "HAUT" not in type_jour:
        target_g_heure = 0.0

    glucides_totaux_cibles = int(target_g_heure * duree_heures)
    glucides_gel_net = max(0, glucides_totaux_cibles - int(glucides_via_boisson))

    poids_tapioca_g = int(glucides_gel_net / 0.88) if glucides_gel_net > 0 else 0
    poids_puree_amande_g = int(30 * duree_heures) if apport_aa_requis else 0
    poids_prot_g = int(15 * duree_heures) if apport_aa_requis else 0  

    return {
        "volume_total_eau_l": volume_eau_l,
        "pastilles_decathlon_demi_unites": demi_pastilles_requises,
        "sodium_boisson_mg": int(sodium_reel_mg),
        "frequence_gorgee_min": frequence_gorgee_minutes,
        "autonomie_bidon_500ml_min": autonomie_bidon_500ml_min,
        "glucides_traces_boisson_g": glucides_via_boisson,
        "gel_requis": (poids_tapioca_g > 0 or poids_puree_amande_g > 0),
        "gel_glucides_net_g": glucides_gel_net,
        "gel_tapioca_g": poids_tapioca_g,
        "gel_puree_amande_g": poids_puree_amande_g,
        "gel_proteines_g": poids_prot_g
    }