# API – Lieux accessibles aux personnes en situation de handicap
Projet tutoré – partie **Back-end / API**

## Technologies
Python + Flask, base **SQLite**, réponses en JSON.

## Choix de la base : SQLite
- Rien à installer (inclus dans Python), la base est un simple fichier `accessibilite.db`.
- Largement suffisant pour notre volume de lieux (2 411 établissements pour Montpellier : l'import prend moins d'une seconde)
  et pour un site qui fait surtout de la lecture (recherche).
- MySQL serait utile seulement si le site était mis en ligne avec beaucoup d'ajouts simultanés.
  Dans ce cas, le passage demanderait surtout de changer `connexion()` dans `database.py`
  et `AUTOINCREMENT` → `AUTO_INCREMENT` dans `schema.sql`.

## Base de données
Script de création : `schema.sql` ; données de test : `seed.sql` ; référentiel des critères : `referentiel.py`.
**La base se met à jour toute seule au démarrage** (`database.py`, migration idempotente) : une ancienne
`accessibilite.db` est complétée sans perdre de données, et on peut relancer autant de fois qu'on veut.

| Table | Rôle |
|---|---|
| `categorie`, `handicap` | listes de référence (inchangées) |
| `critere` | **33 critères** du référentiel final : `code` (M01…C06), `libelle`, famille (`id_handicap`), `type_reponse` (`booleen` ou `descriptif`) |
| `lieu` | établissements (inchangée) |
| `lieu_critere` | réponse d'un lieu pour un critère : `valeur` (oui / non / inconnu), `valeur_source`, `precision`, `description`, `information_complementaire`, `source`, `date_maj`, `id_contribution` |
| `lieu_information` | informations générales validées sur un lieu (`information_generale` d'une contribution) |
| `utilisateur` | comptes (`role` : `utilisateur` ou `moderateur`) |
| `contribution` | une demande : `type_contribution`, `id_lieu` (peut être vide pour un futur ajout de lieu), `motif`, `utilisateur_id`, `source_declaree`, `statut`, `message_precision`, `date_contribution`, `information_generale`, `nom_propose`, `adresse_proposee`, `ville_proposee`, `categorie_proposee` |
| `contribution_criteres` | les lignes d'une contribution : `id_contribution`, `id_critere`, `valeur_actuelle`, `valeur_proposee`, `description_proposee`, `information_complementaire` |
| `contribution_echanges` | historique des demandes de précision / réponses / décisions |

### Référentiel : 33 critères
Moteur 13 (M01–M13), Visuel 8 (V01–V08), Auditif 7 (A01–A07), Cognitif 5 (C01, C02, C03, C04, C06).
Les 17 critères qui existaient déjà gardent leur identifiant (le front et les données ne bougent pas) et sont rattachés
à leur code ; les autres sont ajoutés. Les anciens critères hors référentiel (« Signalétique en braille »,
« Pictogrammes / FALC », « Entrée spécifique PMR ») sont conservés sans code, rien n'est supprimé.
**7 critères descriptifs** : M04, M07, M08, M09, M10, A07, V06 (la mesure ou la description est gardée dans `precision`).

### Règles de stockage d'une réponse (`lieu_critere`)
- `valeur` : `oui`, `non` ou `inconnu`. Une absence n'est **jamais** transformée en `non`.
- Acceslibre : `t` → oui, `f` → non, cellule vide → inconnu (`valeur_source` = `""`), champ absent du fichier →
  inconnu (`valeur_source` = NULL). Les deux se montrent « inconnu » mais restent distinguables dans la base.
- M07 (largeur), M08 (type de porte), M09 (marches) : aucun seuil défini, donc `valeur` reste NULL (« non calculée »)
  et la mesure est dans `precision` (ex. « 90 cm »).
- Chaque réponse a une `source` (`Acceslibre`, `Contribution`, `Saisie manuelle`, `Données de test`) et une `date_maj`.

### Statistiques (à venir) : ce que la base prépare
Rien n'est calculé pour l'instant, mais tout se déduit de `lieu_critere` à la demande :
- un critère est **renseigné** si `valeur` vaut oui/non, ou si une mesure/description exploitable existe (`est_renseignee()`
  dans `conversion_acceslibre.py`) ; `inconnu` = non renseigné ;
- les 4 taux de complétude par famille : dénominateurs fixes 13 / 8 / 7 / 5 (`critere.code IS NOT NULL` + famille) ;
- moyenne par ville : jointure avec `lieu.ville` ; répartition oui/non/inconnu : `GROUP BY` sur `critere`;
- seules les données **validées** comptent : une contribution non validée n'écrit jamais dans `lieu_critere`.
`test_migration_import.py` (classe `TestCompatibiliteStatistiques`) vérifie ces requêtes.

## Routes

| Méthode | Route | Rôle | État |
|---|---|---|---|
| GET | `/lieux` | Liste filtrable (ville, catégorie, handicap) et paginée (`?page=`) | Fait |
| GET | `/lieux/{id}` | Détail d'un lieu | Fait |
| POST | `/lieux` | Ajout d'un lieu | Fait |
| GET | `/categories` | Liste des catégories : `{"total": n, "categories": [...]}` | Fait |
| GET | `/handicaps` | Liste des types de handicap : `{"total": n, "handicaps": [...]}` | Fait |
| POST | `/auth/inscription` | Créer un compte (`pseudo`, `email`, `mot_de_passe`) → `201` + jeton | Fait |
| POST | `/auth/connexion` | Se connecter (`email` ou `pseudo`, `mot_de_passe`) → jeton | Fait |
| GET | `/auth/moi` | Compte connecté | Fait |
| POST | `/lieux/{id}/contributions` | Proposer des modifications sur un lieu (connecté) → `201`, statut `en_attente` | Fait |
| POST | `/contributions` | Idem, avec `id_lieu` dans le corps | Fait |
| GET | `/mes-contributions` | Mes contributions (connecté) | Fait |
| GET | `/contributions` | Liste, filtre `?statut=`, pagination (modérateur) | Fait |
| GET | `/contributions/{id}` | Détail + lignes + historique (auteur ou modérateur) | Fait |
| POST | `/contributions/{id}/valider` · `/refuser` · `/demander-precisions` (modérateur) · `/repondre` (auteur) | Modération | Fait |

Exemples :
```
/lieux                                                   → tous les lieux, page 1
/lieux?page=2                                            → page 2
/lieux?ville=Montpellier                                 → lieux de Montpellier
/lieux?handicap=Auditif                                  → lieux avec des critères pour le handicap auditif
/lieux?ville=Montpellier&categorie=Pharmacie&handicap=Moteur&page=2   → filtres combinés + page 2
/lieux/1                                                 → détail du lieu n°1 (avec ses critères et sa source)
```
Les filtres ne tiennent pas compte des majuscules / minuscules.
Le filtre `handicap` ne retient que les lieux où au moins un critère de la famille vaut `oui`.

**Compatibilité avec le front** : les routes, paramètres, filtres, pagination et le format de `GET /lieux` ne changent pas.
Dans `GET /lieux/{id}`, `criteres` garde les mêmes 4 clés (`id_critere`, `libelle`, `handicap`, `precision`) et ne liste que
les critères à `oui` ; deux champs sont **ajoutés** : `reponses` (les 33 critères avec valeur, précision, source, date, `renseigne`)
et `informations_complementaires`.

CORS : le front lancé avec Live Server (`http://127.0.0.1:5500` ou `http://localhost:5500`) peut appeler l'API (réglage repris de la version déjà sur `dev`).

### Pagination
`GET /lieux` renvoie **20 lieux par page** (`LIEUX_PAR_PAGE` dans `config.py`). Sans `?page=`, c'est la page 1.
```json
{ "total": 110, "page": 1, "pages": 6, "par_page": 20, "lieux": [ ... ] }
```
`total` = nombre de lieux qui correspondent aux filtres (toutes pages confondues). Les lieux sont triés par nom,
puis par id, donc un lieu n'apparaît jamais sur deux pages. Aucun résultat : `total: 0`, `pages: 0`, `lieux: []`.

### Ajout d'un lieu (`POST /lieux`, corps JSON)
```json
{
  "nom": "Médiathèque Jean Macé", "adresse": "3 rue Jean Macé",
  "ville": "Lyon", "code_postal": "69007", "categorie": "Loisirs",
  "latitude": 45.75, "longitude": 4.84, "description": "facultatif",
  "criteres": [{"id_critere": 1, "precision": "Entrée côté parking"}, 7]
}
```
Obligatoires : `nom`, `adresse`, `ville`, `code_postal` (5 chiffres), `categorie` (catégorie existante).
Réponse `201` avec le lieu créé.

## Comptes et contributions

### Compte
`POST /auth/inscription` puis `POST /auth/connexion` renvoient un **jeton** à envoyer ensuite dans l'en-tête
`Authorization: Bearer <jeton>` (valable 7 jours). Mots de passe hachés (werkzeug), jeton signé avec `SECRET_KEY`
(variable d'environnement : à définir en production, sinon une clé de développement est utilisée).
Sans jeton valide : `401`. Rôle insuffisant : `403`.
Pour donner le rôle modérateur (jamais possible par l'API) :
```bash
python gestion_utilisateurs.py                  # liste les comptes
python gestion_utilisateurs.py moderateur awa   # pseudo ou e-mail
python gestion_utilisateurs.py utilisateur awa  # retire le rôle
```

### Proposer une contribution (`POST /lieux/{id}/contributions`)
```json
{
  "motif": "complement",
  "source_declaree": "Visite sur place",
  "information_generale": "Entrée par la cour",
  "criteres": [
    {"id_critere": 2, "valeur_proposee": "oui", "information_complementaire": "Vu le 12/12"},
    {"code": "M07", "description_proposee": "92 cm"}
  ]
}
```
- `motif` : `erreur` (valeur facultative) ou `complement` (`valeur_proposee` obligatoire, sauf pour un critère descriptif
  où une `description_proposee` suffit). `valeur_proposee` : uniquement `oui`, `non` ou `inconnu`.
- Le lieu et chaque critère doivent exister (404 pour le lieu). Un critère se désigne par `id_critere` ou `code`.
- Le **statut `en_attente` est imposé par le serveur** (le client ne peut pas le choisir). `valeur_actuelle` est relevée par le serveur.
- Tout est enregistré en une seule transaction (contribution + lignes), sinon rien. Toutes les erreurs de validation sont
  renvoyées d'un coup : `400 {"erreur": "...", "champs": {"criteres[0]": "...", ...}}`.
- `description_proposee`, `information_complementaire` (par critère) et `information_generale` (sur le lieu) restent séparées.
- `type_contribution: "ajout_lieu"` répond `400` (pas encore disponible).

### Circuit de modération
Statuts : `en_attente` → `validee` | `refusee` | `a_preciser` ; `a_preciser` → (réponse de l'auteur) `en_attente`.
- `valider` (depuis `en_attente`) : **seule étape qui écrit dans `lieu_critere`**, avec `source = "Contribution"`, `date_maj`
  et `id_contribution` ; `information_generale` va dans `lieu_information`.
- `refuser` (depuis `en_attente` ou `a_preciser`) ; `demander-precisions` (message dans le corps) ; `repondre` (auteur seulement, `409` si la
  contribution n'est pas à préciser). Chaque échange est conservé dans `contribution_echanges`.

## Gestion des erreurs
Toutes les erreurs sont renvoyées en JSON : `{"erreur": "message"}` (jamais de page HTML).

| Cas | Code | Exemple |
|---|---|---|
| Lieu introuvable | 404 | `/lieux/999` |
| Page inexistante | 404 | `/lieux?page=500` (la réponse donne le nombre de pages) |
| Route inconnue | 404 | `/nimportequoi` |
| Identifiant invalide | 400 | `/lieux/abc` |
| Filtre invalide (filtre inconnu) | 400 | `/lieux?couleur=bleu` |
| Filtre invalide (valeur inconnue) | 400 | `/lieux?handicap=Mental` (la réponse donne les valeurs possibles) |
| Filtre invalide (vide) | 400 | `/lieux?ville=` |
| Page invalide | 400 | `/lieux?page=0`, `/lieux?page=abc` |
| Données invalides (ajout de lieu, contribution, compte) | 400 | détail par champ dans `champs` |
| Non connecté / jeton invalide | 401 | `GET /mes-contributions` sans jeton |
| Droits insuffisants | 403 | modération sans être modérateur |
| Action impossible dans l'état actuel | 409 | valider une contribution déjà traitée |
| Méthode non autorisée | 405 | `DELETE /lieux` |
| Erreur interne | 500 | message générique (le détail est dans la console du serveur) |

## Données réelles : import Acceslibre
`import_acceslibre.py` remplit la base avec de vrais lieux (source : Acceslibre).

**Option 1 – fichier open data (sans clé)** : fichier `.xlsx` ou `.csv` aux colonnes Acceslibre
(ex. `Ville_Montpellier.xlsx`, ou le CSV « Accessibilité des ERP » de https://www.data.gouv.fr/datasets/acceslibre/) :
```bash
python import_acceslibre.py --fichier Ville_Montpellier.xlsx
python import_acceslibre.py --fichier acceslibre.csv --ville Paris --max 500
```
**Option 2 – API (clé à demander sur https://acceslibre.beta.gouv.fr/api/docs/)** :
```bash
export ACCESLIBRE_API_KEY="votre_cle"      # Windows : set ACCESLIBRE_API_KEY=votre_cle
python import_acceslibre.py --api --ville Lyon --max 200
```
- Tous les lieux sont importés (`--max` : limite facultative ; `--ignorer-sans-critere` : ne garder que les lieux
  avec au moins un critère d'accessibilité renseigné).
- **Relancer l'import met à jour les lieux au lieu de les dupliquer** (l'uuid Acceslibre sert d'identifiant).
- Pour chaque lieu, les **33 critères** sont écrits (valeur oui/non/inconnu, `valeur_source`, mesure dans `precision`,
  `source = Acceslibre`, `date_maj` = date de l'import). Voir « Règles de stockage » plus haut.
- **L'import n'écrase jamais** une réponse validée par contribution (`source = Contribution`), ni les `description` /
  `information_complementaire`, et ne supprime plus rien dans `lieu_critere`.
- La base livrée dans le dépôt n'est pas modifiée par ce travail : après la mise à jour du code, relancer
  `python import_acceslibre.py --fichier Ville_Montpellier.xlsx` pour avoir les 33 critères par lieu.
- L'import se fait en une seule transaction : en cas d'erreur, rien n'est importé à moitié.

Résultat avec `Ville_Montpellier.xlsx` :
```
1er import      : 2 411 ajoutés, 0 mis à jour
2e import       : 0 ajouté, 2 411 mis à jour  → 2 411 lieux Acceslibre en base, aucun doublon d'identifiant
```
Remarque : 3 établissements apparaissent deux fois dans le fichier d'origine avec deux uuid différents
(deux fiches Acceslibre distinctes : même nom et même adresse). Ils sont conservés tels quels.

## Vérifier toutes les routes
```bash
python -m pytest -q          # ou : python test_api.py, python test_contributions.py, python test_migration_import.py
```
- `test_api.py` (40 tests) : routes existantes, CORS, filtres, pagination, erreurs 400 / 404 / 405 — **inchangés** dans leur contenu.
- `test_contributions.py` (33 tests) : comptes, création de contribution, validations, modération, 401 / 403 / 409.
- `test_migration_import.py` (34 tests) : migration d'une ancienne base sans perte, 33 critères, conversion Acceslibre,
  import sans doublon ni écrasement, compatibilité avec les statistiques.
Les tests travaillent sur des copies temporaires de la base (la vraie base n'est pas modifiée).

## Sources
- **Acceslibre** – https://acceslibre.beta.gouv.fr — données sous Licence Ouverte / Etalab 2.0
  (réutilisation libre en citant la source : chaque lieu importé garde un lien vers sa fiche).
- Jeu de données open data : https://www.data.gouv.fr/datasets/acceslibre/
- Schéma des données Acceslibre : https://schema.data.gouv.fr/MTES-MCT/acceslibre-schema/
- Documentation de l'API Acceslibre : https://acceslibre.beta.gouv.fr/api/docs/
  et code source https://github.com/MTES-MCT/acceslibre

## Lancer le projet
```bash
pip install -r requirements.txt
python import_acceslibre.py --fichier Ville_Montpellier.xlsx     # une fois, pour avoir les vrais lieux
python app.py
```
Puis ouvrir http://127.0.0.1:5000/lieux
(la base `accessibilite.db` est créée automatiquement, avec 4 lieux d'exemple « Données de test » à Paris et Lyon).

## Organisation du code
```
app.py                 # point d'entrée : crée l'application et branche les routes
config.py              # réglages : chemin de la base, nombre de lieux par page
database.py            # connexion SQLite, création des tables, migration
erreurs.py             # erreurs 400 / 404 / 405 / 500 renvoyées en JSON
routes/
  lieux.py             # les 3 routes /lieux : lit la requête, renvoie le JSON
  references.py        # les routes /categories et /handicaps
  auth.py              # /auth/inscription, /auth/connexion, /auth/moi
  contributions.py     # contributions et modération
services/
  lieux.py             # la logique : recherche + pagination, détail, ajout (requêtes SQL)
  references.py        # listes des catégories et des handicaps
  auth.py              # comptes, jetons
  contributions.py     # création, lecture, modération des contributions
securite.py            # protections de routes (401 / 403)
referentiel.py         # les 33 critères et leurs familles
conversion_acceslibre.py  # règles de conversion Acceslibre -> oui / non / inconnu
import_acceslibre.py   # import des données réelles Acceslibre (.xlsx, .csv ou API)
gestion_utilisateurs.py   # donner / retirer le rôle modérateur
outils_tests.py        # copie temporaire de la base pour les tests
test_api.py, test_contributions.py, test_migration_import.py
schema.sql             # création des tables
seed.sql               # données de test
requirements.txt
```