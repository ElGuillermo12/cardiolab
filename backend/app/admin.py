"""Ordres administratives interactives, sense credencials en arguments."""

import argparse
import getpass
from sqlalchemy import select, delete
from .db import SessionLocal, Account, LoginSession, Attachment
from .security import hasher
from .files import ROOT


def password():
    value = getpass.getpass("Contrasenya nova (mínim 12 caràcters): ")
    if len(value) < 12 or len(value) > 1024:
        raise SystemExit("La contrasenya ha de tenir entre 12 i 1.024 caràcters.")
    if value != getpass.getpass("Repeteix la contrasenya: "):
        raise SystemExit("Les contrasenyes no coincideixen.")
    return hasher.hash(value)


def main():
    parser = argparse.ArgumentParser(description="Administració de CardioLab")
    parser.add_argument(
        "command", choices=["create-account", "reset-password", "gc-files"]
    )
    args = parser.parse_args()
    with SessionLocal.begin() as db:
        account = db.scalar(select(Account).with_for_update())
        if args.command == "create-account":
            if account:
                raise SystemExit("Ja hi ha un compte. No es permet crear-ne un altre.")
            username = input("Nom d’usuari: ").strip()
            first = input("Nom: ").strip()
            last = input("Cognoms: ").strip()
            if (
                not username
                or len(username) > 80
                or not first
                or len(first) > 100
                or len(last) > 150
            ):
                raise SystemExit("Les dades del compte no són vàlides.")
            db.add(
                Account(
                    id=1,
                    username=username,
                    first_name=first,
                    last_name=last,
                    password_hash=password(),
                )
            )
            print("S’ha creat el compte privat.")
        elif args.command == "reset-password":
            if not account:
                raise SystemExit("Primer cal crear el compte.")
            account.password_hash = password()
            db.execute(delete(LoginSession))
            print("S’ha restablert la contrasenya i s’han invalidat les sessions.")
        else:
            # Executar amb el backend aturat per no competir amb càrregues.
            used = set(db.scalars(select(Attachment.digest)))
            count = 0
            for path in ROOT.glob("*"):
                if path.is_file() and path.name not in used:
                    path.unlink()
                    count += 1
            print(f"S’han eliminat {count} fitxers sense referències.")


if __name__ == "__main__":
    main()
