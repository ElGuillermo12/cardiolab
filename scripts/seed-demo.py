"""Dades fictícies per a proves locals, mai s’executa en arrencar l’aplicació."""

import os
from datetime import date
from pathlib import Path

from sqlalchemy import select

from app.accounts import create_account
from app.db import SessionLocal, Account, Space, Training, Weight
from app.domain import Workout
from app.security import hasher

if os.environ.get("ALLOW_SYNTHETIC_SEED") != "yes":
    raise SystemExit("Cal ALLOW_SYNTHETIC_SEED=yes per carregar dades fictícies.")
with SessionLocal.begin() as db:
    if db.scalar(select(Account.id).where(Account.role != "admin")):
        raise SystemExit(
            "La base de dades de proves ja conté comptes gestionables. Es conservaran les dades existents."
        )
    secret = os.environ.get("SYNTHETIC_PASSWORD")
    if not secret or len(secret) < 12:
        raise SystemExit("Cal SYNTHETIC_PASSWORD amb 12 caràcters o més.")
    account = create_account(
        db, "athlete", "prova", hasher.hash(secret), "Usuari", "Fictici"
    )
    space = db.get(Space, account.space_id)
    space.height_cm, space.initialized = 175, True
    for filename in ["sessio-completa.json", "sessio-parcial.json"]:
        d = Workout.model_validate_json(
            (Path(__file__).resolve().parent.parent / "examples" / filename).read_text()
        ).model_dump(mode="json")
        db.add(
            Training(
                space_id=space.id,
                id=d["id"],
                local_date=date.fromisoformat(d["local_date"]),
                document=d,
                revision=1,
            )
        )
    db.add(
        Weight(
            space_id=space.id,
            id="synthetic-w1",
            date=date(2026, 11, 1),
            kg=74,
            created_order=1,
        )
    )
    db.add(
        Weight(
            space_id=space.id,
            id="synthetic-w2",
            date=date(2026, 11, 15),
            kg=73.7,
            created_order=2,
        )
    )
print("S’han carregat dues sessions i dos pesatges ficticis.")
