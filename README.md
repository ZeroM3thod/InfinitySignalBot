# 🤖 InfinitySignalBot

**Pocket Option Auto Trader** — Telegram signal reader with 1-step Martingale,
smart candle filters, and a modern GUI dashboard.

---

## ⚡ Quick Start

### 1. Install dependencies

```bash
# Clone or download the project, then:
pip install -r requirements.txt
```

> The PocketOptionAPI is installed directly from GitHub — make sure `git` is in your PATH.

---

### 2. Configure `.env`

Copy the example file and fill in your values:

```bash
cp .env.example .env
```

| Variable | What it is |
|---|---|
| `SSID` | Your Pocket Option session cookie (see below) |
| `IS_DEMO` | `true` for demo account, `false` for real |
| `TELEGRAM_API_ID` | From [my.telegram.org](https://my.telegram.org) |
| `TELEGRAM_API_HASH` | From [my.telegram.org](https://my.telegram.org) |
| `TELEGRAM_PHONE` | Your Telegram phone e.g. `+8801700000000` |
| `TELEGRAM_CHANNEL_ID` | The numeric channel ID e.g. `-1001234567890` |
| `BASE_AMOUNT` | Base trade amount in $ |
| `MARTINGALE_MULTIPLIER` | Default `2.0` |
| `MAX_MARTINGALE_STEPS` | Default `1` |
| `DAILY_LOSS_LIMIT` | Auto-stop threshold in $ |
| `FILTER_MODE` | `none` / `reversal` / `flow` |

#### How to get your SSID

1. Open Pocket Option in Chrome/Edge
2. Log in, then press **F12** → **Application** → **Cookies** → `pocketoption.com`
3. Find the cookie named `ssid` and copy its value
4. Paste into `.env` as `SSID="..."`

---

### 3. Run

```bash
python main.py
```

The GUI window will open.  Click **▶ Start Bot** to connect and begin trading.

---

## 📁 Project Structure

```
InfinitySignalBot/
├── main.py                   ← Entry point + BotController
├── config.py                 ← .env loader
├── requirements.txt
├── .env.example
│
├── modules/
│   ├── signal_parser.py      ← Telegram message → TradingSignal
│   ├── candle_filter.py      ← Reversal / Flow filter logic
│   ├── martingale.py         ← Per-asset Martingale state
│   ├── trading_engine.py     ← Schedule + execute trades
│   ├── telegram_listener.py  ← Telethon listener
│   └── logger_util.py        ← File + console logging
│
├── gui/
│   └── dashboard.py          ← CustomTkinter GUI
│
└── bot_logs/                 ← Daily log files (auto-created)
```

---

## 🔍 Candle Filters

| Mode | CALL condition | PUT condition |
|---|---|---|
| **Reversal** | Previous candle = RED | Previous candle = GREEN |
| **Flow** | Previous candle = GREEN | Previous candle = RED |
| **None** | Always trade | Always trade |

Switch modes in **Settings → Candle Filter** (takes effect immediately).

---

## 🔄 Martingale

- On a **loss**: the bot waits for the next candle and places the same asset/direction trade at `base × multiplier`.
- On a **win** or after reaching `MAX_MARTINGALE_STEPS`: resets to base amount.
- Respects `DAILY_LOSS_LIMIT` — will not martingale if the next trade would breach the limit.

---

## 📡 Signal Format

The bot only processes messages in this exact format:

```
==========SIGNALE==========
📊 AUDCAD-OTCp
⏱ 23:08:00
⏳ M1
🟢 CALL
🎯 1.01742
📳 MESSAGE: @INFINITY_MT4_RS
```

Messages containing ✅ or ❌ (result messages) are automatically ignored.

---

## ⚠️ Risk Warning

This software is for educational purposes.  Binary options trading carries
significant financial risk.  Always test on a **Demo account** first.
Never risk money you cannot afford to lose.

---

## 📋 Requirements

- Python 3.11+
- Windows / macOS / Linux
- Internet connection
- Active Pocket Option account (demo or real)
- Telegram account with access to the signal channel
