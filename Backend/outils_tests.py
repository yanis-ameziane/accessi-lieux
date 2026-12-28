"""Préparation commune des tests : travailler sur une COPIE temporaire de la base, jamais sur accessibilite.db.

À importer EN PREMIER dans chaque fichier de test (avant `from app import app`), car l'application lit
l'emplacement de la base au moment de son import.
"""
import atexit
import os
import shutil
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))

if "ACCESSILIEUX_BASE_TEST" not in os.environ:
    _dossier = tempfile.mkdtemp()
    os.environ["ACCESSILIEUX_BASE_TEST"] = os.path.join(_dossier, "test.db")
    os.environ["DB_PATH"] = os.environ["ACCESSILIEUX_BASE_TEST"]
    atexit.register(shutil.rmtree, _dossier, ignore_errors=True)   # nettoyage à la fin des tests
    _source = os.path.join(BASE, "accessibilite.db")
    if os.path.exists(_source):
        shutil.copy(_source, os.environ["DB_PATH"])
