"""
Tests de la base (Priorité 1) : migration d'une ancienne base, référentiel des 33 critères, conversion des valeurs
Acceslibre, import (sans perte), et compatibilité avec la future partie statistiques.

Lancer :   python -m pytest test_migration_import.py      (ou : python test_migration_import.py)
"""
import os
import sqlite3
import tempfile
import unittest

import outils_tests  # noqa: F401  (doit rester AVANT les autres imports du projet)

import import_acceslibre
import referentiel
from conversion_acceslibre import est_renseignee, reponses_acceslibre
from database import connexion, init_db

# L'ancien schéma, tel qu'il est sur la branche dev avant ces évolutions
SCHEMA_DEV = """
CREATE TABLE categorie (id_categorie INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE);
CREATE TABLE handicap (id_handicap INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE);
CREATE TABLE critere (id_critere INTEGER PRIMARY KEY AUTOINCREMENT, libelle TEXT NOT NULL,
                      id_handicap INTEGER NOT NULL REFERENCES handicap(id_handicap));
CREATE TABLE lieu (id_lieu INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL, adresse TEXT NOT NULL,
                   ville TEXT NOT NULL, code_postal TEXT NOT NULL, latitude REAL, longitude REAL, description TEXT,
                   id_categorie INTEGER NOT NULL REFERENCES categorie(id_categorie),
                   source TEXT NOT NULL DEFAULT 'Saisie manuelle', id_source TEXT, url_source TEXT);
CREATE UNIQUE INDEX idx_lieu_source ON lieu(source, id_source);
CREATE TABLE lieu_critere (id_lieu INTEGER NOT NULL REFERENCES lieu(id_lieu) ON DELETE CASCADE,
                           id_critere INTEGER NOT NULL REFERENCES critere(id_critere), "precision" TEXT,
                           PRIMARY KEY (id_lieu, id_critere));
CREATE TABLE utilisateur (id_utilisateur INTEGER PRIMARY KEY AUTOINCREMENT, pseudo TEXT NOT NULL UNIQUE,
                          email TEXT NOT NULL UNIQUE, mot_de_passe TEXT NOT NULL);
CREATE TABLE contribution (id_contribution INTEGER PRIMARY KEY AUTOINCREMENT,
                           id_lieu INTEGER NOT NULL REFERENCES lieu(id_lieu) ON DELETE CASCADE,
                           id_utilisateur INTEGER NOT NULL REFERENCES utilisateur(id_utilisateur),
                           commentaire TEXT, date TEXT NOT NULL DEFAULT (datetime('now')),
                           statut TEXT NOT NULL DEFAULT 'en attente');
INSERT INTO categorie (nom) VALUES ('Pharmacie');
INSERT INTO handicap (nom) VALUES ('Moteur'), ('Visuel'), ('Auditif'), ('Cognitif');
INSERT INTO critere (libelle, id_handicap) VALUES ('Rampe d''accès', 1), ('Ascenseur', 1), ('Boucle magnétique', 3),
                                                  ('Pictogrammes / FALC', 4);
INSERT INTO lieu (nom, adresse, ville, code_postal, id_categorie, source, id_source, url_source)
  VALUES ('Pharmacie A', '1 rue X', 'Montpellier', '34000', 1, 'Acceslibre', 'uuid-a', 'https://acceslibre.beta.gouv.fr/uuid/a/'),
         ('Lieu test', '2 rue Y', 'Paris', '75001', 1, 'Données de test', NULL, NULL);
INSERT INTO lieu_critere (id_lieu, id_critere, "precision") VALUES (1, 1, 'Rampe fixe à l''entrée'), (1, 2, NULL),
                                                                   (1, 3, NULL), (2, 4, 'Dessins');
"""


def base_ancienne(extra=""):
    """Crée une base au format de l'ancienne version et renvoie son chemin."""
    chemin = os.path.join(tempfile.mkdtemp(), "ancienne.db")
    db = sqlite3.connect(chemin)
    db.executescript(SCHEMA_DEV + extra)
    db.commit()
    db.close()
    return chemin


