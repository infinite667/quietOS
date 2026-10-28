#!/usr/bin/env python3
"""
Generate playbook/playbook.conf and playbook/Configuration/custom.yml from one spec, so the wizard
options and the actions that react to them can never drift apart. Run:  python tools/gen_playbook.py
"""
import os
import sys
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from quietos import APP_VERSION  # noqa: E402

FLAVORS = {
    # python: no compile step. The playbook installs a private Python + the dependencies, then runs `python -m quietos`.
    "python": dict(path="%ProgramFiles%\\\\quietOS\\\\python", exe="python.exe", prefix="-m quietos "),
    # exe: the PyInstaller-built single executable (built by the GitHub workflow).
    "exe": dict(path="%ProgramFiles%\\\\quietOS", exe="quietOS.exe", prefix=""),
}
FLAVORS["menu"] = dict(path=None, exe=None, prefix="")
RUN = dict(FLAVORS["menu"])
FLAVOR = "menu"


def ps_cli(args):
    """Translate the Python-era CLI strings into arguments for quietos.ps1 -Cli."""
    if args.startswith("apply-mode") and "--mode" in args:
        return "apply-mode " + args.split("--mode")[1].split()[0]
    if args.startswith("browser install"):
        return "browser " + args.split()[-1]
    return args

# ----------------------------------------------------------------------------- wizard spec
# page: kind, description, default, top/bottom line, options: (name, text, checked, command-or-None)
PAGES = [
    dict(kind="radio", id="mode", default="mode-gaming",
         desc="Choose how far quietOS goes. Gaming is the recommended starting point. You can switch modes later from the quietOS app.",
         options=[
             ("mode-normal", "Normal: theme and wallpaper only; app removal options ignored", None),
             ("mode-optimized", "Optimized: privacy, safe app removal, quietOS Power Plan. Defender stays on", None),
             ("mode-gaming", "Gaming (recommended): background reductions; chosen apps removed, Defender removed, updates paused", None),
             ("mode-extreme", "Extreme: Gaming plus maximum process and service reduction. Some features stop working", None),
         ]),
    dict(kind="radio", id="defender", default="defender-default",
         desc="Gaming and Extreme remove Windows Defender by default. Turn Tamper Protection off before running. You can change this later in the app.",
         options=[
             ("defender-default", "Use the mode's default", None),
             ("defender-remove", "Remove Windows Defender", "opt defender removed"),
             ("defender-keep", "Keep Windows Defender", "opt defender present"),
         ]),
    dict(kind="radio", id="updates", default="updates-default",
         desc="Gaming and Extreme pause Windows Update by default and hide its page. The quietOS app has an update window for installing patches.",
         options=[
             ("updates-default", "Use the mode's default", None),
             ("updates-normal", "Windows default", "opt updates normal"),
             ("updates-notify", "Notify only (no automatic download)", "opt updates notify"),
             ("updates-paused", "Paused, controlled from the app", "opt updates paused"),
         ]),
    dict(kind="radio", id="mitigations", default="mitigations-auto",
         desc="Spectre/Meltdown mitigations cost performance mostly on older CPUs. Disabling reduces security.",
         top="Automatic only changes older CPUs where it helps.",
         options=[
             ("mitigations-auto", "Automatic: only where the CPU benefits (recommended)", "opt mitigations auto"),
             ("mitigations-keep", "Always keep the Windows mitigations", "opt mitigations keep"),
             ("mitigations-off", "Disable mitigations", "opt mitigations off"),
         ]),
    # Checked means remove (IsChecked=true). Uncheck to keep. The Normal preset ignores removal choices.
    # The Xbox service/driver stack remains explicitly opt-in to prevent Game Pass and controller breakage.
    dict(kind="check", id="remove-core1",
         desc="REMOVE BY DEFAULT: untick an application to KEEP it (page 1). Normal mode never removes apps.",
         options=[
             ("remove-edge", "Remove Microsoft Edge (WebView2 stays)", "opt remove-mode edge", True),
             ("remove-onedrive", "Remove OneDrive", "opt remove-mode onedrive", True),
             ("remove-outlook", "Remove the new Outlook", "opt remove-mode outlook", True),
             ("remove-teams", "Remove Teams (personal)", "opt remove-mode teams", True),
         ]),
    dict(kind="check", id="remove-core2",
         desc="REMOVE BY DEFAULT: untick to KEEP. Removing Phone Link disables phone integration.",
         options=[
             ("remove-devhome-phone", "Remove Dev Home and Phone Link", "opt remove-mode devhome-phone", True),
             ("remove-ai", "Remove Copilot app / AI policies (Extreme also targets desktop Copilot)", "opt remove-mode ai", True),
         ]),
    dict(kind="check", id="remove-small",
         desc="REMOVE BY DEFAULT: untick the apps you want to KEEP. These can be reinstalled from the Store.",
         options=[
             ("remove-photos", "Remove Photos", "opt remove-mode photos", True),
             ("remove-snipping", "Remove Snipping Tool", "opt remove-mode snipping", True),
             ("remove-small-tools", "Remove Camera, Alarms, Recorder, Sticky Notes, OneNote", "opt remove-mode small-tools", True),
         ]),
    dict(kind="check", id="xbox",
         desc="Xbox: UI/overlays are preselected for removal; untick to KEEP for Game Pass. Services are never removed by default.",
         options=[
             ("remove-xbox-apps", "Remove Xbox app UI (breaks Xbox/Game Pass app)", "opt remove-mode xbox-apps", True),
             ("remove-xbox-overlays", "Remove Xbox Game Bar / capture overlays", "opt remove-mode xbox-overlays", True),
             ("remove-xbox-services", "Disable Xbox services (breaks Game Pass/sign-in)", "opt remove-mode xbox-services", False),
         ]),
    dict(kind="check", id="modern-apps",
         desc="Modern game UI: checked means REMOVE. Other AI/CrossDevice removals run automatically in Extreme and can be selected later from the quietOS Menu in lower modes.",
         options=[
             ("remove-edge-gameassist", "Remove Edge Game Assist (WebView2 and Xbox services remain)", "opt remove-mode edge-gameassist", True),
         ]),
    dict(kind="radio", id="browser", default="browser-brave",
         desc="Choose a browser to install. Browser settings are not modified. Edge is removed in Gaming and Extreme, so pick a browser unless you already have one.",
         options=[
             ("browser-none", "None", None),
             ("browser-brave", "Brave", "browser install brave"),
             ("browser-chrome", "Google Chrome", "browser install chrome"),
             ("browser-firefox", "Mozilla Firefox", "browser install firefox"),
         ]),
]

