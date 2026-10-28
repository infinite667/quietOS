"""
Operations. Every operation type has an apply(op, ctx) -> snapshot and a revert(op, snap, ctx).
The snapshot is a small JSON-able dict with whatever is needed to put things back.
"""
import fnmatch
import re

from . import paths


class OpError(Exception):
    pass


class Ctx:
    """What operations get to use."""

    def __init__(self, system, log, hw_getter=None):
        self.system = system
        self.log = log
        self._hw_getter = hw_getter or (lambda: {})

    @property
    def hw(self):
        return self._hw_getter()


# ----------------------------------------------------------------------- helpers
def build_ok(filters, build):
    """filters: list like ['>=22000', '<26100']. All must hold."""
    for f in filters or []:
        m = re.match(r"\s*(<=|>=|==|=|<|>)\s*(\d+)", str(f))
        if not m:
            continue
        op, n = m.group(1), int(m.group(2))
        ok = {"<": build < n, "<=": build <= n, ">": build > n, ">=": build >= n, "==": build == n, "=": build == n}[op]
        if not ok:
            return False
    return True


def _ser(v):
    return v.hex() if isinstance(v, (bytes, bytearray)) else v


def _deser(typ, v):
    return bytes.fromhex(v) if typ == "REG_BINARY" and isinstance(v, str) else v


_PS_HIVE = {"HKLM": "HKEY_LOCAL_MACHINE", "HKCU": "HKEY_CURRENT_USER", "HKCR": "HKEY_CLASSES_ROOT", "HKU": "HKEY_USERS"}
_PS_TYPE = {"REG_DWORD": "DWord", "REG_SZ": "String", "REG_EXPAND_SZ": "ExpandString", "REG_QWORD": "QWord",
            "REG_BINARY": "Binary", "REG_MULTI_SZ": "MultiString"}


def _ps_regpath(path):
    root, _, sub = path.partition("\\")
    return "Registry::" + _PS_HIVE.get(root.upper(), root) + "\\" + sub


def _q(s):
    return "'" + str(s).replace("'", "''") + "'"


def _ps_value(typ, data):
    if typ in ("REG_DWORD", "REG_QWORD"):
        return str(int(data) & (0xFFFFFFFF if typ == "REG_DWORD" else 0xFFFFFFFFFFFFFFFF))
    if typ == "REG_BINARY":
        h = data.hex() if isinstance(data, (bytes, bytearray)) else str(data)
        return "([byte[]]@(" + ",".join("0x" + h[i:i + 2] for i in range(0, len(h), 2)) + "))"
    if typ == "REG_MULTI_SZ":
        return "@(" + ",".join(_q(x) for x in data) + ")"
    return _q(data)


def _reg_write(ctx, path, name, typ, data):
    """Write with the normal API; if the key is protected, retry as TrustedInstaller."""
    try:
        ctx.system.reg_write(path, name, typ, data)
    except (OSError, PermissionError):
        ps = (f"New-Item -Path {_q(_ps_regpath(path))} -Force | Out-Null\n"
              f"New-ItemProperty -Path {_q(_ps_regpath(path))} -Name {_q(name)} -Value {_ps_value(typ, data)} "
              f"-PropertyType {_PS_TYPE[typ]} -Force | Out-Null")
        rc, out = ctx.system.ps_ti(ps)
        if rc != 0:
            raise OpError(f"could not write {path}\\{name}: {out[-200:]}")


def _reg_delete(ctx, path, name):
    try:
        return ctx.system.reg_delete_value(path, name)
    except (OSError, PermissionError):
        ps = f"Remove-ItemProperty -Path {_q(_ps_regpath(path))} -Name {_q(name)} -ErrorAction SilentlyContinue"
        rc, out = ctx.system.ps_ti(ps)
        if rc != 0:
            raise OpError(f"could not delete {path}\\{name}: {out[-200:]}")
        return True


# ----------------------------------------------------------------------- reg
def reg_apply(op, ctx):
    if not build_ok(op.get("builds"), ctx.system.build()):
        return {"skipped": "build"}
    cur = ctx.system.reg_read(op["path"], op["name"])
    snap = {"existed": cur is not None, "type": cur[0] if cur else None, "data": _ser(cur[1]) if cur else None}
    if op.get("delete"):
        _reg_delete(ctx, op["path"], op["name"])
    else:
        _reg_write(ctx, op["path"], op["name"], op["type"], _deser(op["type"], op["data"]))
    return snap


