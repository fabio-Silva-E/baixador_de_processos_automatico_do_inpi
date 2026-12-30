import logging
from logging.handlers import RotatingFileHandler
from utils.app_storage import CONFIG_LOG_DIR

LOG_DIR = CONFIG_LOG_DIR
LOG_FILE = LOG_DIR / "app.log"

logger = logging.getLogger("CRASH.INPI")
logger.setLevel(logging.WARNING)
if not logger.handlers:
    handler = RotatingFileHandler(LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
