"""add_portabilities

Revision ID: b7c1d2e3f4a5
Revises: d8e2f3a4b5c6
Create Date: 2026-12-12 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7c1d2e3f4a5'
down_revision: Union[str, None] = 'd8e2f3a4b5c6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if inspector.has_table('portabilities'):
        return
    op.create_table(
        'portabilities',
        sa.Column('id', sa.String(), primary_key=True),
        sa.Column('store_id', sa.String(), nullable=False),
        sa.Column('user_id', sa.String(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('customer_name', sa.String(), nullable=False),
        sa.Column('phone_number', sa.String(), nullable=False),
        sa.Column('current_operator', sa.String(), nullable=True),
        sa.Column('target_operator', sa.String(), nullable=True),
        sa.Column('id_number', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=True),
        sa.Column('folio', sa.String(), nullable=True),
        sa.Column('amount', sa.Float(), nullable=True),
        sa.Column('currency', sa.String(), nullable=True),
        sa.Column('payment_method', sa.String(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('is_deleted', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('last_synced_at', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_portabilities_store_id', 'portabilities', ['store_id'])
    op.create_index('ix_portabilities_phone_number', 'portabilities', ['phone_number'])
    op.create_index('ix_portabilities_status', 'portabilities', ['status'])


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if not inspector.has_table('portabilities'):
        return
    op.drop_index('ix_portabilities_status', table_name='portabilities')
    op.drop_index('ix_portabilities_phone_number', table_name='portabilities')
    op.drop_index('ix_portabilities_store_id', table_name='portabilities')
    op.drop_table('portabilities')
