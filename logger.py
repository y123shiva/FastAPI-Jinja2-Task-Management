import logging
import os
import time
from logging.handlers import RotatingFileHandler

# 1. Ensure logs directory exists
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

# 2. Set log file path for general logs
APP_LOG_FILE = os.path.join(LOG_DIR, "app.log")

# 3. Set timestamps to UTC
logging.Formatter.converter = time.gmtime

# 4. Configure global log level from env (default INFO)
log_level_str = os.getenv("LOG_LEVEL", "INFO").upper()
log_level = getattr(logging, log_level_str, logging.INFO)

# 5. Define formatter
formatter = logging.Formatter(
    "%(asctime)s - %(levelname)s - %(name)s - [%(filename)s:%(lineno)d] - %(message)s"
)

# 6. File handler with rotation (5MB, 5 backups)
file_handler = RotatingFileHandler(APP_LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=5)
file_handler.setFormatter(formatter)

# 7. Console output handler
stream_handler = logging.StreamHandler()
stream_handler.setFormatter(formatter)

# 8. Apply global config
logging.basicConfig(
    level=log_level,
    handlers=[file_handler, stream_handler]
)

# 9. General-purpose application logger
logger = logging.getLogger(__name__)
logger.setLevel(log_level)


# 10. Per-task-per-user logger
def get_user_task_logger(task_id: int, user_id: int) -> logging.Logger:
    logger_name = f"task_{task_id}_user_{user_id}"
    log_file = os.path.join(LOG_DIR, f"{logger_name}.log")

    task_logger = logging.getLogger(logger_name)
    task_logger.setLevel(logging.INFO)
    task_logger.propagate = False  # Prevent double logging

    # Add handler only if it doesn't already exist
    if not any(isinstance(h, logging.FileHandler) and h.baseFilename == os.path.abspath(log_file)
               for h in task_logger.handlers):
        os.makedirs(LOG_DIR, exist_ok=True)  # Ensure logs directory exists
        handler = logging.FileHandler(log_file)
        handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        task_logger.addHandler(handler)

    return task_logger
