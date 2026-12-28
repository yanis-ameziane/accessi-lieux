"""Accès à la base SQLite : connexion, création des tables, migration."""
import os
import secrets
import sqlite3

from flask import g
from werkzeug.security import generate_password_hash

import config
import referentiel


def _minuscule(texte):
    # La fonction LOWER de SQLite ne gère pas les majuscules accentuées (É, Î...).
    # Celle-ci les gère : on l'utilise pour comparer les filtres sans tenir compte de la casse.
    return texte.casefold() if isinstance(texte, str) else texte


def connexion(chemin=None):
    db = sqlite3.connect(chemin or config.DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.create_function("minuscule", 1, _minuscule, deterministic=True)
    return db


def get_db():
    """Une connexion par requête, fermée automatiquement à la fin (même en cas d'erreur)."""
    if "db" not in g:
        g.db = connexion()
    return g.db


def fermer_db(_erreur=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---------------------------------------------------------------------------
# Migration : met à niveau une base créée avec une version plus ancienne du schéma.
# Toutes les étapes sont idempotentes et ne suppriment aucune donnée.
# ---------------------------------------------------------------------------

def _colonnes(db, table):
    return {r[1] for r in db.execute(f"PRAGMA table_info({table})")}


def migrer(db):
    """Étape 1 (avant schema.sql) : ajoute les colonnes manquantes aux tables déjà existantes."""
    # lieu : origine de chaque lieu
    colonnes = _colonnes(db, "lieu")
    if colonnes and "source" not in colonnes:
        db.execute("ALTER TABLE lieu ADD COLUMN source TEXT NOT NULL DEFAULT 'Saisie manuelle'")
        db.execute("ALTER TABLE lieu ADD COLUMN id_source TEXT")
        db.execute("ALTER TABLE lieu ADD COLUMN url_source TEXT")
        db.execute("UPDATE lieu SET source = 'Données de test'")

    # critere : code stable du référentiel + type de réponse
    colonnes = _colonnes(db, "critere")
    if colonnes and "code" not in colonnes:
        db.execute("ALTER TABLE critere ADD COLUMN code TEXT")
    if colonnes and "type_reponse" not in colonnes:
        db.execute("ALTER TABLE critere ADD COLUMN type_reponse TEXT NOT NULL DEFAULT 'booleen'")

    # lieu_critere : valeur normalisée, valeur d'origine, description, source, date
    colonnes = _colonnes(db, "lieu_critere")
    if colonnes and "valeur" not in colonnes:
        # Les lignes existantes signifient « le critère est présent » -> valeur 'oui'
        db.execute("ALTER TABLE lieu_critere ADD COLUMN valeur TEXT DEFAULT 'oui' "
                   "CHECK (valeur IN ('oui', 'non', 'inconnu') OR valeur IS NULL)")
    for nom, definition in (("valeur_source", "TEXT"), ("description", "TEXT"),
                            ("information_complementaire", "TEXT"), ("id_contribution", "INTEGER")):
        if colonnes and nom not in colonnes:
            db.execute(f"ALTER TABLE lieu_critere ADD COLUMN {nom} {definition}")
    if colonnes and "source" not in colonnes:
        db.execute("ALTER TABLE lieu_critere ADD COLUMN source TEXT NOT NULL DEFAULT 'Acceslibre'")
        # Données déjà en base : même origine que leur lieu (Acceslibre pour les lieux importés)
        db.execute("""UPDATE lieu_critere SET source =
                      COALESCE((SELECT l.source FROM lieu l WHERE l.id_lieu = lieu_critere.id_lieu), 'Acceslibre')""")
    if colonnes and "date_maj" not in colonnes:
        db.execute("ALTER TABLE lieu_critere ADD COLUMN date_maj TEXT")
        db.execute("UPDATE lieu_critere SET date_maj = datetime('now')")  # date d'import par défaut

    # utilisateur : rôle (utilisateur / moderateur)
    colonnes = _colonnes(db, "utilisateur")
    if colonnes and "role" not in colonnes:
        db.execute("ALTER TABLE utilisateur ADD COLUMN role TEXT NOT NULL DEFAULT 'utilisateur'")

    # contribution : l'ancienne table est mise de côté, ses lignes seront reprises après schema.sql
    colonnes = _colonnes(db, "contribution")
    if colonnes and "type_contribution" not in colonnes:
        db.execute("DROP TABLE IF EXISTS contribution_ancienne")
        db.execute("ALTER TABLE contribution RENAME TO contribution_ancienne")


STATUTS = ("en_attente", "a_preciser", "validee", "refusee")


def _statut(ancien):
    ancien = (ancien or "").strip().lower().replace(" ", "_").replace("é", "e")
    return ancien if ancien in STATUTS else "en_attente"


def finaliser_migration(db):
    """Étape 2 (après schema.sql) : reprend les lignes de l'ancienne table contribution, puis la supprime
    seulement si tout a été copié."""
    colonnes = _colonnes(db, "contribution_ancienne")
    if not colonnes:
        return
    lignes = db.execute("SELECT * FROM contribution_ancienne ORDER BY id_contribution").fetchall()
    copiees = 0
    id_anonyme = None
    for ancienne in lignes:
        d = dict(ancienne)
        utilisateur = d.get("id_utilisateur")
        if not utilisateur:
            # Ancienne version sans compte utilisateur : on rattache à un compte « archive » inutilisable
            if id_anonyme is None:
                ligne = db.execute("SELECT id_utilisateur FROM utilisateur WHERE pseudo = 'archive'").fetchone()
                id_anonyme = ligne[0] if ligne else db.execute(
                    "INSERT INTO utilisateur (pseudo, email, mot_de_passe) VALUES ('archive', 'archive@invalide.local', ?)",
                    (generate_password_hash(secrets.token_urlsafe(32)),),
                ).lastrowid
            utilisateur = id_anonyme
        motif = {"signalement": "erreur"}.get(d.get("motif"), "complement")
        db.execute(
            """INSERT INTO contribution (id_contribution, type_contribution, id_lieu, motif, utilisateur_id,
                                         statut, date_contribution, information_generale, date_decision)
               VALUES (?, 'modification', ?, ?, ?, ?, COALESCE(?, datetime('now')), ?, ?)""",
            (d["id_contribution"], d.get("id_lieu"), motif, utilisateur, _statut(d.get("statut")),
             d.get("date") or d.get("date_creation"), d.get("commentaire"), d.get("date_decision")),
        )
        if d.get("id_critere"):  # ancien modèle « une contribution = un critère »
            valeur = d.get("valeur") if d.get("valeur") in ("oui", "non", "inconnu") else None
            db.execute(
                """INSERT INTO contribution_criteres (id_contribution, id_critere, valeur_proposee, description_proposee)
                   VALUES (?, ?, ?, ?)""",
                (d["id_contribution"], d["id_critere"], valeur, d.get("precision")),
            )
        copiees += 1
    if copiees == len(lignes):
        db.execute("DROP TABLE contribution_ancienne")


def _lire(nom_fichier):
    with open(os.path.join(config.BASE_DIR, nom_fichier), encoding="utf-8") as f:
        return f.read()


def init_db(chemin=None):
    """Crée les tables (ou met à niveau une ancienne base), installe le référentiel des critères,
    et ajoute les données de test au premier lancement."""
    chemin = chemin or config.DB_PATH
    premiere_fois = not os.path.exists(chemin)
    db = sqlite3.connect(chemin)
    db.row_factory = sqlite3.Row
    db.create_function("minuscule", 1, _minuscule, deterministic=True)
    migrer(db)
    db.executescript(_lire("schema.sql"))
    if premiere_fois:
        db.executescript(_lire("seed.sql"))
    finaliser_migration(db)
    referentiel.installer(db)
    db.commit()
    db.close()