MODE_COMMANDS = {
    "mode-normal": "apply-mode --mode normal --from-playbook",
    "mode-optimized": "apply-mode --mode optimized --from-playbook",
    "mode-gaming": "apply-mode --mode gaming --from-playbook",
    "mode-extreme": "apply-mode --mode extreme --from-playbook",
}

SUPPORTED_BUILDS = ["19044", "19045", "22631", "26100", "26200", "26300"]


def conf():
    L = ['<?xml version="1.0" encoding="utf-8"?>', "<Playbook>",
         "    <Name>quietOS</Name>", "    <Username>quietOS</Username>",
         f"    <Title>quietOS v{APP_VERSION}</Title>",
         "    <ShortDescription>The quieter we become, the more we perform.</ShortDescription>",
         "    <Description><![CDATA[quietOS makes Windows quieter and faster, and installs the quietOS app so you can "
         "change everything later.\n\nBefore you start: turn off Tamper Protection and real-time protection in Windows "
         "Security. Create a backup if the PC holds anything you cannot lose.]]></Description>",
         "    <Details>Four modes (Normal, Optimized, Gaming, Extreme), a companion app with a Defender toggle, "
         "update control, restore points and before-and-after measurements.</Details>",
         "    <ProgressText><![CDATA[quietOS is installing your browser (if selected), applying your mode, then creating menu shortcuts. This can take several "
         "minutes. Do not turn the PC off.]]></ProgressText>",
         f"    <Version>{APP_VERSION}</Version>", "    <SupportedBuilds>"]
    L += [f"        <string>{b}</string>" for b in SUPPORTED_BUILDS]
    L += ["    </SupportedBuilds>", "    <UpgradableFrom>any</UpgradableFrom>", "    <Requirements>"]
    L += [f"        <Requirement>{r}</Requirement>" for r in
          ("DefenderToggled", "NoPendingUpdates", "NoAntivirus", "Internet", "PluggedIn")]
    L += ["    </Requirements>",
          "    <UniqueId>7a1c6b20-71e7-4a00-8000-717e70000010</UniqueId>",
          "    <UseKernelDriver>false</UseKernelDriver>",
          "    <ProductCode>32</ProductCode>",
          "    <EstimatedMinutes>15</EstimatedMinutes>",
          "    <Git>https://github.com/YOUR-USER/quietos</Git>",
          "    <Website>https://github.com/YOUR-USER/quietos</Website>",
          "    <SupportsISO>false</SupportsISO>",
          "    <OOBE>", "        <BulletPoints>",
          '            <BulletPoint Icon="Rocket" Title="Performance" Description="Fewer background processes, a performance power plan, and gaming-focused settings."/>',
          '            <BulletPoint Icon="Privacy" Title="Privacy" Description="Telemetry, ads and tracking policies turned down, with sponsored apps removed."/>',
          '            <BulletPoint Icon="Lock" Title="Control" Description="Switch modes, toggle Defender and manage updates from the quietOS app."/>',
          "        </BulletPoints>", "        <Internet>Request</Internet>", "    </OOBE>",
          "    <FeaturePages>"]
    for pg in PAGES:
        if pg["kind"] == "radio" and (pg.get("top") or pg.get("bottom")) and len(pg["options"]) > 3:
            raise SystemExit(f"AME rule: radio page '{pg['id']}' has a top/bottom line and {len(pg['options'])} options (max 3)")
        if pg["kind"] == "check" and len(pg["options"]) > 4:
            raise SystemExit(f"AME rule: checkbox page '{pg['id']}' has {len(pg['options'])} options (max 4)")
        if pg["kind"] == "radio":
            L.append(f'        <RadioPage IsRequired="true" DefaultOption="{pg["default"]}" Description="{escape(pg["desc"], {chr(34): "&quot;"})}">')
        else:
            L.append(f'        <CheckboxPage IsRequired="true" Description="{escape(pg["desc"], {chr(34): "&quot;"})}">')
        if pg.get("top"):
            L.append(f'            <TopLine Text="{escape(pg["top"], {chr(34): "&quot;"})}"/>')
        L.append("            <Options>")
        for item in pg["options"]:
            name, text = item[:2]
            tag = "RadioOption" if pg["kind"] == "radio" else "CheckboxOption"
            L += [f'                <{tag}' + (' IsChecked="true"' if len(item) > 3 and item[3] else ' IsChecked="false"' if pg["kind"] == "check" else '') + ">", f"                    <Text>{escape(text)}</Text>",
                  f"                    <Name>{name}</Name>", f"                </{tag}>"]
        L.append("            </Options>")
        L.append("        </RadioPage>" if pg["kind"] == "radio" else "        </CheckboxPage>")
    L += ["    </FeaturePages>", "</Playbook>", ""]
    return "\r\n".join(L)


