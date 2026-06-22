import sqlite3
import os

DB_PATH = "/app/data/nutricoaching.db"

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    """Initialise de manière robuste le schéma unique de la base de données SQLite."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # --- 1. TABLES DE RÉFÉRENCE ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS types_sport (
        id_sport TEXT PRIMARY KEY,
        nom TEXT NOT NULL,
        met_facteur REAL NOT NULL,
        sudation_defaut REAL DEFAULT 1.0
    );
    """)
    
    # Sécurité d'altération si la table types_sport existait déjà
    try:
        cursor.execute("ALTER TABLE types_sport ADD COLUMN sudation_defaut REAL DEFAULT 1.0;")
    except sqlite3.OperationalError:
        pass

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS types_nutrition (
        id_nutrition TEXT PRIMARY KEY,
        nom TEXT NOT NULL,
        description TEXT
    );
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS types_objective_ou_cible (  -- Sécurisation du nommage
        id_objectif TEXT PRIMARY KEY,
        nom TEXT NOT NULL,
        description TEXT
    );
    """)
    
    # Alias de secours pour éviter les plantages si d'autres modules pointent vers 'types_objectif'
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS types_objectif (
        id_objectif TEXT PRIMARY KEY,
        nom TEXT NOT NULL,
        description TEXT
    );
    """)
    
    # --- 2. TABLE PROFIL ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS profil (
        id_profil INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT,
        date_naissance TEXT,
        poids REAL,
        masse_grasse REAL,
        bmr INTEGER,
        id_nutrition TEXT,
        id_objectif TEXT,
        taux_sudation_lh REAL DEFAULT 1.0,
        sodium_sueur_mgl REAL DEFAULT 900.0,
        FOREIGN KEY (id_nutrition) REFERENCES types_nutrition(id_nutrition)
    );
    """)
    
    # Unification et lissage des migrations précédentes (Sécurité)
    for col, defaut in [("taux_sudation_lh", "1.0"), ("sodium_sueur_mgl", "900.0")]:
        try:
            cursor.execute(f"ALTER TABLE profil ADD COLUMN {col} REAL DEFAULT {defaut};")
        except sqlite3.OperationalError:
            pass

    # --- 3. TABLE ACTIVITÉS ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS activites (
        id_activite TEXT PRIMARY KEY,
        id_profil INTEGER,
        source_plateforme TEXT,
        id_source_externe TEXT,
        id_sport TEXT,
        date_debut TEXT,
        duree_secondes INTEGER,
        charge_cardiaque_trimp REAL,
        charge_relative_score REAL,
        depense_energetique_joules REAL,
        depense_energetique_kcal INTEGER,
        fc_moyenne INTEGER,
        fc_maximale INTEGER,
        puissance_moyenne_w INTEGER,
        puissance_normalisee_w INTEGER,
        rpe INTEGER,
        titre TEXT,
        description_notes TEXT,
        est_entrainement_clef BOOLEAN DEFAULT 0,
        est_planifie INTEGER DEFAULT 0,
        FOREIGN KEY(id_profil) REFERENCES profil(id_profil) ON DELETE CASCADE,
        FOREIGN KEY(id_sport) REFERENCES types_sport(id_sport)
    );
    """)
    
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_activites_date_profil ON activites(id_profil, date_debut);")
    
    try:
        cursor.execute("ALTER TABLE activites ADD COLUMN est_planifie INTEGER DEFAULT 0;")
    except sqlite3.OperationalError:
        pass

    # --- 4. TABLE NUTRITION CONSOMMÉE ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS nutrition_consommee (
        id_consommation INTEGER PRIMARY KEY AUTOINCREMENT,
        date_consommation DATE NOT NULL,
        nom_aliment_ou_recette TEXT NOT NULL,
        calories INTEGER NOT NULL,
        proteines_g REAL NOT NULL,
        lipides_g REAL NOT NULL,
        glucides_g REAL NOT NULL,
        source_api TEXT DEFAULT 'FatSecret'
    );
    """)

    # --- 5. TABLE INGRÉDIENTS BOISSON ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ingredients_boisson (
        id_ingredient TEXT PRIMARY KEY,
        nom TEXT NOT NULL,
        glucides_100g REAL NOT NULL,
        proteines_100g REAL NOT NULL,
        lipides_100g REAL NOT NULL,
        sodium_mg_100g REAL NOT NULL
    );
    """)

    # --- 6. INJECTION ET SYNCHRONISATION DES CONSTANTES ---
    
    # Sports enrichis avec sudation horaire par défaut (L/h)
    sports = [
        ('CYCLING', 'Cyclisme', 8.0, 0.8),
        ('RUNNING', 'Course à pied', 9.8, 1.2),
        ('STRENGTH', 'Musculation', 5.0, 0.5),
        ('WeightTraining', 'Musculation (Gym)', 5.0, 0.5),
        ('Gym', 'Gymnastique / Force', 4.0, 0.4),
        ('Ride', 'Vélo (Générique)', 7.5, 0.8),
        ('Run', 'Course (Générique)', 9.8, 1.2)
    ]
    for sp in sports:
        cursor.execute("""
            INSERT INTO types_sport (id_sport, nom, met_facteur, sudation_defaut) VALUES (?, ?, ?, ?)
            ON CONFLICT(id_sport) DO UPDATE SET met_facteur=excluded.met_facteur, sudation_defaut=excluded.sudation_defaut;
        """, sp)

    diets = [
        ('CARB_CYCLING', 'Carb Cycling', 'Alternance de jours hauts, modérés et bas en glucides.'),
        ('KETOGENIC', 'Cétogène (Keto)', 'Restriction drastique des glucides.'),
        ('BALANCED', 'Équilibré', 'Répartition macro-nutritionnelle standard.')
    ]
    cursor.executemany("INSERT OR IGNORE INTO types_nutrition (id_nutrition, nom, description) VALUES (?, ?, ?);", diets)
    
    objectifs = [
        ('RECOMP', 'Recomposition', 'Optimisation ratio masse maigre / masse grasse.'),
        ('CUT', 'Sèche', 'Déficit calorique contrôlé.')
    ]
    for obj in objectifs:
        cursor.execute("INSERT OR IGNORE INTO types_objective_ou_cible VALUES (?, ?, ?);", obj)
        cursor.execute("INSERT OR IGNORE INTO types_objectif VALUES (?, ?, ?);", obj)
        
    ingredients = [
        ('TAPIOCA', 'Tapioca (Manioc)', 88.0, 0.0, 0.0, 4.0),
        ('WHEY', 'Protéine de Whey', 3.0, 80.0, 2.0, 160.0),
        ('AMANDE', 'Purée d\'amandes blanches', 6.0, 22.0, 56.0, 5.0),
        ('FRUCTOSE', 'Fructose', 100.0, 0.0, 0.0, 0.0),
        ('SALT', 'Sel de table', 0.0, 0.0, 0.0, 38758.0)
    ]
    cursor.executemany("INSERT OR IGNORE INTO ingredients_boisson VALUES (?, ?, ?, ?, ?, ?);", ingredients)
        
    conn.commit()
    conn.close()
    print("[SQLite] Base de données Nutri-Coaching synchronisée et initialisée.")


