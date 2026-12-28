"""Contributions des utilisateurs : création, contrôles, statuts, modération, intégration des validées.

Cycle de vie (la modération porte sur la contribution entière, même avec plusieurs critères) :

    en_attente --valider--> validee            (intégrée dans lieu_critere / données publiques)
    en_attente --refuser--> refusee
    en_attente --demander précisions--> a_preciser --réponse de l'utilisateur--> en_attente
    a_preciser --refuser--> refusee

Seule une contribution « validee » modifie les données publiques. Rien n'est jamais supprimé :
la contribution initiale, les demandes de précisions et les réponses sont conservées (contribution_echanges).
"""
import math
from datetime import datetime, timezone

from config import CONTRIBUTIONS_PAR_PAGE
from erreurs import ErreurAPI

STATUTS = ("en_attente", "a_preciser", "validee", "refusee")
MOTIFS = ("erreur", "complement")
VALEURS = ("oui", "non", "inconnu")
TYPES = ("modification", "ajout_lieu")
MAX_LIGNES = 60
LIMITES = {"source_declaree": 200, "information_generale": 2000, "description_proposee": 500,
           "information_complementaire": 1000, "message": 1000}
ID_MAX_SQLITE = 2**63 - 1


def maintenant():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------

def detail(db, id_contribution):
    """Contribution complète (dict) avec ses critères et son historique, ou None."""
    if id_contribution > ID_MAX_SQLITE:
        return None
    c = db.execute(
        """SELECT c.*, u.pseudo AS pseudo_auteur, l.nom AS nom_lieu
           FROM contribution c JOIN utilisateur u ON u.id_utilisateur = c.utilisateur_id
           LEFT JOIN lieu l ON l.id_lieu = c.id_lieu WHERE c.id_contribution = ?""",
        (id_contribution,),
    ).fetchone()
    if c is None:
        return None
    lignes = db.execute(
        """SELECT cc.id_critere, cr.code, cr.libelle, h.nom AS famille, cc.valeur_actuelle, cc.valeur_proposee,
                  cc.description_proposee, cc.information_complementaire
           FROM contribution_criteres cc JOIN critere cr ON cr.id_critere = cc.id_critere
           JOIN handicap h ON h.id_handicap = cr.id_handicap
           WHERE cc.id_contribution = ? ORDER BY h.id_handicap, cr.code, cr.id_critere""",
        (id_contribution,),
    ).fetchall()
    echanges = db.execute(
        """SELECT auteur, type_echange, message, date FROM contribution_echanges
           WHERE id_contribution = ? ORDER BY id_echange""",
        (id_contribution,),
    ).fetchall()
    return {
        "id_contribution": c["id_contribution"],
        "type_contribution": c["type_contribution"],
        "motif": c["motif"],
        "statut": c["statut"],
        "lieu": {"id_lieu": c["id_lieu"], "nom": c["nom_lieu"]} if c["id_lieu"] else None,
        "auteur": {"id_utilisateur": c["utilisateur_id"], "pseudo": c["pseudo_auteur"]},
        "source_declaree": c["source_declaree"],
        "information_generale": c["information_generale"],
        "message_precision": c["message_precision"],
        "proposition_lieu": {"nom": c["nom_propose"], "adresse": c["adresse_proposee"],
                             "ville": c["ville_proposee"], "categorie": c["categorie_proposee"]}
        if c["type_contribution"] == "ajout_lieu" else None,
        "date_contribution": c["date_contribution"],
        "date_decision": c["date_decision"],
        "criteres": [dict(r) for r in lignes],
        "echanges": [dict(r) for r in echanges],
    }


def lire(db, id_contribution):
    c = detail(db, id_contribution)
    if c is None:
        raise ErreurAPI(404, f"Contribution introuvable : aucune contribution avec l'id {id_contribution}.")
    return c


