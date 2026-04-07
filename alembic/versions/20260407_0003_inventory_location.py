"""add optional inventory storage location"""

import sqlalchemy as sa

from alembic import op

revision = "20260407_0003"
down_revision = "20260407_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("inventory_lots", sa.Column("storage_location", sa.String(length=128), nullable=True))


def downgrade() -> None:
    op.drop_column("inventory_lots", "storage_location")
