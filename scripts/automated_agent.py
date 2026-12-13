import sys
import os
import uuid
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import LocalSessionLocal
from app.models.product import Product
from app.models.order import Order, OrderItem
from app.models.user import User
from app.core.config import settings

def run_agent():
    print("Starting Automated Agent...")
    db = LocalSessionLocal()
    
    try:
        # 1. Ensure a test user exists
        user = db.query(User).filter(User.username == "admin").first()
        if not user:
            print("Admin user not found. Please run seed_employees.py first.")
            return

        # 2. Cycle of Test 1: Store JCEL 2, Currency USD
        print("\n--- Test Case 1: JCEL 2 (USD) ---")
        product_id = str(uuid.uuid4())
        p1 = Product(
            id=product_id,
            name="Agent Bot Phone X",
            sku=f"BOT-{uuid.uuid4().hex[:5].upper()}",
            price=750.0,
            stock_quantity=10,
            category="cellphone",
            store_id="JCEL 2"
        )
        db.add(p1)
        print(f"Product added: {p1.name} in Store: {p1.store_id}")

        order_id = str(uuid.uuid4())
        o1 = Order(
            id=order_id,
            user_id=user.id,
            customer_name="Agent Tester 1",
            status="completed",
            payment_method="Transfer",
            total_amount=750.0,
            store_id="JCEL 2",
            currency="USD"
        )
        db.add(o1)
        
        oi1 = OrderItem(
            id=str(uuid.uuid4()),
            order_id=order_id,
            product_id=product_id,
            quantity=1,
            unit_price=750.0
        )
        db.add(oi1)
        p1.stock_quantity -= 1
        print(f"Sale completed: {o1.total_amount} {o1.currency} at {o1.store_id}")

        # 3. Cycle of Test 2: Store JCEL 3, Currency NIO
        print("\n--- Test Case 2: JCEL 3 (NIO) ---")
        product_id2 = str(uuid.uuid4())
        p2 = Product(
            id=product_id2,
            name="Agent Bot Accessory Y",
            sku=f"BOT-{uuid.uuid4().hex[:5].upper()}",
            price=500.0,
            stock_quantity=50,
            category="accessory",
            store_id="JCEL 3"
        )
        db.add(p2)
        print(f"Product added: {p2.name} in Store: {p2.store_id}")

        order_id2 = str(uuid.uuid4())
        o2 = Order(
            id=order_id2,
            user_id=user.id,
            customer_name="Agent Tester 2",
            status="completed",
            payment_method="Cash",
            total_amount=500.0,
            store_id="JCEL 3",
            currency="NIO"
        )
        db.add(o2)
        
        oi2 = OrderItem(
            id=str(uuid.uuid4()),
            order_id=order_id2,
            product_id=product_id2,
            quantity=1,
            unit_price=500.0
        )
        db.add(oi2)
        p2.stock_quantity -= 1
        print(f"Sale completed: {o2.total_amount} {o2.currency} at {o2.store_id}")

        db.commit()
        print("\nAgent cycle finished successfully. Data committed to Local DB.")
        
    except Exception as e:
        db.rollback()
        print(f"Error during agent execution: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    run_agent()
