"""Mostra estable, sense cap compte ni credencial associats."""

from datetime import date, timedelta, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .db import Attachment, SessionLocal, Space, Training, Weight
from .domain import Workout
from .files import store_file, validate_file


def ensure_demo():
    try:
        with SessionLocal.begin() as db:
            existing = db.scalar(select(Space).where(Space.sample == "demo"))
            if existing:
                add_examples(db, existing.id)
                return
            space = Space(sample="demo", initialized=True, height_cm=172)
            db.add(space)
            db.flush()
            add_examples(db, space.id)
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


def example_fit(start, running):
    """Genera un FIT sintètic amb definicions de sessió i mostres cada segon."""
    import math
    import struct
    from garmin_fit_sdk import CrcCalculator

    def definition(local, message, fields):
        return struct.pack("<BBBHB", 64 + local, 0, 0, message, len(fields)) + bytes(
            n for field in fields for n in field)

    uint, small, byte = (4, 134), (2, 132), (1, 2)
    session = [(2, *uint), (5, 1, 0), (6, 1, 0), (8, *uint), (11, *small), (16, *byte), (17, *byte)]
    record = [(253, *uint), (3, *byte)]
    if running:
        session += [(9, *uint), (14, *small), (15, *small), (20, *small)]
        record += [(5, *uint), (6, *small), (7, *small), (4, *byte), (85, *small), (41, *small), (39, *small)]
    data = bytearray(definition(0, 18, session))
    data.extend(struct.pack("<BIBBIHBB", 0, start, 1 if running else 10, 1 if running else 20,
                            900000, 110 if running else 70, 125, 155))
    if running:
        data.extend(struct.pack("<IHHH", 180000, 2000, 2400, 155))
    data.extend(definition(1, 20, record))
    for t in range(901):
        wave = math.sin(t / 32)
        data.extend(struct.pack("<BIB", 1, start + t, int(125 + 30 * wave)))
        if running:
            data.extend(struct.pack("<IHHBHHH", t * 200, int(2000 + 400 * wave), int(155 + 45 * wave),
                                    int(75 + 5 * wave), int(8000 + 900 * wave), int(2400 - 150 * wave),
                                    int(60 + 8 * wave)))
    body = struct.pack("<BBHI4s", 12, 32, 2100, len(data), b".FIT") + data
    return body + struct.pack("<H", CrcCalculator.calculate_crc(body, 0, len(body)))


def add_examples(db, space_id):
    from .garmin_fit import decode_fit
    from .garmin_import import save_archive, json_cell
    for i, category in enumerate(("treadmill", "strength", "strength"), 1):
        key = str(80000 + i)
        if db.get(Training, (space_id, "garmin-" + key)):
            continue
        day = date.today() - timedelta(days=i)
        start = (day - date(1989, 12, 31)).days * 86400 + 10 * 3600
        running = i == 1
        original = example_fit(start, running)
        local = datetime(day.year, day.month, day.day, 10, tzinfo=timezone.utc).astimezone(
            ZoneInfo("Europe/Madrid")).replace(tzinfo=None).isoformat()
        activity = {"category": category, "id": key, "started_local": local,
                    "name": "Cinta de mostra" if running else "Força de mostra"}
        metrics = {"duration": 900, "averageHR": 125, "maxHR": 155, "calories": 110 if running else 70}
        if running:
            metrics.update(distance=1800, averageSpeed=2, maxSpeed=2.4, averagePower=155,
                           averageRunningCadenceInStepsPerMinute=150, strideLength=80)
        listing = {"activityId": int(key), "startTimeLocal": local, "activityName": activity["name"],
                   "activityType": {"typeKey": "treadmill_running" if running else "strength_training"},
                   **metrics, **{f"hrTimeInZone_{n}": x for n, x in enumerate([260, 230, 240, 170, 0], 1)}}
        detail = {"activityId": int(key), "summaryDTO": metrics}
        if running:
            detail["splitSummaries"] = [{"splitType": "rwd_walk", "duration": 300, "distance": 480},
                                        {"splitType": "rwd_run", "duration": 600, "distance": 1320}]
        save_archive(db, space_id, {"version": 1, "origin": "demo", "activity": activity,
                     "manual_distance": False, "fit": decode_fit(original),
                     "sources": {"listing": listing, "detail": detail, "workouts": []},
                     "original_json": {"detail": json_cell(detail), "workouts": "[]"}}, original)
        if i == 3:
            row = db.get(Training, (space_id, "garmin-" + key))
            row.document = Workout.model_validate({**row.document, "plan": {
                "objective": "Completar el circuit de força",
                "targets": {"duration_s": {"kind": "min", "value": 900}},
            }}).model_dump(mode="json")
