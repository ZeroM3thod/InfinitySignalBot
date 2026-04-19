"""
main.py – InfinitySignalBot entry point.

Architecture:
  ┌─────────────────────────────────────────────────────────────┐
  │  Main Thread                                                │
  │  CustomTkinter (Dashboard) + BotController                  │
  └──────────────────────┬──────────────────────────────────────┘
                         │  queue.Queue  (thread-safe)
  ┌──────────────────────▼──────────────────────────────────────┐
  │  Background Thread                                          │
  │  asyncio event loop                                         │
  │  ├── PocketOptionClient                                     │
  │  ├── TradingEngine                                          │
  │  └── TelegramListener                                       │
  └─────────────────────────────────────────────────────────────┘
"""
from __future__ import annotations

import asyncio
import threading
from datetime import datetime
from typing import Optional

from config import Config
from modules.logger_util import setup_logger
from modules.signal_parser import TradingSignal
from modules.trading_engine import TradingEngine
from modules.telegram_listener import TelegramListener
from gui.dashboard import Dashboard
from modules.notifier import TelegramNotifier, NullNotifier

try:
    from pocketoptionapi_async import AsyncPocketOptionClient
except ImportError as e:
    raise SystemExit(
        "❌  pocketoptionapi_async is not installed.\n"
        "   Run:  pip install git+https://github.com/ChipaDevTeam/PocketOptionAPI.git"
    ) from e


log = setup_logger("InfinitySignalBot")


# ─────────────────────────────────────────────────────────────
# Bot Controller
# ─────────────────────────────────────────────────────────────

