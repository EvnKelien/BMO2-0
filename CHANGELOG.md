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

## Version 2.0.0 — 09/12/2026 — Version majeure : audit sécurité, robustesse et optimisation

Audit complet (OWASP + robustesse + performance) livré en version majeure.
Références : S1–S11 = audit de sécurité, R1–R6 = audit de robustesse, P1–P4 = optimisation.
Rapport complet : [AUDIT_SECURITE.md](AUDIT_SECURITE.md).

### Sécurité

- **S1 (Élevée)** — XSS stockée sur la carte : les textes affichés dans les
  marqueurs (code postal, détail par famille) sont désormais **échappés** côté
  serveur avant d'être injectés dans la page.
- **S2 (Moyenne)** — clé de session : plus aucune valeur en dur. Elle est
  générée automatiquement et stockée dans le dossier local du poste
  (`%LOCALAPPDATA%\BMO 2.0\secret.txt`), ou fournie par la variable
  d'environnement `BMO_SECRET_KEY`.
- **S3 (Moyenne)** — protection CSRF : tout POST dont l'origine (en-tête
  `Origin`/`Referer`) vient d'un autre site est refusé (403) ; cookie de
  session `SameSite=Lax`. Le bouton « Quitter » est couvert.
- **S4 (Moyenne)** — exports CSV : une cellule texte commençant par `= + - @`
  ou une tabulation est préfixée d'une apostrophe pour neutraliser l'injection
  de formule à l'ouverture dans Excel.
- **S5 (Moyenne)** — toutes les conversions numériques (formulaire engin,
  relevés, interventions, référentiels) sont sécurisées : une valeur non
  numérique affiche un message clair au lieu d'une page d'erreur technique.
