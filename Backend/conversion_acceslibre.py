"""Conversion d'un établissement Acceslibre vers les 33 critères d'Accessi'Lieux.

Règles (document « Référentiel de critères », partie 7) :
  - t -> oui ; f -> non ; cellule vide -> inconnu ; champ absent de l'export -> inconnu.
  - Une information absente n'est JAMAIS transformée en « non ».
  - La valeur exacte de la source est conservée dans `valeur_source` :
        None = champ absent de l'export,  '' = cellule vide,  sinon le texte tel quel.
    (pour un critère construit sur plusieurs champs : « champ : valeur ; champ : valeur »)
  - Les 7 critères descriptifs (M04, M07, M08, M09, M10, A07, V06) gardent leur mesure ou description dans `precision`.
    Quand une mesure existe mais qu'aucun seuil ne permet de la convertir en oui/non (M07, M08, M09),
    `valeur` reste None (« non calculée ») : ce n'est ni « inconnu », ni « non ».

reponses_acceslibre(a) renvoie {code du critère: (valeur, valeur_source, precision)}.
"""
import json

ZONES = {"entree": "à l'entrée", "cheminement_ext": "sur le cheminement extérieur", "accueil": "vers l'accueil"}


def lire_champ(a, champ):
    """Valeur brute d'un champ : None = absent de l'export, '' = cellule vide, sinon texte."""
    if champ not in a:
        return None
    v = a[champ]
    if v is None:
        return ""
    if isinstance(v, bool):
        return "t" if v else "f"
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v).strip()


def vers_valeur(brut):
    """t / true -> oui ; f / false -> non ; tout le reste (vide, absent, autre texte) -> inconnu."""
    if brut is None or brut == "":
        return "inconnu"
    b = brut.strip().lower()
    if b in ("t", "true", "oui"):
        return "oui"
    if b in ("f", "false", "non"):
        return "non"
    return "inconnu"


def source_de(champs, bruts):
    """valeur_source : texte brut (un seul champ) ou « champ : valeur ; champ : valeur » (plusieurs champs)."""
    if len(champs) == 1:
        return bruts[0]
    renseignes = [f"{c} : {b}" for c, b in zip(champs, bruts) if b]
    if renseignes:
        return " ; ".join(renseignes)
    return "" if any(b == "" for b in bruts) else None


def agreger(valeurs):
    """Plusieurs champs pour un même critère : oui s'il y a un oui, sinon non s'il y a un non, sinon inconnu."""
    if "oui" in valeurs:
        return "oui"
    if "non" in valeurs:
        return "non"
    return "inconnu"


def liste_decodee(brut):
    """'["avec_équipement_permanent"]' -> ['avec équipement permanent']"""
    if not brut:
        return []
    try:
        valeurs = json.loads(brut)
        if not isinstance(valeurs, list):
            valeurs = [valeurs]
    except ValueError:
        valeurs = [brut]
    return [str(v).replace("_", " ").strip() for v in valeurs if str(v).strip()]


def nombre_texte(brut):
    """'90' ou '90.0' -> '90' ; texte non numérique -> tel quel."""
    try:
        n = float(brut.replace(",", "."))
        return str(int(n)) if n.is_integer() else str(n)
    except ValueError:
        return brut


# ---------------------------------------------------------------------------
# Critères construits sur un ou plusieurs champs « oui / non »
# ---------------------------------------------------------------------------

def _zone(champ):
    for debut, texte in ZONES.items():
        if champ.startswith(debut):
            return texte
    return None


