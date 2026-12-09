# Rapport d'audit — BMO 2.0 version 2.0.0

Audit réalisé avant la version majeure 2.0.0 (demande utilisateur : audit
sécurité OWASP + robustesse + optimisation, sans aucune régression
fonctionnelle). Les correctifs S1–S11, R1–R6 et P1–P4 ont été validés par
l'utilisateur (« C'est OK je te valide tout ») avant implémentation.

**Contraintes respectées :** cahier des charges initial intact (règles
obligatoires VBA `ValidateFormRequired` conservées à l'identique) ; aucune
régression fonctionnelle (les 7 suites de tests des versions 1.9 → 1.13
repassent toutes + 51 nouvelles assertions) ; aucune donnée à saisir pour la
migration.

---

## 1. Audit de sécurité (OWASP)

| Réf | Point | Criticité | Correctif | Statut |
|-----|-------|-----------|-----------|--------|
| S1 | XSS stockée : textes des marqueurs de carte (CP, détail familles) réinjectés en HTML dans la page d'accueil | Élevée | Échappement HTML côté serveur (`html.escape`) avant envoi | **Corrigé** |
| S2 | Clé de session en dur dans le code | Moyenne | Clé générée et stockée hors du dépôt (`%LOCALAPPDATA%\BMO 2.0\secret.txt`), surcharge par `BMO_SECRET_KEY` | **Corrigé** |
| S3 | Absence de protection CSRF sur les POST (dont /quitter) | Moyenne | Rejet (403) de tout POST dont `Origin`/`Referer` vient d'un autre site ; cookie `SameSite=Lax` | **Corrigé** |
| S4 | Injection de formule CSV (cellules commençant par = + - @) à l'ouverture des exports dans Excel | Moyenne | Préfixe apostrophe sur ces cellules | **Corrigé** |
| S5 | Conversions `float()`/`int()` non protégées → page d'erreur technique (500) sur saisie non numérique | Moyenne | Conversions sécurisées + message clair à l'utilisateur | **Corrigé** |
| S6 | Import Excel sans limite de taille | Moyenne | `MAX_CONTENT_LENGTH` = 50 Mo + message dédié | **Corrigé** |
| S7 | En-têtes de sécurité absents | Faible | nosniff, X-Frame-Options DENY, Referrer-Policy, CSP (self + unpkg + tuiles OSM) | **Corrigé** |
| S8 | Géocodage : CP non validé + réponse HTTP non bornée | Faible | CP obligatoirement 5 chiffres, lecture limitée à 64 Ko | **Corrigé** |
| S9 | Variable `BMO_USER` permet de usurper une identité si définie sur le poste | Faible | Prise en compte seulement si `BMO_PERMETTRE_SURCHARGE=1` (tests/dev) | **Corrigé** |
| S10 | Détail d'exception exposé dans le message d'échec d'import | Faible | Message générique à l'écran, détail dans `journal.txt` | **Corrigé** |
| S11 | Dépendances non épinglées | Faible | `flask==3.1.3`, `openpyxl==3.1.5` (aucune CVE connue à date, vérifié avec pip-audit) | **Corrigé** |
| S12 | Journalisation | — | Aucune donnée sensible dans les logs ; identifiants techniques dans journal.txt uniquement | **Accepté en l'état** |
| S13 | Limitation de débit (rate limiting) | — | Sans objet : serveur local lié à 127.0.0.1, non exposé au réseau | **Accepté (N/A)** |

### Points conformes constatés (aucun changement nécessaire)

- Requêtes SQL **paramétrées** partout ; les noms de tables/colonnes proviennent
  uniquement des constantes internes (jamais de la saisie utilisateur).
- Contrôles d'accès systématiques : `exiger_admin()`, filtre ATX par
  requête, `ligne_engin()` renvoie 404 hors périmètre de l'utilisateur
  (IDOR couvert) ; fiche « Sortie » verrouillée pour les non-admins.
- Aucun `|safe` ni `Markup` dans les templates ; Jinja2 auto-échappé.
- Aucun mot de passe stocké ni importé (colonne `USR_MDP` jamais importée).
- Aucun secret dans le dépôt après S2 (scan effectué).
- Import Excel : extension contrôlée, fichier temporaire supprimé.

### Points non applicables (documentés, avec justification)

- **TLS/HSTS/cookies Secure** : le serveur n'écoute que sur `127.0.0.1`
  (poste local) ; le trafic ne quitte jamais le poste. Le HTTPS est assuré
  par l'infrastructure ONF pour l'accès au partage réseau (SMB).
- **Chiffrement au repos** : la base vit sur l'infrastructure ONF
  (partage réseau sécurisé) ; le chiffrement disque relève de cette
  infrastructure, pas de l'application.

---

## 2. Audit de robustesse

| Réf | Point | Correctif / décision | Statut |
|-----|-------|----------------------|--------|
| R1 | Sauvegarde quotidienne = copie de fichier brute, potentiellement incohérente si la base change pendant la copie | Sauvegarde via l'API `backup()` de SQLite, repli copie simple | **Corrigé** |
| R2 | Échec réseau du géocodage mis en cache définitivement (carte figée après une coupure Internet) | Colonne `DATE_ECHEC` : CP inconnu = permanent, échec réseau = retest après 24 h | **Corrigé** |
| R3 | Seul « database is locked » affichait la page « base occupée » | Page 503 élargie : « unable to open », « disk I/O » | **Corrigé** |
| R4 | Doubles soumissions possibles (double-clic, rechargement) → enregistrements en double | Jeton serveur à usage unique + bouton désactivé à l'envoi (création d'engin, relevés, interventions) | **Corrigé** (option validée par l'utilisateur) |
| R5 | Dates acceptées sans contrôle de format | Validation AAAA-MM-JJ partout (engin, relevés, interventions, sortie) | **Corrigé** |
| R6 | Aucun bornage numérique | Bornes : valeur d'achat 0–10 M, compteur 0–100 000, année 1950–2100, coût 0–1 M, heures 0–10 000 | **Corrigé** (option validée par l'utilisateur) |
| R7 | Concurrence « dernier écrit gagne » sur une même fiche | Comportement inchangé : la base est multi-utilisateurs avec attente 30 s ; le vrai conflit simultané sur la même fiche reste rare | **Accepté** (justification : usage réel, faible probabilité, complexité d'un verrou d'édition non justifiée) |
| R8 | Très gros imports : délai du navigateur (≈3 min) | Inchangé : l'import continue côté serveur même si le navigateur abandonne | **Accepté** (justification : import ponctuel admin ; message et sauvegarde `avant-import` limitent l'impact) |