- **S6 (Moyenne)** — import Excel limité à **50 Mo** (`MAX_CONTENT_LENGTH`).
- **S7 (Faible)** — en-têtes de sécurité sur toutes les pages :
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: same-origin` et `Content-Security-Policy` (polices et
  scripts limités à l'application et à unpkg.com ; images de tuiles limitées
  à OpenStreetMap).
- **S8 (Faible)** — le géocodage ne contacte l'API que pour un code postal à
  exactement 5 chiffres ; la réponse HTTP est limitée à 64 Ko.
- **S9 (Faible)** — la variable de test `BMO_USER` n'est prise en compte que
  si `BMO_PERMETTRE_SURCHARGE=1` : l'identifiant Windows de la session fait
  foi sur les postes de production.
- **S10 (Faible)** — en cas d'échec d'import, l'utilisateur voit un message
  générique ; le détail technique est consigné dans `journal.txt`, jamais
  affiché.
- **S11 (Faible)** — dépendances épinglées (`flask==3.1.3`,
  `openpyxl==3.1.5`), versions sans CVE connue à date (pip-audit).

### Robustesse

- **R1** — sauvegarde quotidienne réalisée avec l'**API de sauvegarde SQLite**
  (copie cohérente même si la base est modifiée pendant la copie), repli
  automatique sur copie simple.
- **R2** — le cache de géocodage distingue un **code postal inconnu** (mis en
  cache définitivement) d'un **échec réseau** (nouvelle tentative après 24 h) :
  une coupure Internet ne fige plus la carte pour toujours.
- **R3** — la page « base occupée » (503) couvre aussi les autres pannes
  d'accès SQLite : fichier injoignable sur le partage, erreur disque.
- **R4** — **anti-double-soumission** : jeton unique consommé au premier envoi
  sur la création d'engin, les relevés de compteur et les interventions, et
  bouton désactivé dès l'envoi (les doublons d'enregistrements sont évités).
- **R5** — dates contrôlées au format AAAA-MM-JJ (formulaire engin, relevés,
  interventions, date de sortie) : message clair si la date est invalide.
- **R6** — bornes numériques : valeur d'achat 0–10 000 000, compteur
  H/km 0–100 000, année de remplacement 1950–2100, compteur horaire 0–100 000,
  coût d'intervention 0–1 000 000, heures 0–10 000.
- **R7 (accepté)** — en cas d'écriture simultanée sur la même fiche, le
  dernier enregistrement gagne (comportement inchangé, documenté).
- **R8 (accepté)** — les très gros imports peuvent dépasser le délai du
  navigateur (3 min) ; l'import se termine néanmoins côté serveur.

### Performance

- **P1** — ouverture d'une fiche engin : requête directe `WHERE ID = ?` au
  lieu d'un parcours complet du parc. Mesuré (base de 2 000 engins) :
  ~116 ms → ~0,3 ms par ouverture.
- **P2** — ajout de **7 index** (HCO, INTERVENTION, historique des statuts,
  pièces jointes, et BMO par unité/famille/statut) : accélère listes, fiches
  et compteurs. Mesuré : `/engins` 1 195 ms → 81 ms ; `/engins/1`
  1 185 ms → 5 ms.
- **P3** — la carte n'attend plus l'API de géocodage : la page d'accueil
  s'affiche immédiatement avec les sites déjà connus, les autres code postaux
  sont résolus **en tâche de fond** et la carte se complète toute seule.
  Mesuré (premier affichage avec cache vide) : **88,9 s → 54 ms**.
- **P4** — code mort supprimé (import inutilisé) ; vérification pyflakes
  propre sur les fichiers Python.

### Migration et déploiement

- Recopier le dossier de l'application dans le partage (remplacer l'ancien).
- Au premier démarrage, la base est **mise à niveau automatiquement**
  (colonne `DATE_ECHEC` du cache de géocodage + 7 index) : aucune manipulation
  manuelle.
- Exécuter `Créer le raccourci.bat` sur chaque poste (icône), comme pour les
  versions précédentes.
- Nouvelles variables d'environnement **optionnelles** (voir `.env.example`) :
  `BMO_SECRET_KEY` (clé de session personnalisée) et
  `BMO_PERMETTRE_SURCHARGE=1` (tests/développement uniquement).
- Comportement visible : au premier affichage de la carte après une mise à
  jour, les marqueurs apparaissent progressivement (géocodage en arrière-plan)
  au lieu de bloquer l'ouverture de la page.

## Version 2.1.1 — 15/12/2026 — Mode déconnecté : feuille Excel ciblée, sélection d'équipement dans la fiche terrain, fiche-« appli »

**Modifié**
- **Feuille Excel des relevés de compteurs** : elle ne contient plus que les
  catégories concernées par le relevé des heures — Chenillards, Engins de
  chantiers, Engins d'exploitation, Pelles, Tracteurs (camions, remorques,
  outils d'atelier, géomatique… en sortent). La fiche terrain, elle, embarque
  toujours tout le parc du périmètre (sinistres et interventions concernent
  toutes les catégories).
- **Page « Mode déconnecté »** : la 2ᵉ carte s'appelle désormais « 2. Générer
  la feuille de relevés (Excel) » (au lieu de « 1 bis ») et rappelle les 5
  catégories visées ; la procédure précise explicitement qu'il faut envoyer
  le fichier **sur le mobile qui fera la saisie** (mail, messagerie, câble…)
  et comment installer la fiche comme une appli ; le libellé du rapatriement
  tient sur une ligne (« Fichier d'échange (.bmo ou .xlsx) »).
- **Fiche terrain — étape de sélection de l'équipement** : dans chaque onglet
  (compteur, intervention, sinistre), on tape un ID BMO, une immatriculation,
  une marque ou un modèle ; la liste des correspondances s'affiche, on
  clique sur la bonne ligne et une **bande verte** confirme l'équipement
  choisi (ID, immat, catégorie, UP, dernier compteur). Les champs de saisie
  restent verrouillés tant qu'aucun équipement n'est choisi ; cliquer sur la
  bande verte permet d'en changer.
- **Fiche terrain — installable comme une appli** : nom de fichier fixe
  `bmo-terrain.html` (on remplace l'ancienne fiche par la nouvelle au même
  endroit, l'icône de l'écran d'accueil continue de fonctionner),
  métadonnées « appli mobile » (plein écran, nom BMO Terrain), et **tableau
  de bord** en tête de fiche : date de génération, alerte orange si la fiche
  a plus de 15 jours, nombre de saisies en attente d'envoi et date de la plus
  ancienne.

## Version 2.1.0 — 12/12/2026 — Mode déconnecté : fiche terrain mobile, feuille Excel de compteurs, rapatriement, vue utilisateur de test

**Ajouté**
- **Page « Mode déconnecté »** (bouton dans la barre du haut, ouverte à tous)
  : la procédure en 4 étapes, la génération des fichiers et le rapatriement
  au même endroit.
- **Fiche terrain hors-ligne** : un fichier HTML autonome à transférer sur le
  téléphone (mail, messagerie). Il embarque les données du parc (ID BMO,
  marque/modèle, immatriculation, catégorie, statut, UP, dernier relevé de
  compteur), les référentiels et la liste des agents. Trois onglets de saisie
  : **compteur**, **intervention**, **sinistre complet** (mêmes champs que
  l'application, protocole incendie inclus). Les saisies restent dans le
  téléphone (hors réseau) et un bouton produit le fichier d'échange `.bmo`.
- **Feuille Excel de relevés de compteurs** : ID BMO, familles, sous-familles,
  immatriculations, statuts, dernier compteur et sa date, colonne vide
  « Nouveau compteur (heures) », colonnes optionnelles « Date du relevé » et
  « Commentaire ».
- **Rapatriement contrôlé** (ouvert à tous) : glisser le fichier `.bmo` ou
  `.xlsx` → récapitulatif ligne à ligne (à importer / doublons ignorés /
  anomalies signalées en orange et **non importées**) → import après
  validation. Anti-doublon par n° unique, contrôle des équipements (existence
  et périmètre d'agence), cohérence des compteurs (jamais de retour en
  arrière, jamais d'écrasement silencieux), traçabilité complète : chaque
  ligne importée est enregistrée au nom de l'agent qui l'a saisie, avec la
  date de rapatriement.
- **Vue utilisateur de test (admins)** : bouton « 👁 Vue utilisateur » dans la
  barre du haut → l'application s'affiche comme pour un agent (fonctions
  d'administration masquées), mais **tout le parc reste visible** ; un
  bandeau permanent permet de revenir aux droits admin. Pure réduction de
  droits, sans changement d'identité.

## Version 2.0.6 — 11/12/2026 — Cartes « Engins » de l'accueil et 2 cartes pour l'administrateur

**Modifié**
- **Cartes de statut de l'accueil** : ces cartes ne comptant que les machines
  des 4 familles suivies (tracteurs, chenillards, engins d'exploitation,
  pelles), leur intitulé dit maintenant « **Engins** » — Engins actifs, Engins
  en réserve - mulet, Engins immobilisés - panne longue, Engins en revente
  programmée, Engins en LOA - LLD. La carte totale « Équipements au parc »
  (toutes catégories) et la carte « à corriger » ne changent pas.

**Ajouté**
- **Deux cartes réservées au profil administrateur** sur la page d'accueil,
  affichées seulement s'il y en a, cliquables vers la liste déjà filtrée :
  - **Équipements à valider** : fiches au statut de validation « À valider »
    (hors équipements sortis du parc) — nouvelles fiches ou fiches modifiées
    qui attendent la validation ; le clic ouvre la liste filtrée « à valider ».
  - **Sinistres déclarés** : sinistres au statut « Déclaré », c'est-à-dire
    ceux qui attendent une action (expertise, clôture) ; le clic ouvre la
    liste des sinistres filtrée sur « Déclaré ».
- Les non-administrateurs ne voient pas ces deux cartes ; rien ne change pour
  eux.

## Version 2.0.5 — 11/12/2026 — Prénoms et noms affichés à la place des identifiants LDAP

**Modifié**
- **Noms des utilisateurs à l'écran** : partout où l'interface affichait un
  identifiant LDAP (code de connexion type « tc33703 »), elle affiche
  maintenant le **prénom et le nom** de la personne (recherche dans la table
  USER, remplie par l'import Excel) : fiche équipement (création, dernière
  modification, historique des statuts), liste des sinistres (« Déclaré le »),
  fiche sinistre (déclaration, dernière modification, pièces jointes) et
  rapport imprimable.
- **Export CSV des sinistres** : la colonne « Déclaré par » affiche aussi le
  prénom et le nom.
- Dans la **base de données**, le LDAP continue d'être enregistré (c'est la
  valeur fiable pour l'historique et les droits) ; rien à migrer. Si une
  personne n'a pas de ligne dans la table USER, son code LDAP reste affiché
  en secours. La page « Utilisateurs » (admins) conserve l'identifiant, qui
  sert à régler les droits, avec le nom à côté.

## Version 2.0.4 — 10/12/2026 — Type de sinistre, statut « Expertise faite », un seul onglet au démarrage, cartes de l'accueil, menus à cocher corrigés

**Ajouté**
- **Type de sinistre demandé au début** (R6) : la déclaration commence par un
  choix entre **Incendie / Bris machine / Vandalisme / Vol** (4 tuiles). Seul
  l'**incendie** est pris en charge pour l'instant ; les 3 autres sont affichés
  « disponible prochainement » et ne sont pas cliquables. Le type est enregistré
  dans la base (nouvelle colonne `SIN_TYPE` + référentiel `TYPE_SINISTRE`,
  migration automatique des bases existantes) et affiché dans la liste, la
  fiche, l'impression et l'export CSV (colonne « Type »).

**Modifié**
- **Statuts de sinistre** (R7) : le statut « En cours » devient
  **« Expertise faite »** (Déclaré → Expertise faite → Clôturé). Le renommage
  est automatique sur les bases existantes ; la clôture reste réservée à
  l'administrateur.
- **Cartes de l'accueil** (R9) : les cartes de statut sont maintenant
  préfixées « Équipements » — Équipements actifs, Équipements en réserve -
  mulet, Équipements immobilisés - panne longue, Équipements en revente
  programmée, Équipements en LOA - LLD — pour bien préciser qu'on ne parle que
  des équipements du parc.

**Corrigé**
- **Doublon d'onglet au démarrage** (R8) : la page de lancement ET le filet de
  sécurité ouvraient chacun un onglet → deux onglets de la BMO. Désormais le
  filet de sécurité ne se déclenche que si la page de lancement n'a pas pu
  s'ouvrir (navigateur introuvable, par exemple).
- **Menus à cocher refermés trop tôt** (R10) : cocher une famille ou une
  sous-famille refermait immédiatement le panneau (le clic remontait jusqu'à
  la page). Le panneau reste ouvert pendant la sélection : les sous-familles
  proposées se réduisent en direct selon les familles cochées. La fermeture se
  fait au clic en dehors du panneau ou avec la touche Échap.

## Version 2.0.3 — 09/12/2026 — Export en un bouton, sinistre plus visible, menus à cocher, page de lancement instantanée

**Modifié**
- **Export réuni en un seul bouton** : la barre du haut affiche un bouton
  « Export ⌄ » qui ouvre un menu (Équipements / Interventions / Sinistres, en
  CSV) — remplace les 3 liens côte à côte qui prenaient trop de place.
  Les exports restent accessibles à tous les utilisateurs.
- **Bouton « 🔔 Déclarer un sinistre »** remonté dans l'en-tête de la fiche
  équipement, à côté du badge ID BMO : bouton rouge très visible, pré-rempli
  avec l'équipement ouvert. L'ancien bouton du bas de fiche est retiré.
- **Page Sinistres** : le bouton « Déclarer un sinistre » est retiré ; la page
  devient une page de consultation/suivi, la déclaration se fait depuis la
  fiche d'un équipement.
- **Recherche d'équipements** : les cases à cocher alignées sont remplacées par
  deux menus déroulants à cases à cocher :
  - « Familles ▾ » (aucune coche = toutes) ;
  - « Sous-familles ▾ », multi-cochable, dont les choix suivent les familles
    cochées (toutes si aucune famille cochée) ; le filtre URL s'étend
    (`?sfa=56,57`), les liens existants restent compatibles.
- **Page de lancement** : elle s'ouvre désormais avant tout chargement lourd
  (composants, vérification d'installation, base réseau) — retour visuel
  immédiat au double-clic, l'application la remplace quand elle est prête.

## Version 2.0.2 — 09/12/2026 — Vocabulaire « équipements », page de lancement, cartes 4 familles, recherche multi-familles, module sinistre incendie

**Ajouté**
- **Module de déclaration de sinistre (incendie sur équipement en forêt)**, repris
  de la « Fiche protocole incendie 2021 » :
  - le sinistre est toujours rattaché à un équipement du parc ; tout utilisateur
    peut déclarer, la clôture (Déclaré → En cours → Clôturé) est réservée à l'admin ;
  - pièces jointes (photos, PDF, documents Office, 10 Mo max par fichier) stockées
    dans `pieces_sinistres/` à côté de la base, sur le partage ;
  - protocole 7 étapes en aide dépliable dans le formulaire de déclaration ;
  - badge « déclaration tardive » si la déclaration est faite plus de 24 h après
    le sinistre ; numérotation affichée SIN-000001 ;
  - bouton « Imprimer le rapport » : rapport d'incendie imprimable reprenant
    toutes les cases de la fiche ;
  - pré-remplissage depuis la fiche équipement (ATX, UP, marque, modèle, n° série,
    immatriculation, blindage, date de mise en service) ;
  - visibilité ATX (chaque utilisateur ne voit que les sinistres de son ATX) ;
  - export CSV « Sinistres » dans la barre du haut ;
  - menu « Sinistres » visible de tous et section « Sinistres » sur la fiche équipement.
- Page de lancement : au double-clic, une page s'ouvre immédiatement (logo BMO,
  icône animée) pendant la préparation de la base (~20 s possibles sur le réseau) ;
  le navigateur bascule tout seul sur l'application dès qu'elle est prête.
- Nouvelle table `SINISTRE` (+ `SINISTRE_PJ` et référentiel `STATUT_SINISTRE`),
  créée automatiquement à la première ouverture : aucune manipulation à faire.

**Modifié**
- Vocabulaire : menus et en-têtes parlent d'« équipements » plutôt que d'« engins »
  (l'ID BMO, les libellés de familles en base et les adresses internes sont inchangés).
- Cartes de statut de l'accueil : seuls les équipements actifs des 4 familles suivies
  (Tracteurs, Chenillards, Engins d'exploitation, Pelles) sont comptés ; la carte
  totale « Équipements au parc » reste toutes catégories ; la carte « à corriger »
  est inchangée. Les cartes de statut pointent vers la liste filtrée sur la famille.
- Page Équipements : recherche multi-familles par cases à cocher (aucune coche =
  toutes les familles) ; le filtre sous-famille suit les familles cochées.

## Version 2.0.1 — 09/12/2026 — Conformité carte OSM, ID BMO visible, ID2 automatique, en-tête collant

**Ajouté**
- Logo de l'interface : l'emoji 🚜 de la barre du haut est remplacé par l'image
  du fichier `icone BMO.ico` (nouvelle route `/icone-bmo.ico`, le fichier reste
  à la racine du projet : une seule icône à maintenir).
- Favicon de l'onglet du navigateur : même fichier `icone BMO.ico` (remarque
  utilisateur validée avant implémentation).
- ID BMO affiché sur 6 chiffres (ex. 42 → 000042) :
  - badge « ID BMO » bien visible en tête de la fiche de l'engin ;
  - première colonne « ID BMO » de la liste des engins ;
  - message de confirmation après création d'un engin (« Engin ajouté au parc
    (ID BMO 000456). ») ;
  - export CSV : la colonne « N° » devient « ID BMO » au format 000000.
- Recherche par ID BMO dans la page Engins : champ dédié, correspondance
  **exacte uniquement** (« 42 » ou « 000042 » trouvent l'engin 42 ; toute autre
  saisie ne renvoie rien, aucune tolérance de faute).
- Barre du haut toujours visible : la barre (menus, exports, session, Quitter)
  reste collée en haut de l'écran pendant le défilement des pages longues,
  avec une légère ombre pour la distinguer du contenu.

**Modifié**
- ID2 (option A, remarque utilisateur) : ID2 est désormais **toujours** l'ID BMO
  au format 000000, calculé automatiquement par l'application :
  - le champ « Code (ID2) » disparaît du formulaire (plus de saisie manuelle) ;
  - recalcul automatique à chaque création et modification d'engin ;
  - migration à l'ouverture de l'application (et après chaque import Excel) :
    ID2 est corrigé partout où il ne correspondait pas exactement à l'ID
    (valeurs saisies à la main, absentes ou incohérentes).

**Corrigé**
- Conformité de la carte au [Tile Usage Policy](https://operations.osmfoundation.org/policies/tiles/)
  d'OpenStreetMap (remarque utilisateur) :
  - URL des tuiles ramenée à l'URL officielle exacte
    `https://tile.openstreetmap.org/{z}/{x}/{y}.png` (les sous-domaines
    a/b/c peuvent être supprimés sans préavis par OSM) ;
  - en-tête `Referrer-Policy` ramené à `strict-origin-when-cross-origin`
    (valeur par défaut des navigateurs) : l'ancienne valeur `same-origin`
    bloquait l'envoi du Referer vers OSM, ce qui peut entraîner le blocage
    des tuiles — cause probable de la carte qui s'affichait mal ;
  - politique de sécurité interne (CSP) ajustée en conséquence : seule la
    source officielle des tuiles est autorisée.

