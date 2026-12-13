"""remove_unique_constraints_v1

Revision ID: f053234bbcbc
Revises: a04c7d2a9c50
Create Date: 2026-03-10 10:13:46.449283

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f053234bbcbc'
down_revision: Union[str, None] = 'a04c7d2a9c50'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
