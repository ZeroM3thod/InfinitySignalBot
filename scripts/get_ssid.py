"""
scripts/get_ssid.py – Validates the SSID in your .env file by attempting
a quick balance check on Pocket Option DEMO.

Usage:
    python scripts/get_ssid.py

How to get your SSID (Chrome/Edge):
  1. Log in to https://pocketoption.com
  2. Press F12 → Application tab → Cookies → https://pocketoption.com
  3. Find the cookie named  'ssid'
  4. Copy the full value (a long string starting with  42...)
  5. Paste it into your .env file as:   SSID="paste_here"

Alternative (DevTools → Network):
  1. Open DevTools → Network → filter by WS (WebSockets)
  2. Refresh the page and click on the WebSocket connection
  3. In the Messages tab find the message that contains "ssid"
  4. Copy the value after "ssid":"
"""
import asyncio
import os
import sys

# ── Make sure we can import from project root ──────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))


def load_ssid() -> str:
    ssid = os.getenv("SSID", "").strip().strip('"')
    if not ssid:
        print("❌  SSID not found in .env file.")
        print("    Copy .env.example → .env and fill in your SSID.")
        sys.exit(1)
    return ssid


async def validate(ssid: str) -> None:
    try:
        from pocketoptionapi_async import AsyncPocketOptionClient
    except ImportError:
        print("❌  pocketoptionapi_async is not installed.")
        print("    Run:  pip install git+https://github.com/ChipaDevTeam/PocketOptionAPI.git")
        sys.exit(1)

    print(f"🔌  Connecting to Pocket Option DEMO with SSID …")
    print(f"    SSID (first 20 chars): {ssid[:20]}…")

    client = AsyncPocketOptionClient(ssid=ssid, is_demo=True, enable_logging=False)
    try:
        await client.connect()
        balance = await client.get_balance()
        print(f"\n✅  SSID is VALID!")
        print(f"    Demo Balance: ${balance.balance:.2f}")
        print(f"\n    Your .env is correctly configured.")
        await client.disconnect()
    except Exception as exc:
        print(f"\n❌  Connection failed: {exc}")
        print("\n    Possible causes:")
        print("    • SSID is expired  (log in again and copy fresh SSID)")
        print("    • Network issue")
        print("    • API library version mismatch")
        sys.exit(1)


if __name__ == "__main__":
    ssid = load_ssid()
    asyncio.run(validate(ssid))
