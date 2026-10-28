#!/usr/bin/env python3
"""
Convert selected Atlas playbook task files (GPLv3) into quietOS tweak data.

Usage:  python tools/import_atlas.py <path-to-Atlas-checkout> > src/quietos/data/atlas_tweaks.json

Only declarative actions are imported (registry values, service start types,
scheduled tasks). Anything that needs a script (powerShell/run/cmd) or deletes
whole registry keys is skipped on purpose, because it cannot be reverted from
a snapshot. Skipped actions are reported on stderr so nothing is silently lost.

Each imported tweak keeps its source file in the "source" field.
"""
import json
import os
import re
import sys

import yaml


def _construct(loader, suffix, node):
    d = {"_t": suffix.rstrip(":")}
    if isinstance(node, yaml.MappingNode):
        d.update(loader.construct_mapping(node, deep=True))
    return d


yaml.SafeLoader.add_multi_constructor("!", _construct)

# (relative path under src/playbook/Configuration/tweaks, lowest mode, category, evidence)
# Modes: optimized < gaming < extreme ; None = optional only (never part of a mode).
# Evidence: documented (policy documented by Microsoft/ADMX), claimed (Atlas claim, not measured by us),
#           preference (taste / usability, no performance claim)
SELECTION = [
    # ---- privacy & telemetry (optimized)
    ("privacy/disable-activity-feed", "optimized", "Privacy", "documented"),
    ("privacy/disable-app-launch-tracking", "optimized", "Privacy", "documented"),
    ("privacy/disable-device-monitoring", "optimized", "Privacy", "documented"),
    ("privacy/disable-experimentation", "optimized", "Privacy", "documented"),
    ("privacy/disable-online-speech-recognition", "optimized", "Privacy", "documented"),
    ("privacy/disable-perf-track", "optimized", "Privacy", "documented"),
    ("privacy/disable-privacy-experience", "optimized", "Privacy", "documented"),
    ("privacy/disable-rsop-logging", "optimized", "Privacy", "documented"),
    ("privacy/disable-speech-auto-updates", "optimized", "Privacy", "documented"),
    ("privacy/disable-tailored-experiences", "optimized", "Privacy", "documented"),
    ("privacy/disable-user-tracking", "optimized", "Privacy", "documented"),
    ("privacy/disable-web-lang-list-access", "optimized", "Privacy", "documented"),
    ("privacy/disable-win-error-reporting", "optimized", "Privacy", "documented"),
    ("privacy/disallow-user-activity-upload", "optimized", "Privacy", "documented"),
    ("privacy/search-settings", "optimized", "Privacy", "documented"),
    ("privacy/advertising/disable-advertising-info", "optimized", "Privacy", "documented"),
    ("privacy/advertising/disable-sync-provider-notifs", "optimized", "Privacy", "documented"),
    ("privacy/apps/disable-nvidia-telemetry", "optimized", "Privacy", "documented"),
    ("privacy/apps/disable-office-telemetry", "optimized", "Privacy", "documented"),
    ("privacy/cloud/disable-setting-sync", "optimized", "Privacy", "documented"),
    ("privacy/cloud/disable-suggest-ways-to-finish-setup", "optimized", "Privacy", "documented"),
    ("privacy/cloud/disallow-message-cloud-sync", "optimized", "Privacy", "documented"),
    ("privacy/telemetry/disable-activation-telemetry", "optimized", "Privacy", "documented"),
    ("privacy/telemetry/disable-ceip", "optimized", "Privacy", "documented"),
    ("privacy/telemetry/disable-diagnostic-tracing", "optimized", "Privacy", "documented"),
    ("privacy/telemetry/disable-input-telemetry", "optimized", "Privacy", "documented"),
    ("privacy/telemetry/disallow-data-collection", "optimized", "Privacy", "documented"),
    ("debloat/config-content-delivery", "optimized", "Privacy", "documented"),
    ("debloat/disable-scheduled-tasks", "optimized", "Privacy", "documented"),
    # ---- usability / ads (optimized)
    ("qol/disable-tips", "optimized", "Annoyances", "preference"),
    ("qol/disable-settings-tips", "optimized", "Annoyances", "preference"),
    ("qol/disable-windows-feedback", "optimized", "Annoyances", "preference"),
    ("qol/disable-windows-spotlight", "optimized", "Annoyances", "preference"),
    ("qol/disable-win11-settings-banner", "optimized", "Annoyances", "preference"),
    ("qol/shell/no-recommendations-start-menu", "optimized", "Annoyances", "preference"),
    ("qol/taskbar/disable-copilot", "optimized", "Annoyances", "documented"),
    ("qol/taskbar/disable-windows-chat", "optimized", "Annoyances", "documented"),
    ("qol/taskbar/hide-meet-now", "optimized", "Annoyances", "preference"),
    ("qol/taskbar/disable-news-and-interests", "optimized", "Annoyances", "documented"),
    ("qol/taskbar/end-task", "optimized", "Taskbar", "documented"),
    ("qol/taskbar/disable-cloud-optimized-content", "optimized", "Annoyances", "preference"),
    ("qol/startup-shutdown/disable-startup-delay", "optimized", "Performance", "claimed"),
    ("qol/shell/disable-menu-delay", "optimized", "Performance", "preference"),
    # ---- windows update behaviour that is not the pause itself (optimized)
    ("qol/windows-update/disable-auto-reboot", "optimized", "Windows Update", "documented"),
    ("qol/windows-update/disable-delivery-optimization", "optimized", "Windows Update", "documented"),
    ("qol/windows-update/disable-insider", "optimized", "Windows Update", "documented"),
    ("qol/windows-update/disable-msrt-telemetry", "optimized", "Windows Update", "documented"),
    ("qol/windows-update/disable-nagging", "optimized", "Windows Update", "preference"),
    # ---- performance & hardening (optimized)
    ("performance/config-mmcss", "optimized", "Performance", "documented"),
    ("performance/respect-power-modes-search", "optimized", "Performance", "documented"),
    ("networking/shares/restrict-anonymous-access", "optimized", "Security hardening", "documented"),
    ("networking/shares/restrict-anonymous-enumeration", "optimized", "Security hardening", "documented"),
    ("security/block-anonymous-enum-sam", "optimized", "Security hardening", "documented"),
    ("security/disable-remote-assistance", "optimized", "Security hardening", "documented"),
    # ---- gaming
    ("privacy/disable-pca", "gaming", "Privacy", "documented"),
    ("performance/disable-background-apps", "gaming", "Performance", "claimed"),
    ("performance/system/win32-priority-separation", "gaming", "Performance", "claimed"),
    ("performance/config-automatic-maintenance", "gaming", "Performance", "claimed"),
    ("networking/shares/disable-smb-bandwidth-throttling", "gaming", "Performance", "claimed"),
    ("qol/disable-mouse-accel", "gaming", "Gaming", "preference"),
    ("qol/disable-dynamic-lighting", "gaming", "Gaming", "preference"),
    ("qol/startup-shutdown/decrease-shutdown-time", "gaming", "Performance", "claimed"),
    ("qol/system/disable-wpbt", "gaming", "Security hardening", "documented"),
    # ---- extreme
    ("qol/visual-effects", "extreme", "Performance", "claimed"),
    # ---- optional only (never part of a mode, user can switch on)
    ("qol/explorer/show-files", None, "Explorer", "preference"),
    ("qol/explorer/open-to-this-pc", None, "Explorer", "preference"),
    ("qol/explorer/enable-long-paths", None, "Explorer", "preference"),
    ("qol/explorer/classic-search", None, "Explorer", "preference"),
    ("qol/explorer/hide-frequently-used-items", None, "Explorer", "preference"),
    ("qol/taskbar/set-to-left", None, "Taskbar", "preference"),
    ("qol/taskbar/hide-task-view", None, "Taskbar", "preference"),
    ("qol/taskbar/disable-desktop-peek", None, "Taskbar", "preference"),
    ("qol/shell/disable-aero-shake", None, "Explorer", "preference"),
    ("qol/disable-store-auto-updates", None, "Annoyances", "preference"),
    ("qol/disable-spell-checking", None, "Annoyances", "preference"),
]

