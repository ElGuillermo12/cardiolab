"""Importació atòmica i accés a les fonts privades d'una activitat Garmin."""

import base64
import csv
import gzip
import hashlib
import io
import json
import re
import zipfile
from contextlib import closing
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pydantic import Field, ValidationError
from http.client import HTTPException, HTTPSConnection

from fastapi import APIRouter, Query, Response, UploadFile
from sqlalchemy import select

from . import garmin
from .db import GarminCredential, GarminImport, SessionLocal, Training
from .domain import METRICS, Model, Workout, Plan
from .garmin_fit import decode_fit
from .garmin_view import fit_rows, category_index, export_summary, field_category, overview, tables
from .metric_readings import resolve_workout
from .security import Auth, fail, sport_target

router = APIRouter()
JSON_LIMIT = 4 * 1024 * 1024
FIT_LIMIT = 8 * 1024 * 1024


class ImportOptions(Model):
    manual_distance: bool | None = None
    offset: int = Field(0, ge=0)


def source_failure(source):
    fail(502, f"No s’ha pogut recuperar {source} de Garmin. Torna a provar la importació.")


def fetch_source(path, token, source, limit):
    try:
        with closing(HTTPSConnection(garmin.TOKEN_HOST, timeout=16)) as connection:
            connection.request("GET", path, headers={"Authorization": f"Bearer {token}"})
            with connection.getresponse() as response:
                if response.status == 200:
                    body = response.read(limit + 1)
                    if len(body) <= limit:
                        return body
    except (OSError, HTTPException, ValueError):
        pass
    source_failure(source)


def fetch_json(path, token, source, expected):
    try:
        body = fetch_source(path, token, source, JSON_LIMIT)
        value = json.loads(body)
        if isinstance(value, expected):
            return value, body.decode("utf-8-sig")
    except (ValueError, RecursionError):
        pass
    source_failure(source)


def original_fit(content):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = [item for item in archive.infolist() if item.filename.lower().endswith(".fit")]
            if len(entries) == 1 and entries[0].file_size <= FIT_LIMIT:
                return archive.read(entries[0])
    except zipfile.BadZipFile:
        # El servei també pot lliurar directament el FIT.
        if content[8:12] == b".FIT":
            return content
    except (RuntimeError, NotImplementedError, OSError):
        pass
    source_failure("el fitxer FIT original")


def selected_workout(db, space_id, garmin_id):
    return db.scalar(select(Training).where(
        Training.space_id == space_id, Training.garmin_id == garmin_id,
    ))


def existing_import(db, row):
    if not db.get(GarminImport, (row.space_id, row.id)):
        fail(409, "Aquesta activitat de Garmin ja està vinculada a un entrenament de CardioLab.")
    return {"id": row.id}


def summary_doc(activity, data):
    start = activity["started_local"]
    if not start or date.fromisoformat(start[:10]) > date.today():
        fail(422, "Garmin no ha retornat una data d’inici vàlida.")
    readings = overview(data, include_charts=False)["summary"]
    metrics = {}
    for key, reading in readings.items():
        low, high = METRICS[key][2:]
        if low <= reading["value"] <= high:
            metrics[key] = {
                "value": reading["value"], "source": "fit" if data.get("origin") == "fit" else "garmin",
                "kind": "estimated" if key in {"calories_kcal", "speed_avg_kmh", "speed_max_kmh"} else "observed",
            }
    local = data.get("origin") == "fit"
    return Workout(
        id=activity["id"] if local else f"garmin-{activity['id']}", garmin_id=None if local else activity["id"],
        local_date=start[:10], local_time=start[11:19], date_source="Fitxer FIT" if local else "Garmin Connect",
        modality=activity["category"], resultado={"metrics": metrics},
    ).model_dump(mode="json")


@router.post("/api/garmin/activities/{garmin_id}/import", summary="Importa una activitat de Garmin Connect")
def import_activity(garmin_id: str, options: ImportOptions, auth: Auth):
    return sync_activity(garmin_id, options, auth)