class BotController:
    """
    Bridges the GUI (main thread) and the async bot (background thread).
    All coroutines are submitted via schedule_coroutine().
    All GUI updates are done via dashboard.put_message().
    """

    def __init__(self):
        self.config   = Config()
        self.dashboard: Optional[Dashboard]       = None
        self.loop:     Optional[asyncio.AbstractEventLoop] = None

        self.client:   Optional[AsyncPocketOptionClient] = None
        self.trading_engine: Optional[TradingEngine]     = None
        self.telegram: Optional[TelegramListener]        = None
        self._tg_task: Optional[asyncio.Task]            = None
        self._bal_task: Optional[asyncio.Task]           = None
        self.notifier: TelegramNotifier | None = None
        self.running   = False

    # ─────────────────────────────────────────────────────────
    # Thread bridge
    # ─────────────────────────────────────────────────────────

    def schedule_coroutine(self, coro) -> None:
        """Submit a coroutine to the background asyncio loop (thread-safe)."""
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(coro, self.loop)

    def _run_loop(self) -> None:
        """Background thread: own asyncio event loop."""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    # ─────────────────────────────────────────────────────────
    # Logging
    # ─────────────────────────────────────────────────────────

    def _log(self, message: str, level: str = "INFO") -> None:
        log.info("[%s] %s", level, message)
        if self.dashboard:
            self.dashboard.put_message("log", {"message": message, "level": level})

    # ─────────────────────────────────────────────────────────
    # Bot lifecycle
    # ─────────────────────────────────────────────────────────

    async def start_bot(self) -> None:
        """Connect to Pocket Option + Telegram, then start engines."""
        if self.running:
            self._log("⚠️ Bot is already running.", "WARNING")
            return

        try:
            # ── Pocket Option connection ──────────────────────
            self._log("🔌 Connecting to Pocket Option…")
            self.client = AsyncPocketOptionClient(
                ssid           = self.config.SSID,
                is_demo        = self.config.IS_DEMO,
                enable_logging = False,
            )
            await self.client.connect()
            self._log("✅ Pocket Option connected.")
            self.dashboard.put_message("status", {"pocket": "connected"})

            bal = await self.client.get_balance()
            self.dashboard.put_message("balance", {"balance": bal.balance})

            mode = "DEMO" if self.config.IS_DEMO else "REAL"
            self._log(f"💰 Balance: ${bal.balance:.2f}  [{mode}]")

            # ── Telegram notifier ─────────────────────────────
            if self.config.NOTIFY_BOT_TOKEN and self.config.NOTIFY_CHAT_ID:
                self.notifier = TelegramNotifier(
                    self.config.NOTIFY_BOT_TOKEN, self.config.NOTIFY_CHAT_ID
                )
                self._log("🔔 Telegram notifier enabled.")
            else:
                self.notifier = NullNotifier()

            # ── Trading engine ────────────────────────────────
            self.trading_engine = TradingEngine(
                client           = self.client,
                config           = self.config,
                log_callback     = self._log,
                trade_callback   = self._on_trade_result,
                balance_callback = lambda b: self.dashboard.put_message("balance", {"balance": b}),
                notifier         = self.notifier,
            )
            self.trading_engine.running = True

            # ── Telegram listener ─────────────────────────────
            self.telegram = TelegramListener(
                config          = self.config,
                signal_callback = self._on_signal,
                log_callback    = self._log,
            )
            self.dashboard.put_message("status", {"telegram": "connecting"})
            self._tg_task = asyncio.create_task(self.telegram.start())

            # ── Balance refresh loop ──────────────────────────
            self._bal_task = asyncio.create_task(self._balance_loop())

            self.running = True
            self._log(f"🚀 Bot started in {mode} mode.  Waiting for signals…", "SUCCESS")
            asyncio.create_task(self.notifier.on_bot_start(mode, bal.balance))

        except Exception as exc:
            self._log(f"❌ Failed to start bot: {exc}", "ERROR")
            self.dashboard.put_message("status", {"pocket": "disconnected"})

    async def stop_bot(self) -> None:
        """Gracefully stop all tasks and disconnect."""
        if not self.running:
            return

        self.running = False

        if self._bal_task:
            self._bal_task.cancel()

        if self.trading_engine:
            self.trading_engine.running = False

        if self.telegram:
            await self.telegram.stop()
            if self._tg_task:
                self._tg_task.cancel()

        if self.client:
            try:
                await self.client.disconnect()
            except Exception:
                pass

        self.dashboard.put_message("status", {"pocket": "disconnected", "telegram": "disconnected"})
        self._log("🛑 Bot stopped.", "WARNING")

        if self.notifier and self.trading_engine:
            pnl    = self.trading_engine.daily_profit - self.trading_engine.daily_loss
            total  = len(self.trading_engine.trade_history)
            asyncio.create_task(self.notifier.on_bot_stop(pnl, total))

    # ─────────────────────────────────────────────────────────
    # Callbacks
    # ─────────────────────────────────────────────────────────

    async def _on_signal(self, signal: TradingSignal) -> None:
        """Called by TelegramListener for every valid signal."""
        if self.dashboard:
            self.dashboard.put_message("signal", {
                "time"     : datetime.now().strftime("%H:%M:%S"),
                "asset"    : signal.asset,
                "direction": signal.direction,
                "entry"    : signal.entry_time,
                "expiry"   : signal.expiry,
                "filter"   : self.config.FILTER_MODE,
                "action"   : "Scheduled",
            })

        if self.trading_engine:
            await self.trading_engine.process_signal(signal)

    def _on_trade_result(self, record: dict) -> None:
        """Called by TradingEngine after each trade resolves."""
        if self.dashboard:
            self.dashboard.put_message("trade", record)

        # Update martingale sidebar if engine available
        if self.trading_engine and self.dashboard:
            mg = self.trading_engine.martingale
            asset = record.get("asset", "")
            if asset:
                s = mg.state(asset)
                self.dashboard.put_message("martingale", {
                    "step"       : s.current_step,
                    "next_amount": s.get_next_amount() if s.can_martingale else 0.0,
                })
            # Update active trades count
            self.dashboard.put_message("active_trades", self.trading_engine._concurrent)

    # ─────────────────────────────────────────────────────────
    # Manual trade (GUI sidebar)
    # ─────────────────────────────────────────────────────────

    async def manual_trade(self, asset: str, direction: str, amount: float) -> None:
        """Place a manual trade directly from the GUI sidebar."""
        if not self.client:
            self._log("❌ Not connected. Start the bot first.", "ERROR")
            return
        try:
            from pocketoptionapi_async import OrderDirection
            dir_enum = OrderDirection.CALL if direction == "CALL" else OrderDirection.PUT
            order = await self.client.place_order(
                asset=asset, amount=amount, direction=dir_enum, duration=59)
            self._log(f"🖐 Manual order placed: {order.order_id}  "
                      f"{asset} {direction} ${amount:.2f}", "SUCCESS")

            # Wait and check result
            await asyncio.sleep(70)
            result = await self.client.check_order_result(order.order_id)
            if result:
                profit = float(getattr(result, "profit", 0.0))
                won    = profit > 0
                record = {
                    "time"     : __import__("datetime").datetime.now().strftime("%H:%M:%S"),
                    "asset"    : asset,
                    "direction": direction,
                    "amount"   : amount,
                    "profit"   : profit,
                    "result"   : "WIN" if won else "LOSS",
                    "step"     : 0,
                    "order_id" : order.order_id,
                }
                if self.trading_engine:
                    self.trading_engine.trade_history.append(record)
                    self.trading_engine.stats.record(record)
                self._on_trade_result(record)
                bal = await self.client.get_balance()
                self.dashboard.put_message("balance", {"balance": bal.balance})
        except Exception as exc:
            self._log(f"❌ Manual trade error: {exc}", "ERROR")

    # ─────────────────────────────────────────────────────────
    # Test notification
    # ─────────────────────────────────────────────────────────

    async def test_notification(self, token: str, chat_id: str) -> None:
        """Send a test Telegram notification with the given credentials."""
        from modules.notifier import TelegramNotifier
        notifier = TelegramNotifier(token, chat_id)
        ok = await notifier.send(
            "✅ <b>InfinitySignalBot Test</b>\n"
            "Your Telegram notification is working correctly!"
        )
        if ok:
            self._log("✅ Test notification sent successfully.", "SUCCESS")
        else:
            self._log("❌ Test notification failed. Check token and chat_id.", "ERROR")

    # ─────────────────────────────────────────────────────────
    # Balance refresh loop
    # ─────────────────────────────────────────────────────────

    async def _balance_loop(self) -> None:
        while self.running:
            try:
                bal = await self.client.get_balance()
                if self.dashboard:
                    self.dashboard.put_message("balance", {"balance": bal.balance})
            except asyncio.CancelledError:
                break
            except Exception:
                pass
            await asyncio.sleep(30)

    # ─────────────────────────────────────────────────────────
    # Entry
    # ─────────────────────────────────────────────────────────

    def run(self) -> None:
        """Start the background loop, then launch the GUI on the main thread."""
        # Background async thread
        t = threading.Thread(target=self._run_loop, daemon=True, name="BotLoop")
        t.start()

        # GUI (blocks until window is closed)
        self.dashboard = Dashboard(self)
        self.dashboard.mainloop()

        # Cleanup on GUI close
        if self.running:
            asyncio.run_coroutine_threadsafe(self.stop_bot(), self.loop).result(timeout=5)
        if self.loop and self.loop.is_running():
            self.loop.call_soon_threadsafe(self.loop.stop)


# ─────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("   🤖  InfinitySignalBot  –  Pocket Option Auto Trader")
    print("   Version 1.0  |  April 2026")
    print("=" * 60)
    BotController().run()
