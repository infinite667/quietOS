# quietOS 1.1 - release notes

*The quieter we become, the more we perform.*

quietOS is an AME Wizard playbook that makes Windows 10 and Windows 11 (x64, English) quieter and faster: fewer processes, less RAM, less
background activity and more privacy, with compatibility kept. When the playbook has run, a plain console menu ("quietOS Menu", a shortcut on
the desktop) lets you change everything afterwards. Four modes: **Normal** (theme and wallpaper only), **Optimized** (privacy and debloating),
**Gaming** (recommended) and **Extreme** (maximum debloating, gaming focused). 154 tweaks (Optimized 69, Gaming 105, Extreme 124, and 28 that
you switch on yourself). GPLv3. Every script is plain, readable PowerShell: no compiled code.

Supported builds: Windows 10 19044 and 19045; Windows 11 22631, 26100, 26200 and 26300. The version number inside the playbook is 1.1.0.

## New in 1.1
- **The AME Wizard says less.** The playbook is simply called "quietOS" (no version in the title; the version is on GitHub). The four modes read
  "Normal: theme and wallpaper only", "Optimized: privacy and debloating", "Gaming (recommended): gaming focused" and "Extreme: maximum
  debloating, gaming focused". Every option page has a one-line description or none, the option names carry the meaning, and the browser page
  just says "Choose a browser to install." The Tamper Protection instruction is gone from the Defender page (it stays on the playbook's start
  page, where AME asks for it); that page now only says Gaming and Extreme already remove Defender. The one-file Edge download (see 1.0.3) is
  still disclosed, in one line, on the page with the Edge option.
- **The menu opens at the top.** The first screen could open scrolled down and hide the mode list until you went back to the menu: the window was
  still being resized while the first screen was drawn. Every screen now starts at the top of the window, and the first one waits a moment for the resize.
- Everything from 1.0.1 to 1.0.3 below is included. 98 automated tests.

