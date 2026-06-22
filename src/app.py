import streamlit as st
from datetime import datetime, date
import pandas as pd
import database as db
import sys  # Pour forcer l'écriture immédiate dans la console
from connectors.intervals_connector import fetch_and_sync_activities  

# Importation du calculateur de boisson individualisé mis à jour
from boisson_calculateur import calculer_boisson_effort

# Sécurisation de l'import du connecteur pour intercepter une erreur de syntaxe ou de bibliothèque
try:
    from connectors.fatsecret_connector import sync_nutrition_du_jour  
except Exception as e:
    st.sidebar.error(f"💥 Erreur critique d'import du connecteur FatSecret : {e}")
    print(f"[Anomalie Import] Impossible de charger fatsecret_connector.py : {str(e)}")

from analytics.prescription import generer_prescription_du_jour  

st.set_page_config(page_title="Nutri-Coaching Dynamique", layout="wide")

# --- INITIALISATION REQUIS DU SESSION STATE ---
if "date_analyse" not in st.session_state:
    st.session_state.date_analyse = date.today()
if "choix_seance" not in st.session_state:
    st.session_state.choix_seance = "Aucune (Repos)"

st.title("🧬 Contrôle Métabolique & Profil Utilisateur")

# --- BARRE LATÉRALE (SIDEBAR) ---
st.sidebar.header("🔌 Connexions Externes")

# Initialisation propre de la base AVANT toute tentative de lecture
try:
    db.init_db()
except Exception as e:
    st.sidebar.error(f"Erreur d'initialisation de la base : {e}")

# --- SYNCHRONISATION INTERVALS.ICU (Sécurisée contre l'erreur 401 à 30 jours) ---
if st.sidebar.button("🔄 Synchroniser Intervals.icu"):
    with st.spinner("Téléchargement des métriques physiques, Wellness et Agenda..."):
        success, message = fetch_and_sync_activities(days_back=30)
        if success:
            st.sidebar.success(message)
            st.rerun()
        else:
            st.sidebar.error(message)

# Récupération propre du nombre d'activités
nb_act = 0
try:
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM activites;")
    nb_act = cursor.fetchone()[0]
    conn.close()
except Exception as db_err:
    print(f"[Database Note] Impossible de lire le compte des activités : {db_err}")

st.sidebar.metric(label="Activités en cache (Historique + Agenda)", value=nb_act)

# --- BOUTON DE SYNCHRONISATION FATSECRET SÉCURISÉ ---
if st.sidebar.button("🔄 Synchroniser FatSecret"):
    date_cible_FS = st.session_state.get("nouvelle_date", st.session_state.date_analyse)
    print(f"\n[Streamlit UI] Clic détecté sur le bouton FatSecret pour la date : {date_cible_FS}")
    sys.stdout.flush()
    
    date_str = date_cible_FS.strftime('%d/%m/%Y')
    with st.spinner(f"Récupération de l'assiette du {date_str}..."):
        try:
            success, message = sync_nutrition_du_jour(date_cible=date_cible_FS)
            if success:
                st.sidebar.success(f"✅ {message}")
                st.rerun()
            else:
                st.sidebar.error(message)
        except Exception as crash_bouton:
            st.sidebar.error(f"Erreur d'exécution : {crash_bouton}")

# Récupération des options de configuration pour les menus déroulants
conn = db.get_connection()
cursor = conn.cursor()
cursor.execute("SELECT id_nutrition, nom FROM types_nutrition;")
dict_nutrition = {nom: id_nut for id_nut, nom in cursor.fetchall()}
cursor.execute("SELECT id_objectif, nom FROM types_objectif;")
dict_objectif = {nom: id_obj for id_obj, nom in cursor.fetchall()}
conn.close()

# Chargement du profil existant si présent
profil_existant = db.lire_profil()

# Valeurs par défaut initiales
default_nom = ""
default_date = date(1985, 1, 1)
default_poids = 70.0
default_fat = 15.0
default_bmr = 1600
default_nut_idx = 0
default_obj_idx = 0
default_sudation = 1.0
default_sodium = 900.0

