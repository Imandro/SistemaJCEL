import sys
import os
from pathlib import Path
import uuid

# Add the project root to PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import LocalSessionLocal
from app.models.user import User
from app.core.security import get_password_hash

def seed_branch_staff():
    db = LocalSessionLocal()
    try:
        # Define the target distribution
        staff_data = [
            # JCEL (Principal) - 3 workers
            {"username": "Juan Carlos Gutierrez", "full_name": "Juan Carlos Gutiérrez Valladares", "store_id": "JCEL", "role": "admin"},
            {"username": "Carlos Gutierrez", "full_name": "Carlos Gutiérrez", "store_id": "JCEL", "role": "admin"},
            {"username": "Trabajador 3", "full_name": "Trabajador 3", "store_id": "JCEL", "role": "technician"},
            
            # JCEL 2 - 2 workers
            {"username": "trabajador1_jcel2", "full_name": "Trabajador 1 (JCEL 2)", "store_id": "JCEL 2", "role": "technician"},
            {"username": "trabajador2_jcel2", "full_name": "Trabajador 2 (JCEL 2)", "store_id": "JCEL 2", "role": "technician"},
            
            # JCEL 3 - 2 workers
            {"username": "trabajador1_jcel3", "full_name": "Trabajador 1 (JCEL 3)", "store_id": "JCEL 3", "role": "technician"},
            {"username": "trabajador2_jcel3", "full_name": "Trabajador 2 (JCEL 3)", "store_id": "JCEL 3", "role": "technician"},
        ]
        
        # Cleanup previously named generic users (Maria, Jose, etc) to avoid clutter
        old_names = ["Maria Auxiliadora", "Jose Luis", "Francisco Javier", "Ana Maria"]
        db.query(User).filter(User.username.in_(old_names)).delete(synchronize_session=False)

        for data in staff_data:
            existing = db.query(User).filter(User.username == data["username"]).first()
            if existing:
                print(f"Updating existing user: {data['username']} -> {data['store_id']}")
                existing.full_name = data["full_name"]
                existing.store_id = data["store_id"]
                existing.role = data["role"]
            else:
                print(f"Creating new user: {data['username']} in {data['store_id']}")
                new_user = User(
                    id=str(uuid.uuid4()),
                    username=data["username"],
                    full_name=data["full_name"],
                    hashed_password=get_password_hash("1234"),
                    role=data["role"],
                    store_id=data["store_id"],
                    is_active=True
                )
                db.add(new_user)
        
        db.commit()
        print("Staff distribution complete.")
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_branch_staff()
