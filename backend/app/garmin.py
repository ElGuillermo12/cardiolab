import os
import re
from contextlib import closing
from http.client import HTTPException, HTTPSConnection

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter
from pydantic import SecretStr, field_validator

from .db import GarminCredential, SessionLocal
from .domain import Model
from .security import Auth, current_account, fail

router = APIRouter(prefix="/api/garmin")
TOKEN_HOST = "personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
TOKEN_TIMEOUT = 8
MAX_TOKEN_BYTES = 16_384
UNAVAILABLE = "Garmin Connect no està disponible en aquesta instal·lació."


class GarminKey(Model):
    key: SecretStr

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


@router.get("", summary="Consulta l’estat de Garmin Connect")
def status(auth: Auth):
    with SessionLocal() as db:
        configured = db.get(GarminCredential, athlete_id(db, auth)) is not None
    return {"available": encryption() is not None, "configured": configured}


@router.post("", status_code=201, summary="Desa la clau personal de Garmin")
def save(body: GarminKey, auth: Auth):
    with SessionLocal.begin() as db:
        identifier = athlete_id(db, auth, lock=True)
        if db.get(GarminCredential, identifier) is not None:
            fail(409, "Ja hi ha una clau desada. Elimina-la abans d’afegir-ne una de nova.")
        cipher = encryption()
        if cipher is None:
            fail(503, UNAVAILABLE)
        db.add(
            GarminCredential(
                account_id=identifier,
                encrypted_key=cipher.encrypt(body.key.get_secret_value().encode("ascii")),
            )
        )
    return {"available": True, "configured": True}


@router.delete("", summary="Elimina la clau personal de Garmin")
def remove(auth: Auth):
    with SessionLocal.begin() as db:
        credential = db.get(GarminCredential, athlete_id(db, auth, lock=True))
        if credential is not None:
            db.delete(credential)
    return {"available": encryption() is not None, "configured": False}


@router.post("/test", summary="Prova la connexió amb Garmin Connect")
def test_connection(auth: Auth):
    with SessionLocal() as db:
        credential = db.get(GarminCredential, athlete_id(db, auth))
        cipher = encryption()
        if cipher is None:
            fail(503, UNAVAILABLE)
        if credential is None:
            fail(409, "Desa una clau de Garmin abans de provar la connexió.")
        try:
            key = cipher.decrypt(credential.encrypted_key).decode("ascii")
        except (InvalidToken, UnicodeDecodeError):
            fail(503, "CardioLab no pot obrir la clau desada. Revisa el secret de xifratge.")
    exchange(key)
    return {"message": "Connexió amb Garmin Connect correcta."}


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
