# -*- coding: utf-8 -*-
"""BMO 2.0 — fiche terrain hors-ligne (v2.1.0).

Génère un fichier HTML autonome, sans serveur ni réseau : l'agent le
transfère sur son téléphone (mail, messagerie), le remplit sur le terrain
(compteurs, interventions, sinistres) et produit un petit fichier d'échange
« .bmo » qu'on rapatrie ensuite dans BMO (page Mode déconnecté).

Les données du parc sont embarquées (ID BMO, marque, immatriculation,
catégorie, dernier relevé...) : c'est une photo datée ; la base centrale
re-contrôle tout au rapatriement.
"""
import json

VERSION_FICHE = 1

PROTOCOLE = """<details>
<summary>Protocole à suivre en cas d'incendie sur engin en forêt (7 étapes)</summary>
<ol>
<li>Après que l'incendie est maîtrisé et qu'il n'y a plus de risque de reprise
de feu, intervenir avec une bâche plastique pour protéger l'épave des
intempéries, afin de tenir compte des délais entre la réception de la
déclaration du sinistre par le terrain et la visite de l'expert, et d'éviter
toute dégradation pouvant entraîner la perte d'indices.</li>
<li>Prendre les mesures sur le terrain pouvant interdire l'approche du
sinistre afin d'éviter toute visite inopportune pouvant faire obstacle à
l'expertise en endommageant des indices (mise en place de rubalise sur le
périmètre de l'incendie avec panneau interdisant l'accès).</li>
<li>Tout déplacement du matériel endommagé est interdit, sauf demande écrite
(courrier ou mail) de l'assureur ou de l'expert désigné par l'assureur.
Exception faites de la puissance publique (police, gendarmerie).</li>
<li>Si le matériel appartient à l'ONF (non assuré incendie) : transmettre les
informations aux services ONF à l'aide du rapport d'incendie type. Si le
matériel est en location (assuré ou non par le loueur, selon le contrat) :
prévenir immédiatement ce dernier et convenir avec lui de la suite à donner
(déplacement interdit sauf demande écrite du loueur, exception faite de la
puissance publique : maire, gendarmerie, police).</li>
<li>Matériel ONF : dans les 2 mois qui suivent l'incendie, rapatrier ou faire
rapatrier le matériel concerné sur un site ONF aux frais de l'Établissement
(facture externe et saisir les dépenses dans le chantier Teck / OI concerné).
Nettoyer la place de l'incendie de toutes traces éventuelles de pollution,
déchets et résidus ; récupérer les matériels récupérables et faire traiter
l'épave par un site de retraitement agréé. Aucun matériel ONF ne doit rester
en place au-delà d'un mois sur site (image dégradante pour l'Établissement).</li>
<li>Matériel en location : dans le mois qui suit l'incendie, faire rapatrier
le matériel sur un site convenu avec le loueur. Nettoyer la place de
l'incendie de toutes traces éventuelles de pollution, déchets et résidus.
Aucun matériel ne doit rester en place au-delà de 2 mois sur site.</li>
<li>À l'aide de la fiche (rapport d'incendie type), saisir les informations
des circonstances de l'incendie — c'est l'onglet Sinistre ci-dessous. Le
document est à remplir dans les 24 h de l'incendie.</li>
</ol>
</details>"""

