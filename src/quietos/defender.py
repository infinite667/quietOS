"""
Defender removal / restore, controlled from the app (and the playbook wizard).

Method A (Windows 11 24H2/25H2/26H2, build >= 26100): install the Atlas NoDefender component package
        (GPLv3) as TrustedInstaller. Defender is then absent: no processes, no tray icon.
        Restoring uninstalls the package. Both directions need a restart.
Method B (anything older, untested): policy and service disable. Weaker - Windows can undo it.

Tamper Protection must be OFF in Windows Security first; it cannot be switched off from a script.
"""
from . import ops, packages
from .ops import Ctx

PKG = "Z-Atlas-NoDefender-Package"
PACKAGE_MIN_BUILD = 26100
TAMPER_KEY = r"HKLM\SOFTWARE\Microsoft\Windows Defender\Features"
RUN_KEY = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run"

# Applied with snapshots, like any other tweak.
EXTRA_OPS = [
    {"t": "reg", "path": RUN_KEY, "name": "SecurityHealth", "delete": True},
    {"t": "hidepage", "page": "windowsdefender"},
    {"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Family options",
     "name": "UILockdown", "type": "REG_DWORD", "data": 1},
    {"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Device performance and health",
     "name": "UILockdown", "type": "REG_DWORD", "data": 1},
    {"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Account protection",
     "name": "UILockdown", "type": "REG_DWORD", "data": 1},
]
POLICY_OPS = [
    {"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows Defender", "name": "DisableAntiSpyware", "type": "REG_DWORD", "data": 1},
    {"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows Defender\Real-Time Protection",
     "name": "DisableRealtimeMonitoring", "type": "REG_DWORD", "data": 1},
    {"t": "svc", "name": "WinDefend", "start": 4}, {"t": "svc", "name": "WdFilter", "start": 4},
    {"t": "svc", "name": "WdNisDrv", "start": 4}, {"t": "svc", "name": "WdNisSvc", "start": 4},
    {"t": "svc", "name": "Sense", "start": 4},
]


def tamper_protection_on(system):
    r = system.reg_read(TAMPER_KEY, "TamperProtection")
    return bool(r and r[1] == 5)


def method_for(system):
    return "package" if system.build() >= PACKAGE_MIN_BUILD else "policy"


def status(system):
    """-> {'removed': bool, 'tamper': bool, 'method': str}"""
    return {"removed": packages.installed(system, "NoDefender"),
            "tamper": tamper_protection_on(system), "method": method_for(system)}


def pre_check(system):
    """-> (ok, message)"""
    if tamper_protection_on(system):
        return False, ("Tamper Protection is on. Open Windows Security > Virus & threat protection > "
                       "Manage settings, turn Tamper Protection (and real-time protection) off, then try again.")
    return True, ""


def _apply_list(oplist, ctx):
    snaps = []
    for op in oplist:
        try:
            snaps.append(ops.apply_op(op, ctx))
        except Exception as e:                      # keep going; report at the end
            ctx.log(f"    warning: {op['t']} step failed: {e}", "warn")
            snaps.append({"skipped": "error"})
    return snaps


def _revert_list(oplist, snaps, ctx):
    for op, snap in zip(oplist, snaps):
        try:
            ops.revert_op(op, snap, ctx)
        except Exception as e:
            ctx.log(f"    warning: could not restore {op['t']}: {e}", "warn")


def remove(system, state, log=print, force=False):
    """-> (ok, message). Needs a restart afterwards."""
    ok, msg = pre_check(system)
    if not ok and not force:
        return False, msg
    ctx = Ctx(system, log)
    method = method_for(system)
    log(f"  Defender removal method: {method}", "dim")
    if method == "package":
        rc, out = packages.install(system, [PKG], log)
        if rc != 0:
            return False, "Defender package install failed: " + out[-300:] + \
                " (try restarting and running it again, or run it from Safe Mode)"
        main_ops, main_snaps = [], []
    else:
        main_ops = POLICY_OPS
        main_snaps = _apply_list(POLICY_OPS, ctx)
    extra_snaps = _apply_list(EXTRA_OPS, ctx)
    state.data["snapshots"]["defender"] = {"main": main_snaps, "extra": extra_snaps}
    state.data["defender"] = {"state": "removed", "method": method, "pending_restart": True, "ts": int(__import__("time").time())}
    state.log_event("defender removed", method=method)
    state.save()
    return True, "Defender removal staged. Restart to finish."


def restore(system, state, log=print):
    ctx = Ctx(system, log)
    snap = state.data["snapshots"].get("defender") or {}
    method = state.data["defender"].get("method") or method_for(system)
    if method == "package":
        rc, out = packages.uninstall(system, [PKG], log)
        if rc != 0:
            return False, "Defender package uninstall failed: " + out[-300:]
    else:
        _revert_list(POLICY_OPS, snap.get("main", []), ctx)
    if snap.get("extra"):
        _revert_list(EXTRA_OPS, snap["extra"], ctx)
    else:
        # put the tray entry back even if we have no snapshot
        system.reg_write(RUN_KEY, "SecurityHealth", "REG_EXPAND_SZ", r"%windir%\system32\SecurityHealthSystray.exe")
    state.data["snapshots"].pop("defender", None)
    state.data["defender"] = {"state": "present", "method": None, "pending_restart": True, "ts": int(__import__("time").time())}
    state.log_event("defender restored")
    state.save()
    return True, "Defender restore staged. Restart, then review Windows Security settings."
