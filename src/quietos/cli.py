"""Command line. The playbook calls these; the window uses the same engine."""
import argparse
import json
import os
import subprocess
import sys
import time

from . import APP_NAME, APP_VERSION, browser, paths, tweaks, updates, defender
from .engine import Engine
from .tweaks import BY_ID, DEFAULT_MODE, MODES, MODE_BLURB

# Wizard / app names -> tweak ids
KEEP_MAP = {
    "edge": ["remove_edge"], "onedrive": ["remove_onedrive"], "outlook": ["appx_outlook"],
    "teams": ["appx_teams"], "devhome-phone": ["appx_devhome_phone"],
    "ai": ["ai_policies", "ai_recall_feature", "appx_copilot"],
    "photos": ["appx_photos"], "snipping": ["appx_snipping"], "small-tools": ["appx_small_tools"],
    "xbox-apps": ["appx_xbox"], "xbox-overlays": ["appx_xbox_overlays"], "xbox-services": ["svc_xbox"],
    "edge-gameassist": ["appx_edge_gameassist"], "crossdevice-resume": ["appx_crossdevice_resume"],
    "fabric-ai": ["svc_fabric_ai_optional", "appx_fabric_ai"], "ai-hosts": ["appx_ai_components"],
    "copilot-desktop": ["copilot_desktop_msi"],
}
REMOVE_MAP = {
    "photos": ["appx_photos"], "snipping": ["appx_snipping"], "small-tools": ["appx_small_tools"],
    "xbox-apps": ["appx_xbox"], "xbox-overlays": ["appx_xbox_overlays"], "xbox-services": ["svc_xbox"],
    "edge-gameassist": ["appx_edge_gameassist"], "crossdevice-resume": ["appx_crossdevice_resume"],
    "fabric-ai": ["svc_fabric_ai_optional", "appx_fabric_ai"], "ai-hosts": ["appx_ai_components"],
    "copilot-desktop": ["copilot_desktop_msi"],
    "edge": ["remove_edge"], "onedrive": ["remove_onedrive"], "outlook": ["appx_outlook"],
    "teams": ["appx_teams"], "devhome-phone": ["appx_devhome_phone"],
    "ai": ["ai_policies", "ai_recall_feature", "appx_copilot"],
}


class FileLogger:
    def __init__(self):
        paths.ensure_dirs()
        self.path = paths.LOG_DIR / time.strftime("quietos-%Y%m%d-%H%M%S.log")
        self.f = open(self.path, "a", encoding="utf-8")

    def __call__(self, msg, tag="out"):
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        self.f.write(line + "\n")
        self.f.flush()
        try:
            if sys.stdout:
                print(msg)
        except Exception:
            pass


def _fix_streams():
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_elevated(argv):
    """Ask Windows for an elevated copy of this same program. Works for the built exe and for `python -m quietos`."""
    try:
        import ctypes
        if getattr(sys, "frozen", False):
            exe, args = sys.executable, list(argv)
        else:
            exe = sys.executable
            orig = getattr(sys, "orig_argv", None)
            args = list(orig[1:]) if orig else ["-m", "quietos"] + list(argv)
        params = " ".join('"%s"' % a for a in args)
        return ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1) > 32
    except Exception:
        return False


def _csv(v):
    return [x.strip() for x in (v or "").split(",") if x.strip()]


def build_parser():
    p = argparse.ArgumentParser(prog="quietOS", description=f"{APP_NAME} {APP_VERSION}")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("gui", help="open the window (default)")
    s = sub.add_parser("status"); s.add_argument("--json", action="store_true")
    ls = sub.add_parser("list", help="print every tweak"); ls.add_argument("--format", choices=["text", "json", "md"], default="text")
    am = sub.add_parser("apply-mode")
    am.add_argument("--mode", choices=MODES, default=DEFAULT_MODE)
    am.add_argument("--dry-run", action="store_true")
    am.add_argument("--from-playbook", action="store_true", help="always exit 0 so a soft failure does not stop the wizard")
    am.add_argument("--include", default=None); am.add_argument("--exclude", default=None); am.add_argument("--force", default=None)
    o = sub.add_parser("opt", help="record a wizard choice before apply-mode")
    o.add_argument("kind", choices=["keep", "remove", "defender", "updates", "mitigations"])
    o.add_argument("value")
    d = sub.add_parser("defender"); d.add_argument("action", choices=["status", "remove", "restore"])
    u = sub.add_parser("updates")
    u.add_argument("--state", choices=updates.STATES); u.add_argument("--days", type=int, default=90)
    u.add_argument("--drivers-off", action="store_true"); u.add_argument("--drivers-on", action="store_true")
    u.add_argument("--window", type=int, metavar="HOURS"); u.add_argument("--maintain", action="store_true")
    sub.add_parser("maintain", help="re-pause updates when a window has expired (runs at logon)")
    sub.add_parser("baseline"); sub.add_parser("after"); sub.add_parser("after-first-run")
    sub.add_parser("revert-all")
    sub.add_parser("install"); sub.add_parser("uninstall")
    b = sub.add_parser("browser"); b.add_argument("action", choices=["install"]); b.add_argument("name", choices=sorted(browser.BROWSERS))
    return p


