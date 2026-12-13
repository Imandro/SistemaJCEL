"""add_product_currency

Revision ID: d8e2f3a4b5c6
Revises: c7d1f2a9b3e4
Create Date: 2026-12-03 19:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8e2f3a4b5c6'
down_revision: Union[str, None] = 'c7d1f2a9b3e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if inspector.has_table('products'):
        columns = {c['name'] for c in inspector.get_columns('products')}
        if 'currency' not in columns:
            op.add_column('products', sa.Column('currency', sa.String(), nullable=True, server_default='NIO'))


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if inspector.has_table('products'):
        columns = {c['name'] for c in inspector.get_columns('products')}
        if 'currency' in columns:
            op.drop_column('products', 'currency')
