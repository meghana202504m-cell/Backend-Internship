
import logging
from logging.handlers import RotatingFileHandler

# Save logs in app.log
file_handler = RotatingFileHandler(
    "app.log",
    maxBytes=1_000_000,
    backupCount=3,
    encoding="utf-8"
)

file_handler.setLevel(logging.INFO)

formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)
file_handler.setFormatter(formatter)

logger = logging.getLogger("fastapi_app")
logger.setLevel(logging.INFO)
logger.propagate = False

# Avoid adding duplicate handlers
if not logger.handlers:
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

