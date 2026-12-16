"""BMO 2.0 — application web locale de gestion du parc d'équipements.

Structure issue de la base Access BMO.accdb, enrichie du suivi des
interventions et du module de déclaration de sinistres (incendie).
Lancement : python app.py  (ou double-clic sur Lancer_BMO_2.0.bat sous Windows)
Version : 2.0.3 (voir CHANGELOG.md)
"""
# v2.0.3 : la page de lancement s'ouvre AVANT tout chargement lourd (Flask,
# base reseau...), pour un retour visuel immediat au double-clic. Ce bloc
# ne s'execute que quand le fichier est lance directement (python app.py),
# jamais quand app est importe (tests, lanceur .pyw qui s'en charge).
if __name__ == "__main__":
    import webbrowser
    from demarrage import ecrire_page_demarrage
    _page_demarrage = ecrire_page_demarrage()
    # v2.0.4 (R8) : on mémorise si la page de lancement a bien été ouverte.
    # Si oui, c'est elle qui emmène l'utilisateur vers l'application et le
    # filet de sécurité (thread « ouvrir_navigateur_quand_pret ») ne doit PAS
    # se déclencher : sinon deux onglets s'ouvrent (doublon signalé).
    PAGE_DEMARRAGE_OUVERTE = False
    if _page_demarrage:
        PAGE_DEMARRAGE_OUVERTE = bool(webbrowser.open(_page_demarrage.as_uri()))

import base64
import csv
import getpass
import hashlib
import html
import io
import json
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, send_file, session, url_for)

from database import DB_PATH, get_db as ouvrir_connexion
from database import dossier_pj, init_db, sauvegarde_quotidienne
from fiche_terrain import construire_fiche, VERSION_FICHE
from import_excel import importer_excel

APP_VERSION = "2.2.3"

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True


def charger_secret():
    """Cle de session sans valeur en dur : variable d'environnement
    BMO_SECRET_KEY si elle existe, sinon fichier secret genere une fois pour
    toutes dans le dossier local du poste : LOCALAPPDATA / BMO 2.0 / secret.txt."""
    secret = os.environ.get("BMO_SECRET_KEY", "").strip()
    if secret:
        return secret
    dossier = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "BMO 2.0"
    fichier = dossier / "secret.txt"
    try:
        if fichier.exists():
            contenu = fichier.read_text(encoding="utf-8").strip()
            if contenu:
                return contenu
        dossier.mkdir(parents=True, exist_ok=True)
        secret = secrets.token_hex(32)
        fichier.write_text(secret, encoding="utf-8")
        return secret
    except OSError:
        return secrets.token_hex(32)


app.secret_key = charger_secret()

UTILISATEUR = "local"

ADMIN_INITIAUX = {"tc33703", "lb22918"}
# v2.2.0 : l'administrateur est destinataire systématique du mail d'alerte
# d'encadrement d'un sinistre incendie.
MEL_ADMIN = "thomas.carrette@onf.fr"

STATUT_SORTIE = "Sortie"
VALIDATION_A_VALIDER = 1
VALIDATION_A_CORRIGER = 2
VALIDATION_VALIDE = 3
CHAMPS_EXPLOITATION = {"STA_ID", "ETA_ID", "BMO_VALHA", "BMO_DATEHC",
                       "BMO_SITE", "UNI_ID"}

# ---------------------------------------------------------------- sinistres
# Statuts d'un sinistre (table STATUT_SINISTRE) ; la cloture (3) est
# reservee a l'administrateur.
SINISTRE_DECLARE = 1
SINISTRE_CLOTURE = 3
# Pieces jointes : photos, PDF et documents Office, ~10 Mo max par fichier,
# stockees dans pieces_sinistres/ a cote de la base (voir database.dossier_pj).
TAILLE_PJ_MAX = 10 * 1024 * 1024
EXTENSIONS_PJ = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".pdf",
                 ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
                 ".odt", ".ods", ".msg")


def identifiant_session():
    # S9 : la surcharge par BMO_USER (usage tests/dev) n'est acceptee que si
    # la variable BMO_PERMETTRE_SURCHARGE = 1 ; sinon l'identifiant Windows
    # de la session ouverte fait foi.
    if os.environ.get("BMO_PERMETTRE_SURCHARGE") == "1":
        surcharge = os.environ.get("BMO_USER", "").strip()
        if surcharge:
            return surcharge.lower()
    return getpass.getuser().strip().lower()


def utilisateur_courant():
    if "utilisateur" in g:
        return g.utilisateur
    login = identifiant_session()
    ligne = get_db().execute(
        """SELECT U.USR_NOM, U.USR_PRENOM, U.USR_NOM_COMPLET, U.ATX_ID,
                  D.ADMIN, D.VISIBILITE
           FROM USER U
           LEFT JOIN DROITS D ON UPPER(D.USR_LDAP) = UPPER(U.USR_LDAP)
           WHERE UPPER(U.USR_LDAP) = ?""", (login.upper(),)).fetchone()
    if login in ADMIN_INITIAUX:
        u = {"login": login, "nom": login, "admin": True,
             "atx_id": ligne["ATX_ID"] if ligne else None, "tout": True}
    elif ligne is not None and ligne["ADMIN"]:
        u = {"login": login,
             "nom": ligne["USR_NOM_COMPLET"] or login, "admin": True,
             "atx_id": ligne["ATX_ID"], "tout": True}
    elif ligne is not None:
        u = {"login": login,
             "nom": ligne["USR_NOM_COMPLET"] or login, "admin": False,
             "atx_id": ligne["ATX_ID"],
             "tout": ligne["VISIBILITE"] == "tout"}
    else:
        u = None
    # v2.1.0 : vue de test « utilisateur » pour les administrateurs. L'admin
    # garde la vue de TOUT le parc (tout = True) mais perd les fonctions
    # réservées aux admins (admin = False), comme convenu.
    if u is not None and u["admin"] and session.get("vue_utilisateur"):
        u = dict(u)
        u["admin"] = False
        u["vue_test"] = True
    g.utilisateur = u
    return u


def filtre_atx():
    u = utilisateur_courant()
    if u is None or u["admin"] or u["tout"]:
        return None
    return u["atx_id"] if u["atx_id"] is not None else -1


def ldap_courant():
    u = utilisateur_courant()
    return u["login"] if u else identifiant_session()


def exiger_admin():
    u = utilisateur_courant()
    if u is None or not u["admin"]:
        abort(403)
    return u


@app.before_request
def controler_acces():
    if request.blueprint == "static" or request.endpoint is None:
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and not meme_origine():
        abort(403)
    sauvegarde_quotidienne()
    if utilisateur_courant() is None:
        return render_template("acces_refuse.html",
                               login=identifiant_session()), 403


def meme_origine():
    """S3 : protection CSRF. Un POST venu d'un autre site (Origine ou Referer
    d'un autre hote) est refuse. Les navigateurs envoient l'entete Origin sur
    chaque POST de formulaire ; s'il est absent (navigateur ancien ou client
    non navigateur, qui ne portent pas de session), la requete est acceptee."""
    en_tete = request.headers.get("Origin") or request.headers.get("Referer")
    if not en_tete:
        return True
    try:
        hote = urllib.parse.urlsplit(en_tete).netloc
    except ValueError:
        return False
    return hote == request.host


@app.after_request
def en_tetes_securite(reponse):
    """S7 : en-tetes de securite de base pour l'interface web locale."""
    reponse.headers["X-Content-Type-Options"] = "nosniff"
    reponse.headers["X-Frame-Options"] = "DENY"
    reponse.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    reponse.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://unpkg.com; "
        "style-src 'self' 'unsafe-inline' https://unpkg.com; "
        "img-src 'self' data: https://tile.openstreetmap.org; "
        "connect-src 'self'; font-src 'self'; frame-ancestors 'none'")
    return reponse


def get_db():
    if "db" not in g:
        g.db = ouvrir_connexion()
        g.db.execute("PRAGMA journal_mode = DELETE")
        g.db.execute("PRAGMA busy_timeout = 30000")
    return g.db


@app.teardown_appcontext
def fermer_connexion(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def arreter_instance_precedente():
    """Arrete proprement une instance BMO 2.0 qui tournerait encore sur le
    port 5000 (par exemple une version precedente jamais fermee). Sans cela,
    la nouvelle instance ne peut pas demarrer et le navigateur affiche
    l'ancienne version. Ne fait rien si le port est libre."""
    if sys.platform != "win32":
        return
    essai = socket.socket()
    try:
        essai.bind(("127.0.0.1", 5000))
        essai.close()
        return
    except OSError:
        pass
    finally:
        essai.close()
    script = ("Get-NetTCPConnection -LocalPort 5000 -State Listen | "
              "Select-Object -ExpandProperty OwningProcess -Unique | "
              "ForEach-Object { $p = Get-Process -Id $_ -ErrorAction SilentlyContinue; "
              "if ($p -and $p.ProcessName -like 'python*') { Stop-Process -Id $p.Id -Force } }")
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", script],
                       creationflags=0x08000000, timeout=20)
        time.sleep(1)
    except Exception:
        pass


@app.errorhandler(sqlite3.OperationalError)
def erreur_base(exception):
    """R3 : la page « base occupee » couvre aussi les autres pannes d'acces
    SQLite (base verrouillee, fichier injoignable sur le partage reseau,
    erreur disque) au lieu d'une page d'erreur technique."""
    message = str(exception).lower()
    if any(mot in message for mot in ("locked", "unable to open", "disk i/o")):
        return render_template("base_occupee.html"), 503
    raise exception


@app.errorhandler(413)
def erreur_fichier_trop_gros(exception):
    """S6 : fichier d'import au-dela de la limite (50 Mo)."""
    flash("Fichier trop volumineux : la limite est de 50 Mo.", "erreur")
    return redirect(url_for("importer"))


def journaliser(message):
    """S10 : detail technique d'une erreur dans journal.txt (a cote de
    l'application), jamais affiche a l'utilisateur."""
    try:
        with open(Path(__file__).parent / "journal.txt", "a",
                  encoding="utf-8") as journal:
            journal.write(f"[{now()}] {message}\n")
    except OSError:
        pass


def jeton_formulaire():
    """R4 : jeton anti-double-soumission. Un jeton unique est prepare pour
    chaque formulaire affiche et consomme au premier envoi."""
    jeton = uuid.uuid4().hex
    jetons = session.setdefault("jetons", [])
    jetons.append(jeton)
    del jetons[:-50]
    session.modified = True
    return jeton


def jeton_valide():
    jeton = request.form.get("jeton", "")
    jetons = session.get("jetons", [])
    if jeton and jeton in jetons:
        jetons.remove(jeton)
        session.modified = True
        return True
    return False


def refuser_double_envoi(url_retour):
    flash("Ce formulaire a deja ete envoye (ou la page a expire). "
          "La saisie a ete ignoree.", "erreur")
    return redirect(url_retour)


@app.route("/vue-utilisateur", methods=["POST"])
def activer_vue_utilisateur():
    """v2.1.0 : bascule temporaire « vue utilisateur » pour les admins.
    Uniquement une RÉDUCTION de droits (jamais une élévation) : l'admin voit
    tout le parc mais perd les fonctions réservées aux admins, pour vérifier
    ce que voit un agent. Revenir : bouton du bandeau ou /vue-admin."""
    exiger_admin()
    session["vue_utilisateur"] = True
    flash("Vue utilisateur activée : vous voyez tout le parc, comme un agent "
          "sans les fonctions d'administration. Le bandeau en haut permet de "
          "revenir.", "ok")
    return redirect(url_for("accueil"))


@app.route("/vue-admin", methods=["POST"])
def revenir_vue_admin():
    if utilisateur_courant() is None:
        abort(403)
    session.pop("vue_utilisateur", None)
    flash("Vous retrouvez vos droits d'administrateur.", "ok")
    return redirect(url_for("accueil"))


@app.route("/quitter", methods=["POST"])
def quitter():
    def arreter():
        time.sleep(0.5)
        os._exit(0)
    threading.Thread(target=arreter, daemon=True).start()
    return render_template("quitter.html")


@app.template_filter("heures")
def heures(value):
    """Affiche un nombre d'heures en entier arrondi au plus proche,
    avec un espace comme separateur de milliers (ex. 1260.5 -> "1 261 h")."""
    if value is None or value == "":
        return ""
    try:
        n = int(float(value) + 0.5)
    except (TypeError, ValueError):
        return value
    return f"{n:,}".replace(",", " ") + " h"


@app.template_filter("montant")
def montant(value):
    """Affiche un montant en euros avec separateur de milliers et 2 decimales
    a la francaise (ex. 24500 -> "24 500,00 €")."""
    if value is None or value == "":
        return ""
    try:
        x = float(value)
    except (TypeError, ValueError):
        return value
    entier, dec = f"{x:.2f}".split(".")
    entier = f"{int(entier):,}".replace(",", " ")
    return entier + "," + dec + " €"


@app.template_filter("frdate")
def frdate(value):
    if not value:
        return ""
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return value


@app.template_filter("idbmo")
def id_bmo(value):
    """Affiche l'ID BMO sur 6 chiffres completes par des zeros
    (ex. 42 -> "000042"), comme le champ ID2 de la base Access."""
    if value is None or value == "":
        return ""
    try:
        return f"{int(value):06d}"
    except (TypeError, ValueError):
        return value


@app.template_filter("tardif")
def tardif(sinistre):
    """Vrai si la declaration a ete faite plus de 24 h apres le sinistre
    (document a remplir dans les 24 h de l'incendie)."""
    if not sinistre["SIN_DATE"] or not sinistre["DTIN"]:
        return False
    try:
        constate = datetime.strptime(str(sinistre["SIN_DATE"])[:10], "%Y-%m-%d")
        declare = datetime.strptime(str(sinistre["DTIN"])[:10], "%Y-%m-%d")
    except ValueError:
        return False
    return declare - constate > timedelta(days=1)


@app.template_filter("qui")
def filtre_qui(ldap):
    """v2.0.5 : affiche « Prénom NOM » au lieu du code LDAP dans l'interface.
    La recherche dans la table USER est insensible à la casse et mise en
    cache le temps de la requête (une seule lecture par page). Si
    l'utilisateur est inconnu (pas de ligne dans USER), le LDAP est
    conservé : on ne perd jamais l'information."""
    if not ldap:
        return ""
    cache = getattr(g, "noms_utilisateurs", None)
    if cache is None:
        cache = g.noms_utilisateurs = {}
    cle = str(ldap).upper()
    if cle not in cache:
        ligne = get_db().execute(
            """SELECT USR_NOM_COMPLET, USR_PRENOM, USR_NOM FROM USER
               WHERE UPPER(USR_LDAP) = ?""", (cle,)).fetchone()
        nom = None
        if ligne is not None:
            nom = (ligne["USR_NOM_COMPLET"]
                   or f"{ligne['USR_PRENOM'] or ''} {ligne['USR_NOM'] or ''}".strip()
                   or None)
        cache[cle] = nom or str(ldap)
    return cache[cle]


FICHIER_ICONE = Path(__file__).parent / "icone BMO.ico"


@app.route("/icone-bmo.ico")
def icone_bmo():
    """Sert le fichier icone BMO.ico a la racine du projet : sert de logo
    dans la barre du haut et de favicon de l'onglet (une seule image a
    maintenir)."""
    return send_file(FICHIER_ICONE, mimetype="image/x-icon")


# ------------------------------------------------------------ saisies securisees
# R5 : les dates sont controlees au format AAAA-MM-JJ.
DATE_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# R6 : bornes numeriques pragmatiques (valeur saisie, borne basse, borne haute).
BORNES = {
    "BMO_VALHA": (0, 10_000_000, "La valeur d'achat"),
    "BMO_HEURES": (0, 100_000, "Le compteur H/km"),
    "BMO_REMP": (1950, 2100, "L'annee de remplacement"),
    "HCO_VALEUR_HC": (0, 100_000, "Le compteur horaire"),
    "INT_COUT": (0, 1_000_000, "Le cout de l'intervention"),
    "INT_HEURES": (0, 10_000, "Le nombre d'heures"),
}


