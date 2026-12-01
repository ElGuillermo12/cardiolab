"""Mostra estable, sense cap compte ni credencial associats."""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .db import Attachment, SessionLocal, Space, Training, Weight
from .domain import Workout
from .files import store_file, validate_file


def ensure_demo():
    try:
        with SessionLocal.begin() as db:
            if db.scalar(select(Space.id).where(Space.sample == "demo")) is not None:
                return
            space = Space(sample="demo", initialized=True, height_cm=172)
            db.add(space)
            db.flush()
            today = date.today()
            for index, (ago, seconds, meters, kg) in enumerate(
                [(21, 1560, 2450, 73.8), (14, 1680, 2780, 73.5), (3, 1800, 3060, 73.3)],
                start=1,
            ):
                day = today - timedelta(days=ago)
                identifier = f"mostra-{index}"
                document = Workout.model_validate(
                    {
                        "schema_version": 1,
                        "id": identifier,
                        "local_date": day,
                        "date_source": "Dades fictícies de CardioLab",
                        "plan": {
                            "objective": "Alternar caminada i trot suau",
                            "description": "Exemple fictici per consultar el pla i els resultats.",
                            "targets": {"duration_s": {"kind": "max", "value": 1800}},
                        },
                        "resultado": {
                            "metrics": {
                                key: {"source": "user", "value": value}
                                for key, value in {
                                    "duration_s": seconds,
                                    "distance_m": meters,
                                    "hr_avg_bpm": 120 + index,
                                    "hr_max_bpm": 145 + index,
                                }.items()
                            },
                            "segments": [
                                {
                                    "id": "caminar",
                                    "activity": "walk",
                                    "source": "user",
                                    "start_s": 0,
                                    "end_s": 600,
                                },
                                {
                                    "id": "trot",
                                    "activity": "run",
                                    "source": "user",
                                    "start_s": 600,
                                    "end_s": seconds,
                                    "speed_kmh": 7,
                                    "incline_pct": 1,
                                    "hr_avg_bpm": 134 + index,
                                },
                            ],
                            "samples": {
                                "hr_avg_bpm": [
                                    {"time_s": 0, "value": 95, "source": "user"},
                                    {"time_s": 600, "value": 118, "source": "user"},
                                    {
                                        "time_s": seconds,
                                        "value": 134 + index,
                                        "source": "user",
                                    },
                                ]
                            },
                            "assessment": {
                                "text": "Valoració fictícia de la sessió.",
                                "status": "favorable",
                            },
                        },
                    }
                ).model_dump(mode="json")
                db.add(
                    Training(
                        space_id=space.id,
                        id=identifier,
                        local_date=day,
                        document=document,
                    )
                )
                db.add(
                    Weight(
                        space_id=space.id,
                        id=identifier,
                        date=day,
                        kg=kg,
                        created_order=index,
                    )
                )
            db.flush()
            evidence = validate_file(
                "divisions-de-mostra.csv", b"tram;durada_s\ncaminar;600\ntrot;1200\n"
            )
            store_file(evidence)
            db.add(
                Attachment(
                    id="adjunt-de-mostra",
                    space_id=space.id,
                    training_id="mostra-3",
                    **{
                        key: value
                        for key, value in evidence.items()
                        if key != "content"
                    },
                )
            )
    except IntegrityError:
        # Una arrencada simultània pot haver completat la transacció primer.
        with SessionLocal() as db:
            if db.scalar(select(Space.id).where(Space.sample == "demo")) is None:
                raise
