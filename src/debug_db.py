import sqlite3
import os
from datetime import datetime

DB_PATH = "/app/data/nutricoaching.db"

def inspecter_base():
    if not os.path.exists(DB_PATH):
        print(f"❌ Fichier de base de données introuvable à l'emplacement : {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print("=" * 80)
    print("🔬 DIAGNOSTIC GLOBAL DE LA BASE DE DONNÉES NUTRI-COACHING")
    print("=" * 80)
    print(f"Date/Heure système actuelle (UTC) : {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Date/Heure système actuelle (Locale) : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    # 1. Comptage global par statut
    try:
        cursor.execute("""
            SELECT est_planifie, COUNT(*) 
            FROM activites 
            GROUP BY est_planifie;
        """)
        stats = cursor.fetchall()
        print("📊 Répartition des activités en base :")
        if not stats:
            print("   La table 'activites' est complètement vide.")
        for est_plan, count in stats:
            statut = "📅 PLANIFIÉES (Futur)" if est_plan == 1 else "🏃 RÉELLES (Passé)"
            print(f"   - {statut} : {count} lignes")
    except sqlite3.OperationalError as e:
        print(f"❌ Erreur lors de l'accès à la table 'activites' : {e}")
        conn.close()
        return

    # 2. Affichage exhaustif des éléments planifiés (est_planifie = 1)
    print("\n🔍 Liste complète de TOUS les éléments marqués comme 'PLANIFIÉS' en base :")
    print("-" * 80)
    cursor.execute("""
        SELECT id_activite, date_debut, id_sport, titre, charge_relative_score, duree_secondes
        FROM activites
        WHERE est_planifie = 1
        ORDER BY date_debut ASC;
    """)
    lignes_planifiees = cursor.fetchall()

    if not lignes_planifiees:
        print("   ⚠️ Aucun élément planifié (est_planifie = 1) n'existe actuellement en base.")
    else:
        for idx, (id_act, date_debut, sport, titre, charge, duree) in enumerate(lignes_planifiees, 1):
            duree_min = round(duree / 60.0, 1)
            print(f" [{idx}] ID: {id_act}")
            print(f"     📅 Date Début brute : {date_debut}")
            print(f"     🏃 Sport            : {sport}")
            print(f"     🏷️  Titre            : {titre}")
            print(f"     ⏱️  Durée            : {duree_min} min ({duree} sec)")
            print(f"     ⚡ Charge (Load)     : {charge} ICU")
            print("-" * 40)

    # 3. Test de la condition de filtrage temporel de l'application
    print("\n⚙️ Test du filtre temporel utilisé par Streamlit :")
    print("-" * 80)
    cursor.execute("""
        SELECT id_activite, date(date_debut), titre 
        FROM activites 
        WHERE est_planifie = 1 AND date(date_debut) >= date('now', 'localtime', '-1 day')
        ORDER BY date_debut ASC;
    """)
    filtrees = cursor.fetchall()
    print(f"➡️ Nombre de séances retenues par le filtre '>= date(now - 1 jour)' : {len(filtrees)}")
    for id_act, date_j, titre in filtrees:
        print(f"   • {date_j} : {titre} (ID: {id_act})")

    conn.close()
    print("=" * 80)

if __name__ == "__main__":
    inspecter_base()