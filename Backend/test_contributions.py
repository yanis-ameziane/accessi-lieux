"""
Tests des comptes et des contributions (Priorités 1 et 2).

Lancer :   python -m pytest test_contributions.py      (ou : python test_contributions.py)
Chaque classe travaille sur une base neuve (données de test de seed.sql) : rien n'est partagé entre les classes.
"""
import os
import sqlite3
import tempfile
import unittest

import outils_tests  # noqa: F401  (doit rester AVANT l'import de l'application)

import config
from app import app
from database import init_db


def sql(requete, *params):
    db = sqlite3.connect(config.DB_PATH)
    try:
        return db.execute(requete, params).fetchall()
    finally:
        db.close()


class BaseContributions(unittest.TestCase):
    """Base neuve par classe de test + utilisateur, autre utilisateur et modérateur déjà inscrits."""

    @classmethod
    def setUpClass(cls):
        cls.ancien_chemin = config.DB_PATH
        cls.dossier = tempfile.mkdtemp()
        config.DB_PATH = os.path.join(cls.dossier, "contributions.db")
        init_db(config.DB_PATH)
        cls.client = app.test_client()
        cls.jeton = cls.inscrire("alice")
        cls.jeton_autre = cls.inscrire("bob")
        cls.jeton_mod = cls.inscrire("moderatrice")
        sqlite3.connect(config.DB_PATH).execute(
            "UPDATE utilisateur SET role = 'moderateur' WHERE pseudo = 'moderatrice'").connection.commit()

    @classmethod
    def tearDownClass(cls):
        config.DB_PATH = cls.ancien_chemin

    @classmethod
    def inscrire(cls, pseudo):
        r = cls.client.post("/auth/inscription", json={"pseudo": pseudo, "email": f"{pseudo}@exemple.fr",
                                                       "mot_de_passe": "motdepasse123"})
        assert r.status_code == 201, r.get_data(as_text=True)
        return r.get_json()["token"]

    @staticmethod
    def en_tete(jeton):
        return {"Authorization": f"Bearer {jeton}"}

    def contribuer(self, corps, id_lieu=1, jeton=None):
        return self.client.post(f"/lieux/{id_lieu}/contributions", json=corps,
                                headers=self.en_tete(jeton or self.jeton))

    def creer_valide(self, **plus):
        corps = {"motif": "complement", "criteres": [{"id_critere": 1, "valeur_proposee": "non"}], **plus}
        r = self.contribuer(corps)
        self.assertEqual(r.status_code, 201, r.get_data(as_text=True))
        return r.get_json()

    def erreur(self, reponse, code):
        self.assertEqual(reponse.status_code, code, reponse.get_data(as_text=True))
        self.assertTrue(reponse.is_json)
        self.assertIn("erreur", reponse.get_json())
        return reponse.get_json()

    def moderer(self, id_contribution, action, corps=None, jeton=None):
        return self.client.post(f"/contributions/{id_contribution}/{action}", json=corps,
                                headers=self.en_tete(jeton or self.jeton_mod))

    def lieu(self, id_lieu=1):
        return self.client.get(f"/lieux/{id_lieu}").get_json()


