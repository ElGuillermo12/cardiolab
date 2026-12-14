import json
import math
import os
import re
from calendar import monthrange
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPException, HTTPSConnection
from typing import Literal
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Query
from pydantic import SecretStr, field_validator, model_validator
from sqlalchemy import select

from .db import GarminCredential, SessionLocal, Training
from .domain import Model
from .security import Auth, current_account, fail, now

router = APIRouter(prefix="/api/garmin")
TOKEN_HOST = "personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
TOKEN_TIMEOUT = 8
MAX_TOKEN_BYTES = 16_384
ACTIVITIES_PATH = "/activitylist-service/activities/search/activities?start=0&limit=30&sortOrder=desc"
MAX_ACTIVITY_BYTES = 2_000_000
ACTIVITY_ERROR = "No s’han pogut consultar les activitats de Garmin Connect. Torna-ho a provar més tard."
ACTIVITY_TYPES = {
    "treadmill_running": "treadmill",
    "treadmill_walking": "treadmill",
    "strength_training": "strength",
}
UNAVAILABLE = "Garmin Connect no està disponible en aquesta instal·lació."


def local_date():
    return datetime.now(ZoneInfo("Europe/Madrid")).date()


class GarminSchedule(Model):
    created_on: date | None = None
    validity: Literal["30", "90", "180", "year"] | None = None
    expires_on: date | None = None

    @model_validator(mode="after")
    def check_schedule(self):
        if self.expires_on is not None:
            if self.created_on is not None or self.validity is not None:
                raise ValueError("Indica la caducitat o la creació amb la validesa.")
        elif self.created_on is None or self.validity is None:
            raise ValueError("Indica la creació i la validesa o la data de caducitat.")
        elif self.created_on > local_date():
            raise ValueError("La data de creació no pot ser futura.")
        return self

    def apply(self, credential):
        credential.created_on = self.created_on
        credential.validity = self.validity
        if self.expires_on is not None:
            credential.expires_on = self.expires_on
        elif self.validity == "year":
            created = self.created_on
            year = created.year + 1
            day = min(created.day, monthrange(year, created.month)[1])
            credential.expires_on = date(year, created.month, day)
        else:
            credential.expires_on = self.created_on + timedelta(days=int(self.validity))


class GarminKey(Model):
    key: SecretStr
    schedule: GarminSchedule | None = None

    @field_validator("key")
    @classmethod
    def validate_key(cls, value):
        key = value.get_secret_value().strip()
        if not re.fullmatch(r"[!-~]{1,1024}", key):
            raise ValueError("Revisa el format de la clau personal de Garmin.")
        return SecretStr(key)


def encryption():
    try:
        return Fernet(os.getenv("GARMIN_ENCRYPTION_KEY", ""))
    except ValueError:
        return None


def athlete_account(db, auth, *, lock=False):
    account = current_account(db, auth, lock=lock)
    if account.role != "athlete":
        fail(403, "Només l’esportista pot gestionar la seva credencial de Garmin.")
    return account


def status_view(credential):
    result = {"available": encryption() is not None, "configured": credential is not None}
    if credential is not None:
        expiry = credential.expires_on
        checked = credential.last_checked_at
        result.update(
            created_on=credential.created_on,
            validity=credential.validity,
            expires_on=expiry,
            days_remaining=(expiry - local_date()).days if expiry else None,
            last_checked_at=checked.replace(tzinfo=timezone.utc) if checked else None,
        )
    return result


@router.get("", summary="Consulta l’estat de Garmin Connect")
def status(auth: Auth):
    with SessionLocal() as db:
        return status_view(db.get(GarminCredential, athlete_account(db, auth).id))


@router.post("", status_code=201, summary="Desa la clau personal de Garmin")
def save(body: GarminKey, auth: Auth):
    with SessionLocal.begin() as db:
        identifier = athlete_account(db, auth, lock=True).id
        if db.get(GarminCredential, identifier) is not None:
            fail(409, "Ja hi ha una clau desada. Elimina-la abans d’afegir-ne una de nova.")
        cipher = encryption()
        if cipher is None:
            fail(503, UNAVAILABLE)
        credential = GarminCredential(
            account_id=identifier,
            encrypted_key=cipher.encrypt(body.key.get_secret_value().encode("ascii")),
        )
        if body.schedule is not None:
            body.schedule.apply(credential)
        db.add(credential)
        return status_view(credential)


@router.patch("", summary="Actualitza la vigència de la clau personal de Garmin")
def update_schedule(body: GarminSchedule, auth: Auth):
    with SessionLocal.begin() as db:
        credential = db.get(GarminCredential, athlete_account(db, auth, lock=True).id)
        if credential is None:
            fail(409, "Desa una clau de Garmin abans d’indicar-ne la caducitat.")
        body.apply(credential)
        return status_view(credential)


@router.delete("", summary="Elimina la clau personal de Garmin")
def remove(auth: Auth):
    with SessionLocal.begin() as db:
        credential = db.get(GarminCredential, athlete_account(db, auth, lock=True).id)
        if credential is not None:
            db.delete(credential)
    return status_view(None)


def read_key(auth: Auth):
    with SessionLocal() as db:
        credential = db.get(GarminCredential, athlete_account(db, auth).id)
        cipher = encryption()
        if cipher is None:
            fail(503, UNAVAILABLE)
        if credential is None:
            fail(409, "Desa una clau de Garmin abans de provar la connexió.")
        if credential.expires_on and credential.expires_on < local_date():
            fail(422, "La clau de Garmin ha caducat. Revisa-la a Dades d’usuari.")
        encrypted = credential.encrypted_key
        try:
            key = cipher.decrypt(encrypted).decode("ascii")
        except (InvalidToken, UnicodeDecodeError):
            fail(503, "CardioLab no pot obrir la clau desada. Revisa el secret de xifratge.")
        return key, encrypted


