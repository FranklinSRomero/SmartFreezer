"""add user authorization flag"""

import sqlalchemy as sa

from alembic import op

revision = "20260407_0002"
down_revision = "20260406_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_authorized", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.alter_column("users", "is_authorized", server_default=None)


def downgrade() -> None:
    op.drop_column("users", "is_authorized")
