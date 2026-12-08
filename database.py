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
    "ATX": ["(1, 'ATX (à compléter)', NULL)"],
    "UNITE": ["(NULL, 'Unité (à compléter)', 1, NULL)"],
    "FAMILLE": [
            ("(1, 'CAM', 'Camion et véhicules', 1)"),
            ("(2, 'CHE', 'Chenillards', 2)"),
            ("(3, 'ECH', 'Engins de chantiers', 3)"),
            ("(4, 'EXP', 'Engins d''exploitation', 4)"),
            ("(5, 'OAD', 'Outils d''ateliers et divers', 5)"),
            ("(6, 'OCH', 'Outils de chantiers', 6)"),
            ("(7, 'PEL', 'Pelles', 7)"),
            ("(8, 'REM', 'Remorques et roulottes', 8)"),
            ("(9, 'TRA', 'Tracteurs', 9)"),
            ("(10, 'GEO', 'Géomatique', 10)"),
    ],
    "SOUS_FAMILLE": [
            ("(1, 1, 'CAM_4HD', '4x4 hors DFCI', 1, 0)"),
            ("(2, 1, 'CAM_4SD', '4x4 spécifique DFCI', 2, 0)"),
            ("(27, 4, 'EXP_ABA', 'Abatteuses', 1, 0)"),
            ("(61, 1, 'CAM_AUT', 'Autres CAM (à préciser dans la zone ''Observations'')', 10, 0)"),
            ("(26, 3, 'ECH_AUT', 'Autres ECH (à préciser dans la zone ''Observations'')', 14, 1)"),
            ("(63, 10, 'GEO_AUT', 'Autres GEO (à préciser dans la zone ''Observations'')', 2, 1)"),
            ("(46, 6, 'OCH_AUT', 'Autres OCH (à préciser dans la zone ''Observations'')', 15, 1)"),
            ("(55, 8, 'REM_AUT', 'Autres REM (à préciser dans la zone ''Observations'')', 4, 1)"),
            ("(32, 6, 'OCH_BRO', 'Broyeur à axe horizontal', 1, 0)"),
            ("(12, 2, 'CHE_400', 'Broyeur auto-tracté sur chenilles >400 CV', 3, 0)"),
            ("(10, 2, 'CHE_100', 'Broyeur auto-tracté sur chenilles 100<CV<200', 1, 0)"),
            ("(11, 2, 'CHE_200', 'Broyeur auto-tracté sur chenilles 200<CV<400', 2, 0)"),
            ("(58, 9, 'TRA_BS4', 'Broyeur auto-tracté sur pneus >400CV', 3, 0)"),
            ("(56, 9, 'TRA_BI2', 'Broyeur auto-tracté sur pneus 100<CV<200', 1, 0)"),
            ("(57, 9, 'TRA_BI4', 'Broyeur auto-tracté sur pneus 200<CV<400', 2, 0)"),
            ("(34, 6, 'OCH_BRH', 'Broyeur faible largeur (pour pelle ou robot) à axe horizontal', 3, 0)"),
            ("(33, 6, 'OCH_BRV', 'Broyeur faible largeur (pour pelle ou robot) à axe vertical', 2, 0)"),
            ("(13, 3, 'ECH_BUL', 'Bull', 1, 0)"),
            ("(28, 4, 'EXP_CAB', 'Câble mat de débardage', 2, 0)"),
            ("(3, 1, 'CAM_GRU', 'Camion - Poids >3T500 (avec grue)', 3, 0)"),
            ("(4, 1, 'CAM_SGR', 'Camion - Poids >3T500 (sans grue)', 4, 0)"),
            ("(6, 1, 'CAM_BI3', 'Camion benne - Plateau - Fourgons - Poids < 3T500', 6, 0)"),
            ("(5, 1, 'CAM_BE3', 'Camion benne - Plateau - Fourgons - Poids = 3T500', 5, 0)"),
            ("(7, 1, 'CAM_SRE', 'Camion semi-remorque - Poids >3T500', 7, 0)"),
            ("(14, 3, 'ECH_CHE', 'Chariot élévateur', 2, 0)"),
            ("(31, 5, 'OAD_POM', 'Compresseur, pompe, etc', 1, 0)"),
            ("(35, 6, 'OCH_CUL', 'Cultivateur à dents - Canadien - Chisel', 4, 0)"),
            ("(62, 10, 'GEO_DRO', 'Drone', 1, 0)"),
            ("(36, 6, 'OCH_EPA', 'Epareuse - Lamier - Sécateur - Groupe de broyage', 5, 0)"),
            ("(37, 6, 'OCH_GIR', 'Girobroyeur à axe vertical', 6, 0)"),
            ("(38, 6, 'OCH_MAE', 'Matériel électrique : Deb-Tron électrique, croissant mécanique, taille-haies, etc', 7, 0)"),
            ("(39, 6, 'OCH_MAT', 'Matériel thermique : Deb-Tron thermique - Croissant mécanique, taille-haies, etc', 8, 0)"),
            ("(15, 3, 'ECH_MIC', 'Micro-tracteur <50cv ', 3, 0)"),
            ("(48, 7, 'PEL_MI2', 'Mini-pelle - Poids < 6T', 2, 0)"),
            ("(16, 3, 'ECH_MIN', 'Mini-tracteur 50<CV<80', 4, 0)"),
            ("(17, 3, 'ECH_NIV', 'Niveleuse', 5, 0)"),
            ("(51, 7, 'PEL_ARA', 'Pelle araignée', 5, 0)"),
            ("(50, 7, 'PEL_CHE', 'Pelle sur chenilles - Poids > 6T', 4, 0)"),
            ("(49, 7, 'PEL_PNE', 'Pelle sur pneus - Poids > 6T', 3, 0)"),
            ("(22, 3, 'ECH_POC', 'Porte outil sur chenilles ≤100CV', 10, 0)"),
            ("(21, 3, 'ECH_POP', 'Porte outils sur pneus ≤100 CV', 9, 0)"),
            ("(29, 4, 'EXP_POR', 'Porteur', 3, 0)"),
            ("(40, 6, 'OCH_PUL', 'Pulvérisateur', 9, 0)"),
            ("(8, 1, 'CAM_QUA', 'Quadricycle - Quad et auto-quad 4X4 - 6X6', 8, 0)"),
            ("(41, 6, 'OCH_REM', 'Remorque de débardage', 10, 0)"),
            ("(53, 8, 'REM_I35', 'Remorque porte engins et remorques plateaux - Poids <3T500', 2, 0)"),
            ("(52, 8, 'REM_S35', 'Remorque porte engins et remorques plateaux - Poids >3T500', 1, 0)"),
            ("(20, 3, 'ECH_R15', 'Robot radio-commandé 150>CV>200', 8, 0)"),
            ("(18, 3, 'ECH_R35', 'Robot radio-commandé 35<CV<70', 6, 0)"),
            ("(19, 3, 'ECH_R70', 'Robot radio-commandé 70>CV>150', 7, 0)"),
            ("(23, 3, 'ECH_RSO', 'Rogneuse de souche', 11, 0)"),
            ("(42, 6, 'OCH_ROT', 'Rotovator - Fraise - Préparateur sol', 11, 0)"),
            ("(54, 8, 'REM_ROU', 'Roulotte de chantier (abri) - Poids <3T500', 3, 0)"),
            ("(24, 3, 'ECH_TEL', 'Télescopique', 12, 0)"),
            ("(25, 3, 'ECH_TON', 'Tondeuse auto-portée (immatriculée ou non)', 13, 0)"),
            ("(43, 6, 'OCH_TON', 'Tondo broyeur à axe horizontal', 12, 0)"),
            ("(44, 6, 'OCH_TON', 'Tonne à eau', 13, 0)"),
            ("(59, 9, 'TRA_FI2', 'Tracteur agricole et/ou forestier 80<CV<200', 4, 0)"),
            ("(60, 9, 'TRA_FS2', 'Tracteur agricole et/ou forestier CV>200', 5, 0)"),
            ("(30, 4, 'EXP_DEB', 'Tracteur débusqueur - treuil, pince ou grue', 4, 0)"),
            ("(45, 6, 'OCH_TRE', 'Treuil, tablier et lame', 14, 0)"),
            ("(9, 1, 'CAM_VUT', 'Véhicule utilitaire', 9, 0)"),
    ],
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
