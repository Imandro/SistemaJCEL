from app.core.database import LocalSessionLocal
from app.models.user import User

def fix_users():
    db = LocalSessionLocal()
    try:
        users = db.query(User).all()
        for u in users:
            if u.username == "admin":
                u.full_name = "Administrador"
                u.role = "admin"
                u.store_id = "JCEL"
            elif u.username == "Juan Carlos Gutierrez":
                u.full_name = "Juan Carlos Gutiérrez Valladares"
                u.store_id = "JCEL"
            elif u.username == "Carlos Gutierrez":
                u.full_name = "Carlos Gutiérrez"
                u.store_id = "JCEL 2"
            elif u.username == "Trabajador 3":
                u.full_name = "Trabajador 3"
                u.store_id = "JCEL 3"
            
            if not u.full_name:
                u.full_name = u.username
        
        db.commit()
        print("Users updated successfully")
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    fix_users()
