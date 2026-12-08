# 🚜 GestiParc

Application locale de gestion d'un parc d'engins : inventaire, compteurs horaires
et suivi des interventions. Interface web simple, utilisable depuis votre navigateur,
données stockées dans un seul fichier (`gestiparc.db`) sur votre PC.

La structure reprend celle de votre base Access **BMO.accdb** (tables et jointures)
et ajoute le **suivi des interventions**.

---

## 1. Installation (une seule fois, 5 minutes)

1. **Installez Python** (gratuit) : https://www.python.org/downloads/
   - Cliquez sur le gros bouton jaune *Download Python 3.x.x*.
   - ⚠️ Sur le premier écran de l'installeur, **cochez impérativement la case
     « Add python.exe to PATH »** en bas, puis cliquez sur *Install Now*.
2. **Copiez le dossier `gestiparc`** sur votre PC, par exemple dans `Documents`.
3. Double-cliquez sur **`Lancer_GestiParc.bat`** :
   - au premier lancement, il prépare l'application tout seul (1 à 2 minutes) ;
   - votre navigateur s'ouvre sur l'application.

> La deuxième fois, ça démarre en quelques secondes.

## 2. Utilisation au quotidien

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

## 3. Sauvegarde

Toutes vos données sont dans le fichier **`gestiparc.db`**, à côté de l'application.
Copiez-le de temps en temps sur une clé USB ou un emplacement réseau :
c'est votre sauvegarde complète.

## 4. Import de vos données Access

Un assistant d'import pourra être ajouté : il suffira d'exporter vos tables
Access au format CSV (clic droit sur la table → *Exporter* → *Fichier texte*).
En attendant, les référentiels se saisissent directement dans la page
**Référentiels**, et les engins dans la page **Engins**.

## 5. Structure des données

Reprise de BMO.accdb :

- `DT`, `ATX`, `UNITE` — directions territoriales, agences, unités
- `FAMILLE`, `SOUS_FAMILLE` — classement des engins
- `BMO` — la fiche centrale de chaque engin
- `HCO` — relevés de compteurs horaires
- `ETAT`, `STATUT`, `VALIDATION`, `BAREME` — états et référentiels
- `T_BMO_HISTO_STATUT` — historique des changements de statut
- `BMO_PJ`, `USER` — pièces jointes (préparé) et utilisateurs

Ajout GestiParc :

- `INTERVENTION` — suivi des interventions par engin (type, date, coût, intervenant)
- `TYPE_INTERVENTION` — types d'intervention

## 6. Démarrage manuel (sans le .bat)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Puis ouvrez http://127.0.0.1:5000
