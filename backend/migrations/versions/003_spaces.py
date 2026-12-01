"""Comptes amb rol, espais privats i assignacions."""

import sqlalchemy as sa
from alembic import op

revision = "003"
down_revision = "002"

OLD_TABLES = (
    "receipts",
    "attachments",
    "trainings",
    "weights",
    "login_sessions",
    "accounts",
)


def upgrade():
    db = op.get_bind()
    for name in OLD_TABLES:
        if db.scalar(sa.select(sa.literal(1)).select_from(sa.table(name)).limit(1)):
            raise RuntimeError(
                "La base de dades v1 conté registres. Fes una còpia i segueix la "
                "reinstal·lació neta del README. La migració no ha esborrat dades."
            )
    for name in OLD_TABLES:
        op.drop_table(name)

    op.create_table(
        "spaces",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("sample", sa.String(20), unique=True),
        sa.Column("height_cm", sa.Float),
        sa.Column("initialized", sa.Boolean, nullable=False),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(80), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("first_name", sa.String(100), nullable=False),
        sa.Column("last_name", sa.String(150), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("space_id", sa.Integer, sa.ForeignKey("spaces.id"), unique=True),
        sa.Column("guest_slot", sa.Integer, unique=True),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.CheckConstraint(
            "(role IN ('athlete','coach') AND space_id IS NOT NULL AND guest_slot IS NULL) OR "
            "(role = 'admin' AND space_id IS NULL AND guest_slot IS NULL) OR "
            "(role = 'guest' AND space_id IS NULL AND guest_slot IS NOT NULL AND guest_slot = 1)",
            name="ck_accounts_role_space",
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "assignments",
        sa.Column(
            "coach_id",
            sa.Integer,
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "athlete_id",
            sa.Integer,
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index("ix_assignments_athlete_id", "assignments", ["athlete_id"])
    op.create_table(
        "login_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("csrf", sa.String(64), nullable=False),
        sa.Column(
            "account_id",
            sa.Integer,
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires", sa.DateTime, nullable=False),
    )
    op.create_index("ix_login_sessions_account_id", "login_sessions", ["account_id"])
    op.create_table(
        "weights",
        sa.Column(
            "space_id",
            sa.Integer,
            sa.ForeignKey("spaces.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("kg", sa.Float, nullable=False),
        sa.Column("created_order", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("space_id", "created_order"),
    )
    op.create_index("ix_weights_date", "weights", ["date"])
    op.create_table(
        "trainings",
        sa.Column(
            "space_id",
            sa.Integer,
            sa.ForeignKey("spaces.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("garmin_id", sa.String(100)),
        sa.Column("local_date", sa.Date, nullable=False),
        sa.Column("document", sa.JSON, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.UniqueConstraint("space_id", "garmin_id"),
    )
    op.create_index("ix_trainings_local_date", "trainings", ["local_date"])
    op.create_table(
        "attachments",
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("space_id", sa.Integer, nullable=False),
        sa.Column("training_id", sa.String(80), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("mime", sa.String(80), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.ForeignKeyConstraint(
            ["space_id", "training_id"],
            ["trainings.space_id", "trainings.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("space_id", "training_id", "digest", "filename"),
    )
    op.create_table(
        "receipts",
        sa.Column(
            "space_id",
            sa.Integer,
            sa.ForeignKey("spaces.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("key", sa.String(80), primary_key=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("training_id", sa.String(80), nullable=False),
        sa.Column("response", sa.JSON, nullable=False),
    )


def downgrade():
    raise RuntimeError(
        "Per tornar a la v1, restaura la base de dades i els adjunts de la mateixa còpia."
    )
