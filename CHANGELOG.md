# Journal des versions — BMO 2.0

Suivi des évolutions de l'application, de la plus ancienne à la plus récente.
Chaque version correspond à un ou plusieurs commits publiés sur ce dépôt.

## Version 1.0 — 08/12/2026 — Première version (« GestiParc »)

- Application web locale (Python + Flask + SQLite) fonctionnant sur PC Windows.
- Structure complète reprise de la base Access BMO.accdb : 16 tables et leurs
  jointures (ATX, DT, UNITE, FAMILLE, SOUS_FAMILLE, ETAT, STATUT, VALIDATION,
  BAREME, BMO, HCO, IMMOBILISATION, USER, BMO_PJ, T_BMO_HISTO_STATUT...).
- Suivi des interventions, chaînon manquant d'Access : table INTERVENTION,
  fiches, coûts, types d'intervention.
- Pages : accueil (indicateurs), engins (liste, fiche, création, modification,
  suppression), relevés de compteur horaire (HCO), interventions,
  référentiels modifiables, exports CSV.
- Lanceur Windows double-clic et installation automatique des composants.

## Version 1.1 — 08/12/2026 — Renommage « BMO 2.0 »

- Application renommée GestiParc → **BMO 2.0** (interface, lanceur, base
  `bmo2.db`).

## Version 1.2 — 08/12/2026 — Import des données Excel

- Import du fichier « Données BMO.xlsx » : un onglet = une table, avec
  correspondances de colonnes et conservation des identifiants Access.
- Page « Import Excel » dans l'application : l'import remplace la base après
  création d'une sauvegarde automatique `bmo2.db.avant-import`.
- Vérification des liens et neutralisation des références orphelines.
- La colonne `USR_MDP` (mots de passe) n'est jamais importée.

## Version 1.3 — 08/12/2026 — Fonctionnement multi-utilisateurs sur partage réseau

- Base de données posée sur un **répertoire réseau partagé** ; chaque
  utilisateur lance l'application depuis son propre PC.
- Journal SQLite en mode « DELETE » (le seul fiable sur un lecteur réseau),
  temps d'attente en cas d'écriture simultanée, et message clair si la base
  est verrouillée par un autre utilisateur.
- Lanceur compatible lecteur réseau (installation des composants sans
  environnement virtuel) ; le navigateur ne s'ouvre que lorsque le serveur
  est prêt.

## Version 1.4 — 08/12/2026 — Corrections d'affichage et champs obligatoires

- Correction des **listes déroulantes vides** à la création d'un engin
  (chaque liste affiche désormais ses propres valeurs).
- **Liens cliquables** depuis les indicateurs de la page d'accueil vers les
  listes filtrées (statuts, familles, « statut non renseigné », « non
  renseignée »), nouveaux filtres `sta=0` / `fam=0`.
- Champs obligatoires : étoile rouge, contrôle navigateur et contrôle serveur
  avec message « Champs obligatoires manquants » et conservation de la saisie.

## Version 1.5 — 08/12/2026 — Contrôles obligatoires de la base Access

- Reprendre exactement la fonction VBA `ValidateFormRequired` :
  - toujours obligatoires : ATX (via l'UP), Famille, Sous-famille, UP, Site,
    Barème, Statut, Etat ;
  - selon la famille/sous-famille : Marque, Modèle, Localisation, Immat. ou
    n° de série (l'un des deux), Immobilisation, Ordre interne, Date d'achat,
    H/km compteur, Date compteur, Observations (« Autres... »), Blindage
    (tracteurs).
- Champs manquants surlignés en rouge.
- Référentiels de départ alignés sur les vrais identifiants Access.

## Version 1.6 — 08/12/2026 — Démarrage fiable

- Le lanceur n'installe plus les composants à chaque démarrage (vérification
  locale instantanée ; téléchargement seulement au premier lancement) :
  évite les blocages de plusieurs minutes si l'accès internet est lent ou
  filtré.
- Au démarrage, affichage de l'emplacement de la base et du nombre d'engins ;
  avertissement explicite si la base est vide.
- Bandeau orange « La base est vide » sur l'accueil avec lien direct vers
  l'import Excel (le fichier `bmo2.db` n'est jamais inclus dans les ZIP).