if profil_existant:
    default_nom = profil_existant[0]
    default_date = datetime.strptime(profil_existant[1], "%Y-%m-%d").date()
    default_poids = profil_existant[2]
    default_fat = profil_existant[3] if profil_existant[3] is not None else 15.0
    default_bmr = profil_existant[4] if profil_existant[4] is not None else 1600
    
    if len(profil_existant) > 7 and profil_existant[7] is not None:
        default_sudation = profil_existant[7]
    if len(profil_existant) > 8 and profil_existant[8] is not None:
        default_sodium = profil_existant[8]
    
    if profil_existant[5] in dict_nutrition.values():
        default_nut_idx = list(dict_nutrition.values()).index(profil_existant[5])
    if profil_existant[6] in dict_objectif.values():
        default_obj_idx = list(dict_objectif.values()).index(profil_existant[6])

# --- INTERFACE GRAPHIQUE COMPOSANTS ---
col1, col2 = st.columns([1, 1])

with col1:
    st.header("Saisie des Données Physiologiques")
    st.caption("💡 *Poids et Masse Grasse synchronisés de manière autonome via l'API Intervals.icu.*")
    with st.form("form_profil"):
        nom = st.text_input("Nom de l'utilisateur / Identifiant", value=default_nom)
        date_naissance = st.date_input("Date de naissance", value=default_date)
        poids = st.number_input("Poids actuel (kg)", min_value=30.0, max_value=200.0, value=default_poids, step=0.1)
        masse_grasse = st.number_input("Masse Grasse estimée (%)", min_value=2.0, max_value=60.0, value=default_fat, step=0.1)
        
        st.subheader("Orientation Stratégique")
        diète = st.selectbox("Philosophie Nutritionnelle par défaut", list(dict_nutrition.keys()), index=default_nut_idx)
        objectif = st.selectbox("Objectif métabolique", list(dict_objectif.keys()), index=default_obj_idx)
        
        with st.expander("📊 Paramètres personnalisés de Sudation"):
            taux_sudation = st.number_input("Taux de sudation (L/h)", min_value=0.1, max_value=4.0, value=default_sudation, step=0.1)
            sodium_sueur = st.number_input("Concentration de Sodium (mg/L)", min_value=200.0, max_value=2500.0, value=default_sodium, step=50.0)
        
        submit = st.form_submit_button("Calculer et Enregistrer le Profil")

with col2:
    st.header("Analyse de la Cinétique Métabolique")
    masse_maigre_kg = poids * (1 - (masse_grasse / 100))
    bmr_katch = 370 + (21.6 * masse_maigre_kg)
    
    st.metric(label="Masse Maigre (LBM)", value=f"{masse_maigre_kg:.1f} kg", delta=f"Masse grasse: {poids - masse_maigre_kg:.1f} kg")
    st.markdown("### Estimation du Métabolisme de Base (BMR)")
    st.info(f"**Formule de Katch-McArdle :** {int(bmr_katch)} kcal/j")

st.markdown("---")

# ==============================================================================
# 📑 GESTION DES ONGLETS PRINCIPAUX : HISTORIQUE VS PLANIFICATION FUTURE
# ==============================================================================
onglets_principaux = st.tabs(["📊 Diagnostic du Jour & Prescriptions", "🍼 Planificateur & Calculateur Boisson d'Effort"])