## Version 2.1.2 — 15/12/2026 — Procédure d'installation de la fiche terrain via le gestionnaire de fichiers

**Contexte** — Sur un téléphone Android, le bouton « Ajouter à l'écran
d'accueil » du navigateur (Chrome) est **grisé** pour un fichier local
(`file://`) : il était donc impossible d'installer la fiche terrain comme
une appli par la méthode décrite jusqu'ici. La méthode qui fonctionne,
validée sur le terrain, passe par le **gestionnaire de fichiers** du
téléphone.

**Modifié**
- Page « Mode déconnecté » (`terrain.html`) :
  - étape 1 de la procédure : l'astuce « menu ⋮ du navigateur » est
    remplacée par la méthode validée — ouvrir l'appli « Fichiers » du
    téléphone, appuyer longuement sur `bmo-terrain.html` (dans
    Téléchargements), choisir « Ajouter à l'écran d'accueil » ou
    « Raccourci » ; l'icône créée ouvre directement la fiche (avec la
    précision que l'option du navigateur reste grisée pour un fichier
    local) ;
  - carte « 1. Générer la fiche terrain » : la mention « s'installe comme
    une appli » est reformulée en « un raccourci peut être posé sur
    l'écran d'accueil du mobile » avec renvoi à l'étape 1.
