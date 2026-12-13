from sqlalchemy import create_engine, text
import os
import sys

# Add app to path
sys.path.append(os.getcwd())
from app.core.config import settings

engine = create_engine(settings.NEON_DATABASE_URL)
with engine.connect() as conn:
    conn.execute(text("DELETE FROM alembic_version"))
    conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('8e896305590b')"))
    conn.commit()
print('Alembic state on Neon reset to 8e896305590b')