# --- ONGLET 1 : DIAGNOSTIC DU JOUR (HISTORIQUE / ARCHIVES) ---
with onglets_principaux[0]:
    st.header("🎯 Analyse & Cibles Nutritionnelles Journalières")
    date_selectionnee = st.date_input("Choisir une date à analyser :", value=st.session_state.date_analyse, key="nouvelle_date")
    st.session_state.date_analyse = date_selectionnee

    est_aujourdhui = (st.session_state.date_analyse == date.today())
    if est_aujourdhui:
        st.subheader("🗓️ Anticipation manuelle (Faute d'agenda synchrone)")
        st.radio(
            "Prévoyez-vous un entraînement aujourd'hui ?",
            options=["Aucune (Repos)", "Force / Intensité faible (Musculation...)", "Endurance / Intensif (Cyclisme long...)"],
            key="choix_seance", horizontal=True
        )
    else:
        st.info(f"Visualisation des archives métaboliques du : `{st.session_state.date_analyse.strftime('%d/%m/%Y')}`")

    prescription = generer_prescription_du_jour(seance_prevue=st.session_state.choix_seance, date_cible=st.session_state.date_analyse)

    if prescription:
        st.subheader(f"Statut du jour : `{prescription['type_jour']}`")
        c1, c2 = st.columns(2)
        c1.metric("Score de charge détecté", f"{prescription['charge_detectee']:.1f} ICU")
        c2.metric("Dépense d'effort estimée", f"{prescription['depense_extra_kcal']} kcal")
        
        macro_col1, macro_col2, macro_col3, macro_col4 = st.columns(4)  
        macro_col1.metric("Protéines", f"{prescription['prot_g']} g", "2.2g/kg LBM")
        macro_col2.metric("Lipides", f"{prescription['lip_g']} g", "Graisses saines")
        macro_col3.metric("Glucides", f"{prescription['glu_g']} g", "Levier variable")
        macro_col4.metric("Total Énergie", f"{prescription['total_kcal']} kcal")
        
        st.markdown("---")
        st.markdown("### ⚖️ Balance Métabolique : Théorie vs Pratique")
        reel = db.lire_nutrition_totale_du_jour(st.session_state.date_analyse.strftime("%Y-%m-%d"))
        
        if reel['cal'] == 0:
            st.info("💡 Aucune donnée de repas en cache. Synchronisez FatSecret dans la barre latérale.")
        else:
            df_comp = pd.DataFrame({
                "Macronutriment": ["Calories (kcal)", "Protéines (g)", "Lipides (g)", "Glucides Nets (g)"],
                "Cible (Prescription)": [prescription['total_kcal'], prescription['prot_g'], prescription['lip_g'], prescription['glu_g']],
                "Réel (FatSecret)": [reel['cal'], reel['prot'], reel['lip'], reel['glu']],
                "Delta / Écart": [reel['cal'] - prescription['total_kcal'], reel['prot'] - prescription['prot_g'], reel['lip'] - prescription['lip_g'], reel['glu'] - prescription['glu_g']]
            })
            st.dataframe(df_comp, use_container_width=True, hide_index=True)

