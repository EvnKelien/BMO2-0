"""Base de données SQLite de BMO 2.0.

Reprend la structure de la base Access BMO.accdb (tables et jointures),
avec en plus la table INTERVENTIONS pour le suivi des interventions.

La base peut être posée sur un répertoire partagé : le journal « DELETE »
est le seul mode sûr sur un lecteur réseau, et busy_timeout laisse les
utilisateurs attendre leur tour en cas d'écriture simultanée.
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "bmo2.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS DT (
    DT_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    DT_LIBELLE TEXT
);

CREATE TABLE IF NOT EXISTS ATX (
    ATX_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    ATX_LIBELLE TEXT,
    DT_ID INTEGER REFERENCES DT(DT_ID)
);

CREATE TABLE IF NOT EXISTS UNITE (
    UNI_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    UNI_LIBELLE TEXT,
    ATX_ID INTEGER REFERENCES ATX(ATX_ID),
    DT_ID INTEGER REFERENCES DT(DT_ID)
);

CREATE TABLE IF NOT EXISTS FAMILLE (
    FAM_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    FAM_CODE TEXT,
    FAM_LIBELLE TEXT,
    FAM_TRI INTEGER
);

CREATE TABLE IF NOT EXISTS SOUS_FAMILLE (
    SFA_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    FAM_ID INTEGER REFERENCES FAMILLE(FAM_ID),
    SFA_CODE TEXT,
    SFA_LIBELLE TEXT,
    SFA_TRI INTEGER,
    IS_OBS INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ETAT (
    ETA_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    ETA_LIBELLE TEXT,
    ETA_TRI INTEGER
);

CREATE TABLE IF NOT EXISTS STATUT (
    STA_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    STA_LIBELLE TEXT,
    STA_TRI INTEGER
);

CREATE TABLE IF NOT EXISTS VALIDATION (
    VAL_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    VAL_LIBELLE TEXT,
    VAL_TRI INTEGER
);

CREATE TABLE IF NOT EXISTS BAREME (
    BAR_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    BAR_CODE TEXT,
    BAR_LIBELLE TEXT,
    ATX_ID INTEGER REFERENCES ATX(ATX_ID),
    BAR_ACTIF INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS TYPE_INTERVENTION (
    TYP_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    TYP_LIBELLE TEXT
);

CREATE TABLE IF NOT EXISTS USER (
    USR_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    USR_LDAP TEXT,
    USR_NOM TEXT,
    USR_PRENOM TEXT,
    USR_NOM_COMPLET TEXT,
    ATX_ID INTEGER REFERENCES ATX(ATX_ID),
    USR_HAB TEXT
);

CREATE TABLE IF NOT EXISTS BMO (
    ID INTEGER PRIMARY KEY AUTOINCREMENT,
    ID2 TEXT,
    FAM_ID INTEGER REFERENCES FAMILLE(FAM_ID),
    SFA_ID INTEGER REFERENCES SOUS_FAMILLE(SFA_ID),
    BMO_MAR TEXT,
    BMO_MOD TEXT,
    BMO_IMMAT TEXT,
    BMO_SERIE TEXT,
    BMO_BLINDAGE TEXT,
    UNI_ID INTEGER REFERENCES UNITE(UNI_ID),
    BMO_SITE TEXT,
    BMO_LOC TEXT,
    BMO_IMMO TEXT,
    BMO_OI TEXT,
    BAR_ID INTEGER REFERENCES BAREME(BAR_ID),
    STA_ID INTEGER REFERENCES STATUT(STA_ID),
    ETA_ID INTEGER REFERENCES ETAT(ETA_ID),
    BMO_DATEHA TEXT,
    BMO_VALHA REAL,
    BMO_FIN TEXT,
    BMO_REMP REAL,
    BMO_SOR TEXT,
    BMO_HEURES REAL,
    BMO_DATEHC TEXT,
    BMO_OBS TEXT,
    DTIN TEXT,
    DTUP TEXT,
    LDAP_IN TEXT,
    LDAP_UP TEXT,
    VAL_ID INTEGER REFERENCES VALIDATION(VAL_ID),
    BMO_OBSVAL TEXT
);

CREATE TABLE IF NOT EXISTS HCO (
    HCO_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    BMO_ID INTEGER,
    HCO_DATE_HC TEXT,
    HCO_VALEUR_HC REAL,
    HCO_COMMENTAIRE TEXT,
    DTIN TEXT,
    LDAP_IN TEXT
);

CREATE TABLE IF NOT EXISTS INTERVENTION (
    INT_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    BMO_ID INTEGER REFERENCES BMO(ID),
    TYP_ID INTEGER REFERENCES TYPE_INTERVENTION(TYP_ID),
    INT_DATE TEXT,
    INT_LIBELLE TEXT,
    INT_DESCRIPTION TEXT,
    INT_COUT REAL,
    INT_INTERVENANT TEXT,
    INT_HEURES REAL,
    INT_AVENIR INTEGER DEFAULT 0,
    DTIN TEXT,
    DTUP TEXT,
    LDAP_IN TEXT
);

CREATE TABLE IF NOT EXISTS BMO_PJ (
    PJ_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    BMO_ID INTEGER REFERENCES BMO(ID),
    PJ_TITLE TEXT,
    PJ_FILENAME TEXT,
    PJ_EXT TEXT,
    DTIN TEXT
);

CREATE TABLE IF NOT EXISTS ERREURS (
    ID INTEGER PRIMARY KEY AUTOINCREMENT,
    BMO_ID INTEGER,
    ERR_LIBELLE TEXT
);

CREATE TABLE IF NOT EXISTS IMMOBILISATION (
    IMM_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    IMM_LIBELLE TEXT,
    IMM_CLASSE TEXT,
    IMM_CLASSE_DES TEXT,
    IMM_ATX REAL,
    IMM_DEB_VAL TEXT,
    IMM_OI TEXT,
    IMM_FOU REAL,
    IMM_FOU_NOM TEXT,
    IMM_SERIE TEXT
);

CREATE TABLE IF NOT EXISTS T_BMO_HISTO_STATUT (
    HIS_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    BMO_ID INTEGER REFERENCES BMO(ID),
    HIS_DATE TEXT,
    HIS_LDAP TEXT,
    STA_AVANT INTEGER,
    STA_APRES INTEGER,
    HIS_COMMENTAIRE TEXT
);
"""