@router.post("/api/workouts/{identifier}/refresh")
def refresh_activity(identifier: str, revision: int, auth: Auth):
    with SessionLocal() as db:
        account = garmin.athlete_account(db, auth)
        row = db.get(Training, (account.space_id, identifier))
        stored = db.get(GarminImport, (account.space_id, identifier))
        if not row or not stored or not row.garmin_id:
            fail(404, "La sessió no prové de Garmin Connect.")
        if revision != row.revision:
            fail(409, "La sessió ha canviat. Recarrega-la.")
        old = json.loads(gzip.decompress(stored.archive))
        options = ImportOptions(manual_distance=old.get("manual_distance"))
        activity_id = row.garmin_id
        fingerprint = hashlib.sha256(stored.archive).digest()
    return sync_activity(activity_id, options, auth, revision, fingerprint)


def sync_activity(garmin_id, options, auth, revision=None, fingerprint=None):
    if not re.fullmatch(r"[1-9][0-9]{0,18}", garmin_id):
        fail(422, "L’identificador de Garmin no és vàlid.")
    with SessionLocal() as db:
        account = garmin.athlete_account(db, auth)
        row = selected_workout(db, account.space_id, garmin_id)
        if row and revision is None:
            return existing_import(db, row)
    key, encrypted = garmin.read_key(auth)
    token = garmin.exchange(key)
    offset = options.offset
    seen = set()
    while True:
        rows = garmin.fetch_activities(token, offset) if offset else garmin.fetch_activities(token)
        listing = next((row for row in rows if type(row.get("activityId")) is int
                        and str(row["activityId"]) == garmin_id), None)
        if listing or len(rows) < 30:
            break
        marker = str(rows[0].get("activityId"))
        if marker in seen or len(seen) >= 100:
            fail(503, "No s’ha pogut localitzar l’activitat al llistat de Garmin.")
        seen.add(marker)
        offset += len(rows)
    supported = garmin.activity_summaries([listing]) if listing is not None else []
    if not supported:
        fail(404, "L’activitat no és al llistat recent de Cinta o Força de Garmin.")
    activity = supported[0]

    endpoint = f"/activity-service/activity/{garmin_id}"
    detail, detail_original = fetch_json(endpoint, token, "el detall JSON", dict)
    if str(detail.get("activityId")) != garmin_id or not isinstance(detail.get("summaryDTO"), dict):
        source_failure("el detall JSON")
    linked, linked_original = fetch_json(endpoint + "/workouts", token, "els entrenaments vinculats", list)
    content = fetch_source(f"/download-service/files/activity/{garmin_id}", token, "el fitxer FIT original", FIT_LIMIT)
    original = original_fit(content)
    try:
        decoded = decode_fit(original)
        if not any(group["rows"] and group["name"] in ("record", "session")
                   for group in decoded["messages"].values()):
            raise ValueError("FIT sense sessió ni mostres")
    except ValueError:
        fail(502, "No s’ha pogut descodificar el FIT original. Torna a provar la importació.")
    data = {
        "version": 1,
        "activity": activity,
        "manual_distance": True if options.manual_distance and activity["category"] == "treadmill" else None,
        "sources": {"listing": listing, "detail": detail, "workouts": linked},
        "original_json": {"detail": detail_original, "workouts": linked_original},
        "fit": decoded,
    }
    # Les capçaleres d'autenticació mai s'arxiven. Rebutja una eventual resposta
    # de l'origen que les reprodueixi en els continguts.
    try:
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
    except (ValueError, RecursionError):
        source_failure("les dades originals")
    if any(secret in part for secret in (key.encode(), token.encode())
           if len(secret) >= 16 for part in (payload, original)):
        source_failure("les dades originals")
    archive = gzip.compress(payload, mtime=0)
    if len(archive) + len(original) > 12 * 1024 * 1024:
        fail(413, "Les dades originals superen la mida admesa per a una importació.")
    doc = summary_doc(activity, data)

    # La mateixa fila de compte que usen les escriptures habituals serialitza
    # l'alta. La restricció única (espai, Garmin ID) protegeix la base de dades.
    with SessionLocal.begin() as db:
        account = garmin.athlete_account(db, auth, lock=True)
        row = selected_workout(db, account.space_id, garmin_id)
        if row and revision is None:
            return existing_import(db, row)
        credential = db.get(GarminCredential, account.id)
        if not credential or credential.encrypted_key != encrypted:
            fail(409, "La clau de Garmin ha canviat durant la importació.")
        if revision is not None:
            stored = db.get(GarminImport, (account.space_id, doc["id"]))
            if (not row or not stored or row.revision != revision or row.id != doc["id"]
                    or hashlib.sha256(stored.archive).digest() != fingerprint):
                fail(409, "La sessió ha canviat. Recarrega-la abans d’actualitzar.")
            doc["plan"] = row.document.get("plan")
            doc["resultado"]["assessment"] = row.document["resultado"].get("assessment")
            row.document = doc
            row.local_date = date.fromisoformat(doc["local_date"])
            row.revision += 1
            stored.archive, stored.fit = archive, original
            return {"id": row.id}
        if db.get(Training, (account.space_id, doc["id"])):
            fail(409, "Ja hi ha una sessió amb aquest identificador a CardioLab.")
        db.add(Training(space_id=account.space_id, id=doc["id"], garmin_id=garmin_id,
                        document=doc, local_date=date.fromisoformat(doc["local_date"])))
        db.flush()
        db.add(GarminImport(space_id=account.space_id, training_id=doc["id"], archive=archive, fit=original))
    return {"id": doc["id"]}


