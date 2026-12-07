"""Dates de validesa i de comprovació de la credencial de Garmin."""

import sqlalchemy as sa
from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.add_column("garmin_credentials", sa.Column("created_on", sa.Date))
    op.add_column("garmin_credentials", sa.Column("validity", sa.String(4)))
    op.add_column("garmin_credentials", sa.Column("expires_on", sa.Date))
    op.add_column("garmin_credentials", sa.Column("last_checked_at", sa.DateTime))


def downgrade():
    for column in ("last_checked_at", "expires_on", "validity", "created_on"):
        op.drop_column("garmin_credentials", column)
