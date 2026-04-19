"""
modules/candle_filter.py – Checks the previous 1-minute candle colour and
applies the selected filter strategy (Reversal or Flow).

Candle logic:
  GREEN  →  close > open
  RED    →  close < open
  DOJI   →  close == open  (treated as no filter trigger)

Filter rules
  Reversal:  CALL needs RED prev candle  |  PUT needs GREEN prev candle
  Flow:      CALL needs GREEN prev candle | PUT needs RED prev candle
  none:      always trade
"""
from __future__ import annotations

import asyncio
import logging
from typing import Optional

logger = logging.getLogger("InfinitySignalBot")

# ──────────────────────────────────────────────────────────────
# Candle colour helper
# ──────────────────────────────────────────────────────────────

async def get_previous_candle_color(
    client,
    asset: str,
    retries: int = 2,
) -> Optional[str]:
    """
    Fetch the last two 1-minute candles and return the colour of the
    most recently *completed* candle: 'GREEN', 'RED', 'DOJI', or None.

    index[-1] = current (still forming) candle
    index[-2] = last completed candle
    """
    for attempt in range(retries + 1):
        try:
            candles = await client.get_candles(asset, timeframe=60, count=2)

            if not candles or len(candles) < 2:
                logger.warning("get_candles returned fewer than 2 candles for %s", asset)
                return None

            # Support both dict-style and object-style candle data
            prev = candles[-2]
            open_p  = _get_field(prev, "open")
            close_p = _get_field(prev, "close")

            if open_p is None or close_p is None:
                return None

            if close_p > open_p:
                return "GREEN"
            elif close_p < open_p:
                return "RED"
            else:
                return "DOJI"

        except Exception as exc:
            logger.warning("Candle fetch attempt %d failed for %s: %s", attempt + 1, asset, exc)
            if attempt < retries:
                await asyncio.sleep(0.5)

    return None


def apply_filter(
    direction: str,
    candle_color: Optional[str],
    filter_mode: str,
) -> bool:
    """
    Return True if the trade may proceed, False if filtered out.

    Args:
        direction:    'CALL' or 'PUT'
        candle_color: 'GREEN', 'RED', 'DOJI', or None
        filter_mode:  'reversal', 'flow', or 'none'
    """
    if filter_mode == "none":
        return True

    # If we couldn't determine the candle, allow the trade (fail-open)
    if candle_color is None or candle_color == "DOJI":
        logger.info("Filter: candle colour undetermined → allowing trade")
        return True

    if filter_mode == "reversal":
        if direction == "CALL" and candle_color == "RED":
            return True
        if direction == "PUT" and candle_color == "GREEN":
            return True
        return False

    if filter_mode == "flow":
        if direction == "CALL" and candle_color == "GREEN":
            return True
        if direction == "PUT" and candle_color == "RED":
            return True
        return False

    # Unknown mode → allow
    return True


# ──────────────────────────────────────────────────────────────
# Internal helper
# ──────────────────────────────────────────────────────────────

def _get_field(obj, key: str):
    """Get a field from either a dict or an object attribute."""
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)
