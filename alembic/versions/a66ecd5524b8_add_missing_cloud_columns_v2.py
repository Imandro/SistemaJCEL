"""Add missing cloud columns v2

Revision ID: a66ecd5524b8
Revises: 8e896305590b
Create Date: 2026-02-24 15:50:46.450780

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision: str = 'a66ecd5524b8'
down_revision: Union[str, None] = '8e896305590b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # Products
    op.add_column('products', sa.Column('barcode', sa.String(), nullable=True))
    op.add_column('products', sa.Column('imei', sa.String(), nullable=True))
    op.add_column('products', sa.Column('category', sa.String(), nullable=True))
    op.add_column('products', sa.Column('image_path', sa.String(), nullable=True))
    
    # Orders
    op.add_column('orders', sa.Column('is_repair', sa.Boolean(), nullable=True))
    op.add_column('orders', sa.Column('payment_method', sa.String(), nullable=True))
    op.add_column('orders', sa.Column('advance_payment', sa.Float(), nullable=True))
    op.add_column('orders', sa.Column('expected_delivery', sa.DateTime(), nullable=True))
    
    # OrderItems
    op.add_column('order_items', sa.Column('color', sa.String(), nullable=True))
    op.add_column('order_items', sa.Column('storage', sa.String(), nullable=True))
    op.add_column('order_items', sa.Column('battery_health', sa.String(), nullable=True))
    op.add_column('order_items', sa.Column('condition', sa.String(), nullable=True))
    op.add_column('order_items', sa.Column('is_recharge', sa.Boolean(), nullable=True))
    op.add_column('order_items', sa.Column('operator', sa.String(), nullable=True))
    op.add_column('order_items', sa.Column('phone_number', sa.String(), nullable=True))
    op.add_column('order_items', sa.Column('fault', sa.String(), nullable=True))

def downgrade() -> None:
    op.drop_column('order_items', 'fault')
    op.drop_column('order_items', 'phone_number')
    op.drop_column('order_items', 'operator')
    op.drop_column('order_items', 'is_recharge')
    op.drop_column('order_items', 'condition')
    op.drop_column('order_items', 'battery_health')
    op.drop_column('order_items', 'storage')
    op.drop_column('order_items', 'color')
    op.drop_column('orders', 'expected_delivery')
    op.drop_column('orders', 'advance_payment')
    op.drop_column('orders', 'payment_method')
    op.drop_column('orders', 'is_repair')
    op.drop_column('products', 'image_path')
    op.drop_column('products', 'category')
    op.drop_column('products', 'imei')
    op.drop_column('products', 'barcode')