def reg_revert(op, snap, ctx):
    if snap.get("skipped"):
        return
    if snap["existed"]:
        _reg_write(ctx, op["path"], op["name"], snap["type"], _deser(snap["type"], snap["data"]))
    else:
        _reg_delete(ctx, op["path"], op["name"])


# ----------------------------------------------------------------------- remove a value only if it still holds a value we wrote earlier
def regfix_apply(op, ctx):
    cur = ctx.system.reg_read(op["path"], op["name"])
    want = int(op["if_equals"]) & 0xFFFFFFFF
    if cur is None or not isinstance(cur[1], int) or (cur[1] & 0xFFFFFFFF) != want:
        return {"changed": False}
    snap = {"changed": True, "type": cur[0], "data": _ser(cur[1])}
    _reg_delete(ctx, op["path"], op["name"])
    return snap


def regfix_revert(op, snap, ctx):
    if snap.get("changed"):
        _reg_write(ctx, op["path"], op["name"], snap["type"], _deser(snap["type"], snap["data"]))


# ----------------------------------------------------------------------- registry key with an empty default value
def regkey_apply(op, ctx):
    """Create op['path'] (and make sure its parent exists), remembering what was there before."""
    if not build_ok(op.get("builds"), ctx.system.build()):
        return {"skipped": "build"}
    parent = op["path"].rsplit("\\", 1)[0]
    snap = {"parent_existed": ctx.system.reg_key_exists(parent), "existed": ctx.system.reg_key_exists(op["path"])}
    ctx.system.reg_create_key(op["path"])
    ctx.system.reg_write(op["path"], "", "REG_SZ", "")
    return snap


def regkey_revert(op, snap, ctx):
    if snap.get("skipped") or snap.get("existed"):
        return
    ctx.system.reg_delete_value(op["path"], "")
    ctx.system.reg_delete_key(op["path"])
    if not snap.get("parent_existed"):
        ctx.system.reg_delete_key(op["path"].rsplit("\\", 1)[0])


# ----------------------------------------------------------------------- services
SVC_KEY = r"HKLM\SYSTEM\CurrentControlSet\Services\%s"


def svc_apply(op, ctx):
    path = SVC_KEY % op["name"]
    cur = ctx.system.reg_read(path, "Start")
    if cur is None:
        return {"missing": True}
    snap = {"start": cur[1]}
    if cur[1] != op["start"]:
        _reg_write(ctx, path, "Start", "REG_DWORD", op["start"])
        if op["start"] == 4:
            ctx.system.run(["sc.exe", "stop", op["name"]], timeout=30)
    return snap


def svc_revert(op, snap, ctx):
    if snap.get("missing"):
        return
    _reg_write(ctx, SVC_KEY % op["name"], "Start", "REG_DWORD", snap["start"])


# ----------------------------------------------------------------------- scheduled tasks
def _task_split(path):
    p, _, n = path.rpartition("\\")
    return (p + "\\") if p else "\\", n


def _run_ps_retry_ti(ctx, script):
    rc, out = ctx.system.ps(script)
    if rc != 0:
        rc, out = ctx.system.ps_ti(script)
    return rc, out


def task_apply(op, ctx):
    tp, tn = _task_split(op["path"])
    script = (f"$t = Get-ScheduledTask -TaskPath {_q(tp)} -TaskName {_q(tn)} -ErrorAction SilentlyContinue\n"
              "if (-not $t) { Write-Output 'MISSING' } else {\n"
              "  Write-Output ('STATE:' + $t.State)\n"
              f"  Disable-ScheduledTask -TaskPath {_q(tp)} -TaskName {_q(tn)} | Out-Null\n}}")
    rc, out = _run_ps_retry_ti(ctx, script)
    if rc != 0:
        raise OpError(f"scheduled task {op['path']}: {out[-200:]}")
    if "MISSING" in out:
        return {"missing": True}
    return {"was_disabled": "STATE:Disabled" in out}


def task_revert(op, snap, ctx):
    if snap.get("missing") or snap.get("was_disabled"):
        return
    tp, tn = _task_split(op["path"])
    _run_ps_retry_ti(ctx, f"Enable-ScheduledTask -TaskPath {_q(tp)} -TaskName {_q(tn)} | Out-Null")


