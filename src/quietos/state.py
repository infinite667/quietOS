"""
Persistent state + snapshots.

Stored under ProgramData\\quietOS\\.state (hidden, admin/SYSTEM only). It holds only what
quietOS changed: which tweaks are applied, the original value of each thing it touched
(so it can be put back), the current mode, and the before/after measurements.
The app lists all of this on its "Restore points" page, so it is quiet but not secret.
"""
import copy
import json
import os
import time

from . import paths

DEFAULT_STATE = {
    "version": 1,
    "mode": None,
    "selection": {"include": [], "exclude": [], "force": []},
    "settings": {"defender": None, "updates": None},     # None = follow the mode default
    "applied": {},          # tweak id -> {"ts": ..., "skipped": reason|None}
    "snapshots": {},        # tweak id (or "updates") -> list of per-operation originals
    "defender": {"state": "present", "method": None, "pending_restart": False},
    "updates": {"state": "normal", "pause_days": 90, "paused_until": None, "window_until": None, "drivers_off": False},
    "baseline": None,
    "after": None,
    "history": [],
}


class State:
    def __init__(self, path=None, system=None):
        self.path = path or paths.STATE_FILE
        self.system = system
        self.data = copy.deepcopy(DEFAULT_STATE)
        self.load()

    # ------------------------------------------------------------ io
    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                loaded = json.load(f)
            self._merge(self.data, loaded)
        except (OSError, ValueError):
            pass

    @staticmethod
    def _merge(base, new):
        for k, v in new.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict) and k not in ("applied", "snapshots"):
                State._merge(base[k], v)
            else:
                base[k] = v

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1)
        os.replace(tmp, self.path)
        self._protect()

    def _protect(self):
        """Hide the folder and limit it to administrators/SYSTEM (best effort)."""
        if not paths.IS_WIN or self.system is None or getattr(self, "_protected", False):
            return
        d = str(self.path.parent)
        try:
            self.system.run(["attrib", "+h", "+s", d])
            self.system.run(["icacls", d, "/inheritance:r", "/grant:r",
                             "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F"])
            self._protected = True
        except Exception:
            pass

    # ------------------------------------------------------------ helpers
    def log_event(self, what, **extra):
        self.data["history"].append({"ts": int(time.time()), "event": what, **extra})
        self.data["history"] = self.data["history"][-200:]

    def applied_ids(self):
        return set(self.data["applied"])

    def mark_applied(self, tid, snapshot, skipped=None):
        self.data["applied"][tid] = {"ts": int(time.time()), "skipped": skipped}
        self.data["snapshots"][tid] = snapshot

    def mark_reverted(self, tid):
        self.data["applied"].pop(tid, None)
        self.data["snapshots"].pop(tid, None)