- Fiche terrain (`fiche_terrain.py`, onglet agent) : la consigne
  d'installation, désormais inexacte, est corrigée avec la même méthode
  (appli « Fichiers » → appui long sur `bmo-terrain.html` → « Ajouter à
  l'écran d'accueil » / « Raccourci ») ; le rappel « remplacez l'ancienne
  fiche au même endroit (même nom de fichier) » est conservé.

Aucun changement fonctionnel : la fiche, la feuille Excel et le
rapatriement fonctionnent à l'identique.

## Version 2.1.3 — 15/12/2026 — Filtrage des sous-familles (vrai correctif), UP et Site dans les relevés

**Corrigé**
- **Filtrage des sous-familles sur la page Équipements** — le vrai bug,
  présent depuis la 2.0.3 : la règle de style qui met en forme les lignes
  du panneau (`display: flex`) était plus forte que l'attribut `hidden`
  posé par le JavaScript ; les sous-familles hors familles cochées
  restaient donc affichées (« on y voit tout »). Une règle explicite
  `.menu-coches-liste .coche[hidden] { display: none; }` rétablit le
  masquage. (Les tests automatisés ne chargeant pas la feuille de style,
  ce conflit n'avait jamais pu être détecté — un contrôle statique le
  couvre désormais.)
- **Libellé du rapatriement** « Fichier d'échange (.bmo ou .xlsx) » qui
  s'éparpillait sur 4 lignes : le réglage « colonne » des libellés de
  formulaire poussait chaque extrait `.bmo` / `.xlsx` sur sa propre ligne.
  Nouvelle classe `sur-ligne` (affichage normal) appliquée à ce libellé,
  seul de l'application à contenir des extraits « code ».