## 1.0.3: Edge, taskbar, Start and sign-in screen
- **Edge removal that works where Windows blocks it.** Microsoft's own signed uninstaller first, then the Windows region policy for devices outside the EEA.
  If Edge is still installed after that, quietOS downloads ONE file (a modified copy of Microsoft's installer that skips the regional check), checks its SHA-256
  against a pinned value and runs it; a different hash means the file is deleted and never run. It can be switched off (`quietos.ps1 -Cli opt edge-fallback off`).
  Afterwards the Edge Update services, tasks and folders and Edge's shortcuts and startup entries are removed. WebView2 is never removed. There is no undo for Edge.
- **Taskbar and Start (Gaming and Extreme):** the search button is hidden, the Microsoft Store is unpinned, the taskbar and Start sit on the left (Windows 11), and
  the pinned apps in Start are cleared (Windows 11, best effort).
- **Lock and sign-in screens** use the quietOS wallpaper (Pro and Enterprise honour the setting; Home may ignore it).
- A bug fix for the Windows 10 Start tweak, and a new flag for settings Windows may refuse, so Verify does not nag about them.

## 1.0.2: the playbook's identity
`playbook.conf` carried a product code copied from another playbook, which makes AME Wizard see an impersonation and call the playbook "intentionally
malicious". It is removed, together with placeholder repository links. AME now shows quietOS as **Unverified**, the normal state of a playbook that has not been
through their verification (confirmed on a Windows 11 PC).

## 1.0.1: Windows 11 hotfix
The first Windows 11 run of 1.0 stopped before the end because one leftover app made the engine end with an error that the playbook treated as fatal. Now a leftover is
only reported. The same log showed stale app records that were wrongly counted as failures, a bug (since 0.2) that left tweaks with a single operation unverified, Edge's
own uninstaller refusing with exit code 93 outside the EEA, and Windows protecting the core Defender services in a normal boot (quietOS now says so, tries two routes and
offers a guided Safe Mode step, menu key D). The Windows 11 taskbar that stayed white now uses the dark "Storm" accent. Details: `docs/HOTFIX-1.0.1.md`.

## 1.0: what it brought
- **Defender found by where it lives, verified and repaired.** Components Microsoft adds in platform updates are caught whatever they are called; every change is
  read back; if Windows refuses to stop the core service quietOS says so. `quietos.ps1 -Cli defender check` prints the state.
- **Browser auto-updaters off (Gaming and Extreme).** Chrome, Brave and Firefox no longer run background updater processes (their own update policies, update services
  on demand, tasks disabled). You update from the browser's About page.
- **Anti-cheat page.** A live check of what Riot Vanguard and FACEIT look at (Windows 11 version, Secure Boot, TPM 2.0, virtualization, VBS, Memory Integrity, IOMMU) and
  switches for what Windows can change. See `docs/ANTI-CHEAT.md`.
- **PC-maker helper services (Extreme)** (AMD, Nahimic / A-Volute, Realtek) start on demand instead of at boot.

## Version history

| Version | What it brought |
|---|---|
| **0.1** | First build: a Python app with a window, 108 tweaks, four modes, undo for everything it changes, Defender and Windows Update control, power plans, an NVIDIA profile. AME's safety check flagged it (cause never explained) and it was replaced. |
| **0.2** | Rewritten as plain PowerShell with a console menu: type a number to toggle, nothing changes until you save. Self-test, static test suite, build workflow. 0.2.1: two passes (machine-wide settings as TrustedInstaller, then your own settings) after the first real run stalled. 0.2.2: Windows' own dark theme. |
| **0.3** | More services, scheduled tasks and apps, a background-apps policy, the process report. |
| **0.4** | Verify (compare what quietOS applied with what is true now, and fix it). Copilot removal that stops the app first. |
| **0.5** | App removal moved to the machine-wide pass; a leftovers step; Start menu refresh; re-running the playbook repairs earlier failures; an honest end-of-run summary. |
| **0.6 / 0.6.1 / 0.7** | Reworked app removal (parent bundles, per-user fallback, provisioned packages), Copilot desktop installer handling, pre-checked "remove" options in the wizard, app and component audits, the browser installed first, a Windows 11 dark-taskbar fix, News / Widgets taskbar policies, a fix for a crash in Verify. |
| **0.8** | The menu no longer opens endless windows. Edge and Edge Update removed with Microsoft's own uninstaller. Start menu cleanup. A report written automatically after the first sign-in. Correction: versions 0.1 to 0.5 removed Edge with a script that downloaded a third-party program. |
| **1.0** | Defender found by location and verified; browser auto-updaters off; Anti-cheat page; PC-maker helper services. |
| **1.0.1** | Windows 11 hotfix (see above). |
| **1.0.2** | Borrowed product code and placeholder links removed; AME shows "Unverified". |
| **1.0.3** | Edge removal with a hash-checked fallback and cleanup; taskbar, Start and sign-in screen changes. |
| **1.1** | Short AME Wizard text and a plain title; the menu opens at the top. |

## How well is it tested?
- **98 automated tests** pass: the tweak engine against a simulated Windows, the playbook files and the wizard text, and static checks on every PowerShell script. There is no
  PowerShell in the build environment, so the scripts themselves are checked by reading and by a syntax checker, not run.
- **Windows 10 (version 0.8, Extreme):** it runs, and in-game behaviour was good.
- **Windows 11:** version 1.0 was run (Pro 26200, Extreme) and led to 1.0.1. Version 1.0.2 was run and loaded as Unverified; it left Edge installed on that PC, which 1.0.3
  addresses. **Versions 1.0.3 and 1.1 have not been run on a PC yet.**
- No claim is made about an exact process or RAM number. Use the report in the menu (H, then R) to see what is left on your PC.

## Things to know
- Defender removal needs Tamper Protection and Real-time protection off before the playbook runs, and a restart afterwards. Where Windows protects the core Defender
  services in a normal boot, a one-time Safe Mode step (menu key D) finishes the job.
- The default Gaming mode turns VBS / Memory Integrity off. Vanguard Pre-Check and FACEIT want it on: use the Anti-cheat page. Windows 10 cannot meet their Windows 11 requirements.
- With the browser updaters off, you update the browser yourself from its About page. Edge's updater is removed, so the WebView2 runtime no longer updates through it.
- Clearing the pinned apps in Start (Windows 11) and the lock-screen picture are best effort; see `docs/KNOWN-ISSUES-AND-NEXT-STEPS.md`.
- Removed apps, including Edge, do not come back through undo; reinstall them from Microsoft.
- The playbook shows as **Unverified** in AME Wizard until the AME team verifies it.

## Licence and credits
GPLv3. Third-party scripts, packages and data keep their own notices and are listed in `NOTICE.md`, including the one file the Edge fallback downloads.
Anti-cheat requirement lists come from Riot Support and FACEIT Support pages.
