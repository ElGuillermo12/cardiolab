import os
import re
from calendar import monthrange
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPException, HTTPSConnection
from typing import Literal
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter
from pydantic import SecretStr, field_validator, model_validator

from .db import GarminCredential, SessionLocal
from .domain import Model
from .security import Auth, current_account, fail, now

router = APIRouter(prefix="/api/garmin")
TOKEN_HOST = "personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
TOKEN_TIMEOUT = 8
MAX_TOKEN_BYTES = 16_384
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


def athlete_id(db, auth, *, lock=False):
    account = current_account(db, auth, lock=lock)
    if account.role != "athlete":
        fail(403, "Només l’esportista pot gestionar la seva credencial de Garmin.")
    return account.id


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
        return status_view(db.get(GarminCredential, athlete_id(db, auth)))


@router.post("", status_code=201, summary="Desa la clau personal de Garmin")
def save(body: GarminKey, auth: Auth):
    with SessionLocal.begin() as db:
        identifier = athlete_id(db, auth, lock=True)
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
        credential = db.get(GarminCredential, athlete_id(db, auth, lock=True))
        if credential is None:
            fail(409, "Desa una clau de Garmin abans d’indicar-ne la caducitat.")
        body.apply(credential)
        return status_view(credential)


@router.delete("", summary="Elimina la clau personal de Garmin")
def remove(auth: Auth):
    with SessionLocal.begin() as db:
        credential = db.get(GarminCredential, athlete_id(db, auth, lock=True))
        if credential is not None:
            db.delete(credential)
    return status_view(None)


@router.post("/test", summary="Prova la connexió amb Garmin Connect")
def test_connection(auth: Auth):
    with SessionLocal() as db:
        credential = db.get(GarminCredential, athlete_id(db, auth))
        cipher = encryption()
        if cipher is None:
            fail(503, UNAVAILABLE)
        if credential is None:
            fail(409, "Desa una clau de Garmin abans de provar la connexió.")
        encrypted = credential.encrypted_key
        try:
            key = cipher.decrypt(encrypted).decode("ascii")
        except (InvalidToken, UnicodeDecodeError):
            fail(503, "CardioLab no pot obrir la clau desada. Revisa el secret de xifratge.")
    exchange(key)
    with SessionLocal.begin() as db:
        credential = db.get(GarminCredential, athlete_id(db, auth, lock=True))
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
                        return
    except (OSError, HTTPException, ValueError):
        pass
    fail(503, "No s’ha pogut connectar amb Garmin Connect. Torna-ho a provar més tard.")