**Modifié**
- **Feuille Excel de relevés de compteurs** (mode déconnecté) : deux
  colonnes d'information ajoutées après « Sous-famille » — **UP**
  (unité de rattachement) et **Site** (champ site de la fiche
  équipement) ; la feuille passe de 11 à 13 colonnes, les deux nouvelles
  sont pré-remplies et ne se saisissent pas. En cohérence, l'import au
  rapatriement repère désormais les colonnes **par leur titre** et non
  plus par leur numéro : un ancien fichier 11 colonnes déjà rempli reste
  importable sans modification.
- **Fiche terrain HTML** : chaque équipement embarque désormais son UP
  (déjà affiché) **et son site** ; le site apparaît dans les lignes de
  résultats de recherche (« … — site XXX ») et dans la bande verte de
  l'équipement sélectionné, pour les 3 zones (Compteur, Intervention,
  Sinistre). L'agent vérifie d'un coup d'œil l'unité avant de saisir.

## Version 2.1.4 — 15/12/2026 — Rapatriement : le fichier .bmo n'est plus renommé en .json

**Contexte** — Sur le terrain, certains téléphones et applications de mail
remplacent l'extension `.bmo` du fichier d'échange par `.json` (le format
interne du fichier est bien du JSON) ; au rapatriement sur le PC, la
fenêtre de sélection n'affichant que les fichiers `.bmo` / `.xlsx`, le
fichier apparaissait grisé et impossible à sélectionner.

