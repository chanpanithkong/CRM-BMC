"""temporary passwords end

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-24 20:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0008'
down_revision: Union[str, None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('temporary_until', sa.DateTime(timezone=True), nullable=True))
    # Temporary passwords given out before this version get their seven days from now.
    op.execute("ALTER TABLE users NO FORCE ROW LEVEL SECURITY")
    op.execute("UPDATE users SET temporary_until = now() + interval '7 days' WHERE must_change_password")
    op.execute("ALTER TABLE users FORCE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_column('users', 'temporary_until')
