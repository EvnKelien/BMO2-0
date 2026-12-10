"""BMO 2.0 — lanceur silencieux.

Double-cliquez sur ce fichier pour lancer l'application sans fenêtre noire.
Le navigateur s'ouvre tout seul. Les messages de diagnostic sont écrits
dans journal.txt, à côté de la base de données.
"""
import os
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

DOSSIER = Path(__file__).parent
sys.path.insert(0, str(DOSSIER))
JOURNAL = DOSSIER / "journal.txt"

# v2.0.3 : la page de lancement s'ouvre avant TOUT le reste (chargement des
# composants, verification pip, preparation de la base) : retour visuel
# immediat au double-clic, meme sur un partage reseau lent.
import webbrowser
from demarrage import ecrire_page_demarrage

# v2.0.4 (R8) : on mémorise si la page de lancement a bien été ouverte.
# Si oui, c'est elle qui emmène l'utilisateur vers l'application et le
# filet de sécurité « ouvrir_navigateur_quand_pret » ne doit PAS se
# déclencher : sinon deux onglets s'ouvrent (doublon signalé).
_page = ecrire_page_demarrage()
PAGE_DEMARRAGE_OUVERTE = False
if _page:
    PAGE_DEMARRAGE_OUVERTE = bool(webbrowser.open(_page.as_uri()))


def journal(message):
    try:
        with open(JOURNAL, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}\n")
    except OSError:
        pass


try:
    import flask
    import openpyxl
except ImportError:
    journal("Composants manquants : installation en cours (premier lancement)...")
    Flags = 0x08000000 if sys.platform == "win32" else 0
    subprocess.run([sys.executable, "-m", "pip", "install", "--user", "-r",
                    str(DOSSIER / "requirements.txt")], creationflags=Flags)
    try:
        import flask
        import openpyxl
    except ImportError:
        journal("ERREUR : l'installation automatique a échoué. "
                "Lancez Lancer_BMO_2.0.bat pour voir le message complet.")
        raise

from database import DB_PATH, init_db, sauvegarde_quotidienne, get_db
from app import app, arreter_instance_precedente, ouvrir_navigateur_quand_pret


def copier_icone_locale():
    """Copie l'icone dans un dossier local du poste : Windows affiche
    mal les icones de raccourci pointant vers un partage reseau, la copie
    locale corrige definitivement l'icone blanche du Bureau."""
    import shutil
    try:
        source = DOSSIER / "icone BMO.ico"
        if not source.exists():
            return
        cible = Path(os.environ.get("LOCALAPPDATA", DOSSIER)) / "BMO 2.0"
        cible.mkdir(parents=True, exist_ok=True)
        destination = cible / "icone BMO.ico"
        if not destination.exists() or destination.stat().st_mtime < source.stat().st_mtime:
            shutil.copy2(source, destination)
    except OSError:
        pass


try:
    copier_icone_locale()
    init_db()
    sauvegarde_quotidienne()
    conn = get_db()
    nb_engins = conn.execute("SELECT COUNT(*) FROM BMO").fetchone()[0]
    conn.close()
    journal(f"Base : {DB_PATH}")
    if nb_engins == 0:
        journal("ATTENTION : la base est vide. "
                "Importez le fichier « Données BMO.xlsx » depuis la page Import.")
    else:
        journal(f"{nb_engins} engins dans le parc.")
    arreter_instance_precedente()
    # R8 : ouvrir un onglet seulement si la page de lancement n'a pas pu.
    if not PAGE_DEMARRAGE_OUVERTE:
        threading.Thread(target=ouvrir_navigateur_quand_pret, daemon=True).start()
    app.run(host="127.0.0.1", port=5000, threaded=True, debug=False)
except Exception as e:
    journal(f"ERREUR au lancement : {e}")
    raise
