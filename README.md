# 🚜 BMO 2.0

Application locale de gestion d'un parc d'engins : inventaire, compteurs horaires,
suivi des interventions et **carte de localisation du parc**. Interface web simple,
utilisable depuis votre navigateur, données stockées dans un seul fichier (`bmo2.db`)
sur votre PC.

La structure reprend celle de votre base Access **BMO.accdb** (tables et jointures)
et ajoute le **suivi des interventions** et le **module de déclaration de sinistres**
(incendie sur équipement en forêt, avec pièces jointes et rapport imprimable).

**Version actuelle : 2.0.2** — voir le [journal des versions](CHANGELOG.md) et
le [rapport d'audit](AUDIT_SECURITE.md) (sécurité, robustesse, performance).

---

## 1. Installation (une seule fois, 5 minutes)

1. **Installez Python** (gratuit) : https://www.python.org/downloads/
   - Cliquez sur le gros bouton jaune *Download Python 3.x.x*.
   - ⚠️ Sur le premier écran de l'installeur, **cochez impérativement la case
     « Add python.exe to PATH »** en bas, puis cliquez sur *Install Now*.
2. **Copiez le dossier `BMO2-0`** sur votre PC, par exemple dans `Documents`.
3. Double-cliquez sur **`Lancer_BMO_2.0.bat`** :
   - au premier lancement, il prépare l'application tout seul (1 à 2 minutes) ;
   - votre navigateur s'ouvre sur l'application.
4. **Encore mieux : l'icône « BMO 2.0 »** — double-cliquez une seule fois sur
   **`Créer le raccourci.bat`** (dans le dossier) : un raccourci **BMO 2.0**
   avec l'icône de l'engin est créé sur le Bureau. Ensuite, un clic sur cette
   icône suffit, sans fenêtre noire. Le fichier `BMO 2.0.pyw` du dossier
   fonctionne aussi par double-clic direct.

> La deuxième fois, ça démarre en quelques secondes.

## 2. Plusieurs utilisateurs avec la base sur un partage réseau

La base `bmo2.db` vit dans le dossier partagé. Chaque utilisateur lance
l'application depuis ce dossier sur son propre PC : elle lit et écrit dans
la base unique du partage, et les modifications sont visibles par tous.

**À faire sur le PC de chaque utilisateur :**

1. Installer Python une seule fois ([python.org/downloads](https://www.python.org/downloads/),
   en cochant « Add python.exe to PATH »).
2. Double-cliquer sur `Lancer_BMO_2.0.bat` (ou sur l'icône **BMO 2.0** du
   Bureau, ou sur `BMO 2.0.pyw`) dans le dossier partagé.
   Le premier lancement installe les composants dans le profil Windows de
   l'utilisateur (rien d'autre n'est écrit dans le partage que la base).

**Droits d'accès :** c'est le partage réseau Windows qui décide qui peut
accéder au dossier. Dans l'application, il n'y a pas encore de comptes :
toute personne accédant au dossier peut consulter et modifier.

**Accès simultanés :** si deux personnes enregistrent exactement en même
temps, l'application attend jusqu'à 30 secondes son tour avant d'afficher
un message « base occupée, réessayez » — en pratique, cela reste rare.

**Sauvegarde :** copiez régulièrement `bmo2.db` (une fois par semaine, par
exemple) vers un autre emplacement ; c'est la sauvegarde complète.

💡 Pour un confort optimal, créez sur le bureau un **raccourci** vers
`Lancer_BMO_2.0.bat` du dossier partagé.

## 3. Utilisation au quotidien

| Pour... | Faire |
|---|---|
| Ajouter un engin | Page **Engins** → bouton « + Ajouter un engin » |
| Voir la fiche d'un engin | Page **Engins** → cliquez sur le n° ou la marque |
| Enregistrer un relevé de compteur horaire | Fiche de l'engin → « Ajouter un relevé de compteur » |
| Enregistrer une intervention (révision, panne...) | Fiche de l'engin → « Ajouter une intervention » |
| Changer le statut d'un engin (panne, maintenance...) | Fiche de l'engin → « Changer le statut » (l'historique est conservé automatiquement) |
| Rechercher / filtrer le parc | Page **Engins** → barre de recherche et filtres |
| Retrouver un engin par immatriculation | Page **Engins** → champ « Immat. / n° de série » (tolère les fautes de frappe et les espaces) |
| Voir toutes les interventions | Page **Interventions** (avec filtres par type et dates) |
| Localiser les engins sur une carte | Page d'**accueil** → carte en bas : engins des familles Tracteurs, Chenillards, Engins d'exploitation et Pelles, positionnés par code postal (le clic sur un marqueur ouvre la liste des engins du site, filtrée sur le code postal). Le fond de carte nécessite un accès Internet ; après une coupure ou un premier lancement, les marqueurs apparaissent progressivement (localisation en arrière-plan), sans bloquer la page |
| Fermer l'application | Bouton **« Quitter »** en haut à droite (arrête le serveur local sur ce poste). Relancer le raccourci suffit aussi : toute instance encore ouverte est fermée automatiquement |
| Gérer les listes (agences, unités, familles...) | Page **Référentiels** |
| Exporter vers Excel | En haut de chaque page : « Export Engins (CSV) » ou « Interventions (CSV) » |

## 4. Profils et accès

L'application reconnaît chaque personne par son **identifiant Windows** (elle
compare la session ouverte avec la colonne LDAP de la table USER) :

- **Administrateurs** (tc33703 et lb22918 au départ) : tout est possible —
  supprimer des données, gérer les référentiels, importer la base et régler
  les accès dans la page **Utilisateurs** ;
- **Utilisateurs** : ils consultent et saisissent (engins, relevés,
  interventions) mais ne suppriment rien et ne touchent pas aux
  référentiels ; ils ne voient **que les données de leur ATX**, sauf si un
  administrateur leur donne la visibilité « Toutes les données » dans la page
  **Utilisateurs** ;
- toute personne dont l'identifiant n'est pas dans la table USER se voit
  refuser l'accès.

La sous-famille proposée dans la fiche engin et la recherche dépend de la
famille choisie, et le navigateur s'ouvre automatiquement au lancement.

**Variables d'environnement (optionnelles)** : voir
[.env.example](.env.example) — `BMO_SECRET_KEY` (clé de session, sinon générée
automatiquement par poste) et `BMO_PERMETTRE_SURCHARGE` (tests uniquement,
à ne pas définir en production).

**Circuit de validation** : les champs « Validation » et « Observation de
validation » d'une fiche engin ne sont modifiables que par un administrateur.
Les engins « A corriger » sont signalés par une carte sur l'accueil ; après
correction, l'utilisateur confirme sur la fiche et elle repasse « A valider ».
Une fiche « Validé » modifiée par un utilisateur repasse « A valider », sauf si
la modification ne porte que sur le statut, l'état, le compteur horaire, le
site ou l'unité (affectation).

## 5. Sauvegarde

L'application fait **une sauvegarde automatique chaque jour** : à la première
ouverture de la journée, une copie de la base est placée dans le dossier
`sauvegardes/` (fichier `bmo2_AAAA-MM-JJ.db`) et les copies de plus de 30 jours
sont supprimées. Pour restaurer une donnée perdue, un administrateur recopie la
sauvegarde du jour voulu à la place de `bmo2.db` (application fermée).

Toutes vos données sont dans le fichier **`bmo2.db`**, à côté de l'application.
Copiez-le de temps en temps sur une clé USB ou un emplacement réseau :
c'est votre sauvegarde complète.

## 6. Import de vos données (Excel)

### L'application démarre mais elle est vide

C'est le symptôme d'une base `bmo2.db` absente du dossier (elle ne fait pas
partie du ZIP, seule la base elle-même contient les données) :

1. La page d'accueil affiche un bandeau orange « La base est vide ».
2. Cliquez sur le lien **Importez le fichier « Données BMO.xlsx »**.
3. L'import recrée toutes les données (une sauvegarde `bmo2.db.avant-import`
   est créée automatiquement).

Vérifiez aussi que la base `bmo2.db` se trouve bien **dans le même dossier que
l'application** (le dossier partagé), pas dans un autre répertoire.

À noter : si le fichier `bmo2.db` est absent, l'application en recrée un
automatiquement au démarrage avec **tous les référentiels d'origine** (DT, ATX,
UP, familles, sous-familles, barèmes, états, statuts, validations). Seuls les
engins et leur historique demandent alors un import Excel. La base réelle ne
fait jamais partie du ZIP ni du dépôt GitHub : elle vit uniquement dans le
dossier partagé, pour ne pas écraser les données des utilisateurs lors d'une
mise à jour.

