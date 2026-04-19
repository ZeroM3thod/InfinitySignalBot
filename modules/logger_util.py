"""
modules/logger_util.py – File + console logging for InfinitySignalBot.
"""
import logging
import os
from datetime import datetime


def setup_logger(name: str = "InfinitySignalBot") -> logging.Logger:
    """Return a logger that writes to bot_logs/ with timestamps."""
    os.makedirs("bot_logs", exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)

    if logger.handlers:
        return logger

    fmt = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s",
                            datefmt="%Y-%m-%d %H:%M:%S")

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)

    # File handler (new file per day)
    log_file = os.path.join("bot_logs", f"bot_{datetime.now().strftime('%Y%m%d')}.log")
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)

    logger.addHandler(ch)
    logger.addHandler(fh)
    return logger
