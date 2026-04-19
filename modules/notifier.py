"""
modules/notifier.py – Sends Telegram Bot API notifications for big wins/losses.

Uses urllib (stdlib only, no extra install).
Runs in an asyncio executor so it never blocks the trading loop.

Setup:
  1. Create a bot via @BotFather, get BOT_TOKEN.
  2. Find your personal chat_id (send a message to the bot, then call
     https://api.telegram.org/bot<TOKEN>/getUpdates).
  3. Add NOTIFY_BOT_TOKEN and NOTIFY_CHAT_ID to .env.
"""
from __future__ import annotations

import asyncio
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

logger = logging.getLogger("InfinitySignalBot")


class TelegramNotifier:
    """Async Telegram notification sender (no aiohttp required)."""

    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token.strip()
        self.chat_id   = str(chat_id).strip()
        self.enabled   = bool(self.bot_token and self.chat_id)
        if self.enabled:
            logger.info("TelegramNotifier ready (chat_id=%s)", self.chat_id)

    # ─────────────────────────────────────────────────────────
    # High-level helpers (called from TradingEngine)
    # ─────────────────────────────────────────────────────────

    async def on_win(self, asset: str, amount: float, profit: float, step: int) -> None:
        if not self.enabled:
            return
        msg = (
            f"🎉 <b>WIN</b>  |  {asset}\n"
            f"💰 Profit : <b>+${profit:.2f}</b>\n"
            f"📊 Amount : ${amount:.2f}\n"
            f"🔄 Step   : {step}\n"
            f"🕐 Time   : {datetime.now().strftime('%H:%M:%S')}"
        )
        await self.send(msg)

    async def on_loss(self, asset: str, amount: float, loss: float, step: int) -> None:
        if not self.enabled:
            return
        msg = (
            f"💔 <b>LOSS</b>  |  {asset}\n"
            f"📉 Loss   : <b>-${abs(loss):.2f}</b>\n"
            f"📊 Amount : ${amount:.2f}\n"
            f"🔄 Step   : {step}\n"
            f"🕐 Time   : {datetime.now().strftime('%H:%M:%S')}"
        )
        await self.send(msg)

    async def on_daily_limit(self, daily_loss: float, limit: float) -> None:
        if not self.enabled:
            return
        msg = (
            f"⛔ <b>DAILY LOSS LIMIT REACHED</b>\n"
            f"📉 Loss today : ${daily_loss:.2f}\n"
            f"🛑 Limit      : ${limit:.2f}\n"
            f"🕐 Time       : {datetime.now().strftime('%H:%M:%S')}\n\n"
            f"Bot has been paused automatically."
        )
        await self.send(msg)

    async def on_bot_start(self, mode: str, balance: float) -> None:
        if not self.enabled:
            return
        await self.send(
            f"🚀 <b>InfinitySignalBot Started</b>\n"
            f"Mode    : {mode}\n"
            f"Balance : ${balance:.2f}\n"
            f"Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

    async def on_bot_stop(self, net_pnl: float, total_trades: int) -> None:
        if not self.enabled:
            return
        sign = "+" if net_pnl >= 0 else ""
        await self.send(
            f"🛑 <b>InfinitySignalBot Stopped</b>\n"
            f"Session P/L : {sign}${net_pnl:.2f}\n"
            f"Total trades: {total_trades}\n"
            f"Time        : {datetime.now().strftime('%H:%M:%S')}"
        )

    # ─────────────────────────────────────────────────────────
    # Core send
    # ─────────────────────────────────────────────────────────

    async def send(self, text: str) -> bool:
        """Non-blocking Telegram API call.  Returns True on success."""
        if not self.enabled:
            return False
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(None, self._send_sync, text)
            return True
        except Exception as exc:
            logger.warning("Telegram notify failed: %s", exc)
            return False

    def _send_sync(self, text: str) -> None:
        url     = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = json.dumps({
            "chat_id"   : self.chat_id,
            "text"      : text,
            "parse_mode": "HTML",
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data    = payload,
            headers = {"Content-Type": "application/json"},
            method  = "POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}")


# ─────────────────────────────────────────────────────────────
# Disabled stub (used when no token is configured)
# ─────────────────────────────────────────────────────────────

class NullNotifier(TelegramNotifier):
    """No-op notifier used when NOTIFY_BOT_TOKEN is not set."""

    def __init__(self):
        super().__init__("", "")

    async def send(self, text: str) -> bool:          # type: ignore[override]
        return False