def run_action(args, option=None, weight=None, comment=None, runas=True, halt=False):
    opt = f"    option: '{option}'\n" if option else ""
    w = f"    weight: {weight}\n" if weight else ""
    c = f"  # {comment}\n" if comment else ""
    if FLAVOR == "menu":
        # block scalar + only single quotes inside: the style ReviOS uses, safe for however AME wraps the command
        return (f"{c}  - !powerShell:\n    command: |\n      & (Join-Path $env:ProgramFiles 'quietOS\\quietos.ps1') -Cli {ps_cli(args)}\n"
                f"    wait: true\n{'    runas: currentUserElevated' + chr(10) if runas else ''}{opt}{w}"
                + ('    handleExitCodes: { "!0": halt }\n' if halt else ""))
    optx = f", option: '{option}'" if option else ""
    wx = f", weight: {weight}" if weight else ""
    return (f"{c}  - !run: {{path: \"{RUN['path']}\", exe: '{RUN['exe']}', args: '{RUN['prefix']}{args}', wait: true, "
            f"runas: currentUserElevated{optx}{wx}}}\n")


def status(text, option=None):
    opt = f", option: '{option}'" if option else ""
    return f"  - !writeStatus: {{status: '{text}'{opt}}}\n"


def yml(flavor="python"):
    y = ["---\n", "title: quietOS\n", "description: Root playbook file for quietOS\n", "actions:\n"]
    if flavor == "menu":
        y.append(status("Installing quietOS (copying the menu and its scripts)"))
        y.append("  - !powerShell:\n"
                 "    command: |\n"
                 "      $dst = Join-Path $env:ProgramFiles 'quietOS'\n"
                 "      if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }\n"
                 "      Copy-Item -Path '.\\quietOS' -Destination $dst -Recurse -Force\n"
                 "      if (!(Test-Path (Join-Path $dst 'quietos.ps1'))) { exit 1 }\n"
                 "    exeDir: true\n    wait: true\n    weight: 5\n"
                 "    handleExitCodes: { \"!0\": halt }\n")
    elif flavor == "python":
        y.append(status("Installing quietOS: copying the app, installing Python and its packages (needs internet)"))
        y.append("  - !powerShell:\n"
                 "    command: '.\\bootstrap.ps1'\n"
                 "    exeDir: true\n    wait: true\n    runas: currentUserElevated\n    weight: 40\n"
                 "    handleExitCodes: { \"!0\": halt }\n")
    else:
        y.append(status("Installing the quietOS app"))
        y.append("  - !powerShell:\n"
                 "    command: |\n"
                 "      $dst = Join-Path $env:ProgramFiles 'quietOS'\n"
                 "      New-Item -ItemType Directory -Path $dst -Force | Out-Null\n"
                 "      Copy-Item -Path '.\\quietOS.exe' -Destination (Join-Path $dst 'quietOS.exe') -Force\n"
                 "      if (!(Test-Path (Join-Path $dst 'quietOS.exe'))) { exit 1 }\n"
                 "    exeDir: true\n    wait: true\n    weight: 5\n")
    # Browser first: after source scripts have been copied, before debloating or mode tweaks.
    # Selected-browser failure stops installation, preventing Edge removal without a working replacement.
    for name, _, cmd in [o for pg in PAGES if pg["id"] == "browser" for o in pg["options"]]:
        if cmd:
            y.append(status("Installing selected browser before debloating", option=name))
            y.append(run_action(cmd, option=name, weight=40, halt=True))
    y.append(status("Taking a baseline measurement"))
    y.append(run_action("baseline"))
    y.append(status("Recording your choices"))
    # Reset prior selections so unchecked removal boxes reliably mean KEEP, including on a re-run.
    # Do this before the selected checkbox actions are applied.
    y.append(run_action('wizard-reset'))
    for group in ('edge', 'onedrive', 'outlook', 'teams', 'devhome-phone', 'ai',
                  'photos', 'snipping', 'small-tools', 'xbox-apps', 'xbox-overlays', 'xbox-services',
                  'edge-gameassist'):
        y.append(run_action('wizard-keep ' + group))
    for pg in PAGES:
        if pg["id"] in ("mode", "browser"):
            continue
        for item in pg["options"]:
            name, cmd = item[0], item[2]
            if cmd:
                y.append(run_action(cmd, option=name))
    for name, _, _ in PAGES[0]["options"]:
        mode = name.replace("mode-", "")
        if flavor == "menu":
            y.append(status(f"Applying {mode} mode: machine-wide settings (this takes a while)", option=name))
            y.append(run_action(f"apply-mode {mode} system", option=name, weight=90, runas=False, halt=False,
                                comment="no runas: AME runs this as TrustedInstaller, so protected settings can be written directly"))
            y.append(status(f"Applying {mode} mode: your user settings", option=name))
            y.append(run_action(f"apply-mode {mode} user", option=name, weight=10, halt=False))
        else:
            y.append(status(f"Applying {mode} mode (this takes a while)", option=name))
            y.append(run_action(MODE_COMMANDS[name], option=name, weight=100))
    y.append(status("Refreshing the desktop"))
    y.append('  - !taskKill: {name: "explorer", errorAction: Ignore}\n')
    y.append('  - !run: {exe: "explorer.exe", runas: "currentUser", wait: false}\n')
    y.append(status("Installing quietOS Menu shortcuts and maintenance tasks (final step)"))
    y.append(run_action("install", halt=True, comment="finalize shortcuts only after the mode was applied"))
    y.append(status("Done. Restart to finish."))
    return "".join(y)


def main(flavor="menu"):
    global RUN, FLAVOR
    FLAVOR = flavor
    RUN = dict(FLAVORS[flavor])
    pb = os.path.join(ROOT, "playbook")
    os.makedirs(os.path.join(pb, "Configuration"), exist_ok=True)
    with open(os.path.join(pb, "playbook.conf"), "w", encoding="utf-8", newline="") as f:
        f.write(conf())
    with open(os.path.join(pb, "Configuration", "custom.yml"), "w", encoding="utf-8", newline="") as f:
        f.write(yml(flavor))
    print(f"wrote playbook.conf and Configuration/custom.yml ({flavor} flavor)")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--flavor", choices=sorted(FLAVORS), default="menu")
    main(ap.parse_args().flavor)
