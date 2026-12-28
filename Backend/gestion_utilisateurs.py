"""Gestion des modérateurs en ligne de commande (il n'existe volontairement aucune route pour se donner ce rôle).

    python gestion_utilisateurs.py liste
    python gestion_utilisateurs.py moderateur awa@exemple.fr      (donne le rôle modérateur à un compte existant)
    python gestion_utilisateurs.py utilisateur awa@exemple.fr     (retire le rôle)
"""
import argparse
import sys

from config import DB_PATH
from database import connexion, init_db


def main(argv=None):
    p = argparse.ArgumentParser(description="Gérer les rôles des comptes.")
    p.add_argument("action", choices=["liste", "moderateur", "utilisateur"])
    p.add_argument("compte", nargs="?", help="e-mail ou pseudo du compte")
    p.add_argument("--db", default=DB_PATH)
    args = p.parse_args(argv)

    init_db(args.db)
    db = connexion(args.db)
    try:
        if args.action == "liste":
            for u in db.execute("SELECT id_utilisateur, pseudo, email, role FROM utilisateur ORDER BY id_utilisateur"):
                print(f"{u['id_utilisateur']:>4}  {u['role']:<11} {u['pseudo']}  <{u['email']}>")
            return
        if not args.compte:
            sys.exit("Indiquez l'e-mail ou le pseudo du compte.")
        with db:
            n = db.execute("UPDATE utilisateur SET role = ? WHERE email = ? OR minuscule(pseudo) = minuscule(?)",
                           (args.action, args.compte.lower(), args.compte)).rowcount
        if not n:
            sys.exit(f"Aucun compte « {args.compte} ».")
        print(f"{args.compte} : rôle « {args.action} ».")
    finally:
        db.close()


if __name__ == "__main__":
    main()