NEEDS_ADMIN = {"after-first-run", "browser", "apply-mode", "opt", "defender", "updates", "maintain", "revert-all", "install", "uninstall", "baseline", "after"}


def cmd_opt(eng, kind, value):
    sel, st = eng.selection(), eng.state.data
    inc, exc, force = set(sel["include"]), set(sel["exclude"]), set(sel["force"])
    if kind == "keep":
        for tid in KEEP_MAP.get(value, []):
            exc.add(tid); inc.discard(tid)
    elif kind == "remove":
        for tid in REMOVE_MAP.get(value, []):
            inc.add(tid); exc.discard(tid)
    elif kind == "defender":
        st["settings"]["defender"] = value
    elif kind == "updates":
        st["settings"]["updates"] = value
    elif kind == "mitigations":
        if value == "off":
            inc.add("mitigations_off"); exc.discard("mitigations_off"); force.add("mitigations_off")
        elif value == "keep":
            exc.add("mitigations_off"); inc.discard("mitigations_off")
        else:
            exc.discard("mitigations_off"); inc.discard("mitigations_off"); force.discard("mitigations_off")
    sel["include"], sel["exclude"], sel["force"] = sorted(inc), sorted(exc), sorted(force)
    eng.state.save()
    eng.log(f"recorded {kind} = {value}", "dim")


def cmd_list(fmt):
    if fmt == "json":
        print(json.dumps(tweaks.TWEAKS, indent=1)); return
    if fmt == "md":
        print(markdown_list()); return
    for t in tweaks.TWEAKS:
        print(f"{t['id']:44} {str(t.get('min_mode') or 'optional'):10} {t['evidence']:10} {t['name']}")


def markdown_list():
    out = [f"# quietOS {APP_VERSION} tweak list", "",
           "Generated from the tweak catalogue. Modes include everything from the modes below them.", ""]
    cats = {}
    for t in tweaks.TWEAKS:
        cats.setdefault(t["category"], []).append(t)
    for cat in sorted(cats):
        out += [f"## {cat}", "", "| Tweak | From mode | Evidence | Undo | Source |", "|---|---|---|---|---|"]
        for t in cats[cat]:
            lo = t.get("min_mode") or "optional only"
            hi = t.get("max_mode")
            span = lo + (f" (only up to {hi})" if hi else "")
            out.append(f"| {t['name']} | {span} | {t['evidence']} | {t['reversible']} | {t.get('source', 'quietOS')} |")
        out.append("")
    return "\n".join(out)


def launcher():
    """(program, leading args) that start the installed quietOS: the exe, or pythonw -m quietos."""
    if getattr(sys, "frozen", False):
        return os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), APP_NAME, "quietOS.exe"), []
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return (pyw if os.path.exists(pyw) else sys.executable), ["-m", "quietos"]


