import sys
import os
from pathlib import Path
import uuid

# Add the project root to PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import LocalSessionLocal, NeonSessionLocal
from app.models.user import User
from app.core.security import get_password_hash

def seed_users_in_db(Session):
    db = Session()
    try:
        employees = [
            {"username": "Juan Carlos Gutierrez", "role": "admin"},
            {"username": "Carlos Gutierrez", "role": "admin"},
            {"username": "Trabajador 3", "role": "technician"},
        ]
        
        for emp in employees:
            existing = db.query(User).filter(User.username == emp["username"]).first()
            if not existing:
                new_user = User(
                    id=str(uuid.uuid4()),
                    username=emp["username"],
                    hashed_password=get_password_hash("1234"), # Default password for initial setup
                    role=emp["role"],
                    is_active=True
                )
                db.add(new_user)
                print(f"Added user: {emp['username']}")
            else:
                print(f"User {emp['username']} already exists.")
        
        db.commit()
    except Exception as e:
        print(f"Error seeding: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    print("Seeding Local DB...")
    seed_users_in_db(LocalSessionLocal)
    
    print("\nSeeding Neon DB...")
    seed_users_in_db(NeonSessionLocal)
    print("\n✅ User seeding complete.")