def load_import(auth, athlete_id, identifier):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        row = db.get(GarminImport, (space.id, identifier))
        if not row:
            fail(404, "Aquest entrenament no té una importació de Garmin Connect.")
        data = json.loads(gzip.decompress(row.archive))
        training = db.get(Training, (space.id, identifier))
        data["workout"] = training.document
        data.setdefault("origin", "garmin")
        return data, row.fit


@router.get("/api/workouts/{identifier}/garmin", summary="Consulta gràfics i taules de Garmin")
def data_view(identifier: str, auth: Auth, athlete_id: int | None = None):
    data, _ = load_import(auth, athlete_id, identifier)
    return {**overview(data), "origin": data["origin"], "tables": [table_view(item, 1) for item in tables(data)]}


def table_view(table, page):
    rows = table["rows"]
    start = (page - 1) * 20
    metadata = {k: v for k, v in table.items() if k not in ("rows", "originals")}
    metadata["fields"] = {name: {**info, "category": field_category(table, name)}
                          for name, info in table["fields"].items()}
    if "originals" in table:
        metadata["originals"] = table["originals"][start:start + 20]
    return {**metadata, "rows": rows[start:start + 20], "count": len(rows), "page": page}


def find_table(data, name):
    table = next((item for item in tables(data) if item["id"] == name), None)
    if table is None:
        fail(404, "No s’ha trobat la taula de Garmin.")
    return table


@router.get("/api/workouts/{identifier}/garmin/table", summary="Consulta una pàgina de dades de Garmin")
def table_page(identifier: str, auth: Auth, table: str, page: int = Query(1, ge=1), athlete_id: int | None = None):
    data, _ = load_import(auth, athlete_id, identifier)
    return table_view(find_table(data, table), page)


def json_cell(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


@router.get("/api/workouts/{identifier}/garmin/export", summary="Descarrega totes les dades o el FIT de Garmin")
def export(identifier: str, auth: Auth, format: str = "json", table: str | None = None, athlete_id: int | None = None):
    data, original = load_import(auth, athlete_id, identifier)
    if format == "fit":
        body, media = original, "application/octet-stream"
    elif format == "json":
        items = list(tables(data))
        json_tables = [
            {key: value for key, value in item.items() if key != "rows"}
            for item in items if item["source"] != "FIT"
        ]
        summary = export_summary(data)
        resolved, provenance = resolve_workout(data["workout"], summary=summary["metrics"])
        metrics = {}
        for key, reading in resolved["resultado"]["metrics"].items():
            if reading is None:
                continue
            archived = summary["metrics"].get(key, {})
            if archived.get("value") != reading["value"]:
                archived = {}
            metrics[key] = {
                "source": reading["source"], **archived, **provenance.get(key, {}),
                "value": reading["value"], "unit": METRICS[key][1], "kind": reading["kind"],
            }
        summary["metrics"] = metrics
        body = json_cell({
            "export_version": 2, "summary": summary,
            "categories": category_index(items),
            "missing_values": {"absent": "omitted key", "empty": "null", "zero": 0},
            **data, "json_fields": json_tables,
            "fit_original_base64": base64.b64encode(original).decode(),
        })
        media = "application/json"
    elif format == "csv":
        body, media = csv_bytes(find_table(data, table)), "text/csv"
    elif format == "zip":
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for index, item in enumerate(tables(data), 1):
                name = re.sub(r"[^a-zA-Z0-9_-]", "_", item["id"])[:100]
                archive.writestr(f"{index:02d}-{name}.csv", csv_bytes(item))
        body, media = stream.getvalue(), "application/zip"
    else:
        fail(422, "Tria JSON, CSV, ZIP o FIT.")
    return Response(body, media_type=media, headers={
        "Content-Disposition": f'attachment; filename="cardiolab-garmin.{format}"',
        "Cache-Control": "private, no-store",
    })


def csv_bytes(item):
    fields = item["fields"]
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter=";")
    # Una cel·la buida denota absència. Els literals JSON conserven null, "" i 0.
    writer.writerow(["Fila", *(json_cell(name) + (" (" + str(info["unit"]) + ")" if info["unit"] else "")
                               for name, info in fields.items())])
    for number, row in enumerate(item["rows"], 1):
        writer.writerow([number, *(json_cell(row[name]) if name in row else "" for name in fields)])
    return stream.getvalue().encode("utf-8-sig")


