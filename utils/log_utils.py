import logging
from pathlib import Path

LOG_DIR = Path("logs")
LOG_FILE = LOG_DIR / "app.log"

logger = logging.getLogger("CRASH.INPI")
logger.setLevel(logging.WARNING)
