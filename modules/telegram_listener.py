"""
modules/telegram_listener.py – Connects to Telegram via Telethon and
forwards valid trading signals to the callback.

Session file is stored as "infinity_session.session" in the working directory.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Callable, Optional

from telethon import TelegramClient, events
from telethon.errors import FloodWaitError

from config import Config
from modules.signal_parser import parse_signal, TradingSignal

logger = logging.getLogger("InfinitySignalBot")


class TelegramListener:
    def __init__(
        self,
        config: Config,
        signal_callback: Callable[[TradingSignal], None],
        log_callback: Callable[[str, str], None] | None = None,
    ):
        self.config          = config
        self._signal_cb      = signal_callback
        self._log_cb         = log_callback or (lambda m, l: None)
        self._client: Optional[TelegramClient] = None
        self.running: bool   = False
        self.connected: bool = False

    # ──────────────────────────────────────────────────────────
    # Public
    # ──────────────────────────────────────────────────────────

    async def start(self) -> None:
        """Connect to Telegram and start listening.  Blocks until disconnected."""
        while True:  # auto-reconnect loop
            try:
                await self._connect_and_listen()
            except FloodWaitError as e:
                self._log(f"⏳ Telegram flood wait: {e.seconds}s", "WARNING")
                await asyncio.sleep(e.seconds)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self._log(f"❌ Telegram error: {exc}  — reconnecting in 10 s", "ERROR")
                self.connected = False
                if not self.running:
                    break
                await asyncio.sleep(10)

    async def stop(self) -> None:
        """Gracefully stop the listener."""
        self.running = False
        if self._client and self._client.is_connected():
            await self._client.disconnect()
        self.connected = False
        self._log("📴 Telegram disconnected.", "INFO")

    # ──────────────────────────────────────────────────────────
    # Internal
    # ──────────────────────────────────────────────────────────

    async def _connect_and_listen(self) -> None:
        self._client = TelegramClient(
            "infinity_session",
            self.config.TELEGRAM_API_ID,
            self.config.TELEGRAM_API_HASH,
        )

        await self._client.start(phone=self.config.TELEGRAM_PHONE)
        self.running   = True
        self.connected = True
        self._log("✅ Telegram connected and authenticated.", "INFO")

        # Resolve channel entity once (handles int IDs and usernames)
        channel_id = self.config.TELEGRAM_CHANNEL_ID
        try:
            entity = await self._client.get_entity(channel_id)
            self._log(f"📡 Monitoring channel: {getattr(entity, 'title', channel_id)}", "INFO")
        except Exception as exc:
            self._log(f"⚠️ Could not resolve channel {channel_id}: {exc}", "WARNING")
            entity = channel_id  # fall back to raw ID

        @self._client.on(events.NewMessage(chats=entity))
        async def _on_message(event: events.NewMessage.Event) -> None:
            if not self.running:
                return

            text = event.message.message or ""
            signal = parse_signal(text)

            if signal:
                self._log(
                    f"📨 Signal → {signal.asset}  {signal.direction}  "
                    f"@ {signal.entry_time}",
                    "INFO",
                )
                asyncio.create_task(self._signal_cb(signal))

        self._log("👂 Listening for new messages…", "INFO")
        await self._client.run_until_disconnected()

    # ──────────────────────────────────────────────────────────
    # Logging
    # ──────────────────────────────────────────────────────────

    def _log(self, msg: str, level: str = "INFO") -> None:
        self._log_cb(msg, level)
        lvl = getattr(logging, level.upper(), logging.INFO)
        logger.log(lvl, msg)
