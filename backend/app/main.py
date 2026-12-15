import csv
import hashlib
import io
import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import date, timedelta
from datetime import date as Date
from typing import Literal
from fastapi import (
    FastAPI,
    Request,
    Response,
    Form,
    File,
    UploadFile,
    HTTPException,
)
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from pydantic import ValidationError, Field
from sqlalchemy import select, delete, func
from .db import (
    SessionLocal,
    Account,
    Assignment,
    LoginSession,
    Weight,
    Training,
    GarminImport,
    Attachment,
    Receipt,
    engine,
)
from .metric_readings import archive_data, resolve_workout
from .domain import (
    Model,
    Workout,
    METRICS,
    merge_patch,
    compare,
    metric_value,
    activity_summary,
)
from .security import (
    Auth,
    current_account,
    fail,
    hasher,
    login,
    require_auth,
    revoke_sessions,
    sport_target,
    verify_password,
)
from .accounts import account_view, router as users_router
from .demo import ensure_demo
from .files import validate_file, store_file, ROOT, MAX_FILE, MAX_TOTAL
from .garmin import router as garmin_router
from .garmin_import import router as garmin_import_router
from .stats import statistics, sport_evolution


class UploadRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            if request.method == "POST" and request.url.path in [
                "/api/workouts",
                "/api/workouts/preview",
            ]:
                await run_in_threadpool(check_upload_access, request)
                if request.headers.get("content-type", "").startswith(
                    "multipart/form-data"
                ):
                    await request.form(
                        max_files=12, max_fields=8, max_part_size=4 * 1024 * 1024
                    )
            return await original(request)

        return handler


def check_upload_access(request):
    auth = require_auth(request)
    with SessionLocal() as db:
        if current_account(db, auth).role != "athlete":
            fail(403, "Aquest compte no pot modificar dades esportives.")


@asynccontextmanager
async def lifespan(_app):
    ensure_demo()
    yield


