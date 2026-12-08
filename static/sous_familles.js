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

document.addEventListener("DOMContentLoaded", function () {
  brancher_sous_familles("FAM_ID", "SFA_ID");
  brancher_sous_familles("fam", "sfa");
});
