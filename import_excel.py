"""Import des données depuis un fichier Excel (un onglet = une table).

Onglets reconnus : DT, ATX, UNITE, FAMILLE, SOUS-FAMILLE, ETAT, STATUT,
VALIDATION, BAREME, BMO, HCO, IMMOBILISATION, ERREURS, USER.
La colonne USR_MDP (mots de passe) n'est jamais importée.
"""
import sqlite3
import tempfile
from datetime import date, datetime
from pathlib import Path

import openpyxl

from database import SCHEMA

CORRESPONDANCES = {
    "SOUS-FAMILLE": "SOUS_FAMILLE",
    "BAREME": ("BAREME", {"BARE": "BAR_ID"}),
    "HCO": ("HCO", {
        "ID HCO": "HCO_ID",
        "ID BMO": "BMO_ID",
        "Date du relevé": "HCO_DATE_HC",
        "Valeur du relevé": "HCO_VALEUR_HC",
        "Obseravtions liées au relevé": "HCO_COMMENTAIRE",
        "Observations liées au relevé": "HCO_COMMENTAIRE",
    }),
}

COLONNES_EXCLUES = {"USR_MDP"}

ORDRE = ["DT", "ATX", "UNITE", "FAMILLE", "SOUS_FAMILLE", "ETAT", "STATUT",
         "VALIDATION", "BAREME", "USER", "BMO", "HCO", "IMMOBILISATION",
         "ERREURS"]

DATE_SEULE = {"BMO_DATEHA", "BMO_SOR", "BMO_DATEHC", "HCO_DATE_HC", "IMM_DEB_VAL"}


def normaliser(valeur, colonne):
    if valeur is None:
        return None
    if isinstance(valeur, datetime):
        if colonne in DATE_SEULE:
            return valeur.strftime("%Y-%m-%d")
        return valeur.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(valeur, date):
        return valeur.strftime("%Y-%m-%d")
    if isinstance(valeur, bool):
        return 1 if valeur else 0
    if isinstance(valeur, str):
        valeur = valeur.strip()
        return valeur or None
    if isinstance(valeur, float) and valeur.is_integer():
        return int(valeur)
    return valeur


def lire_onglets(chemin):
    classeur = openpyxl.load_workbook(chemin, read_only=True, data_only=True)
    tables = {}
    for nom_onglet in classeur.sheetnames:
        cible = CORRESPONDANCES.get(nom_onglet, nom_onglet)
        renames = {}
        if isinstance(cible, tuple):
            cible, renames = cible
        ws = classeur[nom_onglet]
        lignes = list(ws.iter_rows(values_only=True))
        if not lignes:
            continue
        entetes = [renames.get(str(e).strip(), str(e).strip()) if e is not None else None
                   for e in lignes[0]]
        lignes_data = []
        for ligne in lignes[1:]:
            if all(v is None or (isinstance(v, str) and not v.strip()) for v in ligne):
                continue
            dico = {}
            for entete, valeur in zip(entetes, ligne):
                if entete and entete not in COLONNES_EXCLUES:
                    dico[entete] = normaliser(valeur, entete)
            lignes_data.append(dico)
        tables[cible] = (entetes, lignes_data)
    return tables


def importer_excel(chemin, chemin_db=None):
    """Importe l'Excel dans une base neuve, puis remplace la base existante.

    Retourne un dictionnaire {table: nombre_de_lignes_importées}.
    """
    chemin_db = Path(chemin_db) if chemin_db else Path(__file__).parent / "bmo2.db"
    tables = lire_onglets(chemin)
    with tempfile.TemporaryDirectory() as tmp:
        temp_db = Path(tmp) / "import.db"
        conn = sqlite3.connect(temp_db)
        conn.executescript(SCHEMA)
        stats = {}
        for table in ORDRE:
            if table not in tables:
                continue
            entetes, lignes = tables[table]
            colonnes = [c for c in entetes
                        if any(c in l for l in lignes) and c != "HCO_ID"]
            valides = []
            for ligne in lignes:
                valeurs = [ligne.get(c) for c in colonnes]
                if any(v is not None for v in valeurs):
                    valides.append(valeurs)
            if not valides:
                continue
            placeholders = ", ".join("?" * len(colonnes))
            conn.executemany(
                f"INSERT OR IGNORE INTO {table} ({', '.join(colonnes)}) "
                f"VALUES ({placeholders})", valides)
            stats[table] = conn.execute(
                f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        orphelins = 0
        for table, colonne, cible in [("USER", "ATX_ID", "ATX_ID"),
                                      ("UNITE", "ATX_ID", "ATX_ID"),
                                      ("UNITE", "DT_ID", "DT_ID"),
                                      ("BMO", "UNI_ID", "UNI_ID"),
                                      ("BMO", "FAM_ID", "FAM_ID"),
                                      ("BMO", "SFA_ID", "SFA_ID")]:
            n = conn.execute(
                f"UPDATE {table} SET {colonne} = NULL "
                f"WHERE {colonne} IS NOT NULL AND {colonne} NOT IN "
                f"(SELECT {cible} FROM "
                f"{ {'ATX_ID': 'ATX', 'DT_ID': 'DT', 'UNI_ID': 'UNITE', 'FAM_ID': 'FAMILLE', 'SFA_ID': 'SOUS_FAMILLE'}[cible] })"
            ).rowcount
            orphelins += n
        conn.execute(
            """UPDATE BMO SET ID2 = printf('%06d', ID)
               WHERE COALESCE(ID2, '') <> printf('%06d', ID)""")
        conn.commit()
        conn.close()
        if orphelins:
            print(f"  {orphelins} références orphelines mises à NULL "
                  "(absentes du fichier Excel)")
        sauvegarde = chemin_db.with_suffix(".db.avant-import")
        if chemin_db.exists():
            sauvegarde.write_bytes(chemin_db.read_bytes())
        chemin_db.write_bytes(temp_db.read_bytes())
        if sauvegarde.exists():
            ancienne = sqlite3.connect(sauvegarde)
            try:
                droits = ancienne.execute(
                    "SELECT USR_LDAP, ADMIN, VISIBILITE FROM DROITS").fetchall()
            except sqlite3.OperationalError:
                droits = []
            ancienne.close()
            if droits:
                nouvelle = sqlite3.connect(chemin_db)
                nouvelle.executemany(
                    "INSERT OR REPLACE INTO DROITS (USR_LDAP, ADMIN, VISIBILITE) "
                    "VALUES (?, ?, ?)", droits)
                nouvelle.commit()
                nouvelle.close()
    return stats, sauvegarde


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage : python import_excel.py <fichier.xlsx>")
        sys.exit(1)
    stats, _ = importer_excel(sys.argv[1])
    for table, n in sorted(stats.items()):
        print(f"{table:20s} {n:6d} lignes")
    print("Import terminé.")
