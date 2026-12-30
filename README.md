# Accessi'Lieux
**Projet tutoré : handicap, accessibilité, lieux**

[English version](README.en.md)

Accessi'Lieux est un site qui recense des lieux accessibles aux personnes en situation de handicap. On peut chercher par ville, catégorie et type de handicap : moteur, visuel, auditif ou cognitif. Pour chaque lieu, il affiche les critères d'accessibilité, par exemple une place de parking PMR ou une entrée de plain-pied. Les données viennent d'Acceslibre, une base publique. Les utilisateurs pourront proposer des corrections, que des modérateurs valideront.

> Projet de groupe réalisé à 6 (voir l'équipe plus bas). Ce dépôt est une copie personnelle de Yanis Ameziane
> pour travailler la partie DevOps : tests automatiques et Docker. L'installation sur un serveur Linux
> est dans un autre dépôt : [serveur-linux](https://github.com/yanis-ameziane/serveur-linux).

## Comment ça marche
```mermaid
flowchart LR
  N[Navigateur] -->|port 5500| S[Site : nginx]
  N -->|port 5000| A[API : Flask]
  A --> B[(Base SQLite)]
```
Ce schéma montre la version Docker. À chaque pull request, GitHub Actions lance les tests et vérifie que l'ensemble démarre.

## Lancer le projet
```bash
cd Backend
pip install -r requirements.txt
python app.py                      # API : http://127.0.0.1:5000/lieux
```
Dans un deuxième terminal :
```bash
cd frontend
python -m http.server 5500         # site : http://127.0.0.1:5500
```
Sous Windows, `LANCER.bat` fait les deux. Les données viennent d'[Acceslibre](https://acceslibre.beta.gouv.fr) (Licence Ouverte / Etalab 2.0).

## Avec Docker
```bash
docker compose up --build          # API sur le port 5000, site sur le port 5500
docker compose logs -f api         # voir les logs de l'API
docker compose down                # tout arrêter (la base est gardée)
```

## Tests
```bash
cd Backend
python -m unittest                 # 107 tests
```
GitHub Actions lance ces tests à chaque pull request (`.github/workflows/tests.yml`).

## Objectifs
- Trouver un lieu accessible plus rapidement et plus simplement que sur les sites existants
- Prendre en compte plusieurs types de handicap (interface adaptée)
- Étudier un système collaboratif (ajout et précisions de lieux par les utilisateurs)

## Équipe
| Rôle | Responsabilité |
|---|---|
| Chef de projet / Git : Awa | GitHub, règles de travail, planning, validation des pull requests |
| Étude / documentation / tests: Fériel  | Comparatif des sites, documentation, tests |
| UX / accessibilité: David  | Maquettes, adaptations par handicap, vérification RGAA/WCAG |
| Back-end / API: Yanis /Awa  | Base de données, API et endpoints |
| Front-end : Daniela| Pages, recherche, filtres, carte |

## Stack technique
- Site : HTML, CSS, JavaScript
- API : Python, Flask
- Base de données : SQLite
- Tests : `unittest`, 107 tests
- DevOps : GitHub Actions, Docker, Docker Compose

## Organisation du dépôt de l'équipe
- `main` : version stable
- `dev` : assemblage du travail de l'équipe
- `nom de la fonctionnalité` : une branche par fonctionnalité

## Règles de travail de l'équipe
1. Ne jamais travailler directement sur `main` ni sur `dev`
2. Créer une branche `nom de la fonctionnalité` depuis `dev`
3. Faire des commits avec des messages clairs (ex. : « Ajout de la barre de recherche »)
4. Ouvrir une pull request vers `dev`, relue par un autre membre avant d'être fusionnée

