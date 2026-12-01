import hashlib
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select, delete, func
from .db import SessionLocal, Account, Assignment, Space, LoginSession, LoginAttempt

hasher = PasswordHasher()
log = logging.getLogger("cardiolab.auth")
SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
ORIGIN = os.getenv("APP_ORIGIN", "http://localhost:8080").rstrip("/")


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def fail(status, message):
    raise HTTPException(status, message)


def origin_check(request):
    if request.headers.get("origin") != ORIGIN:
        fail(403, "L’origen de la petició no està autoritzat.")


def require_auth(request: Request):
    token = request.cookies.get("cardiolab_session", "")
    with SessionLocal() as db:
        session = db.get(LoginSession, digest(token)) if token else None
        if not session or session.expires < now():
            fail(401, "Cal iniciar la sessió.")
        if request.method not in ["GET", "HEAD", "OPTIONS"]:
            origin_check(request)
            if not secrets.compare_digest(
                request.headers.get("x-csrf-token", ""), session.csrf
            ):
                fail(
                    403,
                    "La verificació de seguretat ha caducat. Torna a carregar la pàgina.",
                )
        return {
            "account_id": session.account_id,
            "csrf": session.csrf,
            "token_hash": session.token_hash,
        }


Auth = Annotated[dict, Depends(require_auth)]


def current_account(db, auth, *, lock=False):
    if lock and db.bind.dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    query = select(Account).where(Account.id == auth["account_id"])
    account = db.scalar(query.with_for_update() if lock else query)
    session = db.get(LoginSession, auth["token_hash"])
    if not account or not session or session.expires < now():
        fail(401, "Cal iniciar la sessió.")
    return account


def revoke_sessions(db, account_id):
    db.execute(delete(LoginSession).where(LoginSession.account_id == account_id))


def username_key(value):
    return value.strip().lower()


def validate_username(value):
    key = username_key(value)
    if not re.fullmatch(r"[a-z0-9._-]{1,80}", key, re.ASCII):
        fail(
            422,
            "El nom d’usuari només pot contenir lletres sense accents, números, punts, guions i guions baixos.",
        )
    return key


def sport_target(db, auth, athlete_id=None, *, write=False):
    account = current_account(db, auth, lock=write)
    if write and account.role != "athlete":
        fail(403, "Aquest compte no pot modificar dades esportives.")
    if account.role == "athlete" and athlete_id in (None, account.id):
        return account, db.get(Space, account.space_id)
    if account.role == "coach" and athlete_id is not None:
        athlete = db.scalar(
            select(Account)
            .join(Assignment, Assignment.athlete_id == Account.id)
            .where(
                Assignment.coach_id == account.id,
                Account.id == athlete_id,
                Account.role == "athlete",
            )
        )
        if athlete:
            return athlete, db.get(Space, athlete.space_id)
    if account.role == "guest" and athlete_id is None:
        sample = db.scalar(select(Space).where(Space.sample == "demo"))
        if sample:
            return None, sample
    if account.role == "admin":
        fail(403, "Aquest compte no té accés a les dades esportives.")
    fail(404, "No s’ha trobat l’espai esportiu.")


def verify_password(value, encoded):
    try:
        return hasher.verify(encoded, value)
    except (VerificationError, InvalidHashError):
        return False


DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))


def login(request, username, password, response):
    origin_check(request)
    ip = request.client.host if request.client else "unknown"
    with SessionLocal() as db:
        db.execute(
            delete(LoginAttempt).where(
                LoginAttempt.time < now() - timedelta(minutes=15)
            )
        )
        count = db.scalar(
            select(func.count()).select_from(LoginAttempt).where(LoginAttempt.ip == ip)
        )
        total = db.scalar(select(func.count()).select_from(LoginAttempt))
        if count >= 5 or total >= 30:
            db.commit()
            log.warning("auth_rate_limit ip=%s", ip)
            fail(429, "Massa intents. Torna-ho a provar d’aquí a 15 minuts.")
        account = db.scalar(
            select(Account)
            .where(Account.username == username_key(username))
            .with_for_update()
        )
        valid = verify_password(
            password, account.password_hash if account else DUMMY_HASH
        )
        if not account or not valid:
            db.add(LoginAttempt(ip=ip, time=now()))
            db.commit()
            log.warning("auth_failed ip=%s", ip)
            fail(401, "El nom d’usuari o la contrasenya no són correctes.")
        token, csrf = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
        db.execute(delete(LoginSession).where(LoginSession.expires < now()))
        db.add(
            LoginSession(
                token_hash=digest(token),
                csrf=csrf,
                account_id=account.id,
                expires=now() + timedelta(hours=12),
            )
        )
        db.commit()
    response.set_cookie(
        "cardiolab_session",
        token,
        max_age=43200,
        httponly=True,
        secure=SECURE,
        samesite="strict",
        path="/",
    )
    return {"csrf": csrf, "role": account.role}
