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

APP_DIR = "%ProgramFiles%\\\\quietOS"      # as written inside YAML single quotes

# ----------------------------------------------------------------------------- wizard spec
# page: kind, description, default, top/bottom line, options: (name, text, checked, command-or-None)
PAGES = [
    dict(kind="radio", id="mode", default="mode-gaming",
         desc="Choose how far quietOS goes. You can switch modes later from the quietOS app.",
         top="Gaming is the recommended starting point.",
         options=[
             ("mode-normal", "Normal: black theme and wallpaper only", None),
             ("mode-optimized", "Optimized: privacy, safe app removal, quietOS Power Plan. Defender stays on", None),
             ("mode-gaming", "Gaming (recommended): Edge, OneDrive, Outlook, Teams removed, Defender removed, updates paused, quietOS Ultra, NVIDIA profile", None),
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
    dict(kind="check", id="keep",
         desc="Tick anything you want to KEEP even if your mode would remove it.",
         options=[
             ("keep-edge", "Keep Microsoft Edge", "opt keep edge"),
             ("keep-onedrive", "Keep OneDrive", "opt keep onedrive"),
             ("keep-outlook", "Keep the new Outlook", "opt keep outlook"),
             ("keep-teams", "Keep Microsoft Teams", "opt keep teams"),
             ("keep-devhome-phone", "Keep Dev Home and Phone Link", "opt keep devhome-phone"),
             ("keep-ai", "Keep Recall and Copilot settings and app", "opt keep ai"),
         ]),
    dict(kind="check", id="remove",
         desc="Also remove these. They are not part of any mode.",
         options=[
             ("remove-photos", "Remove Photos", "opt remove photos"),
             ("remove-snipping", "Remove Snipping Tool", "opt remove snipping"),
             ("remove-small-tools", "Remove Camera, Alarms, Sound Recorder, Sticky Notes, OneNote", "opt remove small-tools"),
             ("remove-xbox-apps", "Remove Xbox apps (breaks Game Pass)", "opt remove xbox-apps"),
             ("remove-xbox-services", "Remove Xbox services (breaks Game Pass and Game Bar)", "opt remove xbox-services"),
         ]),
    dict(kind="radio", id="browser", default="browser-brave",
         desc="Choose a browser to install. Browser settings are not modified.",
         top="Edge is removed in Gaming and Extreme, so pick a browser unless you already have one.",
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
         "    <ProgressText><![CDATA[quietOS is installing its app and applying your mode. This can take several "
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
        if pg["kind"] == "radio":
            L.append(f'        <RadioPage IsRequired="true" DefaultOption="{pg["default"]}" Description="{escape(pg["desc"], {chr(34): "&quot;"})}">')
        else:
            L.append(f'        <CheckboxPage IsRequired="true" Description="{escape(pg["desc"], {chr(34): "&quot;"})}">')
        if pg.get("top"):
            L.append(f'            <TopLine Text="{escape(pg["top"], {chr(34): "&quot;"})}"/>')
        L.append("            <Options>")
        for name, text, _ in pg["options"]:
            tag = "RadioOption" if pg["kind"] == "radio" else "CheckboxOption"
            L += [f"                <{tag}>", f"                    <Text>{escape(text)}</Text>",
                  f"                    <Name>{name}</Name>", f"                </{tag}>"]
        L.append("            </Options>")
        L.append("        </RadioPage>" if pg["kind"] == "radio" else "        </CheckboxPage>")
    L += ["    </FeaturePages>", "</Playbook>", ""]
    return "\r\n".join(L)


def run_action(args, option=None, weight=None, comment=None):
    opt = f", option: '{option}'" if option else ""
    w = f", weight: {weight}" if weight else ""
    c = f"  # {comment}\n" if comment else ""
    return (f"{c}  - !run: {{path: \"{APP_DIR}\", exe: 'quietOS.exe', args: '{args}', wait: true, "
            f"runas: currentUserElevated{opt}{w}}}\n")


def status(text, option=None):
    opt = f", option: '{option}'" if option else ""
    return f"  - !writeStatus: {{status: '{text}'{opt}}}\n"


def yml():
    y = ["---\n", "title: quietOS\n", "description: Root playbook file for quietOS\n", "actions:\n"]
    y.append(status("Installing the quietOS app"))
    y.append("  - !powerShell:\n"
             "    command: |\n"
             "      $dst = Join-Path $env:ProgramFiles 'quietOS'\n"
             "      New-Item -ItemType Directory -Path $dst -Force | Out-Null\n"
             "      Copy-Item -Path '.\\quietOS.exe' -Destination (Join-Path $dst 'quietOS.exe') -Force\n"
             "      if (!(Test-Path (Join-Path $dst 'quietOS.exe'))) { exit 1 }\n"
             "    exeDir: true\n    wait: true\n    weight: 5\n")
    y.append(run_action("install", comment="creates the Start Menu shortcut and the maintenance tasks"))
    y.append(status("Taking a baseline measurement"))
    y.append(run_action("baseline"))
    y.append(status("Recording your choices"))
    for pg in PAGES:
        if pg["id"] in ("mode", "browser"):
            continue
        for name, _, cmd in pg["options"]:
            if cmd:
                y.append(run_action(cmd, option=name))
    for name, _, _ in PAGES[0]["options"]:
        y.append(status(f"Applying {name.replace('mode-', '')} mode (this takes a while)", option=name))
        y.append(run_action(MODE_COMMANDS[name], option=name, weight=100))
    for name, _, cmd in [o for pg in PAGES if pg["id"] == "browser" for o in pg["options"]]:
        if cmd:
            y.append(status("Installing your browser", option=name))
            y.append(run_action(cmd, option=name, weight=40))
    y.append(status("Refreshing the desktop"))
    y.append('  - !taskKill: {name: "explorer", errorAction: Ignore}\n')
    y.append('  - !run: {exe: "explorer.exe", runas: "currentUser", wait: false}\n')
    y.append(status("Done. Restart to finish."))
    return "".join(y)


def main():
    pb = os.path.join(ROOT, "playbook")
    os.makedirs(os.path.join(pb, "Configuration"), exist_ok=True)
    with open(os.path.join(pb, "playbook.conf"), "w", encoding="utf-8", newline="") as f:
        f.write(conf())
    with open(os.path.join(pb, "Configuration", "custom.yml"), "w", encoding="utf-8", newline="") as f:
        f.write(yml())
    print("wrote playbook.conf and Configuration/custom.yml")


if __name__ == "__main__":
    main()
