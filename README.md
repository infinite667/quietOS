<h1 align="center">quietOS</h1>

<div align="center">

![Language: Python](https://img.shields.io/badge/Language-Python-3776AB?style=flat-square) ![Target: Windows 10 / 11](https://img.shields.io/badge/Target-Windows%2010%20%2F%2011-0078D6?style=flat-square) ![Project: Windows Configuration Playbook](https://img.shields.io/badge/Project-Windows%20Configuration%20Playbook-5B6CFF?style=flat-square)

*A readable Windows 10 and 11 setup playbook for privacy, interface preferences, and reversible system tuning.*

**Developed by [Murat Mehmeti — infinite667](https://github.com/infinite667)**

</div>

---

## Table of Contents

- [What it does](#what-it-does)
- [The quietOS Menu](#the-quietos-menu)
- [Install](#install)
- [What to know before you run it](#what-to-know-before-you-run-it)
- [How it was built](#how-it-was-built)
- [Version history](#version-history)
- [Status](#status)
- [Build from source](#build-from-source)
- [Repository layout](#repository-layout)
- [Licence](#licence)
- [Researcher](#researcher)

---

---

> A readable Windows 10 and 11 setup playbook for privacy, interface preferences, and reversible system tuning.

quietOS makes Windows 10 and Windows 11 quieter and faster. It is a playbook for AME Wizard that removes background
processes, apps and telemetry you do not need, sets Windows up for gaming, and leaves you a plain console menu
("quietOS Menu", a shortcut on the desktop) to change everything afterwards. Nothing in it is compiled:
every script is readable PowerShell, and every change it makes is saved so it can be undone.

**Version 1.1** - GPLv3 - x64 only - English only

## What it does

Pick one of four modes in the wizard. You can switch any time from the menu.

| Mode | What you get |
|---|---|
| **Normal** | Dark theme and the quietOS wallpaper. Nothing else changes. |
| **Optimized** | Privacy and advertising settings, removal of apps you do not use, safer services, the quietOS Power Plan, a clean Start menu. Windows Defender stays. |
| **Gaming** *(default)* | Everything in Optimized, plus Edge, OneDrive, Outlook, Teams and Copilot removed, Defender removed, Windows Update paused, the quietOS Ultra power plan, a lean set of background tasks, browser auto-updaters off, an NVIDIA profile if you have an NVIDIA GPU, a tidier taskbar and Start (search button hidden, Store unpinned, icons on the left, pinned apps cleared on Windows 11), and the lock and sign-in screens in the quietOS wallpaper. |
| **Extreme** | Everything in Gaming, plus more services and tasks off (printing, clipboard history, Remote Desktop host, PC-maker helper services), automatic maintenance off, and the Windows AI components removed. |

In total there are **154 tweaks** (Optimized 69, Gaming 105, Extreme 124, and 28 that are never part of a mode and that you switch on
yourself). Each one says where its idea comes from (documented, claimed, preference or reasoned) and how to undo it. The full list is
in `docs/TWEAKS.md`.

## The quietOS Menu

A plain console menu, in the style of a classic toolbox: type a number to switch an option on or off (`[X]` means on). **Nothing
changes until you press `S` and confirm.** `P` previews exactly what Save would do.

- **Modes, Defender and Windows Update** on the main screen: Windows Update can be normal, notify only, or paused for a number of days you choose (a timed update window is available from the command line).
- **Tweak pages** by category, with an info key (`I 3`) that explains each item.
- **Restore points (`R`)**: everything quietOS changed, with the original values saved, and a one-key undo of everything.
- **Verify (`V`)**: compares what quietOS says it applied with what is true on your PC right now, and fixes the difference.
- **Defender (`D`)**: status, and a guided Safe Mode step for the cases where Windows protects Defender while it runs normally.
- **Anti-cheat page**: a live check of what Riot Vanguard and FACEIT look for (Windows 11 version, Secure Boot, TPM 2.0,
  virtualization, VBS, Memory Integrity, IOMMU) and switches for the parts Windows can change. See `docs/ANTI-CHEAT.md`.
- **Hardware and process report (`H`, then `R`)**: before and after numbers, and a list of every process and every `svchost` with the
  services that keep it alive, so you can see exactly what is left on your PC.

## Install

1. Use a virtual machine or a PC you can restore. Take a snapshot or a backup first.
2. In Windows Security, turn **Real-time protection** and **Tamper Protection** off (needed for Defender removal).
3. Drag `quietOS-Playbook.apbx` into AME Wizard, choose a mode and your options, and let it run. Restart when asked.
4. Open **quietOS Menu** from the desktop. About four minutes after your first sign-in quietOS writes a short report into
   `C:\ProgramData\quietOS\logs` (process list, what is still running that should be gone, and a verification).

The playbook is a zip file with the password `malte`. Logs are in `C:\ProgramData\quietOS\logs`; the undo data is in
`C:\ProgramData\quietOS\.state`.

**Supported builds:** Windows 10 19044 and 19045; Windows 11 22631, 26100, 26200 and 26300.

## What to know before you run it

- Removing Defender and pausing updates lowers your protection. Do it only if you understand the trade-off.
- Defender removal needs a restart. On some builds Windows refuses to change its core services while it runs normally; the menu
  then offers a one-time Safe Mode step (press `D`).
- Removing Edge: Microsoft's own uninstaller is tried first. Only if Edge is still installed afterwards does quietOS download ONE file (a modified copy of Microsoft's installer), check its SHA-256 and run it. Turn that off with `quietos.ps1 -Cli opt edge-fallback off`. WebView2 is never removed, and there is no undo for Edge.
- With the browser updaters off, you update the browser yourself from its About page.
- The default Gaming mode turns VBS / Memory Integrity off. Riot Vanguard's Pre-Check and FACEIT want it on: use the Anti-cheat
  page. Windows 10 cannot meet their Windows 11 requirements.
- Removed apps are not brought back by undo; reinstall them from the Microsoft Store.
- No promise is made about an exact process or RAM number. Measure on your own PC with the report.

---

## How it was built

quietOS was built the way it is used: by running it on real PCs, reading the logs, and fixing what broke. The short version:

1. **The idea.** A Windows setup with far fewer background processes that stays compatible with games and anti-cheat, with four
   clear modes and an undo for everything.
2. **First build (0.1).** A Python program with a graphical window and 108 tweaks. AME Wizard's safety check flagged it, and the
   exact reason was never explained (the suspects were the Python runtime and the tools it downloaded while installing). Instead
   of working around the check, the program was replaced by plain, readable scripts.
3. **Plain scripts (0.2).** Everything was rewritten as readable PowerShell with a console menu: no compiled code and no Python
   runtime. The first real run stalled waiting on a helper that does not answer inside AME, so the playbook now
   runs in two passes: machine-wide settings as TrustedInstaller, then your own settings as you.
4. **Learning from real runs (0.3 to 0.8).** A taskbar that turned blue led to using Windows' own dark theme. Apps that stayed
   installed led to removing them in the right place, stopping them first, and checking the result. Verify and the process report
   were added so every claim can be checked. An Edge removal that quietly did nothing, a Start menu full of tiles, and a launcher
   that opened endless windows were each found on a real PC and fixed.
5. **1.0.** Defender is now found by name and by where its program lives, every change is read back, browser auto-updaters are
   switched off, the Anti-cheat page was added, and PC-maker helper services are handled in Extreme.
6. **1.0.1 (hotfix).** The first Windows 11 run found the last problems: one leftover app could stop the whole installation, a
   bug had left one-operation tweaks unverified, Edge needed Windows' regional policy enabled before it would uninstall, and
   Windows protects the core Defender services in a normal boot. All are fixed, and the Windows 11 taskbar now uses the dark
   "Storm" accent.

7. **1.0.2 to 1.1.** The playbook stopped being flagged as malicious once a product code that belonged to another playbook was
   removed. The next run on Windows 11 showed Edge still installed on a PC where Windows blocks its removal, so Edge removal gained
   a hash-checked fallback and a proper cleanup, and the taskbar, Start menu and sign-in screen got the finishing touches. Version 1.1 then shortened the AME Wizard text and fixed the menu
   opening scrolled down.

**Lessons that shaped it**

- A change that is not read back is not a change. Every important step is verified, and a failure is reported plainly instead of
  being counted as success.
- One stubborn item must never stop the whole installation.
- Nothing is hidden or disguised: scripts live in `Program Files\quietOS`, and the one hidden folder (the undo data) is listed
  openly in the menu.
- Defaults stay as they are; anything that changes the default (for example anti-cheat compatibility) is an opt-in switch.

## Version history

| Version | Summary |
|---|---|
| 0.1 | Python app with a window; flagged by AME's safety check and replaced |
| 0.2 | Plain PowerShell and a console menu; two-pass design; dark theme fix |
| 0.3 | More services, tasks and apps removed; background-apps policy; process report |
| 0.4 | Verify and fix; Copilot removal that stops the app first |
| 0.5 | App removal in the TrustedInstaller pass; Start menu refresh; repair on re-run |
| 0.6 to 0.7 | Reworked app removal, Copilot installer handling, audits, safer wizard defaults |
| 0.8 | Launcher loop fixed; Edge and Edge Update removal; Start menu cleanup; automatic report after first sign-in |
| 1.0 | Defender found by location and verified; browser updaters off; Anti-cheat page; helper services |
| 1.0.1 | Windows 11 hotfix: no more halting on a leftover app; Edge regional block; honest Defender handling with a Safe Mode step; Storm accent |
| 1.0.2 | The playbook no longer carries a borrowed product code or placeholder links, the likely cause of AME's "malicious" flag; it should now show as Unverified |
| 1.0.3 | Edge removal that works on a PC where Windows blocks it (hash-checked fallback, cleanup of Edge Update); search button hidden, Store unpinned, taskbar and Start on the left, Start pins cleared; lock and sign-in screens in the quietOS wallpaper |
| 1.1 | Short AME Wizard text and a plain "quietOS" title; the menu opens at the top of the window |

Details for every version: `docs/RELEASE-NOTES.md`, `docs/CHANGES.md`, `docs/HOTFIX-1.0.1.md` and `docs/CONTACT-AME.md`.

## Status

Tested in repeated rounds on real Windows 10 and Windows 11 PCs; 98 automated checks pass. Version 1.0.2 was run on Windows 11 and loaded as Unverified; it left Edge installed on that PC, which 1.0.3 addresses. Versions 1.0.3 and 1.1 have not been run on a PC yet. What is confirmed and what is not is recorded in `docs/TESTING-LOG.md` and
on a PC yet, and the next step is a Windows 11 run. What is confirmed and what is not is recorded in `docs/TESTING-LOG.md` and
`docs/KNOWN-ISSUES-AND-NEXT-STEPS.md`. To reach the AME Wizard team about verification, see `docs/CONTACT-AME.md`. Reviewers: `docs/FOR-REVIEWERS.md` lists every action, every bundled file with its checksum,
all network use (the browser you choose, the NVIDIA tool if you say yes, and the one hash-checked Edge fallback file), and the security-sensitive parts.

## Build from source

```
pip install pyyaml pillow
python -m unittest discover -s tests
python tools/assemble_playbook.py --out quietOS-Playbook.apbx
```

The assembled file is a zip with the password `malte`. The GitHub workflow in `.github/workflows` runs the checks, parses every
script with the real PowerShell parser, and prints checksums.

## Repository layout

| Path | What |
|---|---|
| `menu/` | The shipped program: `quietOS-Menu.cmd` (launcher), `quietos.ps1` (entry point and commands), `lib/*.ps1` (engine and menu) |
| `src/quietos/` | Reference implementation and the tweak catalogue (`tweaks.py`, `tweaks_more.py`) with its tests; `tools/export_catalog.py` turns the catalogue into `menu/data/catalog.json` |
| `resources/` | Scripts, component packages, power plans, NVIDIA profile, wallpaper and icon |
| `playbook/` | `playbook.conf` and `Configuration/custom.yml` (generated by `tools/gen_playbook.py`) |
| `tools/` | Catalogue export, playbook generator and assembler, a PowerShell syntax checker |
| `tests/` | Engine, playbook, resources and menu checks |
| `docs/` | Release notes, test guide and log, reviewer notes, anti-cheat guide, tweak list |

Useful commands (run in an administrator PowerShell): `quietos.ps1 -Cli status`, `verify`, `report`, `anticheat`,
`defender check`, `apply-mode <mode> preview`, `revert-all`, `selftest`.

## Licence

GNU General Public License v3, see `LICENSE`. Some scripts, packages and tweak data come from other open-source projects and keep
their own notices; they are listed in `NOTICE.md`.

## Researcher

<div align="center">

### Murat Mehmeti

**Cybersecurity Research | Penetration Testing | IT & Security**

[![GitHub](https://img.shields.io/badge/GITHUB-INFINITE667-181717?style=for-the-badge&logo=github&logoColor=white&labelColor=555555)](https://github.com/infinite667)

</div>