# ----------------------------------------------------------------------- services and tasks matched by name pattern
# (versioned updater names such as GoogleUpdaterService147.0.7690.0, vendor helpers like Nahimic*)
def _name_like(name, patterns):
    return any(fnmatch.fnmatchcase(name.lower(), str(p).lower()) for p in patterns)


def svcmatch_apply(op, ctx):
    changed = {}
    target = int(op["start"])
    for name in ctx.system.reg_subkeys(r"HKLM\SYSTEM\CurrentControlSet\Services"):
        if not _name_like(name, op["patterns"]):
            continue
        path = SVC_KEY % name
        cur = ctx.system.reg_read(path, "Start")
        if cur is None or cur[1] == target:
            continue
        _reg_write(ctx, path, "Start", "REG_DWORD", target)
        changed[name] = cur[1]
        if target == 4:
            ctx.system.run(["sc.exe", "stop", name], timeout=30)
    return {"changed": changed}


def svcmatch_revert(op, snap, ctx):
    for name, orig in snap.get("changed", {}).items():
        _reg_write(ctx, SVC_KEY % name, "Start", "REG_DWORD", orig)


def taskmatch_apply(op, ctx):
    pats = "@(" + ",".join(_q(p) for p in op["patterns"]) + ")"
    script = (f"$pats = {pats}\n"
              "foreach ($t in @(Get-ScheduledTask -ErrorAction SilentlyContinue)) {\n"
              "  foreach ($x in $pats) { if ($t.TaskName -like $x) {\n"
              "    if ($t.State.ToString() -ne 'Disabled') {\n"
              "      Disable-ScheduledTask -TaskPath $t.TaskPath -TaskName $t.TaskName | Out-Null\n"
              "      Write-Output ('DISABLED:' + $t.TaskPath + $t.TaskName) }\n"
              "    break } } }")
    rc, out = _run_ps_retry_ti(ctx, script)
    if rc != 0:
        raise OpError(f"scheduled tasks {op['patterns']}: {out[-200:]}")
    return {"disabled": [ln[len("DISABLED:"):].strip() for ln in out.splitlines() if ln.startswith("DISABLED:")]}


def taskmatch_revert(op, snap, ctx):
    for full in snap.get("disabled", []):
        tp, tn = _task_split(full)
        _run_ps_retry_ti(ctx, f"Enable-ScheduledTask -TaskPath {_q(tp)} -TaskName {_q(tn)} | Out-Null")


# ----------------------------------------------------------------------- apps
APPX_SCRIPT = r"""
$names = @(%s)
$removed = @()
foreach ($n in $names) {
  foreach ($p in @(Get-AppxPackage -AllUsers -Name $n -ErrorAction SilentlyContinue)) {
    $removed += ($p.Name + '|' + $p.PackageFamilyName)
    try { Remove-AppxPackage -Package $p.PackageFullName -AllUsers -ErrorAction Stop }
    catch { Write-Output ('WARN:' + $p.Name + ': ' + $_.Exception.Message) }
  }
  Get-AppxProvisionedPackage -Online -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -like $n } |
    ForEach-Object { Remove-AppxProvisionedPackage -Online -PackageName $_.PackageName -ErrorAction SilentlyContinue | Out-Null }
}
foreach ($r in ($removed | Select-Object -Unique)) {
  $pfn = $r.Split('|')[1]
  New-Item -Path ('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Appx\AppxAllUserStore\Deprovisioned\' + $pfn) -Force | Out-Null
}
foreach ($r in ($removed | Select-Object -Unique)) { Write-Output ('REMOVED:' + $r) }
"""


def appx_apply(op, ctx):
    rc, out = ctx.system.ps(APPX_SCRIPT % ",".join(_q(n) for n in op["names"]), timeout=900)
    if rc != 0:
        raise OpError("app removal failed: " + out[-300:])
    removed = []
    for line in out.splitlines():
        if line.startswith("REMOVED:"):
            name, _, pfn = line[8:].partition("|")
            removed.append({"name": name, "pfn": pfn})
        elif line.startswith("WARN:"):
            ctx.log("    " + line, "warn")
    return {"removed": removed}