# Champs du sinistre, identiques au formulaire de l'application.
SINISTRE_TEXTE = [
    ("SIN_HDEP", "Heure de départ de l'incendie", "time"),
    ("SIN_HMAI", "Heure incendie maîtrisé", "time"),
    ("SIN_COMMUNE", "Commune", "text"),
    ("SIN_CP", "Localisation (CP)", "text"),
    ("SIN_FORET", "Forêt de...", "text"),
    ("SIN_GPS", "Coordonnées GPS", "text"),
    ("SIN_ATTELE", "Matériel attelé", "text"),
    ("SIN_PROPRIETE", "Propriété du matériel", "select:ONF|Location"),
    ("SIN_BRIGADE", "Brigade de gendarmerie", "text"),
    ("SIN_ENTRETIENS", "Derniers entretiens réalisés sur l'engin (où, quoi, comment...)", "textarea"),
    ("SIN_TRAVAUX", "Travaux réalisés (code chantier, nature des travaux...)", "textarea"),
    ("SIN_CIRCONSTANCES", "Circonstances du départ de feu", "textarea"),
    ("SIN_CONDUITE", "Conduite tenue (actions détaillées réalisées par le/les personnels présents)", "textarea"),
    ("SIN_DEGATS", "Dégâts apparents", "textarea"),
    ("SIN_TOPO", "Topographie du terrain et type de végétation (description exacte des lieux et de l'environnement)", "textarea"),
    ("CH_NOM", "Chauffeur — Nom", "text"),
    ("CH_PRENOM", "Chauffeur — Prénom", "text"),
    ("CH_FONCTION", "Chauffeur — Fonction", "text"),
    ("CH_TEL", "Chauffeur — Tél", "text"),
    ("CH_BLESSURES", "Description succincte des blessures", "textarea"),
    ("CH_PERMIS", "Permis", "text"),
    ("CH_CACES", "CACES", "text"),
    ("CH_AUTORISATION", "Autorisation de conduite ONF", "select:Oui|Non"),
    ("CDTX_CONTACT", "Conducteur de travaux (CTX) — Nom et prénom (ex. : Jean DUPONT)", "text"),
    ("CDTX_TEL", "Conducteur de travaux (CTX) — Téléphone", "text"),
    ("CDTX_MEL", "Conducteur de travaux (CTX) — Mail", "text"),
    ("RUP_CONTACT", "Responsable UP — Nom et prénom (ex. : Jean DUPONT)", "text"),
    ("RUP_TEL", "Responsable UP — Téléphone", "text"),
    ("RUP_MEL", "Responsable UP — Mail", "text"),
    ("DATX_CONTACT", "DATX — Nom et prénom (ex. : Jean DUPONT)", "text"),
    ("DATX_TEL", "DATX — Téléphone", "text"),
    ("DATX_MEL", "DATX — Mail", "text"),
]
SINISTRE_COCHES = [
    ("INT_ONF", "Personnels ONF"),
    ("INT_POMPIERS", "Pompiers"),
    ("INT_GENDARMERIE", "Gendarmerie"),
    ("CH_BLESSE", "Blessé"),
    ("CH_HOSPITALISE", "Hospitalisé"),
    ("CH_CHOQUE", "Choqué"),
    ("CH_AUTRE", "Autre"),
]


def _sinistre_formulaire():
    lignes = []
    lignes.append('<div class="ligne"><label class="obligatoire">Date du sinistre'
                  '<input type="date" name="SIN_DATE" required></label></div>')
    lignes.append('<div class="ligne">')
    for nom, libelle, type_champ in SINISTRE_TEXTE:
        # v2.2.0 : la brigade de gendarmerie est cachée dans la section
        # intervenants (affichée seulement si Gendarmerie cochée) et les
        # champs d'encadrement sont regroupés en 3 blocs en fin d'onglet.
        if nom == "SIN_BRIGADE" or nom.split("_")[0] in ("CDTX", "RUP", "DATX"):
            continue
        if type_champ.startswith("select:"):
            options = "".join(f'<option value="{o}">{o}</option>'
                              for o in type_champ[7:].split("|"))
            lignes.append(f'<label>{libelle}<select name="{nom}">'
                          f'<option value=""></option>{options}</select></label>')
        elif type_champ == "time":
            lignes.append(f'<label>{libelle}<input type="time" name="{nom}"></label>')
        elif type_champ == "textarea":
            lignes.append(f'<label class="pleine">{libelle}'
                          f'<textarea name="{nom}" rows="3"></textarea></label>')
        else:
            lignes.append(f'<label>{libelle}<input type="text" name="{nom}"></label>')
    lignes.append('</div>')
    lignes.append('<h3>Intervenants</h3><div class="ligne">')
    for nom, libelle in SINISTRE_COCHES[:3]:
        lignes.append(f'<label class="coche pleine"><input type="checkbox" '
                      f'name="{nom}" value="1"> {libelle}</label>')
        # v2.2.0 : la brigade de gendarmerie, juste sous la case Gendarmerie,
        # cachée tant que la case n'est pas cochée (JS plus bas).
        if nom == "INT_GENDARMERIE":
            lignes.append('<label class="pleine" id="champ-brigade" hidden>'
                          'Brigade de gendarmerie'
                          '<input type="text" name="SIN_BRIGADE"></label>')
    lignes.append('</div><h3>Personnels concernés</h3><div class="ligne">')
    for nom, libelle in SINISTRE_COCHES[3:]:
        lignes.append(f'<label class="coche pleine"><input type="checkbox" '
                      f'name="{nom}" value="1"> {libelle}</label>')
    lignes.append('</div>')
    # v2.2.0 : encadrement simplifié — 3 blocs distincts, un champ unique
    # « Nom et prénom » + téléphone + mail, pour éviter tout chevauchement.
    for prefixe, role in (("CDTX", "Conducteur de travaux (CTX)"),
                          ("RUP", "Responsable UP"),
                          ("DATX", "DATX")):
        contact = next(c for c in SINISTRE_TEXTE if c[0] == prefixe + "_CONTACT")
        tel = next(c for c in SINISTRE_TEXTE if c[0] == prefixe + "_TEL")
        mel = next(c for c in SINISTRE_TEXTE if c[0] == prefixe + "_MEL")
        lignes.append(f'<h3>{role}</h3><div class="ligne">')
        lignes.append(f'<label class="pleine">{contact[1]}'
                      f'<input type="text" name="{contact[0]}"></label>')
        lignes.append(f'<label>{tel[1]}<input type="text" name="{tel[0]}"></label>')
        lignes.append(f'<label>{mel[1]}<input type="text" name="{mel[0]}"></label>')
        lignes.append('</div>')
    return "\n".join(lignes)


