"""Base de données SQLite de BMO 2.0.

Reprend la structure de la base Access BMO.accdb (tables et jointures),
avec en plus la table INTERVENTIONS pour le suivi des interventions.

La base peut être posée sur un répertoire partagé : le journal « DELETE »
est le seul mode sûr sur un lecteur réseau, et busy_timeout laisse les
utilisateurs attendre leur tour en cas d'écriture simultanée.
"""
import os
import shutil
import sqlite3
import time
from datetime import datetime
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

CREATE TABLE IF NOT EXISTS DROITS (
    USR_LDAP TEXT PRIMARY KEY,
    ADMIN INTEGER DEFAULT 0,
    VISIBILITE TEXT DEFAULT 'atx'
);

CREATE TABLE IF NOT EXISTS GEO_CACHE (
    CP TEXT PRIMARY KEY,
    LAT REAL,
    LON REAL,
    DATE_ECHEC TEXT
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

CREATE TABLE IF NOT EXISTS STATUT_SINISTRE (
    SST_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    SST_LIBELLE TEXT,
    SST_TRI INTEGER
);

-- v2.0.4 (R6) : types de sinistre. Seul l'incendie est implemente pour
-- l'instant ; les autres types sont reserves (TYP_ACTIF = 0).
CREATE TABLE IF NOT EXISTS TYPE_SINISTRE (
    TYP_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    TYP_LIBELLE TEXT,
    TYP_ACTIF INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS SINISTRE (
    SIN_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    BMO_ID INTEGER NOT NULL REFERENCES BMO(ID),
    SIN_DATE TEXT,
    SIN_HDEP TEXT,
    SIN_HMAI TEXT,
    SIN_COMMUNE TEXT,
    SIN_CP TEXT,
    SIN_FORET TEXT,
    SIN_GPS TEXT,
    INT_ONF INTEGER DEFAULT 0,
    INT_POMPIERS INTEGER DEFAULT 0,
    INT_GENDARMERIE INTEGER DEFAULT 0,
    SIN_BRIGADE TEXT,
    SIN_PROPRIETE TEXT,
    SIN_ATTELE TEXT,
    SIN_ENTRETIENS TEXT,
    SIN_TRAVAUX TEXT,
    SIN_CIRCONSTANCES TEXT,
    SIN_CONDUITE TEXT,
    SIN_DEGATS TEXT,
    SIN_TOPO TEXT,
    CH_NOM TEXT,
    CH_PRENOM TEXT,
    CH_FONCTION TEXT,
    CH_TEL TEXT,
    CH_BLESSE INTEGER DEFAULT 0,
    CH_HOSPITALISE INTEGER DEFAULT 0,
    CH_CHOQUE INTEGER DEFAULT 0,
    CH_AUTRE INTEGER DEFAULT 0,
    CH_BLESSURES TEXT,
    CH_PERMIS TEXT,
    CH_CACES TEXT,
    CH_AUTORISATION TEXT,
    CDTX_NOM TEXT,
    CDTX_PRENOM TEXT,
    CDTX_TEL TEXT,
    CDTX_MEL TEXT,
    RUP_NOM TEXT,
    RUP_PRENOM TEXT,
    RUP_TEL TEXT,
    RUP_MEL TEXT,
    DATX_NOM TEXT,
    DATX_PRENOM TEXT,
    DATX_TEL TEXT,
    DATX_MEL TEXT,
    SIN_STATUT INTEGER REFERENCES STATUT_SINISTRE(SST_ID),
    SIN_TYPE INTEGER REFERENCES TYPE_SINISTRE(TYP_ID),
    DTIN TEXT,
    LDAP_IN TEXT,
    DTUP TEXT,
    LDAP_UP TEXT
);

CREATE TABLE IF NOT EXISTS SINISTRE_PJ (
    PJ_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    SIN_ID INTEGER NOT NULL REFERENCES SINISTRE(SIN_ID),
    PJ_NOM TEXT,
    PJ_TYPE TEXT,
    PJ_TAILLE INTEGER,
    PJ_FICHIER TEXT,
    PJ_DATE TEXT,
    PJ_LDAP TEXT
);

-- v2.1.0 : mode déconnecté — n° unique des saisies déjà rapatriées depuis
-- une fiche terrain (empêche d'importer deux fois le même fichier).
CREATE TABLE IF NOT EXISTS TERRAIN_IMPORT (
    UUID TEXT PRIMARY KEY,
    TYPE TEXT,
    RAPATRIE_LE TEXT,
    RAPATRIE_PAR TEXT,
    NOTE TEXT
);

CREATE TABLE IF NOT EXISTS DEMANDE_EXCEPTION (
    ID INTEGER PRIMARY KEY AUTOINCREMENT,
    UUID TEXT,
    TYPE TEXT,
    CONTENU TEXT,
    FICHIER_NOM TEXT,
    DEMANDE_PAR TEXT,
    DEMANDE_LE TEXT,
    MOTIF TEXT,
    ETAT TEXT DEFAULT 'en attente',
    DECIDE_PAR TEXT,
    DECIDE_LE TEXT,
    COMMENTAIRE TEXT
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
    "DT": [
            ("(83, 'DT CENTRE-OUEST AQUITAINE')"),
            ("(84, 'DT BOURGOGNE FRANCHE-COMTE')"),
            ("(85, 'DT SEINE NORD')"),
            ("(86, 'DT GRAND-EST')"),
            ("(87, 'DT MIDI-MEDITERRANEE')"),
            ("(88, 'DT AUVERGNE RHONE-ALPES')"),
            ("(92, 'SIEGE')"),
            ("(9025, 'DR LA REUNION')"),
    ],
    "ATX": [
            ("(8360, 'ATX CENTRE-OUEST AQUITAINE', 83)"),
            ("(8435, 'ATX BOURGOGNE FRANCHE-COMTE', 84)"),
            ("(8540, 'ATX SEINE NORD', 85)"),
            ("(8655, 'ATX LORRAINE CHAMPAGNE ARDENNES', 86)"),
            ("(8656, 'ATX RHIN VOSGES', 86)"),
            ("(8755, 'ATX MIDI-MEDITERRANEE', 87)"),
            ("(8830, 'ATX AUVERGNE RHONE-ALPES', 88)"),
            ("(9026, 'ATX LA REUNION', 9025)"),
            ("(9287, 'POLE GRAINES ET PLANTS PNRGF', 92)"),
    ],
    "UNITE": [
            ("(836005, 'UP VAL DE LOIRE', 8360, 83)"),
            ("(836006, 'UP BERRY BOURBONNAIS', 8360, 83)"),
            ("(836008, 'UP POITOU CHARENTES', 8360, 83)"),
            ("(836018, 'UP COA - OUEST', 8360, 83)"),
            ("(836019, 'UP COA - AQUITAINE', 8360, 83)"),
            ("(843511, 'UP  FRANCHE-COMTE NORD', 8435, 84)"),
            ("(843516, 'UP BOURGOGNE EST', 8435, 84)"),
            ("(843517, 'UP BOURGOGNE-OUEST', 8435, 84)"),
            ("(843520, 'UP FRANCHE-COMTE SUD', 8435, 84)"),
            ("(854001, 'SERVICE FONCTIONNEL AGENCE TRAVAUX - DIRECTION TERRITORIALE SEINE-NORD', 8540, 85)"),
            ("(854004, 'UP  HAUTS DE FRANCE', 8540, 85)"),
            ("(854010, 'UP NORMANDIE', 8540, 85)"),
            ("(854015, 'UNITE EXPLOITATION FORESTIERE', 8540, 85)"),
            ("(854016, 'UP VERSAILLES', 8540, 85)"),
            ("(854018, 'UP DE FONTAINEBLEAU', 8540, 85)"),
            ("(865502, 'UP MEURTHE-ET-MOSELLE', 8655, 86)"),
            ("(865503, 'UP BAR-LE-DUC', 8655, 86)"),
            ("(865504, 'UP VERDUN', 8655, 86)"),
            ("(865505, 'UP METZ', 8655, 86)"),
            ("(865507, 'UP VOSGES OUEST', 8655, 86)"),
            ("(865515, 'UP ARDENNES', 8655, 86)"),
            ("(865516, 'UP AUBE/MARNE', 8655, 86)"),
            ("(865517, 'UP HAUTE-MARNE', 8655, 86)"),
            ("(865602, 'UP NORD-ALSACE', 8656, 86)"),
            ("(865603, 'UP SCHIRMECK', 8656, 86)"),
            ("(865604, 'UP HAUT-RHIN', 8656, 86)"),
            ("(865606, 'UP TRAVAUX PUBLICS', 8656, 86)"),
            ("(865609, 'UP SARREBOURG', 8656, 86)"),
            ("(865610, 'UP VOSGES MONTAGNE', 8656, 86)"),
            ("(875510, 'UP ALPINE', 8755, 87)"),
            ("(875514, 'UP PROVENCE', 8755, 87)"),
            ("(875515, 'UP HERAULT GARD LOZERE', 8755, 87)"),
            ("(875516, 'UNITE DE GESTION DES ENGINS ET MATERIELS', 8755, 87)"),
            ("(875517, 'UP AUDE PYRENEES-ORIENTALES', 8755, 87)"),
            ("(875518, 'UP ALPES-MARITIMES  VAR', 8755, 87)"),
            ("(875519, 'UP MIDI PYRENEES OUEST', 8755, 87)"),
            ("(875520, 'UP MIDI PYRENEES EST', 8755, 87)"),
            ("(875521, 'UNITE EXPLOITATION PAR CABLE', 8755, 87)"),
            ("(875591, 'UP MIDI PYRENEES EST - POLE MV', 8755, 87)"),
            ("(883002, 'UP AIN RHONE LOIRE', 8830, 88)"),
            ("(883003, 'UP DROME ARDECHE', 8830, 88)"),
            ("(883004, 'UP ISERE', 8830, 88)"),
            ("(883005, 'UP SAVOIE', 8830, 88)"),
            ("(883006, 'UP HAUTE SAVOIE', 8830, 88)"),
            ("(883007, 'UP MONTAGNES AUVERGNE', 8830, 88)"),
            ("(902602, 'UP NORD-EST', 9026, 9025)"),
            ("(902603, 'UP SUD-OUEST', 9026, 9025)"),
            ("(902604, 'UP MAFATE COTE-SOUS-LE-VENT', 9026, 9025)"),
            ("(928735, 'UP PEPINIERE DES ESSARTS', 9287, 92)"),
    ],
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
    "ETAT": [
            ("(1, 'Bon', 1)"),
            ("(2, 'Moyen', 2)"),
            ("(3, 'Mauvais', 3)"),
            ("(4, 'Réformé', 4)"),
    ],
    "STATUT": [
            ("(1, 'Actif', 1)"),
            ("(2, 'En réserve - mulet', 2)"),
            ("(3, 'Immobilisé - panne longue', 3)"),
            ("(4, 'Revente programmée', 4)"),
            ("(5, 'Sortie', 5)"),
            ("(6, 'LOA - LLD', 6)"),
    ],
    "VALIDATION": [
            ("(1, 'A valider', 1)"),
            ("(2, 'A corriger', 2)"),
            ("(3, 'Validé', 3)"),
    ],
    "TYPE_INTERVENTION": ["(NULL, 'Révision / entretien périodique')",
                          "(NULL, 'Réparation')",
                          "(NULL, 'Contrôle réglementaire')",
                          "(NULL, 'Panne')",
                          "(NULL, 'Amélioration / équipement')",
                          "(NULL, 'Autre')"],
    "STATUT_SINISTRE": [
            ("(1, 'Déclaré', 1)"),
            ("(2, 'Expertise faite', 2)"),
            ("(3, 'Clôturé', 3)"),
    ],
    "TYPE_SINISTRE": [
            ("(1, 'Incendie', 1)"),
            ("(2, 'Bris machine', 0)"),
            ("(3, 'Vandalisme', 0)"),
            ("(4, 'Vol', 0)"),
    ],
    "BAREME": [
            ("(2, '23BR01', 'BROYEUR DE BRANCHES COBRA', 9026, 1)"),
            ("(6, '23CHPI', 'CHARGEUR A PINCE', 9026, 1)"),
            ("(5, '23DEBQ', 'DEBUSQUEUR', 9026, 1)"),
            ("(4, '23PORT', 'PORTEUR PONSSE', 9026, 1)"),
            ("(3, '23TAB1', 'TETE ABATTAGE PONSSE', 9026, 1)"),
            ("(7, '23TREQ', 'TRACTEUR EQUIPE', 9026, 1)"),
            ("(11, '2CCHEN', 'CHENILLARD', 8360, 1)"),
            ("(84, '2CCOV1', 'OUTILS TRAVAIL DU SOL', 8360, 0)"),
            ("(9, '2CGPEQ', 'PELLE 6-15 T ÉQUIPÉE', 8360, 1)"),
            ("(13, '2CLOC1', 'AUTRES MATÉRIELS EN LOCATION', 8360, 1)"),
            ("(14, '2CMPEQ', 'PELLE < 6T ÉQUIPÉE', 8360, 1)"),
            ("(10, '2CMTRQ', 'TRACT. < 80 CV ÉQ.', 8360, 1)"),
            ("(15, '2CPIEQ', 'PELLE >15 T ÉQUIPÉE', 8360, 1)"),
            ("(12, '2CPOEN', 'PORTE-ENGIN', 8360, 1)"),
            ("(85, '2CREM1', 'REMORQUE > 3,5 T', 8360, 0)"),
            ("(1, '2CROBQ', 'ROBOT ÉQUIPÉ', 8360, 1)"),
            ("(8, '2CTREQ', 'TRACT. 80-200 CV ÉQ.', 8360, 1)"),
            ("(16, '2CTRGQ', 'TRACT. > 200 CV ÉQ.', 8360, 1)"),
            ("(72, '2FCHEN', 'CHENILLARD', 8435, 1)"),
            ("(17, '2FMPEQ', 'MINI-PELLE', 8435, 1)"),
            ("(71, '2FTRBR', 'TRACTEUR ÉQUIPÉ PRÉVISIONNEL', 8435, 1)"),
            ("(70, '2FTREQ', 'TRACTEUR ÉQUIPÉ RÉAL', 8435, 1)"),
            ("(77, '2ICAMM', 'CAMION-REMORQUE MATE', 8540, 1)"),
            ("(74, '2IDEBQ', 'DÉBUSQUEUR', 8540, 1)"),
            ("(75, '2IGPEQ', 'PELLE 6-15 T ÉQUIPÉE', 8540, 1)"),
            ("(76, '2IMPEQ', 'MINI-PELLE ÉQ (<6 T)', 8540, 1)"),
            ("(73, '2ITREQ', 'TRACT EQUIP 80-200', 8540, 1)"),
            ("(101, '2ITRGQ', 'TRACT. EQUIPE >200 CV', 8540, 1)"),
            ("(78, '2LABAT', 'ABATTEUSE', 8656, 1)"),
            ("(86, '2LCAB1', 'CAMION 8*4', 8656, 0)"),
            ("(81, '2LCABM', 'CÂBLE MAT', 8655, 1)"),
            ("(87, '2LCAG1', 'CAMION GRUE', 8656, 0)"),
            ("(80, '2LCAMM', 'CAMION-REMORQUE MAT', 8656, 1)"),
            ("(18, '2LCAMM', 'CAMION-REMORQUE MAT', 8655, 1)"),
            ("(19, '2LCHEG', 'CHENILLARD >200 CV', 8655, 1)"),
            ("(29, '2LCHEG', 'CHENILLARD >200 CV', 8656, 1)"),
            ("(30, '2LCHEN', 'CHENILLAR<200', 8656, 1)"),
            ("(31, '2LCOMP', 'COMPACTEUR', 8656, 1)"),
            ("(32, '2LDEBQ', 'DÉBUSQUEUR', 8656, 1)"),
            ("(33, '2LDIV1', 'MATERIELS DIVERS', 8656, 1)"),
            ("(20, '2LDIV1', 'MATERIELS DIVERS', 8655, 1)"),
            ("(21, '2LDRON', 'DRONE', 8655, 1)"),
            ("(34, '2LDRON', 'DRONE', 8656, 1)"),
            ("(35, '2LGPEQ', 'PELLE 6-15 T ÉQUIPÉE', 8656, 1)"),
            ("(22, '2LGPEQ', 'PELLE 6-15 T ÉQUIPÉE', 8655, 1)"),
            ("(36, '2LMPEQ', 'MINI-PELLE ÉQ.(<6 T)', 8656, 1)"),
            ("(23, '2LMPEQ', 'MINI-PELLE ÉQ.(<6 T)', 8655, 1)"),
            ("(24, '2LMTRQ', 'MICRO TRACT ÉQUIP<80', 8655, 1)"),
            ("(37, '2LNIVL', 'NIVEULEUSE', 8656, 1)"),
            ("(38, '2LPEAR', 'PELLEAR. >6T ÉQ', 8656, 1)"),
            ("(25, '2LPIEQ', 'PELLE INFRA>15T ÉQUI', 8655, 1)"),
            ("(39, '2LPIEQ', 'PELLE INFRA>15T ÉQUI', 8656, 1)"),
            ("(40, '2LPOEN', 'PORTE-ENGIN', 8656, 1)"),
            ("(41, '2LPORT', 'PORTEUR', 8656, 1)"),
            ("(42, '2LROBQ', 'ROBOT ÉQUIPÉ', 8656, 1)"),
            ("(26, '2LROBQ', 'ROBOT ÉQUIPÉ', 8655, 1)"),
            ("(88, '2LTR06', 'CHENILLARD', 8655, 0)"),
            ("(43, '2LTREQ', 'TRACT. ÉQ. 80-200 CV', 8656, 1)"),
            ("(27, '2LTREQ', 'TRACT. ÉQ. 80-200 CV', 8655, 1)"),
            ("(44, '2LTRGQ', 'TRACT. ÉQUIP >200 CV', 8656, 1)"),
            ("(28, '2LTRGQ', 'TRACT. ÉQUIP >200 CV', 8655, 1)"),
            ("(89, '2MCA03', 'CAMION PL 6*4 > 16 t', 8755, 0)"),
            ("(45, '2MCABM', 'CÂBLE MAT', 8755, 1)"),
            ("(46, '2MCAMM', 'CAMION-REMORQUE MATE', 8755, 1)"),
            ("(47, '2MCHEN', 'CHENILLARD <200 CV', 8755, 1)"),
            ("(48, '2MDCHN', 'DÉCHIQUET SUR CHENIL', 8755, 1)"),
            ("(49, '2MDEBQ', 'DÉBUSQUEUR', 8755, 1)"),
            ("(50, '2MMPEQ', 'MINI-PELLE ÉQUI <6T', 8755, 1)"),
            ("(90, '2MMT10', 'DÉCHIQUETEUSE CHEN.', 8755, 0)"),
            ("(51, '2MMTRQ', 'TRACTEUR VERGER', 8755, 1)"),
            ("(52, '2MPIEQ', 'PELLE INFRA >15 T ÉQ', 8755, 1)"),
            ("(91, '2MTR06', 'TRACTEURS < 150 CV', 8755, 0)"),
            ("(92, '2MTREP', 'TRACT. ÉPAR. >80 CV', 8755, 1)"),
            ("(53, '2MTREQ', 'TRACT ÉQUIPÉ 80-200', 8755, 1)"),
            ("(54, '2MTRGQ', 'TRACTEUR ÉQUIPÉ >200', 8755, 1)"),
            ("(93, '2RBR17', 'OUTILS TOUTES PELLES', 8830, 0)"),
            ("(94, '2RBR18', 'TONDOBROYEUR', 8830, 0)"),
            ("(55, '2RBULL', 'BULLDOZER', 8830, 1)"),
            ("(56, '2RCAMM', 'CAMION-REMORQUE MATE', 8830, 1)"),
            ("(57, '2RCHPI', 'CHARGEUR À PINCE', 8830, 1)"),
            ("(58, '2RGPAR', 'PELLE ARAIGNÉE >10 T', 8830, 1)"),
            ("(59, '2RGPEQ', 'PELLE 6-15 T ÉQUIPÉE', 8830, 1)"),
            ("(60, '2RMPAR', 'MINI-PEL ARAIG ÉQ <6', 8830, 1)"),
            ("(61, '2RMPEQ', 'MINI-PELLE ÉQUI <6T', 8830, 1)"),
            ("(62, '2RMTRQ', 'MICRO TRACT ÉQU < 80', 8830, 1)"),
            ("(63, '2RPEAR', 'PELLE ARAIGNÉE >6 T', 8830, 1)"),
            ("(64, '2RPIEQ', 'PELLE INFRA >15 T ÉQ', 8830, 1)"),
            ("(95, '2RPL27', 'PELLE MARAIS', 8830, 0)"),
            ("(65, '2RPOEN', 'PORTE-ENGIN', 8830, 1)"),
            ("(96, '2RTR17', 'TRACTEUR < 150 CV', 8830, 0)"),
            ("(97, '2RTR18', 'TRACTEUR > 150 CV', 8830, 0)"),
            ("(66, '2RTRBP', 'TRACT ÉQUI BROY PIER', 8830, 1)"),
            ("(67, '2RTREQ', 'TRACT ÉQUI 80-200', 8830, 1)"),
            ("(68, '2RTRGQ', 'TRACTEUR ÉQUIPÉ >200', 8830, 1)"),
            ("(98, 'OCSYR1', 'OUVRIER SYLVICULTEUR', 8360, 1)"),
            ("(69, 'OLDIV1', 'OF ACHATS SUR BAREME', 8656, 1)"),
            ("(99, 'OMMECA', 'OUVRIER MECANICIEN', 8755, 1)"),
            ("(100, 'OMSYR1', 'OUVRIER SYLVICULTEUR', 8755, 1)"),
    ],
}


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


INDEXES = [
    "CREATE INDEX IF NOT EXISTS IDX_HCO_BMO ON HCO(BMO_ID)",
    "CREATE INDEX IF NOT EXISTS IDX_INTERVENTION_BMO ON INTERVENTION(BMO_ID)",
    "CREATE INDEX IF NOT EXISTS IDX_HISTO_BMO ON T_BMO_HISTO_STATUT(BMO_ID)",
    "CREATE INDEX IF NOT EXISTS IDX_BMO_PJ ON BMO_PJ(BMO_ID)",
    "CREATE INDEX IF NOT EXISTS IDX_BMO_UNI ON BMO(UNI_ID)",
    "CREATE INDEX IF NOT EXISTS IDX_BMO_FAM ON BMO(FAM_ID)",
    "CREATE INDEX IF NOT EXISTS IDX_BMO_STA ON BMO(STA_ID)",
    "CREATE INDEX IF NOT EXISTS IDX_SINISTRE_BMO ON SINISTRE(BMO_ID)",
    "CREATE INDEX IF NOT EXISTS IDX_SINISTRE_PJ ON SINISTRE_PJ(SIN_ID)",
]

RETENTION_SAUVEGARDES_JOURS = 30
_derniere_sauvegarde = None


def sauvegarde_quotidienne():
    """Copie la base dans sauvegardes/ a la premiere ouverture de chaque jour,
    et supprime les sauvegardes de plus de 30 jours. Ne leve jamais d'erreur :
    une sauvegarde impossible ne doit pas empecher d'utiliser l'application."""
    global _derniere_sauvegarde
    jour = datetime.now().strftime("%Y-%m-%d")
    if _derniere_sauvegarde == jour:
        return
    _derniere_sauvegarde = jour
    try:
        chemin = Path(DB_PATH)
        if not chemin.exists():
            return
        dossier = chemin.parent / "sauvegardes"
        dossier.mkdir(exist_ok=True)
        cible = dossier / f"bmo2_{jour}.db"
        if not cible.exists():
            temp = dossier / (cible.name + ".tmp")
            sauvegarde_coherente(chemin, temp)
            os.replace(temp, cible)
            os.utime(cible)
        limite = time.time() - RETENTION_SAUVEGARDES_JOURS * 86400
        for ancienne in dossier.glob("bmo2_*.db"):
            if ancienne.stat().st_mtime < limite:
                ancienne.unlink()
    except OSError:
        pass


def sauvegarde_coherente(chemin, cible_temp):
    """Copie la base de facon coherente meme si elle est modifiee pendant la
    copie, via l'API de sauvegarde de SQLite (page par page). Repli sur une
    copie de fichier simple si l'API echoue (base verrouillee par exemple)."""
    source = dest = None
    try:
        source = sqlite3.connect(chemin)
        dest = sqlite3.connect(cible_temp)
        source.backup(dest)
    except sqlite3.Error:
        shutil.copy2(chemin, cible_temp)
        return
    finally:
        if source is not None:
            source.close()
        if dest is not None:
            dest.close()


def migrer_geo_cache(conn):
    """Ajoute la colonne DATE_ECHEC a GEO_CACHE sur les bases creees avant
    la version 2.0. Elle distingue un code postal inconnu (echec definitif,
    aucune nouvelle tentative) d'un echec reseau (nouvelle tentative apres
    24 h). Idempotent."""
    colonnes = [ligne[1] for ligne in conn.execute("PRAGMA table_info(GEO_CACHE)")]
    if colonnes and "DATE_ECHEC" not in colonnes:
        conn.execute("ALTER TABLE GEO_CACHE ADD COLUMN DATE_ECHEC TEXT")


def migrer_fin_vers_remplacement(conn):
    """Recopie une seule fois l'ancien champ 'Fin de vie' (BMO_FIN) dans
    'Année de remplacement prévue' (BMO_REMP) pour les engins qui n'ont pas
    encore d'année de remplacement. Idempotent : ne touche qu'aux lignes où
    BMO_REMP est vide."""
    conn.execute(
        """UPDATE BMO SET BMO_REMP = CAST(BMO_FIN AS REAL)
           WHERE (BMO_REMP IS NULL)
             AND BMO_FIN IS NOT NULL AND TRIM(BMO_FIN) <> ''""")


def dossier_pj():
    """Dossier des pièces jointes des sinistres : pieces_sinistres/ a côté de
    la base. Calculé à chaque appel car les tests repointent DB_PATH."""
    return Path(DB_PATH).parent / "pieces_sinistres"


def migrer_encadrement(conn):
    """v2.2.0 : l'encadrement du sinistre est simplifie — un champ unique
    'Nom et prenom' par role (CTX / RUP / DATX) a la place des deux champs
    Nom + Prenom. Les nouvelles colonnes _CONTACT sont creees si besoin et
    les anciennes valeurs sont recopiees sans perte (Nom + Prenom concatenez).
    Idempotent."""
    colonnes = [ligne[1] for ligne in conn.execute("PRAGMA table_info(SINISTRE)")]
    if not colonnes:
        return
    for prefixe in ("CDTX", "RUP", "DATX"):
        contact = prefixe + "_CONTACT"
        if contact not in colonnes:
            conn.execute(f"ALTER TABLE SINISTRE ADD COLUMN {contact} TEXT")
        # recopie systématique (et idempotente) des anciens champs Nom +
        # Prénom encore renseignés sans champ Contact (fiches modifiées
        # entre deux mises à jour de l'application par exemple).
        if prefixe + "_NOM" in colonnes:
            conn.execute(
                f"""UPDATE SINISTRE SET {contact} =
                    TRIM(COALESCE({prefixe}_NOM, '') || ' '
                         || COALESCE({prefixe}_PRENOM, ''))
                    WHERE {contact} IS NULL
                      AND COALESCE(TRIM(COALESCE({prefixe}_NOM, '')
                          || ' ' || COALESCE({prefixe}_PRENOM, '')), '') <> ''""")
    note = [ligne[1] for ligne in conn.execute("PRAGMA table_info(TERRAIN_IMPORT)")]
    if note and "NOTE" not in note:
        conn.execute("ALTER TABLE TERRAIN_IMPORT ADD COLUMN NOTE TEXT")


def migrer_sinistres(conn):
    """v2.0.4 : deux adaptations pour les bases creees avant cette version.
    1) R6 : la colonne SIN_TYPE (type de sinistre) est ajoutee a SINISTRE si
       elle n'existe pas encore.
    2) R7 : le statut 2 est renomme 'Expertise faite' (il s'appelait
       'En cours'). Idempotent : ne renomme que l'ancien libelle."""
    colonnes = [ligne[1] for ligne in conn.execute("PRAGMA table_info(SINISTRE)")]
    if colonnes and "SIN_TYPE" not in colonnes:
        conn.execute("ALTER TABLE SINISTRE ADD COLUMN SIN_TYPE "
                     "INTEGER REFERENCES TYPE_SINISTRE(TYP_ID)")
    conn.execute("UPDATE STATUT_SINISTRE SET SST_LIBELLE = 'Expertise faite' "
                 "WHERE SST_ID = 2 AND SST_LIBELLE = 'En cours'")


def migrer_id2(conn):
    """Option A (v2.0.1) : ID2 est toujours l'ID BMO au format 000000.
    Recalcule ID2 partout ou il ne correspond pas exactement a l'ID,
    y compris les valeurs saisies a la main ou absentes. Idempotent."""
    conn.execute(
        """UPDATE BMO SET ID2 = printf('%06d', ID)
           WHERE COALESCE(ID2, '') <> printf('%06d', ID)""")


def init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    migrer_geo_cache(conn)
    migrer_fin_vers_remplacement(conn)
    migrer_id2(conn)
    migrer_sinistres(conn)
    migrer_encadrement(conn)
    for index in INDEXES:
        conn.execute(index)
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