@router.post("/test", summary="Prova la connexió amb Garmin Connect")
def test_connection(auth: Auth):
    key, encrypted = read_key(auth)
    exchange(key)
    with SessionLocal.begin() as db:
        credential = db.get(GarminCredential, athlete_account(db, auth, lock=True).id)
        if credential is None or credential.encrypted_key != encrypted:
            fail(409, "La clau de Garmin ha canviat durant la comprovació.")
        credential.last_checked_at = now()
        return {**status_view(credential), "message": "Connexió amb Garmin Connect correcta."}


def exchange(key):
    try:
        with closing(HTTPSConnection(TOKEN_HOST, timeout=TOKEN_TIMEOUT)) as connection:
            connection.request(
                "POST", TOKEN_PATH,
                headers={"Authorization": f"ApiKey {key}", "Accept": "*/*"},
            )
            with connection.getresponse() as response:
                if response.status in (401, 403):
                    fail(422, "Garmin ha rebutjat la clau. Comprova que sigui vigent.")
                if response.status == 200:
                    # Garmin retorna el JWT com a text. Només cal comprovar-ne el format.
                    token = response.read(MAX_TOKEN_BYTES + 1)
                    if len(token) <= MAX_TOKEN_BYTES and re.fullmatch(
                        rb"[\w-]+\.[\w-]+\.[\w-]+", token.strip()
                    ):
                        return token.strip().decode("ascii")
    except (OSError, HTTPException, ValueError):
        pass
    fail(503, "No s’ha pogut connectar amb Garmin Connect. Torna-ho a provar més tard.")


def fetch_activities(token, offset=0):
    try:
        with closing(HTTPSConnection(TOKEN_HOST, timeout=TOKEN_TIMEOUT)) as connection:
            connection.request(
                "GET", ACTIVITIES_PATH.replace("start=0", f"start={offset}"),
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            )
            with connection.getresponse() as response:
                if response.status == 200:
                    body = response.read(MAX_ACTIVITY_BYTES + 1)
                    if len(body) <= MAX_ACTIVITY_BYTES:
                        activities = json.loads(body)
                        if isinstance(activities, list) and all(isinstance(item, dict) for item in activities):
                            return activities
                elif response.status in (401, 403):
                    fail(422, "Garmin ha denegat l’accés a les activitats. Comprova l’accés a Garmin Connect.")
    except (OSError, HTTPException, ValueError):
        pass
    fail(503, ACTIVITY_ERROR)


def activity_time(value):
    try:
        return datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def activity_measure(value):
    return value if type(value) in (int, float) and 0 <= value <= 1e9 and math.isfinite(value) else None


def activity_summaries(rows):
    ordered = []
    for row in rows:
        activity_type = row.get("activityType")
        kind = activity_type.get("typeKey") if isinstance(activity_type, dict) else None
        category = ACTIVITY_TYPES.get(kind) if isinstance(kind, str) else None
        identifier = row.get("activityId")
        if category is None or type(identifier) is not int or identifier <= 0:
            continue
        start = activity_time(row.get("startTimeLocal"))
        utc = activity_time(row.get("startTimeGMT"))
        if utc is not None:
            utc = utc.replace(tzinfo=timezone.utc) if utc.tzinfo is None else utc
        if start is None and utc is not None:
            start = utc.astimezone(ZoneInfo("Europe/Madrid"))
        name = row.get("activityName")
        summary = {
            "id": str(identifier),
            "category": category,
            "name": name.strip() if isinstance(name, str) and name.strip() else "Activitat sense nom",
            "started_local": start.replace(tzinfo=None).isoformat(timespec="seconds") if start else None,
            "duration_s": activity_measure(row.get("duration")),
        }
        distance = activity_measure(row.get("distance")) if category == "treadmill" else None
        if distance is not None:
            summary["distance_m"] = distance
        sort_date = utc.astimezone(timezone.utc).replace(tzinfo=None) if utc else (start or datetime.min).replace(tzinfo=None)
        ordered.append((sort_date, identifier, summary))
    ordered.sort(key=lambda activity: (activity[0], activity[1]), reverse=True)
    return [summary for _, _, summary in ordered]


@router.get("/activities", summary="Consulta les activitats recents de Garmin sense desar-les")
def recent_activities(auth: Auth, offset: int = Query(0, ge=0)):
    key, encrypted = read_key(auth)
    token = exchange(key)
    rows = fetch_activities(token, offset) if offset else fetch_activities(token)
    activities = activity_summaries(rows)
    with SessionLocal() as db:
        account = athlete_account(db, auth)
        credential = db.get(GarminCredential, account.id)
        if credential is None or credential.encrypted_key != encrypted:
            fail(409, "La clau de Garmin ha canviat durant la consulta.")
        linked = set(db.scalars(
            select(Training.garmin_id).where(
                Training.space_id == account.space_id,
                Training.garmin_id.in_(activity["id"] for activity in activities),
            )
        ))
    # Un bloc ple pot tenir continuació encara que tots els elements estiguin vinculats.
    result = {"activities": [activity for activity in activities if activity["id"] not in linked]}
    if len(rows) >= 30:
        result["next_offset"] = offset + len(rows)
    return result