**Corrigé**
- Fiche terrain : le fichier d'échange est déclaré comme fichier binaire
  générique (`application/octet-stream`) et non plus « JSON » — les
  téléphones et mails ne renomment plus le fichier, l'extension `.bmo`
  survit au voyage.
- Rapatriement (page Mode déconnecté + serveur) : l'extension `.json` est
  acceptée en secours — un fichier renommé par un téléphone est importable
  sans manipulation. Le contenu reste intégralement vérifié avant import
  (le renommage ne contourne aucun contrôle).

**Aucun changement** de format, de procédure ou de règles de validation :
un fichier `.bmo` valide est traité à l'identique.

## Version 2.2.0 — 16/12/2026 — Vérification avant import interactive, formulaire sinistre simplifié et mail d'alerte encadrement

**Contexte** — Suite aux remarques d'utilisation : mettre en forme la
vérification avant import (corriger / forcer / demander), simplifier le
formulaire de sinistre (brigade de gendarmerie conditionnelle, encadrement
CTX/RUP/DATX, autorisation de conduite Oui/Non) et alerter l'encadrement
par mail pré-rempli.

**Vérification avant import (rapatriement)**
- Chaque ligne en anomalie propose un bloc « Corriger cette saisie » :
  ré-aiguillage vers un autre équipement, correction de la valeur et de la
  date pour un compteur. La ligne corrigée est ré-analysée à l'import et
  tracée dans la table TERRAIN_IMPORT (nouvelle colonne NOTE).