# ---------------------------------------------------------------------------
class TestComptes(BaseContributions):
    def test_inscription_et_connexion(self):
        r = self.client.post("/auth/inscription", json={"pseudo": "carla", "email": "Carla@Exemple.fr",
                                                        "mot_de_passe": "motdepasse123"})
        self.assertEqual(r.status_code, 201)
        d = r.get_json()
        self.assertEqual(d["utilisateur"]["role"], "utilisateur")      # le rôle ne se choisit pas à l'inscription
        self.assertEqual(d["utilisateur"]["email"], "carla@exemple.fr")
        self.assertNotIn("mot_de_passe", d["utilisateur"])
        stocke = sql("SELECT mot_de_passe FROM utilisateur WHERE pseudo = 'carla'")[0][0]
        self.assertNotIn("motdepasse123", stocke)                       # mot de passe haché
        r = self.client.post("/auth/connexion", json={"email": "carla@exemple.fr", "mot_de_passe": "motdepasse123"})
        self.assertEqual(r.status_code, 200)
        moi = self.client.get("/auth/moi", headers=self.en_tete(r.get_json()["token"]))
        self.assertEqual(moi.get_json()["pseudo"], "carla")

    def test_le_role_ne_peut_pas_etre_choisi_a_l_inscription(self):
        r = self.client.post("/auth/inscription", json={"pseudo": "pirate", "email": "p@exemple.fr",
                                                        "mot_de_passe": "motdepasse123", "role": "moderateur"})
        self.assertEqual(r.get_json()["utilisateur"]["role"], "utilisateur")

    def test_inscription_invalide_400(self):
        for corps in ({}, {"pseudo": "ab", "email": "x@y.fr", "mot_de_passe": "motdepasse123"},
                      {"pseudo": "dave", "email": "pas-un-mail", "mot_de_passe": "motdepasse123"},
                      {"pseudo": "dave", "email": "d@exemple.fr", "mot_de_passe": "court"},
                      {"pseudo": 5, "email": "d@exemple.fr", "mot_de_passe": "motdepasse123"}):
            with self.subTest(corps=corps):
                e = self.erreur(self.client.post("/auth/inscription", json=corps), 400)
                self.assertIn("champs", e)
        self.erreur(self.client.post("/auth/inscription", data="pas du json", content_type="text/plain"), 400)

    def test_doublons_409(self):
        e = self.erreur(self.client.post("/auth/inscription", json={
            "pseudo": "ALICE", "email": "autre@exemple.fr", "mot_de_passe": "motdepasse123"}), 409)
        self.assertIn("pseudo", e["champs"])
        self.erreur(self.client.post("/auth/inscription", json={
            "pseudo": "alice2", "email": "alice@exemple.fr", "mot_de_passe": "motdepasse123"}), 409)

    def test_mauvais_identifiants_401(self):
        self.erreur(self.client.post("/auth/connexion", json={"email": "alice@exemple.fr", "mot_de_passe": "faux"}), 401)
        self.erreur(self.client.post("/auth/connexion", json={"email": "inconnu@exemple.fr", "mot_de_passe": "x"}), 401)
        self.erreur(self.client.post("/auth/connexion", json={}), 400)

    def test_jeton_absent_ou_faux_401(self):
        self.erreur(self.client.get("/auth/moi"), 401)
        self.erreur(self.client.get("/auth/moi", headers={"Authorization": "Bearer n-importe-quoi"}), 401)
        self.erreur(self.client.get("/auth/moi", headers={"Authorization": "Basic abc"}), 401)
        self.erreur(self.client.get("/auth/moi", headers=self.en_tete(self.jeton + "x")), 401)

    def test_routes_de_moderation_401_403(self):
        self.erreur(self.client.get("/contributions"), 401)
        self.erreur(self.client.get("/contributions", headers=self.en_tete(self.jeton)), 403)
        self.assertEqual(self.client.get("/contributions", headers=self.en_tete(self.jeton_mod)).status_code, 200)
        for action in ("valider", "refuser", "demander-precisions"):
            with self.subTest(action=action):
                self.erreur(self.client.post(f"/contributions/1/{action}", json={}), 401)
                self.erreur(self.client.post(f"/contributions/1/{action}", json={}, headers=self.en_tete(self.jeton)), 403)


