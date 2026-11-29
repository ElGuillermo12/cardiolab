"""Esquema inicial de CardioLab. La distribució JSON conserva el contracte complet."""

from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None


def upgrade():
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(80), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("first_name", sa.String(100), nullable=False),
        sa.Column("last_name", sa.String(150), nullable=False),
        sa.Column("height_cm", sa.Float),
        sa.Column("initialized", sa.Boolean, nullable=False),
    )
    op.create_table(
        "login_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("csrf", sa.String(64), nullable=False),
        sa.Column(
            "account_id", sa.Integer, sa.ForeignKey("accounts.id"), nullable=False
        ),
        sa.Column("expires", sa.DateTime, nullable=False),
    )
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("ip", sa.String(80), nullable=False),
        sa.Column("time", sa.DateTime, nullable=False),
    )
    op.create_index("ix_login_attempts_time", "login_attempts", ["time"])
    op.create_table(
        "weights",
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("kg", sa.Float, nullable=False),
    )
    op.create_index("ix_weights_date", "weights", ["date"])
    op.create_table(
        "trainings",
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("garmin_id", sa.String(100), unique=True),
        sa.Column("local_date", sa.Date, nullable=False),
        sa.Column("document", sa.JSON, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
    )
    op.create_index("ix_trainings_local_date", "trainings", ["local_date"])
    op.create_table(
        "attachments",
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column(
            "training_id",
            sa.String(80),
            sa.ForeignKey("trainings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("mime", sa.String(80), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.UniqueConstraint("training_id", "digest", "filename"),
    )
    op.create_index("ix_attachments_training_id", "attachments", ["training_id"])
    op.create_table(
        "receipts",
        sa.Column("key", sa.String(80), primary_key=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("training_id", sa.String(80), nullable=False),
        sa.Column("response", sa.JSON, nullable=False),
    )


def downgrade():
    for name in [
        "receipts",
        "attachments",
        "trainings",
        "weights",
        "login_attempts",
        "login_sessions",
        "accounts",
    ]:
        op.drop_table(name)
