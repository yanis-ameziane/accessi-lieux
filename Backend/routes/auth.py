"""Routes /auth : inscription, connexion, profil. Un compte est obligatoire pour envoyer une contribution."""
from flask import Blueprint, g, jsonify, request

from database import get_db
from securite import exiger_utilisateur
from services import auth as service

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/auth/inscription")
def inscription():
    """Corps JSON : {"pseudo": "yanis", "email": "y@exemple.fr", "mot_de_passe": "au moins 8 caractères"}
    Réponse 201 : {"utilisateur": {...}, "token": "..."}"""
    utilisateur, jeton = service.inscrire(get_db(), request.get_json(silent=True))
    return jsonify({"utilisateur": utilisateur, "token": jeton}), 201


@auth_bp.post("/auth/connexion")
def connexion():
    """Corps JSON : {"email": "...", "mot_de_passe": "..."}  (ou "pseudo" à la place de "email")"""
    utilisateur, jeton = service.connecter(get_db(), request.get_json(silent=True))
    return jsonify({"utilisateur": utilisateur, "token": jeton})


@auth_bp.get("/auth/moi")
@exiger_utilisateur
def moi():
    """Profil de l'utilisateur connecté (en-tête Authorization: Bearer <jeton>)."""
    return jsonify(service.public(g.utilisateur))