app = FastAPI(
    title="API de CardioLab",
    version="1.0.0",
    description="Registre privat de sessions cardiovasculars. Totes les rutes de dades requereixen sessió.",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
app.router.route_class = UploadRoute
app.include_router(users_router)
app.include_router(garmin_router)
app.include_router(garmin_import_router)


@app.middleware("http")
async def headers(request, call_next):
    try:
        content_length = int(request.headers.get("content-length", "0") or 0)
    except ValueError:
        return JSONResponse({"detail": "La mida de la petició no és vàlida."}, 422)
    if content_length > 48 * 1024 * 1024:
        return JSONResponse({"detail": "La càrrega supera el límit de 48 MiB."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.exception_handler(RequestValidationError)
async def request_error(request, exc):
    return JSONResponse(
        {
            "detail": "Revisa les dades: hi ha camps obligatoris, formats o valors que no són vàlids."
        },
        422,
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    defaults = {
        404: "No s’ha trobat el recurs.",
        405: "Aquesta operació no està disponible.",
        413: "La càrrega és massa gran.",
    }
    text = (
        exc.detail
        if isinstance(exc, HTTPException)
        else defaults.get(
            exc.status_code,
            "No s’ha pogut interpretar la petició. Revisa el format i la mida dels fitxers.",
        )
    )
    return JSONResponse({"detail": text}, exc.status_code)


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    logging.getLogger("cardiolab").error("request_failed type=%s", type(exc).__name__)
    return JSONResponse(
        {"detail": "No s’ha pogut completar l’operació. Torna-ho a provar."}, 500
    )


@app.get("/api/health", summary="Comprova el servei")
def health():
    with engine.connect() as conn:
        conn.exec_driver_sql("SELECT 1")
    return {"status": "ok"}


class Credentials(Model):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=1024)


@app.post("/api/login", summary="Inicia la sessió")
def sign_in(body: Credentials, request: Request, response: Response):
    return login(request, body.username, body.password, response)


@app.post("/api/logout", summary="Tanca la sessió")
def sign_out(auth: Auth, response: Response):
    with SessionLocal.begin() as db:
        db.execute(
            delete(LoginSession).where(LoginSession.token_hash == auth["token_hash"])
        )
    response.delete_cookie("cardiolab_session", path="/")
    return {"message": "S’ha tancat la sessió."}


def weight_dict(w):
    return {"id": w.id, "date": w.date.isoformat(), "kg": w.kg}


def new_weight(db, space_id, *, id, date, kg):
    # Les escriptures del mateix esportista es serialitzen amb el bloqueig del compte.
    order = (
        db.scalar(
            select(func.max(Weight.created_order)).where(Weight.space_id == space_id)
        )
        or 0
    ) + 1
    return Weight(space_id=space_id, id=id, date=date, kg=kg, created_order=order)


def weight_history(db, space_id):
    return [
        weight_dict(w)
        for w in db.scalars(
            select(Weight)
            .where(Weight.space_id == space_id)
            .order_by(Weight.date, Weight.created_order)
        )
    ]


def sample_date(db, space):
    return db.scalar(
        select(func.max(Training.local_date)).where(Training.space_id == space.id)
    )


def profile_view(db, account, space):
    w = db.scalar(
        select(Weight)
        .where(Weight.space_id == space.id)
        .order_by(Weight.date.desc(), Weight.created_order.desc())
        .limit(1)
    )
    reference = sample_date(db, space) if space.sample else None
    return {
        "first_name": account.first_name if account else "Esportista",
        "last_name": account.last_name if account else "de mostra",
        "height_cm": space.height_cm,
        "initialized": space.initialized,
        "last_weight": weight_dict(w) if w else None,
        "sample_date": reference.isoformat() if reference else None,
    }


@app.get("/api/me", summary="Consulta la identitat i els permisos vigents")
def me(auth: Auth):
    with SessionLocal() as db:
        account = current_account(db, auth)
        result = {**account_view(account), "csrf": auth["csrf"], "initialized": True}
        if account.role == "athlete":
            result.update(profile_view(db, *sport_target(db, auth)))
        if account.role == "coach":
            result["athletes"] = [
                account_view(athlete)
                for athlete in db.scalars(
                    select(Account)
                    .join(Assignment, Assignment.athlete_id == Account.id)
                    .where(Assignment.coach_id == account.id, Account.role == "athlete")
                    .order_by(Account.first_name, Account.last_name, Account.username)
                )
            ]
        return result


@app.get(
    "/api/sport-profile", summary="Consulta el perfil de l’espai esportiu autoritzat"
)
def sport_profile(auth: Auth, athlete_id: int | None = None):
    with SessionLocal() as db:
        return profile_view(db, *sport_target(db, auth, athlete_id))


class Profile(Model):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(max_length=150)
    height_cm: float = Field(ge=80, le=250)
    initial_weight_kg: float | None = Field(None, ge=20, le=400)
    date: Date | None = None


@app.put("/api/me", summary="Actualitza el perfil i completa el primer accés")
def update_profile(body: Profile, auth: Auth, athlete_id: int | None = None):
    with SessionLocal.begin() as db:
        a, space = sport_target(db, auth, athlete_id, write=True)
        if not space.initialized:
            if body.initial_weight_kg is None:
                fail(422, "Cal registrar el pes inicial.")
            day = body.date or date.today()
            if day > date.today():
                fail(422, "La data del pes no pot ser futura.")
            db.add(
                new_weight(
                    db,
                    space.id,
                    id="initial-profile",
                    date=day,
                    kg=body.initial_weight_kg,
                )
            )
            space.initialized = True
        first_name, last_name = body.first_name.strip(), body.last_name.strip()
        if not first_name:
            fail(422, "Cal indicar el nom.")
        if (a.first_name, a.last_name) != (first_name, last_name):
            a.first_name, a.last_name = first_name, last_name
            a.revision += 1
        space.height_cm = body.height_cm
    return {"message": "S’han desat les dades d’usuari."}


class PasswordChange(Model):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


@app.put("/api/password", summary="Canvia la contrasenya i invalida les sessions")
def password_change(body: PasswordChange, auth: Auth):
    with SessionLocal.begin() as db:
        a = current_account(db, auth, lock=True)
        if a.role == "admin":
            fail(
                403, "La contrasenya d’un administrador es gestiona des de la consola."
            )
        if a.role != "athlete":
            fail(
                403,
                "La contrasenya d’aquest compte es gestiona des del tauler o la consola.",
            )
        if not verify_password(body.current_password, a.password_hash):
            fail(422, "La contrasenya actual no és correcta.")
        a.password_hash = hasher.hash(body.new_password)
        a.revision += 1
        revoke_sessions(db, a.id)
    return {"message": "S’ha canviat la contrasenya. Torna a iniciar la sessió."}


class Weighing(Model):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    date: Date
    kg: float = Field(ge=20, le=400)


@app.post("/api/weights", summary="Registra o corregeix un pesatge")
def add_weight(body: Weighing, auth: Auth, athlete_id: int | None = None):
    if body.date > date.today():
        fail(422, "La data del pes no pot ser futura.")
    with SessionLocal.begin() as db:
        _, space = sport_target(db, auth, athlete_id, write=True)
        w = db.get(Weight, (space.id, body.id))
        if w:
            w.date, w.kg = body.date, body.kg
        else:
            db.add(new_weight(db, space.id, id=body.id, date=body.date, kg=body.kg))
    return body.model_dump(mode="json")


@app.get("/api/weights", summary="Consulta els pesatges")
def weights(auth: Auth, athlete_id: int | None = None):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        return weight_history(db, space.id)


@app.delete("/api/weights/{identifier}", summary="Suprimeix un pesatge")
def delete_weight(identifier: str, auth: Auth, athlete_id: int | None = None):
    with SessionLocal.begin() as db:
        _, space = sport_target(db, auth, athlete_id, write=True)
        w = db.get(Weight, (space.id, identifier))
        if not w:
            fail(404, "No s’ha trobat el pesatge.")
        db.delete(w)
    return {"message": "S’ha suprimit el pesatge."}


def attachment_dict(a):
    return {
        "id": a.id,
        "filename": a.filename,
        "mime": a.mime,
        "size": a.size,
        "role": a.role,
        "sha256": a.digest,
    }


def import_archives(db, space_id, identifiers):
    return dict(db.execute(
        select(GarminImport.training_id, GarminImport.archive).where(
            GarminImport.space_id == space_id,
            GarminImport.training_id.in_(identifiers),
        )
    ).all())


def view(db, row, archive=None):
    doc = row.document
    targets = (doc.get("plan") or {}).get("targets", {})
    resolved, provenance = resolve_workout(doc, archive_data(archive)) if targets else (doc, {})
    readings = resolved["resultado"]["metrics"]
    return {
        "document": doc,
        "revision": row.revision,
        "attachments": [
            attachment_dict(a)
            for a in db.scalars(
                select(Attachment)
                .where(
                    Attachment.space_id == row.space_id,
                    Attachment.training_id == row.id,
                )
                .order_by(Attachment.filename)
            )
        ],
        "comparisons": {
            key: {
                **compare(metric_value(resolved, key), target),
                "value": metric_value(resolved, key),
                "reading": readings.get(key),
                "provenance": provenance.get(key),
            }
            for key, target in targets.items() if target
        },
        "activity": activity_summary(doc),
    }


def parse_json(raw):
    try:
        value = json.loads(
            raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError())
        )
        if not isinstance(value, dict):
            raise ValueError()
        return value
    except (ValueError, RecursionError):
        fail(422, "El JSON no és vàlid. Cal un objecte de sessió individual.")


def differences(old, new, path=""):
    out = []
    for key in sorted(set(old) | set(new)):
        a, b = old.get(key), new.get(key)
        p = f"{path}.{key}" if path else key
        if a == b:
            continue
        if isinstance(a, dict) and isinstance(b, dict):
            out.extend(differences(a, b, p))
        else:
            out.append({"field": p, "before": a, "after": b})
    return out


def upload_bytes(files):
    if len(files) > 12:
        fail(413, "Pots afegir com a màxim 12 fitxers en cada operació.")
    return [(upload.filename or "", upload.file.read(MAX_FILE + 1)) for upload in files]


def doc_is_garmin_import(db, row):
    return bool(db.scalar(select(GarminImport.training_id).where(
        GarminImport.space_id == row.space_id, GarminImport.training_id == row.id,
    )))


def prepare(
    document, raw_files, imported, removed, db, space_id, expected_revision=None
):
    if len(document.encode()) > 4 * 1024 * 1024:
        fail(413, "El JSON supera el límit de 4 MiB.")
    patch = parse_json(document)
    if "id" not in patch:
        fail(422, "Cal un identificador estable de sessió.")
    if not isinstance(patch["id"], str) or len(patch["id"]) > 80:
        fail(422, "L’identificador de sessió no és vàlid.")
    existing = db.get(Training, (space_id, patch["id"]))
    external = patch.get("garmin_id")
    match = (
        db.scalar(
            select(Training).where(
                Training.space_id == space_id, Training.garmin_id == external
            )
        )
        if isinstance(external, str)
        else None
    )
    warnings = []
    if existing and match and existing.id != match.id:
        fail(409, "L’identificador de Garmin ja pertany a una altra sessió.")
    if not existing and match:
        existing = match
        warnings.append(
            "L’identificador de Garmin ja existeix: es corregirà la sessió existent."
        )
    if existing and doc_is_garmin_import(db, existing):
        fail(409, "Els resultats importats són de només lectura.")
    if expected_revision is not None and expected_revision != (
        existing.revision if existing else 0
    ):
        fail(
            409,
            "La sessió ha canviat. Recarrega-la i revisa els canvis abans de continuar.",
        )
    canonical_patch = {**patch, "id": existing.id} if existing else patch
    combined = merge_patch(existing.document if existing else {}, canonical_patch)
    try:
        normalized = Workout.model_validate(combined).model_dump(mode="json")
    except ValidationError as exc:
        issues = []
        for error in exc.errors():
            ctx = error.get("ctx", {})
            issues.append(
                str(ctx["error"])
                if "error" in ctx
                else "Hi ha un camp desconegut, un format incorrecte o un valor fora de rang."
            )
        fail(422, " ".join(dict.fromkeys(issues)))
    try:
        removals = json.loads(removed)
        if not isinstance(removals, list) or any(
            not isinstance(x, str) for x in removals
        ):
            raise ValueError()
    except ValueError:
        fail(422, "La llista de fitxers per suprimir no és vàlida.")
    current = (
        list(
            db.scalars(
                select(Attachment).where(
                    Attachment.space_id == space_id,
                    Attachment.training_id == existing.id,
                )
            )
        )
        if existing
        else []
    )
    if any(x not in [a.id for a in current] for x in removals):
        fail(422, "Un fitxer per suprimir no pertany a la sessió.")
    prepared = [validate_file(filename, content) for filename, content in raw_files]
    if imported:
        prepared.append(
            validate_file(
                "original-"
                + hashlib.sha256(document.encode()).hexdigest()[:16]
                + ".json",
                document.encode(),
                True,
            )
        )
    if sum(f["size"] for f in prepared) > MAX_TOTAL:
        fail(413, "El conjunt de fitxers supera els 40 MiB.")
    for other in db.scalars(
        select(Training).where(
            Training.space_id == space_id,
            Training.local_date == normalized["local_date"],
        )
    ):
        if other.id != normalized["id"] and metric_value(
            other.document, "duration_s"
        ) == metric_value(normalized, "duration_s"):
            warnings.append(
                "Hi ha una altra sessió amb la mateixa data i durada. Revisa si és un duplicat; es permeten diverses sessions al dia."
            )
    if not normalized["resultado"]["segments"]:
        warnings.append(
            "No hi ha trams confirmats: no es calcularan minuts caminant o corrent."
        )
    if not normalized["resultado"]["samples"]:
        warnings.append(
            "No hi ha mostres temporals. Les captures es conservaran com a evidència."
        )
    changes = differences(existing.document, normalized) if existing else []
    return normalized, existing, prepared, current, removals, warnings, changes


@app.post(
    "/api/workouts/preview", summary="Valida i previsualitza una sessió sense desar-la"
)
def preview(
    auth: Auth,
    document: str = Form(...),
    files: list[UploadFile] = File(default=[]),
    imported: bool = Form(False),
    removed: str = Form("[]"),
    expected_revision: int | None = Form(None),
    athlete_id: int | None = None,
):
    raw_files = upload_bytes(files)
    with SessionLocal.begin() as db:
        _, space = sport_target(db, auth, athlete_id, write=True)
        doc, existing, prepared, current, removals, warnings, changes = prepare(
            document, raw_files, imported, removed, db, space.id, expected_revision
        )
        return {
            "document": doc,
            "revision": existing.revision if existing else 0,
            "warnings": warnings,
            "changes": changes,
            "attachments": [attachment_dict(a) for a in current if a.id not in removals]
            + [{k: v for k, v in f.items() if k != "content"} for f in prepared],
            "removed": [a.filename for a in current if a.id in removals],
        }


@app.post(
    "/api/workouts", summary="Confirma de manera atòmica una sessió amb els fitxers"
)
def save_workout(
    auth: Auth,
    document: str = Form(...),
    request_id: str = Form(...),
    expected_revision: int = Form(...),
    files: list[UploadFile] = File(default=[]),
    imported: bool = Form(False),
    removed: str = Form("[]"),
    athlete_id: int | None = None,
):
    if not 1 <= len(request_id) <= 80:
        fail(422, "L’identificador d’operació no és vàlid.")
    raw_files = upload_bytes(files)
    with SessionLocal.begin() as db:
        _, space = sport_target(db, auth, athlete_id, write=True)
        # La signatura representa l’operació rebuda, independentment de l’estat actual.
        signature = hashlib.sha256(
            document.encode()
            + json.dumps(
                [
                    removed,
                    imported,
                    expected_revision,
                    [(n, hashlib.sha256(b).hexdigest()) for n, b in raw_files],
                ],
                sort_keys=True,
            ).encode()
        ).hexdigest()
        receipt = db.get(Receipt, (space.id, request_id))
        if receipt:
            if receipt.digest != signature:
                fail(
                    409,
                    "L’identificador d’operació ja s’ha utilitzat amb altres dades.",
                )
            return receipt.response
        doc, existing, prepared, current, removals, warnings, changes = prepare(
            document, raw_files, imported, removed, db, space.id, expected_revision
        )
        if existing:
            row = existing
            new_files = any(
                (f["digest"], f["filename"])
                not in {(a.digest, a.filename) for a in current if a.id not in removals}
                for f in prepared
            )
            if changes or new_files or removals:
                row.revision += 1
            row.document = doc
            row.local_date = date.fromisoformat(doc["local_date"])
            row.garmin_id = doc["garmin_id"]
        else:
            row = Training(
                space_id=space.id,
                id=doc["id"],
                garmin_id=doc["garmin_id"],
                local_date=date.fromisoformat(doc["local_date"]),
                document=doc,
                revision=1,
            )
            db.add(row)
            db.flush()
        for a in current:
            if a.id in removals:
                db.delete(a)
        db.flush()
        known = {(a.digest, a.filename) for a in current if a.id not in removals}
        for file in prepared:
            if (file["digest"], file["filename"]) in known:
                continue
            store_file(
                file
            )  # Escritura durable abans de la transacció; els orfes no són accessibles.
            db.add(
                Attachment(
                    space_id=space.id,
                    id=uuid.uuid4().hex,
                    training_id=row.id,
                    **{k: v for k, v in file.items() if k != "content"},
                )
            )
            known.add((file["digest"], file["filename"]))
        db.flush()
        answer = view(db, row)
        db.add(
            Receipt(
                space_id=space.id,
                key=request_id,
                digest=signature,
                training_id=row.id,
                response=answer,
            )
        )
        return answer


Modality = Literal["treadmill", "strength", "outdoor"]


def selection(db, space_id, start=None, end=None, day=None, order="desc", modality=None):
    if start and end and start > end:
        fail(422, "La data inicial no pot ser posterior a la final.")
    stmt = select(Training).where(Training.space_id == space_id)
    if start:
        stmt = stmt.where(Training.local_date >= start)
    if end:
        stmt = stmt.where(Training.local_date <= end)
    if day:
        stmt = stmt.where(Training.local_date == day)
    return sorted(
        (row for row in db.scalars(stmt) if not modality or row.document.get("modality", "treadmill") == modality),
        key=lambda row: (row.local_date, row.document.get("local_time") or "", row.id),
        reverse=order != "asc",
    )


@app.get("/api/workouts", summary="Consulta l’historial amb filtres de data local")
def workouts(
    auth: Auth,
    start: date | None = None,
    end: date | None = None,
    day: date | None = None,
    order: Literal["asc", "desc"] = "desc",
    modality: Modality | None = None,
    athlete_id: int | None = None,
):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        rows = selection(db, space.id, start, end, day, order, modality)
        archives = import_archives(db, space.id, [row.id for row in rows if row.document.get("plan")])
        return [view(db, row, archives.get(row.id)) for row in rows]


CSV_COLUMNS = [
    ("id", "Identificador"),
    ("local_date", "Data local"),
    ("status", "Estat"),
    ("objective", "Objectiu"),
    ("instructions", "Indicacions"),
    ("assessment", "Valoració"),
    ("assessment_status", "Estat de la valoració"),
]
LABELS = {
    "completed": "Completada",
    "partial": "Parcial",
    "interrupted": "Interrompuda",
    "favorable": "Favorable",
    "mixed": "Mixta",
    "unfavorable": "Desfavorable",
    "neutral": "Sense valoració",
    "garmin": "Garmin",
    "fit": "Fitxer FIT",
    "treadmill": "Cinta",
    "user": "Usuari",
    "calculated": "Càlcul",
    "unknown": "No registrat",
}


def safe_csv(value):
    if value is None:
        return ""
    text = str(value)
    return (
        "'" + text
        if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r"))
        else text
    )


def export_rows(db, rows, format, single=False):
    if format not in ["json", "csv"]:
        fail(422, "Tria el format CSV o JSON.")
    archives = import_archives(db, rows[0].space_id, [row.id for row in rows]) if rows else {}
    docs = [resolve_workout(row.document, archive_data(archives.get(row.id)))[0] for row in rows]
    filename = "cardiolab-sessio" if single else "cardiolab-sessions"
    if format == "json":
        data = docs[0] if single else {"schema_version": 1, "sessions": docs}
        body = json.dumps(data, ensure_ascii=False, indent=2)
        media = "application/json"
    else:
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, delimiter=";")
        headers = [label for _, label in CSV_COLUMNS]
        for key, (label, unit, *_) in METRICS.items():
            headers += [
                f"{label} ({unit})" if unit else label,
                f"Font: {label}",
                f"Objectiu: {label}",
                f"Diferència: {label}",
            ]
        headers += [
            "Minuts caminant confirmats",
            "Minuts corrent confirmats",
            "Trot continu confirmat (min)",
            "Cobertura completa de trams",
        ]
        writer.writerow(headers)
        for doc in docs:
            plan = doc.get("plan") or {}
            result = doc["resultado"]
            assessment = result.get("assessment") or {}
            activity = activity_summary(doc)
            flat = {
                **doc,
                "status": LABELS[doc["status"]],
                "objective": plan.get("objective"),
                "instructions": plan.get("instructions"),
                "assessment": assessment.get("text"),
                "assessment_status": LABELS.get(
                    assessment.get("status"), "Sense valoració"
                ),
            }
            cells = [safe_csv(flat.get(key)) for key, _ in CSV_COLUMNS]
            for key in METRICS:
                metric = result["metrics"].get(key)
                target = plan.get("targets", {}).get(key)
                target_text = (
                    ""
                    if not target
                    else f"{target['min']} – {target['max']}"
                    if target["kind"] == "range"
                    else f"{'≥ ' if target['kind'] == 'min' else '≤ ' if target['kind'] == 'max' else ''}{target['value']}"
                )
                cells += [
                    metric["value"] if metric else "",
                    LABELS[metric["source"]] if metric else "",
                    target_text,
                    compare(metric_value(doc, key), target)["difference"],
                ]
            cells += [
                activity[k] / 60 if activity[k] is not None else ""
                for k in ["walk_s", "run_s", "longest_run_s"]
            ] + ["Sí" if activity["complete"] else "No"]
            writer.writerow(cells)
        body = "\ufeff" + stream.getvalue()
        media = "text/csv"
    return Response(
        body,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}.{format}"'},
    )


