/* Tableau de bord (v2.2.2) :
   - graphiques SVG dessinés sur place à partir des données embarquées
     (window.DONNEES_TB), sans aucune dépendance externe ;
   - double export par widget : image PNG (SVG ou tableau converti en image)
     et fichier CSV (lien serveur, géré dans le template). */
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

  /* --- Graphiques ------------------------------------------------------ */

  function barresHorizontales(svg, lignes) {
    svg.setAttribute("viewBox", "0 0 640 " + (28 * lignes.length + 10));
    svg.setAttribute("height", 28 * lignes.length + 10);
    var max = 1;
    for (var i = 0; i < lignes.length; i++) {
      if (lignes[i].n > max) max = lignes[i].n;
    }
    var x0 = 230, largeur = 640 - x0 - 50;
    for (var j = 0; j < lignes.length; j++) {
      var y = 10 + j * 28;
      var w = Math.max(2, Math.round(lignes[j].n * largeur / max));
      svg.appendChild(el("rect", { x: x0, y: y, width: w, height: 18,
                                   rx: 3, "class": "bande-h" }));
      svg.appendChild(el("text", { x: x0 - 8, y: y + 13,
                                   "text-anchor": "end",
                                   "class": "etiquette-svg" },
                         lignes[j].libelle));
      svg.appendChild(el("text", { x: x0 + w + 6, y: y + 13,
                                   "class": "etiquette-valeur" },
                         String(lignes[j].n)));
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
    var source = new XMLSerializer().serializeToString(clone);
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
    image.src = "data:image/svg+xml;charset=utf-8,"
      + encodeURIComponent(source);
  }

  /* Convertit un tableau HTML en image PNG : on dessine un SVG propre
     (en-tête vert, une ligne par ligne du tableau) puis on repasse par le
     même chemin canvas -> PNG que les graphiques. */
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
    var source = parts.join("");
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
    image.src = "data:image/svg+xml;charset=utf-8,"
      + encodeURIComponent(source);
  }

  /* --- Branchement ----------------------------------------------------- */

  document.addEventListener("DOMContentLoaded", function () {
    var svgStatuts = document.getElementById("svg-statuts");
    var svgAnciennete = document.getElementById("svg-anciennete");
    if (svgStatuts && window.DONNEES_TB && window.DONNEES_TB.statuts) {
      barresHorizontales(svgStatuts, window.DONNEES_TB.statuts);
    }
    if (svgAnciennete && window.DONNEES_TB && window.DONNEES_TB.anciennete) {
      histogramme(svgAnciennete, window.DONNEES_TB.anciennete);
    }
    var boutons = document.querySelectorAll(".widget button[data-export='png']");
    for (var i = 0; i < boutons.length; i++) {
      boutons[i].addEventListener("click", function () {
        var widget = this.closest(".widget");
        if (!widget) return;
        var nom = "tableau-bord-" + (widget.getAttribute("data-slug") || "export")
          + ".png";
        var titre = widget.querySelector("h3");
        var svg = widget.querySelector("svg");
        var table = widget.querySelector("table");
        if (svg) {
          svgVersPng(svg, nom);
        } else if (table) {
          tableauVersPng(table, nom, titre ? titre.textContent.trim() : "");
        }
      });
    }
  });
})();
