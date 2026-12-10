function brancher_sous_familles(idFamille, idSousFamille) {
  var fam = document.getElementById(idFamille);
  var sfa = document.getElementById(idSousFamille);
  if (!fam || !sfa) return;

  function filtrer() {
    var valeur = fam.value;
    for (var i = 0; i < sfa.options.length; i++) {
      var o = sfa.options[i];
      if (!o.value) { o.hidden = false; continue; }
      o.hidden = !!valeur && o.getAttribute("data-fam") !== valeur;
    }
    if (sfa.selectedOptions.length && sfa.selectedOptions[0].hidden) {
      sfa.value = "";
    }
  }

  fam.addEventListener("change", filtrer);
  filtrer();
}

function brancher_sous_familles_coches(idGroupe, idSousFamille) {
  var groupe = document.getElementById(idGroupe);
  var sfa = document.getElementById(idSousFamille);
  if (!groupe || !sfa) return;
  var coches = groupe.querySelectorAll('input[name="fam"]');

  function famillesChoisies() {
    var valeurs = [];
    for (var i = 0; i < coches.length; i++) {
      if (coches[i].checked) valeurs.push(coches[i].value);
    }
    return valeurs;
  }

  function filtrer() {
    var choix = famillesChoisies();
    for (var i = 0; i < sfa.options.length; i++) {
      var o = sfa.options[i];
      if (!o.value) { o.hidden = false; continue; }
      o.hidden = choix.length > 0 && choix.indexOf(o.getAttribute("data-fam")) === -1;
    }
    if (sfa.selectedOptions.length && sfa.selectedOptions[0].hidden) {
      sfa.value = "";
    }
  }

  groupe.addEventListener("change", filtrer);
  filtrer();
}

document.addEventListener("DOMContentLoaded", function () {
  brancher_sous_familles("FAM_ID", "SFA_ID");
  brancher_sous_familles_coches("groupe-familles", "sfa");
});