# ---------------------------------------------------------------------------
class TestCreation(BaseContributions):
    def test_contribution_multi_criteres_201(self):
        r = self.contribuer({"motif": "complement", "source_declaree": "Visite sur place",
                             "information_generale": "Entrée par la cour.",
                             "criteres": [{"id_critere": 1, "valeur_proposee": "non", "information_complementaire": "Rampe cassée"},
                                          {"id_critere": 5, "valeur_proposee": "oui", "description_proposee": "Bande sur 10 m"},
                                          {"id_critere": 7, "valeur_proposee": "inconnu"}]})
        self.assertEqual(r.status_code, 201, r.get_data(as_text=True))
        c = r.get_json()
        self.assertEqual(c["statut"], "en_attente")
        self.assertEqual(c["type_contribution"], "modification")
        self.assertEqual(c["auteur"]["pseudo"], "alice")
        self.assertEqual(c["lieu"]["id_lieu"], 1)
        self.assertEqual(len(c["criteres"]), 3)
        ligne = {x["id_critere"]: x for x in c["criteres"]}
        self.assertEqual(ligne[1]["information_complementaire"], "Rampe cassée")
        self.assertIsNone(ligne[1]["description_proposee"])                 # champs séparés
        self.assertEqual(ligne[5]["description_proposee"], "Bande sur 10 m")
        self.assertIsNone(ligne[5]["information_complementaire"])
        self.assertEqual(c["information_generale"], "Entrée par la cour.")   # séparée des critères
        # le serveur remplit la valeur actuelle (lieu 1 : rampe présente, bande podotactile absente de la base)
        self.assertEqual(ligne[1]["valeur_actuelle"], "oui")
        self.assertEqual(ligne[5]["valeur_actuelle"], "inconnu")
        self.assertEqual(sql("SELECT COUNT(*) FROM contribution_criteres WHERE id_contribution = ?", c["id_contribution"])[0][0], 3)

    def test_le_statut_est_impose_par_le_serveur(self):
        c = self.creer_valide(statut="validee", utilisateur_id=999, type_contribution="modification")
        self.assertEqual(c["statut"], "en_attente")
        self.assertEqual(c["auteur"]["pseudo"], "alice")                     # l'auteur est le compte connecté

    def test_utilisateur_identifie_obligatoire(self):
        r = self.client.post("/lieux/1/contributions", json={"motif": "erreur", "criteres": [{"id_critere": 1}]})
        self.erreur(r, 401)
        self.erreur(self.client.post("/contributions", json={"id_lieu": 1}), 401)

    def test_route_avec_id_lieu_dans_le_corps(self):
        r = self.client.post("/contributions", headers=self.en_tete(self.jeton),
                             json={"id_lieu": 2, "motif": "erreur", "criteres": [{"id_critere": 1}]})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["lieu"]["id_lieu"], 2)
        e = self.erreur(self.client.post("/contributions", headers=self.en_tete(self.jeton),
                                         json={"motif": "erreur", "criteres": [{"id_critere": 1}]}), 400)
        self.assertIn("id_lieu", e["champs"])

    def test_critere_par_code(self):
        c = self.contribuer({"motif": "complement", "criteres": [{"code": "M07", "description_proposee": "90 cm"}]}).get_json()
        self.assertEqual(c["criteres"][0]["code"], "M07")

    def test_une_modification_ne_cree_jamais_d_etablissement(self):
        avant = sql("SELECT COUNT(*) FROM lieu")[0][0]
        self.creer_valide()
        self.erreur(self.contribuer({"motif": "erreur", "criteres": [{"id_critere": 1}]}, id_lieu=99999), 404)
        self.assertEqual(sql("SELECT COUNT(*) FROM lieu")[0][0], avant)

    def test_erreur_valeur_facultative_complement_obligatoire(self):
        ok = self.contribuer({"motif": "erreur", "criteres": [{"id_critere": 1}]})
        self.assertEqual(ok.status_code, 201)                                # signaler sans connaître la correction
        e = self.erreur(self.contribuer({"motif": "complement", "criteres": [{"id_critere": 2}]}), 400)
        self.assertIn("criteres[0].valeur_proposee", e["champs"])
        # critère descriptif (M07) : une mesure suffit
        ok = self.contribuer({"motif": "complement", "criteres": [{"code": "M07", "description_proposee": "85 cm"}]})
        self.assertEqual(ok.status_code, 201)
        # mais un critère oui/non ne peut pas se contenter d'une description
        self.erreur(self.contribuer({"motif": "complement",
                                     "criteres": [{"id_critere": 2, "description_proposee": "texte"}]}), 400)

    def test_valeurs_autorisees(self):
        for valeur in ("oui", "non", "inconnu"):
            with self.subTest(valeur=valeur):
                self.assertEqual(self.contribuer({"motif": "complement", "criteres": [
                    {"id_critere": 2, "valeur_proposee": valeur}]}).status_code, 201)
        for valeur in ("je ne sais pas", "Oui", "OUI", "peut-etre", "", 1, True, ["oui"], "non_concerne"):
            with self.subTest(valeur=valeur):
                e = self.erreur(self.contribuer({"motif": "complement", "criteres": [
                    {"id_critere": 2, "valeur_proposee": valeur}]}), 400)
                self.assertIn("criteres[0].valeur_proposee", e["champs"])

    def test_aucun_critere_libre(self):
        avant = sql("SELECT COUNT(*) FROM critere")[0][0]
        for critere in ({"id_critere": 99999, "valeur_proposee": "oui"}, {"id_critere": "1", "valeur_proposee": "oui"},
                        {"id_critere": True, "valeur_proposee": "oui"}, {"code": "Z99", "valeur_proposee": "oui"},
                        {"libelle": "Nouveau critère inventé", "valeur_proposee": "oui"}, {"valeur_proposee": "oui"}):
            with self.subTest(critere=critere):
                self.erreur(self.contribuer({"motif": "complement", "criteres": [critere]}), 400)
        self.assertEqual(sql("SELECT COUNT(*) FROM critere")[0][0], avant)

    def test_champs_invalides_400_et_rien_n_est_enregistre(self):
        avant = sql("SELECT COUNT(*) FROM contribution")[0][0]
        mauvais = [
            {}, {"motif": "n-importe-quoi", "criteres": [{"id_critere": 1}]}, {"criteres": [{"id_critere": 1}]},
            {"motif": "erreur"},                                                    # ni critère ni information générale
            {"motif": "erreur", "criteres": []}, {"motif": "erreur", "criteres": "1"},
            {"motif": "erreur", "criteres": [1]}, {"motif": "erreur", "criteres": [{"id_critere": 1}, {"id_critere": 1}]},
            {"motif": "erreur", "criteres": [{"id_critere": 1}], "information_generale": 5},
            {"motif": "erreur", "criteres": [{"id_critere": 1}], "information_generale": "x" * 2001},
            {"motif": "erreur", "criteres": [{"id_critere": 1, "description_proposee": ["a"]}]},
            {"motif": "erreur", "criteres": [{"id_critere": 1, "information_complementaire": "x" * 1001}]},
            {"motif": "erreur", "criteres": [{"id_critere": 1}], "source_declaree": {"a": 1}},
            {"motif": "erreur", "type_contribution": "ajout_lieu", "criteres": [{"id_critere": 1}]},
            {"motif": "erreur", "type_contribution": "autre", "criteres": [{"id_critere": 1}]},
            {"motif": "erreur", "criteres": [{"id_critere": 1}] * 61},
        ]
        for corps in mauvais:
            with self.subTest(corps=str(corps)[:80]):
                e = self.erreur(self.contribuer(corps), 400)
                self.assertTrue(e.get("champs"), e)
        self.erreur(self.client.post("/lieux/1/contributions", headers=self.en_tete(self.jeton),
                                     data="pas du json", content_type="text/plain"), 400)
        self.erreur(self.client.post("/lieux/abc/contributions", headers=self.en_tete(self.jeton), json={}), 400)
        self.assertEqual(sql("SELECT COUNT(*) FROM contribution")[0][0], avant)

    def test_toutes_les_erreurs_sont_renvoyees_d_un_coup(self):
        e = self.erreur(self.contribuer({"motif": "x", "criteres": [{"id_critere": 99999}, {"id_critere": 1, "valeur_proposee": "?"}]}), 400)
        self.assertEqual(set(e["champs"]), {"motif", "criteres[0]", "criteres[1].valeur_proposee"})

    def test_information_generale_seule(self):
        r = self.contribuer({"motif": "complement", "information_generale": "Ouvert le dimanche.", "criteres": []})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["criteres"], [])

    def test_creation_atomique(self):
        """Si l'enregistrement d'une ligne échoue, la contribution parente n'est pas enregistrée non plus."""
        db = sqlite3.connect(config.DB_PATH)
        db.execute("""CREATE TRIGGER echec_test BEFORE INSERT ON contribution_criteres WHEN NEW.id_critere = 9
                      BEGIN SELECT RAISE(ABORT, 'panne simulée'); END""")
        db.commit()
        db.close()
        try:
            avant = sql("SELECT COUNT(*) FROM contribution")[0][0]
            r = self.contribuer({"motif": "complement", "criteres": [
                {"id_critere": 1, "valeur_proposee": "oui"}, {"id_critere": 9, "valeur_proposee": "oui"}]})
            self.erreur(r, 500)
            self.assertEqual(sql("SELECT COUNT(*) FROM contribution")[0][0], avant)
            self.assertEqual(sql("SELECT COUNT(*) FROM contribution_criteres WHERE id_contribution NOT IN "
                                 "(SELECT id_contribution FROM contribution)")[0][0], 0)
        finally:
            db = sqlite3.connect(config.DB_PATH)
            db.execute("DROP TRIGGER echec_test")
            db.commit()
            db.close()