# --- 7. FONCTIONS DE MANIPULATION DU PROFIL ---

def lire_profil():
    """Retourne la ligne unique de l'athlète (ID=1) alignée sur le connecteur."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT nom, date_naissance, poids, masse_grasse, bmr, id_nutrition, id_objectif, taux_sudation_lh, sodium_sueur_mgl 
        FROM profil 
        WHERE id_profil = 1;
    """)
    row = cursor.fetchone()
    conn.close()
    return row 

def sauvegarder_profil(nom, date_naissance, poids, masse_grasse, bmr, id_nutrition, id_objectif, taux_sudation, sodium_sueur):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM profil WHERE id_profil = 1;")
    if cursor.fetchone()[0] > 0:
        cursor.execute("""
            UPDATE profil 
            SET nom = ?, date_naissance = ?, poids = ?, masse_grasse = ?, bmr = ?, id_nutrition = ?, id_objectif = ?, 
                taux_sudation_lh = ?, sodium_sueur_mgl = ?
            WHERE id_profil = 1;
        """, (nom, date_naissance, poids, masse_grasse, bmr, id_nutrition, id_objectif, taux_sudation, sodium_sueur))
    else:
        cursor.execute("""
            INSERT INTO profil (id_profil, nom, date_naissance, poids, masse_grasse, bmr, id_nutrition, id_objectif, taux_sudation_lh, sodium_sueur_mgl)
            VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (nom, date_naissance, poids, masse_grasse, bmr, id_nutrition, id_objectif, taux_sudation, sodium_sueur))
    conn.commit()
    conn.close()


# --- 8. QUERIES DE LECTURE ANALYTIQUE ET PRÉVISIONNELLE ---

def lire_historique_activites():
    """Récupère l'historique des activités réelles exécutées (passé)."""
    conn = get_connection()
    cursor = conn.cursor()
    query = """
        SELECT date(date_debut) as date_j, ts.nom as sport, titre, ROUND(duree_secondes / 60.0, 1) as duree_min,
               charge_relative_score, depense_energetique_kcal, a.id_sport
        FROM activites a
        JOIN types_sport ts ON a.id_sport = ts.id_sport
        WHERE a.est_planifie = 0
        ORDER BY date_debut DESC;
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    return rows

def lire_prochaines_sorties_longues():
    """Récupère l'agenda prévisionnel importé d'Intervals.icu (futur à J+7)."""
    conn = get_connection()
    cursor = conn.cursor()
    query = """
        SELECT id_activite, date(date_debut) as date_j, a.id_sport, titre, ROUND(duree_secondes / 60.0, 1) as duree_min,
               charge_relative_score
        FROM activites a
        WHERE a.est_planifie = 1 AND date(date_debut) >= date('now', '-1 day')
        ORDER BY date_debut ASC;
    """
    cursor.execute(query)
    rows = cursor.fetchall()
    conn.close()
    return rows

def lire_nutrition_totale_du_jour(date_cible):
    conn = get_connection()
    cursor = conn.cursor()
    query = """
        SELECT COALESCE(SUM(calories), 0), COALESCE(SUM(proteines_g), 0), COALESCE(SUM(lipides_g), 0), COALESCE(SUM(glucides_g), 0)
        FROM nutrition_consommee WHERE date(date_consommation) = date(?);
    """
    cursor.execute(query, (date_cible,))
    stats = cursor.fetchone()
    conn.close()
    return {"cal": int(stats[0]), "prot": int(stats[1]), "lip": int(stats[2]), "glu": int(stats[3])}