def lister(db, statut=None, page=1, id_utilisateur=None):
    """Liste paginée (résumés), filtrable par statut ; id_utilisateur = ses propres contributions."""
    if statut is not None and statut not in STATUTS:
        raise ErreurAPI(400, f"Filtre invalide : statut « {statut} » n'existe pas.", valeurs_possibles=list(STATUTS))
    conditions, params = [], []
    if statut:
        conditions.append("c.statut = ?")
        params.append(statut)
    if id_utilisateur:
        conditions.append("c.utilisateur_id = ?")
        params.append(id_utilisateur)
    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
    total = db.execute(f"SELECT COUNT(*) FROM contribution c{where}", params).fetchone()[0]
    pages = math.ceil(total / CONTRIBUTIONS_PAR_PAGE)
    if page > max(pages, 1):
        raise ErreurAPI(404, f"Page introuvable : la page {page} n'existe pas (dernière page : {max(pages, 1)}).",
                        pages=pages)
    lignes = db.execute(
        f"""SELECT c.id_contribution, c.type_contribution, c.motif, c.statut, c.id_lieu, l.nom AS nom_lieu,
                   u.pseudo AS pseudo_auteur, c.date_contribution,
                   (SELECT COUNT(*) FROM contribution_criteres cc WHERE cc.id_contribution = c.id_contribution) AS nb_criteres
            FROM contribution c JOIN utilisateur u ON u.id_utilisateur = c.utilisateur_id
            LEFT JOIN lieu l ON l.id_lieu = c.id_lieu{where}
            ORDER BY c.date_contribution DESC, c.id_contribution DESC LIMIT ? OFFSET ?""",
        params + [CONTRIBUTIONS_PAR_PAGE, (page - 1) * CONTRIBUTIONS_PAR_PAGE],
    ).fetchall()
    return {"total": total, "page": page, "pages": pages, "par_page": CONTRIBUTIONS_PAR_PAGE,
            "contributions": [dict(r) for r in lignes]}


# ---------------------------------------------------------------------------
# Création
# ---------------------------------------------------------------------------

def _texte_facultatif(valeur, champ, erreurs, cle=None):
    """Texte facultatif nettoyé (vide -> None). Ajoute une erreur si ce n'est pas du texte ou si c'est trop long."""
    cle = cle or champ
    if valeur is None:
        return None
    if not isinstance(valeur, str):
        erreurs[cle] = "Doit être du texte."
        return None
    valeur = valeur.strip()
    if len(valeur) > LIMITES[champ]:
        erreurs[cle] = f"Trop long ({LIMITES[champ]} caractères au maximum)."
        return None
    return valeur or None