@app.get("/api/export", summary="Exporta tot l’historial o el filtre complet")
def export_all(
    auth: Auth,
    format: str = "json",
    start: date | None = None,
    end: date | None = None,
    day: date | None = None,
    order: Literal["asc", "desc"] = "desc",
    modality: Modality | None = None,
    athlete_id: int | None = None,
):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        return export_rows(db, selection(db, space.id, start, end, day, order, modality), format)


@app.get("/api/workouts/{identifier}", summary="Consulta el detall d’una sessió")
def get_workout(identifier: str, auth: Auth, athlete_id: int | None = None):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        row = db.get(Training, (space.id, identifier))
        if not row:
            fail(404, "No s’ha trobat la sessió.")
        stored = db.get(GarminImport, (space.id, identifier))
        archived = stored is not None
        return {**view(db, row, stored.archive if archived else None), "garmin_import": archived and bool(row.garmin_id),
                "fit_import": archived and not row.garmin_id}


@app.get("/api/workouts/{identifier}/export", summary="Exporta una sessió")
def export_workout(
    identifier: str, auth: Auth, format: str = "json", athlete_id: int | None = None
):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        row = db.get(Training, (space.id, identifier))
        if not row:
            fail(404, "No s’ha trobat la sessió.")
        return export_rows(db, [row], format, True)


