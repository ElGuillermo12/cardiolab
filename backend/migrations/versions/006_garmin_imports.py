"""Arxiu complet de les activitats importades de Garmin Connect."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import LONGBLOB

revision = "006"
down_revision = "005"


def upgrade():
    blob = sa.LargeBinary().with_variant(LONGBLOB(), "mysql", "mariadb")
    op.create_table(
        "garmin_imports",
        sa.Column("space_id", sa.Integer, primary_key=True),
        sa.Column("training_id", sa.String(80), primary_key=True),
        sa.Column("archive", blob, nullable=False),
        sa.Column("fit", blob, nullable=False),
        sa.ForeignKeyConstraint(
            ["space_id", "training_id"], ["trainings.space_id", "trainings.id"],
            ondelete="CASCADE",
        ),
    )


def downgrade():
    op.drop_table("garmin_imports")
