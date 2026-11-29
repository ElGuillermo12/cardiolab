"""Dades fictícies per a proves locals, mai s’executa en arrencar l’aplicació."""

import json
import os
from pathlib import Path
from sqlalchemy import select
from app.db import SessionLocal, Account, Training, Weight
from app.domain import Workout
from app.security import hasher
from datetime import date

if os.environ.get("ALLOW_SYNTHETIC_SEED") != "yes":
    raise SystemExit("Cal ALLOW_SYNTHETIC_SEED=yes per carregar dades fictícies.")
with SessionLocal.begin() as db:
    if db.scalar(select(Account)) or db.scalar(select(Training)):
        raise SystemExit(
            "La base de dades ha d’estar buida. No es modificarà cap dada existent."
        )
    secret = os.environ.get("SYNTHETIC_PASSWORD")
    if not secret or len(secret) < 12:
        raise SystemExit("Cal SYNTHETIC_PASSWORD amb 12 caràcters o més.")
    db.add(
        Account(
            id=1,
            username="prova",
            password_hash=hasher.hash(secret),
            first_name="Usuari",
            last_name="Fictici",
            height_cm=175,
            initialized=True,
        )
    )
    for filename in ["sessio-completa.json", "sessio-parcial.json"]:
        d = Workout.model_validate_json(
            (Path(__file__).resolve().parent.parent / "examples" / filename).read_text()
        ).model_dump(mode="json")
        db.add(
            Training(
                id=d["id"],
                local_date=date.fromisoformat(d["local_date"]),
                document=d,
                revision=1,
            )
        )
    db.add(Weight(id="synthetic-w1", date=date(2026, 11, 1), kg=74, created_order=1))
    db.add(Weight(id="synthetic-w2", date=date(2026, 11, 15), kg=73.7, created_order=2))
print("S’han carregat dues sessions i dos pesatges ficticis.")
