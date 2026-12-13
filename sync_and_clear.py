from sqlalchemy import create_engine, text, inspect
import sys
import os
import uuid

# Add app to path
sys.path.append(os.getcwd())
try:
    from app.core.config import settings
    from app.models.product import Product
    from app.models.order import OrderItem, Order
    from app.core.database import NeonSessionLocal
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)

engine = create_engine(settings.NEON_DATABASE_URL)
commands = [
    'ALTER TABLE products ADD COLUMN IF NOT EXISTS barcode VARCHAR;',
    'ALTER TABLE products ADD COLUMN IF NOT EXISTS imei VARCHAR;',
    'ALTER TABLE products ADD COLUMN IF NOT EXISTS category VARCHAR;',
    'ALTER TABLE products ADD COLUMN IF NOT EXISTS image_path VARCHAR;',
    'ALTER TABLE orders ADD COLUMN IF NOT EXISTS is_repair BOOLEAN;',
    'ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_method VARCHAR;',
    'ALTER TABLE orders ADD COLUMN IF NOT EXISTS advance_payment FLOAT;',
    'ALTER TABLE orders ADD COLUMN IF NOT EXISTS expected_delivery TIMESTAMP;',
    'ALTER TABLE orders ADD COLUMN IF NOT EXISTS seller_name VARCHAR;',
    'ALTER TABLE order_items ADD COLUMN IF NOT EXISTS color VARCHAR;',
    'ALTER TABLE order_items ADD COLUMN IF NOT EXISTS storage VARCHAR;',
    'ALTER TABLE order_items ADD COLUMN IF NOT EXISTS battery_health VARCHAR;',
    'ALTER TABLE order_items ADD COLUMN IF NOT EXISTS condition VARCHAR;',
    'ALTER TABLE order_items ADD COLUMN IF NOT EXISTS is_recharge BOOLEAN;',
    'ALTER TABLE order_items ADD COLUMN IF NOT EXISTS operator VARCHAR;',
    'ALTER TABLE order_items ADD COLUMN IF NOT EXISTS phone_number VARCHAR;',
    'ALTER TABLE order_items ADD COLUMN IF NOT EXISTS fault VARCHAR;'
]

print("Starting schema sync...")
with engine.connect() as conn:
    for cmd in commands:
        try:
            conn.execute(text(cmd))
            print(f"Executed: {cmd[:40]}...")
        except Exception as e:
            print(f"Warning on {cmd[:20]}: {e}")
    
    # Force alembic sync
    try:
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('a66ecd5524b8') ON CONFLICT (version_num) DO UPDATE SET version_num = 'a66ecd5524b8'"))
        conn.commit()
    except Exception as e:
        print(f"Alembic sync warning: {e}")
    conn.commit()

print("Clearing data...")
db = NeonSessionLocal()
try:
    db.query(OrderItem).delete()
    db.query(Order).delete()
    db.query(Product).filter(Product.name != 'Recarga de Saldo').delete()
    
    recharge = db.query(Product).filter(Product.name == 'Recarga de Saldo').first()
    if not recharge:
        db.add(Product(
            id=str(uuid.uuid4()),
            name='Recarga de Saldo',
            sku='RECARGA-VIRTUAL',
            price=0.0,
            stock_quantity=9999,
            category='general'
        ))
    db.commit()
    print("✅ Neon Database is now clean and synced.")
except Exception as e:
    print(f"Error clearing data: {e}")
    db.rollback()
finally:
    db.close()
