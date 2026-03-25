"""skills_category_required_practice

Revision ID: c3e1f9b2d847
Revises: aaabcdebf54a
Create Date: 2026-03-04 00:00:00.000000

Adds category + required_for_role to skills.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'c3e1f9b2d847'
down_revision: Union[str, Sequence[str], None] = 'aaabcdebf54a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('skills', sa.Column('category', sa.String(50), nullable=True))
    op.add_column('skills', sa.Column('required_for_role', sa.Boolean(), nullable=False, server_default='false'))


def downgrade() -> None:
    op.drop_column('skills', 'required_for_role')
    op.drop_column('skills', 'category')
