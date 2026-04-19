"""
modules/martingale.py – Per-asset Martingale state tracking.

Default: 1-step Martingale (on loss, next trade = base × multiplier).
Max steps is configurable.  After a win or reaching max_steps the state resets.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ──────────────────────────────────────────────────────────────
# Per-asset state
# ──────────────────────────────────────────────────────────────

@dataclass
class AssetMartingaleState:
    asset: str
    base_amount: float
    multiplier: float
    max_steps: int

    current_step: int   = field(default=0, init=False)
    current_amount: float = field(default=0.0, init=False)

    def __post_init__(self):
        self.current_amount = self.base_amount

    # ── External interface ────────────────────────────────────

    @property
    def next_step(self) -> int:
        return self.current_step + 1

    @property
    def can_martingale(self) -> bool:
        return self.current_step < self.max_steps

    def get_next_amount(self) -> float:
        """Amount for the next martingale step (without advancing state)."""
        return self.base_amount * (self.multiplier ** (self.current_step + 1))

    def on_win(self):
        """Reset after a win."""
        self.current_step = 0
        self.current_amount = self.base_amount

    def on_loss(self) -> Optional[float]:
        """
        Advance one martingale step.
        Returns the new trade amount, or None if max_steps already reached.
        """
        if not self.can_martingale:
            return None
        self.current_step += 1
        self.current_amount = self.base_amount * (self.multiplier ** self.current_step)
        return self.current_amount

    def reset(self):
        self.current_step = 0
        self.current_amount = self.base_amount


# ──────────────────────────────────────────────────────────────
# Manager that tracks all assets
# ──────────────────────────────────────────────────────────────

class MartingaleManager:
    def __init__(self, base_amount: float, multiplier: float, max_steps: int):
        self.base_amount = base_amount
        self.multiplier  = multiplier
        self.max_steps   = max_steps
        self._states: dict[str, AssetMartingaleState] = {}

    # ── Settings update ───────────────────────────────────────

    def update_settings(self, base_amount: float, multiplier: float, max_steps: int):
        self.base_amount = base_amount
        self.multiplier  = multiplier
        self.max_steps   = max_steps
        # Reset all active states with new settings
        for state in self._states.values():
            state.base_amount = base_amount
            state.multiplier  = multiplier
            state.max_steps   = max_steps
            state.reset()

    # ── Per-asset access ──────────────────────────────────────

    def state(self, asset: str) -> AssetMartingaleState:
        if asset not in self._states:
            self._states[asset] = AssetMartingaleState(
                asset=asset,
                base_amount=self.base_amount,
                multiplier=self.multiplier,
                max_steps=self.max_steps,
            )
        return self._states[asset]

    def reset_all(self):
        for s in self._states.values():
            s.reset()

    # ── Summary ───────────────────────────────────────────────

    def summary(self) -> dict:
        return {
            asset: {
                "step": s.current_step,
                "amount": s.current_amount,
                "can_martingale": s.can_martingale,
            }
            for asset, s in self._states.items()
        }