@app.delete(
    "/api/workouts/{identifier}",
    summary="Suprimeix la sessió i els vincles dels seus fitxers",
)
def remove_workout(
    identifier: str, auth: Auth, revision: int, athlete_id: int | None = None
):
    with SessionLocal.begin() as db:
        _, space = sport_target(db, auth, athlete_id, write=True)
        row = db.get(Training, (space.id, identifier))
        if not row:
            fail(404, "No s’ha trobat la sessió.")
        if row.revision != revision:
            fail(409, "La sessió ha canviat. Torna a carregar-la abans de suprimir-la.")
        db.execute(
            delete(Receipt).where(
                Receipt.space_id == space.id, Receipt.training_id == identifier
            )
        )
        db.delete(row)
    return {"message": "S’ha suprimit la sessió."}


@app.get("/api/attachments/{identifier}", summary="Descarrega un fitxer privat")
def attachment(
    identifier: str, auth: Auth, inline: bool = False, athlete_id: int | None = None
):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        a = db.scalar(
            select(Attachment).where(
                Attachment.id == identifier, Attachment.space_id == space.id
            )
        )
        if not a or not (ROOT / a.digest).is_file():
            fail(404, "No s’ha trobat el fitxer.")
        response = FileResponse(
            ROOT / a.digest,
            media_type=a.mime,
            filename=a.filename,
            content_disposition_type="inline"
            if inline and a.mime.startswith("image/")
            else "attachment",
        )
        response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return response


