"""
The quietOS window. This is the main way to control quietOS: no console, no commands to type.

Black background, one teal accent. Pages: Status, Mode, Tweaks, Defender, Updates, Hardware, Restore.
A live log is always visible on the right. All work runs on a background thread; the window only reads a queue.
"""
import queue
import subprocess
import threading
import time
from tkinter import messagebox

import customtkinter as ctk

from . import APP_NAME, APP_VERSION, defender, paths, tweaks, updates
from .cli import FileLogger
from .engine import Engine
from .tweaks import BY_ID, DEFAULT_MODE, MODE_BLURB, MODES, TWEAKS

BG, PANEL, CARD, CARD2 = "#0b0d0f", "#12161a", "#171c21", "#1d242b"
TEAL, TEAL_DK, TEXT, MUTED = "#22c79a", "#1c8f72", "#eceff2", "#8e95a0"
WARN, ERR, BANNER = "#e5b94e", "#e5594e", "#2b2410"
TAGS = {"info": "#7aa2f7", "ok": TEAL, "warn": WARN, "err": ERR, "dim": MUTED, "out": TEXT}
EVIDENCE = {"documented": ("documented", TEAL), "claimed": ("claimed, unmeasured", WARN),
            "preference": ("preference", MUTED), "reasoned": ("reasoned", "#b39ddb")}
REVERSE = {"reversible": "undo: instant", "restart": "undo: restart", "reinstall": "undo: reinstall", "hard": "undo: hard"}
SLOGAN = "The quieter we become, the more we perform."

MODE_TAGLINE = {"normal": "Just the look", "optimized": "Clean and quiet", "gaming": "Recommended", "extreme": "Everything off"}
MODE_POINTS = {
    "normal": ["Black theme and wallpaper", "Nothing else changes"],
    "optimized": ["Privacy and ad policies", "Safe app removal", "quietOS Power Plan", "Defender stays on"],
    "gaming": ["Edge, OneDrive, Outlook, Teams out", "Defender removed (toggle)", "Updates paused (you control)",
               "quietOS Ultra and NVIDIA profile"],
    "extreme": ["Everything in Gaming", "Service-host split off", "Search and SysMain off", "Maximum process reduction"],
}
UPDATE_TEXT = {
    "Normal": "Windows decides when to update, as usual.",
    "Notify only": "Windows tells you about updates but never downloads or installs on its own.",
    "Paused": "Updates are paused and the Windows Update page is hidden. Use the update window below to install patches.",
}