TYPE_MAP = {"REG_DWORD", "REG_SZ", "REG_EXPAND_SZ", "REG_QWORD", "REG_BINARY", "REG_MULTI_SZ"}


def conv_value(data, typ):
    if typ in ("REG_DWORD", "REG_QWORD"):
        s = str(data).strip()
        return int(s, 16) if s.lower().startswith("0x") else int(s)
    if typ == "REG_BINARY":
        return re.sub(r"[^0-9a-fA-F]", "", str(data))
    if typ == "REG_MULTI_SZ":
        return str(data).split("\\0") if "\\0" in str(data) else [str(data)]
    return str(data)


def slug(path):
    return re.sub(r"[^a-z0-9]+", "_", path.lower()).strip("_")


def main(atlas):
    base = os.path.join(atlas, "src", "playbook", "Configuration", "tweaks")
    out, report = [], []
    for rel, mode, cat, evidence in SELECTION:
        p = os.path.join(base, rel + ".yml")
        if not os.path.exists(p):
            report.append(f"MISSING {rel}")
            continue
        doc = yaml.safe_load(open(p, encoding="utf-8"))
        ops, skipped = [], []
        for a in doc.get("actions") or []:
            t = a.get("_t")
            if a.get("option") or "Offline" in str(a.get("path", "")):
                skipped.append(f"{t}(option/offline)")
                continue
            if t == "registryValue":
                typ = a.get("type", "REG_DWORD")
                op = {"t": "reg", "path": a["path"], "name": a["value"]}
                if a.get("operation") == "delete":
                    op["delete"] = True
                else:
                    if typ not in TYPE_MAP:
                        skipped.append(f"registryValue type {typ}")
                        continue
                    op.update({"type": typ, "data": conv_value(a["data"], typ)})
                if a.get("builds"):
                    op["builds"] = a["builds"]
                ops.append(op)
            elif t == "service" and a.get("operation") == "change":
                ops.append({"t": "svc", "name": a["name"], "start": int(a["startup"])})
            elif t == "scheduledTask" and a.get("operation") == "disable":
                ops.append({"t": "task", "path": a["path"]})
            else:
                skipped.append(t)
        if not ops:
            report.append(f"EMPTY   {rel} (skipped: {skipped})")
            continue
        out.append({
            "id": "atlas_" + slug(rel),
            "name": doc.get("title", rel),
            "desc": doc.get("description", ""),
            "category": cat,
            "min_mode": mode,
            "evidence": evidence,
            "source": "Atlas: tweaks/" + rel + ".yml",
            **({"builds": doc["builds"]} if doc.get("builds") else {}),
            "ops": ops,
        })
        report.append(f"ok      {rel}: {len(ops)} ops" + (f"  (skipped: {sorted(set(skipped))})" if skipped else ""))
    print(json.dumps(out, indent=1))
    sys.stderr.write("\n".join(report) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
