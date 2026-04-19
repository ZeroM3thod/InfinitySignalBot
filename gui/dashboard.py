"""
gui/dashboard.py – Complete CustomTkinter GUI for InfinitySignalBot.

Features:
  • 6 tabs: Signals, Trades, Stats, Backtest, Settings, Logs
  • Manual trade panel in sidebar
  • Language toggle EN / বাংলা (live text swap)
  • Notifier settings + test button in Settings tab
  • Save-to-.env button
  • Live stats via queue (auto-refresh every 5 s)
  • All controls wired to BotController
"""
from __future__ import annotations

import csv
import os
import queue
from datetime import datetime

import customtkinter as ctk
from tkinter import ttk, messagebox, filedialog

from modules.i18n import T, set_language
from modules.backtester import Backtester, BacktestConfig

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

_GREEN  = "#22c55e"
_RED    = "#ef4444"
_YELLOW = "#eab308"
_BLUE   = "#3b82f6"
_DARK   = "#1e1e2e"
_CARD   = "#2a2a3e"
_TEXT   = "#e2e8f0"
_MUTED  = "#94a3b8"

_LOG_COLORS = {"INFO": _TEXT, "SUCCESS": _GREEN, "WARNING": _YELLOW, "ERROR": _RED}


# ─────────────────────────────────────────────────────────────
class Dashboard(ctk.CTk):
# ─────────────────────────────────────────────────────────────

    def __init__(self, bot_controller):
        super().__init__()
        self.controller   = bot_controller
        self._queue: queue.Queue = queue.Queue()
        self._bot_running = False
        self._ssid_visible = False

        self.title("🤖  InfinitySignalBot  –  Pocket Option Auto Trader")
        self.geometry("1310x850")
        self.minsize(1100, 720)
        self.configure(fg_color=_DARK)

        self._build_layout()
        self._poll_queue()

    # ─────────────────────────────────────────────────────────
    # Layout
    # ─────────────────────────────────────────────────────────

    def _build_layout(self):
        # Header
        hdr = ctk.CTkFrame(self, fg_color=_CARD, corner_radius=0, height=64)
        hdr.pack(fill="x", side="top")
        hdr.pack_propagate(False)

        ctk.CTkLabel(hdr, text="🤖  InfinitySignalBot",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=_BLUE).pack(side="left", padx=20)

        hdr_right = ctk.CTkFrame(hdr, fg_color="transparent")
        hdr_right.pack(side="right", padx=16)

        self._lang_var = ctk.StringVar(value="EN")
        ctk.CTkSegmentedButton(
            hdr_right, values=["EN", "বাংলা"], variable=self._lang_var,
            command=self._on_language_change,
            width=120, height=28, font=ctk.CTkFont(size=11),
        ).pack(side="left", padx=8)

        self._pocket_badge = _StatusBadge(hdr_right, "PocketOption", "disconnected")
        self._pocket_badge.pack(side="left", padx=6)
        self._tg_badge = _StatusBadge(hdr_right, "Telegram", "disconnected")
        self._tg_badge.pack(side="left", padx=6)

        self._mode_label = ctk.CTkLabel(
            hdr_right, text="DEMO",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=_YELLOW, fg_color="#3d2e00", corner_radius=6,
            width=64, height=28)
        self._mode_label.pack(side="left", padx=6)

        # Sidebar
        sb = ctk.CTkFrame(self, fg_color=_CARD, width=212, corner_radius=0)
        sb.pack(fill="y", side="left")
        sb.pack_propagate(False)
        self._build_sidebar(sb)

        # Main area
        main = ctk.CTkFrame(self, fg_color=_DARK)
        main.pack(fill="both", expand=True, side="left")
        self._build_tabs(main)

    # ─────────────────────────────────────────────────────────
    # Sidebar
    # ─────────────────────────────────────────────────────────

    def _build_sidebar(self, parent):
        self._ctrl_lbl = ctk.CTkLabel(parent, text=T("control_panel"),
                                       font=ctk.CTkFont(size=11, weight="bold"),
                                       text_color=_MUTED)
        self._ctrl_lbl.pack(pady=(16, 4), padx=12, anchor="w")

        # Balance card
        bal = ctk.CTkFrame(parent, fg_color="#16213e", corner_radius=10)
        bal.pack(fill="x", padx=12, pady=6)
        self._bal_lbl = ctk.CTkLabel(bal, text=T("balance"),
                                      font=ctk.CTkFont(size=11), text_color=_MUTED)
        self._bal_lbl.pack(pady=(8, 0))
        self._balance_var = ctk.StringVar(value="$0.00")
        ctk.CTkLabel(bal, textvariable=self._balance_var,
                     font=ctk.CTkFont(size=22, weight="bold"),
                     text_color=_GREEN).pack(pady=(0, 8))

        # Stats mini-card
        sc = ctk.CTkFrame(parent, fg_color="#16213e", corner_radius=10)
        sc.pack(fill="x", padx=12, pady=6)
        self._daily_pnl_var     = ctk.StringVar(value=f"{T('daily_pnl')}  $0.00")
        self._active_trades_var = ctk.StringVar(value=f"{T('active')}  0")
        self._win_rate_var      = ctk.StringVar(value=f"{T('win_rate')}  0%")
        for var in (self._daily_pnl_var, self._active_trades_var, self._win_rate_var):
            ctk.CTkLabel(sc, textvariable=var, font=ctk.CTkFont(size=12),
                         text_color=_TEXT).pack(anchor="w", padx=12, pady=2)
        ctk.CTkFrame(sc, fg_color="transparent", height=4).pack()

        ctk.CTkFrame(parent, fg_color=_MUTED, height=1).pack(fill="x", padx=12, pady=10)

        self._start_btn = ctk.CTkButton(parent, text=T("start_bot"),
                                         font=ctk.CTkFont(size=14, weight="bold"),
                                         height=44, fg_color=_GREEN,
                                         hover_color="#16a34a",
                                         command=self._toggle_bot)
        self._start_btn.pack(fill="x", padx=12, pady=4)

        self._export_btn = ctk.CTkButton(parent, text=T("export_csv"),
                                          font=ctk.CTkFont(size=12), height=36,
                                          fg_color=_BLUE, hover_color="#2563eb",
                                          command=self._export_csv)
        self._export_btn.pack(fill="x", padx=12, pady=4)

        self._reset_btn = ctk.CTkButton(parent, text=T("reset_daily"),
                                         font=ctk.CTkFont(size=12), height=36,
                                         fg_color="#334155", hover_color="#475569",
                                         command=self._reset_daily)
        self._reset_btn.pack(fill="x", padx=12, pady=4)

        ctk.CTkFrame(parent, fg_color=_MUTED, height=1).pack(fill="x", padx=12, pady=8)

        # Martingale panel
        self._mg_section_lbl = ctk.CTkLabel(parent, text=T("martingale"),
                                             font=ctk.CTkFont(size=11, weight="bold"),
                                             text_color=_MUTED)
        self._mg_section_lbl.pack(padx=12, anchor="w")

        mgc = ctk.CTkFrame(parent, fg_color="#16213e", corner_radius=10)
        mgc.pack(fill="x", padx=12, pady=6)
        self._mg_step_var   = ctk.StringVar(value=f"{T('mg_step')}:  0")
        self._mg_amount_var = ctk.StringVar(value=f"{T('mg_next')}:  $0.00")
        for var in (self._mg_step_var, self._mg_amount_var):
            ctk.CTkLabel(mgc, textvariable=var, font=ctk.CTkFont(size=12),
                         text_color=_TEXT).pack(anchor="w", padx=12, pady=2)
        ctk.CTkFrame(mgc, fg_color="transparent", height=4).pack()

        ctk.CTkFrame(parent, fg_color=_MUTED, height=1).pack(fill="x", padx=12, pady=8)

        # Manual trade panel
        self._mt_section_lbl = ctk.CTkLabel(parent, text=T("manual_trade"),
                                             font=ctk.CTkFont(size=11, weight="bold"),
                                             text_color=_MUTED)
        self._mt_section_lbl.pack(padx=12, anchor="w")

        mtc = ctk.CTkFrame(parent, fg_color="#16213e", corner_radius=10)
        mtc.pack(fill="x", padx=12, pady=6)

        self._mt_asset_lbl = ctk.CTkLabel(mtc, text=T("mt_asset"),
                                           font=ctk.CTkFont(size=11), text_color=_MUTED)
        self._mt_asset_lbl.pack(padx=10, pady=(8, 0), anchor="w")
        self._mt_asset_var = ctk.StringVar(value="EURUSD_otc")
        ctk.CTkEntry(mtc, textvariable=self._mt_asset_var,
                     height=30, font=ctk.CTkFont(size=12)).pack(fill="x", padx=10, pady=2)

        self._mt_amount_lbl = ctk.CTkLabel(mtc, text=T("mt_amount"),
                                            font=ctk.CTkFont(size=11), text_color=_MUTED)
        self._mt_amount_lbl.pack(padx=10, anchor="w")
        self._mt_amount_var = ctk.StringVar(value="1.0")
        ctk.CTkEntry(mtc, textvariable=self._mt_amount_var,
                     height=30, font=ctk.CTkFont(size=12)).pack(fill="x", padx=10, pady=2)

        mt_btns = ctk.CTkFrame(mtc, fg_color="transparent")
        mt_btns.pack(fill="x", padx=10, pady=(4, 10))
        self._mt_call_btn = ctk.CTkButton(
            mt_btns, text=T("mt_call"), height=32, width=80,
            fg_color=_GREEN, hover_color="#16a34a",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self._manual_trade("CALL"))
        self._mt_call_btn.pack(side="left", padx=(0, 4))
        self._mt_put_btn = ctk.CTkButton(
            mt_btns, text=T("mt_put"), height=32, width=80,
            fg_color=_RED, hover_color="#b91c1c",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self._manual_trade("PUT"))
        self._mt_put_btn.pack(side="left")

    # ─────────────────────────────────────────────────────────
    # Tabs
    # ─────────────────────────────────────────────────────────

    def _build_tabs(self, parent):
        self._tabs = ctk.CTkTabview(parent, fg_color=_DARK,
                                    segmented_button_fg_color=_CARD)
        self._tabs.pack(fill="both", expand=True, padx=8, pady=8)

        self._tab_keys = [
            "tab_signals", "tab_trades", "tab_stats",
            "tab_backtest", "tab_settings", "tab_logs",
        ]
        self._tab_labels = [T(k) for k in self._tab_keys]
        for name in self._tab_labels:
            self._tabs.add(name)

        self._build_signals_tab (self._tabs.tab(self._tab_labels[0]))
        self._build_trades_tab  (self._tabs.tab(self._tab_labels[1]))
        self._build_stats_tab   (self._tabs.tab(self._tab_labels[2]))
        self._build_backtest_tab(self._tabs.tab(self._tab_labels[3]))
        self._build_settings_tab(self._tabs.tab(self._tab_labels[4]))
        self._build_logs_tab    (self._tabs.tab(self._tab_labels[5]))

    # ── Signals ───────────────────────────────────────────────

    def _build_signals_tab(self, parent):
        cols = ("Time", "Asset", "Direction", "Entry", "Expiry", "Filter", "Action")
        self._signals_tree = _StyledTree(parent, cols)
        self._signals_tree.pack(fill="both", expand=True)

    # ── Trades ────────────────────────────────────────────────

    def _build_trades_tab(self, parent):
        cols = ("Time", "Asset", "Direction", "Amount", "Step", "Profit", "Result")
        self._trades_tree = _StyledTree(parent, cols)
        self._trades_tree.pack(fill="both", expand=True)

    # ── Stats ─────────────────────────────────────────────────

    def _build_stats_tab(self, parent):
        parent.configure(fg_color=_DARK)

        bar = ctk.CTkFrame(parent, fg_color=_CARD, height=44)
        bar.pack(fill="x"); bar.pack_propagate(False)
        ctk.CTkButton(bar, text=T("refresh"), width=90, height=30,
                      fg_color=_BLUE, hover_color="#2563eb",
                      command=self._refresh_stats).pack(side="left", padx=8, pady=7)
        ctk.CTkButton(bar, text=T("reset_daily"), width=110, height=30,
                      fg_color="#334155", hover_color="#475569",
                      command=self._reset_daily).pack(side="left", padx=4, pady=7)

        cards_row = ctk.CTkFrame(parent, fg_color=_DARK)
        cards_row.pack(fill="x", padx=12, pady=10)
        self._stat_card_vars: dict[str, ctk.StringVar] = {}

        def make_card(master, title, init, color=_TEXT):
            f = ctk.CTkFrame(master, fg_color=_CARD, corner_radius=10)
            f.pack(side="left", expand=True, fill="x", padx=5)
            ctk.CTkLabel(f, text=title, font=ctk.CTkFont(size=11),
                         text_color=_MUTED).pack(pady=(10, 0))
            var = ctk.StringVar(value=init)
            ctk.CTkLabel(f, textvariable=var,
                         font=ctk.CTkFont(size=22, weight="bold"),
                         text_color=color).pack(pady=(0, 10))
            ctk.CTkFrame(f, fg_color="transparent", height=2).pack()
            return var

        self._stat_card_vars["win_rate"] = make_card(cards_row, T("win_rate"),  "0%",   _GREEN)
        self._stat_card_vars["net_pnl"]  = make_card(cards_row, T("net_pnl"),  "$0.00", _TEXT)
        self._stat_card_vars["pf"]       = make_card(cards_row, T("profit_factor"), "0.00", _BLUE)
        self._stat_card_vars["total"]    = make_card(cards_row, T("trades"),    "0",    _TEXT)
        self._stat_card_vars["streak"]   = make_card(cards_row, T("streak"),    "—",    _YELLOW)

        bw_row = ctk.CTkFrame(parent, fg_color=_DARK)
        bw_row.pack(fill="x", padx=12, pady=4)
        self._stat_card_vars["best"]  = make_card(bw_row, T("best_asset"),  "—", _GREEN)
        self._stat_card_vars["worst"] = make_card(bw_row, T("worst_asset"), "—", _RED)

        ctk.CTkLabel(parent, text="Per-Asset Breakdown",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=_BLUE).pack(anchor="w", padx=16, pady=(12, 4))

        self._stats_asset_tree = _StyledTree(
            parent, ("Asset", "Trades", "Wins", "Losses", "Win %", "Net P/L", "PF"))
        self._stats_asset_tree.pack(fill="both", expand=True, padx=8, pady=4)

        def _auto():
            self._refresh_stats()
            self.after(5000, _auto)
        self.after(2000, _auto)

    def _refresh_stats(self):
        eng = getattr(self.controller, "trading_engine", None)
        if not eng:
            return
        sm  = eng.stats.summary()
        pnl = sm["net_pnl"]
        pf  = f"{sm['profit_factor']:.2f}" if sm["profit_factor"] != float("inf") else "∞"
        pnl_str    = f"+${pnl:.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
        streak_str = (f"{sm['streak_type']} ×{sm['streak_val']}"
                      if sm["streak_val"] else "—")

        self._stat_card_vars["win_rate"].set(f"{sm['win_rate']:.1f}%")
        self._stat_card_vars["net_pnl"].set(pnl_str)
        self._stat_card_vars["pf"].set(pf)
        self._stat_card_vars["total"].set(str(sm["total"]))
        self._stat_card_vars["streak"].set(streak_str)
        self._stat_card_vars["best"].set(sm["best_asset"])
        self._stat_card_vars["worst"].set(sm["worst_asset"])

        tree = self._stats_asset_tree._tree
        for item in tree.get_children():
            tree.delete(item)
        for row in eng.stats.asset_table():
            net   = row["net"]
            p_str = f"+${net:.2f}" if net >= 0 else f"-${abs(net):.2f}"
            pf2   = f"{row['profit_factor']:.2f}" if row["profit_factor"] != float("inf") else "∞"
            tree.insert("", "end",
                        values=(row["asset"], row["total"], row["wins"],
                                row["losses"], f"{row['win_rate']:.1f}%", p_str, pf2),
                        tags=("WIN" if net >= 0 else "LOSS",))

    # ── Backtest ──────────────────────────────────────────────

    def _build_backtest_tab(self, parent):
        parent.configure(fg_color=_DARK)
        scroll = ctk.CTkScrollableFrame(parent, fg_color=_DARK)
        scroll.pack(fill="both", expand=True)

        ctk.CTkLabel(scroll, text=T("bt_title"),
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=_BLUE).pack(anchor="w", padx=16, pady=(12, 4))
        ctk.CTkLabel(scroll, text=T("bt_subtitle"),
                     font=ctk.CTkFont(size=11), text_color=_MUTED,
                     ).pack(anchor="w", padx=16, pady=(0, 12))

        # File row
        fr = ctk.CTkFrame(scroll, fg_color="transparent")
        fr.pack(fill="x", padx=16, pady=4)
        self._bt_path_var = ctk.StringVar(value="No file selected")
        ctk.CTkEntry(fr, textvariable=self._bt_path_var, width=360,
                     state="readonly").pack(side="left", padx=(0, 8))
        ctk.CTkButton(fr, text=T("bt_browse"), width=90, height=30,
                      fg_color="#334155", hover_color="#475569",
                      command=self._bt_browse).pack(side="left")

        ctk.CTkLabel(scroll, text="Settings",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=_BLUE).pack(anchor="w", padx=16, pady=(16, 4))

        def cfg_row(label, var, width=120):
            f = ctk.CTkFrame(scroll, fg_color="transparent")
            f.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(f, text=label, font=ctk.CTkFont(size=12), text_color=_TEXT,
                         width=200, anchor="w").pack(side="left")
            ctk.CTkEntry(f, textvariable=var, width=width).pack(side="left", padx=8)

        self._bt_amount = ctk.StringVar(value="1.0")
        self._bt_mult   = ctk.StringVar(value="2.0")
        self._bt_steps  = ctk.StringVar(value="1")
        self._bt_dlimit = ctk.StringVar(value="50.0")
        self._bt_payout = ctk.StringVar(value="0.8")
        self._bt_filter = ctk.StringVar(value="none")

        cfg_row(T("base_amount"), self._bt_amount)
        cfg_row(T("mg_mult"),     self._bt_mult)
        cfg_row(T("max_steps"),   self._bt_steps)
        cfg_row(T("daily_limit"), self._bt_dlimit)
        cfg_row(T("bt_payout"),   self._bt_payout)

        ff = ctk.CTkFrame(scroll, fg_color="transparent")
        ff.pack(fill="x", padx=16, pady=6)
        ctk.CTkLabel(ff, text=T("sec_filter"), font=ctk.CTkFont(size=12),
                     text_color=_TEXT, width=200, anchor="w").pack(side="left")
        for mode, key in [("none","filter_none"),("reversal","filter_reversal"),("flow","filter_flow")]:
            ctk.CTkRadioButton(ff, text=T(key), variable=self._bt_filter, value=mode,
                               font=ctk.CTkFont(size=12)).pack(side="left", padx=12)

        ctk.CTkButton(scroll, text=T("bt_run"),
                      font=ctk.CTkFont(size=14, weight="bold"), height=42,
                      fg_color=_BLUE, hover_color="#2563eb",
                      command=self._run_backtest).pack(padx=16, pady=8, anchor="w")

        rf = ctk.CTkFrame(scroll, fg_color=_CARD, corner_radius=10)
        rf.pack(fill="x", padx=16, pady=8)
        self._bt_result_box = ctk.CTkTextbox(
            rf, height=270, font=ctk.CTkFont(family="Courier", size=12),
            fg_color=_DARK, text_color=_TEXT, state="disabled")
        self._bt_result_box.pack(fill="both", expand=True, padx=6, pady=6)

        self._bt_tree = _StyledTree(scroll, ("Asset", "Trades", "Wins", "Win %", "Net P/L", "PF"))
        self._bt_tree.pack(fill="x", padx=8, pady=4)

        ctk.CTkLabel(scroll, text=T("bt_hint"), font=ctk.CTkFont(size=10),
                     text_color=_MUTED).pack(anchor="w", padx=16, pady=(0, 16))

    def _bt_browse(self):
        path = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if path:
            self._bt_path_var.set(path)

    def _run_backtest(self):
        path = self._bt_path_var.get()
        if not path or not path.endswith(".csv"):
            messagebox.showwarning("No CSV", "Please select a valid .csv file first.")
            return
        try:
            cfg = BacktestConfig(
                base_amount = float(self._bt_amount.get()),
                multiplier  = float(self._bt_mult.get()),
                max_steps   = int(self._bt_steps.get()),
                daily_limit = float(self._bt_dlimit.get()),
                win_payout  = float(self._bt_payout.get()),
                filter_mode = self._bt_filter.get(),
            )
            res = Backtester(cfg).run_csv(path)
            pnl = res["net_pnl"]
            pf  = f"{res['profit_factor']:.2f}" if res["profit_factor"] != float("inf") else "∞"
            out = (
                f"{'='*52}\n  BACKTEST RESULTS\n{'='*52}\n"
                f"  Total Signals  : {res['total']}\n"
                f"  Wins / Losses  : {res['wins']} / {res['losses']}\n"
                f"  Win Rate       : {res['win_rate']:.1f}%\n"
                f"  Net P/L        : {'+'if pnl>=0 else ''}{pnl:.2f} $\n"
                f"  Gross Profit   : +${res['gross_profit']:.2f}\n"
                f"  Gross Loss     : -${res['gross_loss']:.2f}\n"
                f"  Profit Factor  : {pf}\n"
                f"  Total Invested : ${res['total_invested']:.2f}\n"
                f"  Skipped Filter : {res['skipped_filter']}\n"
                f"  Skipped Limit  : {res['skipped_limit']}\n"
                f"  Best Asset     : {res['best_asset']}\n"
                f"  Worst Asset    : {res['worst_asset']}\n"
                f"  Max Win Streak : {res['max_win_streak']}\n"
                f"  Max Loss Streak: {res['max_loss_streak']}\n"
                f"{'='*52}\n"
                f"  Base ${cfg.base_amount} | ×{cfg.multiplier} | "
                f"{cfg.max_steps} step | Limit ${cfg.daily_limit} | "
                f"Filter: {cfg.filter_mode}\n{'='*52}"
            )
            self._bt_result_box.configure(state="normal")
            self._bt_result_box.delete("1.0", "end")
            self._bt_result_box.insert("end", out)
            self._bt_result_box.configure(state="disabled")

            tree = self._bt_tree._tree
            for item in tree.get_children():
                tree.delete(item)
            for row in res.get("asset_table", []):
                net   = row["net"]
                p_str = f"+${net:.2f}" if net >= 0 else f"-${abs(net):.2f}"
                pf2   = f"{row['profit_factor']:.2f}" if row["profit_factor"] != float("inf") else "∞"
                tree.insert("", "end",
                            values=(row["asset"], row["total"], row["wins"],
                                    f"{row['win_rate']:.1f}%", p_str, pf2),
                            tags=("WIN" if net >= 0 else "LOSS",))
        except Exception as exc:
            self._bt_result_box.configure(state="normal")
            self._bt_result_box.delete("1.0", "end")
            self._bt_result_box.insert("end", f"❌ Error: {exc}")
            self._bt_result_box.configure(state="disabled")

    # ── Settings ──────────────────────────────────────────────

    def _build_settings_tab(self, parent):
        scroll = ctk.CTkScrollableFrame(parent, fg_color=_DARK)
        scroll.pack(fill="both", expand=True)
        cfg = self.controller.config

        def section(label):
            ctk.CTkLabel(scroll, text=label,
                         font=ctk.CTkFont(size=13, weight="bold"),
                         text_color=_BLUE).pack(anchor="w", padx=16, pady=(18, 4))
            ctk.CTkFrame(scroll, fg_color=_BLUE, height=1).pack(fill="x", padx=16, pady=2)

        def row(label, var, width=180, show=""):
            f = ctk.CTkFrame(scroll, fg_color="transparent")
            f.pack(fill="x", padx=16, pady=4)
            ctk.CTkLabel(f, text=label, font=ctk.CTkFont(size=12), text_color=_TEXT,
                         width=230, anchor="w").pack(side="left")
            e = ctk.CTkEntry(f, textvariable=var, width=width, show=show)
            e.pack(side="left", padx=8)
            return e

        # Pocket Option
        section(T("sec_pocket"))
        self._cfg_ssid  = ctk.StringVar(value=cfg.SSID)
        self._cfg_demo  = ctk.BooleanVar(value=cfg.IS_DEMO)
        self._ssid_entry = row(T("ssid"), self._cfg_ssid, 340, show="*")

        f_ssid_ctrl = ctk.CTkFrame(scroll, fg_color="transparent")
        f_ssid_ctrl.pack(fill="x", padx=16, pady=2)
        ctk.CTkLabel(f_ssid_ctrl, text="", width=230).pack(side="left")
        ctk.CTkButton(f_ssid_ctrl, text="👁 Show / Hide SSID", width=150, height=26,
                      fg_color="#334155", hover_color="#475569",
                      font=ctk.CTkFont(size=11),
                      command=self._toggle_ssid_visibility).pack(side="left", padx=8)

        f_demo = ctk.CTkFrame(scroll, fg_color="transparent")
        f_demo.pack(fill="x", padx=16, pady=4)
        ctk.CTkLabel(f_demo, text=T("demo_mode"), font=ctk.CTkFont(size=12),
                     text_color=_TEXT, width=230, anchor="w").pack(side="left")
        ctk.CTkSwitch(f_demo, variable=self._cfg_demo, text="").pack(side="left", padx=8)
        self._cfg_demo.trace_add("write", lambda *_: self._mode_label.configure(
            text=T("demo") if self._cfg_demo.get() else T("real"),
            text_color=_YELLOW if self._cfg_demo.get() else _RED,
        ))

        # Telegram
        section(T("sec_telegram"))
        self._cfg_tg_id      = ctk.StringVar(value=str(cfg.TELEGRAM_API_ID))
        self._cfg_tg_hash    = ctk.StringVar(value=cfg.TELEGRAM_API_HASH)
        self._cfg_tg_phone   = ctk.StringVar(value=cfg.TELEGRAM_PHONE)
        self._cfg_tg_channel = ctk.StringVar(value=str(cfg.TELEGRAM_CHANNEL_ID))
        row(T("api_id"),     self._cfg_tg_id)
        row(T("api_hash"),   self._cfg_tg_hash, 280)
        row(T("phone"),      self._cfg_tg_phone)
        row(T("channel_id"), self._cfg_tg_channel)

        # Trading
        section(T("sec_trading"))
        self._cfg_amount = ctk.StringVar(value=str(cfg.BASE_AMOUNT))
        self._cfg_mult   = ctk.StringVar(value=str(cfg.MARTINGALE_MULTIPLIER))
        self._cfg_steps  = ctk.StringVar(value=str(cfg.MAX_MARTINGALE_STEPS))
        self._cfg_dloss  = ctk.StringVar(value=str(cfg.DAILY_LOSS_LIMIT))
        self._cfg_concur = ctk.StringVar(value=str(cfg.MAX_CONCURRENT_TRADES))
        row(T("base_amount"),    self._cfg_amount)
        row(T("mg_mult"),        self._cfg_mult)
        row(T("max_steps"),      self._cfg_steps)
        row(T("daily_limit"),    self._cfg_dloss)
        row(T("max_concurrent"), self._cfg_concur)

        # Filter
        section(T("sec_filter"))
        self._cfg_filter = ctk.StringVar(value=cfg.FILTER_MODE)
        ff = ctk.CTkFrame(scroll, fg_color="transparent")
        ff.pack(fill="x", padx=16, pady=8)
        for mode, key in [("none","filter_none"),("reversal","filter_reversal"),("flow","filter_flow")]:
            ctk.CTkRadioButton(ff, text=T(key), variable=self._cfg_filter, value=mode,
                               font=ctk.CTkFont(size=12)).pack(side="left", padx=16)

        # Notifications
        section(T("sec_notifier"))
        self._cfg_notify_token    = ctk.StringVar(value=cfg.NOTIFY_BOT_TOKEN)
        self._cfg_notify_chat     = ctk.StringVar(value=cfg.NOTIFY_CHAT_ID)
        self._cfg_notify_win_thr  = ctk.StringVar(value=str(cfg.NOTIFY_WIN_THRESHOLD))
        self._cfg_notify_loss_thr = ctk.StringVar(value=str(cfg.NOTIFY_LOSS_THRESHOLD))
        row(T("notify_token"),       self._cfg_notify_token,    280, show="*")
        row(T("notify_chat"),        self._cfg_notify_chat)
        row(T("notify_win_thresh"),  self._cfg_notify_win_thr)
        row(T("notify_loss_thresh"), self._cfg_notify_loss_thr)

        f_ntest = ctk.CTkFrame(scroll, fg_color="transparent")
        f_ntest.pack(fill="x", padx=16, pady=4)
        ctk.CTkLabel(f_ntest, text="", width=230).pack(side="left")
        ctk.CTkButton(f_ntest, text="🔔 Send Test Message", width=160, height=30,
                      fg_color="#334155", hover_color="#475569",
                      command=self._send_test_notification).pack(side="left", padx=8)

        # Action buttons
        btn_row = ctk.CTkFrame(scroll, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=20)
        ctk.CTkButton(btn_row, text=T("save_settings"),
                      font=ctk.CTkFont(size=13, weight="bold"), height=40,
                      fg_color=_BLUE, hover_color="#2563eb",
                      command=self._apply_settings).pack(side="left", padx=(0, 10))
        ctk.CTkButton(btn_row, text=T("save_env"),
                      font=ctk.CTkFont(size=13, weight="bold"), height=40,
                      fg_color="#334155", hover_color="#475569",
                      command=self._save_to_env).pack(side="left")

    def _toggle_ssid_visibility(self):
        self._ssid_visible = not self._ssid_visible
        self._ssid_entry.configure(show="" if self._ssid_visible else "*")

    # ── Logs ─────────────────────────────────────────────────

    def _build_logs_tab(self, parent):
        tb = ctk.CTkFrame(parent, fg_color=_CARD, height=44)
        tb.pack(fill="x"); tb.pack_propagate(False)
        ctk.CTkButton(tb, text=T("clear_logs"), width=80, height=30,
                      fg_color="#334155", hover_color="#475569",
                      command=self._clear_logs).pack(side="left", padx=8, pady=7)
        ctk.CTkButton(tb, text=T("save_logs"), width=80, height=30,
                      fg_color=_BLUE, hover_color="#2563eb",
                      command=self._save_logs).pack(side="left", padx=4, pady=7)

        self._log_box = ctk.CTkTextbox(
            parent, font=ctk.CTkFont(family="Courier", size=12),
            fg_color=_DARK, text_color=_TEXT, wrap="word", state="disabled")
        self._log_box.pack(fill="both", expand=True, padx=6, pady=6)

        for tag, colour in _LOG_COLORS.items():
            self._log_box._textbox.tag_configure(tag, foreground=colour)

    # ─────────────────────────────────────────────────────────
    # Queue polling
    # ─────────────────────────────────────────────────────────

    def put_message(self, msg_type: str, data) -> None:
        self._queue.put_nowait((msg_type, data))

    def _poll_queue(self):
        try:
            while True:
                msg_type, data = self._queue.get_nowait()
                self._dispatch(msg_type, data)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _dispatch(self, msg_type: str, data):
        if   msg_type == "log":
            self._append_log(data["message"], data.get("level", "INFO"))
        elif msg_type == "balance":
            self._balance_var.set(f"${data['balance']:.2f}")
        elif msg_type == "signal":
            self._add_signal_row(data)
        elif msg_type == "trade":
            self._add_trade_row(data)
            self._refresh_sidebar_stats()
        elif msg_type == "status":
            if "pocket" in data:   self._pocket_badge.set_status(data["pocket"])
            if "telegram" in data: self._tg_badge.set_status(data["telegram"])
        elif msg_type == "martingale":
            self._mg_step_var.set(f"{T('mg_step')}:  {data.get('step',0)}")
            self._mg_amount_var.set(f"{T('mg_next')}:  ${data.get('next_amount',0.0):.2f}")
        elif msg_type == "active_trades":
            self._active_trades_var.set(f"{T('active')}  {data}")

    # ─────────────────────────────────────────────────────────
    # Table helpers
    # ─────────────────────────────────────────────────────────

    def _add_signal_row(self, d: dict):
        tag = "CALL_TAG" if d.get("direction") == "CALL" else "PUT_TAG"
        self._signals_tree.insert(
            d.get("time",""), d.get("asset",""), d.get("direction",""),
            d.get("entry",""), d.get("expiry","M1"),
            d.get("filter","—"), d.get("action","Scheduled"), tag=tag)

    def _add_trade_row(self, d: dict):
        profit = d.get("profit", 0.0)
        p_str  = f"+${profit:.2f}" if profit > 0 else f"-${abs(profit):.2f}"
        result = d.get("result", "")
        tag    = "WIN" if result == "WIN" else "LOSS"
        self._trades_tree.insert(
            d.get("time",""), d.get("asset",""), d.get("direction",""),
            f"${d.get('amount',0):.2f}", str(d.get("step",0)),
            p_str, "✅ WIN" if result == "WIN" else "❌ LOSS", tag=tag)

    def _refresh_sidebar_stats(self):
        eng = getattr(self.controller, "trading_engine", None)
        if not eng:
            return
        hist  = eng.trade_history
        wins  = sum(1 for t in hist if t["result"] == "WIN")
        total = len(hist)
        rate  = (wins / total * 100) if total else 0
        pnl   = eng.daily_profit - eng.daily_loss
        pnl_s = f"+${pnl:.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
        self._daily_pnl_var.set(f"{T('daily_pnl')}  {pnl_s}")
        self._win_rate_var.set(f"{T('win_rate')}  {rate:.0f}%  ({wins}/{total})")

    # ─────────────────────────────────────────────────────────
    # Log helpers
    # ─────────────────────────────────────────────────────────

    def _append_log(self, message: str, level: str = "INFO"):
        ts  = datetime.now().strftime("%H:%M:%S")
        tag = level if level in _LOG_COLORS else "INFO"
        box = self._log_box
        box.configure(state="normal")
        box.insert("end", f"[{ts}] ", "INFO")
        box.insert("end", f"[{level:7s}] ", tag)
        box.insert("end", f"{message}\n", tag)
        box.configure(state="disabled")
        box.see("end")

    def _clear_logs(self):
        self._log_box.configure(state="normal")
        self._log_box.delete("1.0", "end")
        self._log_box.configure(state="disabled")

    def _save_logs(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile=f"logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self._log_box.get("1.0", "end"))
            self._append_log(f"💾 Logs saved → {path}")

    # ─────────────────────────────────────────────────────────
    # Control handlers
    # ─────────────────────────────────────────────────────────

    def _toggle_bot(self):
        if not self._bot_running:
            self._bot_running = True
            self._start_btn.configure(text=T("stop_bot"),
                                      fg_color=_RED, hover_color="#b91c1c")
            self._append_log("🚀 Starting bot…")
            self.controller.schedule_coroutine(self.controller.start_bot())
        else:
            self._bot_running = False
            self._start_btn.configure(text=T("start_bot"),
                                      fg_color=_GREEN, hover_color="#16a34a")
            self._append_log("🛑 Stopping bot…", "WARNING")
            self.controller.schedule_coroutine(self.controller.stop_bot())

    def _reset_daily(self):
        eng = getattr(self.controller, "trading_engine", None)
        if eng:
            eng.reset_daily()
            self._refresh_sidebar_stats()
            self._append_log("🔄 Daily stats reset.")

    def _apply_settings(self):
        try:
            cfg = self.controller.config
            cfg.update(
                SSID                  = self._cfg_ssid.get(),
                IS_DEMO               = self._cfg_demo.get(),
                TELEGRAM_API_ID       = int(self._cfg_tg_id.get()),
                TELEGRAM_API_HASH     = self._cfg_tg_hash.get(),
                TELEGRAM_PHONE        = self._cfg_tg_phone.get(),
                TELEGRAM_CHANNEL_ID   = int(self._cfg_tg_channel.get()),
                BASE_AMOUNT           = float(self._cfg_amount.get()),
                MARTINGALE_MULTIPLIER = float(self._cfg_mult.get()),
                MAX_MARTINGALE_STEPS  = int(self._cfg_steps.get()),
                DAILY_LOSS_LIMIT      = float(self._cfg_dloss.get()),
                MAX_CONCURRENT_TRADES = int(self._cfg_concur.get()),
                FILTER_MODE           = self._cfg_filter.get(),
                NOTIFY_BOT_TOKEN      = self._cfg_notify_token.get(),
                NOTIFY_CHAT_ID        = self._cfg_notify_chat.get(),
                NOTIFY_WIN_THRESHOLD  = float(self._cfg_notify_win_thr.get()),
                NOTIFY_LOSS_THRESHOLD = float(self._cfg_notify_loss_thr.get()),
            )
            if eng := getattr(self.controller, "trading_engine", None):
                eng.update_settings(
                    base_amount    = cfg.BASE_AMOUNT,
                    multiplier     = cfg.MARTINGALE_MULTIPLIER,
                    max_steps      = cfg.MAX_MARTINGALE_STEPS,
                    daily_limit    = cfg.DAILY_LOSS_LIMIT,
                    max_concurrent = cfg.MAX_CONCURRENT_TRADES,
                    filter_mode    = cfg.FILTER_MODE,
                )
            self._append_log(T("settings_applied"), "SUCCESS")
        except ValueError as exc:
            messagebox.showerror("Invalid input", str(exc))

    def _save_to_env(self):
        self._apply_settings()
        cfg = self.controller.config
        lines = [
            f'SSID="{cfg.SSID}"',
            f'IS_DEMO={"true" if cfg.IS_DEMO else "false"}',
            f'TELEGRAM_API_ID={cfg.TELEGRAM_API_ID}',
            f'TELEGRAM_API_HASH={cfg.TELEGRAM_API_HASH}',
            f'TELEGRAM_PHONE={cfg.TELEGRAM_PHONE}',
            f'TELEGRAM_CHANNEL_ID={cfg.TELEGRAM_CHANNEL_ID}',
            f'BASE_AMOUNT={cfg.BASE_AMOUNT}',
            f'MARTINGALE_MULTIPLIER={cfg.MARTINGALE_MULTIPLIER}',
            f'MAX_MARTINGALE_STEPS={cfg.MAX_MARTINGALE_STEPS}',
            f'DAILY_LOSS_LIMIT={cfg.DAILY_LOSS_LIMIT}',
            f'MAX_CONCURRENT_TRADES={cfg.MAX_CONCURRENT_TRADES}',
            f'FILTER_MODE={cfg.FILTER_MODE}',
            f'NOTIFY_BOT_TOKEN={cfg.NOTIFY_BOT_TOKEN}',
            f'NOTIFY_CHAT_ID={cfg.NOTIFY_CHAT_ID}',
            f'NOTIFY_WIN_THRESHOLD={cfg.NOTIFY_WIN_THRESHOLD}',
            f'NOTIFY_LOSS_THRESHOLD={cfg.NOTIFY_LOSS_THRESHOLD}',
        ]
        try:
            with open(".env", "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            self._append_log(T("env_saved"), "SUCCESS")
        except Exception as exc:
            messagebox.showerror("Error", f"Could not write .env: {exc}")

    def _export_csv(self):
        eng = getattr(self.controller, "trading_engine", None)
        if not eng or not eng.trade_history:
            messagebox.showinfo("No data", T("no_trades"))
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")],
            initialfile=f"trades_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
        if path:
            keys = ["time","asset","direction","amount","step","profit","result","order_id"]
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(eng.trade_history)
            self._append_log(f"💾 Trades exported → {path}", "SUCCESS")

    def _manual_trade(self, direction: str):
        if not self._bot_running:
            messagebox.showwarning("Bot not running", "Start the bot first.")
            return
        asset = self._mt_asset_var.get().strip()
        try:
            amount = float(self._mt_amount_var.get())
        except ValueError:
            messagebox.showerror("Invalid", "Enter a valid amount.")
            return
        if not asset:
            messagebox.showerror("Invalid", "Enter a valid asset name.")
            return
        self._append_log(f"🖐 Manual trade: {asset} {direction} ${amount:.2f}")
        self.controller.schedule_coroutine(
            self.controller.manual_trade(asset, direction, amount))

    def _send_test_notification(self):
        token = self._cfg_notify_token.get().strip()
        chat  = self._cfg_notify_chat.get().strip()
        if not token or not chat:
            messagebox.showwarning("Missing", "Enter Bot Token and Chat ID first.")
            return
        self.controller.schedule_coroutine(
            self.controller.test_notification(token, chat))

    # ─────────────────────────────────────────────────────────
    # Language toggle
    # ─────────────────────────────────────────────────────────

    def _on_language_change(self, value: str):
        lang = "en" if value == "EN" else "bn"
        set_language(lang)
        self._append_log(f"🌐 Language → {value}")
        self._start_btn.configure(
            text=T("stop_bot") if self._bot_running else T("start_bot"))
        self._export_btn.configure(text=T("export_csv"))
        self._reset_btn.configure(text=T("reset_daily"))
        self._ctrl_lbl.configure(text=T("control_panel"))
        self._mg_section_lbl.configure(text=T("martingale"))
        self._mt_section_lbl.configure(text=T("manual_trade"))
        self._mt_asset_lbl.configure(text=T("mt_asset"))
        self._mt_amount_lbl.configure(text=T("mt_amount"))
        self._mt_call_btn.configure(text=T("mt_call"))
        self._mt_put_btn.configure(text=T("mt_put"))
        self._mode_label.configure(
            text=T("demo") if self.controller.config.IS_DEMO else T("real"))


# ─────────────────────────────────────────────────────────────
# Helper widgets
# ─────────────────────────────────────────────────────────────

class _StatusBadge(ctk.CTkFrame):
    _COLORS = {
        "connected"   : (_GREEN,  "#14532d"),
        "disconnected": (_RED,    "#450a0a"),
        "connecting"  : (_YELLOW, "#422006"),
    }

    def __init__(self, master, label: str, status: str):
        super().__init__(master, corner_radius=6, width=124, height=28)
        self.pack_propagate(False)
        self._label_text = label
        self._dot = ctk.CTkLabel(self, text="●", font=ctk.CTkFont(size=10))
        self._dot.pack(side="left", padx=(8, 2))
        self._lbl = ctk.CTkLabel(self, font=ctk.CTkFont(size=11))
        self._lbl.pack(side="left", padx=(0, 8))
        self.set_status(status)

    def set_status(self, status: str):
        fg, bg = self._COLORS.get(status, (_MUTED, _CARD))
        self.configure(fg_color=bg)
        self._dot.configure(text_color=fg)
        self._lbl.configure(text=self._label_text, text_color=fg)


class _StyledTree(ctk.CTkFrame):
    def __init__(self, master, columns: tuple):
        super().__init__(master, fg_color=_DARK)
        style = ttk.Style()
        style.theme_use("default")
        style.configure("IB.Treeview", background=_CARD, foreground=_TEXT,
                        fieldbackground=_CARD, rowheight=26, font=("Segoe UI", 11))
        style.configure("IB.Treeview.Heading", background="#0f172a",
                        foreground=_MUTED, font=("Segoe UI", 11, "bold"), relief="flat")
        style.map("IB.Treeview", background=[("selected", "#1e3a5f")])

        self._tree = ttk.Treeview(self, columns=columns, show="headings",
                                  style="IB.Treeview")
        for col in columns:
            self._tree.heading(col, text=col)
            self._tree.column(col, width=100, anchor="center", minwidth=60)

        self._tree.tag_configure("WIN",      foreground=_GREEN)
        self._tree.tag_configure("LOSS",     foreground=_RED)
        self._tree.tag_configure("CALL_TAG", foreground="#86efac")
        self._tree.tag_configure("PUT_TAG",  foreground="#fca5a5")

        vsb = ttk.Scrollbar(self, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._tree.pack(side="left", fill="both", expand=True)

    def insert(self, *values, tag: str = ""):
        self._tree.insert("", 0, values=values, tags=(tag,) if tag else ())
        children = self._tree.get_children()
        if len(children) > 500:
            self._tree.delete(children[-1])
