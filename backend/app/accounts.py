from typing import Literal

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from .db import Account, Assignment, SessionLocal, Space
from .domain import Model
from .security import (
    Auth,
    current_account,
    fail,
    hasher,
    revoke_sessions,
    validate_username,
)

router = APIRouter(prefix="/api/users")
ManagedRole = Literal["athlete", "coach", "guest"]


def account_view(account):
    return {
        "id": account.id,
        "username": account.username,
        "first_name": account.first_name,
        "last_name": account.last_name,
        "role": account.role,
    }


def create_account(db, role, username, password_hash, first_name="", last_name=""):
    username = validate_username(username)
    if db.scalar(select(Account.id).where(Account.username == username)):
        fail(409, "Aquest nom d’usuari ja existeix.")
    space = None
    if role in ("athlete", "coach"):
        space = Space()
        db.add(space)
        db.flush()
    account = Account(
        role=role,
        username=username,
        password_hash=password_hash,
        first_name=first_name.strip(),
        last_name=last_name.strip(),
        space_id=space.id if space else None,
        guest_slot=1 if role == "guest" else None,
    )
    db.add(account)
    db.flush()
    return account


def require_admin(db, auth, *, write=False):
    if write:
        # Serialitza canvis d’assignacions i de rol, fins i tot entre administradors.
        if db.bind.dialect.name == "sqlite":
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        if (
            db.scalar(select(Space.id).where(Space.sample == "demo").with_for_update())
            is None
        ):
            fail(503, "La gestió de comptes encara no està disponible.")
    if current_account(db, auth).role != "admin":
        fail(403, "Cal un compte administrador.")


def managed_account(db, identifier, revision):
    account = db.scalar(
        select(Account)
        .where(Account.id == identifier, Account.role != "admin")
        .with_for_update()
    )
    if not account:
        fail(404, "No s’ha trobat el compte.")
    if account.revision != revision:
        fail(
            409,
            "El compte ha canviat. Recarrega el llistat abans de tornar-ho a provar.",
        )
    return account


def managed_view(db, account):
    return {
        **account_view(account),
        "revision": account.revision,
        "athlete_ids": list(
            db.scalars(
                select(Assignment.athlete_id)
                .where(Assignment.coach_id == account.id)
                .order_by(Assignment.athlete_id)
            )
        ),
    }


def replace_assignments(db, account, ids):
    requested = set(ids)
    if requested and account.role != "coach":
        fail(422, "Només els entrenadors poden tenir esportistes assignats.")
    if requested and requested != set(
        db.scalars(
            select(Account.id).where(
                Account.id.in_(requested), Account.role == "athlete"
            )
        )
    ):
        fail(422, "Alguna assignació ja no correspon a un esportista disponible.")
    db.execute(delete(Assignment).where(Assignment.coach_id == account.id))
    db.add_all(Assignment(coach_id=account.id, athlete_id=i) for i in requested)


def withdraw_athlete_assignments(db, athlete_id):
    assigned = Assignment.athlete_id == athlete_id
    db.execute(
        update(Account)
        .where(Account.id.in_(select(Assignment.coach_id).where(assigned)))
        .values(revision=Account.revision + 1)
    )
    db.execute(delete(Assignment).where(assigned))


class UserFields(Model):
    username: str = Field(min_length=1, max_length=80)
    role: ManagedRole
    athlete_ids: list[int] = Field(default_factory=list, max_length=500)


class NewUser(UserFields):
    password: str = Field(min_length=12, max_length=1024)
    first_name: str = Field(default="", max_length=100)
    last_name: str = Field(default="", max_length=150)


class EditUser(UserFields):
    revision: int = Field(ge=1)
    password: str | None = Field(default=None, min_length=12, max_length=1024)
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=150)


@router.get("", summary="Llista els comptes gestionables")
def list_users(auth: Auth):
    with SessionLocal() as db:
        require_admin(db, auth)
        return [
            managed_view(db, a)
            for a in db.scalars(
                select(Account)
                .where(Account.role != "admin")
                .order_by(Account.first_name, Account.last_name, Account.username)
            )
        ]


@router.post("", status_code=201, summary="Crea un compte gestionable")
def add_user(body: NewUser, auth: Auth):
    try:
        with SessionLocal.begin() as db:
            require_admin(db, auth, write=True)
            if body.role == "guest" and db.scalar(
                select(Account.id).where(Account.guest_slot == 1)
            ):
                fail(409, "Ja hi ha un compte convidat.")
            account = create_account(
                db,
                body.role,
                body.username,
                hasher.hash(body.password),
                body.first_name,
                body.last_name,
            )
            replace_assignments(db, account, body.athlete_ids)
            return managed_view(db, account)
    except IntegrityError:
        fail(409, "El nom d’usuari ja existeix o el compte convidat ja s’ha creat.")


@router.put("/{identifier}", summary="Desa les dades i assignacions d’un compte")
def edit_user(identifier: int, body: EditUser, auth: Auth):
    try:
        with SessionLocal.begin() as db:
            require_admin(db, auth, write=True)
            account = managed_account(db, identifier, body.revision)
            if (account.role == "guest") != (body.role == "guest"):
                fail(
                    422,
                    "El rol de convidat no es pot canviar ni assignar a un altre compte.",
                )
            username = validate_username(body.username)
            if db.scalar(
                select(Account.id).where(
                    Account.username == username, Account.id != identifier
                )
            ):
                fail(409, "Aquest nom d’usuari ja existeix.")
            if account.role == "athlete" and body.role != "athlete":
                withdraw_athlete_assignments(db, identifier)
            account.username = username
            if body.first_name is not None:
                account.first_name = body.first_name.strip()
            if body.last_name is not None:
                account.last_name = body.last_name.strip()
            account.role = body.role
            account.revision += 1
            replace_assignments(db, account, body.athlete_ids)
            if body.password is not None:
                account.password_hash = hasher.hash(body.password)
                revoke_sessions(db, identifier)
            db.flush()
            return managed_view(db, account)
    except IntegrityError:
        fail(409, "El compte no s’ha pogut actualitzar perquè les dades han canviat.")


@router.delete("/{identifier}", summary="Suprimeix un compte gestionable")
def remove_user(identifier: int, revision: int, auth: Auth):
    with SessionLocal.begin() as db:
        require_admin(db, auth, write=True)
        account = managed_account(db, identifier, revision)
        space_id = account.space_id
        if account.role == "athlete":
            withdraw_athlete_assignments(db, identifier)
        db.delete(account)
        db.flush()
        if space_id is not None:
            db.execute(
                delete(Space).where(Space.id == space_id, Space.sample.is_(None))
            )
    return {"message": "S’ha suprimit el compte."}
