"""
modules/stats.py – Real-time trade statistics tracker.

Tracks:
  • Win rate (overall + per asset)
  • Net P/L, gross profit, gross loss
  • Profit factor  (gross_profit / gross_loss)
  • Current and max win/loss streaks
  • Best and worst performing assets
  • Martingale step distribution
  • Hourly performance breakdown
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


# ─────────────────────────────────────────────────────────────
# Per-asset stats bucket
# ─────────────────────────────────────────────────────────────

@dataclass
class AssetStats:
    asset: str
    wins:         int   = 0
    losses:       int   = 0
    gross_profit: float = 0.0
    gross_loss:   float = 0.0

    # ── Derived ───────────────────────────────────────────────

    @property
    def total(self) -> int:
        return self.wins + self.losses

    @property
    def win_rate(self) -> float:
        return (self.wins / self.total * 100) if self.total else 0.0

    @property
    def net(self) -> float:
        return self.gross_profit - self.gross_loss

    @property
    def profit_factor(self) -> float:
        return (self.gross_profit / self.gross_loss) if self.gross_loss else float("inf")

    def as_dict(self) -> dict:
        return {
            "asset"  : self.asset,
            "total"  : self.total,
            "wins"   : self.wins,
            "losses" : self.losses,
            "win_rate"     : self.win_rate,
            "net"          : self.net,
            "profit_factor": self.profit_factor,
        }


# ─────────────────────────────────────────────────────────────
# Main tracker
# ─────────────────────────────────────────────────────────────

class StatsTracker:
    def __init__(self):
        self.session_start      = datetime.now()
        self.trades:            List[dict]              = []
        self.asset_stats:       Dict[str, AssetStats]   = {}
        self.hourly_wins:       Dict[int, int]          = defaultdict(int)
        self.hourly_losses:     Dict[int, int]          = defaultdict(int)
        self.step_distribution: Dict[int, int]          = defaultdict(int)   # martingale step → count

        self._streak:       int = 0   # +N = win streak, -N = loss streak
        self._max_win_streak:  int = 0
        self._max_loss_streak: int = 0

    # ─────────────────────────────────────────────────────────
    # Public: record a resolved trade
    # ─────────────────────────────────────────────────────────

    def record(self, trade: dict) -> None:
        """
        trade dict must have at least:
          result : 'WIN' | 'LOSS'
          profit : float
          asset  : str
          step   : int   (martingale step)
          time   : str   (HH:MM:SS)
        """
        self.trades.append(trade)

        asset  = trade.get("asset", "UNKNOWN")
        result = trade.get("result", "")
        profit = float(trade.get("profit", 0.0))
        step   = int(trade.get("step", 0))
        hour   = int(trade.get("time", "00:00:00").split(":")[0])

        # ── Asset bucket ──────────────────────────────────────
        if asset not in self.asset_stats:
            self.asset_stats[asset] = AssetStats(asset=asset)
        bucket = self.asset_stats[asset]

        if result == "WIN":
            bucket.wins         += 1
            bucket.gross_profit += profit
            self.hourly_wins[hour] += 1
            self._update_streak(True)
        else:
            bucket.losses    += 1
            bucket.gross_loss += abs(profit)
            self.hourly_losses[hour] += 1
            self._update_streak(False)

        # ── Martingale step distribution ──────────────────────
        self.step_distribution[step] += 1

    # ─────────────────────────────────────────────────────────
    # Summary accessors
    # ─────────────────────────────────────────────────────────

    @property
    def total_trades(self) -> int:
        return len(self.trades)

    @property
    def total_wins(self) -> int:
        return sum(b.wins for b in self.asset_stats.values())

    @property
    def total_losses(self) -> int:
        return sum(b.losses for b in self.asset_stats.values())

    @property
    def win_rate(self) -> float:
        return (self.total_wins / self.total_trades * 100) if self.total_trades else 0.0

    @property
    def gross_profit(self) -> float:
        return sum(b.gross_profit for b in self.asset_stats.values())

    @property
    def gross_loss(self) -> float:
        return sum(b.gross_loss for b in self.asset_stats.values())

    @property
    def net_pnl(self) -> float:
        return self.gross_profit - self.gross_loss

    @property
    def profit_factor(self) -> float:
        return (self.gross_profit / self.gross_loss) if self.gross_loss else float("inf")

    @property
    def current_streak(self) -> tuple[str, int]:
        """Returns ('WIN', N) or ('LOSS', N) or ('', 0)."""
        if self._streak > 0:
            return "WIN",  self._streak
        if self._streak < 0:
            return "LOSS", abs(self._streak)
        return "", 0

    @property
    def max_win_streak(self) -> int:
        return self._max_win_streak

    @property
    def max_loss_streak(self) -> int:
        return self._max_loss_streak

    def best_asset(self) -> Optional[AssetStats]:
        if not self.asset_stats:
            return None
        return max(self.asset_stats.values(), key=lambda b: b.net)

    def worst_asset(self) -> Optional[AssetStats]:
        if not self.asset_stats:
            return None
        return min(self.asset_stats.values(), key=lambda b: b.net)

    def asset_table(self) -> List[dict]:
        """Return a list of per-asset dicts, sorted by net P/L descending."""
        return sorted(
            [b.as_dict() for b in self.asset_stats.values()],
            key=lambda d: d["net"],
            reverse=True,
        )

    def summary(self) -> dict:
        streak_type, streak_val = self.current_streak
        return {
            "session_start"  : self.session_start.strftime("%H:%M:%S"),
            "total"          : self.total_trades,
            "wins"           : self.total_wins,
            "losses"         : self.total_losses,
            "win_rate"       : self.win_rate,
            "gross_profit"   : self.gross_profit,
            "gross_loss"     : self.gross_loss,
            "net_pnl"        : self.net_pnl,
            "profit_factor"  : self.profit_factor,
            "streak_type"    : streak_type,
            "streak_val"     : streak_val,
            "max_win_streak" : self._max_win_streak,
            "max_loss_streak": self._max_loss_streak,
            "best_asset"     : (self.best_asset().asset if self.best_asset() else "—"),
            "worst_asset"    : (self.worst_asset().asset if self.worst_asset() else "—"),
        }

    def reset(self) -> None:
        self.__init__()

    # ─────────────────────────────────────────────────────────
    # Internal
    # ─────────────────────────────────────────────────────────

    def _update_streak(self, won: bool) -> None:
        if won:
            self._streak = max(0, self._streak) + 1
            self._max_win_streak = max(self._max_win_streak, self._streak)
        else:
            self._streak = min(0, self._streak) - 1
            self._max_loss_streak = max(self._max_loss_streak, abs(self._streak))
