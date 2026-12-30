# Accessi'Lieux
[Version française](README.md)

Accessi'Lieux is a website that lists places accessible to people with disabilities. You can search by city, category and type of disability: motor, visual, hearing or cognitive. Each place shows its accessibility criteria, such as a disabled parking space or a step-free entrance. The data comes from Acceslibre, a French public database. Users will be able to suggest corrections, which moderators will approve.

> School project built by a team of 6. This repository is Yanis Ameziane's personal copy, used to work on the DevOps side:
> automated tests and Docker. The Linux server setup lives in another repository: [serveur-linux](https://github.com/yanis-ameziane/serveur-linux).

Yanis works on the back end (database and API) with another student.

## How it works
```mermaid
flowchart LR
  B[Browser] -->|port 5500| S[Website: nginx]
  B -->|port 5000| A[API: Flask]
  A --> D[(SQLite database)]
```
This diagram shows the Docker version. On every pull request, GitHub Actions runs the tests and checks that everything starts.

## Run with Docker
```bash
docker compose up --build          # API on port 5000, website on port 5500
docker compose logs -f api         # API logs
docker compose down                # stop everything (the database is kept)
```

## Run without Docker
```bash
cd Backend
pip install -r requirements.txt
python app.py                      # API: http://127.0.0.1:5000/lieux
```
In a second terminal:
```bash
cd frontend
python -m http.server 5500         # website: http://127.0.0.1:5500
```

## Tests
```bash
cd Backend
python -m unittest                 # 107 tests
```

## Stack
- Website: HTML, CSS, JavaScript
- API: Python, Flask
- Database: SQLite
- DevOps: GitHub Actions, Docker, Docker Compose

Code comments and commit messages are in French. Data: [Acceslibre](https://acceslibre.beta.gouv.fr) (Licence Ouverte / Etalab 2.0).
