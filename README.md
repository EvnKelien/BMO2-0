# 🚜 BMO 2.0

Application locale de gestion d'un parc d'engins : inventaire, compteurs horaires
et suivi des interventions. Interface web simple, utilisable depuis votre navigateur,
données stockées dans un seul fichier (`bmo2.db`) sur votre PC.

La structure reprend celle de votre base Access **BMO.accdb** (tables et jointures)
et ajoute le **suivi des interventions**.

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

> La deuxième fois, ça démarre en quelques secondes.

## 2. Mode réseau : plusieurs utilisateurs (recommandé)

Un seul PC fait tourner l'application (le « PC serveur ») ; les autres
utilisateurs ouvrent simplement l'adresse dans leur navigateur, **sans rien
installer** chez eux.

1. **Sur le PC serveur** : double-cliquez sur `Lancer_Serveur_BMO.bat`.
   - La fenêtre affiche les adresses IP : donnez-la aux utilisateurs
     (format : `http://ADRESSE:5000`).
   - Au premier lancement, acceptez l'autorisation réseau Windows
     (« Autoriser l'accès », réseaux privés).
   - Laissez cette fenêtre ouverte : c'est le serveur de l'application.
2. **Sur les PC utilisateurs** : ouvrez `Ouvrir_BMO_Serveur.bat`
   (après avoir modifié dedans l'adresse du PC serveur, une seule fois),
   ou tapez directement l'adresse dans le navigateur.

💡 Installez le dossier sur le **disque local** du PC serveur (ex.
`Documents\BMO2-0`) : la base de données est sollicitée à chaque clic,
un disque local est bien plus rapide et fiable qu'un partage réseau.

⚠️ Tant que la fenêtre serveur est ouverte, tout le monde peut consulter et
modifier les données (pas encore de comptes utilisateurs ni de mots de passe).

## 3. Utilisation au quotidien

| Pour... | Faire |
|---|---|
| Ajouter un engin | Page **Engins** → bouton « + Ajouter un engin » |
| Voir la fiche d'un engin | Page **Engins** → cliquez sur le n° ou la marque |
| Enregistrer un relevé de compteur horaire | Fiche de l'engin → « Ajouter un relevé de compteur » |
| Enregistrer une intervention (révision, panne...) | Fiche de l'engin → « Ajouter une intervention » |
| Changer le statut d'un engin (panne, maintenance...) | Fiche de l'engin → « Changer le statut » (l'historique est conservé automatiquement) |
| Rechercher / filtrer le parc | Page **Engins** → barre de recherche et filtres |
| Voir toutes les interventions | Page **Interventions** (avec filtres par type et dates) |
| Gérer les listes (agences, unités, familles...) | Page **Référentiels** |
| Exporter vers Excel | En haut de chaque page : « Export Engins (CSV) » ou « Interventions (CSV) » |

## 4. Sauvegarde

Toutes vos données sont dans le fichier **`bmo2.db`**, à côté de l'application.
Copiez-le de temps en temps sur une clé USB ou un emplacement réseau :
c'est votre sauvegarde complète.

## 5. Import de vos données (Excel)

1. Dans la barre du haut, ouvrez **Import Excel**.
2. Choisissez votre fichier `.xlsx` (un onglet = une table : BMO, UNITE, ATX,
   HCO, FAMILLE...) et cliquez sur **Lancer l'import**.
3. Les données remplacent celles de la base (une sauvegarde
   `bmo2.db.avant-import` est créée automatiquement).

⚠️ La colonne `USR_MDP` (mots de passe) n'est jamais importée.

## 6. Structure des données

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

## 7. Démarrage manuel (sans le .bat)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Puis ouvrez http://127.0.0.1:5000