## Version 1.7 — 08/12/2026 — Base de départ automatique

- Si `bmo2.db` est absent, l'application recrée une base de départ complète
  avec tous les référentiels réels : 8 DT, 9 ATX, 49 UP, 10 familles,
  62 sous-familles, états, statuts (« Actif », « En réserve - mulet »...),
  validations et 98 barèmes, avec les mêmes identifiants qu'Access.
- Un seul import Excel suffit ensuite pour récupérer les engins et
  l'historique ; la base réelle n'est jamais stockée dans GitHub pour ne pas
  écraser les données lors d'une mise à jour.

## Version 1.8 — 08/12/2026 — Profils, droits d'accès et visibilité par ATX

- Reconnaissance des personnes par l'**identifiant Windows** de la session
  (colonne LDAP de la table USER).
- **Administrateurs** : tc33703 et lb22918 — peuvent tout faire (suppressions,
  référentiels, import, réglage des accès).
- **Utilisateurs** : peuvent créer et modifier engins, relevés et
  interventions, mais pas supprimer ni gérer les référentiels.
- Toute personne dont l'identifiant n'est pas dans la table USER se voit
  refuser l'accès.
- Page **Utilisateurs** (admin) : activation des droits admin et réglage de
  la **visibilité** de chacun (son ATX ou toutes les données) ; réglages
  conservés lors des imports Excel.
- Visibilité appliquée aux listes, fiches, accueil, interventions et exports :
  un utilisateur ne voit que les données de son ATX.
- Sous-familles : seules celles de la famille choisie sont proposées (fiche
  engin et recherche), avec vérification côté serveur.
- Le navigateur s'ouvre automatiquement au lancement, directement par le
  programme (sans PowerShell).

## Version 1.9 — 09/12/2026 — Confort de saisie, circuit de validation et sauvegardes

- **Heures des compteurs** : affichage arrondi au plus proche, en entiers, avec
  séparateur de milliers (ex. « 1 260 h ») sur l'accueil, la liste et la fiche
  engin. Les données et les exports gardent la valeur exacte.
- **Recherche « Immat. / n° de série »** dans la page Engins : tolère les
  erreurs de saisie (espaces, tirets, majuscules, 1 à 2 caractères erronés) et
  classe les résultats du plus proche au moins proche. Aucune correspondance :
  un message invite à vérifier la saisie.
- **Sauvegardes automatiques** : à la première ouverture de chaque journée,
  l'application copie la base dans `sauvegardes/bmo2_AAAA-MM-JJ.db` et conserve
  30 jours d'historique. Fonctionne aussi si l'application reste ouverte
  plusieurs jours.
- **Accueil recentré sur les engins en parc** : le statut « Sortie » n'apparaît
  plus dans la vue d'ensemble ; le total et les familles excluent aussi les
  engins sortis. Ils restent consultables via le filtre statut de la page Engins
  et présents dans les exports.
- **Circuit de validation des fiches** :
  - les champs « Validation » et « Observation de validation » ne sont
    modifiables que par un administrateur (lecture seule pour les utilisateurs,
    contrôle côté serveur) ;
  - tout nouvel engin démarre « A valider » ;
  - une carte d'alerte sur l'accueil signale les engins « A corriger » du
    périmètre de l'utilisateur et ouvre la liste filtrée, avec les remarques de
    l'admin visibles sur chaque fiche ;
  - après correction, l'utilisateur confirme (« Avez-vous modifié les données
    de la fiche suite aux remarques de validation ? ») et la fiche repasse
    « A valider » ;
  - une fiche « Validé » modifiée par un utilisateur repasse « A valider »,
    sauf si la modification ne porte que sur statut, état, compteur horaire,
    site ou unité (affectation) ;
  - filtre « Validation » ajouté à la barre de filtres de la page Engins.

