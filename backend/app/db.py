import os
from datetime import date, datetime
from sqlalchemy import (
    create_engine,
    String,
    Integer,
    BigInteger,
    Float,
    Date,
    DateTime,
    JSON,
    LargeBinary,
    ForeignKey,
    ForeignKeyConstraint,
    CheckConstraint,
    UniqueConstraint,
    event,
)
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL") or (
    URL.create(
        "mysql+pymysql",
        username=os.environ.get("DB_USER", "cardiolab"),
        password=os.environ.get("DB_PASSWORD"),
        host=os.environ["DB_HOST"],
        database=os.environ.get("DB_NAME", "cardiolab"),
        query={"charset": "utf8mb4"},
    )
    if os.getenv("DB_HOST")
    else "sqlite:////tmp/cardiolab-dev.sqlite"
)
engine = create_engine(
    DATABASE_URL,
    hide_parameters=True,
    pool_pre_ping=True,
    **(
        {"connect_args": {"check_same_thread": False}}
        if str(DATABASE_URL).startswith("sqlite")
        else {}
    ),
)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")


class Base(DeclarativeBase):
    pass


class Space(Base):
    __tablename__ = "spaces"
    __table_args__ = {"sqlite_autoincrement": True}
    id: Mapped[int] = mapped_column(primary_key=True)
    sample: Mapped[str | None] = mapped_column(String(20), unique=True)
    height_cm: Mapped[float | None] = mapped_column(Float)
    initialized: Mapped[bool] = mapped_column(default=False)


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100), default="")
    last_name: Mapped[str] = mapped_column(String(150), default="")
    role: Mapped[str] = mapped_column(String(16))
    space_id: Mapped[int | None] = mapped_column(ForeignKey("spaces.id"), unique=True)
    guest_slot: Mapped[int | None] = mapped_column(Integer, unique=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (
        CheckConstraint(
            "(role IN ('athlete','coach') AND space_id IS NOT NULL AND guest_slot IS NULL) OR "
            "(role = 'admin' AND space_id IS NULL AND guest_slot IS NULL) OR "
            "(role = 'guest' AND space_id IS NULL AND guest_slot IS NOT NULL AND guest_slot = 1)",
            name="ck_accounts_role_space",
        ),
        {"sqlite_autoincrement": True},
    )


class GarminCredential(Base):
    __tablename__ = "garmin_credentials"
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True
    )
    encrypted_key: Mapped[bytes] = mapped_column(LargeBinary)
    created_on: Mapped[date | None] = mapped_column(Date)
    validity: Mapped[str | None] = mapped_column(String(4))
    expires_on: Mapped[date | None] = mapped_column(Date)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime)


class Assignment(Base):
    __tablename__ = "assignments"
    coach_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True
    )
    athlete_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    csrf: Mapped[str] = mapped_column(String(64))
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    expires: Mapped[datetime] = mapped_column(DateTime)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    ip: Mapped[str] = mapped_column(String(80))
    time: Mapped[datetime] = mapped_column(DateTime, index=True)


class Weight(Base):
    __tablename__ = "weights"
    space_id: Mapped[int] = mapped_column(
        ForeignKey("spaces.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    date: Mapped[datetime] = mapped_column(Date, index=True)
    kg: Mapped[float] = mapped_column(Float)
    created_order: Mapped[int] = mapped_column(BigInteger)
    __table_args__ = (UniqueConstraint("space_id", "created_order"),)


class Training(Base):
    __tablename__ = "trainings"
    space_id: Mapped[int] = mapped_column(
        ForeignKey("spaces.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    garmin_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    local_date: Mapped[datetime] = mapped_column(Date, index=True)
    document: Mapped[dict] = mapped_column(JSON)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    __table_args__ = (UniqueConstraint("space_id", "garmin_id"),)


class Attachment(Base):
    __tablename__ = "attachments"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    space_id: Mapped[int] = mapped_column(Integer)
    training_id: Mapped[str] = mapped_column(String(80))
    filename: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(80))
    digest: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(20), default="evidence")
    __table_args__ = (
        ForeignKeyConstraint(
            ["space_id", "training_id"],
            ["trainings.space_id", "trainings.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("space_id", "training_id", "digest", "filename"),
    )


class Receipt(Base):
    __tablename__ = "receipts"
    space_id: Mapped[int] = mapped_column(
        ForeignKey("spaces.id", ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    digest: Mapped[str] = mapped_column(String(64))
    training_id: Mapped[str] = mapped_column(String(80))
    response: Mapped[dict] = mapped_column(JSON)


class GarminImport(Base):
    __tablename__ = "garmin_imports"
    space_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    training_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    archive: Mapped[bytes] = mapped_column(LargeBinary().with_variant(LONGBLOB(), "mysql", "mariadb"))
    fit: Mapped[bytes] = mapped_column(LargeBinary().with_variant(LONGBLOB(), "mysql", "mariadb"))
    __table_args__ = (
        ForeignKeyConstraint(
            ["space_id", "training_id"],
            ["trainings.space_id", "trainings.id"],
            ondelete="CASCADE",
        ),
    )
