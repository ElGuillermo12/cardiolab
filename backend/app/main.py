import csv
import hashlib
import io
import json
import logging
import uuid
from datetime import date, timedelta
from datetime import date as Date
from typing import Annotated
from fastapi import (
    FastAPI,
    Depends,
    Request,
    Response,
    Form,
    File,
    UploadFile,
    HTTPException,
)
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from pydantic import ValidationError, Field
from sqlalchemy import select, delete, func
from .db import (
    SessionLocal,
    Account,
    LoginSession,
    Weight,
    Training,
    Attachment,
    Receipt,
    engine,
)
from .domain import (
    Model,
    Workout,
    METRICS,
    merge_patch,
    compare,
    metric_value,
    activity_summary,
)
from .security import require_auth, login, fail, hasher, verify_password
from .files import validate_file, store_file, ROOT, MAX_FILE, MAX_TOTAL
from .stats import statistics


class UploadRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request: Request):
            if request.method == "POST" and request.url.path in [
                "/api/workouts",
                "/api/workouts/preview",
            ]:
                require_auth(request)
                if request.headers.get("content-type", "").startswith(
                    "multipart/form-data"
                ):
                    await request.form(
                        max_files=12, max_fields=8, max_part_size=4 * 1024 * 1024
                    )
            return await original(request)

        return handler