def requete(chemin, texte, *params):
    db = sqlite3.connect(chemin)
    try:
        return db.execute(texte, params).fetchall()
    finally:
        db.close()


# ---------------------------------------------------------------------------
class TestMigration(unittest.TestCase):
    def test_migration_conserve_les_donnees(self):
        chemin = base_ancienne()
        avant = requete(chemin, 'SELECT id_lieu, id_critere, "precision" FROM lieu_critere ORDER BY 1, 2')
        init_db(chemin)
        # aucune ligne perdue, mêmes précisions
        self.assertEqual(requete(chemin, 'SELECT id_lieu, id_critere, "precision" FROM lieu_critere ORDER BY 1, 2'), avant)
        # les lignes existantes valent « oui », avec la source de leur lieu et une date de mise à jour par défaut
        lignes = requete(chemin, "SELECT valeur, source, date_maj FROM lieu_critere ORDER BY id_lieu, id_critere")
        self.assertEqual([x[0] for x in lignes], ["oui"] * 4)
        self.assertEqual([x[1] for x in lignes], ["Acceslibre", "Acceslibre", "Acceslibre", "Données de test"])
        self.assertTrue(all(x[2] for x in lignes))
        # les anciens identifiants de critères sont conservés (le front et les contributions s'y réfèrent)
        self.assertEqual(requete(chemin, "SELECT id_critere, libelle FROM critere WHERE id_critere <= 4 ORDER BY 1"),
                         [(1, "Rampe d'accès"), (2, "Ascenseur"), (3, "Boucle magnétique"), (4, "Pictogrammes / FALC")])
        self.assertEqual(requete(chemin, "SELECT COUNT(*) FROM lieu")[0][0], 2)

    def test_migration_est_idempotente(self):
        chemin = base_ancienne()
        init_db(chemin)
        etat = [requete(chemin, f"SELECT * FROM {t} ORDER BY 1, 2") for t in
                ("critere", "lieu_critere", "handicap", "lieu", "contribution")]
        init_db(chemin)
        init_db(chemin)
        self.assertEqual([requete(chemin, f"SELECT * FROM {t} ORDER BY 1, 2") for t in
                          ("critere", "lieu_critere", "handicap", "lieu", "contribution")], etat)

    def test_anciens_criteres_rattaches_sans_doublon(self):
        chemin = base_ancienne()
        init_db(chemin)
        codes = dict(requete(chemin, "SELECT id_critere, code FROM critere WHERE id_critere <= 4"))
        self.assertEqual(codes, {1: "M10", 2: "M11", 3: "A02", 4: None})      # « Pictogrammes / FALC » : hors référentiel, gardé
        self.assertEqual(requete(chemin, "SELECT COUNT(*) FROM critere WHERE code IS NOT NULL")[0][0], 33)
        self.assertEqual(requete(chemin, "SELECT COUNT(*) FROM critere WHERE libelle = 'Ascenseur'")[0][0], 1)

    def test_nouvelles_tables_et_colonnes(self):
        chemin = base_ancienne()
        init_db(chemin)
        colonnes = lambda t: {r[1] for r in requete(chemin, f"PRAGMA table_info({t})")}  # noqa: E731
        self.assertTrue({"id_contribution", "type_contribution", "id_lieu", "motif", "utilisateur_id", "source_declaree",
                         "statut", "message_precision", "date_contribution", "information_generale", "nom_propose",
                         "adresse_proposee", "ville_proposee", "categorie_proposee"} <= colonnes("contribution"))
        self.assertEqual(colonnes("contribution_criteres"), {
            "id_contribution", "id_critere", "valeur_actuelle", "valeur_proposee", "description_proposee",
            "information_complementaire"})
        self.assertTrue({"id_contribution", "auteur", "message", "date"} <= colonnes("contribution_echanges"))
        self.assertTrue({"valeur", "valeur_source", "precision", "description", "information_complementaire", "source",
                         "date_maj"} <= colonnes("lieu_critere"))
        self.assertIn("role", colonnes("utilisateur"))
        # id_lieu doit pouvoir être NULL (ajout d'un établissement)
        info = {r[1]: r[3] for r in requete(chemin, "PRAGMA table_info(contribution)")}
        self.assertEqual(info["id_lieu"], 0)

    def test_ancienne_contribution_reprise(self):
        chemin = base_ancienne("""
            INSERT INTO utilisateur (pseudo, email, mot_de_passe) VALUES ('u', 'u@x.fr', 'hash');
            INSERT INTO contribution (id_lieu, id_utilisateur, commentaire, statut) VALUES (1, 1, 'Une remarque', 'en attente');
        """)
        init_db(chemin)
        ligne = requete(chemin, """SELECT type_contribution, id_lieu, utilisateur_id, information_generale, statut
                                   FROM contribution""")
        self.assertEqual(ligne, [("modification", 1, 1, "Une remarque", "en_attente")])
        self.assertEqual(requete(chemin, "SELECT name FROM sqlite_master WHERE name = 'contribution_ancienne'"), [])

    def test_contribution_de_la_version_precedente_reprise(self):
        """Le modèle « une contribution = un critère » (PR n°7) est converti en contribution + ligne contribution_criteres."""
        chemin = base_ancienne()
        db = sqlite3.connect(chemin)
        db.executescript("""
            DROP TABLE contribution;
            CREATE TABLE contribution (id_contribution INTEGER PRIMARY KEY AUTOINCREMENT, id_lieu INTEGER NOT NULL,
                id_critere INTEGER NOT NULL, motif TEXT NOT NULL, valeur TEXT NOT NULL, "precision" TEXT,
                statut TEXT NOT NULL DEFAULT 'en_attente', date_creation TEXT, date_decision TEXT);
            INSERT INTO contribution (id_lieu, id_critere, motif, valeur, "precision", statut, date_creation)
              VALUES (1, 2, 'signalement', 'non', 'Ascenseur en panne', 'validee', '2026-12-01 10:00:00');
        """)
        db.commit()
        db.close()
        init_db(chemin)
        self.assertEqual(requete(chemin, "SELECT motif, statut, date_contribution, type_contribution FROM contribution"),
                         [("erreur", "validee", "2026-12-01 10:00:00", "modification")])
        self.assertEqual(requete(chemin, """SELECT id_critere, valeur_proposee, description_proposee
                                            FROM contribution_criteres"""), [(2, "non", "Ascenseur en panne")])
        self.assertEqual(requete(chemin, "SELECT pseudo FROM utilisateur"), [("archive",)])   # contribution sans auteur connu

    def test_base_neuve(self):
        chemin = os.path.join(tempfile.mkdtemp(), "neuve.db")
        init_db(chemin)
        self.assertEqual(requete(chemin, "SELECT COUNT(*) FROM critere WHERE code IS NOT NULL")[0][0], 33)
        self.assertEqual(requete(chemin, "SELECT DISTINCT source FROM lieu_critere"), [("Données de test",)])


