import os
import sys
from sqlalchemy import create_engine, inspect
from dotenv import load_dotenv

# Add project root to path
sys.path.append(os.getcwd())

# Load .env
load_dotenv()
neon_url = os.getenv("NEON_DATABASE_URL")
local_url = "sqlite:///jcel_local.db" # Standard path in this project

if not neon_url:
    print("Error: No NEON_DATABASE_URL found in .env")
    sys.exit(1)

def get_cols(engine, table):
    try:
        inspector = inspect(engine)
        return {c["name"] for c in inspector.get_columns(table)}
    except:
        return set()

try:
    local_engine = create_engine(local_url)
    neon_engine = create_engine(neon_url)
    
    tables = ["products", "orders", "order_items"]
    
    for t in tables:
        lc = get_cols(local_engine, t)
        nc = get_cols(neon_engine, t)
        
        missing_in_neon = lc - nc
        if missing_in_neon:
            print(f"Table '{t}' is missing columns in Neon: {missing_in_neon}")
        else:
            print(f"Table '{t}' is synchronized.")

except Exception as e:
    print(f"Error: {e}")
