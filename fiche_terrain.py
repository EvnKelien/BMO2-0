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
    ("SIN_BRIGADE", "Brigade", "text"),
    ("SIN_ENTRETIENS", "Derniers entretiens réalisés sur l'engin (où, quoi, comment...)", "textarea"),
    ("SIN_TRAVAUX", "Travaux réalisés (fiche de chantier, travaux demandés...)", "textarea"),
    ("SIN_CIRCONSTANCES", "Circonstances du départ de feu", "textarea"),
    ("SIN_CONDUITE", "Conduite tenue (actions détaillées réalisées par le/les personnels présents)", "textarea"),
    ("SIN_DEGATS", "Dégâts apparents", "textarea"),
    ("SIN_TOPO", "Topographie du terrain et aperçu de la végétation", "textarea"),
    ("CH_NOM", "Chauffeur — Nom", "text"),
    ("CH_PRENOM", "Chauffeur — Prénom", "text"),
    ("CH_FONCTION", "Chauffeur — Fonction", "text"),
    ("CH_TEL", "Chauffeur — Tél", "text"),
    ("CH_BLESSURES", "Description succincte des blessures", "textarea"),
    ("CH_PERMIS", "Permis", "text"),
    ("CH_CACES", "CACES", "text"),
    ("CH_AUTORISATION", "Autorisation de conduite ONF", "text"),
    ("CDTX_NOM", "Chef de projet ATX — Nom", "text"),
    ("CDTX_PRENOM", "Chef de projet ATX — Prénom", "text"),
    ("CDTX_TEL", "Chef de projet ATX — Tél", "text"),
    ("CDTX_MEL", "Chef de projet ATX — Mel", "text"),
    ("RUP_NOM", "Responsable UP — Nom", "text"),
    ("RUP_PRENOM", "Responsable UP — Prénom", "text"),
    ("RUP_TEL", "Responsable UP — Tél", "text"),
    ("RUP_MEL", "Responsable UP — Mel", "text"),
    ("DATX_NOM", "DATX — Nom", "text"),
    ("DATX_PRENOM", "DATX — Prénom", "text"),
    ("DATX_TEL", "DATX — Tél", "text"),
    ("DATX_MEL", "DATX — Mel", "text"),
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
        if type_champ == "select:ONF|Location":
            lignes.append(f'<label>{libelle}<select name="{nom}">'
                          '<option value="ONF">ONF</option>'
                          '<option value="Location">Location</option></select></label>')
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
    lignes.append('</div><h3>Personnels concernés</h3><div class="ligne">')
    for nom, libelle in SINISTRE_COCHES[3:]:
        lignes.append(f'<label class="coche pleine"><input type="checkbox" '
                      f'name="{nom}" value="1"> {libelle}</label>')
    lignes.append('</div>')
    return "\n".join(lignes)


GABARIT = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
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
.compteur { text-align:center; background:#fff8e1; border-radius:8px; padding:4px; font-size:12.5px; color:#7a5c00; }
</style>
</head>
<body>
<header>
  <h1>📴 Fiche terrain — BMO 2.0</h1>
  <p>Fiche générée le __DATE__ — périmètre : __PERIMETRE__</p>
</header>
<main>
<div class="compteur">Saisies en attente : <strong id="nb-attente">0</strong></div>

<div class="onglet visible" id="onglet-agent">
  <p><strong>Avant de saisir :</strong> indiquez qui remplit la fiche (votre
  nom apparaîtra dans BMO sur chaque saisie rapatriée).</p>
  <label>Je saisis en tant que
    <select id="agent"></select></label>
  <p class="avert">Conservez cette page ouverte (ou dans vos favoris) pendant
  toute la durée du chantier : les saisies restent enregistrées dans le
  téléphone, même hors réseau, même si vous fermez le navigateur.</p>
</div>

<div class="onglets">
  <button data-onglet="compteur" class="actif">⏱ Compteur</button>
  <button data-onglet="intervention">🔧 Intervention</button>
  <button data-onglet="sinistre">🔥 Sinistre</button>
  <button data-onglet="saisies">📋 Saisies (<span id="nb-attente-2">0</span>)</button>
</div>

<div class="onglet visible" id="onglet-compteur">
  <label class="obligatoire">Équipement
    <input id="cpt-engin" list="liste-engins" placeholder="ID, marque, immat..." autocomplete="off">
  </label>
  <datalist id="liste-engins"></datalist>
  <div class="info-engin" id="cpt-info" hidden></div>
  <label class="obligatoire">Date du relevé <input type="date" id="cpt-date"></label>
  <label class="obligatoire">Nouveau compteur (heures) <input type="number" id="cpt-valeur" step="0.1" min="0" inputmode="decimal"></label>
  <label>Commentaire <input type="text" id="cpt-commentaire"></label>
  <button class="action" id="cpt-ajouter">Enregistrer le relevé</button>
</div>

<div class="onglet" id="onglet-intervention">
  <label class="obligatoire">Équipement
    <input id="int-engin" list="liste-engins" placeholder="ID, marque, immat..." autocomplete="off">
  </label>
  <div class="info-engin" id="int-info" hidden></div>
  <label class="obligatoire">Date <input type="date" id="int-date"></label>
  <label class="obligatoire">Type d'intervention <select id="int-type"></select></label>
  <label class="obligatoire">Libellé <input type="text" id="int-libelle"></label>
  <label>Description <textarea id="int-description" rows="3"></textarea></label>
  <label>Coût (€) <input type="number" id="int-cout" step="0.01" min="0" inputmode="decimal"></label>
  <label>Intervenant <input type="text" id="int-intervenant"></label>
  <label>Nombre d'heures <input type="number" id="int-heures" step="0.1" min="0" inputmode="decimal"></label>
  <button class="action" id="int-ajouter">Enregistrer l'intervention</button>
</div>

<div class="onglet" id="onglet-sinistre">
  __PROTOCOLE__
  <label class="obligatoire">Équipement
    <input id="sin-engin" list="liste-engins" placeholder="ID, marque, immat..." autocomplete="off">
  </label>
  <div class="info-engin" id="sin-info" hidden></div>
__SINISTRE_FORMULAIRE__
  <button class="action rouge" id="sin-ajouter">Enregistrer le sinistre (type incendie)</button>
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
  var dl = $("liste-engins"), opts = "";
  DONNEES.engins.forEach(function (e) {
    opts += '<option value="' + e.idbmo + '">' + e.idbmo + " — " + e.titre + "</option>";
  });
  dl.innerHTML = opts;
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
}