## Version 1.10 — 09/12/2026 — Confort des référentiels, compteur fiabilisé et lancement par icône

- **Modification en haut des pages Référentiels** : cliquer sur « Modifier »
  affiche le formulaire de modification pré-rempli en haut de la page (avec
  Enregistrer / Annuler), au lieu du formulaire en bas de liste.
- **Compteur des engins « à corriger » fiabilisé** : l'indicateur de l'accueil
  comptait tous les engins au lieu de ceux à corriger ; la condition de
  filtrage a été corrigée (et les engins « Sortie » en sont exclus).
- **Compteur horaire = dernier relevé** : la carte compteur de la fiche engin
  affiche désormais le dernier relevé enregistré dans l'historique (HCO), avec
  sa date ; à défaut, la valeur saisie sur la fiche. La colonne compteur de la
  liste suit la même règle.
- **Correction d'un bug d'écrasement** : enregistrer un relevé de compteur
  recopiait sa valeur dans le champ « Valeur d'achat (€) » (BMO_VALHA) de la
  fiche, effaçant la valeur d'achat du matériel. Le relevé met maintenant à
  jour le compteur (BMO_HEURES) et sa date (BMO_DATEHC), sans toucher à la
  valeur d'achat. ⚠️ Les relevés saisis avant cette mise à jour ont pu
  écraser des valeurs d'achat : utiliser les sauvegardes quotidiennes
  (`sauvegardes/bmo2_AAAA-MM-JJ.db`) pour vérifier et restaurer.
- **Libellés précisés** (fiche, liste, formulaire, export) :
  « Valeur d'achat (€) » (BMO_VALHA, qui n'est pas un compteur),
  « Unité de Production (UP) », « Localisation (CP) », « Statut de validation »,
  « H/km compteur », « Date de sortie du parc (vente ou mise au rebut) ».
- **Export Engins enrichi** : nouvelles colonnes « Valeur d'achat (€) »,
  « Compteur (dernier relevé) », « Date du relevé » et « Statut de validation ».
- **Date de sortie obligatoire** : passer un engin au statut « Sortie » exige
  de saisir la date de sortie (vente ou rebut), qui peut différer de la date de
  la saisie ; le contrôle figure aussi dans les champs obligatoires.
- **Fiche « Sortie » verrouillée** : une fiche d'engin sorti du parc ne peut
  plus être modifiée par un utilisateur (fiche, statut, relevés,
  interventions) ; seul un administrateur conserve la main. Un bandeau
  l'indique sur la fiche.
- **Lancement par icône** :
  - nouveau lanceur silencieux `BMO 2.0.pyw` (aucune fenêtre noire),
    installe les composants si besoin puis ouvre l'application ;
  - icône dédiée `icone BMO.ico` (tracteur sur fond vert forêt) ;
  - script `Créer le raccourci.bat` : à exécuter une fois par poste, il place
    le raccourci « BMO 2.0 » sur le Bureau. L'ancien fichier .bat reste
    disponible en secours.

## Version 1.11 — 09/12/2026 — Carte des engins sur l'accueil, fiche affinée

- **Carte des engins sur la page d'accueil** (fond OpenStreetMap, open source) :
  - affiche les engins des familles **Tracteurs, Chenillards, Engins
    d'exploitation et Pelles** (hors statut « Sortie »), en respectant la
    visibilité par ATX de chaque utilisateur ;
  - position déduite du champ **Localisation (CP)** (code postal de la commune
    de stationnement), géocodé via l'API publique gratuite `geo.api.gouv.fr`
    avec **cache en base** (chaque code postal n'est géocodé qu'une fois) ;
  - une icône (et une couleur) par famille ; **un seul marqueur par code
    postal**, à l'icône de la famille la plus nombreuse, avec le nombre
    d'engins du site en bas à droite ;
  - clic sur un marqueur : répartition par famille + lien ouvrant la page
    Engins filtrée sur le code postal ; légende sous la carte ; les engins non
    localisables (code postal absent ou inconnu) sont comptés sous la carte.