class PlanChange(Model):
    revision: int
    plan: Plan | None


@router.put("/api/workouts/{identifier}/plan")
def replace_plan(identifier: str, change: PlanChange, auth: Auth):
    with SessionLocal.begin() as db:
        _, space = sport_target(db, auth, write=True)
        row = db.get(Training, (space.id, identifier))
        if not row:
            fail(404, "No s’ha trobat la sessió.")
        if row.revision != change.revision:
            fail(409, "La sessió ha canviat. Recarrega-la.")
        document = row.document
        try:
            checked = Workout.model_validate({**document, "plan": change.plan})
            row.document = {**document, "plan": checked.plan.model_dump(mode="json") if checked.plan else None}
        except ValidationError:
            fail(422, "Revisa els identificadors dels trams i els objectius del pla.")
        row.revision += 1
        return {"revision": row.revision}


def save_archive(db, space_id, data, original):
    doc = summary_doc(data["activity"], data)
    archive = gzip.compress(json_cell(data).encode(), mtime=0)
    if len(archive) + len(original) > 12 * 1024 * 1024:
        fail(413, "El fitxer supera la mida admesa.")
    db.add(Training(space_id=space_id, id=doc["id"], garmin_id=doc["garmin_id"],
                    document=doc, local_date=date.fromisoformat(doc["local_date"])))
    db.flush()
    db.add(GarminImport(space_id=space_id, training_id=doc["id"], archive=archive, fit=original))
    return {"id": doc["id"]}


@router.post("/api/import-fit")
def import_fit(file: UploadFile, auth: Auth):
    with SessionLocal() as db:
        sport_target(db, auth, write=True)
    original = file.file.read(FIT_LIMIT + 1)
    if len(original) > FIT_LIMIT:
        fail(413, "El FIT supera els 8 MiB.")
    identifier = "fit-" + hashlib.sha256(original).hexdigest()
    try:
        data = {"version": 1, "origin": "fit", "manual_distance": None,
                "fit": decode_fit(original), "sources": {}}
        sessions = fit_rows(data, "session")
        if len(sessions) != 1:
            fail(422, "Cal un FIT amb una sola sessió.")
        session = sessions[0]
        kind = session.get("sub_sport")
        if kind == "strength_training":
            category = "strength"
        elif kind == "treadmill":
            category = "treadmill"
        elif session.get("sport") == "running":
            category = "outdoor"
        else:
            fail(422, "El FIT no correspon a cinta, cursa o força.")
        start = datetime.fromisoformat(session["start_time"]).astimezone(ZoneInfo("Europe/Madrid"))
        data["activity"] = {"id": identifier, "category": category,
                            "name": {"treadmill": "Entrenament en cinta", "strength": "Força",
                                     "outdoor": "Cursa exterior"}[category],
                            "started_local": start.replace(tzinfo=None).isoformat(timespec="seconds")}
    except (ValueError, KeyError, TypeError, IndexError, OverflowError, AttributeError):
        fail(422, "No s’ha pogut llegir el FIT. Comprova’n el format i la data.")
    with SessionLocal.begin() as db:
        _, space = sport_target(db, auth, write=True)
        if db.get(Training, (space.id, identifier)):
            if not db.get(GarminImport, (space.id, identifier)):
                fail(409, "L’identificador ja existeix.")
            return {"id": identifier}
        return save_archive(db, space.id, data, original)
