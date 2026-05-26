"""add photo_hash for duplicate detection

Revision ID: 002
Revises: 001
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("submissions", sa.Column("photo_hash", sa.String(length=16), nullable=True))
    op.create_index("ix_submissions_photo_hash", "submissions", ["photo_hash"])


def downgrade() -> None:
    op.drop_index("ix_submissions_photo_hash", table_name="submissions")
    op.drop_column("submissions", "photo_hash")