BOOLEENS = {
    "M01": [("stationnement_pmr", "Dans l'établissement"), ("stationnement_ext_pmr", "À proximité")],
    "M02": [("cheminement_ext_plain_pied", None)],
    "M03": [("cheminement_ext_terrain_stable", None)],
    "M05": [("cheminement_ext_retrecissement", "Sur le cheminement extérieur"), ("accueil_retrecissement", "Vers l'accueil")],
    "M06": [("entree_plain_pied", None)],
    "M11": [("entree_ascenseur", "À l'entrée"), ("entree_ascenseur_pmr", "À l'entrée (accessible PMR)"),
            ("cheminement_ext_ascenseur", "Sur le cheminement extérieur"),
            ("cheminement_ext_ascenseur_pmr", "Sur le cheminement extérieur (accessible PMR)"),
            ("accueil_cheminement_ascenseur", "Vers l'accueil"),
            ("accueil_cheminement_ascenseur_pmr", "Vers l'accueil (accessible PMR)")],
    "M12": [("sanitaires_adaptes", None)],
    "M13": [("entree_marches_main_courante", "À l'entrée"), ("cheminement_ext_main_courante", "Sur le cheminement extérieur"),
            ("accueil_cheminement_main_courante", "Vers l'accueil")],
    "V01": [("entree_marches_reperage", "À l'entrée"), ("cheminement_ext_reperage_marches", "Sur le cheminement extérieur"),
            ("accueil_cheminement_reperage_marches", "Vers l'accueil")],
    "V02": [("cheminement_ext_bande_guidage", None)],
    "V03": [("entree_vitree_vitrophanie", None)],
    "V04": [("entree_reperage", None)],
    "V05": [("entree_balise_sonore", None)],
    "V07": [("accueil_chambre_numero_visible", None)],
    "V08": [("entree_aide_humaine", None)],
    "A01": [("accueil_equipements_malentendants_presence", None)],
    "A06": [("accueil_chambre_equipement_alerte", None)],
    "C01": [("cheminement_ext_signaletique_exterieure", None)],
    "C02": [("accueil_signaletique_interieure", None)],
    "C03": [("accueil_visibilite", None)],
}


def _booleen(a, champs):
    noms = [c for c, _ in champs]
    bruts = [lire_champ(a, c) for c in noms]
    valeurs = [vers_valeur(b) for b in bruts]
    valeur = agreger(valeurs)
    precision = None
    if len(champs) > 1 and valeur == "oui":
        precision = " ; ".join(z for (c, z), v in zip(champs, valeurs) if v == "oui" and z) or None
    return valeur, source_de(noms, bruts), precision


# ---------------------------------------------------------------------------
# Les 7 critères descriptifs et les cas particuliers
# ---------------------------------------------------------------------------

def _pente(a):  # M04 : présence (oui/non) + degré de difficulté conservé tel quel
    champs = ["cheminement_ext_pente_presence", "cheminement_ext_pente_degre_difficulte"]
    bruts = [lire_champ(a, c) for c in champs]
    return vers_valeur(bruts[0]), source_de(champs, bruts), bruts[1] or None


def _largeur(a):  # M07 : mesure en cm, valeur oui/non non calculée (aucun seuil défini par le projet)
    brut = lire_champ(a, "entree_largeur_mini")
    if not brut:
        return "inconnu", brut, None
    return None, brut, f"{nombre_texte(brut)} cm"


def _porte(a):  # M08 : type de porte tel qu'indiqué dans la source (jamais converti en oui/non)
    brut = lire_champ(a, "entree_porte_type")
    if not brut:
        return "inconnu", brut, None
    return None, brut, brut


def _marches(a):  # M09 : nombre exact de marches (un par zone)
    champs = ["entree_marches", "cheminement_ext_nombre_marches", "accueil_cheminement_nombre_marches"]
    bruts = [lire_champ(a, c) for c in champs]
    renseignes = [(c, b) for c, b in zip(champs, bruts) if b]
    if not renseignes:
        return "inconnu", source_de(champs, bruts), None

    def texte(b):
        n = nombre_texte(b)
        return f"{n} marche" + ("s" if n not in ("0", "1") else "")

    if len(renseignes) == 1:
        precision = texte(renseignes[0][1])
    else:
        precision = " ; ".join(f"{texte(b)} ({_zone(c)})" for c, b in renseignes)
    return None, source_de(champs, bruts), precision