# ---------------------------------------------------------------------------
class TestModeration(BaseContributions):
    def test_les_contributions_non_validees_ne_changent_pas_les_donnees_publiques(self):
        avant = self.lieu(1)
        c = self.creer_valide(information_generale="Info en attente")
        self.assertEqual(self.lieu(1), avant)                                # en_attente
        self.moderer(c["id_contribution"], "demander-precisions", {"message": "Pouvez-vous préciser ?"})
        self.assertEqual(self.lieu(1), avant)                                # a_preciser
        self.moderer(c["id_contribution"], "refuser", {"message": "Non"})
        self.assertEqual(self.lieu(1), avant)                                # refusee
        self.assertEqual(sql("SELECT COUNT(*) FROM lieu_information WHERE id_lieu = 1")[0][0], 0)

    def test_validation_integre_dans_lieu_critere(self):
        c = self.contribuer({"motif": "complement", "information_generale": "Entrée par la cour.", "criteres": [
            {"id_critere": 5, "valeur_proposee": "oui", "description_proposee": "Bande sur 10 m",
             "information_complementaire": "Posée en 2025"}]}, id_lieu=2).get_json()
        r = self.moderer(c["id_contribution"], "valider", {"message": "Merci"})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        self.assertEqual(r.get_json()["statut"], "validee")
        self.assertIsNotNone(r.get_json()["date_decision"])
        ligne = sql("""SELECT valeur, description, information_complementaire, source, date_maj, id_contribution
                       FROM lieu_critere WHERE id_lieu = 2 AND id_critere = 5""")[0]
        self.assertEqual(ligne[:4], ("oui", "Bande sur 10 m", "Posée en 2025", "Contribution"))   # champs séparés
        self.assertTrue(ligne[4])
        self.assertEqual(ligne[5], c["id_contribution"])
        fiche = self.lieu(2)
        rep = {x["code"]: x for x in fiche["reponses"]}["V02"]
        self.assertEqual((rep["valeur"], rep["source"]), ("oui", "Contribution"))
        self.assertEqual(rep["description"], "Bande sur 10 m")
        self.assertEqual(rep["information_complementaire"], "Posée en 2025")
        self.assertEqual([i["texte"] for i in fiche["informations_complementaires"]], ["Entrée par la cour."])
        self.assertEqual(fiche["informations_complementaires"][0]["source"], "Contribution")

    def test_la_valeur_d_origine_de_la_source_est_conservee(self):
        db = sqlite3.connect(config.DB_PATH)
        db.execute("UPDATE lieu_critere SET valeur_source = 't' WHERE id_lieu = 3 AND id_critere = 2")
        db.commit()
        db.close()
        c = self.contribuer({"motif": "erreur", "criteres": [{"id_critere": 2, "valeur_proposee": "non"}]}, id_lieu=3).get_json()
        self.moderer(c["id_contribution"], "valider")
        ligne = sql("SELECT valeur, valeur_source, source FROM lieu_critere WHERE id_lieu = 3 AND id_critere = 2")[0]
        self.assertEqual(ligne, ("non", "t", "Contribution"))

    def test_validation_d_un_non_retire_le_critere_de_la_liste_historique(self):
        """`criteres` (format d'origine) liste ce que le lieu possède : un « non » validé en sort,
        mais il apparaît dans `reponses`."""
        self.assertIn(1, [x["id_critere"] for x in self.lieu(4)["criteres"]])
        c = self.contribuer({"motif": "erreur", "criteres": [{"id_critere": 1, "valeur_proposee": "non"}]}, id_lieu=4).get_json()
        self.moderer(c["id_contribution"], "valider")
        fiche = self.lieu(4)
        self.assertNotIn(1, [x["id_critere"] for x in fiche["criteres"]])
        self.assertEqual({x["id_critere"]: x for x in fiche["reponses"]}[1]["valeur"], "non")

    def test_critere_descriptif_mesure_sans_valeur(self):
        c = self.contribuer({"motif": "complement", "criteres": [{"code": "M07", "description_proposee": "85 cm"}]}, id_lieu=3).get_json()
        self.moderer(c["id_contribution"], "valider")
        rep = {x["code"]: x for x in self.lieu(3)["reponses"]}["M07"]
        self.assertIsNone(rep["valeur"])                      # mesure sans seuil : ni oui, ni non, ni inconnu
        self.assertEqual(rep["precision"], "85 cm")
        self.assertTrue(rep["renseigne"])

    def test_erreur_sans_correction_ne_change_rien(self):
        avant = sql("SELECT * FROM lieu_critere WHERE id_lieu = 3 ORDER BY id_critere")
        c = self.contribuer({"motif": "erreur", "criteres": [{"id_critere": 2}]}, id_lieu=3).get_json()
        self.assertEqual(self.moderer(c["id_contribution"], "valider").status_code, 200)
        self.assertEqual(sql("SELECT * FROM lieu_critere WHERE id_lieu = 3 ORDER BY id_critere"), avant)

    def test_cycle_demande_de_precisions(self):
        c = self.creer_valide()
        id_c = c["id_contribution"]
        e = self.erreur(self.moderer(id_c, "demander-precisions", {}), 400)
        self.assertIn("message", e["champs"])
        r = self.moderer(id_c, "demander-precisions", {"message": "Quelle porte ?"})
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual((d["statut"], d["message_precision"]), ("a_preciser", "Quelle porte ?"))
        # seul l'auteur peut répondre ; une réponse vide est refusée
        self.erreur(self.client.post(f"/contributions/{id_c}/repondre", json={"message": "Moi"},
                                     headers=self.en_tete(self.jeton_autre)), 403)
        self.erreur(self.client.post(f"/contributions/{id_c}/repondre", json={}, headers=self.en_tete(self.jeton)), 400)
        r = self.client.post(f"/contributions/{id_c}/repondre", json={"message": "La porte principale."},
                             headers=self.en_tete(self.jeton))
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        d = r.get_json()
        self.assertEqual(d["statut"], "en_attente")                           # retour en modération
        self.assertEqual([(x["auteur"], x["type_echange"]) for x in d["echanges"]],
                         [("moderateur", "precision"), ("utilisateur", "reponse")])
        self.assertEqual(d["criteres"], c["criteres"])                        # la contribution initiale est intacte
        self.assertEqual(d["message_precision"], "Quelle porte ?")            # la demande reste consultable
        # on ne peut plus répondre quand rien n'est demandé
        self.erreur(self.client.post(f"/contributions/{id_c}/repondre", json={"message": "encore"},
                                     headers=self.en_tete(self.jeton)), 409)

    def test_transitions_interdites_409(self):
        c = self.creer_valide()["id_contribution"]
        self.assertEqual(self.moderer(c, "valider").status_code, 200)
        for action, corps in (("valider", None), ("refuser", None), ("demander-precisions", {"message": "x"})):
            with self.subTest(action=action):
                e = self.erreur(self.moderer(c, action, corps), 409)
                self.assertEqual(e["statut"], "validee")
        d = self.creer_valide()["id_contribution"]
        self.moderer(d, "refuser")
        self.erreur(self.moderer(d, "valider"), 409)                          # une contribution refusée ne devient pas publique
        f = self.creer_valide()["id_contribution"]
        self.moderer(f, "demander-precisions", {"message": "?"})
        self.erreur(self.moderer(f, "valider"), 409)                          # à préciser : pas de validation directe
        self.erreur(self.moderer(f, "demander-precisions", {"message": "?"}), 409)
        self.assertEqual(self.moderer(f, "refuser").status_code, 200)         # mais on peut refuser

    def test_historique_complet(self):
        c = self.creer_valide()["id_contribution"]
        self.moderer(c, "demander-precisions", {"message": "Précisez"})
        self.client.post(f"/contributions/{c}/repondre", json={"message": "Voilà"}, headers=self.en_tete(self.jeton))
        self.moderer(c, "valider", {"message": "OK"})
        d = self.client.get(f"/contributions/{c}", headers=self.en_tete(self.jeton)).get_json()
        self.assertEqual([x["type_echange"] for x in d["echanges"]], ["precision", "reponse", "validation"])
        self.assertTrue(all(x["date"] for x in d["echanges"]))

    def test_liste_par_statut_et_pagination(self):
        id_c = self.creer_valide()["id_contribution"]
        r = self.client.get("/contributions?statut=en_attente", headers=self.en_tete(self.jeton_mod))
        d = r.get_json()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(d), {"total", "page", "pages", "par_page", "contributions"})
        self.assertIn(id_c, [x["id_contribution"] for x in d["contributions"]])
        self.assertTrue(all(x["statut"] == "en_attente" for x in d["contributions"]))
        for statut in ("en_attente", "a_preciser", "validee", "refusee"):
            self.assertEqual(self.client.get(f"/contributions?statut={statut}", headers=self.en_tete(self.jeton_mod)).status_code, 200)
        for mauvais in ("statut=nimporte", "statut=", "page=0", "page=abc", "couleur=bleu"):
            with self.subTest(requete=mauvais):
                self.erreur(self.client.get(f"/contributions?{mauvais}", headers=self.en_tete(self.jeton_mod)), 400)
        self.erreur(self.client.get("/contributions?page=999", headers=self.en_tete(self.jeton_mod)), 404)

    def test_acces_aux_contributions_des_autres(self):
        id_c = self.creer_valide()["id_contribution"]
        self.assertEqual(self.client.get(f"/contributions/{id_c}", headers=self.en_tete(self.jeton)).status_code, 200)
        self.assertEqual(self.client.get(f"/contributions/{id_c}", headers=self.en_tete(self.jeton_mod)).status_code, 200)
        self.erreur(self.client.get(f"/contributions/{id_c}", headers=self.en_tete(self.jeton_autre)), 403)
        self.erreur(self.client.get("/contributions/999999", headers=self.en_tete(self.jeton_mod)), 404)
        self.erreur(self.client.get("/contributions/abc", headers=self.en_tete(self.jeton_mod)), 400)
        mes = self.client.get("/mes-contributions", headers=self.en_tete(self.jeton_autre)).get_json()
        self.assertEqual(mes["total"], 0)
        mes = self.client.get("/mes-contributions", headers=self.en_tete(self.jeton)).get_json()
        self.assertIn(id_c, [x["id_contribution"] for x in mes["contributions"]])

    def test_ancien_format_de_lieux_inchange(self):
        """GET /lieux et GET /lieux/<id> gardent leurs champs d'origine (les nouveaux sont seulement ajoutés)."""
        d = self.client.get("/lieux").get_json()
        self.assertEqual(set(d["lieux"][0]), {"id_lieu", "nom", "adresse", "ville", "code_postal",
                                              "latitude", "longitude", "description", "categorie"})
        fiche = self.lieu(1)
        for champ in ("id_lieu", "nom", "categorie", "adresse", "ville", "code_postal", "latitude", "longitude",
                      "description", "criteres", "source"):
            self.assertIn(champ, fiche)
        self.assertEqual(set(fiche["criteres"][0]), {"id_critere", "libelle", "handicap", "precision"})
        self.assertEqual(set(fiche["source"]), {"nom", "url"})


class TestCors(BaseContributions):
    def test_front_autorise_a_envoyer_le_jeton(self):
        r = self.client.options("/lieux/1/contributions", headers={
            "Origin": "http://127.0.0.1:5500", "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type"})
        self.assertEqual(r.headers.get("Access-Control-Allow-Origin"), "http://127.0.0.1:5500")
        self.assertIn("authorization", r.headers.get("Access-Control-Allow-Headers", "").lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
