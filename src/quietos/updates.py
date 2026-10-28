"""
Windows Update control, driven from the app.

  normal   - Windows default
  notify   - automatic download off, you are notified (AUOptions=2; not NoAutoUpdate, which Atlas found
             breaks "updates for other Microsoft products")
  paused   - notify + updates paused for N days + Windows Update page hidden + upgrade notices off
  window   - temporarily lifts the pause so you can install; re-paused automatically afterwards

Pause values are written the way Windows' own Pause button stores them; they must be validated on every
supported build. Driver updates through Windows Update are a separate switch.
"""
import time
from datetime import datetime, timedelta, timezone

from . import ops
from .ops import Ctx

POL = r"HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
UX = r"HKLM\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
STATES = ["normal", "notify", "paused"]
MAX_PAUSE_DAYS = 365


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def profile_ops(name, days=90, now=None):
    if name == "normal":
        return []
    notify = [
        {"t": "reg", "path": POL + r"\AU", "name": "AUOptions", "type": "REG_DWORD", "data": 2},
        {"t": "reg", "path": POL + r"\AU", "name": "NoAutoRebootWithLoggedOnUsers", "type": "REG_DWORD", "data": 1},
    ]
    if name == "notify":
        return notify
    now = now or datetime.now(timezone.utc)
    days = max(1, min(int(days), MAX_PAUSE_DAYS))
    start, end = _iso(now), _iso(now + timedelta(days=days))
    pause = [
        {"t": "reg", "path": UX, "name": "FlightSettingsMaxPauseDays", "type": "REG_DWORD", "data": MAX_PAUSE_DAYS},
        {"t": "reg", "path": UX, "name": "PauseFeatureUpdatesStartTime", "type": "REG_SZ", "data": start},
        {"t": "reg", "path": UX, "name": "PauseFeatureUpdatesEndTime", "type": "REG_SZ", "data": end},
        {"t": "reg", "path": UX, "name": "PauseQualityUpdatesStartTime", "type": "REG_SZ", "data": start},
        {"t": "reg", "path": UX, "name": "PauseQualityUpdatesEndTime", "type": "REG_SZ", "data": end},
        {"t": "reg", "path": UX, "name": "PauseUpdatesStartTime", "type": "REG_SZ", "data": start},
        {"t": "reg", "path": UX, "name": "PauseUpdatesExpiryTime", "type": "REG_SZ", "data": end},
        {"t": "reg", "path": UX, "name": "HideMCTLink", "type": "REG_DWORD", "data": 1},
        {"t": "reg", "path": UX, "name": "RestartNotificationsAllowed2", "type": "REG_DWORD", "data": 0},
        {"t": "hidepage", "page": "windowsupdate"},
    ]
    return notify + pause


DRIVER_OPS = [
    {"t": "reg", "path": POL, "name": "ExcludeWUDriversInQualityUpdate", "type": "REG_DWORD", "data": 1},
    {"t": "reg", "path": r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching",
     "name": "SearchOrderConfig", "type": "REG_DWORD", "data": 0},
]


def _revert_key(system, state, key, log):
    snaps = state.data["snapshots"].pop(key, None)
    if not snaps:
        return
    ctx = Ctx(system, log)
    for op, snap in reversed(list(zip(snaps["ops"], snaps["entries"]))):
        try:
            ops.revert_op(op, snap, ctx)
        except Exception as e:
            log(f"    warning: could not restore update setting: {e}", "warn")


def _apply_key(system, state, key, oplist, log):
    ctx = Ctx(system, log)
    entries = []
    for op in oplist:
        try:
            entries.append(ops.apply_op(op, ctx))
        except Exception as e:
            log(f"    warning: update step failed: {e}", "warn")
            entries.append({"skipped": "error"})
    state.data["snapshots"][key] = {"ops": oplist, "entries": entries}


def set_state(system, state, name, days=90, log=print):
    """Switch Windows Update behaviour. Returns a short status message."""
    if name not in STATES:
        raise ValueError("unknown update state " + name)
    _revert_key(system, state, "updates", log)
    if name != "normal":
        _apply_key(system, state, "updates", profile_ops(name, days), log)
    u = state.data["updates"]
    u["state"], u["pause_days"], u["window_until"] = name, days, None
    u["paused_until"] = _iso(datetime.now(timezone.utc) + timedelta(days=days)) if name == "paused" else None
    state.log_event("updates", state=name, days=days)
    state.save()
    return {"normal": "Windows Update is back to Windows defaults.",
            "notify": "Windows will notify you instead of downloading automatically.",
            "paused": f"Updates paused for {days} days and the Windows Update page is hidden."}[name]


def set_drivers_off(system, state, off, log=print):
    _revert_key(system, state, "updates_drivers", log)
    if off:
        _apply_key(system, state, "updates_drivers", DRIVER_OPS, log)
    state.data["updates"]["drivers_off"] = bool(off)
    state.save()


def open_window(system, state, hours=6, log=print):
    """Lift the pause for a while so the user can install updates."""
    if state.data["updates"]["state"] != "paused":
        return "Updates are not paused, nothing to open."
    days = state.data["updates"].get("pause_days", 90)
    _revert_key(system, state, "updates", log)
    state.data["updates"]["window_until"] = int(time.time() + hours * 3600)
    state.data["updates"]["window_days"] = days
    state.log_event("update window opened", hours=hours)
    state.save()
    system.run(["cmd.exe", "/c", "start", "", "ms-settings:windowsupdate"], timeout=15)
    return f"Update window open for {hours} hours. quietOS will pause updates again afterwards."


def maintain(system, state, log=print):
    """Re-pause when the update window has expired, or when the pause has lapsed. Run at logon."""
    u = state.data["updates"]
    now = time.time()
    if u.get("window_until") and now >= u["window_until"]:
        days = u.get("window_days", u.get("pause_days", 90))
        set_state(system, state, "paused", days, log)
        return "re-paused after update window"
    return None