- Administrateur : case « Importer quand même » avec motif obligatoire —
  l'import forcé est refusé pour les doublons et les équipements inconnus.
- Utilisateur non-admin : case « Demander à l'administrateur un import
  forcé » avec motif obligatoire. La demande part dans une file
  d'arbitrage (nouvelle table DEMANDE_EXCEPTION), la ligne n'est pas
  importée dans la foulée.
- Les doublons restent ignorés et non modifiables.
- Nouvelle page admin « ⚖ Demandes » (badge dans le menu + carte sur
  l'accueil) : acceptation (import tracé « import forcé sur demande de… »,
  valeur du compteur modifiable à la volée) ou refus avec commentaire.
  Le demandeur suit ses demandes dans la page Mode déconnecté
  (« Mes demandes d'exception »).

**Formulaire de sinistre (application + fiche terrain)**
- « Brigade de gendarmerie » : libellé précisé et champ affiché seulement
  quand la case Gendarmerie est cochée ; décocher masque et vide le champ.
  Les anciens sinistres avec brigade renseignée sans case cochée gardent
  le champ affiché à la modification.
- « Travaux réalisés (code chantier, nature des travaux...) » et
  « Topographie du terrain et type de végétation (description exacte des
  lieux et de l'environnement) » : nouveaux libellés.
- « Autorisation de conduite ONF » : liste fermée Oui / Non avec choix
  vide possible ; les anciennes valeurs hors liste restent affichées
  comme option supplémentaire.
- Encadrement simplifié en 3 blocs distincts (Conducteur de travaux (CTX),
  Responsable UP, DATX) : un champ unique « Nom et prénom » avec invite
  « ex. : Jean DUPONT », + Téléphone + Mail. Migration automatique : les
  anciens champs Nom / Prénom sont recopiés dans le nouveau champ Contact
  sans perte (les colonnes d'origine restent en base).

**Mail d'alerte encadrement**
- Bouton « ✉ Alerter l'encadrement » sur la fiche du sinistre ; le mail
  pré-rempli s'ouvre automatiquement (Outlook) juste après la création
  d'une déclaration.
- Destinataires en « À » : CTX, RUP et DATX renseignés + Thomas CARRETTE
  (thomas.carrette@onf.fr) systématiquement. Les encadrants sans adresse
  sont omis et signalés en fin de corps du mail.

**Technique** — APP_VERSION 2.2.0 ; nouvelles colonnes `CDTX_CONTACT` /
`RUP_CONTACT` / `DATX_CONTACT` (SINISTRE), `NOTE` (TERRAIN_IMPORT) et
nouvelle table `DEMANDE_EXCEPTION`, créées automatiquement à l'ouverture.
Tests : 189 vérifications Python + 33 jsdom + aller-retour .bmo (fiche →
application) au vert.

## Version 2.2.1 — 16/12/2026 — Rapatriement : correction des saisies repensée (bouton « Mettre à jour la saisie »)

**Contexte** — Deux défauts de l'écran de vérification avant import livré
en 2.2.0 : (1) le gros bouton d'import n'était pas affiché quand **toutes**
les lignes étaient en anomalie, ce qui rendait la correction impossible à
valider ; (2) la correction passait par une case à cocher opaque, sans
retour visible, et proposait un ré-aiguillage d'équipement inutile.

**Corrigé / changé**
- Nouveau bouton **« ✔ Mettre à jour la saisie »** dans le bloc de
  correction de chaque ligne en anomalie : il ré-analyse la ligne
  immédiatement et ré-affiche l'écran. Ligne corrigée → badge « OK » et
  case d'import cochée automatiquement ; sinon elle reste orange avec le
  message à jour et les valeurs saisies conservées. **Rien n'est importé**
  par ce bouton : l'import reste le bouton global.
- Le bouton de mise à jour fonctionne même quand aucune ligne n'est
  importable (fichier 100 % en anomalie) ; dès qu'une ligne devient OK,
  le bouton d'import global réapparaît.
- Le fichier d'échange est resérialisé avec les valeurs corrigées :
  l'import final part des valeurs corrigées (une feuille Excel corrigée
  est convertie en fiche .bmo).
- Suppression du ré-aiguillage vers un autre équipement et de la case
  « Corriger cette saisie ». Les interventions et sinistres en anomalie
  ne sont pas corrigibles à l'écran : ils passent par « Importer quand
  même » (admin) ou « Demander à l'administrateur » (agent).
- « Importer quand même » (admin + motif) et demande d'exception
  (non-admin + motif) inchangées, ainsi que la règle des doublons.

**Technique** — APP_VERSION 2.2.1. Tests : 194 vérifications Python au
vert (nouveau scénario : fichier 100 % en anomalie → mise à jour → import
de la ligne corrigée).

## Version 2.2.2 — Tableau de bord admin, barre du haut allégée, filtre ATX et boutons d'exception au rapatriement

**Nouveau**
- **Onglet « 📊 Tableau de bord »** (administrateurs) : les widgets se
  recalculent selon les **familles cochées** dans le filtre de la page
  (aucune coche = toutes). 7 blocs : synthèse des statuts (barres),
  parc par famille / sous-famille, parc par Agence travaux (ATX) / UP,
  top marques / modèles, ancienneté du parc (histogramme <5 / 5-10 /
  10-15 / 15 ans et plus + dates inconnues), équipements sans relevé
  récent (3 / 6 / 12 mois, jamais relevé), heures annuelles (12 derniers
  mois : équipements les plus actifs et les plus dormants).
- **Double export sur chaque widget** : 📷 PNG (image, y compris pour les
  tableaux) et 📊 CSV. Graphiques dessinés en SVG maison, sans dépendance
  externe ; mise en page en cartes responsive.
- **Barre du haut allégée (option A)** : 6 liens principaux avec icônes
  (🏠 Accueil, 📊 Tableau de bord, 🚜 Équipements, 🔧 Interventions,
  🔥 Sinistres, 📴 Mode déconnecté), menu déroulant **« ⚙ Administration »**
  (Référentiels, Utilisateurs, Import Excel, ⚖ Demandes + badge orange du
  nombre en attente), bouton de **session compact** avec menu (rôle,
  👁 Vue utilisateur, Quitter), liens actifs en pastille, en-tête maintenu
  visible au défilement.

**Changé**
- Page Équipements : nouveau filtre **« Agence travaux (ATX) »**, visible
  seulement de ceux qui voient tout le parc ; le filtre **« État » est
  retiré** (la colonne État reste affichée dans le tableau, le filtre
  Statut est conservé).
- Rapatriement : les cases à cocher d'exception deviennent des **boutons
  à action immédiate** :
  - **« ⚠ Forcer la valeur »** (administrateur, motif obligatoire) :
    importe immédiatement la ligne malgré l'anomalie, avec traçage
    « import forcé par… — motif » ; refusé sur un doublon ou un
    équipement inconnu/hors périmètre ;
  - **« ⚖ Demander à l'administrateur de forcer la valeur »** (agent,
    motif obligatoire) : transmet immédiatement la demande ; une demande
    identique déjà en attente n'est pas renvoyée (doublon signalé).
  Après chaque action, l'écran de vérification est ré-affiché avec les
  états à jour et le fichier d'échange resérialisé.

**Technique** — APP_VERSION 2.2.2. Tests : 229 vérifications Python au
vert (nouvelle section tableau de bord, filtres, barre du haut, boutons
forcer/demander) ; 33 vérifications jsdom sur la fiche terrain ; 11 sur
les menus ; 8 sur le tableau de bord.

## Version 2.2.3 — Filtres ATX → UP dynamiques et tableau de bord plus graphique

**Changé**
- Page Équipements : le filtre **« Agence travaux (ATX) » passe avant** le
  filtre « Unité de Production (UP) » et la liste des UP devient
  **dynamique** : en choisissant une agence, seules ses UP restent
  proposées (sans rechargement de page, comme familles → sous-familles) ;
  si l'UP sélectionnée n'appartient pas à l'agence choisie, elle est
  remise à « Toutes ». L'ATX reste un choix unique (liste déroulante).
- Tableau de bord : **page plus dense et plus graphique**, beaucoup moins
  de blanc (plus de widgets pleine largeur, cartes à la taille de leur
  contenu) :
  - familles / sous-familles : **barres empilées** (une barre par famille,
    segment coloré par sous-famille, infobulle au survol) ;
  - parc par **ATX uniquement** (le détail par UP quitte l'écran) ;
  - top marques / modèles : **barres horizontales** ;
  - sans relevé récent : **tuiles chiffres** colorées (3 / 6 / 12 mois,
    jamais relevé) ;
  - heures annuelles : **barres des plus actifs** + tuile « équipements
    au repos ».
- Sous chaque graphique, un bandeau dépliable **« ▸ Voir le détail »**
  rouvre le tableau complet (replié par défaut). Les exports restent
  complets : le **CSV « ATX » conserve les colonnes ATX + UP**, et le PNG
  capture désormais aussi les tuiles chiffres.

**Technique** — APP_VERSION 2.2.3. Tests : 237 vérifications Python au
vert ; 33 jsdom (fiche terrain), 16 (menus et filtrage UP selon ATX),
11 (tableau de bord graphique).
