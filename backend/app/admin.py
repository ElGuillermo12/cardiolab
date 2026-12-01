"""Ordres administratives interactives, sense credencials en arguments."""

import argparse
import getpass

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .accounts import create_account
from .db import Account, Attachment, SessionLocal
from .files import ROOT
from .security import hasher, revoke_sessions, username_key


def password():
    value = getpass.getpass("Contrasenya nova (mínim 12 caràcters): ")
    if len(value) < 12 or len(value) > 1024:
        raise SystemExit("La contrasenya ha de tenir entre 12 i 1.024 caràcters.")
    if value != getpass.getpass("Repeteix la contrasenya: "):
        raise SystemExit("Les contrasenyes no coincideixen.")
    return hasher.hash(value)


def main():
    parser = argparse.ArgumentParser(description="Administració de CardioLab")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-account", help="Crea un compte administrador")
    create.add_argument("--role", choices=["admin"], required=True)
    reset = commands.add_parser(
        "reset-password", help="Restableix la contrasenya d’un compte"
    )
    reset.add_argument("username", nargs="?")
    commands.add_parser("gc-files", help="Elimina adjunts orfes amb el backend aturat")
    args = parser.parse_args()
    try:
        if args.command == "create-account":
            username = input("Nom d’usuari: ")
            first = input("Nom: ").strip()
            last = input("Cognoms: ").strip()
            if not first or len(first) > 100 or len(last) > 150:
                raise SystemExit("Les dades del compte no són vàlides.")
            hashed = password()
            with SessionLocal.begin() as db:
                create_account(db, args.role, username, hashed, first, last)
            print("S’ha creat el compte administrador.")
        elif args.command == "reset-password":
            username = username_key(args.username or input("Nom d’usuari: "))
            hashed = password()
            with SessionLocal.begin() as db:
                account = db.scalar(
                    select(Account)
                    .where(Account.username == username)
                    .with_for_update()
                )
                if not account:
                    raise SystemExit("No s’ha trobat el compte.")
                account.password_hash = hashed
                account.revision += 1
                revoke_sessions(db, account.id)
            print(
                "S’ha restablert la contrasenya i s’han invalidat les sessions del compte."
            )
        else:
            with SessionLocal() as db:
                used = set(db.scalars(select(Attachment.digest)))
                count = 0
                for path in ROOT.glob("*"):
                    if path.is_file() and path.name not in used:
                        path.unlink()
                        count += 1
            print(f"S’han eliminat {count} fitxers sense referències.")
    except HTTPException as error:
        raise SystemExit(error.detail) from None
    except IntegrityError:
        raise SystemExit(
            "Les dades del compte entren en conflicte amb un compte existent."
        ) from None


if __name__ == "__main__":
    main()