def _rampe(a):  # M10 : « aucune » -> non ; rampe fixe / amovible -> oui, description conservée
    champs = ["entree_marches_rampe", "cheminement_ext_rampe", "accueil_cheminement_rampe"]
    bruts = [lire_champ(a, c) for c in champs]
    presentes, valeurs = [], []
    for champ, brut in zip(champs, bruts):
        b = (brut or "").lower()
        if b in ("fixe", "amovible"):
            valeurs.append("oui")
            presentes.append(f"Rampe {b} {_zone(champ)}")
        elif b == "aucune":
            valeurs.append("non")
        else:
            valeurs.append("inconnu")
    return agreger(valeurs), source_de(champs, bruts), " ; ".join(presentes) or None


def _presence_et_type(a, champ_presence, champ_type):  # A07, V06 : présence + type
    champs = [champ_presence, champ_type]
    bruts = [lire_champ(a, c) for c in champs]
    return vers_valeur(bruts[0]), source_de(champs, bruts), ", ".join(liste_decodee(bruts[1])) or None


def _appareils_auditifs(a, code):  # A02 à A05 : une valeur dans la liste partagée accueil_equipements_malentendants
    brut = lire_champ(a, "accueil_equipements_malentendants")
    mots = [m.lower() for m in liste_decodee(brut)]

    def trouve(*morceaux):
        return [m for m in mots if any(x in m for x in morceaux)]

    cherche = {"A02": ("bim", "bmp", "boucle"), "A03": ("lsf", "signes"),
               "A04": ("lpc", "lfpc", "parlée complétée", "parlee completee"), "A05": ("sts", "sous-titr", "sous titr", "transcription")}[code]
    trouves = trouve(*cherche)
    if not trouves:
        # champ vide ou absent, ou liste sans cette valeur : on ne sait pas (jamais « non » par absence)
        return "inconnu", brut, None
    precision = None
    if code == "A02":
        fixe = any(x in m for m in trouves for x in ("bim", "fixe"))
        portative = any(x in m for m in trouves for x in ("bmp", "portati"))
        precision = " et ".join(p for p, ok in (("fixe", fixe), ("portative", portative)) if ok) or None
    return "oui", brut, precision


def _personnel(a):  # C04 : formés -> oui ; non-formés -> non ; « aucun » : non défini -> inconnu (valeur conservée)
    brut = lire_champ(a, "accueil_personnels")
    b = (brut or "").lower()
    valeur = "oui" if b in ("formés", "formes") else "non" if b in ("non-formés", "non-formes") else "inconnu"
    return valeur, brut, None


def _outils_simplifies(a):  # C06 : aucune conversion tant que la correspondance n'est pas fixée
    return "inconnu", lire_champ(a, "accueil_prise_en_charge_patients"), None


def reponses_acceslibre(a):
    """a : dictionnaire des champs Acceslibre d'un établissement -> {code: (valeur, valeur_source, precision)}."""
    r = {code: _booleen(a, champs) for code, champs in BOOLEENS.items()}
    r["M04"] = _pente(a)
    r["M07"] = _largeur(a)
    r["M08"] = _porte(a)
    r["M09"] = _marches(a)
    r["M10"] = _rampe(a)
    r["V06"] = _presence_et_type(a, "accueil_audiodescription_presence", "accueil_audiodescription")
    r["A07"] = _presence_et_type(a, "entree_dispositif_appel", "entree_dispositif_appel_type")
    for code in ("A02", "A03", "A04", "A05"):
        r[code] = _appareils_auditifs(a, code)
    r["C04"] = _personnel(a)
    r["C06"] = _outils_simplifies(a)
    return r


def est_renseignee(valeur, precision):
    """Règle de complétude : oui / non = renseigné ; inconnu = non ; mesure ou description exploitable = renseigné."""
    return valeur in ("oui", "non") or (valeur is None and bool(precision))
