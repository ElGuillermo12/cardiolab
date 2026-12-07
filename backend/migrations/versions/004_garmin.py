"""Credencial personal xifrada de Garmin per compte."""

import sqlalchemy as sa
from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.create_table(
        "garmin_credentials",
        sa.Column(
            "account_id",
            sa.Integer,
            sa.ForeignKey("accounts.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("encrypted_key", sa.LargeBinary, nullable=False),
    )


def downgrade():
    op.drop_table("garmin_credentials")
