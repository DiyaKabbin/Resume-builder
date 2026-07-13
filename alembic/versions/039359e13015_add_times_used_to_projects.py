"""add times_used to projects

Revision ID: 039359e13015
Revises: 80785633ce8d
Create Date: 2026-07-13 07:47:07.315395

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '039359e13015'
down_revision: Union[str, Sequence[str], None] = '80785633ce8d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('projects', sa.Column('times_used', sa.Integer(), server_default='0'))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('projects', 'times_used')
