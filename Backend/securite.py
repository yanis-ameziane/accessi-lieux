"""Contrôle d'accès : décorateurs pour les routes qui exigent un utilisateur connecté ou un modérateur.

  401 : pas de jeton, jeton invalide ou expiré, compte supprimé  (en-tête attendu : Authorization: Bearer <jeton>)
  403 : connecté, mais sans le droit nécessaire (ex. utilisateur simple sur une route de modération)
"""
from functools import wraps

from flask import g, request

from database import get_db
from erreurs import ErreurAPI
from services import auth


def utilisateur_connecte():
    en_tete = request.headers.get("Authorization", "")
    schema, _, jeton = en_tete.partition(" ")
    if schema.lower() != "bearer" or not jeton.strip():
        raise ErreurAPI(401, "Authentification requise : envoyez l'en-tête « Authorization: Bearer <jeton> ».")
    id_utilisateur = auth.id_depuis_jeton(jeton.strip())
    ligne = auth.lire_utilisateur(get_db(), id_utilisateur) if id_utilisateur else None
    if ligne is None:
        raise ErreurAPI(401, "Jeton invalide ou expiré : reconnectez-vous.")
    g.utilisateur = ligne
    return ligne


def exiger_utilisateur(fonction):
    @wraps(fonction)
    def envelopper(*args, **kwargs):
        utilisateur_connecte()
        return fonction(*args, **kwargs)
    return envelopper


def exiger_moderateur(fonction):
    @wraps(fonction)
    def envelopper(*args, **kwargs):
        if utilisateur_connecte()["role"] != "moderateur":
            raise ErreurAPI(403, "Accès réservé aux modérateurs.")
        return fonction(*args, **kwargs)
    return envelopper