def font(size=13, weight="normal"):
    return ctk.CTkFont(family="Segoe UI", size=size, weight=weight)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("1320x800")
        self.minsize(1120, 700)
        self.configure(fg_color=BG)
        try:
            ico = paths.res("theme", "quietOS.ico")
            if ico.exists():
                self.after(250, lambda: self.iconbitmap(str(ico)))
        except Exception:
            pass
        self.q = queue.Queue()
        self.busy = False
        self.flog = FileLogger()
        self.engine = Engine(log=self._log_from_thread, progress=lambda f: self.q.put(("progress", f)))
        self.engine.on_startup()
        self.pages, self.nav = {}, {}
        self.tweak_switches, self.tweak_groups = {}, []
        self.mode_cards = {}
        self._sel_mode, self._sel_dirty = None, False
        self._build()
        self.show("Status")
        self.after(80, self._poll)
        self._log(f"{APP_NAME} {APP_VERSION} ready.", "info")
        if not self.engine.system.is_admin():
            self._log("Not running as administrator: changes will fail. Right-click quietOS and choose Run as administrator.", "warn")
        self.refresh_all()

    # ------------------------------------------------------------------ plumbing
    def _log_from_thread(self, msg, tag="out"):
        self.flog(msg, tag)
        self.q.put(("log", msg, tag))

    def _log(self, msg, tag="out"):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n", tag)
        self.log_box.configure(state="disabled")
        self.log_box.see("end")

    def _poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                if item[0] == "log":
                    self._log(item[1], item[2])
                elif item[0] == "progress":
                    self.progress.set(item[1])
                elif item[0] == "done":
                    self.busy = False
                    self.progress.set(0)
                    if item[1]:
                        item[1](item[2])
                    self.refresh_all()
        except queue.Empty:
            pass
        self.after(80, self._poll)

    def run_bg(self, fn, on_done=None):
        if self.busy:
            messagebox.showinfo(APP_NAME, "Something is already running. Wait for it to finish.")
            return
        self.busy = True

        def work():
            try:
                res = fn()
            except Exception as e:                       # keep the window alive
                self._log_from_thread(f"error: {e}", "err")
                res = None
            self.q.put(("done", on_done, res))
        threading.Thread(target=work, daemon=True).start()

    def ask_restart(self):
        if messagebox.askyesno(APP_NAME, "Restart now to finish applying changes?"):
            subprocess.run(["shutdown", "/r", "/t", "10"], creationflags=0x08000000)

    # ------------------------------------------------------------------ building blocks
    def _build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=0, width=210)
        side.grid(row=0, column=0, sticky="ns")
        side.grid_propagate(False)
        head = ctk.CTkFrame(side, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(24, 0))
        ctk.CTkLabel(head, text="quiet", font=font(28), text_color=TEXT).pack(side="left")
        ctk.CTkLabel(head, text="OS", font=font(28, "bold"), text_color=TEAL).pack(side="left")
        ctk.CTkLabel(side, text=f"version {APP_VERSION}", font=font(11), text_color=MUTED, anchor="w").pack(fill="x", padx=22, pady=(0, 18))
        for name in ("Status", "Mode", "Tweaks", "Defender", "Updates", "Hardware", "Restore"):
            b = ctk.CTkButton(side, text="   " + name, anchor="w", height=40, corner_radius=8, fg_color="transparent",
                              hover_color=CARD, text_color=TEXT, font=font(14), command=lambda n=name: self.show(n))
            b.pack(fill="x", padx=12, pady=2)
            self.nav[name] = b
        ctk.CTkLabel(side, text=SLOGAN, font=font(11), text_color=MUTED, wraplength=170, justify="left",
                     anchor="w").pack(side="bottom", fill="x", padx=22, pady=20)

        self.content = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        logf = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=0, width=360)
        logf.grid(row=0, column=2, sticky="ns")
        logf.grid_propagate(False)
        ctk.CTkLabel(logf, text="What's happening", font=font(15, "bold"), text_color=TEXT, anchor="w").pack(
            fill="x", padx=18, pady=(22, 8))
        self.log_box = ctk.CTkTextbox(logf, fg_color=BG, text_color=TEXT, font=ctk.CTkFont(family="Consolas", size=12),
                                      wrap="word", corner_radius=10)
        self.log_box.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        for tag, color in TAGS.items():
            self.log_box.tag_config(tag, foreground=color)
        self.log_box.configure(state="disabled")
        self.progress = ctk.CTkProgressBar(logf, progress_color=TEAL, fg_color=CARD, height=8)
        self.progress.pack(fill="x", padx=14, pady=(0, 18))
        self.progress.set(0)

        for build in (self._page_status, self._page_mode, self._page_tweaks, self._page_defender,
                      self._page_updates, self._page_hardware, self._page_restore):
            build()

    def _new_page(self, name, title, subtitle=""):
        f = ctk.CTkFrame(self.content, fg_color=BG, corner_radius=0)
        f.grid(row=0, column=0, sticky="nsew")
        f.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(f, text=title, font=font(26, "bold"), text_color=TEXT, anchor="w").pack(fill="x", padx=30, pady=(28, 2))
        if subtitle:
            ctk.CTkLabel(f, text=subtitle, font=font(13), text_color=MUTED, anchor="w", justify="left",
                         wraplength=680).pack(fill="x", padx=30, pady=(0, 14))
        self.pages[name] = f
        f.grid_remove()
        return f

    def card(self, parent, pad=(30, 30), fill="x", **kw):
        c = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=14, **kw)
        c.pack(fill=fill, padx=pad, pady=6)
        return c

    def button(self, parent, text, cmd, primary=False, danger=False, width=160):
        color = ERR if danger else (TEAL if primary else CARD2)
        return ctk.CTkButton(parent, text=text, command=cmd, width=width, height=38, corner_radius=9, font=font(13, "bold"),
                             fg_color=color, hover_color=TEAL_DK if primary else "#2a333b",
                             text_color="#06120e" if primary else TEXT)

    def chip(self, parent, text, color=TEAL):
        return ctk.CTkLabel(parent, text=" " + text + " ", font=font(10, "bold"), text_color=color, fg_color=CARD2, corner_radius=6)

    def tile(self, parent, caption, col):
        t = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=14)
        t.grid(row=0, column=col, sticky="nsew", padx=6, pady=4)
        ctk.CTkLabel(t, text=caption.upper(), font=font(10, "bold"), text_color=MUTED, anchor="w").pack(fill="x", padx=16, pady=(14, 0))
        value = ctk.CTkLabel(t, text="-", font=font(22, "bold"), text_color=TEXT, anchor="w")
        value.pack(fill="x", padx=16)
        sub = ctk.CTkLabel(t, text="", font=font(11), text_color=MUTED, anchor="w", justify="left", wraplength=190)
        sub.pack(fill="x", padx=16, pady=(0, 14))
        return value, sub

    def show(self, name):
        for n, f in self.pages.items():
            f.grid_remove() if n != name else f.grid()
        for n, b in self.nav.items():
            b.configure(fg_color=CARD if n == name else "transparent", text_color=TEAL if n == name else TEXT)

    # ------------------------------------------------------------------ Status
    def _page_status(self):
        p = self._new_page("Status", "Status", "What quietOS has done on this PC.")
        self.banner_holder = ctk.CTkFrame(p, fg_color="transparent")
        self.banner_holder.pack(fill="x")
        self.banner = ctk.CTkFrame(self.banner_holder, fg_color=BANNER, corner_radius=12)
        brow = ctk.CTkFrame(self.banner, fg_color="transparent")
        brow.pack(fill="x", padx=16, pady=12)
        ctk.CTkLabel(brow, text="Restart required to finish the last change.", font=font(13, "bold"), text_color=WARN).pack(side="left")
        self.button(brow, "Restart now", self.ask_restart, width=130).pack(side="right")

        row = ctk.CTkFrame(p, fg_color="transparent")
        row.pack(fill="x", padx=24)
        for c in range(3):
            row.grid_columnconfigure(c, weight=1, uniform="stat")
        self.t_mode = self.tile(row, "Mode", 0)
        self.t_def = self.tile(row, "Windows Defender", 1)
        self.t_upd = self.tile(row, "Windows Update", 2)

        c = self.card(p)
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 0))
        ctk.CTkLabel(top, text="Before and after", font=font(16, "bold"), text_color=TEXT).pack(side="left")
        self.button(top, "Measure now", self.measure_now, width=130).pack(side="right")
        self.cmp_row = ctk.CTkFrame(c, fg_color="transparent")
        self.cmp_row.pack(fill="x", padx=12, pady=(6, 0))
        for k in range(3):
            self.cmp_row.grid_columnconfigure(k, weight=1, uniform="cmp")
        self.cmp_tiles = [self._cmp_tile(self.cmp_row, i) for i in range(3)]
        self.cmp_note = ctk.CTkLabel(c, text="", font=font(11), text_color=MUTED, anchor="w", justify="left", wraplength=700)
        self.cmp_note.pack(fill="x", padx=18, pady=(4, 14))

        self.st_summary = ctk.CTkLabel(self.card(p), text="", font=ctk.CTkFont(family="Consolas", size=12), text_color=MUTED,
                                       anchor="w", justify="left", wraplength=700)
        self.st_summary.pack(fill="x", padx=18, pady=14)

    def _cmp_tile(self, parent, col):
        f = ctk.CTkFrame(parent, fg_color=CARD2, corner_radius=12)
        f.grid(row=0, column=col, sticky="nsew", padx=6, pady=6)
        name = ctk.CTkLabel(f, text="", font=font(11), text_color=MUTED, anchor="w")
        name.pack(fill="x", padx=14, pady=(12, 0))
        big = ctk.CTkLabel(f, text="-", font=font(24, "bold"), text_color=TEXT, anchor="w")
        big.pack(fill="x", padx=14)
        small = ctk.CTkLabel(f, text="", font=font(11), text_color=MUTED, anchor="w")
        small.pack(fill="x", padx=14, pady=(0, 12))
        return name, big, small

    def measure_now(self):
        self.run_bg(self.engine.capture_after, lambda r: self._log("Measured current state.", "ok"))

    # ------------------------------------------------------------------ Mode
    def _page_mode(self):
        p = self._new_page("Mode", "Mode", "Choose how far quietOS goes. Switching undoes what no longer belongs and applies the rest.")
        grid = ctk.CTkFrame(p, fg_color="transparent")
        grid.pack(fill="x", padx=24)
        grid.grid_columnconfigure(0, weight=1, uniform="mc")
        grid.grid_columnconfigure(1, weight=1, uniform="mc")
        for i, m in enumerate(MODES):
            card = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=14, border_width=2, border_color=CARD)
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=16, pady=(14, 0))
            ctk.CTkLabel(top, text=m.capitalize(), font=font(19, "bold"), text_color=TEXT).pack(side="left")
            active = self.chip(top, "ACTIVE")
            self.mode_cards[m] = {"card": card, "active": active}
            ctk.CTkLabel(card, text=MODE_TAGLINE[m], font=font(12, "bold"), text_color=TEAL if m == DEFAULT_MODE else MUTED,
                         anchor="w").pack(fill="x", padx=16)
            ctk.CTkLabel(card, text="\n".join("•  " + x for x in MODE_POINTS[m]), font=font(12), text_color=MUTED, anchor="w",
                         justify="left").pack(fill="x", padx=16, pady=(8, 8))
            self.button(card, "Select", lambda mm=m: self.select_mode(mm), width=100).pack(anchor="w", padx=16, pady=(0, 14))
            card.bind("<Button-1>", lambda e, mm=m: self.select_mode(mm))
        c = self.card(p)
        self.mode_blurb = ctk.CTkLabel(c, text="", font=font(13), text_color=TEXT, anchor="w", justify="left", wraplength=700)
        self.mode_blurb.pack(fill="x", padx=18, pady=(16, 4))
        self.mode_plan = ctk.CTkLabel(c, text="", font=font(12), text_color=MUTED, anchor="w", justify="left", wraplength=700)
        self.mode_plan.pack(fill="x", padx=18, pady=(0, 10))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 16))
        self.button(row, "Apply mode", self.apply_mode, primary=True).pack(side="left", padx=4)
        self.button(row, "Preview only", lambda: self.apply_mode(dry=True)).pack(side="left", padx=4)
        self.button(row, "Reset my tweak choices", self.reset_choices, width=200).pack(side="left", padx=4)

    def selected_mode(self):
        return self._sel_mode or self.engine.state.data["mode"] or DEFAULT_MODE

    def select_mode(self, m):
        self._sel_mode, self._sel_dirty = m, True
        self._paint_cards()
        self.refresh_mode_plan()

    def _paint_cards(self):
        current = self.engine.state.data["mode"]
        sel = self.selected_mode()
        for m, parts in self.mode_cards.items():
            parts["card"].configure(border_color=TEAL if m == sel else CARD)
            if m == current:
                parts["active"].pack(side="right")
            else:
                parts["active"].pack_forget()

    def refresh_mode_plan(self):
        m = self.selected_mode()
        self.mode_blurb.configure(text=f"{m.capitalize()}: {MODE_BLURB[m]}")
        a, r, _ = self.engine.plan(m)
        d = self.engine.desired_setting("defender", m)
        u = self.engine.desired_setting("updates", m)
        self.mode_plan.configure(text=f"Will apply {len(a)} tweak(s) and undo {len(r)}.   Defender: {d}.   Updates: {u}.")

    def reset_choices(self):
        sel = self.engine.selection()
        sel["include"], sel["exclude"], sel["force"] = [], [], []
        self.engine.state.data["settings"] = {"defender": None, "updates": None}
        self.engine.state.save()
        self.refresh_all()

    def apply_mode(self, dry=False):
        mode = self.selected_mode()
        if not dry:
            extra = ""
            if self.engine.desired_setting("defender", mode) == "removed" and self.engine.state.data["defender"]["state"] != "removed":
                extra = "\n\nThis mode removes Windows Defender. Tamper Protection must be off first."
            if not messagebox.askyesno(APP_NAME, f"Apply {mode.capitalize()} mode?{extra}"):
                return

        def done(summary):
            self._sel_dirty = False
            if summary and not dry and (summary["restart"] or self.engine.state.data["defender"].get("pending_restart")):
                self.ask_restart()
        self.run_bg(lambda: self.engine.apply_mode(mode, dry=dry), done)

    # ------------------------------------------------------------------ Tweaks
    def _page_tweaks(self):
        p = self._new_page("Tweaks", "Tweaks", "Everything quietOS can change. Switches start from the current mode; flip any to customise, then press Apply.")
        bar = ctk.CTkFrame(p, fg_color="transparent")
        bar.pack(fill="x", padx=30, pady=(0, 8))
        self.search = ctk.CTkEntry(bar, placeholder_text="Search tweaks", width=300, height=36, fg_color=CARD, border_color=CARD2,
                                   text_color=TEXT, font=font(13))
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda e: self._filter_tweaks())
        self.tweak_count = ctk.CTkLabel(bar, text="", font=font(12), text_color=MUTED)
        self.tweak_count.pack(side="left", padx=14)
        self.button(bar, "Apply tweak changes", self.apply_current, primary=True, width=190).pack(side="right")
        self.tweak_scroll = ctk.CTkScrollableFrame(p, fg_color=BG, corner_radius=0)
        self.tweak_scroll.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        cats = {}
        for t in TWEAKS:
            cats.setdefault(t["category"], []).append(t)
        for cat in sorted(cats):
            header = ctk.CTkLabel(self.tweak_scroll, text=cat.upper(), font=font(11, "bold"), text_color=MUTED, anchor="w")
            rows = [(t["id"], self._tweak_row(self.tweak_scroll, t), (t["name"] + " " + t["desc"] + " " + t["category"]).lower())
                    for t in cats[cat]]
            self.tweak_groups.append((header, rows))
        self._filter_tweaks()

    def _tweak_row(self, parent, t):
        c = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12)
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 0))
        sw = ctk.CTkSwitch(top, text=t["name"], font=font(13, "bold"), progress_color=TEAL, text_color=TEXT,
                           command=lambda tid=t["id"]: self._tweak_toggled(tid))
        sw.pack(side="left")
        self.tweak_switches[t["id"]] = sw
        label, color = EVIDENCE.get(t["evidence"], (t["evidence"], MUTED))
        tail = f"{label}   |   {REVERSE.get(t['reversible'], '')}" + ("   |   restart" if t.get("restart") else "")
        ctk.CTkLabel(top, text=tail, font=font(10), text_color=color).pack(side="right")
        ctk.CTkLabel(c, text=t["desc"], font=font(11), text_color=MUTED, anchor="w", justify="left", wraplength=620).pack(
            fill="x", padx=(56, 14), pady=(0, 10))
        return c

    def _filter_tweaks(self):
        q = (self.search.get() or "").strip().lower()
        for header, rows in self.tweak_groups:
            header.pack_forget()
            for _, row, _ in rows:
                row.pack_forget()
        for header, rows in self.tweak_groups:
            hits = [r for r in rows if not q or q in r[2]]
            if hits:
                header.pack(fill="x", padx=14, pady=(14, 2))
                for _, row, _ in hits:
                    row.pack(fill="x", padx=8, pady=3)
        self._update_tweak_count()

    def _update_tweak_count(self):
        on = sum(1 for sw in self.tweak_switches.values() if sw.get())
        self.tweak_count.configure(text=f"{on} of {len(self.tweak_switches)} switched on")

    def _tweak_toggled(self, tid):
        mode = self.engine.state.data["mode"] or DEFAULT_MODE
        in_mode = tweaks.in_mode(BY_ID[tid], mode)
        sel = self.engine.selection()
        inc, exc = set(sel["include"]), set(sel["exclude"])
        if self.tweak_switches[tid].get():
            exc.discard(tid)
            if not in_mode:
                inc.add(tid)
        else:
            inc.discard(tid)
            if in_mode:
                exc.add(tid)
        sel["include"], sel["exclude"] = sorted(inc), sorted(exc)
        self.engine.state.save()
        self._update_tweak_count()

    def apply_current(self):
        mode = self.engine.state.data["mode"] or DEFAULT_MODE
        self.run_bg(lambda: self.engine.apply_mode(mode),
                    lambda s: self.ask_restart() if s and s["restart"] else None)

    def refresh_tweaks(self):
        mode = self.engine.state.data["mode"] or DEFAULT_MODE
        want = tweaks.effective_ids(mode, self.engine.selection())
        for tid, sw in self.tweak_switches.items():
            (sw.select if tid in want else sw.deselect)()
        self._update_tweak_count()

    # ------------------------------------------------------------------ Defender
    def _page_defender(self):
        p = self._new_page("Defender", "Windows Defender",
                           "Removed in Gaming and Extreme. Toggle it here at any time. Removed means no processes and no tray icon.")
        c = self.card(p)
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(18, 4))
        self.def_big = ctk.CTkLabel(top, text="", font=font(22, "bold"), text_color=TEXT)
        self.def_big.pack(side="left")
        self.def_pending = self.chip(top, "RESTART PENDING", WARN)
        self.def_sub = ctk.CTkLabel(c, text="", font=font(12), text_color=MUTED, anchor="w", justify="left", wraplength=700)
        self.def_sub.pack(fill="x", padx=18, pady=(0, 6))
        self.def_warn = ctk.CTkLabel(c, text="", font=font(12, "bold"), text_color=WARN, anchor="w", justify="left", wraplength=700)
        self.def_warn.pack(fill="x", padx=18, pady=(0, 6))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(4, 18))
        self.button(row, "Remove Defender", lambda: self.toggle_defender("removed"), danger=True).pack(side="left", padx=4)
        self.button(row, "Restore Defender", lambda: self.toggle_defender("present"), primary=True).pack(side="left", padx=4)

        steps = ctk.CTkFrame(p, fg_color="transparent")
        steps.pack(fill="x", padx=24)
        for k in range(3):
            steps.grid_columnconfigure(k, weight=1, uniform="step")
        for i, (title, body) in enumerate((
                ("1  Turn off Tamper Protection", "Windows Security > Virus and threat protection > Manage settings. A program cannot do this for you."),
                ("2  Use the buttons above", "Both directions need a restart. quietOS asks when it is done."),
                ("3  Check the result", "Removed: no MsMpEng.exe, no shield in the tray. After restoring, review Windows Security settings."))):
            s = ctk.CTkFrame(steps, fg_color=CARD, corner_radius=14)
            s.grid(row=0, column=i, sticky="nsew", padx=6, pady=6)
            ctk.CTkLabel(s, text=title, font=font(13, "bold"), text_color=TEAL, anchor="w", justify="left", wraplength=190).pack(
                fill="x", padx=14, pady=(14, 4))
            ctk.CTkLabel(s, text=body, font=font(11), text_color=MUTED, anchor="w", justify="left", wraplength=190).pack(
                fill="x", padx=14, pady=(0, 14))
        n = self.card(p)
        ctk.CTkLabel(n, text=("Removing Defender lowers your protection. On Windows 11 24H2 or newer quietOS installs the Atlas component "
                              "package (GPLv3), the same method Atlas uses. Older builds use a weaker policy method that Windows can undo."),
                     font=font(11), text_color=MUTED, anchor="w", justify="left", wraplength=700).pack(fill="x", padx=18, pady=14)

    def toggle_defender(self, want):
        if want == "removed" and not messagebox.askyesno(
                APP_NAME, "Remove Windows Defender?\n\nYour PC will be less protected. Tamper Protection must be off first."):
            return

        def done(res):
            if res:
                ok, msg = res
                self._log(msg, "ok" if ok else "err")
                (self.ask_restart() if ok else messagebox.showwarning(APP_NAME, msg))
        self.run_bg(lambda: self.engine.set_defender(want), done)

    # ------------------------------------------------------------------ Updates
    def _page_updates(self):
        p = self._new_page("Updates", "Windows Update",
                           "Paused by default in Gaming and Extreme. Use the update window when you want to install patches.")
        c = self.card(p)
        self.upd_big = ctk.CTkLabel(c, text="", font=font(20, "bold"), text_color=TEXT, anchor="w")
        self.upd_big.pack(fill="x", padx=18, pady=(18, 0))
        self.upd_status = ctk.CTkLabel(c, text="", font=font(12), text_color=MUTED, anchor="w", justify="left", wraplength=700)
        self.upd_status.pack(fill="x", padx=18, pady=(0, 10))
        self.upd_seg = ctk.CTkSegmentedButton(c, values=["Normal", "Notify only", "Paused"], selected_color=TEAL,
                                              selected_hover_color=TEAL_DK, unselected_color=PANEL, text_color=TEXT,
                                              font=font(13, "bold"), height=40, command=self._upd_changed)
        self.upd_seg.pack(fill="x", padx=18, pady=(0, 8))
        self.upd_help = ctk.CTkLabel(c, text="", font=font(12), text_color=MUTED, anchor="w", justify="left", wraplength=700)
        self.upd_help.pack(fill="x", padx=18, pady=(0, 10))
        self.upd_days_lbl = ctk.CTkLabel(c, text="Pause length: 90 days", font=font(12), text_color=MUTED, anchor="w")
        self.upd_days_lbl.pack(fill="x", padx=18)
        self.upd_days = ctk.CTkSlider(c, from_=7, to=365, number_of_steps=358, progress_color=TEAL, button_color=TEAL,
                                      command=lambda v: self.upd_days_lbl.configure(text=f"Pause length: {int(v)} days"))
        self.upd_days.set(90)
        self.upd_days.pack(fill="x", padx=18, pady=(2, 12))
        self.upd_drv = ctk.CTkSwitch(c, text="Don't install drivers through Windows Update", font=font(13), progress_color=TEAL,
                                     text_color=TEXT, command=self.toggle_drivers)
        self.upd_drv.pack(anchor="w", padx=18, pady=(0, 12))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 18))
        self.button(row, "Apply", self.apply_updates, primary=True, width=120).pack(side="left", padx=4)
        self.button(row, "Open update window (6 h)", self.open_window, width=220).pack(side="left", padx=4)

    def _upd_changed(self, value=None):
        self.upd_help.configure(text=UPDATE_TEXT.get(self.upd_seg.get(), ""))

    def apply_updates(self):
        name = {"Normal": "normal", "Notify only": "notify", "Paused": "paused"}[self.upd_seg.get()]
        days = int(self.upd_days.get())
        self.run_bg(lambda: self.engine.set_updates(name, days), lambda m: self._log(m or "", "ok"))

    def open_window(self):
        self.run_bg(lambda: updates.open_window(self.engine.system, self.engine.state, 6, self._log_from_thread),
                    lambda m: self._log(m or "", "ok"))

    def toggle_drivers(self):
        off = bool(self.upd_drv.get())
        self.run_bg(lambda: updates.set_drivers_off(self.engine.system, self.engine.state, off, self._log_from_thread))

    # ------------------------------------------------------------------ Hardware
    def _page_hardware(self):
        p = self._new_page("Hardware", "Hardware", "Information only. quietOS never changes anything automatically because of it.")
        grid = ctk.CTkFrame(p, fg_color="transparent")
        grid.pack(fill="x", padx=24)
        grid.grid_columnconfigure(0, weight=1, uniform="hw")
        grid.grid_columnconfigure(1, weight=1, uniform="hw")
        self.hw_vals = {}
        for i, key in enumerate(("Windows", "Processor", "Graphics", "Memory", "Storage", "Power plan")):
            f = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=14)
            f.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            ctk.CTkLabel(f, text=key.upper(), font=font(10, "bold"), text_color=MUTED, anchor="w").pack(fill="x", padx=16, pady=(14, 0))
            v = ctk.CTkLabel(f, text="Loading...", font=font(13), text_color=TEXT, anchor="w", justify="left", wraplength=290)
            v.pack(fill="x", padx=16, pady=(2, 14))
            self.hw_vals[key] = v
        self.button(p, "Refresh", self.refresh_hw, width=120).pack(anchor="w", padx=30, pady=6)

    def refresh_hw(self):
        def work():
            self.engine._hw = None
            return self.engine.hw()
        self.run_bg(work, self._show_hw)

    def _show_hw(self, hw):
        if not hw:
            return
        cpu = hw.get("cpu", {})
        set_ = lambda k, v: self.hw_vals[k].configure(text=v)
        set_("Windows", f"{hw.get('os') or 'Windows'}\nbuild {hw.get('build')}  {hw.get('edition') or ''}")
        set_("Processor", f"{cpu.get('name') or 'unknown'}\ngeneration: {cpu.get('gen') or 'unknown'}")
        set_("Graphics", "\n".join(g["name"] for g in hw.get("gpus", [])) or "unknown")
        set_("Memory", f"{hw.get('mem_gb') or '?'} GB\n{'laptop' if hw.get('laptop') else 'desktop'}  {hw.get('model', '')}")
        set_("Storage", "\n".join(f"{d['name']}  ({d['kind']}, {d['gb']} GB)" for d in hw.get("disks", [])) or "unknown")
        set_("Power plan", hw.get("plan") or "unknown")

    # ------------------------------------------------------------------ Restore
    def _page_restore(self):
        p = self._new_page("Restore", "Restore points",
                           "Everything quietOS changed, with the original values saved so it can be put back. "
                           "Kept in a hidden, admin-only folder under ProgramData.")
        bar = ctk.CTkFrame(p, fg_color="transparent")
        bar.pack(fill="x", padx=30, pady=(0, 8))
        self.button(bar, "Undo ALL quietOS changes", self.undo_all, danger=True, width=230).pack(side="left")
        self.rest_frame = ctk.CTkScrollableFrame(p, fg_color=BG, corner_radius=0)
        self.rest_frame.pack(fill="both", expand=True, padx=14, pady=(0, 10))

    def refresh_restore(self):
        for w in self.rest_frame.winfo_children():
            w.destroy()
        applied = self.engine.state.data["applied"]
        if not applied:
            ctk.CTkLabel(self.rest_frame, text="Nothing applied yet.", text_color=MUTED, font=font(13)).pack(pady=24)
            return
        for tid, meta in sorted(applied.items(), key=lambda kv: -kv[1]["ts"]):
            c = ctk.CTkFrame(self.rest_frame, fg_color=CARD, corner_radius=12)
            c.pack(fill="x", padx=8, pady=3)
            name = BY_ID[tid]["name"] if tid in BY_ID else tid
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(meta["ts"]))
            skipped = f"   (skipped: {meta['skipped']})" if meta.get("skipped") else ""
            ctk.CTkLabel(c, text=f"{name}\n{when}{skipped}", font=font(12), text_color=TEXT, anchor="w", justify="left").pack(
                side="left", padx=16, pady=10)
            self.button(c, "Undo", lambda t=tid: self.undo_one(t), width=80).pack(side="right", padx=12)

    def undo_one(self, tid):
        def work():
            self.engine.revert_tweak(tid)
            self.engine.state.save()
        self.run_bg(work)

    def undo_all(self):
        if messagebox.askyesno(APP_NAME, "Undo everything quietOS changed, including Defender and update settings?"):
            self.run_bg(self.engine.revert_all, lambda _: self.ask_restart())

    # ------------------------------------------------------------------ refresh
    def refresh_all(self):
        st = self.engine.status()
        mode, d, u = st["mode"], st["defender"], st["updates"]
        names = {"normal": "Normal", "notify": "Notify only", "paused": "Paused"}

        if not self._sel_dirty:
            self._sel_mode = mode or DEFAULT_MODE
        self._paint_cards()
        self.refresh_mode_plan()

        # status tiles
        self.t_mode[0].configure(text=mode.capitalize() if mode else "Not applied")
        self.t_mode[1].configure(text=f"{st['applied']} tweaks applied")
        self.t_def[0].configure(text="Removed" if d["state"] == "removed" else "Present",
                                text_color=WARN if d["state"] == "removed" else TEAL)
        self.t_def[1].configure(text=(d.get("method") or "") + (" method" if d.get("method") else ""))
        self.t_upd[0].configure(text=names[u["state"]])
        until = u.get("paused_until")
        self.t_upd[1].configure(text=(f"until about {until[:10]}" if until and u["state"] == "paused" else "")
                                     + ("  window open" if u.get("window_until") else ""))
        if st["restart_pending"]:
            self.banner.pack(fill="x", padx=30, pady=(0, 8))
        else:
            self.banner.pack_forget()

        rows = st["compare"]
        if rows:
            for (nm, big, small), (label, b, a, delta, pct) in zip(self.cmp_tiles, rows[:3]):
                nm.configure(text=label)
                big.configure(text=str(a), text_color=TEAL if delta < 0 else (WARN if delta > 0 else TEXT))
                small.configure(text=f"was {b}   ({pct:+.0f}%)")
            self.cmp_note.configure(text=((st["baseline"] or {}).get("conditions", "") + "   |   " + (st["after"] or {}).get("conditions", "")))
        else:
            for nm, big, small in self.cmp_tiles:
                nm.configure(text="")
                big.configure(text="-", text_color=MUTED)
                small.configure(text="")
            self.cmp_note.configure(text="No measurements yet. Press Measure now, best after a restart and a few idle minutes.")
        self.st_summary.configure(text=f"Selection: {len(self.engine.selection()['include'])} extra on, "
                                       f"{len(self.engine.selection()['exclude'])} switched off compared with the mode.\n"
                                       f"Data folder: {paths.DATA_DIR}")

        self.refresh_tweaks()
        self.refresh_restore()

        self.upd_seg.set(names[u["state"]])
        self._upd_changed()
        self.upd_big.configure(text=names[u["state"]])
        self.upd_status.configure(text=(f"Paused until about {until[:10]}. " if until and u["state"] == "paused" else "")
                                       + ("Update window is open. quietOS re-pauses it afterwards." if u.get("window_until") else ""))
        (self.upd_drv.select if u.get("drivers_off") else self.upd_drv.deselect)()

        self.def_big.configure(text="Defender is removed" if d["state"] == "removed" else "Defender is present",
                               text_color=WARN if d["state"] == "removed" else TEAL)
        if d.get("pending_restart"):
            self.def_pending.pack(side="left", padx=12)
        else:
            self.def_pending.pack_forget()
        self.def_sub.configure(text=("Method: " + d["method"] + ". ") if d.get("method") else "")
        tp = defender.tamper_protection_on(self.engine.system)
        self.def_warn.configure(text="Tamper Protection is ON. Turn it off in Windows Security before removing Defender." if tp else "")
        if self.hw_vals["Windows"].cget("text") == "Loading...":
            self.refresh_hw()


def run_gui():
    app = App()
    app.mainloop()
    return 0
