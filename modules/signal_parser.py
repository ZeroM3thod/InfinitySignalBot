"""
modules/signal_parser.py – Parses Telegram messages into TradingSignal objects.

Expected signal format:
==========SIGNALE==========
📊 AUDCAD-OTCp
⏱ 23:08:00
⏳ M1
🟢 CALL
🎯 1.01742
📳 MESSAGE: @INFINITY_MT4_RS
"""
import re
from dataclasses import dataclass, field
from typing import Optional


# ──────────────────────────────────────────────────────────────
# Data class
# ──────────────────────────────────────────────────────────────
@dataclass
class TradingSignal:
    asset: str
    entry_time: str       # "HH:MM:SS"
    expiry: str           # "M1"
    direction: str        # "CALL" | "PUT"
    price: Optional[float] = None
    raw_asset: str = ""
    raw_message: str = ""


# ──────────────────────────────────────────────────────────────
# Public function
# ──────────────────────────────────────────────────────────────
def parse_signal(message: str) -> Optional[TradingSignal]:
    """
    Return a TradingSignal if the message is a valid entry signal,
    or None if it should be ignored.
    """
    if not message:
        return None

    # Ignore result messages (they contain outcome emojis)
    if "✅" in message or "❌" in message:
        return None

    try:
        # ── Asset ─────────────────────────────────────────────
        asset_match = re.search(
            r"📊\s*([A-Z]{3,6}[-_]?OTC[pP]?)",
            message,
            re.IGNORECASE,
        )
        if not asset_match:
            return None
        raw_asset = asset_match.group(1).strip()

        # ── Entry time ────────────────────────────────────────
        time_match = re.search(r"⏱\s*(\d{1,2}:\d{2}:\d{2})", message)
        if not time_match:
            return None
        # Normalise to HH:MM:SS
        parts = time_match.group(1).split(":")
        entry_time = ":".join(p.zfill(2) for p in parts)

        # ── Expiry ────────────────────────────────────────────
        expiry_match = re.search(r"⏳\s*(M\d+)", message, re.IGNORECASE)
        if not expiry_match:
            return None
        expiry = expiry_match.group(1).upper()

        # ── Direction ─────────────────────────────────────────
        dir_match = re.search(r"(🟢|🔴)\s*(CALL|PUT)", message, re.IGNORECASE)
        if not dir_match:
            return None
        direction = dir_match.group(2).upper()

        # ── Optional price ────────────────────────────────────
        price_match = re.search(r"🎯\s*([\d.]+)", message)
        price = float(price_match.group(1)) if price_match else None

        # ── Clean asset name ──────────────────────────────────
        clean = _clean_asset(raw_asset)

        return TradingSignal(
            asset=clean,
            entry_time=entry_time,
            expiry=expiry,
            direction=direction,
            price=price,
            raw_asset=raw_asset,
            raw_message=message.strip(),
        )

    except Exception:
        return None


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────
def _clean_asset(raw: str) -> str:
    """
    AUDCAD-OTCp  →  AUDCAD_otc
    EURUSD-OTC   →  EURUSD_otc
    EURUSD_OTC   →  EURUSD_otc
    """
    cleaned = re.sub(r"[-_]OTC[pP]?$", "_otc", raw, flags=re.IGNORECASE)
    # If it still has uppercase _OTC
    cleaned = re.sub(r"_OTC$", "_otc", cleaned)
    # If no _otc suffix at all, add it
    if "_otc" not in cleaned.lower():
        cleaned += "_otc"
    return cleaned