class TestReferentiel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chemin = os.path.join(tempfile.mkdtemp(), "ref.db")
        init_db(cls.chemin)
        cls.db = connexion(cls.chemin)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_33_criteres_repartis_par_famille(self):
        self.assertEqual(referentiel.compter_par_famille(self.db), {"Moteur": 13, "Visuel": 8, "Auditif": 7, "Cognitif": 5})
        self.assertEqual(sum(referentiel.EFFECTIFS.values()), 33)

    def test_chaque_critere_a_un_code_stable_et_sa_famille(self):
        for code, libelle, famille in referentiel.CRITERES:
            ligne = self.db.execute("""SELECT h.nom, c.type_reponse FROM critere c JOIN handicap h USING(id_handicap)
                                       WHERE c.code = ?""", (code,)).fetchone()
            self.assertIsNotNone(ligne, code)
            self.assertEqual(ligne[0], famille, code)
            self.assertEqual(ligne[1], "descriptif" if code in referentiel.DESCRIPTIFS else "booleen", code)
            self.assertEqual(code[0], {"Moteur": "M", "Visuel": "V", "Auditif": "A", "Cognitif": "C"}[famille])
        self.assertEqual(len({c[0] for c in referentiel.CRITERES}), 33)       # pas de doublon de code
        self.assertNotIn("C05", {c[0] for c in referentiel.CRITERES})          # retiré du référentiel final

    def test_sept_criteres_descriptifs(self):
        self.assertEqual(sorted(referentiel.DESCRIPTIFS), ["A07", "M04", "M07", "M08", "M09", "M10", "V06"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM critere WHERE type_reponse = 'descriptif'").fetchone()[0], 7)

    def test_retrouver_les_criteres_d_une_famille(self):
        codes = [r[0] for r in self.db.execute("""SELECT c.code FROM critere c JOIN handicap h USING(id_handicap)
                                                   WHERE h.nom = 'Auditif' AND c.code IS NOT NULL ORDER BY c.code""")]
        self.assertEqual(codes, ["A01", "A02", "A03", "A04", "A05", "A06", "A07"])


# ---------------------------------------------------------------------------
class TestConversion(unittest.TestCase):
    """Règles du référentiel (partie 7) : t/f/vide/absent, mesures, descriptions."""

    def test_t_f_vide_absent(self):
        self.assertEqual(reponses_acceslibre({"entree_plain_pied": "t"})["M06"], ("oui", "t", None))
        self.assertEqual(reponses_acceslibre({"entree_plain_pied": "f"})["M06"], ("non", "f", None))
        # cellule vide : inconnu, valeur_source = "" ; champ absent de l'export : inconnu, valeur_source = None
        self.assertEqual(reponses_acceslibre({"entree_plain_pied": None})["M06"], ("inconnu", "", None))
        self.assertEqual(reponses_acceslibre({})["M06"], ("inconnu", None, None))

    def test_une_absence_n_est_jamais_un_non(self):
        for a in ({}, {c: None for c in ("entree_plain_pied", "sanitaires_adaptes", "accueil_personnels")}):
            for code, (valeur, _, _) in reponses_acceslibre(a).items():
                self.assertEqual(valeur, "inconnu", code)

    def test_les_33_criteres_ont_toujours_une_reponse(self):
        self.assertEqual(set(reponses_acceslibre({})), {c[0] for c in referentiel.CRITERES})

    def test_largeur_porte_M07(self):
        self.assertEqual(reponses_acceslibre({"entree_largeur_mini": "90"})["M07"], (None, "90", "90 cm"))
        self.assertEqual(reponses_acceslibre({"entree_largeur_mini": "90.0"})["M07"][2], "90 cm")
        self.assertEqual(reponses_acceslibre({"entree_largeur_mini": None})["M07"], ("inconnu", "", None))

    def test_type_de_porte_M08(self):
        self.assertEqual(reponses_acceslibre({"entree_porte_type": "battante"})["M08"], (None, "battante", "battante"))

    def test_nombre_de_marches_M09(self):
        # plusieurs champs possibles pour ce critère : la valeur d'origine dit de quel champ elle vient
        self.assertEqual(reponses_acceslibre({"entree_marches": "1"})["M09"], (None, "entree_marches : 1", "1 marche"))
        self.assertEqual(reponses_acceslibre({"entree_marches": "3"})["M09"][2], "3 marches")
        r = reponses_acceslibre({"entree_marches": "1", "cheminement_ext_nombre_marches": "3"})["M09"]
        self.assertEqual(r[2], "1 marche (à l'entrée) ; 3 marches (sur le cheminement extérieur)")
        self.assertIn("entree_marches : 1", r[1])

    def test_rampe_M10(self):
        self.assertEqual(reponses_acceslibre({"cheminement_ext_rampe": "aucune"})["M10"][0], "non")
        r = reponses_acceslibre({"entree_marches_rampe": "fixe"})["M10"]
        self.assertEqual((r[0], r[2]), ("oui", "Rampe fixe à l'entrée"))
        r = reponses_acceslibre({"entree_marches_rampe": "aucune", "accueil_cheminement_rampe": "amovible"})["M10"]
        self.assertEqual((r[0], r[2]), ("oui", "Rampe amovible vers l'accueil"))
        self.assertEqual(reponses_acceslibre({"entree_marches_rampe": "bizarre"})["M10"][0], "inconnu")

    def test_pente_appel_audiodescription(self):
        r = reponses_acceslibre({"cheminement_ext_pente_presence": "t", "cheminement_ext_pente_degre_difficulte": "importante"})
        self.assertEqual((r["M04"][0], r["M04"][2]), ("oui", "importante"))
        r = reponses_acceslibre({"entree_dispositif_appel": "t", "entree_dispositif_appel_type": '["bouton", "interphone"]'})
        self.assertEqual((r["A07"][0], r["A07"][2]), ("oui", "bouton, interphone"))
        r = reponses_acceslibre({"accueil_audiodescription_presence": "t",
                                 "accueil_audiodescription": '["avec_équipement_permanent"]'})
        self.assertEqual((r["V06"][0], r["V06"][2]), ("oui", "avec équipement permanent"))

    def test_plusieurs_champs_pour_un_critere(self):
        r = reponses_acceslibre({"stationnement_pmr": "f", "stationnement_ext_pmr": "t"})["M01"]
        self.assertEqual((r[0], r[2]), ("oui", "À proximité"))
        self.assertIn("stationnement_pmr : f", r[1])
        self.assertEqual(reponses_acceslibre({"stationnement_pmr": "f", "stationnement_ext_pmr": "f"})["M01"][0], "non")
        self.assertEqual(reponses_acceslibre({"stationnement_pmr": "f", "stationnement_ext_pmr": None})["M01"][0], "non")

    def test_equipements_auditifs_A02_a_A05(self):
        r = reponses_acceslibre({"accueil_equipements_malentendants": '["bim", "lsf"]'})
        self.assertEqual((r["A02"][0], r["A02"][2], r["A03"][0], r["A04"][0], r["A05"][0]), ("oui", "fixe", "oui", "inconnu", "inconnu"))
        r = reponses_acceslibre({})
        self.assertEqual([r[c] for c in ("A02", "A03", "A04", "A05")], [("inconnu", None, None)] * 4)   # champ absent
        r = reponses_acceslibre({"accueil_equipements_malentendants": None})
        self.assertEqual(r["A02"], ("inconnu", "", None))                                                 # cellule vide

    def test_personnel_C04_et_C06(self):
        self.assertEqual(reponses_acceslibre({"accueil_personnels": "formés"})["C04"][0], "oui")
        self.assertEqual(reponses_acceslibre({"accueil_personnels": "non-formés"})["C04"][0], "non")
        self.assertEqual(reponses_acceslibre({"accueil_personnels": "aucun"})["C04"], ("inconnu", "aucun", None))
        self.assertEqual(reponses_acceslibre({"accueil_prise_en_charge_patients": "t"})["C06"], ("inconnu", "t", None))

    def test_regle_de_completude(self):
        self.assertTrue(est_renseignee("oui", None))
        self.assertTrue(est_renseignee("non", None))
        self.assertFalse(est_renseignee("inconnu", None))
        self.assertTrue(est_renseignee(None, "90 cm"))          # mesure exploitable
        self.assertFalse(est_renseignee(None, None))
        self.assertFalse(est_renseignee("inconnu", "texte"))    # une simple précision ne suffit pas


# ---------------------------------------------------------------------------
def fabriquer_xlsx(lignes, colonnes):
    from openpyxl import Workbook
    classeur = Workbook()
    feuille = classeur.active
    feuille.append(colonnes)
    for ligne in lignes:
        feuille.append([ligne.get(c) for c in colonnes])
    chemin = os.path.join(tempfile.mkdtemp(), "export.xlsx")
    classeur.save(chemin)
    return chemin


COLONNES = ["id", "name", "postal_code", "commune", "numero", "voie", "activite", "latitude", "longitude",
            "entree_plain_pied", "entree_largeur_mini", "entree_marches_rampe", "sanitaires_adaptes"]
LIGNES = [
    {"id": "u-1", "name": "Pharmacie A", "postal_code": "34000", "commune": "Montpellier", "numero": "1", "voie": "rue X",
     "activite": "Pharmacie", "latitude": 43.6, "longitude": 3.87, "entree_plain_pied": "t", "entree_largeur_mini": 90,
     "entree_marches_rampe": "aucune", "sanitaires_adaptes": None},
    {"id": "u-2", "name": "Café B", "postal_code": "34000", "commune": "Montpellier", "numero": "2", "voie": "rue Y",
     "activite": "Café", "latitude": 43.61, "longitude": 3.88, "entree_plain_pied": "f", "entree_largeur_mini": None,
     "entree_marches_rampe": None, "sanitaires_adaptes": "f"},
]


class TestImport(unittest.TestCase):
    def lancer(self, chemin_db, fichier):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            return import_acceslibre.main(["--fichier", fichier, "--db", chemin_db])

    def setUp(self):
        self.chemin = os.path.join(tempfile.mkdtemp(), "import.db")
        self.fichier = fabriquer_xlsx(LIGNES, COLONNES)

    def reponse(self, nom_lieu, code):
        return requete(self.chemin, """SELECT lc.valeur, lc.valeur_source, lc."precision", lc.source, lc.date_maj
              FROM lieu_critere lc JOIN lieu l USING(id_lieu) JOIN critere c USING(id_critere)
              WHERE l.nom = ? AND c.code = ?""", nom_lieu, code)[0]

    def test_import_des_33_criteres_par_lieu(self):
        stats = self.lancer(self.chemin, self.fichier)
        self.assertEqual(stats["ajouté"], 2)
        for nom in ("Pharmacie A", "Café B"):
            self.assertEqual(requete(self.chemin, """SELECT COUNT(*) FROM lieu_critere lc JOIN lieu l USING(id_lieu)
                                                     JOIN critere c USING(id_critere) WHERE l.nom = ? AND c.code IS NOT NULL""", nom)[0][0], 33)

    def test_valeurs_source_et_date(self):
        self.lancer(self.chemin, self.fichier)
        v, vs, p, source, date = self.reponse("Pharmacie A", "M06")
        self.assertEqual((v, vs, p, source), ("oui", "t", None, "Acceslibre"))
        self.assertTrue(date)
        self.assertEqual(self.reponse("Café B", "M06")[:2], ("non", "f"))
        self.assertEqual(self.reponse("Pharmacie A", "M07")[:3], (None, "90", "90 cm"))
        self.assertEqual(self.reponse("Pharmacie A", "M10")[0], "non")                   # « aucune » -> non
        self.assertEqual(self.reponse("Café B", "M10")[:2], ("inconnu", ""))             # cellule vide
        self.assertEqual(self.reponse("Pharmacie A", "M12")[:2], ("inconnu", ""))
        self.assertEqual(self.reponse("Pharmacie A", "V06")[:2], ("inconnu", None))      # colonne absente de l'export

    def test_reimporter_ne_cree_pas_de_doublon(self):
        self.lancer(self.chemin, self.fichier)
        avant = requete(self.chemin, "SELECT * FROM lieu_critere ORDER BY 1, 2")
        stats = self.lancer(self.chemin, self.fichier)
        self.lancer(self.chemin, self.fichier)
        self.assertEqual((stats["ajouté"], stats["mis à jour"]), (0, 2))
        apres = requete(self.chemin, "SELECT * FROM lieu_critere ORDER BY 1, 2")
        self.assertEqual(len(apres), len(avant))
        self.assertEqual(requete(self.chemin, "SELECT COUNT(*) FROM lieu WHERE source = 'Acceslibre'")[0][0], 2)

    def test_un_import_n_ecrase_jamais_une_contribution_validee(self):
        self.lancer(self.chemin, self.fichier)
        id_lieu, id_critere = requete(self.chemin, """SELECT l.id_lieu, c.id_critere FROM lieu l, critere c
                                                      WHERE l.nom = 'Pharmacie A' AND c.code = 'M06'""")[0]
        db = sqlite3.connect(self.chemin)
        db.execute("""UPDATE lieu_critere SET valeur = 'non', description = 'Marche de 5 cm', information_complementaire = 'Vu sur place',
                      source = 'Contribution', date_maj = '2026-12-10 10:00:00', id_contribution = 7
                      WHERE id_lieu = ? AND id_critere = ?""", (id_lieu, id_critere))
        db.commit()
        db.close()
        for _ in range(2):                    # « relancer l'import deux fois »
            self.lancer(self.chemin, self.fichier)
        ligne = requete(self.chemin, """SELECT valeur, description, information_complementaire, source, date_maj, id_contribution
                                        FROM lieu_critere WHERE id_lieu = ? AND id_critere = ?""", id_lieu, id_critere)[0]
        self.assertEqual(ligne, ("non", "Marche de 5 cm", "Vu sur place", "Contribution", "2026-12-10 10:00:00", 7))
        # les autres critères du lieu, eux, restent mis à jour par l'import
        self.assertEqual(self.reponse("Pharmacie A", "M07")[3], "Acceslibre")

    def test_un_import_conserve_descriptions_et_informations_complementaires(self):
        self.lancer(self.chemin, self.fichier)
        db = sqlite3.connect(self.chemin)
        db.execute("UPDATE lieu_critere SET description = 'Ma description', information_complementaire = 'Mon info' "
                   "WHERE valeur_source = '90'")
        db.commit()
        db.close()
        self.lancer(self.chemin, self.fichier)
        self.assertEqual(requete(self.chemin, """SELECT description, information_complementaire FROM lieu_critere
                                                 WHERE valeur_source = '90'"""), [("Ma description", "Mon info")])

    def test_un_import_ne_supprime_aucune_ligne_existante(self):
        init_db(self.chemin)
        db = sqlite3.connect(self.chemin)
        db.execute("INSERT INTO lieu (nom, adresse, ville, code_postal, id_categorie, source, id_source) "
                   "VALUES ('Pharmacie A', 'x', 'Montpellier', '34000', 1, 'Acceslibre', 'u-1')")
        db.execute("INSERT INTO lieu_critere (id_lieu, id_critere, \"precision\", valeur, source) "
                   "VALUES (5, 6, 'ancienne info', 'oui', 'Acceslibre')")   # critère hors référentiel (id 6)
        db.commit()
        db.close()
        self.lancer(self.chemin, self.fichier)
        self.assertEqual(requete(self.chemin, "SELECT \"precision\" FROM lieu_critere WHERE id_lieu = 5 AND id_critere = 6"),
                         [("ancienne info",)])


# ---------------------------------------------------------------------------
class TestCompatibiliteStatistiques(unittest.TestCase):
    """La partie statistiques (non développée ici) doit pouvoir se calculer directement sur lieu_critere :
    4 taux par famille, moyenne par ville, répartition oui / non / inconnu par critère, données publiques seulement."""

    @classmethod
    def setUpClass(cls):
        cls.chemin = os.path.join(tempfile.mkdtemp(), "stats.db")
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            import_acceslibre.main(["--fichier", fabriquer_xlsx(LIGNES, COLONNES), "--db", cls.chemin])
        cls.db = connexion(cls.chemin)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def taux(self, nom_lieu):
        """Complétude par famille, calculée à la demande à partir de lieu_critere (dénominateurs fixes du référentiel)."""
        lignes = self.db.execute("""
            SELECT h.nom AS famille, lc.valeur, lc."precision", lc.description
            FROM lieu l JOIN lieu_critere lc ON lc.id_lieu = l.id_lieu
            JOIN critere c ON c.id_critere = lc.id_critere JOIN handicap h ON h.id_handicap = c.id_handicap
            WHERE l.nom = ? AND c.code IS NOT NULL""", (nom_lieu,)).fetchall()
        renseignes = {f: 0 for f in referentiel.EFFECTIFS}
        for r in lignes:
            if est_renseignee(r["valeur"], r["precision"]):
                renseignes[r["famille"]] += 1
        return {f: (n, referentiel.EFFECTIFS[f]) for f, n in renseignes.items()}

    def test_quatre_taux_par_etablissement(self):
        # Pharmacie A : M06 oui, M07 90 cm (mesure), M10 non -> 3 critères moteur renseignés sur 13
        t = self.taux("Pharmacie A")
        self.assertEqual(t["Moteur"], (3, 13))
        self.assertEqual(set(t), {"Moteur", "Visuel", "Auditif", "Cognitif"})
        self.assertEqual({f: d for f, (_, d) in t.items()}, {"Moteur": 13, "Visuel": 8, "Auditif": 7, "Cognitif": 5})
        self.assertEqual(self.taux("Café B")["Moteur"], (2, 13))                 # M06 non, M12 non (f)

    def test_inconnu_n_est_pas_comptabilise(self):
        n_inconnu = self.db.execute("SELECT COUNT(*) FROM lieu_critere WHERE valeur = 'inconnu'").fetchone()[0]
        self.assertGreater(n_inconnu, 0)
        total = sum(n for n, _ in self.taux("Pharmacie A").values())
        self.assertEqual(total, 3)

    def test_moyenne_par_ville(self):
        moyennes = {}
        for nom in ("Pharmacie A", "Café B"):
            n, d = self.taux(nom)["Moteur"]
            moyennes.setdefault("Montpellier", []).append(100 * n / d)
        moyenne = sum(moyennes["Montpellier"]) / 2
        self.assertAlmostEqual(moyenne, (100 * 3 / 13 + 100 * 2 / 13) / 2)
        villes = self.db.execute("SELECT DISTINCT ville FROM lieu WHERE source = 'Acceslibre' AND ville <> ''").fetchall()
        self.assertEqual([v[0] for v in villes], ["Montpellier"])

    def test_repartition_oui_non_inconnu_par_critere(self):
        r = {code: (o, n, i) for code, o, n, i in self.db.execute("""
            SELECT c.code, SUM(lc.valeur = 'oui'), SUM(lc.valeur = 'non'), SUM(lc.valeur = 'inconnu')
            FROM critere c JOIN lieu_critere lc USING(id_critere) JOIN lieu l USING(id_lieu)
            WHERE c.code IS NOT NULL AND l.source = 'Acceslibre' GROUP BY c.code""")}
        self.assertEqual(r["M06"], (1, 1, 0))
        self.assertEqual(r["M12"], (0, 1, 1))     # Pharmacie A : cellule vide -> inconnu ; Café B : f -> non
        self.assertEqual(len(r), 33)

    def test_seules_les_donnees_publiques_comptent(self):
        """Une contribution non validée n'est dans aucune table utilisée par les calculs (lieu_critere)."""
        db = connexion(self.chemin)
        with db:
            db.execute("INSERT INTO utilisateur (pseudo, email, mot_de_passe) VALUES ('t', 't@x.fr', 'h')")
            db.execute("""INSERT INTO contribution (id_lieu, motif, utilisateur_id) VALUES (1, 'complement', 1)""")
            db.execute("""INSERT INTO contribution_criteres (id_contribution, id_critere, valeur_proposee)
                          VALUES (1, (SELECT id_critere FROM critere WHERE code = 'V01'), 'oui')""")
        db.close()
        self.assertEqual(self.taux("Pharmacie A")["Visuel"], (0, 8))


if __name__ == "__main__":
    unittest.main(verbosity=2)
