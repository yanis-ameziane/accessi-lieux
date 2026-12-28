"""Comptes utilisateurs : inscription, connexion, jetons signés (requêtes SQL incluses)."""
import re

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

import config
from erreurs import ErreurAPI

ROLES = ("utilisateur", "moderateur")
_SEL = "accessilieux-jeton"
_HASH_FACTICE = generate_password_hash("mot-de-passe-factice")  # pour qu'un compte inconnu prenne le même temps


def _serializer():
    return URLSafeTimedSerializer(config.SECRET_KEY, salt=_SEL)


def creer_jeton(id_utilisateur):
    return _serializer().dumps({"id": id_utilisateur})


def id_depuis_jeton(jeton):
    """Renvoie l'id de l'utilisateur d'un jeton valide, sinon None (jeton faux, modifié ou expiré)."""
    try:
        return _serializer().loads(jeton, max_age=config.DUREE_JETON).get("id")
    except (BadSignature, SignatureExpired):
        return None


def public(ligne):
    return {"id_utilisateur": ligne["id_utilisateur"], "pseudo": ligne["pseudo"],
            "email": ligne["email"], "role": ligne["role"]}


def lire_utilisateur(db, id_utilisateur):
    return db.execute("SELECT * FROM utilisateur WHERE id_utilisateur = ?", (id_utilisateur,)).fetchone()


def _corps(donnees):
    if not isinstance(donnees, dict):
        raise ErreurAPI(400, "Le corps de la requête doit être un objet JSON.")
    return donnees


def inscrire(db, donnees):
    donnees = _corps(donnees)
    erreurs = {}

    pseudo = donnees.get("pseudo")
    if not isinstance(pseudo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", pseudo.strip()):
        erreurs["pseudo"] = "Obligatoire : 3 à 30 caractères (lettres, chiffres, _ . -)."
    email = donnees.get("email")
    if not isinstance(email, str) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()) or len(email) > 120:
        erreurs["email"] = "Obligatoire : adresse e-mail valide."
    mot_de_passe = donnees.get("mot_de_passe")
    if not isinstance(mot_de_passe, str) or not 8 <= len(mot_de_passe) <= 128:
        erreurs["mot_de_passe"] = "Obligatoire : 8 à 128 caractères."
    if erreurs:
        raise ErreurAPI(400, "Données invalides.", champs=erreurs)

    pseudo, email = pseudo.strip(), email.strip().lower()
    if db.execute("SELECT 1 FROM utilisateur WHERE minuscule(pseudo) = minuscule(?)", (pseudo,)).fetchone():
        raise ErreurAPI(409, "Ce pseudo est déjà utilisé.", champs={"pseudo": "Déjà utilisé."})
    if db.execute("SELECT 1 FROM utilisateur WHERE email = ?", (email,)).fetchone():
        raise ErreurAPI(409, "Cette adresse e-mail est déjà utilisée.", champs={"email": "Déjà utilisée."})

    with db:
        id_utilisateur = db.execute(
            "INSERT INTO utilisateur (pseudo, email, mot_de_passe) VALUES (?, ?, ?)",
            (pseudo, email, generate_password_hash(mot_de_passe)),
        ).lastrowid
    return public(lire_utilisateur(db, id_utilisateur)), creer_jeton(id_utilisateur)


def connecter(db, donnees):
    donnees = _corps(donnees)
    identifiant, mot_de_passe = donnees.get("email") or donnees.get("pseudo"), donnees.get("mot_de_passe")
    if not isinstance(identifiant, str) or not identifiant.strip() or not isinstance(mot_de_passe, str):
        raise ErreurAPI(400, "Données invalides.", champs={"email": "Obligatoire (ou pseudo).",
                                                          "mot_de_passe": "Obligatoire."})
    ligne = db.execute("SELECT * FROM utilisateur WHERE email = ? OR minuscule(pseudo) = minuscule(?)",
                       (identifiant.strip().lower(), identifiant.strip())).fetchone()
    ok = check_password_hash(ligne["mot_de_passe"] if ligne else _HASH_FACTICE, mot_de_passe)
    if not ligne or not ok:
        raise ErreurAPI(401, "Identifiants incorrects.")
    return public(ligne), creer_jeton(ligne["id_utilisateur"])