def date_valide(texte):
    if not texte:
        return True
    if not DATE_ISO.fullmatch(texte):
        return False
    try:
        datetime.strptime(texte, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def nombre_sur(texte, champ):
    """S5 : convertit une saisie en nombre sans jamais lever d'exception.
    Renvoie (valeur, message) ; message est None si la saisie est correcte
    ou vide (None est alors renvoye)."""
    brut = (texte or "").strip().replace(",", ".")
    if brut == "":
        return None, None
    try:
        valeur = float(brut)
    except ValueError:
        return None, (f"Le champ « {champ} » doit être un nombre "
                      f"(point ou virgule comme séparateur décimal).")
    if champ in BORNES:
        bas, haut, libelle = BORNES[champ]
        if not (bas <= valeur <= haut):
            return None, (f"{libelle} doit être compris entre {bas} et "
                          f"{haut:,}".replace(",", " ") + ".")
    return valeur, None


REFERENTIELS = {
    "dt": {
        "table": "DT", "libelle": "Directions Territoriales",
        "champs": [("DT_LIBELLE", "Libellé", "texte")],
        "colonnes": [("DT_ID", "N°"), ("DT_LIBELLE", "Libellé")],
    },
    "atx": {
        "table": "ATX", "libelle": "Agences Travaux (ATX)",
        "champs": [("ATX_LIBELLE", "Libellé", "texte"),
                   ("DT_ID", "Direction territoriale", "fk:DT:DT_ID:DT_LIBELLE")],
        "colonnes": [("ATX_ID", "N°"), ("ATX_LIBELLE", "Libellé"),
                     ("DT_LIBELLE", "Direction territoriale")],
        "jointures": ["LEFT JOIN DT ON DT.DT_ID = ATX.DT_ID"],
    },
    "unite": {
        "table": "UNITE", "libelle": "Unités de Production (UP)",
        "champs": [("UNI_LIBELLE", "Libellé", "texte"),
                   ("ATX_ID", "Agence (ATX)", "fk:ATX:ATX_ID:ATX_LIBELLE")],
        "colonnes": [("UNI_ID", "N°"), ("UNI_LIBELLE", "Libellé"),
                     ("ATX_LIBELLE", "Agence")],
        "jointures": ["LEFT JOIN ATX ON ATX.ATX_ID = UNITE.ATX_ID"],
    },
    "famille": {
        "table": "FAMILLE", "libelle": "Familles d'engins",
        "champs": [("FAM_CODE", "Code", "texte"),
                   ("FAM_LIBELLE", "Libellé", "texte"),
                   ("FAM_TRI", "Ordre d'affichage", "nombre")],
        "colonnes": [("FAM_ID", "N°"), ("FAM_CODE", "Code"),
                     ("FAM_LIBELLE", "Libellé"), ("FAM_TRI", "Ordre")],
        "ordre": "FAM_TRI",
    },
    "sous_famille": {
        "table": "SOUS_FAMILLE", "libelle": "Sous-familles d'engins",
        "champs": [("FAM_ID", "Famille", "fk:FAMILLE:FAM_ID:FAM_LIBELLE"),
                   ("SFA_CODE", "Code", "texte"),
                   ("SFA_LIBELLE", "Libellé", "texte"),
                   ("SFA_TRI", "Ordre d'affichage", "nombre")],
        "colonnes": [("SFA_ID", "N°"), ("FAM_LIBELLE", "Famille"),
                     ("SFA_CODE", "Code"), ("SFA_LIBELLE", "Libellé")],
        "jointures": ["LEFT JOIN FAMILLE ON FAMILLE.FAM_ID = SOUS_FAMILLE.FAM_ID"],
        "ordre": "SOUS_FAMILLE.SFA_TRI",
    },
    "etat": {
        "table": "ETAT", "libelle": "États du matériel",
        "champs": [("ETA_LIBELLE", "Libellé", "texte"),
                   ("ETA_TRI", "Ordre d'affichage", "nombre")],
        "colonnes": [("ETA_ID", "N°"), ("ETA_LIBELLE", "Libellé"), ("ETA_TRI", "Ordre")],
        "ordre": "ETA_TRI",
    },
    "statut": {
        "table": "STATUT", "libelle": "Statuts",
        "champs": [("STA_LIBELLE", "Libellé", "texte"),
                   ("STA_TRI", "Ordre d'affichage", "nombre")],
        "colonnes": [("STA_ID", "N°"), ("STA_LIBELLE", "Libellé"), ("STA_TRI", "Ordre")],
        "ordre": "STA_TRI",
    },
    "validation": {
        "table": "VALIDATION", "libelle": "Statuts de validation",
        "champs": [("VAL_LIBELLE", "Libellé", "texte"),
                   ("VAL_TRI", "Ordre d'affichage", "nombre")],
        "colonnes": [("VAL_ID", "N°"), ("VAL_LIBELLE", "Libellé"), ("VAL_TRI", "Ordre")],
        "ordre": "VAL_TRI",
    },
    "bareme": {
        "table": "BAREME", "libelle": "Barèmes",
        "champs": [("BAR_CODE", "Code", "texte"),
                   ("BAR_LIBELLE", "Libellé", "texte"),
                   ("ATX_ID", "Agence (ATX)", "fk:ATX:ATX_ID:ATX_LIBELLE"),
                   ("BAR_ACTIF", "Actif (1 = oui)", "nombre")],
        "colonnes": [("BAR_ID", "N°"), ("BAR_CODE", "Code"), ("BAR_LIBELLE", "Libellé"),
                     ("ATX_LIBELLE", "Agence"), ("BAR_ACTIF", "Actif")],
        "jointures": ["LEFT JOIN ATX ON ATX.ATX_ID = BAREME.ATX_ID"],
        "ordre": "BAREME.BAR_CODE",
    },
    "type_intervention": {
        "table": "TYPE_INTERVENTION", "libelle": "Types d'intervention",
        "champs": [("TYP_LIBELLE", "Libellé", "texte")],
        "colonnes": [("TYP_ID", "N°"), ("TYP_LIBELLE", "Libellé")],
    },
    "user": {
        "table": "USER", "libelle": "Utilisateurs / intervenants",
        "champs": [("USR_LDAP", "Identifiant (LDAP)", "texte"),
                   ("USR_NOM", "Nom", "texte"),
                   ("USR_PRENOM", "Prénom", "texte"),
                   ("ATX_ID", "Agence (ATX)", "fk:ATX:ATX_ID:ATX_LIBELLE"),
                   ("USR_HAB", "Habilitations", "texte")],
        "colonnes": [("USR_ID", "N°"), ("USR_NOM_COMPLET", "Nom complet"),
                     ("USR_LDAP", "LDAP"), ("ATX_LIBELLE", "Agence"),
                     ("USR_HAB", "Habilitations")],
        "jointures": ["LEFT JOIN ATX ON ATX.ATX_ID = USER.ATX_ID"],
        "ordre": "USER.USR_NOM",
    },
}

SELECTS_ENGIN = {
    "familles": "SELECT FAM_ID, FAM_LIBELLE FROM FAMILLE ORDER BY FAM_TRI",
    "sous_familles": "SELECT SFA_ID, SFA_LIBELLE, FAM_ID FROM SOUS_FAMILLE ORDER BY SFA_TRI",
    "unites": """SELECT UNI_ID, UNI_LIBELLE, ATX_ID FROM UNITE ORDER BY UNI_LIBELLE""",
    "atx": "SELECT ATX_ID, ATX_LIBELLE FROM ATX ORDER BY ATX_LIBELLE",
    "statuts": "SELECT STA_ID, STA_LIBELLE FROM STATUT ORDER BY STA_TRI",
    "etats": "SELECT ETA_ID, ETA_LIBELLE FROM ETAT ORDER BY ETA_TRI",
    "validations": "SELECT VAL_ID, VAL_LIBELLE FROM VALIDATION ORDER BY VAL_TRI",
    "baremes": "SELECT BAR_ID, BAR_LIBELLE FROM BAREME ORDER BY BAR_CODE",
    "types_intervention": ("SELECT TYP_ID, TYP_LIBELLE FROM TYPE_INTERVENTION "
                           "ORDER BY TYP_LIBELLE"),
    "intervenants": """SELECT USR_ID, COALESCE(USR_NOM_COMPLET, USR_NOM || ' ' || USR_PRENOM)
                       AS NOM_COMPLET FROM USER ORDER BY USR_NOM""",
    "statuts_sinistres": "SELECT SST_ID, SST_LIBELLE FROM STATUT_SINISTRE ORDER BY SST_TRI",
    "types_sinistres": """SELECT TYP_ID, TYP_LIBELLE, TYP_ACTIF FROM TYPE_SINISTRE
                          ORDER BY TYP_ID""",
}


def options(nom):
    return get_db().execute(SELECTS_ENGIN[nom]).fetchall()


@app.context_processor
def injecter_options():
    return {nom: (lambda n=nom: options(n)) for nom in SELECTS_ENGIN}


@app.context_processor
def injecter_utilisateur():
    return {"courant": utilisateur_courant(), "version": APP_VERSION,
            "jeton_formulaire": jeton_formulaire,
            "FAMILLES_SUIVIES": FAMILLES_SUIVIES,
            "vue_test": bool(session.get("vue_utilisateur"))}


def referentiel_existant(slug):
    ref = REFERENTIELS.get(slug)
    if ref is None:
        abort(404)
    return ref


def champs_simples(ref):
    return [c for c in ref["champs"] if not c[2].startswith("fk:")]


def fk_de(ref, champ):
    _, _, spec = next(c for c in ref["champs"] if c[0] == champ)
    _, table, id_col, lib_col = spec.split(":")
    return get_db().execute(f"SELECT {id_col} AS id, {lib_col} AS lib "
                            f"FROM {table} ORDER BY lib").fetchall()


def valeur_fk(ref, champ, ligne):
    _, _, spec = next(c for c in ref["champs"] if c[0] == champ)
    _, table, id_col, lib_col = spec.split(":")
    return get_db().execute(
        f"SELECT {lib_col} FROM {table} WHERE {id_col} = ?", (ligne[champ],)
    ).fetchone()[0]


def inserer_referentiel(slug):
    ref = referentiel_existant(slug)
    cols, vals, erreurs = [], [], []
    for nom, libelle, spec in ref["champs"]:
        brut = request.form.get(nom, "").strip()
        if brut == "":
            continue
        if spec == "nombre":
            valeur, message = nombre_sur(brut, libelle)
            if message:
                erreurs.append(message)
                continue
            cols.append(nom)
            vals.append(valeur)
        else:
            cols.append(nom)
            vals.append(brut)
    if erreurs:
        flash(" ".join(erreurs), "erreur")
    elif not cols:
        flash("Aucune donnée saisie.", "erreur")
    else:
        get_db().execute(
            f"INSERT INTO {ref['table']} ({', '.join(cols)}) "
            f"VALUES ({', '.join('?' * len(vals))})", vals)
        get_db().commit()
        flash("Élément ajouté.", "ok")
    return redirect(url_for("referentiel", slug=slug))


def maj_referentiel(slug, ligne_id):
    ref = referentiel_existant(slug)
    cle = ref["colonnes"][0][0]
    set_parts, vals, erreurs = [], [], []
    for nom, libelle, spec in ref["champs"]:
        brut = request.form.get(nom, "").strip()
        set_parts.append(f"{nom} = ?")
        if brut != "" and spec == "nombre":
            valeur, message = nombre_sur(brut, libelle)
            if message:
                erreurs.append(message)
            vals.append(valeur)
        else:
            vals.append(brut or None)
    if erreurs:
        flash(" ".join(erreurs), "erreur")
        return redirect(url_for("referentiel", slug=slug))
    vals.append(ligne_id)
    get_db().execute(f"UPDATE {ref['table']} SET {', '.join(set_parts)} WHERE {cle} = ?",
                     vals)
    get_db().commit()
    flash("Modifications enregistrées.", "ok")
    return redirect(url_for("referentiel", slug=slug))


def normaliser_identifiant(texte):
    """Met en majuscules et retire espaces, tirets et points
    pour comparer immatriculations et numeros de serie."""
    if not texte:
        return ""
    return "".join(c for c in str(texte).upper() if c.isalnum())


def distance_levenshtein(a, b):
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    precedente = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        courante = [i]
        for j, cb in enumerate(b, 1):
            courante.append(min(precedente[j] + 1, courante[j - 1] + 1,
                                precedente[j - 1] + (ca != cb)))
        precedente = courante
    return precedente[-1]


def classer_par_identifiant(engins, saisie):
    """Trie les engins par proximite de l'immatriculation ou du numero de
    serie avec la saisie (fautes de frappe et espaces tolerees).
    Retourne (engins_tries, aucune_correspondance)."""
    cible = normaliser_identifiant(saisie)
    if not cible:
        return engins, False
    tolerance = 2 if len(cible) >= 6 else 1
    notees = []
    for e in engins:
        identifiants = [normaliser_identifiant(e["BMO_IMMAT"]),
                        normaliser_identifiant(e["BMO_SERIE"])]
        identifiants = [i for i in identifiants if i]
        if not identifiants:
            continue
        d = min(distance_levenshtein(cible, i) for i in identifiants)
        if any(cible in i or i in cible for i in identifiants):
            d = 0
        if d <= tolerance:
            notees.append((d, e["ID"], e))
    notees.sort(key=lambda t: (t[0], t[1]))
    return [e for _, _, e in notees], not notees


DERNIER_RELEVE = ("(SELECT HCO_VALEUR_HC FROM HCO WHERE HCO.BMO_ID = BMO.ID "
                  "ORDER BY HCO_DATE_HC DESC, HCO_ID DESC LIMIT 1)")
DERNIERE_DATE_RELEVE = ("(SELECT HCO_DATE_HC FROM HCO WHERE HCO.BMO_ID = BMO.ID "
                        "ORDER BY HCO_DATE_HC DESC, HCO_ID DESC LIMIT 1)")


def requete_engins(filtres, atx=None, engin_id=None):
    sql = ("""SELECT BMO.*, FAMILLE.FAM_LIBELLE, SOUS_FAMILLE.SFA_LIBELLE,
                    UNITE.UNI_LIBELLE, ATX.ATX_LIBELLE, STATUT.STA_LIBELLE,
                    ETAT.ETA_LIBELLE, VALIDATION.VAL_LIBELLE, BAREME.BAR_LIBELLE,
                    """ + DERNIER_RELEVE + """ AS COMPTEUR_VAL,
                    """ + DERNIERE_DATE_RELEVE + """ AS COMPTEUR_DATE
             FROM BMO
             LEFT JOIN FAMILLE ON FAMILLE.FAM_ID = BMO.FAM_ID
             LEFT JOIN SOUS_FAMILLE ON SOUS_FAMILLE.SFA_ID = BMO.SFA_ID
             LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
             LEFT JOIN ATX ON ATX.ATX_ID = UNITE.ATX_ID
             LEFT JOIN STATUT ON STATUT.STA_ID = BMO.STA_ID
             LEFT JOIN ETAT ON ETAT.ETA_ID = BMO.ETA_ID
             LEFT JOIN VALIDATION ON VALIDATION.VAL_ID = BMO.VAL_ID
             LEFT JOIN BAREME ON BAREME.BAR_ID = BMO.BAR_ID
             WHERE 1=1""")
    params = []
    if filtres.get("q"):
        sql += """ AND (BMO.BMO_MAR LIKE ? OR BMO.BMO_MOD LIKE ? OR BMO.BMO_IMMAT LIKE ?
                  OR BMO.BMO_SERIE LIKE ? OR BMO.BMO_SITE LIKE ? OR BMO.BMO_LOC LIKE ?
                  OR BMO.BMO_IMMO LIKE ? OR BMO.BMO_OI LIKE ?)"""
        motif = f"%{filtres['q']}%"
        params += [motif] * 8
    if filtres.get("fam"):
        # v2.0.2 : selection multi-familles ("9", "9,2" ou plusieurs valeurs).
        familles = [f.strip() for f in str(filtres["fam"]).split(",") if f.strip()]
        if "0" in familles:
            sql += " AND BMO.FAM_ID IS NULL"
        elif familles:
            sql += f" AND BMO.FAM_ID IN ({','.join('?' * len(familles))})"
            params += familles
    if filtres.get("sfa"):
        # v2.0.3 : sous-familles multiples ("56,57" ou plusieurs valeurs).
        sous = [f.strip() for f in str(filtres["sfa"]).split(",") if f.strip()]
        if "0" in sous:
            sql += " AND BMO.SFA_ID IS NULL"
        elif sous:
            sql += f" AND BMO.SFA_ID IN ({','.join('?' * len(sous))})"
            params += sous
    # v2.2.2 : le filtre ETA disparait de la liste ; le filtre ATX porte
    # sur UNITE.ATX_ID (Agence travaux de rattachement de l'UP).
    for champ, colonne in [("sta", "BMO.STA_ID"), ("uni", "BMO.UNI_ID"),
                           ("val", "BMO.VAL_ID"), ("atx", "UNITE.ATX_ID")]:
        if filtres.get(champ) == "0":
            sql += f" AND {colonne} IS NULL"
        elif filtres.get(champ):
            sql += f" AND {colonne} = ?"
            params.append(filtres[champ])
    if filtres.get("loc") == "0":
        sql += " AND BMO.BMO_LOC IS NULL"
    elif filtres.get("loc"):
        sql += " AND TRIM(BMO.BMO_LOC) = ?"
        params.append(filtres["loc"])
    if filtres.get("id"):
        # v2.0.1 : recherche par ID BMO, correspondance EXACTE uniquement
        # ("42" ou "000042" -> engin 42 ; toute autre saisie -> aucun resultat).
        saisie = filtres["id"].strip()
        if saisie.isdigit():
            sql += " AND BMO.ID = ?"
            params.append(int(saisie))
        else:
            sql += " AND 0"
    if engin_id is not None:
        sql += " AND BMO.ID = ?"
        params.append(engin_id)
    if atx is not None:
        sql += " AND UNITE.ATX_ID = ?"
        params.append(atx)
    sql += " ORDER BY COALESCE(UNITE.UNI_LIBELLE, ''), BMO.BMO_MAR, BMO.BMO_MOD"
    return get_db().execute(sql, params).fetchall()


def ligne_engin(engin_id):
    """P1 : lecture directe de la fiche (BMO.ID = ?) au lieu d'un parcours
    complet du parc, tout en conservant le filtre ATX de l'utilisateur."""
    engins = requete_engins({}, filtre_atx(), engin_id=engin_id)
    return engins[0] if engins else None


def enregistrer_histo_statut(bmo_id, sta_avant, sta_apres, commentaire=""):
    if sta_avant != sta_apres:
        get_db().execute(
            """INSERT INTO T_BMO_HISTO_STATUT
               (BMO_ID, HIS_DATE, HIS_LDAP, STA_AVANT, STA_APRES, HIS_COMMENTAIRE)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (bmo_id, now(), ldap_courant(), sta_avant, sta_apres, commentaire))


def id_statut_sortie():
    ligne = get_db().execute(
        "SELECT STA_ID FROM STATUT WHERE STA_LIBELLE = ?",
        (STATUT_SORTIE,)).fetchone()
    return ligne["STA_ID"] if ligne else None


def fiche_verrouillee(engin):
    """Fiche d'un équipement sorti du parc : lecture seule pour un utilisateur lambda."""
    u = utilisateur_courant()
    return (not u["admin"]) and engin["STA_LIBELLE"] == STATUT_SORTIE


# Contrôles de cohérence avant enregistrement d'un engin,
# repris de la fonction VBA ValidateFormRequired de la base Access.
FAMILLES_MARQUE_MODELE = {1, 2, 3, 4, 7, 9}
FAMILLES_IMMAT_IMMO_OI = {1, 2, 3, 4, 7, 8, 9}
FAMILLES_DATE_ACHAT = {2, 4, 7, 9}
FAMILLES_COMPTEUR = {1, 2, 4, 7, 9}
SFA_MARQUE_MODELE = {32, 33, 34, 36, 37, 43}
SFA_OBSERVATIONS = {26, 46, 55, 61}
FAMILLE_OUTILS_CHANTIER = 6
FAMILLE_TRACTEUR = 9


def valeurs_affichage(v):
    return {k: ("" if x is None else x) for k, x in v.items()}


def sous_famille_incoherente(v):
    if not v.get("SFA_ID") or not v.get("FAM_ID"):
        return False
    return get_db().execute(
        "SELECT 1 FROM SOUS_FAMILLE WHERE SFA_ID = ? AND FAM_ID = ?",
        (v["SFA_ID"], v["FAM_ID"])).fetchone() is None


def champs_obligatoires_manquants(v):
    manquants = []
    fam = v.get("FAM_ID")
    sfa = v.get("SFA_ID")

    def ajouter(champ, libelle):
        manquants.append((champ, libelle))

    # Obligatoires quelles que soient la famille et la sous-famille
    if v.get("UNI_ID"):
        ligne = get_db().execute(
            "SELECT ATX_ID FROM UNITE WHERE UNI_ID = ?", (v["UNI_ID"],)).fetchone()
        if ligne is None or not ligne["ATX_ID"]:
            ajouter("UNI_ID", "ATX (l'unité choisie n'a pas d'ATX)")
    else:
        ajouter("UNI_ID", "ATX")
        ajouter("UNI_ID", "Unité (UP)")
    if not fam:
        ajouter("FAM_ID", "Famille")
    if not sfa:
        ajouter("SFA_ID", "Sous-famille")
    if not v.get("BMO_SITE"):
        ajouter("BMO_SITE", "Site")
    if not v.get("BAR_ID"):
        ajouter("BAR_ID", "Barème")
    if not v.get("STA_ID"):
        ajouter("STA_ID", "Statut")
    if not v.get("ETA_ID"):
        ajouter("ETA_ID", "Etat")

    # Obligatoires selon la famille ou la sous-famille
    sur_famille = fam in FAMILLES_MARQUE_MODELE
    sur_sfa = fam == FAMILLE_OUTILS_CHANTIER and sfa in SFA_MARQUE_MODELE
    suffixe = ("(oblig. pour cette famille d'engin)" if sur_famille
               else "(oblig. pour cette sous-famille d'engin)")
    if sur_famille or sur_sfa:
        if not v.get("BMO_MAR"):
            ajouter("BMO_MAR", "Marque " + suffixe)
        if not v.get("BMO_MOD"):
            ajouter("BMO_MOD", "Modèle " + suffixe)
        if not v.get("BMO_LOC"):
            ajouter("BMO_LOC", "Localisation " + suffixe)

    sur_famille = fam in FAMILLES_IMMAT_IMMO_OI
    sur_sfa = fam == FAMILLE_OUTILS_CHANTIER and sfa in SFA_MARQUE_MODELE
    if sur_famille or sur_sfa:
        if not v.get("BMO_IMMAT") and not v.get("BMO_SERIE"):
            ajouter("BMO_IMMAT", "Immat. ou n° de série " + suffixe)
        if not v.get("BMO_IMMO"):
            ajouter("BMO_IMMO", "Immobilisation " + suffixe)
        if not v.get("BMO_OI"):
            ajouter("BMO_OI", "Ordre interne " + suffixe)

    if fam in FAMILLES_DATE_ACHAT and not v.get("BMO_DATEHA"):
        ajouter("BMO_DATEHA", "Date d'achat (oblig. pour cette famille d'engin)")

    if fam in FAMILLES_COMPTEUR:
        if not v.get("BMO_HEURES"):
            ajouter("BMO_HEURES", "H/km compteur (oblig. pour cette famille d'engin)")
        if not v.get("BMO_DATEHC"):
            ajouter("BMO_DATEHC", "Date compteur (oblig. pour cette famille d'engin)")

    if sfa in SFA_OBSERVATIONS and not v.get("BMO_OBS"):
        ajouter("BMO_OBS", "Observations (oblig. pour cette sous-famille d'engin)")

    if fam == FAMILLE_TRACTEUR and not v.get("BMO_BLINDAGE"):
        ajouter("BMO_BLINDAGE", "Blindage (oblig. pour les tracteurs)")

    # Date de sortie obligatoire pour le statut "Sortie"
    # (date de vente ou de mise au rebut, differente de la date de saisie)
    if v.get("STA_ID"):
        ligne = get_db().execute(
            "SELECT STA_LIBELLE FROM STATUT WHERE STA_ID = ?",
            (v["STA_ID"],)).fetchone()
        if ligne and ligne["STA_LIBELLE"] == STATUT_SORTIE and not v.get("BMO_SOR"):
            ajouter("BMO_SOR", "Date de sortie du parc "
                               "(oblig. pour le statut Sortie : vente ou rebut)")

    return manquants


def champs_formulaire_engin(form):
    """Lit le formulaire engin sans jamais lever d'exception (S5) et
    verifie les dates (R5) et les bornes numeriques (R6).
    Renvoie (valeurs, erreurs) ; valeurs["ID"] contient la cle etrangere
    eventuellement fausse si une erreur a ete detectee."""
    noms = ["FAM_ID", "SFA_ID", "BMO_MAR", "BMO_MOD", "BMO_IMMAT",
            "BMO_SERIE", "BMO_BLINDAGE", "UNI_ID", "BMO_SITE", "BMO_LOC",
            "BMO_IMMO", "BMO_OI", "BAR_ID", "STA_ID", "ETA_ID", "BMO_DATEHA",
            "BMO_VALHA", "BMO_REMP", "BMO_SOR", "BMO_HEURES",
            "BMO_DATEHC", "BMO_OBS", "VAL_ID", "BMO_OBSVAL"]
    valeurs = {}
    erreurs = []
    for nom in noms:
        brut = form.get(nom, "").strip()
        if nom in ("BMO_VALHA", "BMO_REMP", "BMO_HEURES"):
            valeur, message = nombre_sur(brut, nom)
            valeurs[nom] = valeur
            if message:
                erreurs.append(message)
        elif nom in ("FAM_ID", "SFA_ID", "UNI_ID", "BAR_ID", "STA_ID", "ETA_ID",
                     "VAL_ID"):
            try:
                valeurs[nom] = int(brut) if brut else None
            except ValueError:
                valeurs[nom] = None
                erreurs.append(f"Le champ « {nom} » est invalide.")
        else:
            valeurs[nom] = brut or None
    for nom in ("BMO_DATEHA", "BMO_DATEHC", "BMO_SOR"):
        if not date_valide(valeurs.get(nom) or ""):
            erreurs.append(f"Le champ « {nom} » doit être une date au format "
                           "AAAA-MM-JJ (utilisez le calendrier du formulaire).")
            valeurs[nom] = None
    return valeurs, erreurs


def cellule_csv(valeur):
    """S4 : neutaralise l'injection de formule dans un tableur : une cellule
    texte commencant par = + - @ ou une tabulation est prefixee d'une
    apostrophe pour qu'Excel ne l'interprete pas."""
    if isinstance(valeur, str) and valeur[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + valeur
    return valeur


def exporter_csv(entete, lignes):
    sortie = io.StringIO()
    writer = csv.writer(sortie, delimiter=";")
    writer.writerow([cellule_csv(c) for c in entete])
    writer.writerows([[cellule_csv(c) for c in ligne] for ligne in lignes])
    return Response(
        "\ufeff" + sortie.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename="
                 + f"export_{datetime.now():%Y%m%d}.csv"})


# ------------------------------------------------------- carte des engins (accueil)
# Familles suivies de pres sur l'accueil et la carte (tracteurs,
# chenillards, engins d'exploitation, pelles).
FAMILLES_SUIVIES = (2, 4, 7, 9)
# v2.1.1 : la feuille Excel de relevés de compteurs (mode déconnecté) ne
# concerne que les familles dont on relève les heures — Chenillards (2),
# Engins de chantiers (3), Engins d'exploitation (4), Pelles (7),
# Tracteurs (9). La fiche terrain, elle, embarque tout le parc.
FAMILLES_RELEVE = (2, 3, 4, 7, 9)

FAMILLES_CARTE = {
    9: {"libelle": "Tracteurs", "couleur": "#2e7d32", "icone": "🚜"},
    2: {"libelle": "Chenillards", "couleur": "#795548", "icone": "⚙️"},
    4: {"libelle": "Engins d'exploitation", "couleur": "#ef6c00", "icone": "⚙️"},
    7: {"libelle": "Pelles", "couleur": "#1565c0", "icone": "⚙️"},
}


CP_VALIDE = re.compile(r"^\d{5}$")
TAILLE_REPONSE_MAX = 65536


def geocoder_cp(cp):
    """Interroge l'API publique geo.api.gouv.fr (officielle, gratuite, sans
    cle) pour un code postal. S8 : le CP doit avoir 5 chiffres, la reponse
    est lue au maximum sur 64 Ko. Renvoie un statut :
    ("ok", lat, lon) / ("inconnu", None, None) / ("echec", None, None).
    Ne leve jamais d'exception."""
    if not CP_VALIDE.fullmatch(str(cp)):
        return ("inconnu", None, None)
    try:
        url = ("https://geo.api.gouv.fr/communes?codePostal="
               + urllib.parse.quote(str(cp)) + "&fields=centre&format=json")
        with urllib.request.urlopen(url, timeout=5) as reponse:
            communes = json.loads(reponse.read(TAILLE_REPONSE_MAX).decode("utf-8"))
        if communes and communes[0].get("centre", {}).get("coordinates"):
            lon, lat = communes[0]["centre"]["coordinates"]
            return ("ok", lat, lon)
        return ("inconnu", None, None)
    except Exception:
        return ("echec", None, None)


def coordonnees_en_cache(db, cp):
    """R2 : lit le cache de geocodage. Renvoie (lat, lon) si le CP est connu,
    None si une nouvelle tentative est necessaire (CP jamais demande, ou
    echec reseau vieux de plus de 24 h), et (None, None) si le CP est
    definitivement introuvable."""
    ligne = db.execute(
        "SELECT LAT, LON, DATE_ECHEC FROM GEO_CACHE WHERE CP = ?", (cp,)).fetchone()
    if ligne is None:
        return None
    if ligne["LAT"] is not None and ligne["LON"] is not None:
        return (ligne["LAT"], ligne["LON"])
    if ligne["DATE_ECHEC"] is None:
        return (None, None)
    limite = (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    if str(ligne["DATE_ECHEC"]) < limite:
        return None
    return (None, None)


def ecrire_cache_geo(cp, statut, lat, lon):
    """R2 : enregistre le resultat du geocodage. Un CP inconnu (reponse de
    l'API sans erreur) est mis en cache pour toujours ; un echec reseau est
    date pour etre tente a nouveau 24 h plus tard."""
    try:
        db = ouvrir_connexion()
        db.execute("PRAGMA busy_timeout = 30000")
        db.execute(
            "INSERT INTO GEO_CACHE (CP, LAT, LON, DATE_ECHEC) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(CP) DO UPDATE SET LAT = ?, LON = ?, DATE_ECHEC = ?",
            (cp, lat, lon, None if statut == "ok" else now(),
             lat, lon, None if statut == "ok" else now()))
        db.commit()
        db.close()
    except sqlite3.Error:
        pass


_geocodage_verrou = threading.Lock()
_geocodage_en_cours = False


def geocoder_en_arriere_plan(cps):
    """P3 : resout les code postaux manquants en tache de fond, un par un,
    sans jamais bloquer l'affichage des pages."""
    global _geocodage_en_cours
    try:
        for cp in cps:
            statut, lat, lon = geocoder_cp(cp)
            ecrire_cache_geo(cp, statut, lat, lon)
    finally:
        with _geocodage_verrou:
            _geocodage_en_cours = False


def lancer_geocodage_arriere_plan(cps):
    global _geocodage_en_cours
    if not cps:
        return
    with _geocodage_verrou:
        if _geocodage_en_cours:
            return
        _geocodage_en_cours = True
    threading.Thread(target=geocoder_en_arriere_plan, args=(list(cps),),
                     daemon=True).start()


def donnees_carte(db, atx, declencher=True):
    """Regroupe les engins des familles de la carte par code postal de
    stationnement (BMO_LOC) et prepare les marqueurs pour la page d'accueil.
    Un seul marqueur par code postal : icone de la famille la plus nombreuse
    et compteur du nombre total d'engins du site.
    P3 : aucun appel reseau ici -- seuls les CP deja en cache donnent un
    marqueur ; les autres sont resolus en tache de fond et la carte se
    complete toute seule. S1 : les textes affiches dans la carte sont
    echappes (la page les reinjecte en HTML).
    Renvoie (marqueurs, non_localises, geocodage_en_cours)."""
    familles = ", ".join(str(f) for f in FAMILLES_CARTE)
    sql = ("SELECT BMO.FAM_ID, BMO.BMO_LOC"
           " FROM BMO LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"
           " LEFT JOIN STATUT ON STATUT.STA_ID = BMO.STA_ID"
           " WHERE BMO.FAM_ID IN (" + familles + ")"
           " AND (BMO.STA_ID IS NULL OR STATUT.STA_LIBELLE <> ?)"
           + (" AND UNITE.ATX_ID = ?" if atx is not None else ""))
    params = [STATUT_SORTIE] + ([atx] if atx is not None else [])
    sites = {}
    non_localises = 0
    for engin in db.execute(sql, params).fetchall():
        cp = str(engin["BMO_LOC"] or "").strip()
        if not cp:
            non_localises += 1
            continue
        site = sites.setdefault(cp, {f: 0 for f in FAMILLES_CARTE})
        if engin["FAM_ID"] in FAMILLES_CARTE:
            site[engin["FAM_ID"]] += 1
    marqueurs = []
    a_resoudre = []
    for cp, par_famille in sites.items():
        if not any(par_famille.values()):
            non_localises += 1
            continue
        coords = coordonnees_en_cache(db, cp)
        if coords is None:
            a_resoudre.append(cp)
            continue
        lat, lon = coords
        if lat is None or lon is None:
            non_localises += sum(par_famille.values())
            continue
        famille_dominante = max(par_famille, key=lambda f: par_famille[f])
        total = sum(par_famille.values())
        detail = ", ".join(
            f"{n} {FAMILLES_CARTE[f]['libelle'].lower()}"
            for f, n in sorted(par_famille.items(), key=lambda x: -x[1])
            if n > 0)
        marqueurs.append({
            "lat": lat, "lon": lon, "cp": html.escape(cp), "total": total,
            "couleur": FAMILLES_CARTE[famille_dominante]["couleur"],
            "icone": FAMILLES_CARTE[famille_dominante]["icone"],
            "detail": html.escape(detail),
        })
    if declencher:
        lancer_geocodage_arriere_plan(a_resoudre)
    return marqueurs, non_localises, bool(a_resoudre)


# ---------------------------------------------------------------- page d'accueil
@app.route("/")
def accueil():
    db = get_db()
    atx = filtre_atx()
    # Les engins au statut "Sortie" ne comptent plus dans la vue d'ensemble :
    # l'accueil ne presente que les engins en parc.
    condition = (" WHERE 1=1"
                 " AND (BMO.STA_ID IS NULL OR BMO.STA_ID NOT IN"
                 "      (SELECT STA_ID FROM STATUT WHERE STA_LIBELLE = ?))"
                 + (" AND UNITE.ATX_ID = ?" if atx is not None else ""))
    params = ([STATUT_SORTIE] + ([atx] if atx is not None else []))
    # Option B (v2.0.2) : les cartes de statut ne comptent que les equipements
    # des 4 familles suivies (tracteurs, chenillards, exploitation, pelles).
    condition_statuts = (condition
                         + f" AND BMO.FAM_ID IN ({','.join('?' * len(FAMILLES_SUIVIES))})")
    params_statuts = params + list(FAMILLES_SUIVIES)
    par_statut = db.execute(
        """SELECT STATUT.STA_ID AS ID, STATUT.STA_LIBELLE, COUNT(*) AS n
           FROM BMO LEFT JOIN STATUT ON STATUT.STA_ID = BMO.STA_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"""
        + condition_statuts +
        """
           GROUP BY STATUT.STA_ID, STATUT.STA_LIBELLE, STATUT.STA_TRI
           ORDER BY STATUT.STA_TRI""", params_statuts).fetchall()
    total = db.execute(
        "SELECT COUNT(*) FROM BMO "
        "LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID" + condition,
        params).fetchone()[0]
    par_famille = db.execute(
        """SELECT FAMILLE.FAM_ID AS ID, COALESCE(FAMILLE.FAM_LIBELLE, 'Non renseignée') AS fam, COUNT(*) AS n
           FROM BMO LEFT JOIN FAMILLE ON FAMILLE.FAM_ID = BMO.FAM_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"""
        + condition +
        """
           GROUP BY FAMILLE.FAM_ID ORDER BY n DESC""", params).fetchall()
    interventions = db.execute(
        """SELECT INTERVENTION.*, BMO.BMO_MAR, BMO.BMO_MOD, BMO.BMO_IMMAT,
                  TYPE_INTERVENTION.TYP_LIBELLE
           FROM INTERVENTION
           LEFT JOIN BMO ON BMO.ID = INTERVENTION.BMO_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
           LEFT JOIN TYPE_INTERVENTION ON TYPE_INTERVENTION.TYP_ID = INTERVENTION.TYP_ID"""
        + condition +
        """
           ORDER BY INTERVENTION.INT_DATE DESC LIMIT 10""", params).fetchall()
    releves = db.execute(
        """SELECT HCO.*, BMO.BMO_MAR, BMO.BMO_MOD, BMO.BMO_IMMAT
           FROM HCO LEFT JOIN BMO ON BMO.ID = HCO.BMO_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"""
        + condition +
        """
           ORDER BY HCO.HCO_DATE_HC DESC LIMIT 10""", params).fetchall()
    cout_annee = db.execute(
        """SELECT SUM(INT_COUT) FROM INTERVENTION
           LEFT JOIN BMO ON BMO.ID = INTERVENTION.BMO_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"""
        + condition + " AND strftime('%Y', INT_DATE) = ?",
        params + [datetime.now().strftime("%Y")]).fetchone()[0] or 0
    condition_atx = " WHERE 1=1" + (" AND UNITE.ATX_ID = ?" if atx is not None else "")
    # v2.0.6 (R12) : comptage des fiches par statut de validation, hors
    # équipements sortis du parc — sert aux cartes « à corriger » (tous)
    # et « à valider » (administrateur uniquement).
    par_validation = {ligne[0]: ligne[1] for ligne in db.execute(
        "SELECT BMO.VAL_ID, COUNT(*) FROM BMO "
        "LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"
        + condition_atx
        + " AND (BMO.STA_ID IS NULL OR BMO.STA_ID NOT IN"
        + "     (SELECT STA_ID FROM STATUT WHERE STA_LIBELLE = ?))"
        + " GROUP BY BMO.VAL_ID",
        ([atx] if atx is not None else []) + [STATUT_SORTIE]).fetchall()}
    a_corriger = par_validation.get(VALIDATION_A_CORRIGER, 0)
    a_valider = par_validation.get(VALIDATION_A_VALIDER, 0)
    # Carte « Sinistres déclarés » (admin) : sinistres qui attendent une
    # action (statut Déclaré), dans le périmètre de visibilité habituel.
    sinistres_declares = db.execute(
        """SELECT COUNT(*) FROM SINISTRE
           LEFT JOIN BMO ON BMO.ID = SINISTRE.BMO_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"""
        + condition_atx + " AND SINISTRE.SIN_STATUT = ?",
        ([atx] if atx is not None else []) + [SINISTRE_DECLARE]).fetchone()[0]
    # Carte « Demandes d'exception » (admin) : demandes d'import forcé du
    # mode déconnecté en attente d'arbitrage.
    demandes_exception = db.execute(
        "SELECT COUNT(*) FROM DEMANDE_EXCEPTION WHERE ETAT = 'en attente'").fetchone()[0]
    carte_marqueurs, carte_non_localises, carte_en_cours = donnees_carte(db, atx)
    carte_familles = [
        {"libelle": f["libelle"], "couleur": f["couleur"], "icone": f["icone"]}
        for f in FAMILLES_CARTE.values()]
    return render_template("dashboard.html", total=total, par_statut=par_statut,
                           par_famille=par_famille, interventions=interventions,
                           releves=releves, cout_annee=cout_annee,
                           a_corriger=a_corriger, a_valider=a_valider,
                           sinistres_declares=sinistres_declares,
                           demandes_exception=demandes_exception,
                           carte_marqueurs=carte_marqueurs,
                           carte_familles=carte_familles,
                           carte_en_cours=carte_en_cours,
                           carte_non_localises=carte_non_localises)


# ----------------------------------------------------------------- tableau de bord
# v2.2.2 : onglet « Tableau de bord » réservé aux administrateurs. Les
# widgets se recalculent selon les familles cochées ; chaque bloc est
# exportable en CSV (ici) et en image PNG (côté navigateur).

def _tb_condition_familles(familles_choisies):
    """Condition SQL (AND BMO.FAM_ID IN ...) pour les familles cochées du
    filtre du tableau de bord. Aucune coche = toutes les familles."""
    familles = [f for f in familles_choisies if str(f).strip()]
    if not familles:
        return "", []
    return (f" AND BMO.FAM_ID IN ({','.join('?' * len(familles))})",
            [str(f) for f in familles])


def _anciennete_annees(dateha):
    """Ancienneté en années à partir de BMO_DATEHA (formats tolérés), ou
    None si la date d'acquisition est absente/illisible."""
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d/%m/%y"):
        try:
            d = datetime.strptime(str(dateha)[:10], fmt)
            return (datetime.now() - d).days / 365.25
        except ValueError:
            continue
    return None


def _donnees_tableau_bord(db, familles_choisies):
    """Calcule les 7 blocs du tableau de bord pour les familles choisies
    (toutes si aucune cochée). Renvoie un dict de listes de dicts, réutilisé
    par la page et par l'export CSV."""
    cond_fam, params_fam = _tb_condition_familles(familles_choisies)
    atx = filtre_atx()
    cond_atx = " AND UNITE.ATX_ID = ?" if atx is not None else ""
    params = params_fam + ([atx] if atx is not None else [])

    par_statut = [dict(r) for r in db.execute(
        """SELECT COALESCE(STATUT.STA_LIBELLE, 'Non renseigné') AS libelle,
                  COUNT(*) AS n
           FROM BMO LEFT JOIN STATUT ON STATUT.STA_ID = BMO.STA_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
           WHERE 1=1""" + cond_fam + cond_atx +
        " GROUP BY STATUT.STA_ID ORDER BY STATUT.STA_TRI", params).fetchall()]

    par_famille = [dict(r) for r in db.execute(
        """SELECT COALESCE(FAMILLE.FAM_LIBELLE, 'Non renseignée') AS famille,
                  COALESCE(SOUS_FAMILLE.SFA_LIBELLE, '—') AS sous_famille,
                  COUNT(*) AS n
           FROM BMO LEFT JOIN FAMILLE ON FAMILLE.FAM_ID = BMO.FAM_ID
           LEFT JOIN SOUS_FAMILLE ON SOUS_FAMILLE.SFA_ID = BMO.SFA_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
           WHERE 1=1""" + cond_fam + cond_atx +
        " GROUP BY 1, 2 ORDER BY 1, 2", params).fetchall()]

    par_atx = [dict(r) for r in db.execute(
        """SELECT COALESCE(ATX.ATX_LIBELLE, '—') AS atx,
                  COALESCE(UNITE.UNI_LIBELLE, '—') AS unite, COUNT(*) AS n
           FROM BMO LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
           LEFT JOIN ATX ON ATX.ATX_ID = UNITE.ATX_ID
           WHERE 1=1""" + cond_fam + cond_atx +
        " GROUP BY 1, 2 ORDER BY 1, 2", params).fetchall()]

    # v2.2.3 : le graphique de l'écran ne montre que le niveau ATX ; le
    # détail par UP reste disponible dans l'export CSV et le dépliable.
    sommes_atx = {}
    ordre_atx = []
    for a in db.execute(
            """SELECT COALESCE(ATX.ATX_LIBELLE, '—') AS atx, COUNT(*) AS n
               FROM BMO LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
               LEFT JOIN ATX ON ATX.ATX_ID = UNITE.ATX_ID
               WHERE 1=1""" + cond_fam + cond_atx +
            " GROUP BY 1 ORDER BY 1", params).fetchall():
        if a["atx"] not in sommes_atx:
            ordre_atx.append(a["atx"])
        sommes_atx[a["atx"]] = sommes_atx.get(a["atx"], 0) + a["n"]
    par_atx_seul = [{"libelle": k, "n": sommes_atx[k]} for k in ordre_atx]

    top_marques = [dict(r) for r in db.execute(
        """SELECT COALESCE(BMO.BMO_MAR, '—') AS marque,
                  COALESCE(BMO.BMO_MOD, '—') AS modele, COUNT(*) AS n
           FROM BMO LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
           WHERE 1=1""" + cond_fam + cond_atx +
        " GROUP BY 1, 2 ORDER BY n DESC, 1, 2 LIMIT 10", params).fetchall()]

    tranches = {"moins5": 0, "5a10": 0, "10a15": 0, "plus15": 0, "inconnu": 0}
    for l in db.execute(
            "SELECT BMO.BMO_DATEHA FROM BMO"
            " LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"
            " WHERE 1=1" + cond_fam + cond_atx, params).fetchall():
        age = _anciennete_annees(l["BMO_DATEHA"])
        if age is None:
            tranches["inconnu"] += 1
        elif age < 5:
            tranches["moins5"] += 1
        elif age < 10:
            tranches["5a10"] += 1
        elif age < 15:
            tranches["10a15"] += 1
        else:
            tranches["plus15"] += 1

    dernieres = {r["BMO_ID"]: r["derniere"] for r in db.execute(
        "SELECT BMO_ID, MAX(HCO_DATE_HC) AS derniere FROM HCO GROUP BY BMO_ID")}
    engins_scope = db.execute(
        "SELECT BMO.ID FROM BMO LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID"
        " WHERE 1=1" + cond_fam + cond_atx, params).fetchall()
    aujourdhui = datetime.now()
    seuils = {"3mois": 0, "6mois": 0, "12mois": 0, "jamais": 0}
    for l in engins_scope:
        derniere = dernieres.get(l["ID"])
        if not derniere:
            seuils["jamais"] += 1
            seuils["12mois"] += 1
            seuils["6mois"] += 1
            seuils["3mois"] += 1
            continue
        try:
            d = datetime.strptime(str(derniere)[:10], "%Y-%m-%d")
        except ValueError:
            d = None
        if d is None:
            continue
        jours = (aujourdhui - d).days
        if jours > 365:
            seuils["12mois"] += 1
            seuils["6mois"] += 1
            seuils["3mois"] += 1
        elif jours > 182:
            seuils["6mois"] += 1
            seuils["3mois"] += 1
        elif jours > 91:
            seuils["3mois"] += 1

    depuis = (aujourdhui - timedelta(days=365)).strftime("%Y-%m-%d")
    heures = [dict(r) for r in db.execute(
        """SELECT HCO.BMO_ID AS ID,
                  COALESCE(BMO.BMO_MAR, '') || ' ' || COALESCE(BMO.BMO_MOD, '')
                      AS equipement,
                  COALESCE(BMO.BMO_IMMAT, '') AS immat,
                  ROUND(MAX(HCO.HCO_VALEUR_HC) - MIN(HCO.HCO_VALEUR_HC), 1)
                      AS heures
           FROM HCO JOIN BMO ON BMO.ID = HCO.BMO_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
           WHERE HCO.HCO_DATE_HC >= ?""" + cond_fam + cond_atx +
        " GROUP BY HCO.BMO_ID", [depuis] + params).fetchall()]
    actifs = sorted([h for h in heures if (h["heures"] or 0) > 0],
                    key=lambda h: -h["heures"])[:10]
    dormants = sorted([h for h in heures if (h["heures"] or 0) == 0
                       or h not in actifs], key=lambda h: h["heures"] or 0)[:10]

    return {"par_statut": par_statut, "par_famille": par_famille,
            "par_atx": par_atx, "par_atx_seul": par_atx_seul,
            "top_marques": top_marques,
            "anciennete": tranches, "compteurs": seuils,
            "actifs": actifs, "dormants": dormants}


@app.route("/tableau-bord")
def tableau_bord():
    u = utilisateur_courant()
    if u is None or not u["admin"]:
        abort(403)
    familles_choisies = request.args.getlist("fam")
    donnees = _donnees_tableau_bord(get_db(), familles_choisies)
    # v2.2.3 : libellés prêts pour les graphiques (marque + modèle,
    # équipement + immatriculation) — calculés côté serveur.
    graphiques = {
        "statuts": donnees["par_statut"],
        "anciennete": donnees["anciennete"],
        "familles": donnees["par_famille"],
        "atx": donnees["par_atx_seul"],
        "marques": [{"libelle": (m["marque"] + " " + m["modele"]).strip(),
                     "n": m["n"]} for m in donnees["top_marques"]],
        "actifs": [{"libelle": (a["equipement"]
                                + ((" (" + a["immat"] + ")")
                                   if a["immat"] else "")).strip(),
                    "n": a["heures"]} for a in donnees["actifs"]],
    }
    return render_template("tableau_bord.html", donnees=donnees,
                           graphiques=graphiques,
                           familles_choisies=familles_choisies)


@app.route("/tableau-bord/export/<slug>")
def tableau_bord_export(slug):
    u = utilisateur_courant()
    if u is None or not u["admin"]:
        abort(403)
    familles_choisies = request.args.getlist("fam")
    d = _donnees_tableau_bord(get_db(), familles_choisies)
    if slug == "statuts":
        entete = ["Statut", "Nombre d'équipements"]
        lignes = [[s["libelle"], s["n"]] for s in d["par_statut"]]
    elif slug == "familles":
        entete = ["Famille", "Sous-famille", "Nombre d'équipements"]
        lignes = [[f["famille"], f["sous_famille"], f["n"]]
                  for f in d["par_famille"]]
    elif slug == "atx":
        entete = ["Agence travaux (ATX)", "Unité de Production (UP)",
                  "Nombre d'équipements"]
        lignes = [[a["atx"], a["unite"], a["n"]] for a in d["par_atx"]]
    elif slug == "marques":
        entete = ["Marque", "Modèle", "Nombre d'équipements"]
        lignes = [[m["marque"], m["modele"], m["n"]]
                  for m in d["top_marques"]]
    elif slug == "anciennete":
        entete = ["Tranche d'ancienneté", "Nombre d'équipements"]
        libelles = [("moins5", "Moins de 5 ans"), ("5a10", "5 à 10 ans"),
                    ("10a15", "10 à 15 ans"), ("plus15", "15 ans et plus"),
                    ("inconnu", "Date d'acquisition inconnue")]
        lignes = [[lib, d["anciennete"][cle]] for cle, lib in libelles]
    elif slug == "compteurs":
        entete = ["Situation du relevé de compteur", "Nombre d'équipements"]
        libelles = [("3mois", "Pas de relevé depuis plus de 3 mois"),
                    ("6mois", "Pas de relevé depuis plus de 6 mois"),
                    ("12mois", "Pas de relevé depuis plus de 12 mois"),
                    ("jamais", "Jamais relevé")]
        lignes = [[lib, d["compteurs"][cle]] for cle, lib in libelles]
    elif slug == "heures":
        entete = ["Catégorie", "Équipement", "Immatriculation",
                  "Heures parcourues (12 derniers mois)"]
        lignes = ([["Actif", a["equipement"], a["immat"], a["heures"]]
                   for a in d["actifs"]]
                  + [["Dormant", m["equipement"], m["immat"], m["heures"]]
                     for m in d["dormants"]])
    else:
        abort(404)
    return exporter_csv(entete, lignes)


@app.route("/carte/marqueurs")
def carte_marqueurs_json():
    """P3 : marqueurs de la carte en JSON, sans jamais bloquer : les CP pas
    encore resolus arrivent en tache de fond et la page se re-actualise."""
    marqueurs, non_localises, en_cours = donnees_carte(get_db(), filtre_atx())
    return {"marqueurs": marqueurs, "non_localises": non_localises,
            "en_cours": en_cours}


# ---------------------------------------------------------------------- engins
@app.route("/engins")
def engins():
    filtres = {c: request.args.get(c, "").strip()
               for c in ("q", "id", "imm", "sta", "uni", "atx",
                         "val", "loc")}
    # v2.0.2/v2.0.3 : familles et sous-familles multiples (cases a cocher
    # ou fam=9,2 / sfa=56,57 dans l'URL).
    filtres["fam"] = ",".join(request.args.getlist("fam"))
    filtres["sfa"] = ",".join(request.args.getlist("sfa"))
    # v2.2.2 : filtre Agence travaux (ATX), visible seulement de ceux qui
    # voient tout le parc (le template masque le champ pour les autres) ; le
    # filtre Etat a ete retire a la demande (la colonne reste affichee).
    liste = requete_engins(filtres, filtre_atx())
    aucune_immat = False
    if filtres.get("imm"):
        liste, aucune_immat = classer_par_identifiant(liste, filtres["imm"])
    return render_template("engins/liste.html", engins=liste, filtres=filtres,
                           aucune_immat=aucune_immat)


@app.route("/engins/nouveau", methods=["GET", "POST"])
def engin_nouveau():
    if request.method == "POST":
        if not jeton_valide():
            return refuser_double_envoi(url_for("engin_nouveau"))
        v, erreurs_saisie = champs_formulaire_engin(request.form)
        manquants = champs_obligatoires_manquants(v)
        if erreurs_saisie or manquants:
            for message in erreurs_saisie:
                flash(message, "erreur")
            if manquants:
                flash("Champs obligatoires manquants : "
                      + ", ".join(lib for _, lib in manquants) + ".", "erreur")
            return render_template("engins/formulaire.html",
                                   engin=valeurs_affichage(v),
                                   erreurs=[champ for champ, _ in manquants],
                                   titre="Nouvel équipement"), 400
        if sous_famille_incoherente(v):
            flash("La sous-famille choisie ne correspond pas à la famille.", "erreur")
            return render_template("engins/formulaire.html",
                                   engin=valeurs_affichage(v), erreurs=["SFA_ID"],
                                   titre="Nouvel équipement"), 400
        if not utilisateur_courant()["admin"]:
            v["VAL_ID"] = VALIDATION_A_VALIDER
            v["BMO_OBSVAL"] = None
        elif not v.get("VAL_ID"):
            v["VAL_ID"] = VALIDATION_A_VALIDER
        v["DTIN"] = now()
        v["LDAP_IN"] = ldap_courant()
        cols = ", ".join(v)
        curseur = get_db().execute(
            f"INSERT INTO BMO ({cols}) VALUES ({', '.join('?' * len(v))})",
            list(v.values()))
        identifiant = curseur.lastrowid
        # Option A (v2.0.1) : ID2 = ID BMO au format 000000, jamais saisi.
        get_db().execute("UPDATE BMO SET ID2 = ? WHERE ID = ?",
                         (f"{identifiant:06d}", identifiant))
        get_db().commit()
        flash(f"Équipement ajouté au parc (ID BMO {identifiant:06d}).", "ok")
        return redirect(url_for("engins"))
    return render_template("engins/formulaire.html", engin=None, erreurs=[],
                           titre="Nouvel équipement")


@app.route("/engins/<int:engin_id>")
def engin_detail(engin_id):
    engin = ligne_engin(engin_id)
    if engin is None:
        abort(404)
    db = get_db()
    hco = db.execute(
        "SELECT * FROM HCO WHERE BMO_ID = ? ORDER BY HCO_DATE_HC DESC", (engin_id,)
    ).fetchall()
    interventions = db.execute(
        """SELECT INTERVENTION.*, TYPE_INTERVENTION.TYP_LIBELLE
           FROM INTERVENTION
           LEFT JOIN TYPE_INTERVENTION ON TYPE_INTERVENTION.TYP_ID = INTERVENTION.TYP_ID
           WHERE BMO_ID = ? ORDER BY INTERVENTION.INT_DATE DESC, INTERVENTION.INT_ID DESC""",
        (engin_id,)).fetchall()
    histo = db.execute(
        """SELECT T.*, AVANT.STA_LIBELLE AS LIB_AVANT, APRES.STA_LIBELLE AS LIB_APRES
           FROM T_BMO_HISTO_STATUT T
           LEFT JOIN STATUT AVANT ON AVANT.STA_ID = T.STA_AVANT
           LEFT JOIN STATUT APRES ON APRES.STA_ID = T.STA_APRES
           WHERE T.BMO_ID = ? ORDER BY T.HIS_DATE DESC""", (engin_id,)).fetchall()
    total_cout = db.execute(
        "SELECT SUM(INT_COUT) FROM INTERVENTION WHERE BMO_ID = ?",
        (engin_id,)).fetchone()[0] or 0
    dernier_hco = db.execute(
        """SELECT * FROM HCO WHERE BMO_ID = ?
           ORDER BY HCO_DATE_HC DESC, HCO_ID DESC LIMIT 1""",
        (engin_id,)).fetchone()
    sinistres_engin = db.execute(
        """SELECT SINISTRE.SIN_ID, SINISTRE.SIN_DATE, SINISTRE.DTIN,
                  SINISTRE.SIN_STATUT, STATUT_SINISTRE.SST_LIBELLE,
                  (SELECT COUNT(*) FROM SINISTRE_PJ
                   WHERE SINISTRE_PJ.SIN_ID = SINISTRE.SIN_ID) AS NB_PJ
           FROM SINISTRE
           LEFT JOIN STATUT_SINISTRE ON STATUT_SINISTRE.SST_ID = SINISTRE.SIN_STATUT
           WHERE SINISTRE.BMO_ID = ?
           ORDER BY SINISTRE.SIN_DATE DESC, SINISTRE.SIN_ID DESC""",
        (engin_id,)).fetchall()
    return render_template("engins/detail.html", engin=engin, hco=hco,
                           interventions=interventions, histo=histo,
                           total_cout=total_cout, dernier_hco=dernier_hco,
                           sinistres_engin=sinistres_engin,
                           verrouillee=fiche_verrouillee(engin))


@app.route("/engins/<int:engin_id>/modifier", methods=["GET", "POST"])
def engin_modifier(engin_id):
    engin = ligne_engin(engin_id)
    if engin is None:
        abort(404)
    if fiche_verrouillee(engin):
        flash("Équipement sorti du parc : fiche modifiable par l'administrateur seul.",
              "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    if request.method == "POST":
        v, erreurs_saisie = champs_formulaire_engin(request.form)
        manquants = champs_obligatoires_manquants(v)
        if erreurs_saisie or manquants:
            for message in erreurs_saisie:
                flash(message, "erreur")
            if manquants:
                flash("Champs obligatoires manquants : "
                      + ", ".join(lib for _, lib in manquants) + ".", "erreur")
            return render_template("engins/formulaire.html",
                                   engin=dict(valeurs_affichage(v), ID=engin_id),
                                   erreurs=[champ for champ, _ in manquants],
                                   titre=f"Modifier — {engin['BMO_MAR']} {engin['BMO_MOD']}"), 400
        if sous_famille_incoherente(v):
            flash("La sous-famille choisie ne correspond pas à la famille.", "erreur")
            return render_template("engins/formulaire.html",
                                   engin=dict(valeurs_affichage(v), ID=engin_id),
                                   erreurs=["SFA_ID"],
                                   titre=f"Modifier — {engin['BMO_MAR']} {engin['BMO_MOD']}"), 400
        if not utilisateur_courant()["admin"]:
            v["VAL_ID"] = engin["VAL_ID"]
            v["BMO_OBSVAL"] = engin["BMO_OBSVAL"]
            touche_fond = any(champ not in CHAMPS_EXPLOITATION and v[champ] != engin[champ]
                              for champ in v if champ in engin.keys())
            if touche_fond and engin["VAL_ID"] == VALIDATION_VALIDE:
                v["VAL_ID"] = VALIDATION_A_VALIDER
        elif not v.get("VAL_ID"):
            v["VAL_ID"] = engin["VAL_ID"]
        v["DTUP"] = now()
        v["LDAP_UP"] = ldap_courant()
        # Option A (v2.0.1) : ID2 reste l'ID BMO au format 000000.
        v["ID2"] = f"{engin_id:06d}"
        set_parts = ", ".join(f"{c} = ?" for c in v)
        get_db().execute(f"UPDATE BMO SET {set_parts} WHERE ID = ?",
                         list(v.values()) + [engin_id])
        enregistrer_histo_statut(engin_id, engin["STA_ID"], v["STA_ID"])
        get_db().commit()
        flash("Fiche équipement mise à jour.", "ok")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    return render_template("engins/formulaire.html", engin=engin, erreurs=[],
                           titre=f"Modifier — {engin['BMO_MAR']} {engin['BMO_MOD']}")


@app.route("/engins/<int:engin_id>/validation-confirmer", methods=["POST"])
def engin_validation_confirmee(engin_id):
    engin = ligne_engin(engin_id)
    if engin is None:
        abort(404)
    if engin["VAL_ID"] != VALIDATION_A_CORRIGER:
        flash("Cet engin n'est pas au statut « A corriger ».", "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    get_db().execute(
        "UPDATE BMO SET VAL_ID = ?, DTUP = ?, LDAP_UP = ? WHERE ID = ?",
        (VALIDATION_A_VALIDER, now(), ldap_courant(), engin_id))
    get_db().commit()
    flash("Fiche marquée comme corrigée : elle repasse en « A valider ».", "ok")
    return redirect(url_for("engin_detail", engin_id=engin_id))


@app.route("/engins/<int:engin_id>/supprimer", methods=["POST"])
def engin_supprimer(engin_id):
    exiger_admin()
    db = get_db()
    db.execute("DELETE FROM INTERVENTION WHERE BMO_ID = ?", (engin_id,))
    db.execute("DELETE FROM HCO WHERE BMO_ID = ?", (engin_id,))
    db.execute("DELETE FROM T_BMO_HISTO_STATUT WHERE BMO_ID = ?", (engin_id,))
    db.execute("DELETE FROM BMO_PJ WHERE BMO_ID = ?", (engin_id,))
    db.execute("DELETE FROM BMO WHERE ID = ?", (engin_id,))
    db.commit()
    flash("Engin supprimé du parc.", "ok")
    return redirect(url_for("engins"))


@app.route("/engins/<int:engin_id>/statut", methods=["POST"])
def engin_statut(engin_id):
    engin = ligne_engin(engin_id)
    if engin is None:
        abort(404)
    if fiche_verrouillee(engin):
        flash("Équipement sorti du parc : statut modifiable par l'administrateur seul.",
              "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    nouveau = request.form.get("STA_ID", "").strip()
    try:
        sta = int(nouveau) if nouveau else None
    except ValueError:
        flash("Statut invalide.", "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    date_sortie = request.form.get("BMO_SOR", "").strip() or None
    if not date_valide(date_sortie):
        flash("La date de sortie doit être une date au format AAAA-MM-JJ.", "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    if sta == id_statut_sortie() and not date_sortie and not engin["BMO_SOR"]:
        flash("La date de sortie du parc est obligatoire "
              "(date de vente ou de mise au rebut).", "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    get_db().execute(
        "UPDATE BMO SET STA_ID = ?, DTUP = ?, LDAP_UP = ? WHERE ID = ?",
        (sta, now(), ldap_courant(), engin_id))
    if sta == id_statut_sortie() and date_sortie:
        get_db().execute("UPDATE BMO SET BMO_SOR = ? WHERE ID = ?",
                         (date_sortie, engin_id))
    enregistrer_histo_statut(engin_id, engin["STA_ID"], sta,
                             request.form.get("commentaire", "").strip())
    get_db().commit()
    flash("Statut mis à jour.", "ok")
    return redirect(url_for("engin_detail", engin_id=engin_id))


# ------------------------------------------------------------- compteurs horaires
@app.route("/engins/<int:engin_id>/hco", methods=["POST"])
def hco_ajouter(engin_id):
    engin = ligne_engin(engin_id)
    if engin is None:
        abort(404)
    if fiche_verrouillee(engin):
        flash("Équipement sorti du parc : saisie réservée à l'administrateur.", "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    if not jeton_valide():
        return refuser_double_envoi(url_for("engin_detail", engin_id=engin_id))
    date = request.form.get("HCO_DATE_HC", "").strip()
    valeur, message = nombre_sur(request.form.get("HCO_VALEUR_HC"), "HCO_VALEUR_HC")
    if not date or not date_valide(date):
        flash("Date du relevé obligatoire, au format AAAA-MM-JJ.", "erreur")
    elif message:
        flash(message, "erreur")
    elif valeur is None:
        flash("Valeur du compteur obligatoire.", "erreur")
    else:
        get_db().execute(
            """INSERT INTO HCO (BMO_ID, HCO_DATE_HC, HCO_VALEUR_HC, HCO_COMMENTAIRE,
               DTIN, LDAP_IN) VALUES (?, ?, ?, ?, ?, ?)""",
            (engin_id, date, valeur,
             request.form.get("HCO_COMMENTAIRE", "").strip() or None, now(),
             ldap_courant()))
        get_db().execute(
            """UPDATE BMO SET BMO_HEURES = ?, BMO_DATEHC = ?, DTUP = ?, LDAP_UP = ?
               WHERE ID = ?""",
            (valeur, date, now(), ldap_courant(), engin_id))
        get_db().commit()
        flash("Relevé de compteur horaire enregistré.", "ok")
    return redirect(url_for("engin_detail", engin_id=engin_id))


@app.route("/hco/<int:hco_id>/supprimer", methods=["POST"])
def hco_supprimer(hco_id):
    exiger_admin()
    ligne = get_db().execute("SELECT BMO_ID FROM HCO WHERE HCO_ID = ?",
                             (hco_id,)).fetchone()
    if ligne is None or ligne_engin(ligne["BMO_ID"]) is None:
        abort(404)
    get_db().execute("DELETE FROM HCO WHERE HCO_ID = ?", (hco_id,))
    get_db().commit()
    flash("Relevé supprimé.", "ok")
    return redirect(url_for("engin_detail", engin_id=ligne["BMO_ID"]))


# ----------------------------------------------------------------- interventions
@app.route("/interventions")
def interventions():
    filtres = {c: request.args.get(c, "").strip()
               for c in ("q", "typ", "bmo", "du", "au")}
    sql = """SELECT INTERVENTION.*, BMO.BMO_MAR, BMO.BMO_MOD, BMO.BMO_IMMAT,
                    BMO.BMO_SERIE, TYPE_INTERVENTION.TYP_LIBELLE
             FROM INTERVENTION
             LEFT JOIN BMO ON BMO.ID = INTERVENTION.BMO_ID
             LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
             LEFT JOIN TYPE_INTERVENTION ON TYPE_INTERVENTION.TYP_ID = INTERVENTION.TYP_ID
             WHERE 1=1"""
    params = []
    atx = filtre_atx()
    if atx is not None:
        sql += " AND UNITE.ATX_ID = ?"
        params.append(atx)
    if filtres["q"]:
        sql += """ AND (INTERVENTION.INT_LIBELLE LIKE ? OR INTERVENTION.INT_DESCRIPTION
                  LIKE ? OR INTERVENTION.INT_INTERVENANT LIKE ? OR BMO.BMO_MAR LIKE ?
                  OR BMO.BMO_MOD LIKE ? OR BMO.BMO_IMMAT LIKE ?)"""
        motif = f"%{filtres['q']}%"
        params += [motif] * 6
    if filtres["typ"]:
        sql += " AND INTERVENTION.TYP_ID = ?"
        params.append(filtres["typ"])
    if filtres["bmo"]:
        sql += " AND INTERVENTION.BMO_ID = ?"
        params.append(filtres["bmo"])
    if filtres["du"]:
        sql += " AND INTERVENTION.INT_DATE >= ?"
        params.append(filtres["du"])
    if filtres["au"]:
        sql += " AND INTERVENTION.INT_DATE <= ?"
        params.append(filtres["au"])
    sql += " ORDER BY INTERVENTION.INT_DATE DESC"
    liste = get_db().execute(sql, params).fetchall()
    total = sum(i["INT_COUT"] or 0 for i in liste)
    return render_template("interventions/liste.html", interventions=liste,
                           filtres=filtres, total=total)


@app.route("/engins/<int:engin_id>/interventions", methods=["POST"])
def intervention_ajouter(engin_id):
    engin = ligne_engin(engin_id)
    if engin is None:
        abort(404)
    if fiche_verrouillee(engin):
        flash("Équipement sorti du parc : saisie réservée à l'administrateur.", "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    if not jeton_valide():
        return refuser_double_envoi(url_for("engin_detail", engin_id=engin_id))
    date = request.form.get("INT_DATE", "").strip()
    cout, message_cout = nombre_sur(request.form.get("INT_COUT"), "INT_COUT")
    heures, message_heures = nombre_sur(request.form.get("INT_HEURES"), "INT_HEURES")
    if not date or not date_valide(date):
        flash("La date de l'intervention est obligatoire, au format AAAA-MM-JJ.",
              "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    if message_cout or message_heures:
        flash(message_cout or message_heures, "erreur")
        return redirect(url_for("engin_detail", engin_id=engin_id))
    get_db().execute(
        """INSERT INTO INTERVENTION (BMO_ID, TYP_ID, INT_DATE, INT_LIBELLE,
           INT_DESCRIPTION, INT_COUT, INT_INTERVENANT, INT_HEURES, INT_AVENIR,
           DTIN, LDAP_IN)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (engin_id,
         request.form.get("TYP_ID", "").strip() or None, date,
         request.form.get("INT_LIBELLE", "").strip() or None,
         request.form.get("INT_DESCRIPTION", "").strip() or None,
         cout,
         request.form.get("INT_INTERVENANT", "").strip() or None,
         heures,
         1 if request.form.get("INT_AVENIR") else 0, now(), ldap_courant()))
    get_db().commit()
    flash("Intervention enregistrée.", "ok")
    return redirect(url_for("engin_detail", engin_id=engin_id))


@app.route("/interventions/<int:int_id>/modifier", methods=["GET", "POST"])
def intervention_modifier(int_id):
    db = get_db()
    intervention = db.execute(
        "SELECT * FROM INTERVENTION WHERE INT_ID = ?", (int_id,)).fetchone()
    if intervention is None or ligne_engin(intervention["BMO_ID"]) is None:
        abort(404)
    if fiche_verrouillee(ligne_engin(intervention["BMO_ID"])):
        flash("Équipement sorti du parc : saisie réservée à l'administrateur.", "erreur")
        return redirect(url_for("engin_detail",
                                engin_id=intervention["BMO_ID"]))
    if request.method == "POST":
        date = request.form.get("INT_DATE", "").strip()
        cout, message_cout = nombre_sur(request.form.get("INT_COUT"), "INT_COUT")
        heures, message_heures = nombre_sur(request.form.get("INT_HEURES"),
                                            "INT_HEURES")
        if not date or not date_valide(date):
            flash("La date de l'intervention est obligatoire, au format "
                  "AAAA-MM-JJ.", "erreur")
            return redirect(url_for("engin_detail", engin_id=intervention["BMO_ID"]))
        if message_cout or message_heures:
            flash(message_cout or message_heures, "erreur")
            return redirect(url_for("engin_detail", engin_id=intervention["BMO_ID"]))
        db.execute(
            """UPDATE INTERVENTION SET TYP_ID = ?, INT_DATE = ?, INT_LIBELLE = ?,
               INT_DESCRIPTION = ?, INT_COUT = ?, INT_INTERVENANT = ?,
               INT_HEURES = ?, INT_AVENIR = ?, DTUP = ? WHERE INT_ID = ?""",
            (request.form.get("TYP_ID", "").strip() or None, date,
             request.form.get("INT_LIBELLE", "").strip() or None,
             request.form.get("INT_DESCRIPTION", "").strip() or None,
             cout,
             request.form.get("INT_INTERVENANT", "").strip() or None,
             heures,
             1 if request.form.get("INT_AVENIR") else 0, now(), int_id))
        db.commit()
        flash("Intervention mise à jour.", "ok")
        return redirect(url_for("engin_detail", engin_id=intervention["BMO_ID"]))
    return render_template("interventions/formulaire.html", intervention=intervention,
                           titre="Modifier l'intervention")


@app.route("/interventions/<int:int_id>/supprimer", methods=["POST"])
def intervention_supprimer(int_id):
    exiger_admin()
    ligne = get_db().execute("SELECT BMO_ID FROM INTERVENTION WHERE INT_ID = ?",
                             (int_id,)).fetchone()
    if ligne is None or ligne_engin(ligne["BMO_ID"]) is None:
        abort(404)
    get_db().execute("DELETE FROM INTERVENTION WHERE INT_ID = ?", (int_id,))
    get_db().commit()
    flash("Intervention supprimée.", "ok")
    return redirect(url_for("engin_detail", engin_id=ligne["BMO_ID"]))


# ------------------------------------------------------------------- sinistres
# Module de déclaration de sinistre (incendie sur équipement en forêt),
# repris de la « Fiche protocole incendie 2021 » : le sinistre est toujours
# rattaché à un équipement du parc, tout utilisateur peut déclarer, la
# clôture est réservée à l'administrateur.

SELECT_SINISTRE = """SELECT SINISTRE.*, BMO.BMO_MAR, BMO.BMO_MOD, BMO.BMO_IMMAT,
                            BMO.BMO_SERIE, BMO.BMO_BLINDAGE, BMO.BMO_DATEHA,
                            BMO.BMO_LOC, UNITE.UNI_LIBELLE, ATX.ATX_LIBELLE,
                            ATX.ATX_ID AS SIN_ATX_ID,
                            STATUT_SINISTRE.SST_LIBELLE,
                            TYPE_SINISTRE.TYP_LIBELLE AS SIN_TYPE_LIBELLE,
                            (SELECT COUNT(*) FROM SINISTRE_PJ
                             WHERE SINISTRE_PJ.SIN_ID = SINISTRE.SIN_ID) AS NB_PJ
                     FROM SINISTRE
                     LEFT JOIN BMO ON BMO.ID = SINISTRE.BMO_ID
                     LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
                     LEFT JOIN ATX ON ATX.ATX_ID = UNITE.ATX_ID
                     LEFT JOIN STATUT_SINISTRE
                          ON STATUT_SINISTRE.SST_ID = SINISTRE.SIN_STATUT
                     LEFT JOIN TYPE_SINISTRE
                          ON TYPE_SINISTRE.TYP_ID = SINISTRE.SIN_TYPE"""

CHAMPS_SINISTRE_TEXTE = (
    "SIN_HDEP", "SIN_HMAI", "SIN_COMMUNE", "SIN_CP", "SIN_FORET", "SIN_GPS",
    "SIN_BRIGADE", "SIN_PROPRIETE", "SIN_ATTELE", "SIN_ENTRETIENS",
    "SIN_TRAVAUX", "SIN_CIRCONSTANCES", "SIN_CONDUITE", "SIN_DEGATS",
    "SIN_TOPO", "CH_NOM", "CH_PRENOM", "CH_FONCTION", "CH_TEL",
    "CH_BLESSURES", "CH_PERMIS", "CH_CACES", "CH_AUTORISATION",
    "CDTX_CONTACT", "CDTX_TEL", "CDTX_MEL",
    "RUP_CONTACT", "RUP_TEL", "RUP_MEL",
    "DATX_CONTACT", "DATX_TEL", "DATX_MEL",
)

CHAMPS_SINISTRE_COCHES = (
    "INT_ONF", "INT_POMPIERS", "INT_GENDARMERIE",
    "CH_BLESSE", "CH_HOSPITALISE", "CH_CHOQUE", "CH_AUTRE",
)


def sinistre_par_id(sin_id):
    """Lit un sinistre et applique la visibilité ATX (comme les équipements :
    un utilisateur non admin ne voit que son ATX)."""
    sin = get_db().execute(SELECT_SINISTRE + " WHERE SINISTRE.SIN_ID = ?",
                           (sin_id,)).fetchone()
    if sin is None:
        return None
    atx = filtre_atx()
    if atx is not None and sin["SIN_ATX_ID"] != atx:
        return None
    return sin


def sinistre_modifiable(sin):
    """Un utilisateur lambda peut modifier la déclaration tant qu'elle est au
    statut « Déclaré » ; l'administrateur peut toujours."""
    if utilisateur_courant()["admin"]:
        return True
    return sin["SIN_STATUT"] == SINISTRE_DECLARE


def valeurs_sinistre(form):
    v = {champ: (form.get(champ, "").strip() or None) for champ in CHAMPS_SINISTRE_TEXTE}
    v.update({champ: 1 if form.get(champ) else 0 for champ in CHAMPS_SINISTRE_COCHES})
    return v


def mail_sinistre(sin):
    """v2.2.0 : construit le mail d'alerte d'encadrement d'un sinistre
    incendie. Renvoie (destinataires, objet, corps, roles_sans_adresse).
    L'envoi n'est PAS fait par BMO : un lien mailto pré-remplit le client
    de messagerie du poste (Outlook) et l'agent garde la main avant
    d'envoyer."""
    def texte(champ):
        return str(sin[champ] or "").strip() if champ in sin.keys() else ""

    roles = (("Conducteur de travaux (CTX)", "CDTX_MEL"),
             ("Responsable UP", "RUP_MEL"),
             ("DATX", "DATX_MEL"))
    destinataires, sans_adresse = [], []
    for role, champ in roles:
        mel = texte(champ)
        if mel and mel not in destinataires:
            destinataires.append(mel)
        else:
            sans_adresse.append(role)
    if MEL_ADMIN not in destinataires:
        destinataires.append(MEL_ADMIN)

    equipement = " ".join(x for x in (texte("BMO_MAR"), texte("BMO_MOD"))
                          if x) or f"Équipement {sin['BMO_ID']}"
    if texte("BMO_IMMAT"):
        equipement += f" ({texte('BMO_IMMAT')})"
    # badge « déclaration tardive » : même règle (> 24 h) que le filtre Jinja
    tardif = ""
    try:
        dep = datetime.strptime(str(sin["SIN_DATE"])[:10], "%Y-%m-%d")
        dec = datetime.strptime(str(sin["DTIN"])[:19], "%Y-%m-%d %H:%M:%S")
        if dec - dep > timedelta(hours=24):
            tardif = " — DÉCLARATION TARDIVE (> 24 h)"
    except ValueError:
        pass
    objet = (f"Sinistre incendie SIN-{sin['SIN_ID']:06d} — {equipement} "
             f"— {str(sin['SIN_DATE'])[:10]}{tardif}")

    lignes = [f"Déclaration de sinistre incendie SIN-{sin['SIN_ID']:06d}.",
              f"Équipement : {equipement}"]
    if texte("SIN_HDEP") or texte("SIN_HMAI"):
        lignes.append(f"Heures : départ {texte('SIN_HDEP') or '?'} / "
                      f"incendie maîtrisé {texte('SIN_HMAI') or '?'}")
    lieu = ", ".join(x for x in (texte("SIN_COMMUNE"), texte("SIN_CP")) if x)
    if lieu:
        lignes.append(f"Lieu : {lieu}" + (f" — forêt de {texte('SIN_FORET')}"
                                            if texte("SIN_FORET") else ""))
    if texte("SIN_GPS"):
        lignes.append(f"Coordonnées GPS : {texte('SIN_GPS')}")
    if texte("SIN_PROPRIETE"):
        lignes.append(f"Propriété du matériel : {texte('SIN_PROPRIETE')}")
    if texte("SIN_ATTELE"):
        lignes.append(f"Matériel attelé : {texte('SIN_ATTELE')}")
    intervenants = [lib for champ, lib in (("INT_ONF", "Personnels ONF"),
                                           ("INT_POMPIERS", "Pompiers"),
                                           ("INT_GENDARMERIE", "Gendarmerie"))
                    if sin[champ]]
    if intervenants:
        ligne = "Intervenants : " + ", ".join(intervenants)
        if texte("SIN_BRIGADE"):
            ligne += f" (brigade de gendarmerie : {texte('SIN_BRIGADE')})"
        lignes.append(ligne)
    for champ, titre in (("SIN_CIRCONSTANCES", "Circonstances"),
                         ("SIN_CONDUITE", "Conduite tenue"),
                         ("SIN_DEGATS", "Dégâts apparents")):
        if texte(champ):
            lignes.append(f"{titre} : {texte(champ)}")
    if texte("CH_NOM") or texte("CH_PRENOM"):
        conducteur = ((texte("CH_NOM") + " " + texte("CH_PRENOM")).strip())
        if texte("CH_TEL"):
            conducteur += f" (tél. {texte('CH_TEL')})"
        lignes.append(f"Conducteur : {conducteur}")
    encadrement = []
    for role, prefixe in (("CTX", "CDTX"), ("RUP", "RUP"), ("DATX", "DATX")):
        contact = texte(prefixe + "_CONTACT")
        if not contact:
            contact = ((texte(prefixe + "_NOM") + " "
                        + texte(prefixe + "_PRENOM")).strip())
        if contact:
            details = ", ".join(x for x in (texte(prefixe + "_TEL"),
                                            texte(prefixe + "_MEL")) if x)
            encadrement.append(f"{role} : {contact}" + (f" ({details})"
                                                        if details else ""))
    if encadrement:
        lignes.append("Encadrement : " + " / ".join(encadrement))
    if texte("SIN_COMMENTAIRE"):
        lignes.append(f"Commentaire : {texte('SIN_COMMENTAIRE')}")
    lignes.append("")
    lignes.append("Rappel du protocole : ne déplacez pas le matériel "
                  "endommagé (sauf demande écrite de l'assureur/loueur, "
                  "exception faite de la puissance publique), sécurisez la "
                  "zone (bâche plastique, rubalise) et transmettez le rapport "
                  "dans les 24 h.")
    if sans_adresse:
        lignes.append("Adresses manquantes dans BMO pour : "
                      + ", ".join(sans_adresse))
    lignes.append("")
    lignes.append(f"(Mail préparé par BMO 2.0 depuis la fiche du sinistre "
                  f"SIN-{sin['SIN_ID']:06d}.)")
    corps = "\r\n".join(lignes)
    mailto = ("mailto:" + ",".join(destinataires)
              + "?subject=" + urllib.parse.quote(objet)
              + "&body=" + urllib.parse.quote(corps))
    return destinataires, objet, mailto, sans_adresse


def nettoyage_nom_fichier(nom):
    """S1 : ne garde du nom original que des caracteres sur et limite la
    longueur (le nom affiche a l'utilisateur, pas celui stocke sur disque)."""
    nom = Path(nom or "piece").name
    nom = re.sub(r"[^\w .()\-]", "_", nom, flags=re.UNICODE).strip("._ ")
    return (nom or "piece")[:120]


@app.route("/sinistres")
def sinistres():
    filtres = {c: request.args.get(c, "").strip()
               for c in ("bmo", "du", "au", "statut")}
    sql = SELECT_SINISTRE + " WHERE 1=1"
    params = []
    atx = filtre_atx()
    if atx is not None:
        sql += " AND ATX.ATX_ID = ?"
        params.append(atx)
    if filtres["bmo"]:
        if filtres["bmo"].isdigit():
            sql += " AND SINISTRE.BMO_ID = ?"
            params.append(int(filtres["bmo"]))
        else:
            motif = f"%{filtres['bmo']}%"
            sql += """ AND (BMO.BMO_MAR LIKE ? OR BMO.BMO_MOD LIKE ?
                      OR BMO.BMO_IMMAT LIKE ?)"""
            params += [motif] * 3
    if filtres["du"]:
        sql += " AND SINISTRE.SIN_DATE >= ?"
        params.append(filtres["du"])
    if filtres["au"]:
        sql += " AND SINISTRE.SIN_DATE <= ?"
        params.append(filtres["au"])
    if filtres["statut"]:
        sql += " AND SINISTRE.SIN_STATUT = ?"
        params.append(filtres["statut"])
    sql += " ORDER BY SINISTRE.SIN_DATE DESC, SINISTRE.SIN_ID DESC"
    return render_template("sinistres/liste.html", sinistres=get_db().execute(
        sql, params).fetchall(), filtres=filtres)


@app.route("/sinistres/nouveau", methods=["GET", "POST"])
def sinistre_nouveau():
    bmo_id = request.values.get("bmo", "").strip()
    engin = ligne_engin(int(bmo_id)) if bmo_id.isdigit() else None
    if engin is None:
        flash("Le sinistre doit être rattaché à un équipement du parc.", "erreur")
        return redirect(url_for("sinistres"))
    # R6 (v2.0.4) : le type de sinistre est demandé au début. Seul l'incendie
    # est pris en charge pour l'instant ; les autres types restent proposés
    # mais affichés « disponible prochainement » (TYP_ACTIF = 0).
    type_demande = request.values.get("type", "").strip().lower()
    type_sinistre = None
    for t in options("types_sinistres"):
        if t["TYP_ACTIF"] and t["TYP_LIBELLE"].lower() == type_demande:
            type_sinistre = t
            break
    if type_sinistre is None:
        if request.method == "POST":
            flash("Le type de sinistre choisi n'est pas disponible : seul "
                  "l'incendie est pris en charge pour le moment.", "erreur")
            return redirect(url_for("sinistre_nouveau", bmo=bmo_id))
        return render_template("sinistres/choix.html", engin=engin,
                               types=options("types_sinistres"),
                               titre="Quel type de sinistre ?")
    if request.method == "POST":
        if not jeton_valide():
            return refuser_double_envoi(url_for("sinistre_nouveau", bmo=bmo_id))
        date = request.form.get("SIN_DATE", "").strip()
        if not date or not date_valide(date):
            flash("La date du sinistre est obligatoire, au format AAAA-MM-JJ.",
                  "erreur")
            return render_template("sinistres/formulaire.html", sinistre=None,
                                   engin=engin, erreurs=["SIN_DATE"],
                                   type_sinistre=type_sinistre,
                                   titre="Déclarer un sinistre"), 400
        v = valeurs_sinistre(request.form)
        v["BMO_ID"] = engin["ID"]
        v["SIN_DATE"] = date
        v["SIN_TYPE"] = type_sinistre["TYP_ID"]
        v["SIN_STATUT"] = SINISTRE_DECLARE
        v["DTIN"] = now()
        v["LDAP_IN"] = ldap_courant()
        cols = ", ".join(v)
        curseur = get_db().execute(
            f"INSERT INTO SINISTRE ({cols}) VALUES ({', '.join('?' * len(v))})",
            list(v.values()))
        sin_id = curseur.lastrowid
        get_db().commit()
        flash(f"Déclaration de sinistre enregistrée (n° SIN-{sin_id:06d}).", "ok")
        # v2.2.0 : à la création, le mail d'alerte d'encadrement s'ouvre
        # pré-rempli dans le client de messagerie du poste (voir detail).
        return redirect(url_for("sinistre_detail", sin_id=sin_id, alerter=1))
    pre_rempli = {"SIN_CP": engin["BMO_LOC"], "SIN_PROPRIETE": "ONF"}
    return render_template("sinistres/formulaire.html", sinistre=pre_rempli,
                           engin=engin, erreurs=[], type_sinistre=type_sinistre,
                           titre="Déclarer un sinistre")


@app.route("/sinistres/<int:sin_id>")
def sinistre_detail(sin_id):
    sin = sinistre_par_id(sin_id)
    if sin is None:
        abort(404)
    pieces = get_db().execute(
        "SELECT * FROM SINISTRE_PJ WHERE SIN_ID = ? ORDER BY PJ_ID DESC",
        (sin_id,)).fetchall()
    _, _, mailto, _ = mail_sinistre(sin)
    return render_template("sinistres/detail.html", sinistre=sin, pieces=pieces,
                           modifiable=sinistre_modifiable(sin),
                           mailto=mailto,
                           alerter=request.args.get("alerter") == "1")


@app.route("/sinistres/<int:sin_id>/modifier", methods=["GET", "POST"])
def sinistre_modifier(sin_id):
    sin = sinistre_par_id(sin_id)
    if sin is None:
        abort(404)
    if not sinistre_modifiable(sin):
        flash("Cette déclaration est clôturée : modification réservée à "
              "l'administrateur.", "erreur")
        return redirect(url_for("sinistre_detail", sin_id=sin_id))
    engin = ligne_engin(sin["BMO_ID"])
    if request.method == "POST":
        if not jeton_valide():
            return refuser_double_envoi(url_for("sinistre_detail", sin_id=sin_id))
        date = request.form.get("SIN_DATE", "").strip()
        if not date or not date_valide(date):
            flash("La date du sinistre est obligatoire, au format AAAA-MM-JJ.",
                  "erreur")
            return render_template("sinistres/formulaire.html", sinistre=sin,
                                   engin=engin, erreurs=["SIN_DATE"],
                                   titre="Modifier le sinistre"), 400
        v = valeurs_sinistre(request.form)
        v["SIN_DATE"] = date
        v["DTUP"] = now()
        v["LDAP_UP"] = ldap_courant()
        set_parts = ", ".join(f"{c} = ?" for c in v)
        get_db().execute(f"UPDATE SINISTRE SET {set_parts} WHERE SIN_ID = ?",
                         list(v.values()) + [sin_id])
        get_db().commit()
        flash("Déclaration de sinistre mise à jour.", "ok")
        return redirect(url_for("sinistre_detail", sin_id=sin_id))
    return render_template("sinistres/formulaire.html", sinistre=sin, engin=engin,
                           erreurs=[], titre="Modifier le sinistre")


@app.route("/sinistres/<int:sin_id>/statut", methods=["POST"])
def sinistre_statut(sin_id):
    exiger_admin()
    sin = sinistre_par_id(sin_id)
    if sin is None:
        abort(404)
    statut = request.form.get("SIN_STATUT", "").strip()
    if not statut.isdigit() or not get_db().execute(
            "SELECT 1 FROM STATUT_SINISTRE WHERE SST_ID = ?",
            (int(statut),)).fetchone():
        flash("Statut de sinistre inconnu.", "erreur")
        return redirect(url_for("sinistre_detail", sin_id=sin_id))
    get_db().execute(
        """UPDATE SINISTRE SET SIN_STATUT = ?, DTUP = ?, LDAP_UP = ?
           WHERE SIN_ID = ?""", (int(statut), now(), ldap_courant(), sin_id))
    get_db().commit()
    flash("Statut du sinistre mis à jour.", "ok")
    return redirect(url_for("sinistre_detail", sin_id=sin_id))


@app.route("/sinistres/<int:sin_id>/pj", methods=["POST"])
def sinistre_pj_ajouter(sin_id):
    sin = sinistre_par_id(sin_id)
    if sin is None:
        abort(404)
    if not sinistre_modifiable(sin):
        flash("Cette déclaration est clôturée : ajout réservé à "
              "l'administrateur.", "erreur")
        return redirect(url_for("sinistre_detail", sin_id=sin_id))
    if not jeton_valide():
        return refuser_double_envoi(url_for("sinistre_detail", sin_id=sin_id))
    fichier = request.files.get("fichier")
    if not fichier or not fichier.filename:
        flash("Merci de choisir un fichier.", "erreur")
        return redirect(url_for("sinistre_detail", sin_id=sin_id))
    ext = Path(fichier.filename).suffix.lower()
    if ext not in EXTENSIONS_PJ:
        flash("Type de fichier non autorisé (photos, PDF ou documents "
              "Office uniquement).", "erreur")
        return redirect(url_for("sinistre_detail", sin_id=sin_id))
    contenu = fichier.read()
    if len(contenu) > TAILLE_PJ_MAX:
        flash("Fichier trop volumineux (10 Mo maximum).", "erreur")
        return redirect(url_for("sinistre_detail", sin_id=sin_id))
    nom_stocke = f"{sin_id}_{uuid.uuid4().hex[:8]}{ext}"
    dossier = dossier_pj()
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / nom_stocke).write_bytes(contenu)
    except OSError:
        journaliser(f"Écriture impossible dans {dossier} (sinistre {sin_id})")
        flash("Impossible d'enregistrer le fichier sur le partage.", "erreur")
        return redirect(url_for("sinistre_detail", sin_id=sin_id))
    get_db().execute(
        """INSERT INTO SINISTRE_PJ (SIN_ID, PJ_NOM, PJ_TYPE, PJ_TAILLE,
           PJ_FICHIER, PJ_DATE, PJ_LDAP) VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (sin_id, nettoyage_nom_fichier(fichier.filename), fichier.mimetype,
         len(contenu), nom_stocke, now(), ldap_courant()))
    get_db().commit()
    flash("Pièce jointe ajoutée.", "ok")
    return redirect(url_for("sinistre_detail", sin_id=sin_id))


@app.route("/sinistres/pj/<int:pj_id>")
def sinistre_pj_telecharger(pj_id):
    piece = get_db().execute(
        """SELECT SINISTRE_PJ.*, ATX.ATX_ID AS SIN_ATX_ID
           FROM SINISTRE_PJ
           JOIN SINISTRE ON SINISTRE.SIN_ID = SINISTRE_PJ.SIN_ID
           LEFT JOIN BMO ON BMO.ID = SINISTRE.BMO_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
           LEFT JOIN ATX ON ATX.ATX_ID = UNITE.ATX_ID
           WHERE SINISTRE_PJ.PJ_ID = ?""", (pj_id,)).fetchone()
    if piece is None:
        abort(404)
    atx = filtre_atx()
    if atx is not None and piece["SIN_ATX_ID"] != atx:
        abort(404)
    nom_stocke = Path(piece["PJ_FICHIER"]).name
    chemin = dossier_pj() / nom_stocke
    if not chemin.is_file():
        abort(404)
    return send_file(chemin, as_attachment=True, download_name=piece["PJ_NOM"])


@app.route("/sinistres/pj/<int:pj_id>/supprimer", methods=["POST"])
def sinistre_pj_supprimer(pj_id):
    piece = get_db().execute(
        """SELECT SINISTRE_PJ.*, ATX.ATX_ID AS SIN_ATX_ID
           FROM SINISTRE_PJ
           JOIN SINISTRE ON SINISTRE.SIN_ID = SINISTRE_PJ.SIN_ID
           LEFT JOIN BMO ON BMO.ID = SINISTRE.BMO_ID
           LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
           LEFT JOIN ATX ON ATX.ATX_ID = UNITE.ATX_ID
           WHERE SINISTRE_PJ.PJ_ID = ?""", (pj_id,)).fetchone()
    if piece is None:
        abort(404)
    atx = filtre_atx()
    if atx is not None and piece["SIN_ATX_ID"] != atx:
        abort(404)
    u = utilisateur_courant()
    if not u["admin"] and (piece["PJ_LDAP"] or "").upper() != ldap_courant().upper():
        abort(403)
    chemin = dossier_pj() / Path(piece["PJ_FICHIER"]).name
    try:
        chemin.unlink(missing_ok=True)
    except OSError:
        journaliser(f"Suppression impossible : {chemin}")
    get_db().execute("DELETE FROM SINISTRE_PJ WHERE PJ_ID = ?", (pj_id,))
    get_db().commit()
    flash("Pièce jointe supprimée.", "ok")
    return redirect(url_for("sinistre_detail", sin_id=piece["SIN_ID"]))


@app.route("/sinistres/<int:sin_id>/impression")
def sinistre_impression(sin_id):
    sin = sinistre_par_id(sin_id)
    if sin is None:
        abort(404)
    pieces = get_db().execute(
        "SELECT * FROM SINISTRE_PJ WHERE SIN_ID = ? ORDER BY PJ_ID",
        (sin_id,)).fetchall()
    return render_template("sinistres/impression.html", sinistre=sin, pieces=pieces)


# ------------------------------------------------------------------ référentiels
@app.route("/referentiels")
def referentiels():
    exiger_admin()
    return render_template("referentiels/index.html", referentiels=REFERENTIELS)


@app.route("/referentiels/<slug>", methods=["GET", "POST"])
def referentiel(slug):
    exiger_admin()
    ref = referentiel_existant(slug)
    if request.method == "POST":
        action = request.form.get("action", "ajouter")
        if action == "supprimer":
            cle = ref["colonnes"][0][0]
            get_db().execute(f"DELETE FROM {ref['table']} WHERE {cle} = ?",
                             (request.form.get("id", ""),))
            get_db().commit()
            flash("Élément supprimé.", "ok")
            return redirect(url_for("referentiel", slug=slug))
        if request.form.get("id"):
            return maj_referentiel(slug, request.form.get("id"))
        return inserer_referentiel(slug)
    jointures = " ".join(ref.get("jointures", []))
    ordre = ref.get("ordre") or ", ".join(c[0] for c in ref["colonnes"])
    lignes = get_db().execute(
        f"SELECT {', '.join(c[0] for c in ref['colonnes'])} FROM {ref['table']} "
        f"{jointures} ORDER BY {ordre}").fetchall()
    fks = {c[0]: fk_de(ref, c[0]) for c in ref["champs"] if c[2].startswith("fk:")}
    ligne_modifiee = None
    id_modifie = request.args.get("modifie")
    if id_modifie:
        cle = ref["colonnes"][0][0]
        ligne_modifiee = get_db().execute(
            f"SELECT * FROM {ref['table']} WHERE {cle} = ?", (id_modifie,)).fetchone()
        if ligne_modifiee is None:
            abort(404)
    return render_template("referentiels/table.html", ref=ref, slug=slug,
                           lignes=lignes, fks=fks, ligne_modifiee=ligne_modifiee)


# ------------------------------------------------------------------------ export
@app.route("/export/<quoi>")
def export(quoi):
    if quoi == "engins":
        lignes = [[f"{e['ID']:06d}", e["FAM_LIBELLE"], e["SFA_LIBELLE"], e["BMO_MAR"],
                   e["BMO_MOD"], e["BMO_IMMAT"], e["BMO_SERIE"], e["UNI_LIBELLE"],
                   e["ATX_LIBELLE"], e["STA_LIBELLE"], e["ETA_LIBELLE"],
                   e["BMO_VALHA"], e["COMPTEUR_VAL"], e["COMPTEUR_DATE"],
                   e["VAL_LIBELLE"]]
                  for e in requete_engins({}, filtre_atx())]
        entete = ["ID BMO", "Famille", "Sous-famille", "Marque", "Modèle",
                  "Immatriculation", "N° série", "Unité de Production (UP)",
                  "Agence", "Statut", "État", "Valeur d'achat (€)",
                  "Compteur (dernier relevé)", "Date du relevé",
                  "Statut de validation"]
    elif quoi == "interventions":
        lignes = [[i["INT_ID"], i["INT_DATE"], i["BMO_MAR"], i["BMO_MOD"],
                   i["BMO_IMMAT"], i["TYP_LIBELLE"], i["INT_LIBELLE"],
                   i["INT_DESCRIPTION"], i["INT_COUT"], i["INT_INTERVENANT"],
                   i["INT_HEURES"], "Oui" if i["INT_AVENIR"] else "Non"]
                  for i in get_db().execute(
                      """SELECT INTERVENTION.*, BMO.BMO_MAR, BMO.BMO_MOD,
                                BMO.BMO_IMMAT, TYPE_INTERVENTION.TYP_LIBELLE
                         FROM INTERVENTION
                         LEFT JOIN BMO ON BMO.ID = INTERVENTION.BMO_ID
                         LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
                         LEFT JOIN TYPE_INTERVENTION
                              ON TYPE_INTERVENTION.TYP_ID = INTERVENTION.TYP_ID
                         WHERE 1=1"""
                      + (" AND UNITE.ATX_ID = ?" if filtre_atx() is not None else ""),
                      [filtre_atx()] if filtre_atx() is not None else []).fetchall()]
        entete = ["N°", "Date", "Marque", "Modèle", "Immatriculation", "Type",
                  "Intitulé", "Description", "Coût (€)", "Intervenant",
                  "Heures compteur", "À venir"]
    elif quoi == "sinistres":
        atx = filtre_atx()
        sql = """SELECT SINISTRE.*, BMO.BMO_MAR, BMO.BMO_MOD, BMO.BMO_IMMAT,
                        UNITE.UNI_LIBELLE, ATX.ATX_LIBELLE,
                        STATUT_SINISTRE.SST_LIBELLE,
                        TYPE_SINISTRE.TYP_LIBELLE AS SIN_TYPE_LIBELLE
                 FROM SINISTRE
                 LEFT JOIN BMO ON BMO.ID = SINISTRE.BMO_ID
                 LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
                 LEFT JOIN ATX ON ATX.ATX_ID = UNITE.ATX_ID
                 LEFT JOIN STATUT_SINISTRE
                      ON STATUT_SINISTRE.SST_ID = SINISTRE.SIN_STATUT
                 LEFT JOIN TYPE_SINISTRE
                      ON TYPE_SINISTRE.TYP_ID = SINISTRE.SIN_TYPE
                 WHERE 1=1"""
        params = []
        if atx is not None:
            sql += " AND ATX.ATX_ID = ?"
            params.append(atx)
        sql += " ORDER BY SINISTRE.SIN_DATE DESC, SINISTRE.SIN_ID DESC"
        lignes = [[f"S-{s['SIN_ID']:06d}", s["SIN_DATE"], s["SIN_ID"],
                   s["SIN_TYPE_LIBELLE"] or "Incendie",
                   s["BMO_MAR"], s["BMO_MOD"], s["BMO_IMMAT"], s["UNI_LIBELLE"],
                   s["ATX_LIBELLE"], s["SIN_COMMUNE"], s["SIN_CP"], s["SIN_FORET"],
                   s["SST_LIBELLE"], s["DTIN"],
                   filtre_qui(s["LDAP_IN"]),
                   "Oui" if tardif(s) else "Non"]
                  for s in get_db().execute(sql, params).fetchall()]
        entete = ["N° sinistre", "Date du sinistre", "ID équipement", "Type",
                  "Marque", "Modèle", "Immatriculation", "Unité de Production (UP)",
                  "Agence (ATX)", "Commune", "Code postal", "Forêt", "Statut",
                  "Date de déclaration", "Déclaré par", "Déclaration tardive"]
    else:
        abort(404)
    return exporter_csv(entete, lignes)


# -------------------------------------------------------------------- utilisateurs
@app.route("/utilisateurs", methods=["GET", "POST"])
def utilisateurs():
    exiger_admin()
    if request.method == "POST":
        ldap = request.form.get("ldap", "").strip()
        if not ldap:
            flash("Identifiant manquant.", "erreur")
        else:
            admin = 1 if request.form.get("admin") else 0
            visibilite = "tout" if request.form.get("visibilite") == "tout" else "atx"
            get_db().execute(
                """INSERT INTO DROITS (USR_LDAP, ADMIN, VISIBILITE) VALUES (?, ?, ?)
                   ON CONFLICT(USR_LDAP) DO UPDATE SET ADMIN = ?, VISIBILITE = ?""",
                (ldap, admin, visibilite, admin, visibilite))
            get_db().commit()
            flash(f"Droits enregistrés pour {ldap}.", "ok")
        return redirect(url_for("utilisateurs"))
    lignes = get_db().execute(
        """SELECT U.USR_LDAP, U.USR_NOM, U.USR_PRENOM, U.USR_NOM_COMPLET,
                  ATX.ATX_LIBELLE, D.ADMIN, D.VISIBILITE
           FROM USER U
           LEFT JOIN ATX ON ATX.ATX_ID = U.ATX_ID
           LEFT JOIN DROITS D ON UPPER(D.USR_LDAP) = UPPER(U.USR_LDAP)
           ORDER BY U.USR_NOM""").fetchall()
    return render_template("utilisateurs.html", lignes=lignes,
                           admin_initiaux=ADMIN_INITIAUX)


# ------------------------------------------------------------ mode déconnecté
# Saisie hors connexion (téléphone, forêt) : une fiche terrain HTML autonome
# et une feuille Excel de relevés de compteurs sont générées depuis BMO ;
# les saisies reviennent sous forme de fichier d'échange (.bmo ou .xlsx) et
# sont rapatriées ici avec contrôle, anti-doublon et traçabilité.

@app.route("/terrain")
def terrain():
    db = get_db()
    mes_demandes = db.execute(
        """SELECT ID, TYPE, DEMANDE_LE, MOTIF, ETAT, DECIDE_LE, COMMENTAIRE
           FROM DEMANDE_EXCEPTION WHERE DEMANDE_PAR = ?
           ORDER BY DEMANDE_LE DESC LIMIT 10""",
        (ldap_courant(),)).fetchall()
    return render_template("terrain.html", mes_demandes=mes_demandes)


def engins_pour_terrain(db, atx, familles=None):
    """Équipements embarqués dans la fiche terrain et la feuille Excel :
    tout le parc visible (règle ATX), hors équipements sortis, avec le
    dernier relevé de compteur connu. `familles` (IDs FAM_ID) limite aux
    familles indiquées — utilisé par la feuille Excel de relevés."""
    sql = ("SELECT BMO.ID, BMO.BMO_MAR, BMO.BMO_MOD, BMO.BMO_IMMAT, "
           "BMO.BMO_SERIE, BMO.BMO_SITE, FAMILLE.FAM_LIBELLE, "
           "SOUS_FAMILLE.SFA_LIBELLE, "
           "STATUT.STA_LIBELLE, UNITE.UNI_LIBELLE, "
           "(" + DERNIER_RELEVE + ") AS DERNIER_HC, "
           "(" + DERNIERE_DATE_RELEVE + ") AS DERNIERE_DATE "
           "FROM BMO "
           "LEFT JOIN FAMILLE ON FAMILLE.FAM_ID = BMO.FAM_ID "
           "LEFT JOIN SOUS_FAMILLE ON SOUS_FAMILLE.SFA_ID = BMO.SFA_ID "
           "LEFT JOIN STATUT ON STATUT.STA_ID = BMO.STA_ID "
           "LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID "
           "WHERE 1=1")
    params = []
    if familles:
        sql += (" AND BMO.FAM_ID IN (" + ", ".join("?" * len(familles)) + ")")
        params.extend(familles)
    if atx is not None:
        sql += " AND UNITE.ATX_ID = ?"
        params.append(atx)
    sql += (""" AND (BMO.STA_ID IS NULL OR BMO.STA_ID NOT IN
                 (SELECT STA_ID FROM STATUT WHERE STA_LIBELLE = ?))
             ORDER BY COALESCE(FAMILLE.FAM_LIBELLE, ''), BMO.BMO_MAR, BMO.BMO_MOD""")
    params.append(STATUT_SORTIE)
    return db.execute(sql, params).fetchall()


@app.route("/terrain/fiche")
def terrain_fiche():
    db = get_db()
    atx = filtre_atx()
    engins = []
    for ligne in engins_pour_terrain(db, atx):
        titre = " ".join(x for x in (ligne["BMO_MAR"], ligne["BMO_MOD"]) if x) \
            or f"Équipement {ligne['ID']}"
        engins.append({
            "id": ligne["ID"], "idbmo": f"{ligne['ID']:06d}", "titre": titre,
            "immat": ligne["BMO_IMMAT"] or "", "serie": ligne["BMO_SERIE"] or "",
            "fam": ligne["FAM_LIBELLE"] or "Famille inconnue",
            "sfa": ligne["SFA_LIBELLE"] or "", "sta": ligne["STA_LIBELLE"] or "—",
            "up": ligne["UNI_LIBELLE"] or "—", "site": ligne["BMO_SITE"] or "—",
            "dernier_compteur": ligne["DERNIER_HC"],
            "derniere_date": (ligne["DERNIERE_DATE"] or "")[:10]})
    agents = []
    vus = set()
    for ligne in db.execute("""SELECT USR_LDAP, USR_NOM, USR_PRENOM, USR_NOM_COMPLET
                               FROM USER ORDER BY USR_NOM"""):
        ldap = (ligne["USR_LDAP"] or "").strip()
        nom = (ligne["USR_NOM_COMPLET"]
               or " ".join(x for x in (ligne["USR_PRENOM"], ligne["USR_NOM"]) if x)
               or ldap)
        if ldap and ldap.lower() not in vus:
            agents.append({"ldap": ldap, "nom": nom})
            vus.add(ldap.lower())
    for ldap in sorted(ADMIN_INITIAUX):
        if ldap.lower() not in vus:
            agents.append({"ldap": ldap, "nom": ldap})
    types = [{"id": t["TYP_ID"], "libelle": t["TYP_LIBELLE"]}
             for t in options("types_intervention")]
    perimetre = "toutes les données" if atx is None else f"agence {atx}"
    html = construire_fiche({
        "version_fiche": VERSION_FICHE, "app_version": APP_VERSION,
        "generee_le": now(), "perimetre": perimetre, "agents": agents,
        "types_intervention": types, "engins": engins})
    # v2.1.1 : nom de fichier FIXE — l'agent remplace l'ancienne fiche par la
    # nouvelle au même endroit sur son téléphone, et l'icône de l'écran
    # d'accueil continue de pointer sur la bonne fiche.
    return Response(html, mimetype="text/html", headers={
        "Content-Disposition": 'attachment; filename="bmo-terrain.html"'})


@app.route("/terrain/excel")
def terrain_excel():
    import openpyxl
    from openpyxl.styles import Font
    db = get_db()
    ws = openpyxl.Workbook().active
    ws.title = "Relevés"
    ws.append(["ID BMO", "Famille", "Sous-famille", "UP", "Site",
               "Immatriculation", "Marque / Modèle", "Statut",
               "Date du dernier relevé", "Dernier compteur (heures)",
               "Nouveau compteur (heures)", "Date du relevé", "Commentaire"])
    for cellule in ws[1]:
        cellule.font = Font(bold=True)
    for ligne in engins_pour_terrain(db, filtre_atx(), FAMILLES_RELEVE):
        ws.append([f"{ligne['ID']:06d}", ligne["FAM_LIBELLE"] or "",
                   ligne["SFA_LIBELLE"] or "", ligne["UNI_LIBELLE"] or "",
                   ligne["BMO_SITE"] or "", ligne["BMO_IMMAT"] or "",
                   ((ligne["BMO_MAR"] or "") + " " + (ligne["BMO_MOD"] or "")).strip(),
                   ligne["STA_LIBELLE"] or "", (ligne["DERNIERE_DATE"] or "")[:10],
                   ligne["DERNIER_HC"], None, None, None])
    marqueur = ws.parent.create_sheet("BMO")
    marqueur["A1"] = "BMO_RELEVE_COMPTEURS"
    marqueur["A2"] = APP_VERSION
    marqueur["A3"] = now()
    marqueur.sheet_state = "hidden"
    flux = io.BytesIO()
    ws.parent.save(flux)
    flux.seek(0)
    return send_file(
        flux, as_attachment=True,
        download_name=f"releve-compteurs-{datetime.now():%Y-%m-%d}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument"
                 ".spreadsheetml.sheet")


def _charger_echange(octets, nom):
    """Lit un fichier d'échange : .bmo (JSON d'une fiche terrain) ou .xlsx
    (feuille de relevés de compteurs complétée). Renvoie (saisies, erreur)."""
    nom = (nom or "").lower()
    try:
        # v2.1.4 : certains téléphones ou applications de mail renomment le
        # fichier d'échange .bmo en .json (son format interne est bien du
        # JSON) : on accepte les deux, le contenu est vérifié de toute façon.
        if nom.endswith((".bmo", ".json")):
            contenu = json.loads(octets.decode("utf-8"))
            if not isinstance(contenu, dict) or not isinstance(
                    contenu.get("saisies"), list):
                return [], ("Ce fichier n'est pas une fiche terrain BMO "
                            "valide.")
            return contenu["saisies"], None
        import openpyxl
        classeur = openpyxl.load_workbook(io.BytesIO(octets), data_only=True)
        if "BMO" not in classeur.sheetnames:
            return [], ("Cette feuille Excel n'a pas été générée par BMO "
                        "(marqueur manquant).")
        feuille = classeur["Relevés"]
        # v2.1.3 : les colonnes sont repérées par leur TITRE (et non plus par
        # leur numéro) : la feuille a gagné les colonnes « UP » et « Site »,
        # et un ancien fichier 11 colonnes reste ainsi importable.
        titres = {}
        for col in range(1, feuille.max_column + 1):
            t = str(feuille.cell(1, col).value or "").strip()
            if t and t not in titres:
                titres[t] = col
        try:
            col_id = titres["ID BMO"]
            col_val = titres["Nouveau compteur (heures)"]
            col_date = titres["Date du relevé"]
            col_com = titres["Commentaire"]
        except KeyError:
            return [], ("Feuille de relevés incomplète : colonnes attendues "
                        "absentes (ID BMO, Nouveau compteur (heures), "
                        "Date du relevé, Commentaire).")
        saisies = []
        for rang in range(2, feuille.max_row + 1):
            id_bmo = str(feuille.cell(rang, col_id).value or "").strip()
            if not id_bmo:
                continue
            valeur = feuille.cell(rang, col_val).value
            if valeur is None or str(valeur).strip() == "":
                continue
            try:
                engin = int(float(id_bmo))
            except (TypeError, ValueError):
                continue
            date = (str(feuille.cell(rang, col_date).value or "").strip()[:10]
                    or datetime.now().strftime("%Y-%m-%d"))
            commentaire = str(feuille.cell(rang, col_com).value or "").strip()
            cle = f"xls|{engin}|{date}|{valeur}|{commentaire}"
            saisies.append({
                "uuid": hashlib.md5(cle.encode("utf-8")).hexdigest(),
                "type": "compteur", "agent": ldap_courant(),
                "data": {"engin": engin, "date": date, "valeur": valeur,
                         "commentaire": commentaire}})
        return saisies, None
    except Exception:
        journaliser(f"Fichier d'échange illisible ({nom})")
        return [], ("Le fichier n'a pas pu être lu. Vérifiez qu'il s'agit "
                    "bien d'un fichier généré par BMO (.bmo ou .xlsx).")


def _engin_visible(db, atx, engin_id):
    sql = ("""SELECT BMO.ID, BMO.BMO_MAR, BMO.BMO_MOD, BMO.BMO_IMMAT,
                     FAMILLE.FAM_LIBELLE
              FROM BMO
              LEFT JOIN UNITE ON UNITE.UNI_ID = BMO.UNI_ID
              LEFT JOIN FAMILLE ON FAMILLE.FAM_ID = BMO.FAM_ID
              WHERE BMO.ID = ?""")
    sql += " AND UNITE.ATX_ID = ?" if atx is not None else ""
    params = [engin_id] + ([atx] if atx is not None else [])
    return db.execute(sql, params).fetchone()


def analyser_saisie(db, atx, saisie, deja):
    """Contrôle une saisie d'échange avant import : équipement visible,
    valeurs plausibles, doublon, conflit. Renvoie une ligne de récapitulatif
    {etat: ok|doublon|conflit, message, ...}."""
    uuid = str(saisie.get("uuid") or "")
    type_saisie = str(saisie.get("type") or "")
    data = saisie.get("data") or {}
    agent = str(saisie.get("agent") or "").strip() or ldap_courant()
    ligne = {"uuid": uuid, "type": type_saisie, "agent": agent,
             "data": data, "etat": "ok", "message": "", "libelle": ""}
    if uuid in deja:
        ligne["etat"] = "doublon"
        ligne["message"] = f"déjà rapatrié le {deja[uuid]}"
        return ligne
    try:
        engin_id = int(data.get("engin"))
    except (TypeError, ValueError):
        ligne["etat"] = "conflit"
        ligne["message"] = "équipement manquant"
        return ligne
    engin = _engin_visible(db, atx, engin_id)
    if engin is None:
        ligne["etat"] = "conflit"
        ligne["message"] = ("équipement inconnu ou hors de votre périmètre "
                            f"(ID {engin_id})")
        return ligne
    titre = " ".join(x for x in (engin["BMO_MAR"], engin["BMO_MOD"]) if x) \
        or f"Équipement {engin_id}"
    ligne["engin"] = f"{engin_id:06d} — {titre}"

    if type_saisie == "compteur":
        valeur, message = nombre_sur(str(data.get("valeur", "")),
                                     "HCO_VALEUR_HC")
        date = str(data.get("date") or datetime.now().strftime("%Y-%m-%d"))[:10]
        if valeur is None:
            ligne["etat"] = "conflit"
            ligne["message"] = message or "valeur de compteur invalide"
        elif not date_valide(date):
            ligne["etat"] = "conflit"
            ligne["message"] = f"date de relevé invalide ({date})"
        else:
            ligne["libelle"] = f"Relevé compteur : {valeur} h le {date}"
            dernier = db.execute(
                """SELECT HCO_DATE_HC, HCO_VALEUR_HC FROM HCO
                   WHERE BMO_ID = ? ORDER BY HCO_DATE_HC DESC, HCO_ID DESC
                   LIMIT 1""", (engin_id,)).fetchone()
            doublon = db.execute(
                """SELECT 1 FROM HCO WHERE BMO_ID = ? AND HCO_DATE_HC = ?
                   AND HCO_VALEUR_HC = ?""",
                (engin_id, date, valeur)).fetchone()
            if doublon:
                ligne["etat"] = "doublon"
                ligne["message"] = "relevé identique déjà en base"
            elif dernier and date < str(dernier["HCO_DATE_HC"])[:10]:
                ligne["etat"] = "conflit"
                ligne["message"] = ("un relevé plus récent existe déjà "
                                    f"({str(dernier['HCO_DATE_HC'])[:10]})")
            elif dernier and valeur < dernier["HCO_VALEUR_HC"]:
                ligne["etat"] = "conflit"
                ligne["message"] = (f"valeur inférieure au dernier relevé "
                                    f"({dernier['HCO_VALEUR_HC']} h)")
            return ligne

    elif type_saisie == "intervention":
        date = str(data.get("date") or "")[:10]
        libelle = str(data.get("libelle") or "").strip()
        cout, message_cout = nombre_sur(str(data.get("cout") or ""),
                                        "INT_COUT")
        heures, message_heures = nombre_sur(str(data.get("heures") or ""),
                                            "INT_HEURES")
        type_id = data.get("type_id")
        type_ok = True
        if type_id not in (None, ""):
            type_ok = db.execute(
                "SELECT 1 FROM TYPE_INTERVENTION WHERE TYP_ID = ?",
                (type_id,)).fetchone() is not None
        if not date or not date_valide(date):
            ligne["etat"] = "conflit"
            ligne["message"] = f"date d'intervention invalide ({date})"
        elif not libelle:
            ligne["etat"] = "conflit"
            ligne["message"] = "libellé d'intervention manquant"
        elif not type_ok:
            ligne["etat"] = "conflit"
            ligne["message"] = "type d'intervention inconnu"
        elif cout is None and str(data.get("cout") or "").strip() != "":
            ligne["etat"] = "conflit"
            ligne["message"] = message_cout
        elif heures is None and str(data.get("heures") or "").strip() != "":
            ligne["etat"] = "conflit"
            ligne["message"] = message_heures
        else:
            ligne["libelle"] = f"Intervention : {libelle} le {date}"
            doublon = db.execute(
                """SELECT 1 FROM INTERVENTION WHERE BMO_ID = ?
                   AND INT_DATE = ? AND INT_LIBELLE = ?""",
                (engin_id, date, libelle)).fetchone()
            if doublon:
                ligne["etat"] = "doublon"
                ligne["message"] = "intervention identique déjà en base"
            return ligne

    elif type_saisie == "sinistre":
        date = str(data.get("SIN_DATE") or "")[:10]
        if not date or not date_valide(date):
            ligne["etat"] = "conflit"
            ligne["message"] = f"date de sinistre invalide ({date})"
        else:
            ligne["libelle"] = ("Sinistre (incendie) : "
                                + (str(data.get("SIN_COMMUNE")) or "commune ?")
                                + " le " + date)
            doublon = db.execute(
                """SELECT 1 FROM SINISTRE WHERE BMO_ID = ? AND SIN_DATE = ?
                   AND COALESCE(SIN_HDEP, '') = ?
                   AND COALESCE(SIN_COMMUNE, '') = ?""",
                (engin_id, date, str(data.get("SIN_HDEP") or ""),
                 str(data.get("SIN_COMMUNE") or ""))).fetchone()
            if doublon:
                ligne["etat"] = "doublon"
                ligne["message"] = "sinistre identique déjà en base"
            return ligne

    else:
        ligne["etat"] = "conflit"
        ligne["message"] = "type de saisie inconnu"
    return ligne


@app.route("/terrain/rapatrier", methods=["POST"])
def terrain_rapatrier():
    fichier = request.files.get("fichier")
    if not fichier or not fichier.filename.lower().endswith(
            (".bmo", ".json", ".xlsx")):
        flash("Merci de choisir un fichier d'échange : .bmo (fiche terrain), "
              ".json (si votre téléphone l'a renommé) ou .xlsx (feuille de "
              "relevés complétée).", "erreur")
        return redirect(url_for("terrain"))
    contenu = fichier.read()
    if not contenu:
        flash("Le fichier est vide.", "erreur")
        return redirect(url_for("terrain"))
    saisies, erreur = _charger_echange(contenu, fichier.filename)
    if erreur:
        flash(erreur, "erreur")
        return redirect(url_for("terrain"))
    if not saisies:
        flash("Ce fichier ne contient aucune saisie.", "erreur")
        return redirect(url_for("terrain"))
    db = get_db()
    deja = {ligne["UUID"]: ligne["RAPATRIE_LE"] for ligne in db.execute(
        "SELECT UUID, RAPATRIE_LE FROM TERRAIN_IMPORT")}
    lignes = [analyser_saisie(db, filtre_atx(), s, deja) for s in saisies]
    return render_template(
        "terrain_rapatrier.html", lignes=lignes,
        ok=sum(1 for l in lignes if l["etat"] == "ok"),
        conflits=sum(1 for l in lignes if l["etat"] == "conflit"),
        doublons=sum(1 for l in lignes if l["etat"] == "doublon"),
        fichier_b64=base64.b64encode(contenu).decode("ascii"),
        fichier_nom=fichier.filename)


def _contact_encadrement(data, prefixe):
    """v2.2.0 : le champ unique « contact » par rôle d'encadrement. Les
    fiches terrain générées avant la 2.2.0 portent encore Nom + Prénom
    séparés : on les concatène pour ne rien perdre au rapatriement."""
    val = str(data.get(prefixe + "_CONTACT") or "").strip()
    if not val:
        nom = str(data.get(prefixe + "_NOM") or "").strip()
        prenom = str(data.get(prefixe + "_PRENOM") or "").strip()
        val = (nom + " " + prenom).strip()
    return val or None


def importer_ligne(db, ligne, note=None):
    """Insère une ligne déjà validée (analyse OK ou import forcé) dans la
    base. `note` est enregistrée dans TERRAIN_IMPORT pour tracer les lignes
    corrigées ou importées en exception. Renvoie (type, id_sinistre|None)."""
    data = ligne["data"]
    agent = ligne["agent"]
    sin_id = None
    if ligne["type"] == "compteur":
        db.execute(
            """INSERT INTO HCO (BMO_ID, HCO_DATE_HC, HCO_VALEUR_HC,
               HCO_COMMENTAIRE, DTIN, LDAP_IN)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (int(data["engin"]), str(data.get("date"))[:10],
             data["valeur"], str(data.get("commentaire") or "") or None,
             now(), agent))
    elif ligne["type"] == "intervention":
        cout, _ = nombre_sur(str(data.get("cout") or ""), "INT_COUT")
        heures, _ = nombre_sur(str(data.get("heures") or ""), "INT_HEURES")
        db.execute(
            """INSERT INTO INTERVENTION (BMO_ID, TYP_ID, INT_DATE,
               INT_LIBELLE, INT_DESCRIPTION, INT_COUT, INT_INTERVENANT,
               INT_HEURES, DTIN, LDAP_IN)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (int(data["engin"]), data.get("type_id") or None,
             str(data["date"])[:10], data["libelle"],
             str(data.get("description") or "") or None, cout,
             str(data.get("intervenant") or "") or None, heures,
             now(), agent))
    elif ligne["type"] == "sinistre":
        v = {champ: (str(data.get(champ, "")).strip() or None)
             for champ in CHAMPS_SINISTRE_TEXTE}
        v.update({champ: 1 if data.get(champ) else 0
                  for champ in CHAMPS_SINISTRE_COCHES})
        # fiches d'avant la 2.2.0 : Nom + Prénom séparés pour l'encadrement
        for prefixe in ("CDTX", "RUP", "DATX"):
            v[prefixe + "_CONTACT"] = _contact_encadrement(data, prefixe)
        v["BMO_ID"] = int(data["engin"])
        v["SIN_DATE"] = str(data["SIN_DATE"])[:10]
        v["SIN_TYPE"] = 1
        v["SIN_STATUT"] = SINISTRE_DECLARE
        v["DTIN"] = now()
        v["LDAP_IN"] = agent
        cols = ", ".join(v)
        curseur = db.execute(
            f"INSERT INTO SINISTRE ({cols}) VALUES ({', '.join('?' * len(v))})",
            list(v.values()))
        sin_id = curseur.lastrowid
    db.execute(
        "INSERT OR IGNORE INTO TERRAIN_IMPORT (UUID, TYPE, RAPATRIE_LE, "
        "RAPATRIE_PAR, NOTE) VALUES (?, ?, ?, ?, ?)",
        (ligne["uuid"], ligne["type"], now(), ldap_courant(), note))
    return ligne["type"], sin_id


def _rendre_apercu(db, saisies, fichier_nom):
    """v2.2.2 : ré-analyse l'ensemble des saisies du fichier d'échange et
    ré-affiche l'écran de vérification. Réutilisé après une correction, un
    import forcé ou une demande d'exception : l'écran reste cohérent et le
    fichier d'échange est resérialisé avec les valeurs à jour (converti en
    .bmo si l'utilisateur était parti d'une feuille Excel)."""
    deja = {ligne["UUID"]: ligne["RAPATRIE_LE"] for ligne in db.execute(
        "SELECT UUID, RAPATRIE_LE FROM TERRAIN_IMPORT")}
    lignes = [analyser_saisie(db, filtre_atx(), s, deja) for s in saisies]
    nom = fichier_nom or "rapatriement.bmo"
    if not nom.lower().endswith((".bmo", ".json")):
        nom = (nom.rsplit(".", 1)[0] + ".bmo") if "." in nom else (nom + ".bmo")
    contenu = json.dumps({"version_fiche": 1, "saisies": saisies},
                         ensure_ascii=False).encode("utf-8")
    return render_template(
        "terrain_rapatrier.html", lignes=lignes,
        ok=sum(1 for l in lignes if l["etat"] == "ok"),
        conflits=sum(1 for l in lignes if l["etat"] == "conflit"),
        doublons=sum(1 for l in lignes if l["etat"] == "doublon"),
        fichier_b64=base64.b64encode(contenu).decode("ascii"),
        fichier_nom=nom)


def appliquer_correction(form, idx, saisie):
    """Applique sur une copie de la saisie les corrections saisies sur
    l'écran de vérification (valeur / date de relevé d'un compteur).
    Renvoie la saisie corrigée."""
    corrigee = {"uuid": saisie.get("uuid"), "type": saisie.get("type"),
                "agent": saisie.get("agent"),
                "data": dict(saisie.get("data") or {})}
    if corrigee["type"] == "compteur":
        valeur = form.get(f"corr_valeur_{idx}", "").strip()
        date = form.get(f"corr_date_{idx}", "").strip()
        if valeur:
            corrigee["data"]["valeur"] = valeur
        if date:
            corrigee["data"]["date"] = date
    return corrigee


@app.route("/terrain/rapatrier/confirmer", methods=["POST"])
def terrain_rapatrier_confirmer():
    b64 = request.form.get("fichier_b64", "")
    if not b64:
        flash("Session de rapatriement expirée : recommencez.", "erreur")
        return redirect(url_for("terrain"))
    try:
        contenu = base64.b64decode(b64)
        # le vrai nom du fichier est indispensable : .bmo (JSON) et .xlsx
        # (classeur Excel) ne se lisent pas de la même façon.
        saisies, erreur = _charger_echange(
            contenu, request.form.get("fichier_nom") or "rapatriement.bmo")
    except Exception:
        saisies, erreur = [], "Fichier d'échange illisible."
    if erreur or not saisies:
        flash(erreur or "Aucune saisie dans ce fichier.", "erreur")
        return redirect(url_for("terrain"))
    db = get_db()
    # v2.2.1 : bouton « Mettre à jour la saisie » — ré-analyse immédiate de
    # la ligne corrigée, SANS rien importer. Le fichier d'échange est
    # resérialisé avec les valeurs corrigées pour que l'import final parte
    # bien des valeurs corrigées (une feuille Excel est convertie en fiche
    # .bmo, seul format ré-éditable ici).
    maj_idx = next((k[4:] for k in request.form
                    if k.startswith("maj_") and k[4:].isdigit()), None)
    if maj_idx is not None and int(maj_idx) < len(saisies):
        saisies[int(maj_idx)] = appliquer_correction(
            request.form, maj_idx, saisies[int(maj_idx)])
        flash("Saisie mise à jour : vérifiez son nouvel état ci-dessous.",
              "ok")
        return _rendre_apercu(db, saisies, request.form.get("fichier_nom"))
    # v2.2.2 : les anciennes cases à cocher « Importer quand même » et
    # « Demander un import forcé » deviennent des BOUTONS à action immédiate.
    # Un clic déclenche l'action tout de suite (import tracé côté admin,
    # demande transmise côté agent) puis ré-affiche l'écran de vérification.
    forcer_idx = next((k[7:] for k in request.form
                       if k.startswith("forcer_") and k[7:].isdigit()), None)
    demander_idx = next((k[9:] for k in request.form
                         if k.startswith("demander_")
                         and k[9:].isdigit()), None)
    admin = utilisateur_courant() is not None and utilisateur_courant()["admin"]
    if forcer_idx is not None and int(forcer_idx) < len(saisies):
        if not admin:
            flash("Import forcé réservé à l'administrateur.", "erreur")
            return _rendre_apercu(db, saisies, request.form.get("fichier_nom"))
        motif = request.form.get(f"motif_forcer_{forcer_idx}", "").strip()
        if not motif:
            flash("Import forcé refusé : le motif est obligatoire.", "erreur")
            return _rendre_apercu(db, saisies, request.form.get("fichier_nom"))
        deja = {ligne["UUID"] for ligne in db.execute(
            "SELECT UUID FROM TERRAIN_IMPORT")}
        ligne = analyser_saisie(db, filtre_atx(), saisies[int(forcer_idx)],
                                deja)
        if ligne["etat"] == "doublon" or ligne.get("engin") is None:
            flash(f"Import forcé impossible ({ligne['message']}).", "erreur")
            return _rendre_apercu(db, saisies, request.form.get("fichier_nom"))
        type_importe, sin_id = importer_ligne(
            db, ligne, note=f"import forcé par {ldap_courant()} — {motif}")
        db.commit()
        message = f"Ligne importée immédiatement (import forcé tracé : {motif})."
        if sin_id is not None:
            message += f" Sinistre créé : SIN-{sin_id:06d}."
        flash(message, "ok")
        return _rendre_apercu(db, saisies, request.form.get("fichier_nom"))
    if demander_idx is not None and int(demander_idx) < len(saisies):
        motif = request.form.get(f"motif_demander_{demander_idx}", "").strip()
        if not motif:
            flash("Demande non transmise : le motif est obligatoire.",
                  "erreur")
            return _rendre_apercu(db, saisies, request.form.get("fichier_nom"))
        saisie = saisies[int(demander_idx)]
        deja_demande = db.execute(
            """SELECT 1 FROM DEMANDE_EXCEPTION
               WHERE UUID = ? AND ETAT = 'en attente'""",
            (str(saisie.get("uuid") or ""),)).fetchone()
        if deja_demande:
            flash("Une demande est déjà en attente pour cette saisie : "
                  "rien n'a été renvoyé.", "erreur")
        else:
            db.execute(
                """INSERT INTO DEMANDE_EXCEPTION (UUID, TYPE, CONTENU,
                   FICHIER_NOM, DEMANDE_PAR, DEMANDE_LE, MOTIF)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (str(saisie.get("uuid") or ""), str(saisie.get("type") or ""),
                 json.dumps(saisie, ensure_ascii=False),
                 request.form.get("fichier_nom") or "",
                 ldap_courant(), now(), motif))
            db.commit()
            flash("Demande transmise à l'administrateur (motif enregistré) : "
                  "il acceptera ou refusera l'import depuis l'onglet "
                  "Administration.", "ok")
        return _rendre_apercu(db, saisies, request.form.get("fichier_nom"))
    # Import « normal » : uniquement les lignes cochées dont l'analyse est OK
    # (les anomalies passent désormais par les boutons ci-dessus).
    deja = {ligne["UUID"] for ligne in db.execute(
        "SELECT UUID FROM TERRAIN_IMPORT")}
    importes = {"compteur": 0, "intervention": 0, "sinistre": 0}
    sinistres_importes = []
    for idx, saisie in enumerate(saisies):
        if str(idx) not in request.form.getlist("choisir"):
            continue
        ligne = analyser_saisie(db, filtre_atx(), saisie, deja)
        if ligne["etat"] != "ok":
            continue
        type_importe, sin_id = importer_ligne(db, ligne)
        if sin_id is not None:
            sinistres_importes.append(sin_id)
        deja.add(ligne["uuid"])
        importes[type_importe] = importes.get(type_importe, 0) + 1
    db.commit()
    message = (f"Rapatriement terminé : {importes['compteur']} relevé(s) de "
               f"compteur, {importes['intervention']} intervention(s), "
               f"{importes['sinistre']} sinistre(s) importé(s).")
    if sinistres_importes:
        numeros = ", ".join(f"SIN-{n:06d}" for n in sinistres_importes)
        message += f" Sinistre(s) créé(s) : {numeros}."
    flash(message, "ok")
    return redirect(url_for("terrain"))


@app.route("/demandes-exception")
def demandes_exception():
    u = utilisateur_courant()
    if u is None or not u["admin"]:
        abort(403)
    db = get_db()
    lignes = []
    for d in db.execute(
            """SELECT * FROM DEMANDE_EXCEPTION
               ORDER BY CASE ETAT WHEN 'en attente' THEN 0 ELSE 1 END,
                        DEMANDE_LE DESC""").fetchall():
        ligne = dict(d)
        try:
            saisie = json.loads(d["CONTENU"] or "{}")
        except ValueError:
            saisie = {}
        analyse = analyser_saisie(db, filtre_atx(), saisie, {})
        ligne.update({"analyse": analyse, "saisie": saisie})
        lignes.append(ligne)
    return render_template("terrain_demandes.html", lignes=lignes)


@app.route("/demandes-exception/<int:demande_id>/decider", methods=["POST"])
def demandes_exception_decider(demande_id):
    u = utilisateur_courant()
    if u is None or not u["admin"]:
        abort(403)
    if not jeton_valide():
        return refuser_double_envoi(url_for("demandes_exception"))
    db = get_db()
    demande = db.execute(
        "SELECT * FROM DEMANDE_EXCEPTION WHERE ID = ?",
        (demande_id,)).fetchone()
    if demande is None or demande["ETAT"] != "en attente":
        flash("Cette demande n'existe plus ou a déjà été traitée.", "erreur")
        return redirect(url_for("demandes_exception"))
    decision = request.form.get("decision", "")
    commentaire = request.form.get("commentaire", "").strip()
    deja = {ligne["UUID"] for ligne in db.execute(
        "SELECT UUID FROM TERRAIN_IMPORT")}
    if decision == "accepter":
        try:
            saisie = json.loads(demande["CONTENU"] or "{}")
        except ValueError:
            saisie = {}
        ligne = analyser_saisie(db, filtre_atx(), saisie, deja)
        if ligne.get("engin") is None:
            flash("Import impossible : l'équipement de cette saisie est "
                  "inconnu ou hors périmètre. La demande reste en attente.",
                  "erreur")
            return redirect(url_for("demandes_exception"))
        # acceptation = import forcé tracé, même si l'analyse reste en anomalie
        if ligne["etat"] == "doublon":
            deja.add(ligne["uuid"])
            db.execute(
                """UPDATE DEMANDE_EXCEPTION SET ETAT = 'acceptée',
                   DECIDE_PAR = ?, DECIDE_LE = ?, COMMENTAIRE = ?
                   WHERE ID = ?""",
                (ldap_courant(), now(),
                 commentaire or "déjà rapatriée entre-temps", demande_id))
            db.commit()
            flash("Demande acceptée : cette saisie avait déjà été "
                  "rapatriée entre-temps.", "ok")
            return redirect(url_for("demandes_exception"))
        valeur_corr = request.form.get("valeur_corrigee", "").strip()
        if valeur_corr and ligne["type"] == "compteur":
            saisie["data"]["valeur"] = valeur_corr
            ligne = analyser_saisie(db, filtre_atx(), saisie, deja)
        type_importe, sin_id = importer_ligne(
            db, ligne,
            note=(f"import forcé sur demande de {demande['DEMANDE_PAR']} "
                  f"— motif : {demande['MOTIF']}"))
        message = ("Import réalisé : " + str(ligne.get("libelle") or type_importe)
                   + ".")
        if sin_id is not None:
            message += f" Sinistre créé : SIN-{sin_id:06d}."
        db.execute(
            """UPDATE DEMANDE_EXCEPTION SET ETAT = 'acceptée',
               DECIDE_PAR = ?, DECIDE_LE = ?, COMMENTAIRE = ? WHERE ID = ?""",
            (ldap_courant(), now(), commentaire or None, demande_id))
        db.commit()
        flash(message + f" Décision tracée au nom de {ldap_courant()}.", "ok")
    elif decision == "refuser":
        db.execute(
            """UPDATE DEMANDE_EXCEPTION SET ETAT = 'refusée',
               DECIDE_PAR = ?, DECIDE_LE = ?, COMMENTAIRE = ? WHERE ID = ?""",
            (ldap_courant(), now(), commentaire or None, demande_id))
        db.commit()
        flash("Demande refusée : le demandeur verra votre commentaire.",
              "ok")
    else:
        flash("Décision inconnue.", "erreur")
    return redirect(url_for("demandes_exception"))


# ------------------------------------------------------------------------ import
@app.route("/import", methods=["GET", "POST"])
def importer():
    exiger_admin()
    if request.method == "POST":
        fichier = request.files.get("fichier")
        if not fichier or not fichier.filename.lower().endswith((".xlsx", ".xlsm")):
            flash("Merci de choisir un fichier Excel (.xlsx).", "erreur")
            return redirect(url_for("importer"))
        temp = Path(tempfile.gettempdir()) / f"import_bmo_{os.getpid()}.xlsx"
        fichier.save(temp)
        try:
            stats, _ = importer_excel(temp)
        except Exception as e:
            # S10 : le détail technique est consigné dans journal.txt, jamais
            # affiché à l'utilisateur.
            journaliser(f"Échec de l'import Excel ({fichier.filename}) : {e!r}")
            flash("Échec de l'import : le fichier n'a pas pu être lu. Vérifiez "
                  "qu'il s'agit bien du fichier « Données BMO.xlsx » (version "
                  "Excel récente) et réessayez.", "erreur")
            return redirect(url_for("importer"))
        finally:
            temp.unlink(missing_ok=True)
        resume = " · ".join(f"{t} : {n}" for t, n in sorted(stats.items()))
        flash(f"Import réussi — {resume}", "ok")
        return redirect(url_for("accueil"))
    return render_template("import.html")


def ouvrir_navigateur_quand_pret():
    for _ in range(180):
        try:
            urllib.request.urlopen("http://127.0.0.1:5000/", timeout=1).read(1)
            webbrowser.open("http://127.0.0.1:5000/")
            return
        except Exception:
            time.sleep(1)


if __name__ == "__main__":
    init_db()
    sauvegarde_quotidienne()
    # R8 : ouvrir un onglet seulement si la page de lancement n'a pas pu.
    if not PAGE_DEMARRAGE_OUVERTE:
        threading.Thread(target=ouvrir_navigateur_quand_pret, daemon=True).start()
    conn = ouvrir_connexion()
    nb_engins = conn.execute("SELECT COUNT(*) FROM BMO").fetchone()[0]
    conn.close()
    print("")
    print(f"  Base de données : {DB_PATH}")
    if nb_engins == 0:
        print("")
        print("  /!\\ ATTENTION : la base est VIDE (aucun engin).")
        print("  C'est normal si le dossier vient d'être recopié depuis un ZIP :")
        print("  le fichier bmo2.db n'est jamais inclus dans le ZIP.")
        print("  -> Allez dans la page 'Import Excel' de l'application et")
        print("     importez le fichier 'Données BMO.xlsx' pour recréer la base.")
    else:
        print(f"  {nb_engins} engins dans le parc.")
    print("")
    print("  BMO 2.0 est lancé !")
    print("  Ouvrez votre navigateur à l'adresse : http://127.0.0.1:5000")
    print("  (elle s'ouvre normalement toute seule)")
    print("  La base de données est celle du dossier partagé ;")
    print("  les modifications sont visibles par tous les utilisateurs.")
    print("  Laissez cette fenêtre ouverte pendant l'utilisation ;")
    print("  fermez-la pour arrêter l'application.")
    print("")
    arreter_instance_precedente()
    app.run(host="127.0.0.1", port=5000, threaded=True, debug=False)
