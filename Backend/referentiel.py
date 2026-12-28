"""Référentiel des critères d'accessibilité (version finale du 10 décembre : 33 critères).

Un seul endroit décrit :
  - les 33 critères (code stable M01, V02..., libellé, famille de handicap) ;
  - les critères « descriptifs » (mesure, nombre, type ou description à conserver) ;
  - les anciens critères déjà présents dans la base (pour les rattacher à leur code sans les dupliquer) ;
  - les champs Acceslibre utilisés par l'import.

installer(db) est idempotent : on peut l'appeler à chaque démarrage.
"""

MOTEUR, VISUEL, AUDITIF, COGNITIF = "Moteur", "Visuel", "Auditif", "Cognitif"
FAMILLES = (MOTEUR, VISUEL, AUDITIF, COGNITIF)

# Nombre de critères attendu par famille (dénominateurs fixes des futurs taux de complétude)
EFFECTIFS = {MOTEUR: 13, VISUEL: 8, AUDITIF: 7, COGNITIF: 5}

# Les 7 critères qui conservent une mesure ou une description (le reste : oui / non / inconnu)
DESCRIPTIFS = ("M04", "M07", "M08", "M09", "M10", "A07", "V06")

# (code, libellé, famille)
CRITERES = [
    ("M01", "Stationnement adapté", MOTEUR),
    ("M02", "Cheminement extérieur de plain-pied", MOTEUR),
    ("M03", "Revêtement stable", MOTEUR),
    ("M04", "Pente du cheminement", MOTEUR),
    ("M05", "Rétrécissement du chemin", MOTEUR),
    ("M06", "Entrée de plain-pied", MOTEUR),
    ("M07", "Largeur de la porte d'entrée", MOTEUR),
    ("M08", "Fonctionnement de la porte", MOTEUR),
    ("M09", "Nombre de marches", MOTEUR),
    ("M10", "Rampe", MOTEUR),
    ("M11", "Ascenseur accessible PMR", MOTEUR),
    ("M12", "Toilettes adaptées", MOTEUR),
    ("M13", "Main courante", MOTEUR),
    ("V01", "Repérage des marches", VISUEL),
    ("V02", "Bande de guidage au sol", VISUEL),
    ("V03", "Repérage des parties vitrées", VISUEL),
    ("V04", "Entrée facilement repérable", VISUEL),
    ("V05", "Balise sonore à l'entrée", VISUEL),
    ("V06", "Audiodescription", VISUEL),
    ("V07", "Informations en relief", VISUEL),
    ("V08", "Aide humaine au déplacement", VISUEL),
    ("A01", "Équipements d'aide à l'audition (présence)", AUDITIF),
    ("A02", "Boucle à induction magnétique", AUDITIF),
    ("A03", "Langue des signes française (LSF)", AUDITIF),
    ("A04", "Langue française parlée complétée (LFPC)", AUDITIF),
    ("A05", "Sous-titrage ou transcription simultanée", AUDITIF),
    ("A06", "Alerte lumineuse ou vibrante", AUDITIF),
    ("A07", "Dispositif d'appel à l'entrée", AUDITIF),
    ("C01", "Signalétique extérieure lisible", COGNITIF),
    ("C02", "Signalétique intérieure lisible", COGNITIF),
    ("C03", "Zone d'accueil visible depuis l'entrée", COGNITIF),
    ("C04", "Personnel sensibilisé ou formé", COGNITIF),
    ("C06", "Outils de communication simplifiés", COGNITIF),  # C05 a été retiré du référentiel
]

# Anciens critères déjà présents dans la base de l'équipe -> code du référentiel.
# On GARDE leur libellé actuel (le front l'affiche déjà) : seul le code est ajouté.
# Les anciens critères absents de cette liste (« Signalétique en braille », « Pictogrammes / FALC »,
# « Entrée spécifique PMR ») restent en base sans code : ils sont hors référentiel, rien n'est supprimé.
ANCIENS_LIBELLES = {
    "Place de parking PMR": "M01",
    "Entrée de plain-pied": "M06",
    "Rampe d'accès": "M10",
    "Ascenseur": "M11",
    "Toilettes adaptées": "M12",
    "Bandes podotactiles": "V02",
    "Balise sonore à l'entrée": "V05",
    "Audiodescription": "V06",
    "Équipement d'aide à l'audition": "A01",
    "Boucle magnétique": "A02",
    "Accueil en langue des signes": "A03",
    "Langue française parlée complétée (LfPC)": "A04",
    "Sous-titrage / transcription simultanée": "A05",
    "Personnel formé à l'accueil des personnes handicapées": "C04",
}

LIBELLES = {code: (libelle, famille) for code, libelle, famille in CRITERES}


def _normaliser(texte):
    return " ".join((texte or "").replace("’", "'").casefold().split())


def installer(db):
    """Garantit que la base contient les 4 familles et les 33 critères (avec leur code).
    Ne supprime rien et ne renomme aucun critère existant."""
    ids_famille = {}
    for nom in FAMILLES:
        ligne = db.execute("SELECT id_handicap FROM handicap WHERE minuscule(nom) = minuscule(?)", (nom,)).fetchone()
        ids_famille[nom] = ligne[0] if ligne else db.execute("INSERT INTO handicap (nom) VALUES (?)", (nom,)).lastrowid

    anciens = {}
    for ligne in db.execute("SELECT id_critere, libelle, id_handicap FROM critere WHERE code IS NULL"):
        anciens[(_normaliser(ligne["libelle"]), ligne["id_handicap"])] = ligne["id_critere"]
    codes_anciens = {_normaliser(lib): code for lib, code in ANCIENS_LIBELLES.items()}

    for code, libelle, famille in CRITERES:
        type_reponse = "descriptif" if code in DESCRIPTIFS else "booleen"
        existant = db.execute("SELECT id_critere FROM critere WHERE code = ?", (code,)).fetchone()
        if existant:
            db.execute("UPDATE critere SET type_reponse = ?, id_handicap = ? WHERE id_critere = ?",
                       (type_reponse, ids_famille[famille], existant[0]))
            continue
        # Un ancien critère équivalent existe-t-il déjà ? On le réutilise plutôt que de créer un doublon.
        id_ancien = None
        for (libelle_ancien, id_h), id_critere in anciens.items():
            if codes_anciens.get(libelle_ancien) == code and id_h == ids_famille[famille]:
                id_ancien = id_critere
                break
        if id_ancien:
            db.execute("UPDATE critere SET code = ?, type_reponse = ? WHERE id_critere = ?",
                       (code, type_reponse, id_ancien))
        else:
            db.execute("INSERT INTO critere (libelle, id_handicap, code, type_reponse) VALUES (?, ?, ?, ?)",
                       (libelle, ids_famille[famille], code, type_reponse))


def compter_par_famille(db):
    """{'Moteur': 13, 'Visuel': 8, ...} : sert à contrôler que le référentiel est complet."""
    lignes = db.execute(
        """SELECT h.nom, COUNT(*) FROM critere c JOIN handicap h ON h.id_handicap = c.id_handicap
           WHERE c.code IS NOT NULL GROUP BY h.nom"""
    ).fetchall()
    return {nom: n for nom, n in lignes}