def creer(db, id_lieu, donnees, utilisateur):
    """Enregistre la contribution ET ses lignes contribution_criteres en une seule transaction.
    Toutes les erreurs de validation sont renvoyées d'un coup (400, détail par champ)."""
    if not isinstance(donnees, dict):
        raise ErreurAPI(400, "Le corps de la requête doit être un objet JSON.")
    erreurs = {}

    type_contribution = donnees.get("type_contribution", "modification")
    if type_contribution not in TYPES:
        erreurs["type_contribution"] = f"Doit valoir l'une de ces valeurs : {', '.join(TYPES)}."
    elif type_contribution == "ajout_lieu":
        erreurs["type_contribution"] = "L'ajout d'un établissement n'est pas encore disponible."

    motif = donnees.get("motif")
    if motif not in MOTIFS:
        erreurs["motif"] = f"Obligatoire : {' ou '.join(MOTIFS)}."

    # Le lieu doit exister : une modification ne crée jamais un nouvel établissement
    if isinstance(id_lieu, bool) or not isinstance(id_lieu, int) or id_lieu < 1 or id_lieu > ID_MAX_SQLITE:
        erreurs["id_lieu"] = "Obligatoire : numéro d'un lieu existant."
    elif db.execute("SELECT 1 FROM lieu WHERE id_lieu = ?", (id_lieu,)).fetchone() is None:
        raise ErreurAPI(404, f"Lieu introuvable : aucun lieu avec l'id {id_lieu}.")

    source_declaree = _texte_facultatif(donnees.get("source_declaree"), "source_declaree", erreurs)
    information_generale = _texte_facultatif(donnees.get("information_generale"), "information_generale", erreurs)

    # Critères concernés
    lignes = []
    liste = donnees.get("criteres", [])
    if liste is None:
        liste = []
    if not isinstance(liste, list):
        erreurs["criteres"] = "Doit être une liste."
        liste = []
    if len(liste) > MAX_LIGNES:
        erreurs["criteres"] = f"Trop de critères ({MAX_LIGNES} au maximum)."
        liste = []
    criteres_connus = {r["id_critere"]: r for r in db.execute("SELECT id_critere, code, type_reponse FROM critere")}
    par_code = {r["code"]: r["id_critere"] for r in criteres_connus.values() if r["code"]}
    deja = set()
    for i, ligne in enumerate(liste):
        cle = f"criteres[{i}]"
        if not isinstance(ligne, dict):
            erreurs[cle] = "Doit être un objet {\"id_critere\": ..., \"valeur_proposee\": ...}."
            continue
        id_critere = ligne.get("id_critere")
        if id_critere is None and isinstance(ligne.get("code"), str):
            id_critere = par_code.get(ligne["code"].strip().upper())   # on accepte aussi le code : "M07"
        if isinstance(id_critere, bool) or not isinstance(id_critere, int) or id_critere not in criteres_connus:
            erreurs[cle] = f"Critère inconnu : aucun critère ne correspond à {ligne.get('id_critere', ligne.get('code'))!r}."
            continue
        if id_critere in deja:
            erreurs[cle] = f"Critère {id_critere} en double."
            continue
        deja.add(id_critere)

        valeur = ligne.get("valeur_proposee")
        if valeur is not None and valeur not in VALEURS:
            erreurs[f"{cle}.valeur_proposee"] = f"Doit valoir : {', '.join(VALEURS)}."
            continue
        description = _texte_facultatif(ligne.get("description_proposee"), "description_proposee", erreurs,
                                        f"{cle}.description_proposee")
        complement = _texte_facultatif(ligne.get("information_complementaire"), "information_complementaire", erreurs,
                                       f"{cle}.information_complementaire")
        # complement : une réponse est obligatoire. (Critères descriptifs : une mesure / description suffit.)
        # erreur : la valeur proposée reste facultative (l'utilisateur signale sans connaître la correction).
        if motif == "complement" and valeur is None:
            descriptif = criteres_connus[id_critere]["type_reponse"] == "descriptif"
            if not (descriptif and description):
                erreurs[f"{cle}.valeur_proposee"] = ("Obligatoire pour un complément (oui, non ou inconnu)."
                                                     if not descriptif else
                                                     "Obligatoire pour un complément : valeur_proposee, ou description_proposee "
                                                     "pour un critère descriptif.")
        lignes.append((id_critere, valeur, description, complement))

    if not liste and not information_generale and "criteres" not in erreurs:
        erreurs["criteres"] = "Indiquez au moins un critère, ou une information_generale."

    if erreurs:
        raise ErreurAPI(400, "Données invalides.", champs=erreurs)

    with db:  # transaction : la contribution et toutes ses lignes sont enregistrées, ou rien
        id_contribution = db.execute(
            """INSERT INTO contribution (type_contribution, id_lieu, motif, utilisateur_id, source_declaree,
                                         statut, date_contribution, information_generale)
               VALUES ('modification', ?, ?, ?, ?, 'en_attente', ?, ?)""",   # le statut est imposé par le serveur
            (id_lieu, motif, utilisateur["id_utilisateur"], source_declaree, maintenant(), information_generale),
        ).lastrowid
        for id_critere, valeur, description, complement in lignes:
            actuelle = db.execute(
                "SELECT valeur FROM lieu_critere WHERE id_lieu = ? AND id_critere = ?", (id_lieu, id_critere)
            ).fetchone()
            valeur_actuelle = actuelle["valeur"] if actuelle else "inconnu"   # pas de ligne = information inconnue
            db.execute(
                """INSERT INTO contribution_criteres (id_contribution, id_critere, valeur_actuelle, valeur_proposee,
                                                      description_proposee, information_complementaire)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (id_contribution, id_critere, valeur_actuelle, valeur, description, complement),
            )
    return detail(db, id_contribution)


# ---------------------------------------------------------------------------
# Modération
# ---------------------------------------------------------------------------

def _message(donnees, obligatoire):
    if donnees is not None and not isinstance(donnees, dict):
        raise ErreurAPI(400, "Le corps de la requête doit être un objet JSON.")
    erreurs = {}
    message = _texte_facultatif((donnees or {}).get("message"), "message", erreurs)
    if obligatoire and not message and "message" not in erreurs:
        erreurs["message"] = "Obligatoire."
    if erreurs:
        raise ErreurAPI(400, "Données invalides.", champs=erreurs)
    return message


def _verrouiller(db, id_contribution, statuts_autorises, action):
    """Renvoie la ligne de la contribution si son statut permet l'action, sinon 404 / 409."""
    c = db.execute("SELECT * FROM contribution WHERE id_contribution = ?", (id_contribution,)).fetchone() \
        if id_contribution <= ID_MAX_SQLITE else None
    if c is None:
        raise ErreurAPI(404, f"Contribution introuvable : aucune contribution avec l'id {id_contribution}.")
    if c["statut"] not in statuts_autorises:
        raise ErreurAPI(409, f"Impossible de {action} : la contribution est « {c['statut']} » "
                             f"(statut attendu : {' ou '.join(statuts_autorises)}).", statut=c["statut"])
    return c


def _changer_statut(db, id_contribution, anciens, nouveau, **champs):
    """Passage de statut protégé : ne s'applique que si le statut n'a pas changé entre-temps."""
    sets = ", ".join(f"{k} = ?" for k in ["statut", *champs])
    marques = ",".join("?" * len(anciens))
    n = db.execute(
        f"UPDATE contribution SET {sets} WHERE id_contribution = ? AND statut IN ({marques})",
        [nouveau, *champs.values(), id_contribution, *anciens],
    ).rowcount
    if n != 1:
        raise ErreurAPI(409, "La contribution vient d'être modifiée par quelqu'un d'autre : rechargez-la.")


def _echange(db, id_contribution, auteur, utilisateur_id, type_echange, message):
    db.execute(
        """INSERT INTO contribution_echanges (id_contribution, auteur, utilisateur_id, type_echange, message, date)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (id_contribution, auteur, utilisateur_id, type_echange, message, maintenant()),
    )


def valider(db, id_contribution, moderateur, donnees=None):
    message = _message(donnees, obligatoire=False)
    with db:
        c = _verrouiller(db, id_contribution, ("en_attente",), "valider")
        _changer_statut(db, id_contribution, ("en_attente",), "validee",
                        date_decision=maintenant(), moderateur_id=moderateur["id_utilisateur"])
        _integrer(db, c)
        _echange(db, id_contribution, "moderateur", moderateur["id_utilisateur"], "validation", message)
    return detail(db, id_contribution)


def refuser(db, id_contribution, moderateur, donnees=None):
    message = _message(donnees, obligatoire=False)
    with db:
        _verrouiller(db, id_contribution, ("en_attente", "a_preciser"), "refuser")
        _changer_statut(db, id_contribution, ("en_attente", "a_preciser"), "refusee",
                        date_decision=maintenant(), moderateur_id=moderateur["id_utilisateur"])
        _echange(db, id_contribution, "moderateur", moderateur["id_utilisateur"], "refus", message)
    return detail(db, id_contribution)


def demander_precisions(db, id_contribution, moderateur, donnees):
    message = _message(donnees, obligatoire=True)
    with db:
        _verrouiller(db, id_contribution, ("en_attente",), "demander des précisions")
        _changer_statut(db, id_contribution, ("en_attente",), "a_preciser", message_precision=message,
                        moderateur_id=moderateur["id_utilisateur"])
        _echange(db, id_contribution, "moderateur", moderateur["id_utilisateur"], "precision", message)
    return detail(db, id_contribution)


def repondre(db, id_contribution, utilisateur, donnees):
    """Réponse de l'auteur à une demande de précisions : rattachée à la contribution initiale (qui reste intacte),
    le statut repasse à « en_attente »."""
    message = _message(donnees, obligatoire=True)
    with db:
        c = _verrouiller(db, id_contribution, STATUTS, "répondre")
        if c["utilisateur_id"] != utilisateur["id_utilisateur"]:
            raise ErreurAPI(403, "Seul l'auteur de la contribution peut répondre à la demande de précisions.")
        if c["statut"] != "a_preciser":
            raise ErreurAPI(409, f"Impossible de répondre : la contribution est « {c['statut']} » "
                                 "(une réponse n'est possible que si des précisions ont été demandées).",
                            statut=c["statut"])
        _changer_statut(db, id_contribution, ("a_preciser",), "en_attente")
        _echange(db, id_contribution, "utilisateur", utilisateur["id_utilisateur"], "reponse", message)
    return detail(db, id_contribution)


# ---------------------------------------------------------------------------
# Intégration dans les données publiques (uniquement à la validation)
# ---------------------------------------------------------------------------

def _integrer(db, c):
    """Copie les réponses validées dans lieu_critere avec leur source (« Contribution ») et leur date.
    La valeur d'origine de la source (valeur_source) n'est jamais modifiée."""
    id_lieu, now = c["id_lieu"], maintenant()
    lignes = db.execute(
        """SELECT cc.*, cr.type_reponse FROM contribution_criteres cc
           JOIN critere cr ON cr.id_critere = cc.id_critere WHERE cc.id_contribution = ?""",
        (c["id_contribution"],),
    ).fetchall()
    for ligne in lignes:
        if not (ligne["valeur_proposee"] or ligne["description_proposee"] or ligne["information_complementaire"]):
            continue   # signalement d'erreur sans correction : rien à publier
        actuelle = db.execute('SELECT * FROM lieu_critere WHERE id_lieu = ? AND id_critere = ?',
                              (id_lieu, ligne["id_critere"])).fetchone()
        descriptif = ligne["type_reponse"] == "descriptif"

        if ligne["valeur_proposee"]:
            valeur = ligne["valeur_proposee"]
        elif actuelle is not None:
            valeur = actuelle["valeur"]
        else:
            valeur = "inconnu"
        if descriptif and ligne["description_proposee"] and not ligne["valeur_proposee"] \
                and valeur in (None, "inconnu"):
            valeur = None   # une mesure existe mais aucune valeur oui/non n'a été donnée : « non calculée »

        precision = actuelle["precision"] if actuelle else None
        if descriptif and ligne["description_proposee"]:
            precision = ligne["description_proposee"]
        description = ligne["description_proposee"] or (actuelle["description"] if actuelle else None)
        complement = ligne["information_complementaire"] or (actuelle["information_complementaire"] if actuelle else None)

        db.execute(
            """INSERT INTO lieu_critere (id_lieu, id_critere, valeur, "precision", description,
                                         information_complementaire, source, date_maj, id_contribution)
               VALUES (?, ?, ?, ?, ?, ?, 'Contribution', ?, ?)
               ON CONFLICT (id_lieu, id_critere) DO UPDATE SET
                   valeur = excluded.valeur, "precision" = excluded."precision", description = excluded.description,
                   information_complementaire = excluded.information_complementaire,
                   source = 'Contribution', date_maj = excluded.date_maj, id_contribution = excluded.id_contribution""",
            (id_lieu, ligne["id_critere"], valeur, precision, description, complement, now, c["id_contribution"]),
        )
    if c["information_generale"]:
        db.execute(
            "INSERT INTO lieu_information (id_lieu, texte, source, date_maj, id_contribution) VALUES (?, ?, 'Contribution', ?, ?)",
            (id_lieu, c["information_generale"], now, c["id_contribution"]),
        )
