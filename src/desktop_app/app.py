"""TrustGap desktop application."""

import json
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from src.desktop_app.analysis_service import analyze_email_file
from src.desktop_app.theme import (
    APP_NAME,
    APP_SUBTITLE,
    COLORS,
    RISK_COLORS
)
from src.store.db import Store


class TrustGapApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title(f"{APP_NAME} | {APP_SUBTITLE}")

        self.geometry("1100x600")
        self.minsize(900, 520)
        self.state("zoomed")

        self.configure(
            fg_color=COLORS["background"]
        )

        self.store = Store()

        self.selected_file = None
        self.current_result = None

        self.domain_var = tk.BooleanVar(value=True)

        self.nav = {}

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_workspace()

        self.protocol(
            "WM_DELETE_WINDOW",
            self._close
        )

        self.show_page("Dashboard")

    # ==========================================
    # SIDEBAR
    # ==========================================

    def _build_sidebar(self):

        side = ctk.CTkFrame(
            self,
            width=235,
            corner_radius=0,
            fg_color=COLORS["sidebar"]
        )

        side.grid(
            row=0,
            column=0,
            sticky="nsew"
        )

        side.grid_propagate(False)

        logo = ctk.CTkFrame(
            side,
            fg_color="transparent"
        )

        logo.pack(
            fill="x",
            padx=22,
            pady=(30, 3)
        )

        ctk.CTkLabel(
            logo,
            text="T",
            text_color=COLORS["primary"],
            font=ctk.CTkFont(
                size=35,
                weight="bold"
            )
        ).pack(side="left")

        ctk.CTkLabel(
            logo,
            text="RUSTGAP",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=22,
                weight="bold"
            )
        ).pack(side="left")

        ctk.CTkLabel(
            side,
            text="EMAIL SECURITY INTELLIGENCE",
            text_color=COLORS["dim"],
            font=ctk.CTkFont(
                size=9,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=24,
            pady=(0, 35)
        )

        ctk.CTkLabel(
            side,
            text="WORKSPACE",
            text_color=COLORS["dim"],
            font=ctk.CTkFont(
                size=10,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=22,
            pady=(0, 10)
        )

        pages = [
            ("Dashboard", "▦"),
            ("Analyze Email", "⌕"),
            ("History", "◷"),
            ("Reports", "▤"),
            ("Settings", "⚙")
        ]

        for page, symbol in pages:

            btn = ctk.CTkButton(
                side,
                text=f"   {symbol}     {page}",
                anchor="w",
                height=45,
                corner_radius=10,
                fg_color="transparent",
                hover_color=COLORS["card_hover"],
                text_color=COLORS["muted"],
                font=ctk.CTkFont(size=13),
                command=lambda p=page: self.show_page(p)
            )

            btn.pack(
                fill="x",
                padx=13,
                pady=4
            )

            self.nav[page] = btn

        ctk.CTkFrame(
            side,
            height=1,
            fg_color=COLORS["border"]
        ).pack(
            fill="x",
            padx=18,
            pady=(30, 18)
        )

        ctk.CTkLabel(
            side,
            text="●  LOCAL WORKSPACE READY",
            text_color=COLORS["success"],
            font=ctk.CTkFont(
                size=9,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=19
        )

        ctk.CTkLabel(
            side,
            text="TRUSTGAP  •  F1–F9 + ML",
            text_color=COLORS["dim"],
            font=ctk.CTkFont(size=9)
        ).pack(
            side="bottom",
            pady=20
        )

    # ==========================================
    # MAIN WORKSPACE
    # ==========================================

    def _build_workspace(self):

        work = ctk.CTkFrame(
            self,
            fg_color=COLORS["background"],
            corner_radius=0
        )

        work.grid(
            row=0,
            column=1,
            sticky="nsew"
        )

        work.grid_columnconfigure(0, weight=1)
        work.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(
            work,
            fg_color=COLORS["background"],
            corner_radius=0
        )

        header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=30,
            pady=(14, 3)
        )

        header.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            header,
            text="Dashboard",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=25,
                weight="bold"
            )
        )

        self.title_label.grid(
            row=0,
            column=0,
            sticky="w",
            pady=10
        )

        ctk.CTkLabel(
            header,
            text="●  SYSTEM ONLINE",
            text_color=COLORS["primary"],
            font=ctk.CTkFont(
                size=10,
                weight="bold"
            )
        ).grid(
            row=0,
            column=1
        )

        self.page = ctk.CTkScrollableFrame(
            work,
            fg_color=COLORS["background"],
            corner_radius=0,
            scrollbar_button_color=COLORS["border"],
            scrollbar_button_hover_color=COLORS["primary"]
        )

        self.page.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=28,
            pady=(5, 20)
        )

    # ==========================================
    # NAVIGATION
    # ==========================================

    def show_page(self, name):

        self.title_label.configure(text=name)

        for page, btn in self.nav.items():

            active = page == name

            btn.configure(
                fg_color=(
                    COLORS["card"]
                    if active else "transparent"
                ),
                text_color=(
                    COLORS["primary"]
                    if active else COLORS["muted"]
                ),
                border_width=1 if active else 0,
                border_color=(
                    COLORS["primary"]
                    if active else COLORS["sidebar"]
                )
            )

        for child in self.page.winfo_children():
            child.destroy()

        pages = {
            "Dashboard": self._dashboard,
            "Analyze Email": self._analyze,
            "Analysis Result": self._result,
            "History": self._history,
            "Reports": self._reports,
            "Settings": self._settings
        }

        pages.get(name, self._dashboard)()

    # ==========================================
    # COMMON COMPONENTS
    # ==========================================

    def _heading(self, title, subtitle):

        ctk.CTkLabel(
            self.page,
            text=title,
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=25,
                weight="bold"
            )
        ).pack(
            anchor="w",
            pady=(12, 4)
        )

        ctk.CTkLabel(
            self.page,
            text=subtitle,
            text_color=COLORS["muted"],
            font=ctk.CTkFont(size=12)
        ).pack(
            anchor="w",
            pady=(0, 20)
        )

    def _card(self, parent=None, accent=None):

        return ctk.CTkFrame(
            parent or self.page,
            fg_color=COLORS["card"],
            corner_radius=14,
            border_width=1,
            border_color=accent or COLORS["border"]
        )

    def _all_results(self):

        try:
            return self.store.list_results(limit=1000)

        except Exception:
            return []

    # ==========================================
    # DASHBOARD
    # ==========================================

    def _dashboard(self):

        self._heading(
            "Security Overview",
            "Monitor email scans and threat intelligence."
        )

        rows = self._all_results()

        counts = {
            risk: sum(
                1 for r in rows
                if (r.get("ml") or {}).get("risk_level") == risk
            )
            for risk in ("High", "Medium", "Low")
        }

        stats = ctk.CTkFrame(
            self.page,
            fg_color="transparent"
        )

        stats.pack(fill="x")

        for i in range(4):
            stats.grid_columnconfigure(i, weight=1)

        self._stat(
            stats,
            "EMAILS ANALYZED",
            len(rows),
            "Saved scans",
            COLORS["primary"],
            0
        )

        self._stat(
            stats,
            "HIGH RISK",
            counts["High"],
            "Review immediately",
            COLORS["danger"],
            1
        )

        self._stat(
            stats,
            "MEDIUM RISK",
            counts["Medium"],
            "Needs review",
            COLORS["warning"],
            2
        )

        self._stat(
            stats,
            "LOW RISK",
            counts["Low"],
            "Lower model score",
            COLORS["success"],
            3
        )

        banner = self._card(
            accent=COLORS["primary"]
        )

        banner.pack(
            fill="x",
            padx=5,
            pady=22
        )

        ctk.CTkLabel(
            banner,
            text="INTELLIGENT EMAIL PROTECTION",
            text_color=COLORS["primary"],
            font=ctk.CTkFont(
                size=10,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=23,
            pady=(22, 6)
        )

        ctk.CTkLabel(
            banner,
            text="Stay Ahead of Email Threats.",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=26,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=23
        )

        ctk.CTkLabel(
            banner,
            text=(
                "Analyze sender identity, authentication, "
                "behaviour, domains and ML risk."
            ),
            text_color=COLORS["muted"],
            font=ctk.CTkFont(size=12)
        ).pack(
            anchor="w",
            padx=23,
            pady=8
        )

        ctk.CTkButton(
            banner,
            text="ANALYZE AN EMAIL  →",
            height=42,
            width=205,
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color="#061018",
            font=ctk.CTkFont(
                size=12,
                weight="bold"
            ),
            command=lambda: self.show_page("Analyze Email")
        ).pack(
            anchor="w",
            padx=23,
            pady=(8, 22)
        )

        recent = self._card()

        recent.pack(
            fill="x",
            padx=5,
            pady=(0, 12)
        )

        ctk.CTkLabel(
            recent,
            text="Recent Activity",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=16,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=18,
            pady=(16, 8)
        )

        if not rows:

            ctk.CTkLabel(
                recent,
                text="No scans yet. Upload an .eml file to begin.",
                text_color=COLORS["muted"]
            ).pack(
                anchor="w",
                padx=18,
                pady=(5, 18)
            )

        else:

            for item in rows[:5]:

                ml = item.get("ml") or {}

                risk = ml.get("risk_level", "Unknown")

                line = ctk.CTkFrame(
                    recent,
                    fg_color="transparent"
                )

                line.pack(
                    fill="x",
                    padx=18,
                    pady=5
                )

                ctk.CTkLabel(
                    line,
                    text=item.get("sender_email") or "Unknown sender",
                    text_color=COLORS["text"],
                    font=ctk.CTkFont(size=11)
                ).pack(side="left")

                ctk.CTkLabel(
                    line,
                    text=(
                        f"{risk}  •  "
                        f"{float(ml.get('prediction_probability', 0))*100:.1f}%"
                    ),
                    text_color=RISK_COLORS.get(
                        risk,
                        COLORS["muted"]
                    ),
                    font=ctk.CTkFont(
                        size=11,
                        weight="bold"
                    )
                ).pack(side="right")

    def _stat(
        self,
        parent,
        title,
        value,
        subtitle,
        color,
        column
    ):

        card = self._card(parent)

        card.grid(
            row=0,
            column=column,
            sticky="nsew",
            padx=5,
            pady=5
        )

        ctk.CTkLabel(
            card,
            text=title,
            text_color=COLORS["muted"],
            font=ctk.CTkFont(
                size=10,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=15,
            pady=(15, 4)
        )

        ctk.CTkLabel(
            card,
            text=str(value),
            text_color=color,
            font=ctk.CTkFont(
                size=31,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=15
        )

        ctk.CTkLabel(
            card,
            text=subtitle,
            text_color=COLORS["dim"],
            font=ctk.CTkFont(size=10)
        ).pack(
            anchor="w",
            padx=15,
            pady=(3, 14)
        )

    # ==========================================
    # ANALYZE EMAIL
    # ==========================================

    def _analyze(self):

        self._heading(
            "Analyze Email",
            "Upload an .eml message for TrustGap analysis."
        )

        upload = self._card(
            accent=COLORS["primary"]
        )

        upload.pack(
            fill="x",
            padx=5,
            pady=8
        )

        ctk.CTkLabel(
            upload,
            text="◈",
            text_color=COLORS["primary"],
            font=ctk.CTkFont(size=46)
        ).pack(pady=(24, 4))

        ctk.CTkLabel(
            upload,
            text="Upload Email for Analysis",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=20,
                weight="bold"
            )
        ).pack(pady=4)

        ctk.CTkLabel(
            upload,
            text="Choose a message in .eml format",
            text_color=COLORS["muted"]
        ).pack(pady=4)

        ctk.CTkButton(
            upload,
            text="BROWSE EMAIL FILE",
            width=220,
            height=42,
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color="#061018",
            command=self._browse
        ).pack(
            pady=(18, 8)
        )

        self.file_label = ctk.CTkLabel(
            upload,
            text="No file selected",
            text_color=COLORS["dim"]
        )

        self.file_label.pack(
            pady=(2, 20)
        )

        options = self._card()

        options.pack(
            fill="x",
            padx=5,
            pady=12
        )

        ctk.CTkLabel(
            options,
            text="Analysis Options",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=15,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=18,
            pady=(15, 6)
        )

        ctk.CTkSwitch(
            options,
            text="Enable domain intelligence (DNS / RDAP)",
            variable=self.domain_var,
            progress_color=COLORS["primary"],
            text_color=COLORS["muted"]
        ).pack(
            anchor="w",
            padx=18,
            pady=(5, 15)
        )

        self.scan_button = ctk.CTkButton(
            self.page,
            text="START SECURITY ANALYSIS  →",
            height=46,
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color="#061018",
            font=ctk.CTkFont(
                size=13,
                weight="bold"
            ),
            command=self._start_scan
        )

        self.scan_button.pack(
            fill="x",
            padx=5,
            pady=(12, 7)
        )

        self.progress = ctk.CTkProgressBar(
            self.page,
            mode="indeterminate",
            progress_color=COLORS["primary"]
        )

        self.progress.pack(
            fill="x",
            padx=5,
            pady=7
        )

        self.progress.set(0)

        self.status = ctk.CTkLabel(
            self.page,
            text="Ready to scan.",
            text_color=COLORS["muted"]
        )

        self.status.pack(
            anchor="w",
            padx=8,
            pady=4
        )

    def _browse(self):

        path = filedialog.askopenfilename(
            title="Select email",
            filetypes=[
                ("Email files", "*.eml")
            ]
        )

        if path:

            self.selected_file = Path(path)

            self.file_label.configure(
                text=f"Selected: {self.selected_file.name}",
                text_color=COLORS["success"]
            )

    def _start_scan(self):

        if not self.selected_file:

            messagebox.showwarning(
                "Select email",
                "Please select an .eml file first."
            )

            return

        self.scan_button.configure(
            state="disabled",
            text="ANALYZING..."
        )

        self.progress.start()

        self.status.configure(
            text="Running TrustGap engine and ML model...",
            text_color=COLORS["primary"]
        )

        file_path = self.selected_file

        use_domain = bool(
            self.domain_var.get()
        )

        def worker():

            try:

                result = analyze_email_file(
                    file_path,
                    enable_domain=use_domain
                )

                self.after(
                    0,
                    lambda: self._scan_done(result)
                )

            except Exception as exc:

                error = str(exc)

                self.after(
                    0,
                    lambda: self._scan_failed(error)
                )

        threading.Thread(
            target=worker,
            daemon=True
        ).start()

    def _scan_done(self, result):

        self.progress.stop()

        self.scan_button.configure(
            state="normal",
            text="START SECURITY ANALYSIS  →"
        )

        self.current_result = result

        self.show_page("Analysis Result")

    def _scan_failed(self, error):

        self.progress.stop()

        self.scan_button.configure(
            state="normal",
            text="START SECURITY ANALYSIS  →"
        )

        self.status.configure(
            text="Analysis failed. See error details.",
            text_color=COLORS["danger"]
        )

        messagebox.showerror(
            "TrustGap analysis error",
            error
        )

    # ==========================================
    # ANALYSIS RESULTS
    # ==========================================

    def _result(self):

        result = self.current_result

        if not result:

            self._heading(
                "Analysis Result",
                "No result selected."
            )

            return

        ml = result.get("ml") or {}

        risk = ml.get(
            "risk_level",
            "Unknown"
        )

        color = RISK_COLORS.get(
            risk,
            COLORS["primary"]
        )

        score = float(
            ml.get("prediction_probability", 0)
        )

        self._heading(
            "Security Analysis Result",
            result.get("analysis_filename", "Email analysis")
        )

        verdict = self._card(
            accent=color
        )

        verdict.pack(
            fill="x",
            padx=5,
            pady=8
        )

        top = ctk.CTkFrame(
            verdict,
            fg_color="transparent"
        )

        top.pack(
            fill="x",
            padx=20,
            pady=(17, 5)
        )

        ctk.CTkLabel(
            top,
            text=f"{risk.upper()} RISK",
            text_color=color,
            font=ctk.CTkFont(
                size=13,
                weight="bold"
            )
        ).pack(side="left")

        ctk.CTkLabel(
            top,
            text=f"{score*100:.2f}% model score",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=19,
                weight="bold"
            )
        ).pack(side="right")

        ctk.CTkLabel(
            verdict,
            text=(
                f"Prediction: "
                f"{str(ml.get('prediction', 'unknown')).upper()}"
            ),
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=23,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=20,
            pady=5
        )

        bar = ctk.CTkProgressBar(
            verdict,
            progress_color=color,
            fg_color=COLORS["surface"]
        )

        bar.pack(
            fill="x",
            padx=20,
            pady=8
        )

        bar.set(
            max(0, min(1, score))
        )

        ctk.CTkLabel(
            verdict,
            text=ml.get(
                "note",
                "Model score is a decision-support signal."
            ),
            text_color=COLORS["muted"],
            wraplength=850,
            justify="left"
        ).pack(
            anchor="w",
            padx=20,
            pady=(5, 16)
        )

        # Email and engine information.

        details = self._card()

        details.pack(
            fill="x",
            padx=5,
            pady=8
        )

        ctk.CTkLabel(
            details,
            text="Email & Engine Intelligence",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=15,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=18,
            pady=(15, 8)
        )

        auth = result.get("authentication") or {}

        info = [
            (
                "Sender",
                result.get("sender_email") or "Unavailable"
            ),
            (
                "Subject",
                result.get("subject") or "(No subject)"
            ),
            (
                "Authentication",
                "  •  ".join(
                    f"{k.upper()}: {auth.get(k, 'unknown')}"
                    for k in ("spf", "dkim", "dmarc")
                )
            ),
            (
                "Known sender",
                "Yes" if result.get("known_sender")
                else "No / first-time"
            ),
            (
                "Domain",
                result.get("sender_domain") or "Unavailable"
            ),
            (
                "Domain age",
                f"{result.get('domain_age_days')} days"
                if result.get("domain_age_days") is not None
                else "Not available"
            ),
            (
                "Lookalike",
                self._lookalike_text(
                    result.get("lookalike")
                )
            )
        ]

        for label, value in info:

            row = ctk.CTkFrame(
                details,
                fg_color="transparent"
            )

            row.pack(
                fill="x",
                padx=18,
                pady=4
            )

            ctk.CTkLabel(
                row,
                text=label,
                width=135,
                anchor="w",
                text_color=COLORS["dim"]
            ).pack(side="left")

            ctk.CTkLabel(
                row,
                text=str(value),
                anchor="w",
                text_color=COLORS["text"],
                wraplength=760,
                justify="left"
            ).pack(
                side="left",
                fill="x",
                expand=True
            )

        ctk.CTkLabel(
            details,
            text=""
        ).pack(pady=3)

        # Detection signals.

        self._list_card(
            "Detected Signals",
            result.get("signals") or [
                "No extra signals returned."
            ]
        )

        # SHAP explanation.

        shap = result.get("shap") or {}

        contributions = shap.get(
            "feature_contributions"
        ) or []

        if contributions:

            card = self._card(
                accent=COLORS["purple"]
            )

            card.pack(
                fill="x",
                padx=5,
                pady=8
            )

            ctk.CTkLabel(
                card,
                text="SHAP Explainability",
                text_color=COLORS["text"],
                font=ctk.CTkFont(
                    size=15,
                    weight="bold"
                )
            ).pack(
                anchor="w",
                padx=18,
                pady=(15, 8)
            )

            for item in contributions:

                direction = item.get("direction", "")

                increases = (
                    direction == "increases_attack_score"
                )

                feature_color = (
                    COLORS["danger"]
                    if increases
                    else COLORS["success"]
                )

                row = ctk.CTkFrame(
                    card,
                    fg_color="transparent"
                )

                row.pack(
                    fill="x",
                    padx=18,
                    pady=4
                )

                ctk.CTkLabel(
                    row,
                    text=item.get("feature", ""),
                    text_color=COLORS["text"],
                    anchor="w"
                ).pack(
                    side="left",
                    fill="x",
                    expand=True
                )

                ctk.CTkLabel(
                    row,
                    text=f"{float(item.get('value', 0)):+.4f}",
                    text_color=feature_color,
                    font=ctk.CTkFont(weight="bold")
                ).pack(side="right")

            ctk.CTkLabel(
                card,
                text=(
                    "SHAP explains model contribution; "
                    "it does not prove malicious intent."
                ),
                text_color=COLORS["muted"],
                wraplength=850
            ).pack(
                anchor="w",
                padx=18,
                pady=(8, 15)
            )

        else:

            self._list_card(
                "Explainability",
                [
                    "SHAP unavailable: "
                    + str(
                        result.get("shap_unavailable_reason")
                        or "No explanation returned"
                    )
                ]
            )

        actions = ctk.CTkFrame(
            self.page,
            fg_color="transparent"
        )

        actions.pack(
            fill="x",
            padx=5,
            pady=14
        )

        ctk.CTkButton(
            actions,
            text="ANALYZE ANOTHER EMAIL",
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color="#061018",
            command=lambda: self.show_page("Analyze Email")
        ).pack(side="left")

        ctk.CTkButton(
            actions,
            text="VIEW HISTORY",
            fg_color=COLORS["surface"],
            hover_color=COLORS["card_hover"],
            command=lambda: self.show_page("History")
        ).pack(
            side="left",
            padx=10
        )

    def _lookalike_text(self, value):

        if not value:
            return "No lookalike match returned"

        if isinstance(value, dict):

            return (
                f"{value.get('observed_domain', '')} "
                f"resembles {value.get('trusted_domain', '')} "
                f"({value.get('similarity_score', 'n/a')}%)"
            )

        return str(value)

    def _list_card(self, title, items):

        card = self._card()

        card.pack(
            fill="x",
            padx=5,
            pady=8
        )

        ctk.CTkLabel(
            card,
            text=title,
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=15,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=18,
            pady=(14, 7)
        )

        for item in items:

            ctk.CTkLabel(
                card,
                text=f"•  {item}",
                text_color=COLORS["muted"],
                anchor="w",
                justify="left",
                wraplength=850
            ).pack(
                anchor="w",
                padx=18,
                pady=4
            )

        ctk.CTkLabel(
            card,
            text=""
        ).pack(pady=2)

    # ==========================================
    # HISTORY
    # ==========================================

    def _history(self):

        self._heading(
            "Analysis History",
            "Previously analyzed emails saved in SQLite."
        )

        rows = self._all_results()

        if not rows:

            self._list_card(
                "No scans yet",
                [
                    "Run your first .eml analysis to see history here."
                ]
            )

            return

        for item in rows:

            ml = item.get("ml") or {}

            risk = ml.get(
                "risk_level",
                "Unknown"
            )

            card = self._card()

            card.pack(
                fill="x",
                padx=5,
                pady=6
            )

            line = ctk.CTkFrame(
                card,
                fg_color="transparent"
            )

            line.pack(
                fill="x",
                padx=16,
                pady=(12, 5)
            )

            ctk.CTkLabel(
                line,
                text=item.get("sender_email") or "Unknown sender",
                text_color=COLORS["text"],
                font=ctk.CTkFont(
                    size=12,
                    weight="bold"
                )
            ).pack(side="left")

            ctk.CTkLabel(
                line,
                text=risk,
                text_color=RISK_COLORS.get(
                    risk,
                    COLORS["muted"]
                ),
                font=ctk.CTkFont(
                    weight="bold"
                )
            ).pack(side="right")

            ctk.CTkLabel(
                card,
                text=(
                    f"{item.get('subject') or '(No subject)'}"
                    f"  •  {item.get('created_at', '')}"
                ),
                text_color=COLORS["muted"],
                font=ctk.CTkFont(size=10)
            ).pack(
                anchor="w",
                padx=16,
                pady=(0, 12)
            )

    # ==========================================
    # REPORTS
    # ==========================================

    def _reports(self):

        self._heading(
            "Reports",
            "Summary of all saved scans."
        )

        rows = self._all_results()

        counts = {
            risk: sum(
                1 for item in rows
                if (item.get("ml") or {}).get("risk_level") == risk
            )
            for risk in ("High", "Medium", "Low")
        }

        card = self._card()

        card.pack(
            fill="x",
            padx=5,
            pady=8
        )

        ctk.CTkLabel(
            card,
            text="Scan Summary",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=16,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=18,
            pady=(16, 10)
        )

        report_items = [
            ("Total analyzed", len(rows), COLORS["primary"]),
            ("High risk", counts["High"], COLORS["danger"]),
            ("Medium risk", counts["Medium"], COLORS["warning"]),
            ("Low risk", counts["Low"], COLORS["success"])
        ]

        for label, value, color in report_items:

            line = ctk.CTkFrame(
                card,
                fg_color="transparent"
            )

            line.pack(
                fill="x",
                padx=18,
                pady=5
            )

            ctk.CTkLabel(
                line,
                text=label,
                text_color=COLORS["muted"]
            ).pack(side="left")

            ctk.CTkLabel(
                line,
                text=str(value),
                text_color=color,
                font=ctk.CTkFont(
                    weight="bold"
                )
            ).pack(side="right")

        ctk.CTkButton(
            card,
            text="EXPORT REPORT AS JSON",
            fg_color=COLORS["primary"],
            hover_color=COLORS["primary_hover"],
            text_color="#061018",
            command=self._export_report
        ).pack(
            anchor="w",
            padx=18,
            pady=(15, 18)
        )

    def _export_report(self):

        rows = self._all_results()

        if not rows:

            messagebox.showinfo(
                "No report",
                "There are no saved scans to export."
            )

            return

        path = filedialog.asksaveasfilename(
            title="Save TrustGap report",
            defaultextension=".json",
            filetypes=[
                ("JSON report", "*.json")
            ]
        )

        if path:

            with open(
                path,
                "w",
                encoding="utf-8"
            ) as handle:

                json.dump(
                    rows,
                    handle,
                    indent=2,
                    ensure_ascii=False
                )

            messagebox.showinfo(
                "Export complete",
                f"Report saved to:\n{path}"
            )

    # ==========================================
    # SETTINGS
    # ==========================================

    def _settings(self):

        self._heading(
            "Settings",
            "Application and model configuration."
        )

        card = self._card()

        card.pack(
            fill="x",
            padx=5,
            pady=8
        )

        ctk.CTkLabel(
            card,
            text="Analysis Preferences",
            text_color=COLORS["text"],
            font=ctk.CTkFont(
                size=16,
                weight="bold"
            )
        ).pack(
            anchor="w",
            padx=18,
            pady=(16, 8)
        )

        ctk.CTkSwitch(
            card,
            text="Enable DNS / RDAP domain intelligence by default",
            variable=self.domain_var,
            progress_color=COLORS["primary"],
            text_color=COLORS["muted"]
        ).pack(
            anchor="w",
            padx=18,
            pady=8
        )

        ctk.CTkLabel(
            card,
            text=(
                "Model: models/best_model.joblib\n"
                "Calibration: not calibrated\n"
                "Risk display bands: Low < 30%, "
                "Medium 30–70%, High ≥ 70%"
            ),
            text_color=COLORS["dim"],
            justify="left"
        ).pack(
            anchor="w",
            padx=18,
            pady=(12, 18)
        )

    # ==========================================
    # CLOSE APP
    # ==========================================

    def _close(self):

        try:
            self.store.close()

        finally:
            self.destroy()