def appx_revert(op, snap, ctx):
    pfns = [r["pfn"] for r in snap.get("removed", []) if r.get("pfn")]
    if not pfns:
        return
    # Allow Windows to bring them back and tell the user how to reinstall.
    script = "\n".join(
        f"Remove-Item -Path ('HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Appx\\AppxAllUserStore\\Deprovisioned\\' + {_q(p)}) -Recurse -ErrorAction SilentlyContinue"
        for p in pfns)
    ctx.system.ps(script)
    names = ", ".join(sorted({r["name"] for r in snap["removed"]}))
    ctx.log(f"    Removed apps cannot be restored automatically. Reinstall from the Microsoft Store: {names}", "warn")


# ----------------------------------------------------------------------- generic powershell
def ps_apply(op, ctx):
    script = op["apply"].replace("{res}", str(paths.resource_dir()))
    ti = op.get("ti", False)
    if op.get("native") and not ti:
        script += "\nexit $LASTEXITCODE"
    fn = ctx.system.ps_ti if ti else ctx.system.ps
    rc, out = fn(script, timeout=op.get("timeout", 600))
    if rc not in op.get("ok_codes", [0]):
        raise OpError(out[-300:] or f"exit code {rc}")
    return {"rc": rc, "note": "skipped by script" if rc != 0 else ""}


def ps_revert(op, snap, ctx):
    if not op.get("revert") or snap.get("note"):
        return
    script = op["revert"].replace("{res}", str(paths.resource_dir()))
    fn = ctx.system.ps_ti if op.get("ti") else ctx.system.ps
    rc, out = fn(script, timeout=op.get("timeout", 600))
    if rc != 0:
        raise OpError(out[-300:])


# ----------------------------------------------------------------------- svchost split
SPLIT_SKIP = re.compile(r"Xbl|Xbox", re.I)
SERVICES_ROOT = r"HKLM\SYSTEM\CurrentControlSet\Services"


def svchost_split_apply(op, ctx):
    changed = {}
    for name in ctx.system.reg_subkeys(SERVICES_ROOT):
        if SPLIT_SKIP.search(name):
            continue
        p = SERVICES_ROOT + "\\" + name
        if ctx.system.reg_read(p, "Start") is None:
            continue
        cur = ctx.system.reg_read(p, "SvcHostSplitDisable")
        if cur is not None and cur[1] == 1:
            continue
        try:
            ctx.system.reg_write(p, "SvcHostSplitDisable", "REG_DWORD", 1)
            changed[name] = None if cur is None else cur[1]
        except (OSError, PermissionError):
            continue
    return {"changed": changed}


def svchost_split_revert(op, snap, ctx):
    for name, orig in snap.get("changed", {}).items():
        p = SERVICES_ROOT + "\\" + name
        try:
            if orig is None:
                ctx.system.reg_delete_value(p, "SvcHostSplitDisable")
            else:
                ctx.system.reg_write(p, "SvcHostSplitDisable", "REG_DWORD", orig)
        except (OSError, PermissionError):
            continue


# ----------------------------------------------------------------------- hibernation
POWER_KEY = r"HKLM\SYSTEM\CurrentControlSet\Control\Power"


def hibernate_apply(op, ctx):
    cur = ctx.system.reg_read(POWER_KEY, "HibernateEnabled")
    ctx.system.run(["powercfg.exe", "/hibernate", "off"], timeout=60)
    return {"was": None if cur is None else cur[1]}


def hibernate_revert(op, snap, ctx):
    if snap.get("was") != 0:
        ctx.system.run(["powercfg.exe", "/hibernate", "on"], timeout=60)


# ----------------------------------------------------------------------- optional features (DISM)
def dism_apply(op, ctx):
    name = op["name"]
    act = ("if ($f.State -ne 'Enabled') { Enable-WindowsOptionalFeature -Online -FeatureName %s -NoRestart -All | Out-Null }" if op["enable"]
           else "if ($f.State -eq 'Enabled') { Disable-WindowsOptionalFeature -Online -FeatureName %s -NoRestart | Out-Null }") % _q(name)
    script = (f"$f = Get-WindowsOptionalFeature -Online -FeatureName {_q(name)} -ErrorAction SilentlyContinue\n"
              "if (-not $f) { Write-Output 'MISSING' } else {\n  Write-Output ('STATE:' + $f.State)\n  " + act + "\n}")
    rc, out = ctx.system.ps(script, timeout=900)
    if rc != 0:
        raise OpError(f"feature {name}: {out[-200:]}")
    if "MISSING" in out:
        return {"missing": True}
    return {"was_enabled": "STATE:Enabled" in out}


