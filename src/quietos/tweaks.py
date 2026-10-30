"""
The single list of everything quietOS can change.

Each tweak:
  id, name, desc, category
  min_mode / max_mode : lowest and highest mode that include it by default
                        (None min_mode = optional only, never part of a mode)
  evidence            : documented | claimed | preference | reasoned
                        documented  - a Microsoft policy / setting with public documentation
                        claimed     - a performance claim made by Atlas/ReviOS that we have not measured
                        preference  - usability or taste, no performance claim
                        reasoned    - our own reasoning, to be confirmed by measurement
  reversible          : reversible | restart | reinstall | hard
  conflicts           : ids of tweaks that must not be active together with this one (this one wins)
  restart             : True if a reboot is needed for it to take effect
  min_build/max_build : Windows build range it applies to
  condition           : name of a hardware check (see hardware.check_condition)
  ops                 : list of operations, see ops.py
"""
import json
import sys
from pathlib import Path

from . import theme

MODES = ["normal", "optimized", "gaming", "extreme"]
MODE_BLURB = {
    "normal": "Default Windows with the quietOS black theme and wallpaper. Nothing else changes.",
    "optimized": "Privacy and ad policies, safe app removal, safe services, the quietOS Power Plan. Defender stays on.",
    "gaming": "Optimized plus Edge, OneDrive, Outlook and Teams removed, Defender removed, updates paused, "
              "quietOS Ultra power plan, VBS off, NVIDIA profile.",
    "extreme": "Gaming plus the most aggressive process and service reduction. Some features stop working.",
}
DEFAULT_SETTINGS = {
    "defender": {"normal": "present", "optimized": "present", "gaming": "removed", "extreme": "removed"},
    "updates": {"normal": "normal", "optimized": "normal", "gaming": "paused", "extreme": "paused"},
}
DEFAULT_MODE = "gaming"


def mode_index(mode):
    return MODES.index(mode)


def _svc(names, start=4):
    return [{"t": "svc", "name": n, "start": start} for n in names]


def _appx(names):
    return [{"t": "appx", "names": names}]