- **Compteur horaire de la fiche** : la ligne « H/km compteur » affiche
  désormais le dernier relevé (table HCO) comme la carte compteur du haut de
  fiche — les deux sont alignés.
- **Valeur d'achat** : affichage avec séparateur de milliers et deux décimales
  (ex. « 24 500,00 € »). La saisie et l'export gardent la valeur brute.
- **Date d'achat** : nouvelle ligne sur la fiche engin (l'information existait
  dans la base mais n'était jamais affichée).
- **Fin de vie → Année de remplacement prévue** : un seul champ conservé.
  Les valeurs « Fin de vie » existantes sont recopiées automatiquement dans
  « Année de remplacement prévue » au démarrage (pour les engins qui n'ont pas
  encore d'année de remplacement) ; le champ « Fin de vie » disparaît du
  formulaire, de la fiche et des écrans. La colonne sera supprimée de la table
  à la prochaine version.
- **Icône du raccourci** : fichier `.ico` régénéré au format BMP pur
  (compatibilité maximale) ; le script `Créer le raccourci.bat` rafraîchit
  désormais le cache d'icônes de Windows après création et affiche un conseil
  si l'icône n'apparaît pas immédiatement.
## Version 1.12 — 09/12/2026 — Fiabilité du lancement et de l'accès à la base

- **L'application se relance toujours sur la bonne version** : au double-clic,
  si une instance précédente tourne encore en arrière-plan (elle occupait le
  port local et masquait les mises à jour), elle est arrêtée automatiquement
  avant le démarrage de la nouvelle.
- **Bouton « Quitter »** dans la barre de navigation : il arrête réellement
  l'application sur le poste (le lanceur étant silencieux, il n'y avait aucun
  moyen visible de la fermer).
- **Base occupée : plus de boucle de redirection** : quand la base est
  momentanément verrouillée par un autre utilisateur, une page claire
  « La base de données est momentanément occupée » s'affiche (avec la marche à
  suivre), au lieu d'une redirection en boucle qui faisait tourner le
  navigateur sans fin.
- **Carte plus robuste** : si l'écriture du cache de géocodage est impossible
  (base occupée), elle passe son tour silencieusement et l'affichage de la
  carte n'échoue plus pour autant.
- **Lien « Voir dans la page Engins » de la carte** : il ouvre désormais la
  liste filtrée sur le champ **Localisation (CP)** uniquement ; un filtre
  « Localisation (CP) » a été ajouté à la barre de filtres de la page Engins
  (la recherche générale balayait marque, immatriculation, série... et
  renvoyait des résultats hors sujet).
- **Pictogrammes de la carte** : Tracteurs 🚜 ; Chenillards, Engins
  d'exploitation et Pelles ⚙️ (différenciés par leur couleur : brun, orange,
  bleu).

## Version 1.13 — 09/12/2026 — Nouvelle icône et icône copiée en local

- **Nouvelle icône de l'application** : tracteur cartoon bleu (cabine vitrée
  au toit bleu, gyros orange, grandes roues grises à jantes orange, roue
  avant verte) avec un arbre vert, sur fond bleu clair — d'après le visuel
  fourni.
- **Icône du raccourci copiée en local sur chaque poste** : Windows affiche
  mal les icônes de raccourci pointant vers un partage réseau (icône blanche
  persistante). Désormais :
  - `Créer le raccourci.bat` copie l'icône dans un dossier local du poste
    (`%LOCALAPPDATA%\BMO 2.0\`) et fait pointer le raccourci vers cette
    copie ;
  - l'application recopie l'icône à chaque lancement si elle a été mise à
    jour.
  L'icône du Bureau s'affiche donc de façon fiable.
