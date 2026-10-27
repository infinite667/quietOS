"""
The engine: works out what a mode needs, applies it, reverts what no longer belongs, and records
everything it touched so it can be put back. The GUI, the command line and the playbook all use this.
"""
import time

from . import defender, hardware, metrics, ops, updates
from .ops import Ctx
from .state import State
from .system import get_system
from .tweaks import BY_ID, MODES, TWEAKS, DEFAULT_MODE, effective_ids, mode_default_setting


def _noop_log(msg, tag="out"):
    print(msg)


class Engine:
    def __init__(self, system=None, state=None, log=None, progress=None):
        self.system = system or get_system()
        self.state = state or State(system=self.system)
        self.log = log or _noop_log
        self.progress = progress or (lambda f: None)
        self._hw = None
        self.ctx = Ctx(self.system, self._ctx_log, self.hw)

    # ------------------------------------------------------------------ helpers
    def _ctx_log(self, msg, tag="out"):
        self.log(msg, tag)

    def hw(self):
        if self._hw is None:
            self._hw = hardware.collect(self.system)
        return self._hw

    def selection(self):
        return self.state.data["selection"]

    def desired_setting(self, which, mode):
        override = self.state.data["settings"].get(which)
        return override or mode_default_setting(which, mode)

    # ------------------------------------------------------------------ planning
    def plan(self, mode, selection=None):
        sel = selection if selection is not None else self.selection()
        target = effective_ids(mode, sel)
        applied = self.state.applied_ids()
        to_apply = [t["id"] for t in TWEAKS if t["id"] in target and t["id"] not in applied]
        to_revert = [t["id"] for t in reversed(TWEAKS) if t["id"] in applied and t["id"] not in target]
        stale = [i for i in applied if i not in BY_ID]            # tweaks removed from newer manifests
        return to_apply, to_revert, stale

    def skip_reason(self, tw):
        b = self.system.build()
        if not (tw["min_build"] <= b <= tw["max_build"]) or not ops.build_ok(tw.get("builds"), b):
            return f"not for this Windows build ({b})"
        if tw.get("condition") and tw["id"] not in self.selection().get("force", []):
            ok, why = hardware.check_condition(tw["condition"], self.hw())
            if not ok:
                return why
        return None

    # ------------------------------------------------------------------ one tweak
    def apply_tweak(self, tid):
        tw = BY_ID[tid]
        self.log(f"› {tw['name']}", "info")
        why = self.skip_reason(tw)
        if why:
            self.log(f"  – skipped: {why}", "dim")
            self.state.mark_applied(tid, {"ops": [], "entries": []}, skipped=why)
            return "skipped"
        entries, errors, done = [], [], 0
        for op in tw["ops"]:
            try:
                entries.append(ops.apply_op(op, self.ctx))
                done += 1
            except Exception as e:
                entries.append({"skipped": "error"})
                errors.append(f"{op['t']}: {e}")
        if done == 0:
            self.log("  ✗ failed: " + (errors[0] if errors else "nothing applied"), "err")
            return "failed"
        self.state.mark_applied(tid, {"ops": tw["ops"], "entries": entries})
        if errors:
            self.log(f"  ✓ done with {len(errors)} warning(s): {errors[0]}", "warn")
        else:
            self.log("  ✓ done", "ok")
        return "applied"

    def revert_tweak(self, tid):
        snap = self.state.data["snapshots"].get(tid)
        name = BY_ID[tid]["name"] if tid in BY_ID else tid
        self.log(f"‹ undo: {name}", "info")
        errors = 0
        if snap:
            for op, entry in reversed(list(zip(snap["ops"], snap["entries"]))):
                try:
                    ops.revert_op(op, entry, self.ctx)
                except Exception as e:
                    errors += 1
                    self.log(f"    warning: {e}", "warn")
        self.state.mark_reverted(tid)
        self.log("  ✓ restored" if not errors else f"  ✓ restored with {errors} warning(s)", "ok" if not errors else "warn")

    # ------------------------------------------------------------------ modes
    def apply_mode(self, mode, include=None, exclude=None, force=None, dry=False):
        if mode not in MODES:
            raise ValueError("unknown mode " + mode)
        sel = self.selection()
        if include is not None:
            sel["include"] = sorted(set(include))
        if exclude is not None:
            sel["exclude"] = sorted(set(exclude))
        if force is not None:
            sel["force"] = sorted(set(force))
        to_apply, to_revert, stale = self.plan(mode)
        summary = {"mode": mode, "applied": [], "reverted": [], "skipped": [], "failed": [],
                   "restart": False, "notes": [], "dry": dry}

        self.log(f"=== quietOS {mode} mode{' (preview only)' if dry else ''}: "
                 f"{len(to_apply)} to apply, {len(to_revert)} to undo ===", "info")
        total = len(to_apply) + len(to_revert) + 2
        step = 0

        def tick():
            nonlocal step
            step += 1
            self.progress(step / total)

        if dry:
            for tid in to_revert:
                self.log(f"‹ would undo: {BY_ID[tid]['name']}", "dim")
            for tid in to_apply:
                why = self.skip_reason(BY_ID[tid])
                self.log(f"› would apply: {BY_ID[tid]['name']}" + (f"  (would skip: {why})" if why else ""), "dim")
            self.log(f"Defender target: {self.desired_setting('defender', mode)}   Updates target: {self.desired_setting('updates', mode)}", "dim")
            self.progress(1.0)
            return summary

        for tid in stale:
            self.state.mark_reverted(tid)
        for tid in to_revert:
            self.revert_tweak(tid)
            summary["reverted"].append(tid)
            summary["restart"] |= bool(BY_ID.get(tid, {}).get("restart"))
            tick()
        for tid in to_apply:
            result = self.apply_tweak(tid)
            if result == "applied":
                summary["applied"].append(tid)
                summary["restart"] |= bool(BY_ID[tid].get("restart"))
            elif result == "skipped":
                summary["skipped"].append(tid)
            else:
                summary["failed"].append(tid)
            tick()
            self.state.save()

        self._apply_settings(mode, summary)
        tick()
        self.state.data["mode"] = mode
        self.state.log_event("mode", mode=mode, applied=len(summary["applied"]), reverted=len(summary["reverted"]))
        self.state.save()
        tick()
        self.log(f"=== done: {len(summary['applied'])} applied, {len(summary['reverted'])} undone, "
                 f"{len(summary['skipped'])} skipped, {len(summary['failed'])} failed ===",
                 "ok" if not summary["failed"] else "warn")
        if summary["restart"] or self.state.data["defender"].get("pending_restart"):
            self.log("Restart your PC to finish applying everything.", "warn")
        return summary

    def _apply_settings(self, mode, summary):
        want = self.desired_setting("defender", mode)
        cur = self.state.data["defender"]["state"]
        if want != cur:
            self.log("› Windows Defender: " + ("remove" if want == "removed" else "restore"), "info")
            ok, msg = (defender.remove(self.system, self.state, self._ctx_log) if want == "removed"
                       else defender.restore(self.system, self.state, self._ctx_log))
            self.log(("  ✓ " if ok else "  ✗ ") + msg, "ok" if ok else "err")
            if ok:
                summary["restart"] = True
            else:
                summary["failed"].append("defender")
                summary["notes"].append(msg)
        want_u = self.desired_setting("updates", mode)
        cur_u = self.state.data["updates"]["state"]
        if want_u != cur_u:
            self.log(f"› Windows Update: {want_u}", "info")
            try:
                msg = updates.set_state(self.system, self.state, want_u, self.state.data["updates"].get("pause_days", 90), self._ctx_log)
                self.log("  ✓ " + msg, "ok")
            except Exception as e:
                self.log(f"  ✗ failed: {e}", "err")
                summary["failed"].append("updates")

    def revert_all(self):
        """Put everything quietOS changed back."""
        for tid in [t["id"] for t in reversed(TWEAKS) if t["id"] in self.state.applied_ids()]:
            self.revert_tweak(tid)
        if self.state.data["defender"]["state"] == "removed":
            defender.restore(self.system, self.state, self._ctx_log)
        if self.state.data["updates"]["state"] != "normal":
            updates.set_state(self.system, self.state, "normal", log=self._ctx_log)
        self.state.data["mode"] = None
        self.state.save()

    # ------------------------------------------------------------------ settings from the app
    def set_defender(self, want):
        mode = self.state.data["mode"] or DEFAULT_MODE
        self.state.data["settings"]["defender"] = want
        cur = self.state.data["defender"]["state"]
        if want == cur:
            return True, "Defender is already " + ("removed." if want == "removed" else "present.")
        ok, msg = (defender.remove(self.system, self.state, self._ctx_log) if want == "removed"
                   else defender.restore(self.system, self.state, self._ctx_log))
        if not ok:
            self.state.data["settings"]["defender"] = None
        self.state.save()
        return ok, msg

    def set_updates(self, name, days=90):
        self.state.data["settings"]["updates"] = name
        msg = updates.set_state(self.system, self.state, name, days, self._ctx_log)
        return msg

    # ------------------------------------------------------------------ measurements
    def capture_baseline(self):
        d = metrics.capture(self.system, "before", "taken while the installer is still running (reads slightly high)")
        self.state.data["baseline"] = d
        self.state.save()
        return d

    def capture_after(self):
        d = metrics.capture(self.system, "after", "taken after restart and idle")
        self.state.data["after"] = d
        self.state.save()
        return d

    def status(self):
        s = self.state.data
        return {
            "mode": s["mode"], "applied": len(s["applied"]),
            "defender": s["defender"], "updates": s["updates"],
            "baseline": s["baseline"], "after": s["after"],
            "compare": metrics.compare(s["baseline"], s["after"]),
            "restart_pending": s["defender"].get("pending_restart", False),
        }

    # ------------------------------------------------------------------ startup housekeeping
    def on_startup(self):
        """Clear the 'restart pending' flag once the machine has actually restarted."""
        try:
            import psutil
            boot = psutil.boot_time()
        except Exception:
            return
        d = self.state.data["defender"]
        if d.get("pending_restart") and boot > d.get("ts", 0):
            d["pending_restart"] = False
            self.state.save()
