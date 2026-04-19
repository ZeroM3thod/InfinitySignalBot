"""
modules/i18n.py – English / Bangla (বাংলা) UI string translations.

Usage:
    from modules.i18n import T, set_language
    set_language("bn")          # switch to Bangla
    print(T("start_bot"))       # → "বট শুরু করুন"
"""
from __future__ import annotations

_LANGS: dict[str, dict[str, str]] = {
    # ────────────────────────────────────────────────────────
    "en": {
        # Sidebar / controls
        "start_bot"          : "▶  Start Bot",
        "stop_bot"           : "⏹  Stop Bot",
        "export_csv"         : "💾  Export CSV",
        "reset_daily"        : "🔄  Reset Daily",
        "balance"            : "Balance",
        "active"             : "Active",
        "win_rate"           : "Win Rate",
        "daily_pnl"          : "P/L",
        "mg_step"            : "Step",
        "mg_next"            : "Next",
        "control_panel"      : "CONTROL PANEL",
        "martingale"         : "MARTINGALE",
        # Tab names
        "tab_signals"        : "📡 Signals",
        "tab_trades"         : "📊 Trades",
        "tab_stats"          : "📈 Stats",
        "tab_backtest"       : "🧪 Backtest",
        "tab_settings"       : "⚙️ Settings",
        "tab_logs"           : "📋 Logs",
        # Settings sections
        "sec_pocket"         : "🔌 Pocket Option",
        "sec_telegram"       : "📡 Telegram",
        "sec_trading"        : "💰 Trading",
        "sec_filter"         : "🔍 Candle Filter",
        "sec_notifier"       : "🔔 Telegram Notifications",
        "save_settings"      : "💾  Save & Apply Settings",
        "save_env"           : "💾  Write to .env file",
        # Settings fields
        "ssid"               : "SSID",
        "demo_mode"          : "Demo Mode",
        "api_id"             : "API ID",
        "api_hash"           : "API Hash",
        "phone"              : "Phone",
        "channel_id"         : "Channel ID",
        "base_amount"        : "Base Amount ($)",
        "mg_mult"            : "Martingale Multiplier",
        "max_steps"          : "Max Martingale Steps",
        "daily_limit"        : "Daily Loss Limit ($)",
        "max_concurrent"     : "Max Concurrent Trades",
        "filter_none"        : "None",
        "filter_reversal"    : "Reversal",
        "filter_flow"        : "Flow",
        "notify_token"       : "Bot Token",
        "notify_chat"        : "Chat ID",
        "notify_win_thresh"  : "Win Notify Threshold ($)",
        "notify_loss_thresh" : "Loss Notify Threshold ($)",
        # Stats
        "net_pnl"            : "Net P/L",
        "profit_factor"      : "Profit Factor",
        "trades"             : "Trades",
        "streak"             : "Streak",
        "best_asset"         : "Best Asset",
        "worst_asset"        : "Worst Asset",
        "refresh"            : "🔄 Refresh",
        # Backtest
        "bt_title"           : "🧪 CSV Backtester",
        "bt_subtitle"        : "Load a historical CSV and simulate Martingale + filter logic.",
        "bt_browse"          : "📂 Browse",
        "bt_run"             : "▶  Run Backtest",
        "bt_payout"          : "Win Payout (ratio)",
        "bt_hint"            : "CSV columns: date, time, asset, direction, result, candle_color",
        # Log tab
        "clear_logs"         : "🗑 Clear",
        "save_logs"          : "💾 Save",
        # Manual trade
        "manual_trade"       : "🖐 Manual Trade",
        "mt_asset"           : "Asset",
        "mt_amount"          : "Amount ($)",
        "mt_call"            : "CALL ↑",
        "mt_put"             : "PUT ↓",
        # Status
        "demo"               : "DEMO",
        "real"               : "REAL",
        "connected"          : "connected",
        "disconnected"       : "disconnected",
        "connecting"         : "connecting",
        # Messages
        "no_trades"          : "No trades to export yet.",
        "settings_applied"   : "⚙️ Settings applied.",
        "env_saved"          : "💾 .env file updated.",
    },

    # ────────────────────────────────────────────────────────
    "bn": {
        # Sidebar / controls
        "start_bot"          : "▶  বট শুরু করুন",
        "stop_bot"           : "⏹  বট বন্ধ করুন",
        "export_csv"         : "💾  CSV রপ্তানি",
        "reset_daily"        : "🔄  দৈনিক রিসেট",
        "balance"            : "ব্যালেন্স",
        "active"             : "সক্রিয়",
        "win_rate"           : "জয়ের হার",
        "daily_pnl"          : "লাভ/ক্ষতি",
        "mg_step"            : "ধাপ",
        "mg_next"            : "পরবর্তী",
        "control_panel"      : "নিয়ন্ত্রণ প্যানেল",
        "martingale"         : "মার্টিনগেল",
        # Tab names
        "tab_signals"        : "📡 সংকেত",
        "tab_trades"         : "📊 ট্রেড",
        "tab_stats"          : "📈 পরিসংখ্যান",
        "tab_backtest"       : "🧪 ব্যাকটেস্ট",
        "tab_settings"       : "⚙️ সেটিংস",
        "tab_logs"           : "📋 লগ",
        # Settings sections
        "sec_pocket"         : "🔌 পকেট অপশন",
        "sec_telegram"       : "📡 টেলিগ্রাম",
        "sec_trading"        : "💰 ট্রেডিং",
        "sec_filter"         : "🔍 ক্যান্ডেল ফিল্টার",
        "sec_notifier"       : "🔔 টেলিগ্রাম বিজ্ঞপ্তি",
        "save_settings"      : "💾  সেটিংস সংরক্ষণ ও প্রয়োগ",
        "save_env"           : "💾  .env ফাইলে লিখুন",
        # Settings fields
        "ssid"               : "SSID",
        "demo_mode"          : "ডেমো মোড",
        "api_id"             : "API ID",
        "api_hash"           : "API হ্যাশ",
        "phone"              : "ফোন নম্বর",
        "channel_id"         : "চ্যানেল ID",
        "base_amount"        : "বেস পরিমাণ ($)",
        "mg_mult"            : "মার্টিনগেল গুণক",
        "max_steps"          : "সর্বোচ্চ মার্টিনগেল ধাপ",
        "daily_limit"        : "দৈনিক ক্ষতির সীমা ($)",
        "max_concurrent"     : "সর্বোচ্চ একযোগে ট্রেড",
        "filter_none"        : "নেই",
        "filter_reversal"    : "রিভার্সাল",
        "filter_flow"        : "ফ্লো",
        "notify_token"       : "বট টোকেন",
        "notify_chat"        : "চ্যাট ID",
        "notify_win_thresh"  : "জয় বিজ্ঞপ্তি সীমা ($)",
        "notify_loss_thresh" : "ক্ষতি বিজ্ঞপ্তি সীমা ($)",
        # Stats
        "net_pnl"            : "নিট লাভ/ক্ষতি",
        "profit_factor"      : "প্রফিট ফ্যাক্টর",
        "trades"             : "ট্রেড",
        "streak"             : "ধারা",
        "best_asset"         : "সেরা অ্যাসেট",
        "worst_asset"        : "দুর্বল অ্যাসেট",
        "refresh"            : "🔄 রিফ্রেশ",
        # Backtest
        "bt_title"           : "🧪 CSV ব্যাকটেস্টার",
        "bt_subtitle"        : "পুরনো CSV লোড করে মার্টিনগেল + ফিল্টার সিমুলেট করুন।",
        "bt_browse"          : "📂 ব্রাউজ",
        "bt_run"             : "▶  ব্যাকটেস্ট চালান",
        "bt_payout"          : "জয়ের পেআউট (অনুপাত)",
        "bt_hint"            : "CSV কলাম: date, time, asset, direction, result, candle_color",
        # Log tab
        "clear_logs"         : "🗑 মুছুন",
        "save_logs"          : "💾 সংরক্ষণ",
        # Manual trade
        "manual_trade"       : "🖐 ম্যানুয়াল ট্রেড",
        "mt_asset"           : "অ্যাসেট",
        "mt_amount"          : "পরিমাণ ($)",
        "mt_call"            : "CALL ↑",
        "mt_put"             : "PUT ↓",
        # Status
        "demo"               : "ডেমো",
        "real"               : "রিয়েল",
        "connected"          : "সংযুক্ত",
        "disconnected"       : "সংযোগ বিচ্ছিন্ন",
        "connecting"         : "সংযোগ হচ্ছে",
        # Messages
        "no_trades"          : "এখনও কোনো ট্রেড নেই।",
        "settings_applied"   : "⚙️ সেটিংস প্রয়োগ হয়েছে।",
        "env_saved"          : "💾 .env ফাইল আপডেট হয়েছে।",
    },
}

_current_lang: str = "en"


def set_language(lang: str) -> None:
    global _current_lang
    if lang in _LANGS:
        _current_lang = lang


def get_language() -> str:
    return _current_lang


def T(key: str, lang: str | None = None) -> str:
    """Translate a key to the current (or specified) language."""
    l = lang or _current_lang
    return _LANGS.get(l, _LANGS["en"]).get(key, _LANGS["en"].get(key, key))


def available_languages() -> list[tuple[str, str]]:
    """Returns [(code, label), ...]."""
    return [("en", "English"), ("bn", "বাংলা")]