@app.get("/api/statistics", summary="Calcula volum, evolució, resposta cardíaca i pes")
def stats(
    auth: Auth,
    start: date | None = None,
    end: date | None = None,
    athlete_id: int | None = None,
):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        reference = sample_date(db, space) if space.sample else None
        end = end or reference or date.today()
        start = start or end - timedelta(days=89)
        if start > end or (end - start).days > 3660:
            fail(422, "El període ha de tenir entre 1 dia i 10 anys.")
        docs = [
            r.document
            for r in db.scalars(
                select(Training)
                .where(Training.space_id == space.id)
                .order_by(Training.local_date, Training.id)
            )
        ]
        result = statistics(docs, weight_history(db, space.id), start, end, today=reference)
        result["treadmill"] = statistics(
            [d for d in docs if d.get("modality", "treadmill") == "treadmill"],
            [], start, end, today=reference
        )
        selected = [d for d in docs if start.isoformat() <= d["local_date"] <= end.isoformat()]
        archives = import_archives(db, space.id, [d["id"] for d in selected])
        result["sport_evolution"] = sport_evolution(selected, archives)
        return result


@app.get("/api/metrics", summary="Consulta les mètriques i unitats del contracte")
def metrics(auth: Auth):
    return {
        key: {"label": v[0], "unit": v[1], "min": v[2], "max": v[3]}
        for key, v in METRICS.items()
    }