---

## 3. Optimisations (Phase 3)

Mesures sur une base synthétique de 2 000 engins / 10 000 relevés
(3 itérations, meilleur temps) :

| Mesure | Avant | Après | Gain | Cause |
|--------|-------|-------|------|-------|
| Page d'accueil (1er affichage, cache carte vide) | **88 875 ms** | **54 ms** | ~1600× | P3 : géocodage passé en tâche de fond (avant : 455 appels HTTP synchrones) |
| Page d'accueil (cache chaud) | ~89 s au 1er appel puis lent | 52 ms | — | P3 + P2 |
| Liste des engins `/engins` | 1 195 ms | 81 ms | ~15× | P2 : index |
| Fiche engin `/engins/1` | 1 185 ms | 5 ms | ~237× | P1 + P2 |
| `ligne_engin` ×10 | 1 165 ms (~116 ms/appel) | 3,1 ms (~0,3 ms/appel) | ~375× | P1 : requête directe `WHERE ID = ?` |

- **P1** — `ligne_engin` : requête directe par identifiant (le filtre ATX et
  toutes les colonnes jointes sont conservés).
- **P2** — 7 index créés automatiquement : `HCO(BMO_ID)`,
  `INTERVENTION(BMO_ID)`, `T_BMO_HISTO_STATUT(BMO_ID)`, `BMO_PJ(BMO_ID)`,
  `BMO(UNI_ID)`, `BMO(FAM_ID)`, `BMO(STA_ID)`.
- **P3** — carte non bloquante : la page s'affiche immédiatement, les code
  postaux inconnus sont résolus par une tâche de fond (un CP à la fois) et la
  carte se complète automatiquement ; endpoint JSON `/carte/marqueurs`.
- **P4** — code mort supprimé (`functools.wraps` inutilisé) ; pyflakes propre
  sur `app.py`, `database.py`, `import_excel.py` (les imports de `flask`/`openpyxl`
  dans le lanceur sont un contrôle volontaire des dépendances).

---

## 4. Validation avant livraison (Phase 4)

- **Tests** : 8 suites exécutées, toutes vertes :
  - suites existantes 1.9→1.13 (7 lots, 5 lots, corrections, tgp2, v1.11 : 22
    assertions, v1.12 : 16, v1.13 : 7) — adaptées uniquement aux nouvelles
    protections (jeton anti-doublon, géocodage asynchrone) ;
  - nouvelle suite v2.0.0 : **51 assertions** couvrant S1–S11, R1–R6, P1–P3
    (dont tests d'échec : CSRF refusé, valeur non numérique, hors bornes,
    date invalide, rejet de jeton rejoué, CP invalide sans appel réseau).
- **Absence de régression** : toutes les fonctions existantes conservent le
  même comportement observable — mêmes pages, mêmes messages, mêmes règles
  obligatoires VBA, même circuit de validation, mêmes exports (seules
  différences visibles, voulues et validées : en-têtes de sécurité ajoutés,
  rejet des POST cross-origin, messages d'erreur plus clairs, carte qui se
  complète en arrière-plan au lieu de bloquer, boutons désactivés après envoi).
- **Secrets** : aucun secret dans le dépôt (la clé de session historique en
  dur a été supprimée ; la nouvelle est générée par poste hors du dossier
  partagé).

## 5. Variables d'environnement

Voir [.env.example](.env.example). Aucune n'est obligatoire :

- `BMO_SECRET_KEY` : clé de session personnalisée (sinon générée et stockée
  dans `%LOCALAPPDATA%\BMO 2.0\secret.txt`).
- `BMO_PERMETTRE_SURCHARGE` : `1` pour permettre la surcharge d'identité par
  `BMO_USER` (tests/développement uniquement ; ne pas définir en production).

## 6. Migration / déploiement

1. Recopier le dossier de l'application dans le partage (remplacer l'ancien).
2. Au premier démarrage, la base est mise à niveau automatiquement (colonne
   `DATE_ECHEC` + index) : **aucune manipulation manuelle**, aucune perte de
   données.
3. Sur chaque poste : relancer l'application (le lanceur ferme toute ancienne
   instance) ; exécuter `Créer le raccourci.bat` si le raccourci n'existe pas.
4. Les sauvegardes quotidiennes existantes dans `sauvegardes/` restent
   valables.
