"""
quietOS - Windows optimizer (v0.1.0)

A small GUI that shows what will be changed, lets you pick what to keep or
remove, then runs the matching PowerShell commands and logs everything.

Tweaks live in tweaks.json (not hardcoded), so new versions can add or change
tweaks without touching this file.
"""
import ctypes
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

APP_NAME = "quietOS"
APP_VERSION = "0.1.0"

# Point this at a version.json hosted on GitHub (raw URL). See README.
UPDATE_URL = "https://raw.githubusercontent.com/YOUR-USER/quietos/main/version.json"

IS_WIN = os.name == "nt"
FROZEN = getattr(sys, "frozen", False)
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
EXE_DIR = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "quietOS"
LOG_DIR = DATA_DIR / "logs"
CFG_FILE = DATA_DIR / "config.json"
CREATE_NO_WINDOW = 0x08000000

# --------------------------------------------------------------------------
# PowerShell helpers that every tweak script can use
# --------------------------------------------------------------------------
PRELUDE = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Set-Reg($Path, $Name, $Value, $Type = 'DWord') {
    if (-not (Test-Path $Path)) { New-Item -Path $Path -Force | Out-Null }
    New-ItemProperty -Path $Path -Name $Name -Value $Value -PropertyType $Type -Force | Out-Null
    Write-Output "  set $Name = $Value"
}

function Disable-Svc($Name) {
    $s = Get-Service -Name $Name -ErrorAction SilentlyContinue
    if ($s) {
        Stop-Service -Name $Name -Force -ErrorAction SilentlyContinue
        Set-Service -Name $Name -StartupType Disabled
        Write-Output "  disabled service $Name"
    } else {
        Write-Output "  service $Name not found, skipped"
    }
}