function infoEngin(zoneId, idbmo) {
  var zone = $(zoneId), e = enginParIdbmo(idbmo);
  if (!e) { zone.hidden = true; return; }
  var dernier = e.dernier_compteur == null
    ? "aucun relevé connu" : e.dernier_compteur + " h le " + e.derniere_date;
  zone.hidden = false;
  zone.innerHTML = "<strong>" + e.titre + "</strong><br>" + e.fam + (e.sfa ? " / " + e.sfa : "")
    + " — " + e.sta + " — " + e.up + "<br>Dernier compteur : " + dernier;
}

function brancherEngin(champId, zoneId) {
  $(champId).addEventListener("change", function () {
    infoEngin(zoneId, this.value.trim());
  });
}
brancherEngin("cpt-engin", "cpt-info");
brancherEngin("int-engin", "int-info");
brancherEngin("sin-engin", "sin-info");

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

function majAttente() {
  var n = nbAttente();
  $("nb-attente").textContent = n;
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
}

function verifierEngin(champId) {
  var e = enginParIdbmo($(champId).value.trim());
  if (!e) { afficher("Équipement inconnu : choisissez un ID dans la liste.", "err"); return null; }
  return e;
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
  var e = verifierEngin("cpt-engin"); if (!e) return;
  var valeur = nombre($("cpt-valeur").value);
  if (valeur == null) { afficher("Indiquez la valeur du compteur (un nombre).", "err"); return; }
  if (!$("cpt-date").value) { afficher("Indiquez la date du relevé.", "err"); return; }
  if (e.dernier_compteur != null && valeur < e.dernier_compteur) {
    afficher("Attention : cette valeur est inférieure au dernier relevé connu ("
      + e.dernier_compteur + " h). La saisie est enregistrée mais sera à vérifier au rapatriement.", "err");
  }
  ajouterSaisie("compteur", { engin: e.id, date: $("cpt-date").value,
    valeur: valeur, commentaire: $("cpt-commentaire").value.trim() });
  $("cpt-engin").value = ""; $("cpt-valeur").value = ""; $("cpt-commentaire").value = "";
  $("cpt-info").hidden = true;
  afficher("Relevé enregistré dans la fiche. Pensez à générer le fichier d'échange à la fin du chantier.");
});

$("int-ajouter").addEventListener("click", function () {
  if (!verifierAgent()) return;
  var e = verifierEngin("int-engin"); if (!e) return;
  if (!$("int-date").value) { afficher("Indiquez la date de l'intervention.", "err"); return; }
  if (!$("int-libelle").value.trim()) { afficher("Indiquez un libellé d'intervention.", "err"); return; }
  ajouterSaisie("intervention", { engin: e.id, date: $("int-date").value,
    type_id: $("int-type").value || null, libelle: $("int-libelle").value.trim(),
    description: $("int-description").value.trim(),
    cout: nombre($("int-cout").value), intervenant: $("int-intervenant").value.trim(),
    heures: nombre($("int-heures").value) });
  $("int-engin").value = ""; $("int-libelle").value = ""; $("int-description").value = "";
  $("int-cout").value = ""; $("int-intervenant").value = ""; $("int-heures").value = "";
  $("int-info").hidden = true;
  afficher("Intervention enregistrée dans la fiche.");
});

$("sin-ajouter").addEventListener("click", function () {
  if (!verifierAgent()) return;
  var e = verifierEngin("sin-engin"); if (!e) return;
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
  $("sin-engin").value = ""; $("sin-info").hidden = true;
  document.querySelectorAll("#onglet-sinistre input, #onglet-sinistre textarea, #onglet-sinistre select")
    .forEach(function (c) { c.value = ""; });
  document.querySelector('[name="SIN_PROPRIETE"]').value = "ONF";
  afficher("Sinistre enregistré dans la fiche. Pensez à le rapatrier dès que possible (rapport dans les 24 h).");
});

$("generer-fichier").addEventListener("click", function () {
  var liste = lire();
  if (!liste.length) { afficher("Aucune saisie à exporter.", "err"); return; }
  if (!$("agent").value) { afficher("Indiquez d'abord qui saisit la fiche.", "err"); return; }
  var contenu = { version_fiche: DONNEES.version_fiche, generee_le: DONNEES.generee_le,
    agent: $("agent").value, exporte_le: maintenant(), saisies: liste };
  var blob = new Blob([JSON.stringify(contenu, null, 1)], { type: "application/json" });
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