SEEDS = {
    "DT": ["(NULL, 'DT IdF Nord-Ouest')", "(NULL, 'DT IdF Sud-Est')",
           "(NULL, 'DT Nord')", "(NULL, 'DT Est')", "(NULL, 'DT Nord-Ouest')",
           "(NULL, 'DT Sud-Ouest')", "(NULL, 'DT Méditerranée')", "(NULL, 'DT Île de France')"],
    "ATX": ["(NULL, 'ATX (à compléter)', NULL)"],
    "UNITE": ["(NULL, 'Unité (à compléter)', NULL, NULL)"],
    "FAMILLE": ["(NULL, 'ABAT', 'Abatteuse', 1)",
                "(NULL, 'PORT', 'Porteur', 2)",
                "(NULL, 'DEBU', 'Débusqueur', 3)",
                "(NULL, 'BROY', 'Broyeur', 4)",
                "(NULL, 'TRAC', 'Tracteur', 5)",
                "(NULL, 'PELLE', 'Pelle mécanique', 6)",
                "(NULL, 'CHAR', 'Chariot télescopique', 7)",
                "(NULL, 'SSV', 'SSV / Véhicule de chantier', 8)",
                "(NULL, 'VL', 'Véhicule de liaison', 9)",
                "(NULL, 'AUTRE', 'Autre matériel', 10)"],
    "SOUS_FAMILLE": ["(NULL, 1, 'ABAT-CHA', 'Abatteuse sur chenilles', 1, 0)",
                     "(NULL, 1, 'ABAT-ROU', 'Abatteuse sur roues', 2, 0)",
                     "(NULL, 2, 'PORT-CHA', 'Porteur sur chenilles', 1, 0)",
                     "(NULL, 2, 'PORT-ROU', 'Porteur sur roues', 2, 0)",
                     "(NULL, 4, 'BROY-RC', 'Broyeur radiocommandé', 1, 0)",
                     "(NULL, 4, 'BROY-PORT', 'Broyeur sur porteur', 2, 0)",
                     "(NULL, 5, 'TRAC-AGR', 'Tracteur agricole', 1, 0)",
                     "(NULL, 6, 'PELLE-CHA', 'Pelle sur chenilles', 1, 0)"],
    "ETAT": ["(NULL, 'Bon', 1)", "(NULL, 'Moyen', 2)",
             "(NULL, 'Mauvais', 3)", "(NULL, 'Épave', 4)"],
    "STATUT": ["(NULL, 'En service', 1)", "(NULL, 'En maintenance', 2)",
               "(NULL, 'En panne', 3)", "(NULL, 'En attente d''affectation', 4)",
               "(NULL, 'Sorti du parc', 5)", "(NULL, 'En commande', 6)"],
    "VALIDATION": ["(NULL, 'Non validé', 1)", "(NULL, 'En cours de validation', 2)",
                   "(NULL, 'Validé', 3)"],
    "TYPE_INTERVENTION": ["(NULL, 'Révision / entretien périodique')",
                          "(NULL, 'Réparation')",
                          "(NULL, 'Contrôle réglementaire')",
                          "(NULL, 'Panne')",
                          "(NULL, 'Amélioration / équipement')",
                          "(NULL, 'Autre')"],
    "BAREME": ["(NULL, 'STD', 'Barème standard', NULL, 1)"],
}


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    for table, rows in SEEDS.items():
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        if count == 0:
            for row in rows:
                conn.execute(f"INSERT INTO {table} VALUES {row}")
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Base créée : {DB_PATH}")