function Remove-Apps($Names) {
    foreach ($n in $Names) {
        $found = Get-AppxPackage -AllUsers -Name $n -ErrorAction SilentlyContinue
        if ($found) {
            $found | Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue | Out-Null
            Write-Output "  removed $n"
        } else {
            Write-Output "  $n not installed"
        }
        Get-AppxProvisionedPackage -Online -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -like $n } |
            ForEach-Object { Remove-AppxProvisionedPackage -Online -PackageName $_.PackageName -ErrorAction SilentlyContinue | Out-Null }
    }
}
"""

RESTORE_POINT_SCRIPT = r"""
Set-Reg 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore' 'SystemRestorePointCreationFrequency' 0
Enable-ComputerRestore -Drive "$env:SystemDrive\"
Checkpoint-Computer -Description 'quietOS before optimization' -RestorePointType MODIFY_SETTINGS
Write-Output "  restore point created"
"""

RISK_COLORS = {"safe": "#4cc38a", "caution": "#e5b94e", "danger": "#e5594e"}
BG, PANEL, FG, MUTED, ACCENT = "#14161a", "#1c1f26", "#e6e8ec", "#8b919c", "#5b8def"


# --------------------------------------------------------------------------
# Utilities
# --------------------------------------------------------------------------
def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin():
    """Re-run this program elevated. Returns True if the request was sent."""
    try:
        if FROZEN:
            exe, args = sys.executable, sys.argv[1:]
        else:
            exe, args = sys.executable, [os.path.abspath(sys.argv[0])] + sys.argv[1:]
        params = " ".join(f'"{a}"' for a in args)
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        return rc > 32
    except Exception:
        return False


def win_build():
    try:
        return sys.getwindowsversion().build
    except Exception:
        return 0


def parse_ver(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))) or (0,)


def fetch_json(url, timeout=8):
    if not url.lower().startswith("https://"):
        raise ValueError("Only https:// URLs are allowed")
    req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def valid_manifest(m):
    return (isinstance(m, dict) and isinstance(m.get("tweaks"), list)
            and all(isinstance(t, dict) and "id" in t and "commands" in t for t in m["tweaks"]))


def load_manifest():
    """Bundled tweaks.json vs. downloaded override: the higher manifest_version wins."""
    found = []
    for p in (BASE_DIR / "tweaks.json", DATA_DIR / "tweaks.json"):
        try:
            with open(p, encoding="utf-8") as f:
                m = json.load(f)
            if valid_manifest(m):
                found.append(m)
        except Exception:
            pass
    if not found:
        raise RuntimeError("tweaks.json not found or invalid")
    return max(found, key=lambda m: m.get("manifest_version", 0))


def load_cfg():
    try:
        with open(CFG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cfg(cfg):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


# --------------------------------------------------------------------------
# Engine (runs in a worker thread, talks to the UI through callbacks)
# --------------------------------------------------------------------------
def run_ps(body, log):
    """Run a PowerShell snippet (with helpers) and stream its output to log()."""
    script = (PRELUDE + "\ntry {\n" + body + "\n} catch {\n"
              "  Write-Output ('ERROR: ' + $_.Exception.Message)\n  exit 1\n}\nexit 0\n")
    fd, path = tempfile.mkstemp(suffix=".ps1")
    os.close(fd)
    Path(path).write_text(script, encoding="utf-8-sig")
    try:
        proc = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
            text=True, encoding="oem", errors="replace", creationflags=CREATE_NO_WINDOW)
        for line in proc.stdout:
            line = line.rstrip()
            if line:
                log(line, "err" if line.startswith("ERROR") else "out")
        return proc.wait()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def apply_nvidia(exe, nip, log, dry):
    log("Applying NVIDIA profile...", "info")
    if not Path(exe).is_file():
        log(f"ERROR: Profile Inspector not found: {exe}", "err")
        return False
    if not Path(nip).is_file():
        log(f"ERROR: .nip file not found: {nip}", "err")
        return False
    cmd = [exe, "-silentImport", nip]
    if dry:
        log("  [preview] " + " ".join(f'"{c}"' for c in cmd), "dim")
        return True
    try:
        rc = subprocess.run(cmd, creationflags=CREATE_NO_WINDOW, timeout=120).returncode
        log(f"  Profile Inspector finished (exit code {rc})", "out")
        return True
    except Exception as e:
        log(f"ERROR: {e}", "err")
        return False


def run_job(tweaks, opts, log, progress):
    """Apply everything selected. Returns a summary dict."""
    dry = opts["dry"]
    steps = len(tweaks) + (1 if opts["restore"] else 0) + (1 if opts["nvidia"] else 0)
    done, ok, failed = 0, 0, []

    def step_done():
        nonlocal done
        done += 1
        progress(done / max(steps, 1))

    log(f"=== {APP_NAME} {APP_VERSION} run started "
        f"{'(PREVIEW ONLY - nothing will be changed)' if dry else ''} ===", "info")

    if opts["restore"]:
        log("Creating restore point...", "info")
        if dry:
            log("  [preview] Checkpoint-Computer", "dim")
        elif run_ps(RESTORE_POINT_SCRIPT, log) != 0:
            log("Could not create a restore point. Aborting so nothing is changed.", "err")
            return {"ok": 0, "failed": ["restore point"], "aborted": True}
        step_done()

    need_explorer_restart = False
    for t in tweaks:
        log(f"> {t['name']}", "info")
        body = "\n".join(t["commands"])
        if dry:
            for line in t["commands"]:
                log("  [preview] " + line, "dim")
            ok += 1
        elif run_ps(body, log) == 0:
            log("  done", "ok")
            ok += 1
            need_explorer_restart |= bool(t.get("restart_explorer"))
        else:
            log("  FAILED", "err")
            failed.append(t["name"])
        step_done()

    if opts["nvidia"]:
        if apply_nvidia(opts["nv_exe"], opts["nv_nip"], log, dry):
            ok += 1
        else:
            failed.append("NVIDIA profile")
        step_done()

    if need_explorer_restart and not dry:
        log("Restarting Explorer to apply visual changes...", "info")
        run_ps("Stop-Process -Name explorer -Force -ErrorAction SilentlyContinue", log)

    log(f"=== Finished: {ok} succeeded, {len(failed)} failed ===", "ok" if not failed else "warn")
    return {"ok": ok, "failed": failed, "aborted": False, "dry": dry}


# --------------------------------------------------------------------------
# GUI
# --------------------------------------------------------------------------
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
except ImportError:  # pragma: no cover
    tk = None


class App(tk.Tk if tk else object):
    def __init__(self, manifest):
        super().__init__()
        self.manifest = manifest
        self.tweaks = manifest["tweaks"]
        self.cfg = load_cfg()
        self.q = queue.Queue()
        self.running = False
        self.vars = {}
        self.logfile = None
        self.update_url = None

        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("1120x720")
        self.minsize(920, 560)
        self.configure(bg=BG)

        self.restore_var = tk.BooleanVar(value=True)
        self.dry_var = tk.BooleanVar(value=not IS_WIN)
        self.nv_on = tk.BooleanVar(value=False)
        nv_exe, nv_nip = self._detect_nvidia()
        self.nv_exe = tk.StringVar(value=self.cfg.get("nv_exe", nv_exe))
        self.nv_nip = tk.StringVar(value=self.cfg.get("nv_nip", nv_nip))

        self._build()
        self.after(60, self._poll)
        self.log(f"{APP_NAME} {APP_VERSION} ready. Loaded {len(self.tweaks)} tweaks "
                 f"(tweak list v{manifest.get('manifest_version', 0)}).", "info")
        if not IS_WIN:
            self.log("Not running on Windows: preview mode only.", "warn")
        elif not is_admin():
            self.log("Not running as administrator: only preview mode will work.", "warn")
        threading.Thread(target=self._update_worker, args=(True,), daemon=True).start()

    # ---- setup helpers
    @staticmethod
    def _detect_nvidia():
        folder = EXE_DIR / "nvidia"
        exe = nip = ""
        if folder.is_dir():
            for f in folder.iterdir():
                if f.name.lower() == "nvidiaprofileinspector.exe":
                    exe = str(f)
                elif f.suffix.lower() == ".nip" and not nip:
                    nip = str(f)
        return exe, nip

    def _button(self, parent, text, cmd, primary=False):
        return tk.Button(parent, text=text, command=cmd, relief="flat", bd=0, cursor="hand2",
                         bg=ACCENT if primary else PANEL, fg="#ffffff" if primary else FG,
                         activebackground="#7aa2f7" if primary else "#2a2e38", activeforeground="#ffffff",
                         font=("Segoe UI", 10, "bold" if primary else "normal"), padx=14, pady=7)

    def _check(self, parent, text, var, bold=False, state="normal"):
        return tk.Checkbutton(parent, text=text, variable=var, bg=PANEL, fg=FG, selectcolor=BG,
                              activebackground=PANEL, activeforeground=FG, anchor="w", state=state,
                              disabledforeground=MUTED, highlightthickness=0, bd=0,
                              font=("Segoe UI", 10, "bold" if bold else "normal"))

    # ---- layout
    def _build(self):
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=18, pady=(14, 6))
        tk.Label(header, text=APP_NAME, bg=BG, fg=FG, font=("Segoe UI", 22, "bold")).pack(side="left")
        tk.Label(header, text=f"v{APP_VERSION}", bg=BG, fg=MUTED,
                 font=("Segoe UI", 10)).pack(side="left", padx=(8, 0), pady=(10, 0))
        self.update_lbl = tk.Label(header, text="", bg=BG, fg="#4cc38a", cursor="hand2",
                                   font=("Segoe UI", 10, "underline"))
        self.update_lbl.pack(side="right")
        self.update_lbl.bind("<Button-1>", lambda e: self._open_update())

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=18, pady=6)
        left = tk.Frame(body, bg=BG, width=580)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))

        # scrollable tweak list
        self.canvas = tk.Canvas(left, bg=BG, highlightthickness=0)
        sb = tk.Scrollbar(left, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=BG)
        win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))
        self._fill_list()

        # log
        tk.Label(right, text="What's happening", bg=BG, fg=FG,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))
        logbox = tk.Frame(right, bg=PANEL)
        logbox.pack(fill="both", expand=True)
        self.logtxt = tk.Text(logbox, bg=PANEL, fg=FG, bd=0, wrap="word", state="disabled",
                              font=("Consolas", 10), padx=10, pady=8, insertbackground=FG)
        lsb = tk.Scrollbar(logbox, command=self.logtxt.yview)
        self.logtxt.configure(yscrollcommand=lsb.set)
        lsb.pack(side="right", fill="y")
        self.logtxt.pack(fill="both", expand=True)
        for tag, color in (("info", "#7aa2f7"), ("ok", "#4cc38a"), ("err", "#e5594e"),
                           ("warn", "#e5b94e"), ("dim", MUTED), ("out", FG)):
            self.logtxt.tag_config(tag, foreground=color)

        # bottom bar
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=18, pady=(6, 14))
        self.bar_canvas = tk.Canvas(bar, height=6, bg=PANEL, highlightthickness=0)
        self.bar_canvas.pack(fill="x", pady=(0, 10))
        self.bar_fill = self.bar_canvas.create_rectangle(0, 0, 0, 6, fill=ACCENT, width=0)
        btns = tk.Frame(bar, bg=BG)
        btns.pack(fill="x")
        self.preset_btns = [
            self._button(btns, "Recommended", lambda: self._preset("default")),
            self._button(btns, "Safe only", lambda: self._preset("safe")),
            self._button(btns, "None", lambda: self._preset("none")),
        ]
        for b in self.preset_btns:
            b.pack(side="left", padx=(0, 6))
        self.upd_btn = self._button(btns, "Check for updates", lambda: threading.Thread(
            target=self._update_worker, args=(False,), daemon=True).start())
        self.upd_btn.pack(side="left", padx=(12, 0))
        self.go_btn = self._button(btns, "Optimize", self._start, primary=True)
        self.go_btn.pack(side="right")

    def _wheel(self, e):
        self.canvas.yview_scroll(int(-e.delta / 120), "units")

    def _section(self, text):
        tk.Label(self.inner, text=text.upper(), bg=BG, fg=MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=4, pady=(14, 4))

    def _card(self):
        f = tk.Frame(self.inner, bg=PANEL)
        f.pack(fill="x", pady=2)
        return f

    def _fill_list(self):
        # safety options
        self._section("Before you start")
        c = self._card()
        self._check(c, "Create a restore point first (recommended)", self.restore_var).pack(
            fill="x", padx=10, pady=(8, 2))
        self._check(c, "Preview only (show what would run, change nothing)", self.dry_var).pack(
            fill="x", padx=10, pady=(2, 8))

        # tweaks grouped by category, in manifest order
        cats = []
        for t in self.tweaks:
            if t["category"] not in cats:
                cats.append(t["category"])
        build = win_build()
        for cat in cats:
            self._section(cat)
            for t in (x for x in self.tweaks if x["category"] == cat):
                supported = (not IS_WIN) or build >= t.get("min_build", 0)
                var = tk.BooleanVar(value=bool(t.get("default")) and supported)
                self.vars[t["id"]] = var
                card = self._card()
                top = tk.Frame(card, bg=PANEL)
                top.pack(fill="x", padx=10, pady=(8, 0))
                self._check(top, t["name"], var, bold=True,
                            state="normal" if supported else "disabled").pack(side="left")
                badge = t.get("risk", "safe").upper() if supported else "WINDOWS 11 ONLY"
                tk.Label(top, text=badge, bg=PANEL, font=("Segoe UI", 8, "bold"),
                         fg=RISK_COLORS.get(t.get("risk", "safe"), MUTED) if supported else MUTED
                         ).pack(side="right")
                tk.Label(card, text=t["description"], bg=PANEL, fg=MUTED, wraplength=500,
                         justify="left", font=("Segoe UI", 9)).pack(anchor="w", padx=(32, 10), pady=(0, 8))

        # NVIDIA
        self._section("NVIDIA")
        c = self._card()
        self._check(c, "Apply my NVIDIA profile (.nip)", self.nv_on, bold=True).pack(
            fill="x", padx=10, pady=(8, 2))
        for label, var, kinds in (("Profile Inspector exe", self.nv_exe, [("Executable", "*.exe")]),
                                  (".nip file", self.nv_nip, [("NVIDIA profile", "*.nip")])):
            row = tk.Frame(c, bg=PANEL)
            row.pack(fill="x", padx=(32, 10), pady=2)
            tk.Label(row, text=label, bg=PANEL, fg=MUTED, width=20, anchor="w",
                     font=("Segoe UI", 9)).pack(side="left")
            tk.Entry(row, textvariable=var, bg=BG, fg=FG, relief="flat", insertbackground=FG
                     ).pack(side="left", fill="x", expand=True, ipady=3)
            tk.Button(row, text="...", relief="flat", bg=BG, fg=FG, bd=0, padx=8,
                      command=lambda v=var, k=kinds: self._browse(v, k)).pack(side="left", padx=(4, 0))
        tk.Label(c, text=f"Tip: put nvidiaProfileInspector.exe and your .nip in a folder named 'nvidia' next to {APP_NAME} "
                         "and they're picked up automatically.", bg=PANEL, fg=MUTED, wraplength=500,
                 justify="left", font=("Segoe UI", 9)).pack(anchor="w", padx=(32, 10), pady=(2, 8))

    def _browse(self, var, kinds):
        p = filedialog.askopenfilename(filetypes=kinds)
        if p:
            var.set(p)

    def _preset(self, kind):
        build = win_build()
        for t in self.tweaks:
            if IS_WIN and build < t.get("min_build", 0):
                continue
            if kind == "default":
                v = bool(t.get("default"))
            elif kind == "safe":
                v = t.get("risk") == "safe"
            else:
                v = False
            self.vars[t["id"]].set(v)

    # ---- logging and queue
    def log(self, text, tag="out"):
        self.q.put(("log", text, tag))
        if self.logfile:
            try:
                self.logfile.write(f"{datetime.now():%H:%M:%S} {text}\n")
                self.logfile.flush()
            except Exception:
                pass

    def _poll(self):
        try:
            while True:
                kind, *rest = self.q.get_nowait()
                if kind == "log":
                    self.logtxt.configure(state="normal")
                    self.logtxt.insert("end", rest[0] + "\n", rest[1])
                    self.logtxt.configure(state="disabled")
                    self.logtxt.see("end")
                elif kind == "progress":
                    w = self.bar_canvas.winfo_width()
                    self.bar_canvas.coords(self.bar_fill, 0, 0, w * rest[0], 6)
                elif kind == "done":
                    self._finish(rest[0])
                elif kind == "update":
                    self._on_update(rest[0], rest[1])
                elif kind == "msg":
                    messagebox.showinfo(rest[0], rest[1])
        except queue.Empty:
            pass
        self.after(60, self._poll)

    # ---- running
    def _selected(self):
        return [t for t in self.tweaks if self.vars[t["id"]].get()]

    def _start(self):
        if self.running:
            return
        chosen = self._selected()
        dry = self.dry_var.get()
        if not chosen and not self.nv_on.get():
            messagebox.showinfo(APP_NAME, "Nothing selected.")
            return
        if not dry and (not IS_WIN or not is_admin()):
            messagebox.showerror(APP_NAME, "Run quietOS as administrator on Windows to apply changes.\n"
                                           "Tick 'Preview only' to just see what would happen.")
            return
        if self.nv_on.get():
            if not Path(self.nv_exe.get()).is_file() or not Path(self.nv_nip.get()).is_file():
                messagebox.showerror(APP_NAME, "NVIDIA: pick a valid Profile Inspector exe and .nip file.")
                return
        if not dry:
            warn = [t["name"] for t in chosen if t.get("risk") == "danger"]
            msg = f"Apply {len(chosen)} tweak(s)" + (" + NVIDIA profile" if self.nv_on.get() else "") + "?"
            if warn:
                msg += "\n\nHigh-risk items selected:\n- " + "\n- ".join(warn)
            if not messagebox.askyesno(APP_NAME, msg):
                return

        self.cfg.update({"nv_exe": self.nv_exe.get(), "nv_nip": self.nv_nip.get()})
        save_cfg(self.cfg)
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            self.logfile = open(LOG_DIR / f"quietos-{datetime.now():%Y%m%d-%H%M%S}.log", "w", encoding="utf-8")
        except Exception:
            self.logfile = None

        opts = {"dry": dry, "restore": self.restore_var.get(), "nvidia": self.nv_on.get(),
                "nv_exe": self.nv_exe.get(), "nv_nip": self.nv_nip.get()}
        self.running = True
        self.go_btn.configure(state="disabled", text="Working...")
        self.q.put(("progress", 0))

        def work():
            try:
                res = run_job(chosen, opts, self.log, lambda p: self.q.put(("progress", p)))
            except Exception as e:  # keep the UI alive no matter what
                self.log(f"ERROR: {e}", "err")
                res = {"ok": 0, "failed": ["unexpected error"], "aborted": True}
            self.q.put(("done", res))

        threading.Thread(target=work, daemon=True).start()

    def _finish(self, res):
        self.running = False
        self.go_btn.configure(state="normal", text="Optimize")
        if self.logfile:
            self.logfile.close()
            self.logfile = None
        if res.get("dry"):
            messagebox.showinfo(APP_NAME, "Preview finished. Nothing was changed.")
        elif res.get("aborted"):
            messagebox.showerror(APP_NAME, "Stopped before changing anything. See the log.")
        elif res["failed"]:
            messagebox.showwarning(APP_NAME, f"Done with {len(res['failed'])} problem(s):\n- "
                                   + "\n- ".join(res["failed"]) + "\n\nA restart is recommended.")
        else:
            messagebox.showinfo(APP_NAME, "All done. Restart your PC to finish applying everything.")

    # ---- updates
    def _update_worker(self, silent):
        if "YOUR-USER" in UPDATE_URL:
            if not silent:
                self.q.put(("msg", "Updates", "Update URL isn't set up yet.\nEdit UPDATE_URL in app.py (see README)."))
            return
        try:
            data = fetch_json(UPDATE_URL)
            info = {"newer": parse_ver(data.get("version", "0")) > parse_ver(APP_VERSION),
                    "version": data.get("version", "?"), "url": data.get("url"),
                    "notes": data.get("notes", ""), "tweaks_updated": False}
            new_mv = int(data.get("manifest_version", 0))
            if data.get("tweaks_url") and new_mv > int(self.manifest.get("manifest_version", 0)):
                m = fetch_json(data["tweaks_url"])
                if valid_manifest(m):
                    DATA_DIR.mkdir(parents=True, exist_ok=True)
                    with open(DATA_DIR / "tweaks.json", "w", encoding="utf-8") as f:
                        json.dump(m, f, indent=2, ensure_ascii=False)
                    info["tweaks_updated"] = True
            self.q.put(("update", info, silent))
        except Exception as e:
            if not silent:
                self.q.put(("msg", "Updates", f"Couldn't check for updates:\n{e}"))

    def _on_update(self, info, silent):
        if info["newer"]:
            self.update_url = info["url"]
            self.update_lbl.configure(text=f"Update available: v{info['version']}")
            self.log(f"Update available: v{info['version']}. {info['notes']}", "ok")
        elif not silent:
            messagebox.showinfo("Updates", f"You're on the latest version (v{APP_VERSION}).")
        if info["tweaks_updated"]:
            self.log("A newer tweak list was downloaded. Restart quietOS to use it.", "ok")

    def _open_update(self):
        if self.update_url:
            webbrowser.open(self.update_url)


def main():
    if tk is None:
        print("tkinter is not available in this Python install.")
        return 1
    if IS_WIN and not is_admin() and "--no-elevate" not in sys.argv:
        if relaunch_as_admin():
            return 0
    try:
        manifest = load_manifest()
    except Exception as e:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, str(e))
        return 1
    App(manifest).mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