CUSTOM = [
    # ------------------------------------------------------------------ appearance (every mode)
    dict(id="theme_dark", name="quietOS dark theme and wallpaper",
         desc="Dark mode with the dark 'Storm' accent colour (fixes the white taskbar on Windows 11), a taskbar colour reapply after theme activation, quietOS wallpaper, and standard desktop icons: This PC, User Files, Recycle Bin.",
         category="Appearance", min_mode="normal", evidence="preference", reversible="reversible",
         ops=theme.REG_OPS + [{"t": "theme"}] + theme.ACCENT_OPS + theme.DESKTOP_ICON_OPS),
    dict(id="classic_menu", name="Classic right-click menu (Windows 11)",
         desc="Brings back the full context menu without 'Show more options'. Takes effect after Explorer restarts.",
         category="Appearance", min_mode=None, evidence="preference", reversible="reversible", min_build=22000,
         ops=[{"t": "regkey", "path": r"HKCU\Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32"}]),
    dict(id="transparency_off", name="Turn off transparency effects",
         desc="Disables the blur and transparency in Start, the taskbar and windows.",
         category="Appearance", min_mode=None, evidence="preference", reversible="reversible",
         ops=[{"t": "reg", "path": theme.PERS, "name": "EnableTransparency", "type": "REG_DWORD", "data": 0}]),
    # ------------------------------------------------------------------ power
    dict(id="power_quiet", name="quietOS Power Plan",
         desc="The high-performance power plan of quietOS. Based on High Performance; display and sleep timers stay at Windows defaults.",
         category="Power", min_mode="optimized", max_mode="optimized", evidence="claimed", reversible="reversible",
         ops=[{"t": "powerplan", "plan": "quiet"}]),
    dict(id="power_ultra", name="quietOS Ultra power plan",
         desc="The ultimate performance a Windows device can deliver. No power saving. Best on desktops; laptops draw more power and run warmer.",
         category="Power", min_mode="gaming", evidence="claimed", reversible="reversible",
         ops=[{"t": "powerplan", "plan": "ultra"}]),
    dict(id="hibernate_off", name="Disable hibernation and Fast Startup",
         desc="Frees disk space (hiberfil.sys) and makes shutdown a real shutdown. Skipped on laptops.",
         category="Power", min_mode="gaming", evidence="preference", reversible="restart", restart=True,
         condition="desktop_only",
         ops=[{"t": "hibernate"},
              {"t": "reg", "path": r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power",
               "name": "HiberbootEnabled", "type": "REG_DWORD", "data": 0}]),
    # ------------------------------------------------------------------ security-related performance
    dict(id="vbs_off", name="Disable Memory Integrity (VBS / HVCI)",
         desc="Microsoft documents virtualization-based security as a possible gaming performance cost. Removes a kernel protection. Restart required.",
         category="Security trade-offs", min_mode="gaming", evidence="documented", reversible="restart", restart=True,
         ops=[{"t": "reg", "path": r"HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
               "name": "Enabled", "type": "REG_DWORD", "data": 0},
              {"t": "reg", "path": r"HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard",
               "name": "EnableVirtualizationBasedSecurity", "type": "REG_DWORD", "data": 0}]),
    dict(id="mitigations_off", name="Disable Spectre/Meltdown mitigations (CPU-aware)",
         desc="Only applied on older CPUs where the cost is meaningful; skipped on newer CPUs where the gain is negligible. Reduces security.",
         category="Security trade-offs", min_mode="gaming", evidence="claimed", reversible="restart", restart=True,
         condition="cpu_mitigations",
         ops=[{"t": "reg", "path": r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
               "name": "FeatureSettingsOverride", "type": "REG_DWORD", "data": 3},
              {"t": "reg", "path": r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
               "name": "FeatureSettingsOverrideMask", "type": "REG_DWORD", "data": 3}]),
    # ------------------------------------------------------------------ services
    dict(id="svc_telemetry", name="Telemetry and diagnostics services",
         desc="DiagTrack, diagnostics hub, error reporting, Intel telemetry.",
         category="Services", min_mode="optimized", evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["DiagTrack", "diagnosticshub.standardcollector.service", "WerSvc", "wercplsupport", "Telemetry"])),
    dict(id="svc_common", name="Services both Atlas and ReviOS disable",
         desc="Distributed link tracking, program compatibility assistant, UCPD, GPU energy driver, NetBT, event collector, Insider service, activity moderator, OneSync.",
         category="Services", min_mode="gaming", evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["OneSyncSvc", "TrkWks", "PcaSvc", "UCPD", "GpuEnergyDrv", "NetBT", "Wecsvc", "wisvc", "dam"])),
    dict(id="svc_extra", name="Extra services (Extreme)",
         desc="Diagnostic hosts, tcpipreg, fax, maps, retail demo, parental controls, phone, NFC payments, geolocation, hotspot, wallet, SMS router.",
         category="Services", min_mode="extreme", evidence="reasoned", reversible="restart", restart=True,
         ops=_svc(["WdiServiceHost", "WdiSystemHost", "tcpipreg", "Fax", "MapsBroker", "RetailDemo", "WpcMonSvc",
                   "PhoneSvc", "SEMgrSvc", "lfsvc", "icssvc", "WalletService", "SmsRouter"])),
    dict(id="svchost_split", name="Keep services grouped in shared svchost processes",
         desc="Experimental Extreme grouping: targets only running shared Win32 svchost services, excluding critical and gaming-related services. May lower PID count without meaningfully reducing private memory. Reboot, verify and benchmark.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="restart", restart=True, min_build=15063,
         ops=[{"t": "svchost_split"}]),
    dict(id="svc_sysmain", name="Disable SysMain (Superfetch)",
         desc="Extreme only, and only when every drive is an SSD or NVMe. Slows app launches on hard drives, so it is skipped there.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="restart", restart=True, condition="ssd_only",
         ops=_svc(["SysMain"])),
    dict(id="svc_wsearch", name="Disable Windows Search indexing",
         desc="Extreme only. Removes the indexer processes, but Start and Explorer searches get slower.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["WSearch"])),
    dict(id="svc_xbox", name="Disable Xbox services",
         desc="Breaks Game Pass, Game Bar and some Store game sign-ins. Off in every mode; enable it yourself if you want it.",
         category="Xbox", min_mode=None, evidence="preference", reversible="restart", restart=True,
         ops=_svc(["XblAuthManager", "XblGameSave", "XboxGipSvc", "XboxNetApiSvc"])),
    # ------------------------------------------------------------------ apps
    dict(id="appx_ads", name="Remove sponsored third-party apps",
         desc="Disney+, Spotify, TikTok, Facebook, Instagram, Netflix, Candy Crush promo installs.",
         category="Bloatware", min_mode="optimized", evidence="preference", reversible="reinstall",
         ops=_appx(["*Disney*", "*Spotify*", "*TikTok*", "*Facebook*", "*Instagram*", "*Netflix*", "*CandyCrush*"])),
    dict(id="appx_ms_junk", name="Remove preinstalled Microsoft apps",
         desc="News, Weather, Solitaire, Clipchamp, Feedback Hub, Maps, To Do, Cortana, Skype, Office hub and similar. Store, Calculator, Notepad and Photos stay.",
         category="Bloatware", min_mode="optimized", evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.BingNews*", "Microsoft.BingWeather*", "Microsoft.BingSearch*", "Microsoft.GetHelp*",
                    "Microsoft.Getstarted*", "Microsoft.MicrosoftOfficeHub*", "Microsoft.MicrosoftSolitaireCollection*",
                    "Microsoft.People*", "Microsoft.WindowsFeedbackHub*", "Microsoft.ZuneMusic*", "Microsoft.ZuneVideo*",
                    "Clipchamp.Clipchamp*", "Microsoft.Todos*", "Microsoft.PowerAutomateDesktop*",
                    "Microsoft.MixedReality.Portal*", "Microsoft.Microsoft3DViewer*", "Microsoft.MSPaint*",
                    "Microsoft.SkypeApp*", "Microsoft.WindowsMaps*", "Microsoft.549981C3F5F10*", "Microsoft.Windows.Cortana*", "Microsoft.Whiteboard*"])),
    dict(id="appx_outlook", name="Remove the new Outlook",
         desc="The new Outlook for Windows and its PWA. Windows Update is told not to reinstall it.",
         category="Bloatware", min_mode="gaming", evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.OutlookForWindows*", "OutlookPWA*"])),
    dict(id="appx_teams", name="Remove Microsoft Teams (personal)",
         desc="The chat/Teams app that comes with Windows 11.",
         category="Bloatware", min_mode="gaming", evidence="preference", reversible="reinstall",
         ops=_appx(["MSTeams*", "MicrosoftTeams*"])),
    dict(id="appx_copilot", name="Remove the Copilot app",
         desc="The Copilot app (Windows 10 and 11) and the Windows 11 Copilot provider. The app is stopped first, because Windows refuses to remove it while it runs. On Windows 11 it also sets Microsoft's 'Remove Microsoft Copilot app' policy so it is not quietly reinstalled. The taskbar button is handled separately by policy.",
         category="Bloatware", min_mode="gaming", evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.Copilot*", "Microsoft.Windows.Ai.Copilot*"]) + [
             {"t": "reg", "path": r"HKCU\Software\Policies\Microsoft\Windows\WindowsAI", "name": "RemoveMicrosoftCopilotApp",
              "type": "REG_DWORD", "data": 1, "builds": [">=22000"]}]),
    dict(id="appx_devhome_phone", name="Remove Dev Home and Phone Link",
         desc="Dev Home and Phone Link (Your Phone).",
         category="Bloatware", min_mode="gaming", evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.Windows.DevHome*", "Microsoft.YourPhone*"])),
    dict(id="appx_xbox", name="Remove Xbox apps",
         desc="Removes Xbox application UI, including the Game Pass front end. Keeps Xbox identity provider and controller drivers. Game Pass UI requires reinstall.",
         category="Xbox", min_mode=None, evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.XboxApp*", "Microsoft.GamingApp*"])),
    dict(id="appx_xbox_overlays", name="Remove Xbox Game Bar and capture overlays",
         desc="Removes Xbox Gaming Overlay, Game Overlay and voice overlay without removing Xbox authentication and controller drivers. Reinstall to regain Win+G.",
         category="Xbox", min_mode=None, evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.XboxGamingOverlay*", "Microsoft.XboxGameOverlay*", "Microsoft.XboxSpeechToTextOverlay*"])),
    dict(id="appx_photos", name="Remove Photos", desc="The Microsoft Photos app.",
         category="Bloatware", min_mode=None, evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.Windows.Photos*"])),
    dict(id="appx_snipping", name="Remove Snipping Tool", desc="The Snipping Tool (Screen Sketch) app.",
         category="Bloatware", min_mode=None, evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.ScreenSketch*"])),
    dict(id="appx_small_tools", name="Remove Camera, Alarms, Sound Recorder, Sticky Notes, OneNote",
         desc="Small built-in apps many people never open.",
         category="Bloatware", min_mode=None, evidence="preference", reversible="reinstall",
         ops=_appx(["Microsoft.WindowsCamera*", "Microsoft.WindowsAlarms*", "Microsoft.WindowsSoundRecorder*",
                    "Microsoft.MicrosoftStickyNotes*", "Microsoft.Office.OneNote*"])),
    # ------------------------------------------------------------------ components
    dict(id="remove_edge", name="Remove Microsoft Edge and Edge Update",
         desc="Runs Edge's own signed setup.exe --uninstall (after setting the updater's AllowUninstall switch and, if Microsoft refuses outside the EEA, enabling Windows' own regional 'Edge is uninstallable' policy). If Edge is still installed after that, it downloads ONE file, a modified copy of Microsoft's setup.exe that skips the regional check, checks its SHA-256 against a pinned value and runs it (switch off: quietos.ps1 -Cli opt edge-fallback off). Afterwards it deletes the Edge Update services, tasks and folders, Edge's shortcuts and startup entries, and blocks Edge from being installed again. WebView2 is never touched. There is no undo: reinstall Edge from Microsoft if you ever want it.",
         category="Components", min_mode="gaming", evidence="preference", reversible="reinstall",
         ops=[{"t": "svc", "name": "edgeupdate", "start": 4},
              {"t": "svc", "name": "edgeupdatem", "start": 4},
              {"t": "svc", "name": "MicrosoftEdgeElevationService", "start": 4},
              {"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\EdgeUpdate", "name": "Install{56EB18F8-B008-4CBD-B6D2-8C97FE7E9062}", "type": "REG_DWORD", "data": 0},
              {"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\EdgeUpdate", "name": "Update{56EB18F8-B008-4CBD-B6D2-8C97FE7E9062}", "type": "REG_DWORD", "data": 0},
              {"t": "reg", "path": r"HKLM\SOFTWARE\Microsoft\EdgeUpdate", "name": "DoNotUpdateToEdgeWithChromium", "type": "REG_DWORD", "data": 1},
              {"t": "ps",
               "apply": "& '{res}\\scripts\\quietOS-RemoveEdge.ps1'",
               "native": True, "ok_codes": [0],
               "check_absent": ["%ProgramFiles(x86)%\\Microsoft\\Edge\\Application\\msedge.exe"],
               "timeout": 900}]),
    dict(id="edge_no_background", name="Edge: no startup boost and no background mode",
         desc="Microsoft's documented Edge policies StartupBoostEnabled and BackgroundModeEnabled set to off, so Edge does not start msedge.exe processes at sign-in or keep running after you close it. Matters when you keep Edge.",
         category="Performance", min_mode="optimized", evidence="documented", reversible="reversible",
         ops=[{"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\Edge", "name": "StartupBoostEnabled", "type": "REG_DWORD", "data": 0},
              {"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\Edge", "name": "BackgroundModeEnabled", "type": "REG_DWORD", "data": 0}]),
    dict(id="remove_onedrive", name="Remove OneDrive",
         desc="Uninstalls OneDrive. Skipped automatically if any user's OneDrive folder contains files.",
         category="Components", min_mode="gaming", evidence="preference", reversible="reinstall",
         ops=[{"t": "ps",
               "apply": "cmd.exe /c \"{res}\\scripts\\OneDriveRemove.cmd\"",
               "revert": "$s = \"$env:SystemRoot\\SysWOW64\\OneDriveSetup.exe\"; if (-not (Test-Path $s)) { $s = \"$env:SystemRoot\\System32\\OneDriveSetup.exe\" }; if (Test-Path $s) { Start-Process $s -Wait } else { throw 'OneDriveSetup.exe not found; reinstall OneDrive from Microsoft.' }",
               "ok_codes": [0, 6000], "native": True, "check_absent": ["%ProgramFiles%\\Microsoft OneDrive\\OneDrive.exe", "%LocalAppData%\\Microsoft\\OneDrive\\OneDrive.exe"], "timeout": 600}]),
    dict(id="ai_policies", name="Turn off Recall and AI data analysis",
         desc="Policy that stops Windows AI data analysis (Recall).",
         category="Privacy", min_mode="optimized", evidence="documented", reversible="reversible", min_build=26100,
         ops=[{"t": "reg", "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsAI",
               "name": "DisableAIDataAnalysis", "type": "REG_DWORD", "data": 1}]),
    dict(id="ai_recall_feature", name="Remove the Recall optional feature",
         desc="Disables the Recall Windows feature if present. Extreme only.",
         category="Components", min_mode="extreme", evidence="reasoned", reversible="restart", restart=True, min_build=26100,
         ops=[{"t": "dism_feature", "name": "Recall", "enable": False}]),
    dict(id="psv2_off", name="Disable PowerShell 2.0",
         desc="Removes the legacy PowerShell 2.0 engine, a known downgrade-attack path.",
         category="Security hardening", min_mode="optimized", evidence="documented", reversible="restart", restart=True,
         ops=[{"t": "dism_feature", "name": "MicrosoftWindowsPowerShellV2Root", "enable": False}]),
    dict(id="legacy_games", name="Enable DirectPlay and legacy components",
         desc="Helps older games that need DirectPlay.",
         category="Gaming", min_mode="gaming", evidence="documented", reversible="restart", restart=True,
         ops=[{"t": "dism_feature", "name": "DirectPlay", "enable": True},
              {"t": "dism_feature", "name": "LegacyComponents", "enable": True}]),
    dict(id="telemetry_package", name="Remove telemetry components (package)",
         desc="Installs the Atlas NoTelemetry component package (GPLv3). Reversible by uninstalling the package and restarting.",
         category="Privacy", min_mode="gaming", evidence="claimed", reversible="restart", restart=True, min_build=26100,
         ops=[{"t": "package", "cabs": ["Z-Atlas-NoTelemetry-Package"]}]),
    # ------------------------------------------------------------------ graphics
    dict(id="nvidia_profile", name="Apply the quietOS NVIDIA profile",
         desc="Imports the bundled NVIDIA profile (Prefer Maximum Performance, low pre-rendered frames, unlimited shader cache and more). Skipped when no NVIDIA GPU is found.",
         category="Gaming", min_mode="gaming", evidence="claimed", reversible="reversible", condition="nvidia_gpu",
         ops=[{"t": "nvidia"}]),
]


from .tweaks_more import MORE as _MORE  # noqa: E402

CUSTOM = CUSTOM + _MORE


def _load_imported():
    cands = [Path(__file__).resolve().parent / "data" / "atlas_tweaks.json"]
    if getattr(sys, "frozen", False):
        cands.append(Path(getattr(sys, "_MEIPASS", ".")) / "quietos" / "data" / "atlas_tweaks.json")
    data = []
    for c in cands:
        try:
            with open(c, encoding="utf-8") as fh:
                data = json.load(fh)
            break
        except OSError:
            continue
    for t in data:
        t.setdefault("reversible", "reversible")
        t.setdefault("conflicts", [])
        t.setdefault("restart", any(o["t"] == "svc" for o in t["ops"]))
    return data


# 1.0.3: small adjustments to imported tweaks. "optional_ops" marks writes that Windows itself may refuse on some builds
# (protected values); they are tried, but Verify does not flag them as drift.
_OVERRIDES = {
    "atlas_qol_taskbar_set_to_left": {"min_mode": "gaming", "optional_ops": ["TaskbarAl"]},
    "taskbar_widgets_win11_off": {"optional_ops": ["TaskbarDa"]},
}


def _derive(tweaks):
    """Gaming and Extreme hide the taskbar search button completely. That is a copy of the imported search tweak with
    SearchboxTaskbarMode = 0 that replaces it (conflicts) in those modes, so exactly one tweak owns the value."""
    import copy
    out = []
    for t in tweaks:
        out.append(t)
        if t["id"] == "atlas_privacy_search_settings":
            c = copy.deepcopy(t)
            for o in c["ops"]:
                if o.get("name") == "SearchboxTaskbarMode":
                    o["data"] = 0
            c.update(id="search_taskbar_hidden", name="Search: hide the search button on the taskbar",
                     desc="The same privacy settings as 'Configure Search on the Taskbar', but the search button next to Start is hidden completely. Start and Win+S still search. Replaces that tweak while it is on.",
                     min_mode="gaming", conflicts=[t["id"]], evidence="preference", source="quietOS (derived from the imported search tweak)")
            out.append(c)
    return out


def load_all():
    tweaks = _derive(_load_imported()) + [dict(t, source=t.get("source", "quietOS")) for t in CUSTOM]
    for t in tweaks:
        ov = _OVERRIDES.get(t["id"])
        if ov:
            if "min_mode" in ov:
                t["min_mode"] = ov["min_mode"]
            for o in t["ops"]:
                if o.get("name") in ov.get("optional_ops", ()):
                    o["optional"] = True
    seen = set()
    for t in tweaks:
        assert t["id"] not in seen, "duplicate tweak id " + t["id"]
        seen.add(t["id"])
        t.setdefault("max_mode", None)
        t.setdefault("restart", False)
        t.setdefault("min_build", 0)
        t.setdefault("max_build", 99999)
        t.setdefault("condition", None)
    return tweaks


TWEAKS = load_all()
BY_ID = {t["id"]: t for t in TWEAKS}


def in_mode(tweak, mode):
    lo, hi = tweak.get("min_mode"), tweak.get("max_mode")
    if lo is None:
        return False
    i = mode_index(mode)
    return mode_index(lo) <= i and (hi is None or i <= mode_index(hi))


def effective_ids(mode, selection=None):
    """Tweak ids that should be applied for a mode plus the user's include/exclude lists."""
    sel = selection or {}
    ids = {t["id"] for t in TWEAKS if in_mode(t, mode)}
    ids |= set(sel.get("include", []))
    ids -= set(sel.get("exclude", []))
    ids = {i for i in ids if i in BY_ID}
    # a tweak that conflicts with an active one is dropped (anti-cheat settings beat the performance tweaks they contradict)
    for i in list(ids):
        ids -= set(BY_ID[i].get("conflicts", []))
    return ids


def mode_default_setting(setting, mode):
    return DEFAULT_SETTINGS[setting][mode]