app = FastAPI(
    title="API de CardioLab",
    version="1.0.0",
    description="Registre privat de sessions cardiovasculars. Totes les rutes de dades requereixen sessió.",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.router.route_class = UploadRoute
Auth = Annotated[dict, Depends(require_auth)]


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


def new_weight(db, *, id, date, kg):
    # Els dos fluxos d’alta ja bloquegen el compte, incloent-hi les altes simultànies.
    order = (db.scalar(select(func.max(Weight.created_order))) or 0) + 1
    return Weight(id=id, date=date, kg=kg, created_order=order)


def weight_history(db):
    return [
        weight_dict(w)
        for w in db.scalars(select(Weight).order_by(Weight.date, Weight.created_order))
    ]


@app.get("/api/me", summary="Consulta les dades d’usuari")
def me(auth: Auth):
    with SessionLocal() as db:
        a = db.get(Account, auth["account_id"])
        w = db.scalar(
            select(Weight)
            .order_by(Weight.date.desc(), Weight.created_order.desc())
            .limit(1)
        )
        return {
            "username": a.username,
            "first_name": a.first_name,
            "last_name": a.last_name,
            "height_cm": a.height_cm,
            "initialized": a.initialized,
            "last_weight": weight_dict(w) if w else None,
            "csrf": auth["csrf"],
        }


class Profile(Model):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(max_length=150)
    height_cm: float = Field(ge=80, le=250)
    initial_weight_kg: float | None = Field(None, ge=20, le=400)
    date: Date | None = None


@app.put("/api/me", summary="Actualitza el perfil i completa el primer accés")
def update_profile(body: Profile, auth: Auth):
    with SessionLocal.begin() as db:
        a = db.scalar(
            select(Account).where(Account.id == auth["account_id"]).with_for_update()
        )
        if not a.initialized:
            if body.initial_weight_kg is None:
                fail(422, "Cal registrar el pes inicial.")
            day = body.date or date.today()
            if day > date.today():
                fail(422, "La data del pes no pot ser futura.")
            db.add(
                new_weight(
                    db, id="initial-profile", date=day, kg=body.initial_weight_kg
                )
            )
            a.initialized = True
        a.first_name = body.first_name.strip()
        a.last_name = body.last_name.strip()
        a.height_cm = body.height_cm
        if not a.first_name:
            fail(422, "Cal indicar el nom.")
    return {"message": "S’han desat les dades d’usuari."}


class PasswordChange(Model):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


@app.put("/api/password", summary="Canvia la contrasenya i invalida les sessions")
def password_change(body: PasswordChange, auth: Auth):
    with SessionLocal.begin() as db:
        a = db.scalar(
            select(Account).where(Account.id == auth["account_id"]).with_for_update()
        )
        if not verify_password(body.current_password, a.password_hash):
            fail(422, "La contrasenya actual no és correcta.")
        a.password_hash = hasher.hash(body.new_password)
        db.execute(delete(LoginSession))
    return {"message": "S’ha canviat la contrasenya. Torna a iniciar la sessió."}


class Weighing(Model):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    date: Date
    kg: float = Field(ge=20, le=400)


@app.post("/api/weights", summary="Registra o corregeix un pesatge")
def add_weight(body: Weighing, auth: Auth):
    if body.date > date.today():
        fail(422, "La data del pes no pot ser futura.")
    with SessionLocal.begin() as db:
        db.scalar(
            select(Account).where(Account.id == auth["account_id"]).with_for_update()
        )
        w = db.get(Weight, body.id)
        if w:
            w.date, w.kg = body.date, body.kg
        else:
            db.add(new_weight(db, id=body.id, date=body.date, kg=body.kg))
    return body.model_dump(mode="json")


@app.get("/api/weights", summary="Consulta els pesatges")
def weights(auth: Auth):
    with SessionLocal() as db:
        return weight_history(db)


@app.delete("/api/weights/{identifier}", summary="Suprimeix un pesatge")
def delete_weight(identifier: str, auth: Auth):
    with SessionLocal.begin() as db:
        w = db.get(Weight, identifier)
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


def view(db, row):
    doc = row.document
    return {
        "document": doc,
        "revision": row.revision,
        "attachments": [
            attachment_dict(a)
            for a in db.scalars(
                select(Attachment)
                .where(Attachment.training_id == row.id)
                .order_by(Attachment.filename)
            )
        ],
        "comparisons": {
            key: compare(metric_value(doc, key), target)
            for key, target in (doc.get("plan") or {}).get("targets", {}).items()
            if target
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


async def prepare(document, files, imported, removed, db, expected_revision=None):
    if len(document.encode()) > 4 * 1024 * 1024:
        fail(413, "El JSON supera el límit de 4 MiB.")
    patch = parse_json(document)
    if "id" not in patch:
        fail(422, "Cal un identificador estable de sessió.")
    if not isinstance(patch["id"], str) or len(patch["id"]) > 80:
        fail(422, "L’identificador de sessió no és vàlid.")
    existing = db.get(Training, patch["id"])
    external = patch.get("garmin_id")
    match = (
        db.scalar(select(Training).where(Training.garmin_id == external))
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
            db.scalars(select(Attachment).where(Attachment.training_id == existing.id))
        )
        if existing
        else []
    )
    if any(x not in [a.id for a in current] for x in removals):
        fail(422, "Un fitxer per suprimir no pertany a la sessió.")
    prepared = []
    if len(files) > 12:
        fail(413, "Pots afegir com a màxim 12 fitxers en cada operació.")
    for upload in files:
        content = await upload.read(MAX_FILE + 1)
        prepared.append(validate_file(upload.filename or "", content))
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
        select(Training).where(Training.local_date == normalized["local_date"])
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
async def preview(
    auth: Auth,
    document: str = Form(...),
    files: list[UploadFile] = File(default=[]),
    imported: bool = Form(False),
    removed: str = Form("[]"),
    expected_revision: int | None = Form(None),
):
    with SessionLocal() as db:
        doc, existing, prepared, current, removals, warnings, changes = await prepare(
            document, files, imported, removed, db, expected_revision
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
async def save_workout(
    auth: Auth,
    document: str = Form(...),
    request_id: str = Form(...),
    expected_revision: int = Form(...),
    files: list[UploadFile] = File(default=[]),
    imported: bool = Form(False),
    removed: str = Form("[]"),
):
    if not 1 <= len(request_id) <= 80:
        fail(422, "L’identificador d’operació no és vàlid.")
    if len(files) > 12:
        fail(413, "Pots afegir com a màxim 12 fitxers en cada operació.")
    with SessionLocal.begin() as db:
        db.scalar(
            select(Account).where(Account.id == auth["account_id"]).with_for_update()
        )
        # Llegim els bytes una vegada: la signatura representa l’operació, no l’estat actual.
        raw_files = []
        for upload in files:
            body = await upload.read(MAX_FILE + 1)
            raw_files.append((upload.filename, body))
            await upload.seek(0)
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
        receipt = db.get(Receipt, request_id)
        if receipt:
            if receipt.digest != signature:
                fail(
                    409,
                    "L’identificador d’operació ja s’ha utilitzat amb altres dades.",
                )
            return receipt.response
        doc, existing, prepared, current, removals, warnings, changes = await prepare(
            document, files, imported, removed, db, expected_revision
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
                key=request_id, digest=signature, training_id=row.id, response=answer
            )
        )
        return answer


def selection(db, start=None, end=None, day=None, order="desc"):
    if start and end and start > end:
        fail(422, "La data inicial no pot ser posterior a la final.")
    stmt = select(Training)
    if start:
        stmt = stmt.where(Training.local_date >= start)
    if end:
        stmt = stmt.where(Training.local_date <= end)
    if day:
        stmt = stmt.where(Training.local_date == day)
    return sorted(
        db.scalars(stmt),
        key=lambda row: (row.local_date, row.document.get("local_time") or "", row.id),
        reverse=order != "asc",
    )


@app.get("/api/workouts", summary="Consulta l’historial amb filtres de data local")
def workouts(
    auth: Auth,
    start: date | None = None,
    end: date | None = None,
    day: date | None = None,
    order: str = "desc",
):
    with SessionLocal() as db:
        return [view(db, row) for row in selection(db, start, end, day, order)]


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


def export_rows(rows, format, single=False):
    if format not in ["json", "csv"]:
        fail(422, "Tria el format CSV o JSON.")
    docs = [r.document for r in rows]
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
):
    with SessionLocal() as db:
        return export_rows(selection(db, start, end, day), format)


@app.get("/api/workouts/{identifier}", summary="Consulta el detall d’una sessió")
def get_workout(identifier: str, auth: Auth):
    with SessionLocal() as db:
        row = db.get(Training, identifier)
        if not row:
            fail(404, "No s’ha trobat la sessió.")
        return view(db, row)


@app.get("/api/workouts/{identifier}/export", summary="Exporta una sessió")
def export_workout(identifier: str, auth: Auth, format: str = "json"):
    with SessionLocal() as db:
        row = db.get(Training, identifier)
        if not row:
            fail(404, "No s’ha trobat la sessió.")
        return export_rows([row], format, True)


@app.delete(
    "/api/workouts/{identifier}",
    summary="Suprimeix la sessió i els vincles dels seus fitxers",
)
def remove_workout(identifier: str, auth: Auth, revision: int):
    with SessionLocal.begin() as db:
        db.scalar(
            select(Account).where(Account.id == auth["account_id"]).with_for_update()
        )
        row = db.get(Training, identifier)
        if not row:
            fail(404, "No s’ha trobat la sessió.")
        if row.revision != revision:
            fail(409, "La sessió ha canviat. Torna a carregar-la abans de suprimir-la.")
        db.execute(delete(Attachment).where(Attachment.training_id == identifier))
        db.execute(delete(Receipt).where(Receipt.training_id == identifier))
        db.delete(row)
    return {"message": "S’ha suprimit la sessió."}


@app.get("/api/attachments/{identifier}", summary="Descarrega un fitxer privat")
def attachment(identifier: str, auth: Auth, inline: bool = False):
    with SessionLocal() as db:
        a = db.get(Attachment, identifier)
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
def stats(auth: Auth, start: date | None = None, end: date | None = None):
    end = end or date.today()
    start = start or end - timedelta(days=89)
    if start > end or (end - start).days > 3660:
        fail(422, "El període ha de tenir entre 1 dia i 10 anys.")
    with SessionLocal() as db:
        docs = [
            r.document
            for r in db.scalars(
                select(Training).order_by(Training.local_date, Training.id)
            )
        ]
        return statistics(docs, weight_history(db), start, end)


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
def compare_sessions(auth: Auth, first: str, second: str):
    with SessionLocal() as db:
        a, b = db.get(Training, first), db.get(Training, second)
        if not a or not b:
            fail(404, "No s’ha trobat una de les sessions.")
        return {
            key: {
                "first": metric_value(a.document, key),
                "second": metric_value(b.document, key),
                "difference": metric_value(b.document, key)
                - metric_value(a.document, key)
                if metric_value(a.document, key) is not None
                and metric_value(b.document, key) is not None
                else None,
            }
            for key in METRICS
        }
