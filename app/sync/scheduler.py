from apscheduler.schedulers.background import BackgroundScheduler
from app.core import database
from app.sync.engine import SyncEngine
from app.services.offline_policy import mark_online
import logging

logger = logging.getLogger(__name__)

def perform_sync():
    local_db = database.LocalSessionLocal()
    neon_db = None
    # Read the live session factory: the desktop may load Neon from keyring
    # after this module has already been imported.
    if database.NeonSessionLocal:
        try:
            neon_db = database.NeonSessionLocal()
            engine = SyncEngine(local_db, neon_db)
            engine.sync_all()
            mark_online()
        except Exception as e:
            logger.error(f"Error during scheduled sync: {e}")
            raise e
        finally:
            if neon_db:
                neon_db.close()
    local_db.close()

def start_scheduler():
    scheduler = BackgroundScheduler()
    # Sync every 3 hours
    scheduler.add_job(perform_sync, 'interval', hours=3)
    scheduler.start()
    logger.info("Background sync scheduler started.")
    return scheduler
