import os
from datetime import datetime
from sqlalchemy import (
    create_engine,
    String,
    Integer,
    BigInteger,
    Float,
    Date,
    DateTime,
    JSON,
    Text,
    ForeignKey,
    UniqueConstraint,
)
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
    pool_pre_ping=True,
    **(
        {"connect_args": {"check_same_thread": False}}
        if str(DATABASE_URL).startswith("sqlite")
        else {}
    ),
)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100), default="Guillem")
    last_name: Mapped[str] = mapped_column(String(150), default="")
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    initialized: Mapped[bool] = mapped_column(default=False)


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    csrf: Mapped[str] = mapped_column(String(64))
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    expires: Mapped[datetime] = mapped_column(DateTime)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    ip: Mapped[str] = mapped_column(String(80))
    time: Mapped[datetime] = mapped_column(DateTime, index=True)


class Weight(Base):
    __tablename__ = "weights"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    date: Mapped[datetime] = mapped_column(Date, index=True)
    kg: Mapped[float] = mapped_column(Float)
    created_order: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)


class Training(Base):
    __tablename__ = "trainings"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    garmin_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True
    )
    local_date: Mapped[datetime] = mapped_column(Date, index=True)
    document: Mapped[dict] = mapped_column(JSON)
    revision: Mapped[int] = mapped_column(Integer, default=1)


class Attachment(Base):
    __tablename__ = "attachments"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    training_id: Mapped[str] = mapped_column(
        ForeignKey("trainings.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(80))
    digest: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(20), default="evidence")
    __table_args__ = (UniqueConstraint("training_id", "digest", "filename"),)


class Receipt(Base):
    __tablename__ = "receipts"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    digest: Mapped[str] = mapped_column(String(64))
    training_id: Mapped[str] = mapped_column(String(80))
    response: Mapped[dict] = mapped_column(JSON)
