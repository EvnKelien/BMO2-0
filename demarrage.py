"""BMO 2.0 — page de lancement affichée des le double-clic.

Le serveur web local ne demarre qu'apres la preparation de la base
(migrations, sauvegarde quotidienne, arrêt d'une ancienne instance), ce qui
peut prendre plusieurs dizaines de secondes sur un partage reseau. Cette
page, ouverte immediatement par le lanceur, evite tout silence à l'ecran :
elle s'ouvre tout de suite, affiche une attente claire, et bascule toute
seule sur l'application des que celle-ci repond. Aucune dependance externe.
"""
import os
from datetime import datetime
from pathlib import Path

URL_APPLICATION = "http://127.0.0.1:5000/"

PAGE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BMO 2.0 — lancement…</title>
<style>
  body { margin: 0; min-height: 100vh; display: flex; align-items: center;
         justify-content: center; background: #f2f5f0; color: #233b2a;
         font-family: "Segoe UI", system-ui, sans-serif; }
  .carte { background: #fff; border-radius: 14px; padding: 44px 52px;
           box-shadow: 0 4px 18px rgba(0,0,0,.12); text-align: center;
           max-width: 460px; }
  .logo { display: inline-flex; align-items: center; gap: 10px;
          background: #1F4D2E; color: #fff; font-size: 22px; font-weight: 700;
          padding: 10px 22px; border-radius: 10px; }
  h1 { font-size: 19px; margin: 26px 0 8px; }
  p { font-size: 14.5px; line-height: 1.5; color: #4c5f53; margin: 6px 0; }
  .roue { width: 34px; height: 34px; margin: 22px auto 0;
          border: 4px solid #d8e5db; border-top-color: #1F4D2E;
          border-radius: 50%; animation: tourne 0.9s linear infinite; }
  @keyframes tourne { to { transform: rotate(360deg); } }
  .detail { font-size: 12.5px; color: #7c8a80; margin-top: 18px; }
</style>
</head>
<body>
<div class="carte">
  <div class="logo">BMO&nbsp;2.0</div>
  <h1>Lancement de l'application…</h1>
  <p>Préparation de la base de données en cours.</p>
  <p>Quelques instants, jusqu'à une minute sur le réseau.</p>
  <div class="roue"></div>
  <p class="detail" id="detail">Vous serez redirigé automatiquement.</p>
  <script>
  var essais = 0;
  var t = setInterval(function () {
    essais++;
    if (essais > 300) {
      clearInterval(t);
      document.getElementById("detail").textContent =
        "L'application ne répond pas. Fermez cette page, relancez BMO 2.0, " +
        "et si le problème persiste utilisez Lancer_BMO_2.0.bat pour voir le message d'erreur.";
      return;
    }
    fetch("http://127.0.0.1:5000/", {mode: "no-cors"})
      .then(function () { location.replace("http://127.0.0.1:5000/"); })
      .catch(function () { });
  }, 1000);
  </script>
</div>
</body>
</html>
"""


def chemin_page_demarrage():
    dossier = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "BMO 2.0"
    try:
        dossier.mkdir(parents=True, exist_ok=True)
    except OSError:
        dossier = Path(__file__).parent
    return dossier / "demarrage.html"


def ecrire_page_demarrage():
    """Ecrit la page de demarrage et renvoie son chemin (ou None en cas
    d'echec disque : le lancement ne doit jamais en etre bloque)."""
    try:
        fichier = chemin_page_demarrage()
        fichier.write_text(PAGE, encoding="utf-8")
        return fichier
    except OSError:
        return None
