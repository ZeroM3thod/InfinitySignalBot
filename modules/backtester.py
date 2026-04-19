"""
modules/backtester.py – Offline Martingale + Filter backtester.

Reads a CSV file of historical signal results and simulates exactly the same
logic the live bot uses (filter, martingale, daily limit), then returns a
detailed summary.

Expected CSV format (header required):
  date, time, asset, direction, result, candle_color

  date        – YYYY-MM-DD or DD/MM/YYYY
  time        – HH:MM:SS  (entry time)
  asset       – e.g.  EURUSD_otc
  direction   – CALL | PUT
  result      – WIN | LOSS
  candle_color– GREEN | RED | DOJI  (optional; used for filter simulation)

Any extra columns are ignored.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from typing import List, Optional

from modules.candle_filter import apply_filter
from modules.martingale import MartingaleManager
from modules.stats import StatsTracker


# ─────────────────────────────────────────────────────────────
# Data class for one CSV row
# ─────────────────────────────────────────────────────────────

@dataclass
class HistoricalSignal:
    date:         str
    time:         str
    asset:        str
    direction:    str   # CALL | PUT
    result:       str   # WIN | LOSS
    candle_color: str = ""  # GREEN | RED | DOJI | ""


# ─────────────────────────────────────────────────────────────
# Backtest configuration
# ─────────────────────────────────────────────────────────────

@dataclass
class BacktestConfig:
    base_amount:   float = 1.0
    multiplier:    float = 2.0
    max_steps:     int   = 1
    daily_limit:   float = 50.0
    filter_mode:   str   = "none"   # none | reversal | flow
    win_payout:    float = 0.8      # % payout on win (default Pocket Option M1)


# ─────────────────────────────────────────────────────────────
# Backtest engine
# ─────────────────────────────────────────────────────────────

class Backtester:

    def __init__(self, config: BacktestConfig | None = None):
        self.config = config or BacktestConfig()

    # ─────────────────────────────────────────────────────────
    # Load CSV
    # ─────────────────────────────────────────────────────────

    @staticmethod
    def load_csv(path: str) -> List[HistoricalSignal]:
        if not os.path.exists(path):
            raise FileNotFoundError(f"CSV not found: {path}")

        signals: List[HistoricalSignal] = []
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            # Normalise header keys (lowercase + strip)
            for row in reader:
                norm = {k.strip().lower(): v.strip() for k, v in row.items()}
                signals.append(HistoricalSignal(
                    date         = norm.get("date", ""),
                    time         = norm.get("time", ""),
                    asset        = norm.get("asset", "").strip(),
                    direction    = norm.get("direction", "").upper(),
                    result       = norm.get("result", "").upper(),
                    candle_color = norm.get("candle_color", "").upper(),
                ))
        return signals

    # ─────────────────────────────────────────────────────────
    # Run backtest
    # ─────────────────────────────────────────────────────────

    def run(self, signals: List[HistoricalSignal]) -> dict:
        """
        Simulate trading every signal in `signals` and return a summary dict.
        """
        cfg = self.config
        mg  = MartingaleManager(
            base_amount = cfg.base_amount,
            multiplier  = cfg.multiplier,
            max_steps   = cfg.max_steps,
        )
        stats = StatsTracker()

        daily_loss:   float = 0.0
        total_invested: float = 0.0
        skipped_filter:   int = 0
        skipped_limit:    int = 0
        trade_log:  List[dict] = []

        # Track pending martingale: asset → (next_amount, next_step)
        pending_mg: dict[str, tuple[float, int]] = {}

        for sig in signals:
            if not sig.asset or sig.direction not in ("CALL", "PUT"):
                continue

            # Check if this is a pending martingale trade
            if sig.asset in pending_mg:
                amount, step = pending_mg.pop(sig.asset)
            else:
                mg_state = mg.state(sig.asset)
                amount   = mg_state.current_amount
                step     = mg_state.current_step

            # Guard: daily loss limit
            if daily_loss >= cfg.daily_limit:
                skipped_limit += 1
                continue

            # Guard: candle filter
            if cfg.filter_mode != "none" and sig.candle_color:
                ok = apply_filter(sig.direction, sig.candle_color, cfg.filter_mode)
                if not ok:
                    skipped_filter += 1
                    mg.state(sig.asset).reset()
                    continue

            # Simulate trade outcome
            total_invested += amount
            won = (sig.result == "WIN")

            if won:
                profit = amount * cfg.win_payout
                mg.state(sig.asset).on_win()
            else:
                profit = -amount
                daily_loss += amount

            trade_log.append({
                "date"      : sig.date,
                "time"      : sig.time,
                "asset"     : sig.asset,
                "direction" : sig.direction,
                "amount"    : amount,
                "step"      : step,
                "result"    : "WIN" if won else "LOSS",
                "profit"    : profit,
                "candle"    : sig.candle_color,
            })
            stats.record({
                "time"  : sig.time,
                "asset" : sig.asset,
                "result": "WIN" if won else "LOSS",
                "profit": profit,
                "step"  : step,
            })

            # Martingale: schedule next trade on same asset
            if not won:
                mg_state = mg.state(sig.asset)
                if mg_state.can_martingale:
                    next_amount = mg_state.get_next_amount()
                    if daily_loss + next_amount <= cfg.daily_limit:
                        mg_state.on_loss()
                        pending_mg[sig.asset] = (mg_state.current_amount, mg_state.current_step)
                    else:
                        mg_state.reset()
                else:
                    mg_state.reset()

        summary = stats.summary()
        summary.update({
            "total_invested"  : total_invested,
            "skipped_filter"  : skipped_filter,
            "skipped_limit"   : skipped_limit,
            "payout_pct"      : cfg.win_payout * 100,
            "config"          : {
                "base_amount"  : cfg.base_amount,
                "multiplier"   : cfg.multiplier,
                "max_steps"    : cfg.max_steps,
                "daily_limit"  : cfg.daily_limit,
                "filter_mode"  : cfg.filter_mode,
            },
            "trade_log"       : trade_log,
            "asset_table"     : stats.asset_table(),
        })
        return summary

    # ─────────────────────────────────────────────────────────
    # Convenience: load + run in one call
    # ─────────────────────────────────────────────────────────

    def run_csv(self, path: str) -> dict:
        signals = self.load_csv(path)
        return self.run(signals)