GABARIT = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#2e7d32">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="BMO Terrain">
<link rel="manifest" href='data:application/manifest+json,{"name":"BMO Terrain","short_name":"BMO","display":"standalone","start_url":".","background_color":"%23f2f4f2","theme_color":"%232e7d32"}'>
<title>Fiche terrain BMO 2.0 — __DATE__</title>
<style>
:root { --vert:#2e7d32; --rouge:#b3362a; --gris:#6b6f6b; }
* { box-sizing:border-box; }
body { font-family:'Segoe UI', Arial, sans-serif; margin:0; background:#f2f4f2; color:#222; }
header { background:var(--vert); color:#fff; padding:14px 16px; }
header h1 { margin:0; font-size:19px; }
header p { margin:4px 0 0; font-size:13px; opacity:.9; }
main { padding:12px; max-width:760px; margin:0 auto; }
.onglets { display:flex; flex-wrap:wrap; gap:6px; margin:12px 0; }
.onglets button { flex:1; min-width:110px; padding:12px 8px; font-size:14px; font-weight:600;
  border:1.5px solid var(--vert); background:#fff; color:var(--vert); border-radius:10px; cursor:pointer; }
.onglets button.actif { background:var(--vert); color:#fff; }
.onglet { display:none; background:#fff; border:1px solid #dfe3df; border-radius:12px; padding:14px; }
.onglet.visible { display:block; }
label { display:block; margin:10px 0 4px; font-size:14px; font-weight:600; }
label.coche, label.pleine { width:100%; }
input, select, textarea { width:100%; padding:10px; font-size:16px; border:1px solid #cfd6cf;
  border-radius:8px; background:#fff; }
textarea { font-family:inherit; }
button.action { width:100%; margin-top:14px; padding:14px; font-size:16px; font-weight:700;
  background:var(--vert); color:#fff; border:none; border-radius:10px; cursor:pointer; }
button.action.rouge { background:var(--rouge); }
button.mini { padding:6px 10px; font-size:13px; }
.info-engin { background:#f4f8f4; border:1px solid #cfe0cf; border-radius:8px; padding:8px 12px;
  font-size:13.5px; margin-top:8px; line-height:1.5; }
.saisie { border:1px solid #dfe3df; border-radius:10px; padding:10px 12px; margin:8px 0;
  font-size:13.5px; display:flex; justify-content:space-between; gap:8px; align-items:center; }
.saisie .details { flex:1; }
.saisie .type { font-weight:700; }
.badge { display:inline-block; padding:2px 9px; border-radius:999px; font-size:12px; font-weight:600; }
.b-cpt { background:#e6f0f7; color:#1c5d8f; } .b-int { background:#fdf2e0; color:#9a6b00; }
.b-sin { background:#fbe9e7; color:var(--rouge); }
.avert { color:var(--rouge); font-size:12.5px; }
.fiche-info { background:#fff8e1; border:1px solid #f0d48a; padding:10px 14px; border-radius:10px;
  font-size:13.5px; margin-bottom:10px; line-height:1.5; }
details { margin:10px 0; font-size:13.5px; } details ol { padding-left:20px; }
details li { margin-bottom:8px; line-height:1.45; }
.mess { padding:10px 14px; border-radius:8px; margin:10px 0; font-size:14px; display:none; }
.mess.ok { background:#e8f5e9; color:var(--vert); display:block; }
.mess.err { background:#fbe9e7; color:var(--rouge); display:block; }
.tableau-bord { margin:10px 0; }
.ligne-bord { background:#fff; border:1px solid #dfe3df; border-radius:10px; padding:8px 12px;
  font-size:13.5px; margin-bottom:6px; line-height:1.45; }
.ligne-bord.alerte { background:#fff3e0; border-color:#f0c890; color:#8a5a00; }
.ligne-bord.attente { background:#e8f5e9; border-color:#bfe0c2; }
.resultats { border:1px solid #cfd6cf; border-radius:8px; overflow:hidden; margin-top:4px; }
.resultats button { display:block; width:100%; text-align:left; padding:10px 12px; font-size:14px;
  background:#fff; border:none; border-bottom:1px solid #e6eae6; cursor:pointer; }
.resultats button:last-child { border-bottom:none; }
.resultats button:active { background:#eef5ee; }
.info-engin.choisi { background:#e8f5e9; border-color:#9ccc9f; cursor:pointer; font-size:14px; }
input:disabled, select:disabled, textarea:disabled { background:#eef0ee; color:#888; }
</style>
</head>
<body>
<header>
  <h1>📴 Fiche terrain — BMO 2.0</h1>
  <p>Fiche générée le __DATE__ — périmètre : __PERIMETRE__</p>
</header>
<main>
<div id="tableau-bord" class="tableau-bord"></div>

<div class="onglet visible" id="onglet-agent">
  <p><strong>Avant de saisir :</strong> indiquez qui remplit la fiche (votre
  nom apparaîtra dans BMO sur chaque saisie rapatriée).</p>
  <label>Je saisis en tant que
    <select id="agent"></select></label>
  <p class="avert">Installez la fiche sur l'écran d'accueil : ouvrez l'appli
  « Fichiers » du téléphone, appuyez longuement sur le fichier
  <strong>bmo-terrain.html</strong>, puis choisissez « Ajouter à l'écran d'accueil »
  ou « Raccourci » (l'option du navigateur ne fonctionne pas pour un
  fichier local). Les saisies restent enregistrées dans le téléphone,
  même hors réseau, même si vous fermez la page. Quand vous
  recevez une nouvelle fiche, exportez d'abord votre fichier d'échange,
  puis remplacez l'ancienne fiche par la nouvelle <strong>au même
  endroit</strong> (même nom de fichier) : votre icône continuera de
  fonctionner.</p>
</div>

<div class="onglets">
  <button data-onglet="compteur" class="actif">⏱ Compteur</button>
  <button data-onglet="intervention">🔧 Intervention</button>
  <button data-onglet="sinistre">🔥 Sinistre</button>
  <button data-onglet="saisies">📋 Saisies (<span id="nb-attente-2">0</span>)</button>
</div>

<div class="onglet visible" id="onglet-compteur">
  <label class="obligatoire">Équipement — tapez ID, immatriculation ou marque
    <input id="cpt-engin" placeholder="ex. 000042, AB-123-CD, Valtra..." autocomplete="off">
  </label>
  <div class="resultats" id="cpt-resultats" hidden></div>
  <div class="info-engin choisi" id="cpt-info" hidden
       title="Cliquer pour changer d'équipement"></div>
  <div id="cpt-champs">
    <label class="obligatoire">Date du relevé <input type="date" id="cpt-date"></label>
    <label class="obligatoire">Nouveau compteur (heures) <input type="number" id="cpt-valeur" step="0.1" min="0" inputmode="decimal"></label>
    <label>Commentaire <input type="text" id="cpt-commentaire"></label>
    <button class="action" id="cpt-ajouter">Enregistrer le relevé</button>
  </div>
</div>

<div class="onglet" id="onglet-intervention">
  <label class="obligatoire">Équipement — tapez ID, immatriculation ou marque
    <input id="int-engin" placeholder="ex. 000042, AB-123-CD, Valtra..." autocomplete="off">
  </label>
  <div class="resultats" id="int-resultats" hidden></div>
  <div class="info-engin choisi" id="int-info" hidden
       title="Cliquer pour changer d'équipement"></div>
  <div id="int-champs">
    <label class="obligatoire">Date <input type="date" id="int-date"></label>
    <label class="obligatoire">Type d'intervention <select id="int-type"></select></label>
    <label class="obligatoire">Libellé <input type="text" id="int-libelle"></label>
    <label>Description <textarea id="int-description" rows="3"></textarea></label>
    <label>Coût (€) <input type="number" id="int-cout" step="0.01" min="0" inputmode="decimal"></label>
    <label>Intervenant <input type="text" id="int-intervenant"></label>
    <label>Nombre d'heures <input type="number" id="int-heures" step="0.1" min="0" inputmode="decimal"></label>
    <button class="action" id="int-ajouter">Enregistrer l'intervention</button>
  </div>
</div>

<div class="onglet" id="onglet-sinistre">
  __PROTOCOLE__
  <label class="obligatoire">Équipement — tapez ID, immatriculation ou marque
    <input id="sin-engin" placeholder="ex. 000042, AB-123-CD, Valtra..." autocomplete="off">
  </label>
  <div class="resultats" id="sin-resultats" hidden></div>
  <div class="info-engin choisi" id="sin-info" hidden
       title="Cliquer pour changer d'équipement"></div>
  <div id="sin-champs">
__SINISTRE_FORMULAIRE__
  <button class="action rouge" id="sin-ajouter">Enregistrer le sinistre (type incendie)</button>
  </div>
</div>

<div class="onglet" id="onglet-saisies">
  <div id="liste-saisies"></div>
  <button class="action" id="generer-fichier">📤 Générer le fichier d'échange (.bmo)</button>
  <button class="action" id="vider-fiche" style="background:#fff;color:var(--rouge);border:1.5px solid var(--rouge)">Vider la fiche (après l'avoir envoyée)</button>
</div>

<div class="mess" id="message"></div>
</main>

<script>
var DONNEES = __DONNEES__;

var $ = function (id) { return document.getElementById(id); };
var nbAttente = function () { return lire().length; };

function afficher(texte, classe) {
  var m = $("message");
  m.className = "mess " + (classe || "ok");
  m.textContent = texte;
  window.scrollTo(0, 0);
}

function lire() {
  try { return JSON.parse(localStorage.getItem("bmoTerrainSaisies") || "[]"); }
  catch (e) { return []; }
}
function ecrire(liste) { localStorage.setItem("bmoTerrainSaisies", JSON.stringify(liste)); }

function enginParIdbmo(idbmo) {
  for (var i = 0; i < DONNEES.engins.length; i++) {
    if (DONNEES.engins[i].idbmo === idbmo) return DONNEES.engins[i];
  }
  return null;
}
function enginParId(id) {
  for (var i = 0; i < DONNEES.engins.length; i++) {
    if (String(DONNEES.engins[i].id) === String(id)) return DONNEES.engins[i];
  }
  return null;
}

function remplirListes() {
  var sel = $("agent"), o = "";
  DONNEES.agents.forEach(function (a) {
    o += '<option value="' + a.ldap + '">' + a.nom + "</option>";
  });
  sel.innerHTML = o;
  var t = $("int-type"), ti = "";
  DONNEES.types_intervention.forEach(function (ty) {
    ti += '<option value="' + ty.id + '">' + ty.libelle + "</option>";
  });
  t.innerHTML = ti;
  var aujourdhui = new Date().toISOString().slice(0, 10);
  $("cpt-date").value = aujourdhui;
  $("int-date").value = aujourdhui;
  var prop = document.querySelector('[name="SIN_PROPRIETE"]');
  if (prop) prop.value = "ONF";
}

/* ----- v2.1.1 : étape de sélection de l'équipement (option A) ----------
   On cherche par ID BMO, immatriculation, marque/modèle ou série ; la liste
   des correspondances est cliquable ; la saisie reste verrouillée tant
   qu'aucun équipement n'est choisi, et une bande verte confirme le choix. */
var choix = { cpt: null, int: null, sin: null };

function chercherEngins(texte) {
  var t = String(texte || "").trim().toLowerCase();
  if (t.length < 2) return [];
  var res = [];
  for (var i = 0; i < DONNEES.engins.length && res.length < 8; i++) {
    var e = DONNEES.engins[i];
    if (e.idbmo.indexOf(t) === 0
        || (e.immat && e.immat.toLowerCase().indexOf(t) >= 0)
        || e.titre.toLowerCase().indexOf(t) >= 0
        || (e.serie && e.serie.toLowerCase().indexOf(t) >= 0)) {
      res.push(e);
    }
  }
  return res;
}

function majResultats(zone) {
  var liste = $(zone + "-resultats");
  var res = chercherEngins($(zone + "-engin").value);
  liste.innerHTML = "";
  if (!res.length) { liste.hidden = true; return; }
  res.forEach(function (e) {
    var b = document.createElement("button");
    b.type = "button";
    b.textContent = e.idbmo + " — " + e.titre + (e.immat ? " — " + e.immat : "")
      + " (" + e.fam + (e.sfa ? " / " + e.sfa : "")
      + (e.site && e.site !== "—" ? " — site " + e.site : "") + ")";
    b.addEventListener("click", function () { selectionner(zone, e); });
    liste.appendChild(b);
  });
  liste.hidden = false;
}

function infoChoisi(e) {
  var dernier = e.dernier_compteur == null ? "aucun relevé connu"
    : e.dernier_compteur + " h le " + e.derniere_date;
  return "✔ <strong>" + e.idbmo + "</strong> — " + e.titre
    + (e.immat ? " — " + e.immat : "") + " — " + e.fam + (e.sfa ? " / " + e.sfa : "")
    + " — " + e.sta + " — " + e.up
    + (e.site && e.site !== "—" ? " — site " + e.site : "")
    + "<br>Dernier compteur : " + dernier
    + "<br><small>(cliquez ici pour changer d'équipement)</small>";
}

function selectionner(zone, e) {
  choix[zone] = e;
  $(zone + "-resultats").hidden = true;
  var info = $(zone + "-info");
  info.innerHTML = infoChoisi(e);
  info.hidden = false;
  $(zone + "-engin").value = e.idbmo;
  document.querySelectorAll("#" + zone + "-champs input, #" + zone
    + "-champs select, #" + zone + "-champs textarea")
    .forEach(function (c) { c.disabled = false; });
}

function oublier(zone) {
  choix[zone] = null;
  $(zone + "-info").hidden = true;
  $(zone + "-resultats").hidden = true;
  document.querySelectorAll("#" + zone + "-champs input, #" + zone
    + "-champs select, #" + zone + "-champs textarea")
    .forEach(function (c) { c.disabled = true; c.value = "";
      if (c.type === "checkbox") c.checked = false; });
  var champ = $(zone + "-engin");
  champ.disabled = false;
  champ.value = "";
  var prop = document.querySelector('[name="SIN_PROPRIETE"]');
  if (zone === "sin" && prop) prop.value = "ONF";
  /* v2.2.0 : après enregistrement, la brigade de gendarmerie repart masquée. */
  if (zone === "sin") {
    var brigade = document.getElementById("champ-brigade");
    if (brigade) brigade.hidden = true;
  }
}

function brancherRecherche(zone) {
  $(zone + "-engin").addEventListener("input", function () { majResultats(zone); });
  $(zone + "-info").addEventListener("click", function () { oublier(zone); });
}
brancherRecherche("cpt");
brancherRecherche("int");
brancherRecherche("sin");
["cpt", "int", "sin"].forEach(function (z) { oublier(z); });

function onglets() {
  document.querySelectorAll(".onglets button").forEach(function (b) {
    b.addEventListener("click", function () {
      document.querySelectorAll(".onglets button").forEach(function (x) { x.classList.remove("actif"); });
      document.querySelectorAll(".onglet").forEach(function (x) { x.classList.remove("visible"); });
      b.classList.add("actif");
      $("onglet-" + b.dataset.onglet).classList.add("visible");
    });
  });
}

function numeroUnique() {
  var tab = new Uint8Array(16);
  if (window.crypto && crypto.getRandomValues) crypto.getRandomValues(tab);
  else for (var i = 0; i < 16; i++) tab[i] = Math.floor(Math.random() * 256);
  var s = "";
  for (var j = 0; j < tab.length; j++) s += ("0" + tab[j].toString(16)).slice(-2);
  return s;
}
function maintenant() { return new Date().toISOString().slice(0, 19).replace("T", " "); }

function ajouterSaisie(type, data) {
  var liste = lire();
  liste.push({ uuid: numeroUnique(), type: type, agent: $("agent").value,
               date_saisie: maintenant(), data: data });
  ecrire(liste);
  majAttente();
}

function libelleEngin(id) {
  var e = enginParId(id);
  return e ? e.titre : "équipement " + id;
}

/* ----- v2.1.1 : tableau de bord de la fiche (stock + fraîcheur) ------- */
function dateFr(s) {
  s = String(s || "");
  return s.length >= 10 ? s.slice(0, 10).split("-").reverse().join("/") : s;
}
function majTableauBord() {
  var gen = String(DONNEES.generee_le || "");
  var jours = null;
  if (gen) {
    jours = Math.floor((Date.now() - new Date(gen.replace(" ", "T"))) / 86400000);
  }
  var liste = lire();
  var plus = "";
  liste.forEach(function (s) {
    if (!plus || s.date_saisie < plus) plus = s.date_saisie;
  });
  var html = '<div class="ligne-bord">📋 Fiche générée le <strong>' + dateFr(gen)
    + '</strong> — données du parc à cette date (' + DONNEES.engins.length
    + ' équipement(s), périmètre : ' + DONNEES.perimetre + ')</div>';
  if (jours != null && jours > 15) {
    html += '<div class="ligne-bord alerte">⚠ Cette fiche a ' + jours
      + ' jours : ses données du parc sont anciennes. Demandez une fiche à '
      + 'jour dans BMO (page Mode déconnecté) et remplacez celle-ci au même '
      + 'endroit sur le téléphone.</div>';
  }
  if (liste.length) {
    html += '<div class="ligne-bord attente">📤 <strong>' + liste.length
      + ' saisie(s) en attente d\\'envoi</strong>'
      + (plus ? ' (la plus ancienne du ' + dateFr(plus) + ')' : '')
      + ' — onglet 📋 Saisies : générez le fichier d\\'échange et envoyez-le '
      + 'dans BMO (page Mode déconnecté).</div>';
  }
  $("tableau-bord").innerHTML = html;
}

function majAttente() {
  var n = nbAttente();
  $("nb-attente-2").textContent = n;
  var zone = $("liste-saisies"), html = "";
  lire().slice().reverse().forEach(function (s, idx) {
    var classe = s.type === "compteur" ? "b-cpt" : s.type === "intervention" ? "b-int" : "b-sin";
    var nomType = s.type === "compteur" ? "Relevé compteur" : s.type === "intervention" ? "Intervention" : "Sinistre";
    var detail = "";
    if (s.type === "compteur") detail = s.data.valeur + " h le " + s.data.date;
    else if (s.type === "intervention") detail = s.data.libelle + " le " + s.data.date;
    else detail = "sinistre du " + s.data.SIN_DATE;
    html += '<div class="saisie"><div class="details"><span class="type">' + nomType
      + '</span> <span class="badge ' + classe + '">' + libelleEngin(s.data.engin) + "</span><br>"
      + detail + " <small>(saisi le " + s.date_saisie + ")</small></div>"
      + '<button class="action mini" data-sup="' + s.uuid
      + '" style="background:#fff;color:var(--rouge);border:1.5px solid var(--rouge)">Supprimer</button></div>';
  });
  zone.innerHTML = html || "<p>Aucune saisie en attente.</p>";
  zone.querySelectorAll("[data-sup]").forEach(function (b) {
    b.addEventListener("click", function () {
      ecrire(lire().filter(function (s) { return s.uuid !== b.dataset.sup; }));
      majAttente(); afficher("Saisie supprimée.");
    });
  });
  majTableauBord();
}

function verifierEngin(zone) {
  if (!choix[zone]) {
    afficher("Choisissez d'abord l'équipement (étape 1 de l'onglet : tapez ID, immatriculation ou marque, puis cliquez sur la bonne ligne).", "err");
    return null;
  }
  return choix[zone];
}
function verifierAgent() {
  if (!$("agent").value) { afficher("Indiquez d'abord qui saisit la fiche.", "err"); return false; }
  return true;
}
function nombre(valeur) {
  var v = parseFloat(String(valeur).replace(",", "."));
  return isNaN(v) ? null : v;
}

$("cpt-ajouter").addEventListener("click", function () {
  if (!verifierAgent()) return;
  var e = verifierEngin("cpt"); if (!e) return;
  var valeur = nombre($("cpt-valeur").value);
  if (valeur == null) { afficher("Indiquez la valeur du compteur (un nombre).", "err"); return; }
  if (!$("cpt-date").value) { afficher("Indiquez la date du relevé.", "err"); return; }
  if (e.dernier_compteur != null && valeur < e.dernier_compteur) {
    afficher("Attention : cette valeur est inférieure au dernier relevé connu ("
      + e.dernier_compteur + " h). La saisie est enregistrée mais sera à vérifier au rapatriement.", "err");
  }
  ajouterSaisie("compteur", { engin: e.id, date: $("cpt-date").value,
    valeur: valeur, commentaire: $("cpt-commentaire").value.trim() });
  oublier("cpt");
  afficher("Relevé enregistré dans la fiche. Pensez à générer le fichier d'échange à la fin du chantier.");
});

$("int-ajouter").addEventListener("click", function () {
  if (!verifierAgent()) return;
  var e = verifierEngin("int"); if (!e) return;
  if (!$("int-date").value) { afficher("Indiquez la date de l'intervention.", "err"); return; }
  if (!$("int-libelle").value.trim()) { afficher("Indiquez un libellé d'intervention.", "err"); return; }
  ajouterSaisie("intervention", { engin: e.id, date: $("int-date").value,
    type_id: $("int-type").value || null, libelle: $("int-libelle").value.trim(),
    description: $("int-description").value.trim(),
    cout: nombre($("int-cout").value), intervenant: $("int-intervenant").value.trim(),
    heures: nombre($("int-heures").value) });
  oublier("int");
  afficher("Intervention enregistrée dans la fiche.");
});

/* v2.2.0 : la brigade de gendarmerie n'apparait que si la case Gendarmerie
   est cochée ; décocher la case masque le champ et efface la valeur saisie. */
(function () {
  var gend = document.querySelector('[name="INT_GENDARMERIE"]');
  var brigade = document.getElementById("champ-brigade");
  if (!gend || !brigade) return;
  function majBrigade() {
    brigade.hidden = !gend.checked;
    if (!gend.checked) {
      var champ = brigade.querySelector("input");
      if (champ) champ.value = "";
    }
  }
  gend.addEventListener("change", majBrigade);
  majBrigade();
})();

$("sin-ajouter").addEventListener("click", function () {
  if (!verifierAgent()) return;
  var e = verifierEngin("sin"); if (!e) return;
  var data = { engin: e.id };
  var date = document.querySelector('[name="SIN_DATE"]').value;
  if (!date) { afficher("La date du sinistre est obligatoire.", "err"); return; }
  data.SIN_DATE = date;
  __SINISTRE_TEXTE__.forEach(function (n) {
    var champ = document.querySelector('[name="' + n + '"]');
    data[n] = champ ? champ.value.trim() : "";
  });
  __SINISTRE_COCHES__.forEach(function (n) {
    var champ = document.querySelector('[name="' + n + '"]');
    data[n] = champ && champ.checked ? 1 : 0;
  });
  ajouterSaisie("sinistre", data);
  oublier("sin");
  afficher("Sinistre enregistré dans la fiche. Pensez à le rapatrier dès que possible (rapport dans les 24 h).");
});

$("generer-fichier").addEventListener("click", function () {
  var liste = lire();
  if (!liste.length) { afficher("Aucune saisie à exporter.", "err"); return; }
  if (!$("agent").value) { afficher("Indiquez d'abord qui saisit la fiche.", "err"); return; }
  var contenu = { version_fiche: DONNEES.version_fiche, generee_le: DONNEES.generee_le,
    agent: $("agent").value, exporte_le: maintenant(), saisies: liste };
  /* v2.1.4 : type binaire générique — déclaré « application/json », le nom
     .bmo était remplacé par .json par certains téléphones / mails, et le
     fichier devenait impossible à sélectionner au rapatriement. */
  var blob = new Blob([JSON.stringify(contenu, null, 1)],
                      { type: "application/octet-stream" });
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "terrain-" + ($("agent").value || "agent") + "-"
    + new Date().toISOString().slice(0, 10) + ".bmo";
  document.body.appendChild(a); a.click(); a.remove();
  afficher("Fichier d'échange généré (" + liste.length + " saisie(s)). Envoyez-le par mail ou déposez-le "
    + "sur le partage, puis rapatriez-le dans BMO : page « Mode déconnecté ».");
});

$("vider-fiche").addEventListener("click", function () {
  if (!confirm("Effacer toutes les saisies en attente de cette fiche ? "
    + "À ne faire qu'APRÈS avoir envoyé le fichier d'échange.")) return;
  ecrire([]); majAttente(); afficher("Fiche vidée.");
});

remplirListes(); onglets(); majAttente();
</script>
</body>
</html>
"""


def construire_fiche(donnees):
    """Assemble la fiche terrain hors-ligne. donnees = dict avec generee_le,
    perimetre, agents, types_intervention, engins."""
    texte = GABARIT
    texte = texte.replace("__DATE__", str(donnees["generee_le"]))
    texte = texte.replace("__PERIMETRE__", str(donnees.get("perimetre", "toutes les données")))
    texte = texte.replace("__PROTOCOLE__", PROTOCOLE)
    texte = texte.replace("__SINISTRE_FORMULAIRE__", _sinistre_formulaire())
    noms_texte = json.dumps([n for n, _, _ in SINISTRE_TEXTE])
    noms_coche = json.dumps([n for n, _ in SINISTRE_COCHES])
    texte = texte.replace("__SINISTRE_TEXTE__", noms_texte)
    texte = texte.replace("__SINISTRE_COCHES__", noms_coche)
    # Les listes de noms de champs sont injectées dans le gabarit via les
    # variables __SINISTRE_TEXTE__ / __SINISTRE_COCHES__ ci-dessus ; on les
    # passe aussi dans DONNEES pour le JS.
    payload = json.dumps(donnees, ensure_ascii=False).replace("</", "<\\/")
    texte = texte.replace("__DONNEES__", payload)
    return texte