@app.get("/api/openapi.json", include_in_schema=False)
def openapi(auth: Auth):
    schema = app.openapi()
    workout = Workout.model_json_schema(ref_template="#/components/schemas/{model}")
    schema.setdefault("components", {}).setdefault("schemas", {}).update(
        workout.pop("$defs", {})
    )
    schema["components"]["schemas"]["Workout"] = workout
    return schema


@app.get("/api/docs", include_in_schema=False, response_class=HTMLResponse)
def docs(auth: Auth):
    import html

    entries = "".join(
        f"<li><strong>{html.escape(method.upper())} {html.escape(path)}</strong> · {html.escape(operation.get('summary', ''))}</li>"
        for path, methods in app.openapi()["paths"].items()
        for method, operation in methods.items()
    )
    return f'<!doctype html><html lang="ca"><meta charset="utf-8"><title>API de CardioLab</title><h1>API de CardioLab</h1><p>API privada. Les escriptures requereixen la galeta de sessió, Origin i X-CSRF-Token.</p><p><a href="/api/openapi.json">Consulta el contracte OpenAPI</a></p><ul>{entries}</ul></html>'


@app.get("/api/compare", summary="Compara dues sessions amb diferències descriptives")
def compare_sessions(
    auth: Auth, first: str, second: str, athlete_id: int | None = None
):
    with SessionLocal() as db:
        _, space = sport_target(db, auth, athlete_id)
        a = db.get(Training, (space.id, first))
        b = db.get(Training, (space.id, second))
        if not a or not b:
            fail(404, "No s’ha trobat una de les sessions.")
        archives = import_archives(db, space.id, [first, second])
        documents = [resolve_workout(row.document, archive_data(archives.get(row.id))) for row in (a, b)]
        result = {}
        for key in METRICS:
            left, right = (metric_value(doc, key) for doc, _ in documents)
            result[key] = {
                "first": left,
                "second": right,
                "difference": right - left if left is not None and right is not None else None,
                "first_reading": documents[0][0]["resultado"]["metrics"].get(key),
                "second_reading": documents[1][0]["resultado"]["metrics"].get(key),
                "first_provenance": documents[0][1].get(key),
                "second_provenance": documents[1][1].get(key),
            }
        return result
