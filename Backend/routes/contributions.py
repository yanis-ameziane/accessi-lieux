"""Routes des contributions.

Utilisateur connecté (en-tête Authorization: Bearer <jeton>) :
  POST /lieux/<id>/contributions        envoyer une contribution (modification d'un lieu existant)
  POST /contributions                   idem, avec "id_lieu" dans le corps JSON
  GET  /mes-contributions               ses propres contributions (?statut=, ?page=)
  GET  /contributions/<id>              détail (son auteur, ou un modérateur)
  POST /contributions/<id>/repondre     répondre à une demande de précisions

Modérateur seulement (401 sans jeton, 403 pour un simple utilisateur) :
  GET  /contributions                   liste filtrable par statut (?statut=en_attente&page=2)
  POST /contributions/<id>/valider
  POST /contributions/<id>/refuser
  POST /contributions/<id>/demander-precisions     (corps : {"message": "..."})
"""
import re

from flask import Blueprint, g, jsonify, request

from database import get_db
from erreurs import ErreurAPI
from securite import exiger_moderateur, exiger_utilisateur
from services import contributions as service

contributions_bp = Blueprint("contributions", __name__)


def _entier(texte, nom="Identifiant"):
    if not re.fullmatch(r"[0-9]+", texte):
        raise ErreurAPI(400, f"{nom} invalide : « {texte} » n'est pas un nombre.")
    return int(texte)


def _page_et_statut():
    inconnus = sorted(set(request.args) - {"statut", "page"})
    if inconnus:
        raise ErreurAPI(400, f"Filtre invalide : {', '.join(inconnus)}.", filtres_possibles=["page", "statut"])
    page = request.args.get("page", "1")
    if not re.fullmatch(r"[0-9]+", page) or int(page) < 1:
        raise ErreurAPI(400, f"Filtre invalide : page « {page} » doit être un entier supérieur ou égal à 1.")
    statut = request.args.get("statut")
    if statut is not None and not statut.strip():
        raise ErreurAPI(400, "Filtre invalide : 'statut' est vide.")
    return int(page), statut


@contributions_bp.post("/lieux/<id_lieu>/contributions")
@exiger_utilisateur
def contribuer(id_lieu):
    """Corps JSON :
    {
      "motif": "complement",                     ("erreur" ou "complement")
      "source_declaree": "Visite sur place",     (facultatif)
      "information_generale": "...",             (facultatif : information sur l'établissement entier)
      "criteres": [                              (un ou plusieurs critères)
        {"id_critere": 7, "valeur_proposee": "oui", "description_proposee": "90 cm",
         "information_complementaire": "Porte à droite"}
      ]
    }
    Réponse 201 : la contribution, avec le statut « en_attente »."""
    c = service.creer(get_db(), _entier(id_lieu, "Identifiant du lieu"), request.get_json(silent=True), g.utilisateur)
    return jsonify(c), 201


@contributions_bp.post("/contributions")
@exiger_utilisateur
def contribuer_avec_id_lieu():
    """Même chose que POST /lieux/<id>/contributions, avec "id_lieu" dans le corps JSON."""
    donnees = request.get_json(silent=True)
    id_lieu = donnees.get("id_lieu") if isinstance(donnees, dict) else None
    c = service.creer(get_db(), id_lieu, donnees, g.utilisateur)
    return jsonify(c), 201


@contributions_bp.get("/mes-contributions")
@exiger_utilisateur
def mes_contributions():
    page, statut = _page_et_statut()
    return jsonify(service.lister(get_db(), statut, page, id_utilisateur=g.utilisateur["id_utilisateur"]))


@contributions_bp.get("/contributions")
@exiger_moderateur
def liste_contributions():
    page, statut = _page_et_statut()
    return jsonify(service.lister(get_db(), statut, page))


@contributions_bp.get("/contributions/<id_contribution>")
@exiger_utilisateur
def une_contribution(id_contribution):
    c = service.lire(get_db(), _entier(id_contribution))
    if g.utilisateur["role"] != "moderateur" and c["auteur"]["id_utilisateur"] != g.utilisateur["id_utilisateur"]:
        raise ErreurAPI(403, "Vous ne pouvez consulter que vos propres contributions.")
    return jsonify(c)


@contributions_bp.post("/contributions/<id_contribution>/valider")
@exiger_moderateur
def valider(id_contribution):
    return jsonify(service.valider(get_db(), _entier(id_contribution), g.utilisateur, request.get_json(silent=True)))


@contributions_bp.post("/contributions/<id_contribution>/refuser")
@exiger_moderateur
def refuser(id_contribution):
    return jsonify(service.refuser(get_db(), _entier(id_contribution), g.utilisateur, request.get_json(silent=True)))


@contributions_bp.post("/contributions/<id_contribution>/demander-precisions")
@exiger_moderateur
def demander_precisions(id_contribution):
    return jsonify(service.demander_precisions(get_db(), _entier(id_contribution), g.utilisateur,
                                               request.get_json(silent=True)))


@contributions_bp.post("/contributions/<id_contribution>/repondre")
@exiger_utilisateur
def repondre(id_contribution):
    return jsonify(service.repondre(get_db(), _entier(id_contribution), g.utilisateur, request.get_json(silent=True)))
