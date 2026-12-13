"""add physical device units for used and refurbished phones"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e1f2a3b4c5d6"
down_revision: Union[str, None] = "b7c1d2e3f4a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)

    if not inspector.has_table("device_units"):
        op.create_table(
            "device_units",
            sa.Column("id", sa.String(), primary_key=True),
            sa.Column("product_id", sa.String(), sa.ForeignKey("products.id"), nullable=False),
            sa.Column("store_id", sa.String(), nullable=False),
            sa.Column("imei1", sa.String(), nullable=True),
            sa.Column("imei2", sa.String(), nullable=True),
            sa.Column("serial_number", sa.String(), nullable=True),
            sa.Column("storage", sa.String(), nullable=True),
            sa.Column("color", sa.String(), nullable=True),
            sa.Column("battery_health", sa.Integer(), nullable=True),
            sa.Column("condition_grade", sa.String(), nullable=True),
            sa.Column("condition_notes", sa.Text(), nullable=True),
            sa.Column("functional_tests", sa.Text(), nullable=True),
            sa.Column("carrier", sa.String(), nullable=True),
            sa.Column("is_unlocked", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("activation_lock", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("accessories", sa.Text(), nullable=True),
            sa.Column("warranty_period", sa.String(), nullable=True),
            sa.Column("purchase_price", sa.Float(), nullable=True),
            sa.Column("sale_price", sa.Float(), nullable=True),
            sa.Column("location", sa.String(), nullable=True),
            sa.Column("image_path", sa.String(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("status", sa.String(), nullable=False, server_default="available"),
            sa.Column("qr_token", sa.String(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("last_synced_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_device_units_product_id", "device_units", ["product_id"])
        op.create_index("ix_device_units_store_id", "device_units", ["store_id"])
        op.create_index("ix_device_units_imei1", "device_units", ["imei1"])
        op.create_index("ix_device_units_imei2", "device_units", ["imei2"])
        op.create_index("ix_device_units_serial_number", "device_units", ["serial_number"])
        op.create_index("ix_device_units_status", "device_units", ["status"])
        op.create_index("ix_device_units_qr_token", "device_units", ["qr_token"], unique=True)

    order_item_columns = {c["name"] for c in sa.inspect(conn).get_columns("order_items")}
    if "device_unit_id" not in order_item_columns:
        op.add_column("order_items", sa.Column("device_unit_id", sa.String(), nullable=True))
        op.create_index("ix_order_items_device_unit_id", "order_items", ["device_unit_id"])

    existing_indexes = {idx["name"] for idx in sa.inspect(conn).get_indexes("products")}
    if "ix_products_store_active_category" not in existing_indexes:
        op.create_index("ix_products_store_active_category", "products", ["store_id", "is_active", "category"])
    if "ix_products_store_stock" not in existing_indexes:
        op.create_index("ix_products_store_stock", "products", ["store_id", "stock_quantity"])
    order_indexes = {idx["name"] for idx in sa.inspect(conn).get_indexes("order_items")}
    if "ix_order_items_order_id" not in order_indexes:
        op.create_index("ix_order_items_order_id", "order_items", ["order_id"])
    if "ix_order_items_product_id" not in order_indexes:
        op.create_index("ix_order_items_product_id", "order_items", ["product_id"])


def downgrade() -> None:
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if inspector.has_table("order_items"):
        columns = {c["name"] for c in inspector.get_columns("order_items")}
        if "device_unit_id" in columns:
            op.drop_index("ix_order_items_device_unit_id", table_name="order_items")
            op.drop_column("order_items", "device_unit_id")
    if inspector.has_table("device_units"):
        op.drop_table("device_units")
