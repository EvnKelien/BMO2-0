/* Tableau de bord (v2.2.2, refonte v2.2.3) :
   - graphiques SVG dessinés sur place à partir des données embarquées
     (window.DONNEES_TB), sans aucune dépendance externe ;
   - double export par widget : image PNG (SVG, tableau dépliable ou tuiles
     convertis en image) et fichier CSV (lien serveur, géré dans le template). */
(function () {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";

  function el(nom, attrs, texte) {
    var noeud = document.createElementNS(NS, nom);
    for (var c in attrs) noeud.setAttribute(c, attrs[c]);
    if (texte != null) noeud.textContent = texte;
    return noeud;
  }

  function echapper(texte) {
    return String(texte == null ? "" : texte)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function tronquer(texte, max) {
    texte = String(texte == null ? "" : texte);
    return texte.length > max ? texte.slice(0, max - 1) + "…" : texte;
  }

  /* --- Graphiques ------------------------------------------------------ */

  function barresHorizontales(svg, lignes, options) {
    options = options || {};
    var maxLibelle = options.maxLibelle || 22;
    var hauteurLigne = options.hauteurLigne || 28;
    var x0 = options.x0 || 230;
    var largeurTotale = options.largeur || 640;
    var hauteur = hauteurLigne * lignes.length + 10;
    svg.setAttribute("viewBox", "0 0 " + largeurTotale + " " + hauteur);
    svg.setAttribute("height", hauteur);
    if (!lignes.length) {
      svg.appendChild(el("text", { x: 10, y: 24, "class": "etiquette-svg" },
                             "Aucune donnée pour cette sélection."));
      return;
    }
    var max = 1;
    for (var i = 0; i < lignes.length; i++) {
      if (lignes[i].n > max) max = lignes[i].n;
    }
    var largeur = largeurTotale - x0 - 50;
    for (var j = 0; j < lignes.length; j++) {
      var y = 10 + j * hauteurLigne;
      var w = Math.max(2, Math.round(lignes[j].n * largeur / max));
      svg.appendChild(el("rect", { x: x0, y: y, width: w,
                                   height: hauteurLigne - 10,
                                   rx: 3, "class": "bande-h" }));
      svg.appendChild(el("text", { x: x0 - 8, y: y + 13,
                                   "text-anchor": "end",
                                   "class": "etiquette-svg" },
                         tronquer(lignes[j].libelle, maxLibelle)));
      svg.appendChild(el("text", { x: x0 + w + 6, y: y + 13,
                                   "class": "etiquette-valeur" },
                         String(lignes[j].n)));
    }
  }

  /* Barres empilées : une barre par famille, un segment par sous-famille. */
  var PALETTE = ["#1f6f3f", "#1565c0", "#ef6c00", "#795548", "#6a1b9a",
                 "#00838f", "#c62828", "#455a64", "#9e9d24", "#ad1457",
                 "#5d4037", "#0277bd"];

  function barresEmpilees(svg, lignes) {
    /* lignes = [{famille, sous_famille, n}] déjà triées. */
    var familles = [], index = {}, total = 0;
    for (var i = 0; i < lignes.length; i++) {
      var nom = lignes[i].famille;
      if (!(nom in index)) {
        index[nom] = { libelle: nom, segments: [], total: 0 };
        familles.push(index[nom]);
      }
      index[nom].segments.push({ sousFamille: lignes[i].sous_famille,
                                 n: lignes[i].n });
      index[nom].total += lignes[i].n;
      total += lignes[i].n;
    }
    var hauteur = 28 * familles.length + 10;
    svg.setAttribute("viewBox", "0 0 640 " + hauteur);
    svg.setAttribute("height", hauteur);
    if (!familles.length) {
      svg.appendChild(el("text", { x: 10, y: 24, "class": "etiquette-svg" },
                             "Aucune donnée pour cette sélection."));
      return;
    }
    var x0 = 200, largeur = 640 - x0 - 50, couleur = 0;
    var couleurs = {};
    for (var j = 0; j < familles.length; j++) {
      var y = 10 + j * 28, x = x0;
      for (var k = 0; k < familles[j].segments.length; k++) {
        var seg = familles[j].segments[k];
        if (!(seg.sousFamille in couleurs)) {
          couleurs[seg.sousFamille] = PALETTE[couleur++ % PALETTE.length];
        }
        var w = Math.max(1, Math.round(seg.n * largeur / Math.max(total, 1)));
        var r = el("rect", { x: x, y: y, width: w, height: 18,
                             fill: couleurs[seg.sousFamille] });
        r.appendChild(el("title", {},
          familles[j].libelle + " — " + seg.sousFamille + " : " + seg.n));
        svg.appendChild(r);
        x += w;
      }
      svg.appendChild(el("text", { x: x0 - 8, y: y + 13,
                                   "text-anchor": "end",
                                   "class": "etiquette-svg" },
                         tronquer(familles[j].libelle, 19)));
      svg.appendChild(el("text", { x: x0 + largeur + 6, y: y + 13,
                                   "class": "etiquette-valeur" },
                         String(familles[j].total)));
    }
  }

  function histogramme(svg, tranches) {
    var etiquettes = [["moins5", "< 5 ans"], ["5a10", "5 - 10 ans"],
                      ["10a15", "10 - 15 ans"], ["plus15", "15 ans et +"],
                      ["inconnu", "date inconnue"]];
    var valeurs = etiquettes.map(function (e) { return tranches[e[0]] || 0; });
    var max = 1;
    for (var i = 0; i < valeurs.length; i++) {
      if (valeurs[i] > max) max = valeurs[i];
    }
    var hUtile = 190, base = 220, pas = 120;
    svg.setAttribute("viewBox", "0 0 640 260");
    svg.appendChild(el("line", { x1: 30, y1: base, x2: 620, y2: base,
                                 "class": "axe-svg" }));
    for (var j = 0; j < valeurs.length; j++) {
      var h = Math.round(valeurs[j] * hUtile / max);
      var x = 40 + j * pas;
      svg.appendChild(el("rect", { x: x, y: base - h, width: 70, height: h,
                                   rx: 3, "class": "bande-h" }));
      svg.appendChild(el("text", { x: x + 35, y: base - h - 6,
                                   "text-anchor": "middle",
                                   "class": "etiquette-valeur" },
                         String(valeurs[j])));
      svg.appendChild(el("text", { x: x + 35, y: base + 16,
                                   "text-anchor": "middle",
                                   "class": "etiquette-svg" },
                         etiquettes[j][1]));
    }
  }

  /* --- Export PNG ------------------------------------------------------ */

  function telecharger(blob, nom) {
    var lien = document.createElement("a");
    lien.href = URL.createObjectURL(blob);
    lien.download = nom;
    document.body.appendChild(lien);
    lien.click();
    setTimeout(function () {
      URL.revokeObjectURL(lien.href);
      lien.remove();
    }, 500);
  }

  function pngDepuisSource(source, largeur, hauteur, nom) {
    var image = new Image();
    image.onload = function () {
      var echelle = 2;
      var canevas = document.createElement("canvas");
      canevas.width = largeur * echelle;
      canevas.height = hauteur * echelle;
      var ctx = canevas.getContext("2d");
      ctx.drawImage(image, 0, 0, canevas.width, canevas.height);
      canevas.toBlob(function (blob) {
        if (blob) telecharger(blob, nom);
      }, "image/png");
    };
    image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(source);
  }

  function svgVersPng(svg, nom) {
    var largeur = parseInt(svg.getAttribute("width"), 10) || 640;
    var hauteur = parseInt(svg.getAttribute("height"), 10) || 360;
    var clone = svg.cloneNode(true);
    clone.setAttribute("xmlns", NS);
    clone.setAttribute("width", largeur);
    clone.setAttribute("height", hauteur);
    var fond = el("rect", { x: 0, y: 0, width: largeur, height: hauteur,
                            fill: "#ffffff" });
    clone.insertBefore(fond, clone.firstChild);
    pngDepuisSource(new XMLSerializer().serializeToString(clone),
                    largeur, hauteur, nom);
  }

  /* Tuiles chiffres -> image PNG (SVG à la volée, même chemin canvas). */
  function tuilesVersPng(widget, nom, titre) {
    var tuiles = widget.querySelectorAll(".tuile");
    var largeur = 640, hLigne = 30;
    var hauteur = 40 + tuiles.length * hLigne + 10;
    var parts = ['<svg xmlns="' + NS + '" width="' + largeur
      + '" height="' + hauteur + '" viewBox="0 0 ' + largeur + ' ' + hauteur
      + '">',
      '<rect x="0" y="0" width="' + largeur + '" height="' + hauteur
      + '" fill="#ffffff"/>',
      '<text x="10" y="24" font-size="14" font-weight="bold" fill="#22312a">'
      + echapper(titre) + "</text>"];
    for (var i = 0; i < tuiles.length; i++) {
      var valeur = tuiles[i].querySelector(".tuile-valeur");
      var libelle = tuiles[i].querySelector(".tuile-libelle");
      var y = 40 + i * hLigne;
      parts.push('<text x="14" y="' + y + '" font-size="16" font-weight="bold" '
        + 'fill="#1f6f3f">' + echapper(valeur ? valeur.textContent : "")
        + "</text>",
        '<text x="90" y="' + y + '" font-size="12" fill="#22312a">'
        + echapper(libelle ? libelle.textContent : "") + "</text>");
    }
    parts.push("</svg>");
    pngDepuisSource(parts.join(""), largeur, hauteur, nom);
  }

  /* Tableau HTML (dans un dépliable) -> image PNG : en-tête vert, une ligne
     par ligne du tableau. */
  function tableauVersPng(table, nom, titre) {
    var lignes = [];
    var entete = table.querySelectorAll("thead th");
    if (entete.length) {
      lignes.push(Array.prototype.map.call(entete, function (c) {
        return c.textContent.trim();
      }));
    }
    var corps = table.querySelectorAll("tbody tr");
    for (var i = 0; i < corps.length; i++) {
      var cellules = corps[i].querySelectorAll("td");
      lignes.push(Array.prototype.map.call(cellules, function (c) {
        return c.textContent.trim();
      }));
    }
    if (!lignes.length) { return; }
    var colonnes = lignes[0].length;
    var largeur = 640, hLigne = 26, hauteur = 40 + lignes.length * hLigne + 10;
    var parts = ['<svg xmlns="' + NS + '" width="' + largeur
      + '" height="' + hauteur + '" viewBox="0 0 ' + largeur + ' '
      + hauteur + '">',
      '<rect x="0" y="0" width="' + largeur + '" height="' + hauteur
      + '" fill="#ffffff"/>',
      '<text x="10" y="24" font-size="14" font-weight="bold" fill="#22312a">'
      + echapper(titre) + "</text>"];
    for (var l = 0; l < lignes.length; l++) {
      var y = 40 + l * hLigne;
      var enTete = l === 0;
      if (enTete) {
        parts.push('<rect x="8" y="' + (y - 16) + '" width="' + (largeur - 16)
          + '" height="' + hLigne + '" fill="#1f6f3f"/>');
      } else if (l % 2 === 0) {
        parts.push('<rect x="8" y="' + (y - 16) + '" width="' + (largeur - 16)
          + '" height="' + hLigne + '" fill="#f2f5f3"/>');
      }
      for (var c = 0; c < colonnes; c++) {
        var x = 14 + c * ((largeur - 24) / colonnes);
        parts.push('<text x="' + x + '" y="' + y + '" font-size="12" '
          + (enTete ? 'font-weight="bold" fill="#ffffff"'
                    : 'fill="#22312a"') + ">"
          + echapper(lignes[l][c] || "") + "</text>");
      }
    }
    parts.push("</svg>");
    pngDepuisSource(parts.join(""), largeur, hauteur, nom);
  }

  /* --- Branchement ----------------------------------------------------- */

  document.addEventListener("DOMContentLoaded", function () {
    var donnees = window.DONNEES_TB || {};
    var graphiques = [
      ["svg-statuts", function (svg) {
        barresHorizontales(svg, donnees.statuts || []);
      }],
      ["svg-familles", function (svg) {
        barresEmpilees(svg, donnees.familles || []);
      }],
      ["svg-atx", function (svg) {
        barresHorizontales(svg, donnees.atx || []);
      }],
      ["svg-marques", function (svg) {
        barresHorizontales(svg, donnees.marques || [],
                           { maxLibelle: 26, x0: 250 });
      }],
      ["svg-anciennete", function (svg) {
        histogramme(svg, donnees.anciennete || {});
      }],
      ["svg-heures", function (svg) {
        barresHorizontales(svg, donnees.actifs || [],
                           { maxLibelle: 28, x0: 250 });
      }],
    ];
    for (var i = 0; i < graphiques.length; i++) {
      var svg = document.getElementById(graphiques[i][0]);
      if (svg) graphiques[i][1](svg);
    }
    var boutons = document.querySelectorAll(".widget button[data-export='png']");
    for (var b = 0; b < boutons.length; b++) {
      boutons[b].addEventListener("click", function () {
        var widget = this.closest(".widget");
        if (!widget) return;
        var nom = "tableau-bord-" + (widget.getAttribute("data-slug") || "export")
          + ".png";
        var titre = widget.querySelector("h3");
        titre = titre ? titre.textContent.trim() : "";
        var svg = widget.querySelector("svg");
        var tuiles = widget.querySelector(".tuiles");
        var table = widget.querySelector("table");
        if (svg) {
          svgVersPng(svg, nom);
        } else if (tuiles) {
          tuilesVersPng(widget, nom, titre);
        } else if (table) {
          tableauVersPng(table, nom, titre);
        }
      });
    }
  });
})();
