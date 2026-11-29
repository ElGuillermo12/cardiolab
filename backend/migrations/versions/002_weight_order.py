"""Assigna un ordre de registre estable als pesatges."""

import sqlalchemy as sa
from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.add_column("weights", sa.Column("created_order", sa.BigInteger(), nullable=True))
    weights = sa.table(
        "weights", sa.column("id"), sa.column("date"), sa.column("created_order")
    )
    db = op.get_bind()
    existing_ids = db.scalars(
        sa.select(weights.c.id).order_by(
            weights.c.date,
            sa.case((weights.c.id == "initial-profile", 0), else_=1),
            weights.c.id,
        )
    ).all()
    for order, identifier in enumerate(existing_ids, start=1):
        db.execute(
            weights.update()
            .where(weights.c.id == identifier)
            .values(created_order=order)
        )
    with op.batch_alter_table("weights") as batch:
        batch.alter_column(
            "created_order", existing_type=sa.BigInteger(), nullable=False
        )
        batch.create_index("ix_weights_created_order", ["created_order"], unique=True)


def downgrade():
    with op.batch_alter_table("weights") as batch:
        batch.drop_index("ix_weights_created_order")
        batch.drop_column("created_order")