1. Dans la barre du haut, ouvrez **Import Excel**.
2. Choisissez votre fichier `.xlsx` (un onglet = une table : BMO, UNITE, ATX,
   HCO, FAMILLE...) et cliquez sur **Lancer l'import**.
3. Les données remplacent celles de la base (une sauvegarde
   `bmo2.db.avant-import` est créée automatiquement).

⚠️ La colonne `USR_MDP` (mots de passe) n'est jamais importée.

## 7. Structure des données

Reprise de BMO.accdb :

- `DT`, `ATX`, `UNITE` — directions territoriales, agences, unités
- `FAMILLE`, `SOUS_FAMILLE` — classement des engins
- `BMO` — la fiche centrale de chaque engin
- `HCO` — relevés de compteurs horaires
- `ETAT`, `STATUT`, `VALIDATION`, `BAREME` — états et référentiels
- `T_BMO_HISTO_STATUT` — historique des changements de statut
- `BMO_PJ`, `USER` — pièces jointes (préparé) et utilisateurs

Ajout BMO 2.0 :

- `INTERVENTION` — suivi des interventions par engin (type, date, coût, intervenant)
- `TYPE_INTERVENTION` — types d'intervention
- `DROITS` — profils et visibilité par personne (admin, ATX ou tout)

L'historique des versions de l'application est décrit dans le fichier
**[CHANGELOG.md](CHANGELOG.md)**.

## 8. Démarrage manuel (sans le .bat)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Puis ouvrez http://127.0.0.1:5000
