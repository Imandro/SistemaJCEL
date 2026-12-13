"""inventory_professional_fields_and_stock_movements

Revision ID: c7d1f2a9b3e4
Revises: f053234bbcbc
Create Date: 2026-12-03 18:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c7d1f2a9b3e4'
down_revision: Union[str, None] = 'f053234bbcbc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = {c['name'] for c in inspector.get_columns('products')}

    new_columns = [
        ('brand', sa.Column('brand', sa.String(), nullable=True)),
        ('supplier', sa.Column('supplier', sa.String(), nullable=True)),
        ('location', sa.Column('location', sa.String(), nullable=True)),
        ('notes', sa.Column('notes', sa.Text(), nullable=True)),
        ('min_stock', sa.Column('min_stock', sa.Integer(), nullable=False, server_default='5')),
        ('is_active', sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true())),
    ]
    for name, column in new_columns:
        if name not in columns:
            op.add_column('products', column)

    if not inspector.has_table('stock_movements'):
        op.create_table(
            'stock_movements',
            sa.Column('id', sa.String(), primary_key=True),
            sa.Column('product_id', sa.String(), sa.ForeignKey('products.id'), nullable=False),
            sa.Column('store_id', sa.String(), nullable=False),
            sa.Column('user_id', sa.String(), sa.ForeignKey('users.id'), nullable=True),
            sa.Column('movement_type', sa.String(), nullable=False),
            sa.Column('quantity', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('qty_before', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('qty_after', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('reason', sa.String(), nullable=True),
            sa.Column('reference', sa.String(), nullable=True),
            sa.Column('notes', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.Column('last_synced_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_stock_movements_product_id', 'stock_movements', ['product_id'])
        op.create_index('ix_stock_movements_store_id', 'stock_movements', ['store_id'])


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if inspector.has_table('stock_movements'):
        op.drop_table('stock_movements')

    columns = {c['name'] for c in inspector.get_columns('products')}
    for name in ('is_active', 'min_stock', 'notes', 'location', 'supplier', 'brand'):
        if name in columns:
            op.drop_column('products', name)
