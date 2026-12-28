"""Réglages de l'API (chemin de la base, taille des pages)."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Base SQLite. On peut la changer sans toucher au code : set DB_PATH=autre.db
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "accessibilite.db"))

# Pagination de GET /lieux : nombre de lieux renvoyés par page
LIEUX_PAR_PAGE = 20

# Authentification : clé qui signe les jetons de connexion. EN PRODUCTION : définir SECRET_KEY (variable d'environnement),
# sinon n'importe qui connaissant la clé par défaut pourrait fabriquer un jeton.
SECRET_KEY = os.environ.get("SECRET_KEY", "cle-de-developpement-a-changer")
DUREE_JETON = 7 * 24 * 3600   # un jeton de connexion est valable 7 jours

# Pagination de GET /contributions
CONTRIBUTIONS_PAR_PAGE = 20
