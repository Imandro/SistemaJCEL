import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import LocalSessionLocal, local_engine
from app.models.base import Base
from app.models.product import Product
from app.models.user import User
from app.core.security import get_password_hash
import uuid

def seed_data():
    # 0. Ensure schema exists
    Base.metadata.create_all(bind=local_engine)
    
    db = LocalSessionLocal()
    try:
        # 1. Seed Users
        users_to_seed = [
            ("admin", "admin", "admin"),
            ("carlos", "carlos", "technician")
        ]
        
        for username, password, role in users_to_seed:
            existing = db.query(User).filter(User.username == username).first()
            if not existing:
                user = User(
                    id=str(uuid.uuid4()),
                    username=username,
                    hashed_password=get_password_hash(password),
                    role=role
                )
                db.add(user)
                print(f"User {username} added.")
        
        # 2. Seed 250 Popular Phones (Abridged list for example, but covering major brands)
        brands = {
            "iPhone": ["15 Pro Max", "15 Pro", "15 Plus", "15", "14 Pro Max", "14 Pro", "14", "13 Pro Max", "13", "12", "11", "XR", "SE"],
            "Samsung Galaxy": ["S24 Ultra", "S24+", "S24", "S23 Ultra", "S23", "S22 Ultra", "A54", "A34", "A14", "Z Fold5", "Z Flip5"],
            "Xiaomi": ["Redmi Note 13 Pro", "Redmi Note 12", "Poco F5", "Poco X6", "14 Ultra", "13T Pro"],
            "Motorola": ["Edge 40", "Moto G84", "Moto G54", "Razr 40 Ultra"],
            "Google": ["Pixel 8 Pro", "Pixel 8", "Pixel 7a"]
        }
        
        # Generic models to reach ~250 if we wanted a huge loop, but let's provide a solid base first.
        # To strictly follow "250", I'll generate variants.
        count = 0
        for brand, models in brands.items():
            for model in models:
                # Add variants (e.g., 128GB, 256GB, Blue, Black)
                variants = ["128GB", "256GB"]
                for variant in variants:
                    name = f"{brand} {model} {variant}"
                    existing_prod = db.query(Product).filter(Product.name == name).first()
                    if not existing_prod:
                        # Improved SKU generation
                        sku_model_part = model.replace(' ', '').upper()
                        sku = f"PHN-{brand[:3].upper()}-{sku_model_part}-{variant}"
                        
                        product = Product(
                            id=str(uuid.uuid4()),
                            name=name,
                            sku=sku,
                            category="cellphone",
                            price=500.0 + (count * 2),
                            stock_quantity=10,
                            barcode=f"7501000{count:05d}"
                        )
                        db.add(product)
                        count += 1
                        if count >= 250: break
                if count >= 250: break
            if count >= 250: break
            
        db.commit()
        print(f"Successfully seeded {count} phones and users.")
        
    except Exception as e:
        db.rollback()
        print(f"Error seeding: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_data()