def cmd_install(eng):
    prog, lead = launcher()
    frozen = getattr(sys, "frozen", False)
    if frozen:
        target = os.path.dirname(prog)
        os.makedirs(target, exist_ok=True)
        if os.path.abspath(sys.executable).lower() != prog.lower():
            import shutil
            shutil.copyfile(sys.executable, prog)
    lnk = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs", "quietOS.lnk")
    icon = prog + ",0" if frozen else str(paths.res("theme", "quietOS.ico"))
    eng.system.ps(
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');$s.TargetPath='{prog}';"
        f"$s.Arguments='{' '.join(lead)}';$s.IconLocation='{icon}';$s.WorkingDirectory='{os.path.dirname(prog)}';"
        "$s.Description='quietOS';$s.Save()")

    def tr(sub):
        return '"%s" %s' % (prog, " ".join(lead + [sub]))
    eng.system.run(["schtasks.exe", "/Create", "/TN", "quietOS maintenance", "/TR", tr("maintain"),
                    "/SC", "ONLOGON", "/RU", "SYSTEM", "/RL", "HIGHEST", "/F"], timeout=60)
    eng.system.run(["schtasks.exe", "/Create", "/TN", "quietOS first measurement", "/TR", tr("after-first-run"),
                    "/SC", "ONLOGON", "/DELAY", "0004:00", "/RU", "SYSTEM", "/RL", "HIGHEST", "/F"], timeout=60)
    eng.log(f"installed: Start menu shortcut and maintenance tasks ({'exe' if frozen else 'python'} launcher)", "ok")
    return 0


def cmd_uninstall(eng):
    eng.system.run(["schtasks.exe", "/Delete", "/TN", "quietOS maintenance", "/F"], timeout=60)
    lnk = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs", "quietOS.lnk")
    try:
        os.remove(lnk)
    except OSError:
        pass
    eng.log("removed the maintenance task and the Start Menu shortcut. Settings changed by quietOS stay as they are; "
            "use 'revert-all' first if you want them undone.", "ok")
    return 0


def main(argv=None):
    _fix_streams()
    argv = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)
    cmd = args.cmd or "gui"
    if cmd == "list":
        cmd_list(args.format); return 0
    if cmd == "gui":
        if paths.IS_WIN and not is_admin() and "--no-elevate" not in argv:
            if relaunch_elevated(argv):
                return 0
        from .gui import run_gui
        return run_gui()
    if paths.IS_WIN and cmd in NEEDS_ADMIN and not is_admin():
        if relaunch_elevated(argv):
            return 0
        print("administrator rights are required"); return 1
    log = FileLogger()
    eng = Engine(log=log)
    if cmd == "status":
        st = eng.status()
        if args.json:
            print(json.dumps(st, indent=1))
        else:
            print(f"mode: {st['mode']}  applied tweaks: {st['applied']}  defender: {st['defender']['state']}  updates: {st['updates']['state']}")
        return 0
    if cmd == "apply-mode":
        summary = eng.apply_mode(args.mode, include=_csv(args.include) if args.include is not None else None,
                                 exclude=_csv(args.exclude) if args.exclude is not None else None,
                                 force=_csv(args.force) if args.force is not None else None, dry=args.dry_run)
        return 0 if args.from_playbook else (1 if summary["failed"] else 0)
    if cmd == "browser":
        ok, msg = browser.install(eng.system, args.name, log)
        log(msg, "ok" if ok else "err")
        return 0
    if cmd == "opt":
        cmd_opt(eng, args.kind, args.value); return 0
    if cmd == "defender":
        if args.action == "status":
            print(json.dumps(defender.status(eng.system))); return 0
        ok, msg = eng.set_defender("removed" if args.action == "remove" else "present")
        log(msg, "ok" if ok else "err"); return 0 if ok else 1
    if cmd == "updates":
        if args.drivers_off or args.drivers_on:
            updates.set_drivers_off(eng.system, eng.state, args.drivers_off, log)
        if args.state:
            log(eng.set_updates(args.state, args.days), "ok")
        if args.window:
            log(updates.open_window(eng.system, eng.state, args.window, log), "ok")
        if args.maintain:
            updates.maintain(eng.system, eng.state, log)
        return 0
    if cmd == "maintain":
        r = updates.maintain(eng.system, eng.state, log)
        eng.on_startup()
        return 0
    if cmd == "baseline":
        log(json.dumps(eng.capture_baseline()), "ok"); return 0
    if cmd == "after":
        log(json.dumps(eng.capture_after()), "ok"); return 0
    if cmd == "after-first-run":
        # runs once, a few minutes after the first logon following the playbook
        eng.on_startup()
        log(json.dumps(eng.capture_after()), "ok")
        eng.system.run(["schtasks.exe", "/Delete", "/TN", "quietOS first measurement", "/F"], timeout=60)
        return 0
    if cmd == "revert-all":
        eng.revert_all(); return 0
    if cmd == "install":
        return cmd_install(eng)
    if cmd == "uninstall":
        return cmd_uninstall(eng)
    return 0


if __name__ == "__main__":
    sys.exit(main())