def dism_revert(op, snap, ctx):
    if snap.get("missing"):
        return
    want_enabled = snap.get("was_enabled", False)
    verb = "Enable" if want_enabled else "Disable"
    extra = " -All" if want_enabled else ""
    ctx.system.ps(f"{verb}-WindowsOptionalFeature -Online -FeatureName {_q(op['name'])} -NoRestart{extra} | Out-Null", timeout=900)


# ----------------------------------------------------------------------- Settings page visibility
PAGES_KEY = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"


def _pages(ctx):
    cur = ctx.system.reg_read(PAGES_KEY, "SettingsPageVisibility")
    val = cur[1] if cur else ""
    if val.lower().startswith("showonly:"):
        return None, val
    tokens = [t for t in val[5:].split(";") if t] if val.lower().startswith("hide:") else []
    return tokens, val


def hidepage_apply(op, ctx):
    tokens, orig = _pages(ctx)
    if tokens is None:
        return {"orig": orig, "unchanged": True}
    page = op["page"]
    if page not in tokens:
        tokens.append(page)
    ctx.system.reg_write(PAGES_KEY, "SettingsPageVisibility", "REG_SZ", "hide:" + ";".join(tokens))
    return {"orig": orig, "existed": bool(orig)}


def hidepage_revert(op, snap, ctx):
    if snap.get("unchanged"):
        return
    tokens, _ = _pages(ctx)
    if tokens is None:
        return
    page = op["page"]
    # keep any pages that someone else hid; only take ours out
    remaining = [t for t in tokens if t != page]
    orig_tokens = [t for t in (snap.get("orig") or "")[5:].split(";") if t]
    if page in orig_tokens and page not in remaining:
        remaining.append(page)
    if remaining:
        ctx.system.reg_write(PAGES_KEY, "SettingsPageVisibility", "REG_SZ", "hide:" + ";".join(remaining))
    else:
        ctx.system.reg_delete_value(PAGES_KEY, "SettingsPageVisibility")


# ----------------------------------------------------------------------- legacy Python reference: Copilot Win32 is shipped only in PS menu
# Never silently claim an uninstall in the Python reference (the .apbx ships PowerShell).
def copilot_desktop_apply(op, ctx):
    raise OpError("Microsoft Copilot Win32 MSI removal is supported only by the shipped PowerShell menu")


def copilot_desktop_revert(op, snap, ctx):
    ctx.log("Copilot desktop needs Microsoft installer to reinstall", "warn")


# ----------------------------------------------------------------------- dispatch
def _late(modname, fn):
    """Import helper modules lazily to avoid import cycles."""
    def call(*args):
        import importlib
        mod = importlib.import_module("quietos." + modname)
        return getattr(mod, fn)(*args)
    return call


OPS = {
    "reg": (reg_apply, reg_revert),
    "regkey": (regkey_apply, regkey_revert),
    "regfix": (regfix_apply, regfix_revert),
    "svc": (svc_apply, svc_revert),
    "task": (task_apply, task_revert),
    "svcmatch": (svcmatch_apply, svcmatch_revert),
    "taskmatch": (taskmatch_apply, taskmatch_revert),
    "appx": (appx_apply, appx_revert),
    "copilot_desktop": (copilot_desktop_apply, copilot_desktop_revert),
    "ps": (ps_apply, ps_revert),
    "svchost_split": (svchost_split_apply, svchost_split_revert),
    "hibernate": (hibernate_apply, hibernate_revert),
    "dism_feature": (dism_apply, dism_revert),
    "hidepage": (hidepage_apply, hidepage_revert),
    "powerplan": (_late("power", "apply_op"), _late("power", "revert_op")),
    "theme": (_late("theme", "apply_op"), _late("theme", "revert_op")),
    "nvidia": (_late("nvidia", "apply_op"), _late("nvidia", "revert_op")),
    "package": (_late("packages", "apply_op"), _late("packages", "revert_op")),
}


def apply_op(op, ctx):
    return OPS[op["t"]][0](op, ctx)


def revert_op(op, snap, ctx):
    return OPS[op["t"]][1](op, snap, ctx)
