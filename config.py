"""
config.py – Central configuration loader for InfinitySignalBot.
Reads from .env; values can be overridden at runtime via the GUI.
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # ── Pocket Option ──────────────────────────────────────────
    SSID: str              = os.getenv("SSID", "")
    IS_DEMO: bool          = os.getenv("IS_DEMO", "true").lower() == "true"

    # ── Telegram ───────────────────────────────────────────────
    TELEGRAM_API_ID: int   = int(os.getenv("TELEGRAM_API_ID", "0"))
    TELEGRAM_API_HASH: str = os.getenv("TELEGRAM_API_HASH", "")
    TELEGRAM_PHONE: str    = os.getenv("TELEGRAM_PHONE", "")
    TELEGRAM_CHANNEL_ID: int = int(os.getenv("TELEGRAM_CHANNEL_ID", "0"))

    # ── Trading ────────────────────────────────────────────────
    BASE_AMOUNT: float          = float(os.getenv("BASE_AMOUNT", "1.0"))
    MARTINGALE_MULTIPLIER: float = float(os.getenv("MARTINGALE_MULTIPLIER", "2.0"))
    MAX_MARTINGALE_STEPS: int   = int(os.getenv("MAX_MARTINGALE_STEPS", "1"))
    DAILY_LOSS_LIMIT: float     = float(os.getenv("DAILY_LOSS_LIMIT", "50.0"))
    MAX_CONCURRENT_TRADES: int  = int(os.getenv("MAX_CONCURRENT_TRADES", "5"))

    # ── Filter ─────────────────────────────────────────────────
    FILTER_MODE: str = os.getenv("FILTER_MODE", "none")  # reversal | flow | none

    # ── Notifications ──────────────────────────────────────────
    # Create a bot via @BotFather and add its token + your chat_id here
    NOTIFY_BOT_TOKEN: str = os.getenv("NOTIFY_BOT_TOKEN", "")
    NOTIFY_CHAT_ID:   str = os.getenv("NOTIFY_CHAT_ID",   "")

    # Win/loss thresholds that trigger a notification ($)
    NOTIFY_WIN_THRESHOLD:  float = float(os.getenv("NOTIFY_WIN_THRESHOLD",  "0"))    # 0 = always
    NOTIFY_LOSS_THRESHOLD: float = float(os.getenv("NOTIFY_LOSS_THRESHOLD", "0"))    # 0 = always

    def update(self, **kwargs):
        """Update config values at runtime (from GUI settings panel)."""
        for k, v in kwargs.items():
            if hasattr(self, k):
                setattr(self, k, v)
