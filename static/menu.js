/* Menus déroulants de BMO 2.0 (v2.0.3) :
   - bouton « Export » de la barre du haut ;
   - filtres « Familles » et « Sous-familles » à cases à cocher de la page
     Équipements (aucune coche = toutes ; les sous-familles proposées suivent
     les familles cochées).
   v2.2.2 : menus génériques « .menu-deroulant » de la nouvelle barre du haut
   (bouton .menu-bouton + liste .menu-liste) : menu « Administration » et menu
   de session. Même mécanique d'ouverture/fermeture que les autres menus. */
(function () {
  "use strict";

  function fermer(tous) {
    var ouverts = tous || document.querySelectorAll(
      ".menu-export.ouvert, .menu-coches.ouvert, .menu-deroulant.ouvert");
    for (var i = 0; i < ouverts.length; i++) {
      ouverts[i].classList.remove("ouvert");
      var bouton = ouverts[i].querySelector("button");
      if (bouton) bouton.setAttribute("aria-expanded", "false");
    }
  }

  function brancher_bouton(zone, bouton) {
    bouton.addEventListener("click", function (e) {
      e.stopPropagation();
      var dejaOuvert = zone.classList.contains("ouvert");
      fermer();
      if (!dejaOuvert) {
        zone.classList.add("ouvert");
        bouton.setAttribute("aria-expanded", "true");
      }
    });
  }

  function maj_libelle(zone) {
    var bouton = zone.querySelector(".menu-coches-bouton");
    if (!bouton) return;
    var coches = zone.querySelectorAll('input[type="checkbox"]');
    var choisies = [];
    for (var i = 0; i < coches.length; i++) {
      if (coches[i].checked) {
        choisies.push(coches[i].getAttribute("data-libelle") || coches[i].value);
      }
    }
    if (!choisies.length) {
      bouton.textContent = "Toutes";
    } else if (choisies.length <= 2) {
      bouton.textContent = choisies.join(", ");
    } else {
      bouton.textContent = choisies[0] + ", " + choisies[1] + " +"
        + (choisies.length - 2);
    }
  }

  /* N'affiche dans le panneau des sous-familles que les sous-familles des
     familles cochées ; décoche les sous-familles devenues hors sujet. */
  function filtrer_sous_familles(zone) {
    var familles = document.querySelectorAll('input[name="fam"]');
    var choix = [];
    for (var i = 0; i < familles.length; i++) {
      if (familles[i].checked) choix.push(familles[i].value);
    }
    var sous = zone.querySelectorAll('input[name="sfa"]');
    for (var j = 0; j < sous.length; j++) {
      var etiquette = sous[j].closest("label");
      var visible = !choix.length
        || choix.indexOf(sous[j].getAttribute("data-fam")) !== -1;
      if (etiquette) etiquette.hidden = !visible;
      if (!visible && sous[j].checked) sous[j].checked = false;
    }
  }

  /* v2.2.3 : liste des UP dynamique selon l'ATX choisie (même principe que
     familles -> sous-familles). Les options UP portent leur agence en
     data-atx ; quand on choisit une agence, les autres UP sont masquées et,
     si l'UP sélectionnée n'en fait pas partie, on revient à « Toutes ».
     Aucun rechargement de page. */
  function filtrer_unites(selAtx, selUni) {
    var agence = selAtx ? selAtx.value : "";
    var options = selUni ? selUni.querySelectorAll('option[data-atx]') : [];
    for (var i = 0; i < options.length; i++) {
      var visible = !agence || options[i].getAttribute("data-atx") === agence;
      options[i].hidden = !visible;
    }
    if (selUni && selUni.selectedOptions && selUni.selectedOptions[0]
        && selUni.selectedOptions[0].hidden) {
      selUni.value = "";
    }
  }

  function brancher_menu_coches(zone) {
    var bouton = zone.querySelector(".menu-coches-bouton");
    if (bouton) brancher_bouton(zone, bouton);
    maj_libelle(zone);
    zone.addEventListener("change", function () {
      maj_libelle(zone);
      if (zone.getAttribute("data-menu") === "familles") {
        var zonesSous = document.querySelectorAll(
          '.menu-coches[data-menu="sous-familles"]');
        for (var k = 0; k < zonesSous.length; k++) {
          filtrer_sous_familles(zonesSous[k]);
          maj_libelle(zonesSous[k]);
        }
      }
    });
    if (zone.getAttribute("data-menu") === "sous-familles") {
      filtrer_sous_familles(zone);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var boutonExport = document.getElementById("bouton-export");
    if (boutonExport) {
      brancher_bouton(boutonExport.parentElement, boutonExport);
    }
    /* v2.2.2 : menus déroulants génériques de la barre du haut. */
    var deroulants = document.querySelectorAll(".menu-deroulant");
    for (var d = 0; d < deroulants.length; d++) {
      var boutonMenu = deroulants[d].querySelector(".menu-bouton");
      if (boutonMenu) brancher_bouton(deroulants[d], boutonMenu);
    }
    var zones = document.querySelectorAll(".menu-coches");
    for (var i = 0; i < zones.length; i++) {
      brancher_menu_coches(zones[i]);
    }
    var selAtx = document.getElementById("atx");
    var selUni = document.getElementById("uni");
    if (selAtx && selUni) {
      filtrer_unites(selAtx, selUni);   /* état initial cohérent */
      selAtx.addEventListener("change", function () {
        filtrer_unites(selAtx, selUni);
      });
    }
    /* v2.0.4 (R10) : un clic À L'INTÉRIEUR d'un menu déroulant (Export,
       Familles, Sous-familles) ne referme plus le panneau : le clic d'une
       case à cocher remontait jusqu'au document et refermait le panneau au
       premier clic, ce qui empêchait de voir le filtrage à l'œuvre. La
       fermeture reste déclenchée par un clic en dehors, ou par Échap. */
    document.addEventListener("click", function (e) {
      if (e.target.closest && e.target.closest(
          ".menu-export, .menu-coches, .menu-deroulant")) {
        return;
      }
      fermer();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") fermer();
    });
  });
})();
