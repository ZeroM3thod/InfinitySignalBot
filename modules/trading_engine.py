"""
modules/trading_engine.py – Schedules, filters, and executes trades.

Flow for every incoming TradingSignal:
  1. Guard checks (running, daily loss limit, concurrent trades cap)
  2. Compute wait time → sleep until 1 s before entry_time
  3. Fetch previous candle + apply filter (reversal / flow / none)
  4. place_order()
  5. Wait for result (59 s expiry + 11 s buffer = 70 s)
  6. On loss and still within martingale budget → schedule martingale trade
     on the very next candle open
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Callable, List, Optional

from pocketoptionapi_async import AsyncPocketOptionClient, OrderDirection

from config import Config
from modules.signal_parser import TradingSignal
from modules.candle_filter import get_previous_candle_color, apply_filter
from modules.martingale import MartingaleManager
from modules.stats import StatsTracker
from modules.notifier import TelegramNotifier, NullNotifier

logger = logging.getLogger("InfinitySignalBot")


class TradingEngine:
    def __init__(
        self,
        client: AsyncPocketOptionClient,
        config: Config,
        log_callback: Callable[[str, str], None] | None = None,
        trade_callback: Callable[[dict], None] | None = None,
        balance_callback: Callable[[float], None] | None = None,
        notifier: "TelegramNotifier | None" = None,
    ):
        self.client           = client
        self.config           = config
        self._log_cb          = log_callback  or (lambda m, l: None)
        self._trade_cb        = trade_callback or (lambda d: None)
        self._balance_cb      = balance_callback or (lambda b: None)
        self.notifier         = notifier or NullNotifier()

        self.martingale       = MartingaleManager(
            base_amount = config.BASE_AMOUNT,
            multiplier  = config.MARTINGALE_MULTIPLIER,
            max_steps   = config.MAX_MARTINGALE_STEPS,
        )
        self.stats            = StatsTracker()

        self.running:         bool  = False
        self.filter_mode:     str   = config.FILTER_MODE
        self.daily_loss:      float = 0.0
        self.daily_profit:    float = 0.0
        self._concurrent:     int   = 0
        self.trade_history:   List[dict] = []

    # ──────────────────────────────────────────────────────────
    # Public
    # ──────────────────────────────────────────────────────────

    async def process_signal(self, signal: TradingSignal) -> None:
        """Entry point for every incoming signal from Telegram."""
        if not self.running:
            return

        # Guard: daily loss
        if self.daily_loss >= self.config.DAILY_LOSS_LIMIT:
            self._log(
                f"⛔ Daily loss limit ${self.config.DAILY_LOSS_LIMIT:.2f} reached. "
                f"Signal {signal.asset} skipped.",
                "WARNING",
            )
            return

        # Guard: concurrent cap
        if self._concurrent >= self.config.MAX_CONCURRENT_TRADES:
            self._log(
                f"⚠️ Max concurrent trades ({self.config.MAX_CONCURRENT_TRADES}) "
                f"reached. Skipping {signal.asset} {signal.direction}.",
                "WARNING",
            )
            return

        asyncio.create_task(self._schedule_trade(signal, amount_override=None, step=0))

    def reset_daily(self) -> None:
        self.daily_loss   = 0.0
        self.daily_profit = 0.0
        self.martingale.reset_all()
        self.stats.reset()
        self._log("🔄 Daily stats reset.", "INFO")

    def update_settings(
        self,
        base_amount: float,
        multiplier: float,
        max_steps: int,
        daily_limit: float,
        max_concurrent: int,
        filter_mode: str,
    ) -> None:
        self.config.BASE_AMOUNT          = base_amount
        self.config.MARTINGALE_MULTIPLIER = multiplier
        self.config.MAX_MARTINGALE_STEPS  = max_steps
        self.config.DAILY_LOSS_LIMIT      = daily_limit
        self.config.MAX_CONCURRENT_TRADES = max_concurrent
        self.filter_mode                  = filter_mode
        self.martingale.update_settings(base_amount, multiplier, max_steps)
        self._log("⚙️ Settings updated.", "INFO")

    # ──────────────────────────────────────────────────────────
    # Internal scheduling
    # ──────────────────────────────────────────────────────────

    async def _schedule_trade(
        self,
        signal: TradingSignal,
        amount_override: float | None,
        step: int,
    ) -> None:
        """Sleep until 1 second before entry_time, then execute."""
        try:
            wait = self._seconds_until_trade(signal.entry_time)

            if wait is None:
                self._log(
                    f"⏩ Entry {signal.entry_time} already passed for {signal.asset}. Skipping.",
                    "WARNING",
                )
                return

            amount = amount_override or self.config.BASE_AMOUNT

            if wait > 0:
                self._log(
                    f"⏰ Waiting {wait:.1f}s → {signal.asset} "
                    f"{signal.direction} @ {signal.entry_time}  "
                    f"Step {step}  ${amount:.2f}"
                )
                await asyncio.sleep(wait)

            await self._execute_trade(signal, amount, step)

        except asyncio.CancelledError:
            pass
        except Exception as exc:
            self._log(f"❌ _schedule_trade error: {exc}", "ERROR")

    async def _execute_trade(
        self,
        signal: TradingSignal,
        amount: float,
        step: int,
    ) -> None:
        """Apply filter → place order → wait → process result."""
        try:
            # ── Candle filter ─────────────────────────────────
            if self.filter_mode != "none":
                color = await get_previous_candle_color(self.client, signal.asset)
                ok    = apply_filter(signal.direction, color, self.filter_mode)
                tag   = self.filter_mode.upper()

                if ok:
                    self._log(
                        f"✅ [{tag}] {signal.asset} {signal.direction} "
                        f"passed  (prev candle: {color})"
                    )
                else:
                    self._log(
                        f"🚫 [{tag}] {signal.asset} {signal.direction} "
                        f"BLOCKED (prev candle: {color})",
                        "WARNING",
                    )
                    return

            # ── Place order ───────────────────────────────────
            direction = (
                OrderDirection.CALL if signal.direction == "CALL"
                else OrderDirection.PUT
            )
            self._concurrent += 1
            self._log(
                f"📈 Placing  {signal.asset} | {signal.direction} | "
                f"${amount:.2f} | 59 s | Step {step}"
            )

            order = await self.client.place_order(
                asset     = signal.asset,
                amount    = amount,
                direction = direction,
                duration  = 59,
            )
            self._log(f"✅ Order {order.order_id} accepted  ({signal.asset})")

            # ── Wait for candle close + result buffer ─────────
            await asyncio.sleep(70)

            result = await self.client.check_order_result(order.order_id)
            self._concurrent = max(0, self._concurrent - 1)

            if result is None:
                self._log(f"⚠️ No result yet for {order.order_id}", "WARNING")
                return

            profit = float(getattr(result, "profit", 0.0))
            won    = profit > 0

            # Record
            record = {
                "time"      : datetime.now().strftime("%H:%M:%S"),
                "asset"     : signal.asset,
                "direction" : signal.direction,
                "amount"    : amount,
                "profit"    : profit,
                "result"    : "WIN" if won else "LOSS",
                "step"      : step,
                "order_id"  : order.order_id,
            }
            self.trade_history.append(record)
            self._trade_cb(record)

            # Update daily P/L
            # ── Record in stats ──────────────────────────────
            self.stats.record({
                "time"  : datetime.now().strftime("%H:%M:%S"),
                "asset" : signal.asset,
                "result": "WIN" if won else "LOSS",
                "profit": profit,
                "step"  : step,
            })

            if won:
                self.daily_profit += profit
                self._log(
                    f"🎉 WIN   {signal.asset} | +${profit:.2f} | Step {step}",
                    "SUCCESS",
                )
                self.martingale.state(signal.asset).on_win()

                # Notify if above threshold
                thresh = self.config.NOTIFY_WIN_THRESHOLD
                if thresh == 0 or profit >= thresh:
                    asyncio.create_task(
                        self.notifier.on_win(signal.asset, amount, profit, step)
                    )
            else:
                self.daily_loss += abs(profit)
                self._log(
                    f"💔 LOSS  {signal.asset} | -${abs(profit):.2f} | Step {step}",
                    "ERROR",
                )

                # Notify if above threshold
                thresh = self.config.NOTIFY_LOSS_THRESHOLD
                if thresh == 0 or abs(profit) >= thresh:
                    asyncio.create_task(
                        self.notifier.on_loss(signal.asset, amount, profit, step)
                    )

                # Daily limit notification
                if self.daily_loss >= self.config.DAILY_LOSS_LIMIT:
                    asyncio.create_task(
                        self.notifier.on_daily_limit(self.daily_loss, self.config.DAILY_LOSS_LIMIT)
                    )

                await self._handle_martingale(signal, amount, step)

            # Refresh balance
            try:
                bal = await self.client.get_balance()
                self._balance_cb(bal.balance)
            except Exception:
                pass

        except asyncio.CancelledError:
            self._concurrent = max(0, self._concurrent - 1)
        except Exception as exc:
            self._concurrent = max(0, self._concurrent - 1)
            self._log(f"❌ _execute_trade error: {exc}", "ERROR")

    async def _handle_martingale(
        self,
        signal: TradingSignal,
        lost_amount: float,
        step: int,
    ) -> None:
        """Decide whether to place a Martingale recovery trade."""
        mg = self.martingale.state(signal.asset)

        if not mg.can_martingale:
            self._log(
                f"🔁 Martingale max steps reached for {signal.asset}. Resetting.",
                "WARNING",
            )
            mg.reset()
            return

        next_amount = mg.get_next_amount()

        if self.daily_loss + next_amount > self.config.DAILY_LOSS_LIMIT:
            self._log(
                f"⛔ Martingale blocked: next trade ${next_amount:.2f} "
                f"would exceed daily loss limit.",
                "WARNING",
            )
            mg.reset()
            return

        # Advance state
        mg.on_loss()
        self._log(
            f"🔄 Martingale Step {mg.current_step}: "
            f"${mg.current_amount:.2f} on {signal.asset} (next candle)"
        )

        asyncio.create_task(
            self._martingale_next_candle(signal, mg.current_amount, mg.current_step)
        )

    async def _martingale_next_candle(
        self,
        signal: TradingSignal,
        amount: float,
        step: int,
    ) -> None:
        """Wait for the start of the next minute candle, then trade."""
        now             = datetime.now()
        secs_to_next    = 60 - now.second + 1   # +1 for safety
        self._log(
            f"⏰ Martingale: waiting {secs_to_next}s for next candle  "
            f"({signal.asset} ${amount:.2f})"
        )
        await asyncio.sleep(secs_to_next)
        await self._execute_trade(signal, amount, step)

    # ──────────────────────────────────────────────────────────
    # Timing helper
    # ──────────────────────────────────────────────────────────

    @staticmethod
    def _seconds_until_trade(entry_time: str) -> float | None:
        """
        Return seconds to sleep until 1 s BEFORE entry_time.
        Returns None if entry_time is already past by > 5 s.
        Returns 0 if we are close enough (within 0 s).
        """
        now = datetime.now()
        h, m, s = map(int, entry_time.split(":"))
        target  = now.replace(hour=h, minute=m, second=s, microsecond=0)

        # If target is in the past, try next day (rare edge case at midnight)
        if target < now:
            target += timedelta(days=1)
            # If still too far in the future it means the signal is stale
            if (target - now).total_seconds() > 86400 - 10:
                return None

        trade_at = target - timedelta(seconds=1)
        wait     = (trade_at - now).total_seconds()

        if wait < -5:
            return None
        return max(0.0, wait)

    # ──────────────────────────────────────────────────────────
    # Logging helper
    # ──────────────────────────────────────────────────────────

    def _log(self, msg: str, level: str = "INFO") -> None:
        self._log_cb(msg, level)
        lvl = getattr(logging, level.upper(), logging.INFO)
        # Map custom level names
        if level == "SUCCESS":
            lvl = logging.INFO
        logger.log(lvl, msg)