# --- ONGLET 2 : PLANIFICATEUR & CALCULATEUR BOISSON D'EFFORT (MIS À JOUR) ---
with onglets_principaux[1]:
    st.header("🧪 Protocole de Terrain Individualisé : Boisson & Gel Maison")
    st.caption("Calculs hydro-électrolytiques et énergétiques exclusifs basés sur les pastilles Décathlon sécables et l'orientation Carb Cycling.")

    prochaines_seances = db.lire_prochaines_sorties_longues()

    if not prochaines_seances:
        st.info("ℹ️ Aucune séance planifiée trouvée dans l'agenda à J+7. Cliquez sur 'Synchroniser Intervals.icu' dans la barre latérale pour importer vos prévisions.")
    else:
        st.subheader("📅 Vos entraînements programmés (Fenêtre J+7) :")
        
        for seance in prochaines_seances:
            id_act, date_j, sport, titre, duree_min, charge = seance
            
            est_sortie_longue = (sport == "CYCLING" and duree_min >= 120) or (sport == "RUNNING" and duree_min >= 90)
            badge = "⏳ CRITIQUE : SORTIE LONGUE" if est_sortie_longue else "🟢 Séance standard"
            
            with st.expander(f"📅 {date_j} — {titre} ({sport}) | {int(duree_min)} min | {badge}"):
                st.markdown(f"**Charge théorique planifiée (Load) :** `{charge}` ICU")
                
                # --- INPUT METEO DYNAMIQUE PAR SEANCE ---
                temp_selectionnee = st.slider(
                    "🌡️ Température extérieure / ambiante prévisible (°C)",
                    min_value=0, max_value=40, value=20, step=1,
                    key=f"temp_{id_act}_{date_j}"
                )
                
                # Récupération dynamique du contexte métabolique de la journée cible
                target_date = datetime.strptime(date_j, "%Y-%m-%d").date() if isinstance(date_j, str) else date_j
                prescription_temp = generer_prescription_du_jour(seance_prevue="Aucune (Repos)", date_cible=target_date)
                type_jour_contexte = prescription_temp.get('type_jour', 'LOW-CARB') if prescription_temp else 'LOW-CARB'
                
                apport_aa_requis = est_sortie_longue or (charge > 60.0)
                
                # Exécution du calculateur mis à jour avec le paramètre météo
                boisson = calculer_boisson_effort(
                    sport_id=sport,
                    duree_secondes=int(duree_min * 60),
                    charge=charge,
                    type_jour=type_jour_contexte,
                    apport_aa_requis=apport_aa_requis,
                    temperature_ext=float(temp_selectionnee)
                )
                
                # --- AFFICHAGE DEUX COLONNES INTERNES ---
                col_b, col_g = st.columns(2)
                
                with col_b:
                    st.markdown("### 💧 1. Plan de Fluidification & Hydratation")
                    st.markdown(f"- **Volume total d'eau à préparer :** `{boisson['volume_total_eau_l']:.2f} L` *(Eau pure uniquement)*")
                    
                    nb_p = boisson['pastilles_decathlon_demi_unites']
                    moities = int(nb_p * 2)
                    st.markdown(f"- **Électrolytes :** Dissoudre **`{nb_p}` pastille(s)** Décathlon (soit `{moities}` moitié(s)).")
                    st.markdown(f"  *Apporte un total net de `{boisson['sodium_boisson_mg']} mg` de Sodium (Na+).*")
                    st.markdown(f"  *Glucides passifs résiduels des pastilles : `{boisson['glucides_traces_boisson_g']:.1f} g`*")
                    
                    st.markdown("---")
                    st.markdown("⏱️ **Cinétique de prise sur le terrain :**")
                    st.info(f"**Fréquence :** Prendre 2 à 3 bonnes gorgées (~125ml) toutes les **`{boisson['frequence_gorgee_min']} minutes`**.\n\n"
                            f"**Autonomie :** Un bidon standard de 500 ml doit vous durer précisément **`{boisson['autonomie_bidon_500ml_min']} minutes`**.")

                with col_g:
                    st.markdown("### 📊 2. Gestion Énergétique (Gel Maison Séparé)")
                    
                    if boisson['gel_requis'] or boisson['gel_glucides_net_g'] > 0:
                        st.markdown(f"🎯 **Cible du gel :** `{boisson['gel_glucides_net_g']} g` de glucides complexes + barrière lipidique/protéique anticatabolique.")
                        st.markdown("📋 **Pesée pour votre fiole de gel :**")
                        
                        if boisson['gel_tapioca_g'] > 0:
                            st.markdown(f"- 🌾 **Fécule fine de Tapioca :** `{boisson['gel_tapioca_g']} g` *(Glucides complexes à index insulinique modéré)*")
                        else:
                            st.markdown("- 🌾 **Tapioca :** `0 g` *(Stratégie Low-Carb strict, pas d'apport glucidique requis)*")
                            
                        if boisson['gel_puree_amande_g'] > 0:
                            st.markdown(f"- 🥜 **Purée d'amandes blanches :** `{boisson['gel_puree_amande_g']} g` *(Lipides & protéines de soutien non insulino-dépendants)*")
                        if boisson['gel_proteines_g'] > 0:
                            st.markdown(f"- 💊 **BCAA ou Whey en poudre :** `{boisson['gel_proteines_g']} g` *(Intégrés ici pour protéger le goût de la boisson et masquer l'amertume)*")
                            
                        st.caption("🍳 **Protocole de cuisson :** Délayer le tapioca (si requis) à froid dans un petit fond d'eau, porter à ébullition 3 min jusqu'à transparence (gélification). Hors du feu, incorporer la purée d'amande au fouet, laisser tiédir (<55°C pour préserver les fractions protéiques) puis lisser avec la whey/BCAA avant de transférer en fiole souple.")
                    else:
                        st.success("🟢 **Low-Carb Strict Validé :** Aucun gel ni apport énergétique exogène n'est requis pour cette configuration d'effort.")

# --- SECTION : VISUALISATION DE L'HISTORIQUE ---
st.markdown("---")
st.header("📋 Historique des Activités Réelles Ingestérées (90 derniers jours)")
try:
    historique = db.lire_historique_activites()
    if historique:
        df_hist = pd.DataFrame(historique, columns=["Date", "Sport", "Titre / Séance", "Durée (min)", "Charge (ICU)", "Énergie (kcal)", "id_sport"])
        st.dataframe(df_hist.drop(columns=["id_sport"]), use_container_width=True, hide_index=True)
    else:
        st.info("Aucune activité réelle en cache pour le moment.")
except Exception as hist_err:
    st.error(f"Erreur d'affichage de l'historique : {hist_err}")

# Sauvegarde du profil manuel
if submit:
    db.sauvegarder_profil(nom, date_naissance, poids, masse_grasse, int(bmr_katch), dict_nutrition[diète], dict_objectif[objectif], taux_sudation, sodium_sueur)
    st.success("Profil métabolique et constantes de sudation mis à jour dans la base SQLite locale.")
    st.rerun()