# quietOS 1.0.1 (hotfix of 1.0.0) - release notes

*The quieter we become, the more we perform.*

quietOS is an AME Wizard playbook that makes Windows 10 and Windows 11 (x64, English) quieter and faster: fewer processes, less RAM,
less background activity, more privacy, with compatibility kept. After the playbook runs, a plain console menu ("quietOS Menu", a desktop
shortcut) lets you change everything afterwards. Four modes: **Normal** (theme only), **Optimized**, **Gaming** (default), **Extreme**.
150 tweaks (Optimized 69, Gaming 101, Extreme 120, 29 optional-only). GPLv3. Every script is plain, readable PowerShell: no compiled code.

Supported builds: Windows 10 19044 and 19045; Windows 11 22631, 26100, 26200, 26300.

## Hotfix 1.0.1: what changed and why
The first Windows 11 run of 1.0 stopped before the end. The cause was a leftover app (`Microsoft.Edge.GameAssist`): the engine ended with a hard error and the playbook was set to halt on errors. Now a leftover is only reported.
Other findings from that log: Windows 11 keeps stale app "provisioning records" that cannot be removed (these were wrongly counted as failures); a bug since 0.2 meant tweaks with exactly one operation were never verified; Edge's own uninstaller answered
exit code 93 (not allowed outside the EEA), now handled with Windows' documented region policy; and Windows protects the core Defender services in a normal boot, so quietOS now says so, tries two routes, and offers a guided Safe Mode step (menu key D).
The Windows 11 taskbar that stayed white is fixed by writing the dark "Storm" accent colour. See docs/HOTFIX-1.0.1.md.

## New in 1.0 (from testing 0.8 on Windows 10, Extreme mode)

**Defender is now disabled by where it lives, verified, and repaired.** A screenshot showed Defender's Antimalware Service, Core Service,
"AI Platform" and "Session Helper" still running. Defender is now found by name *and* by the folder its program lives in, so components
Microsoft adds in platform updates are caught whatever they are called (including Core Service `MdCoreSvc` and Data Loss Prevention `MDDlpSvc`).
Every change is read back; if Windows refuses to stop the core antivirus service, quietOS says so instead of reporting success. When the playbook
is run again on a PC where Defender is recorded as removed, it checks and repairs anything that drifted. `quietos.ps1 -Cli defender check`
prints the state. The report written after the first sign-in names every Defender program still running.

**Browser auto-updaters off (Gaming and Extreme).** Chrome (Google Updater), Brave and Firefox no longer run background updater processes.
quietOS uses the browsers' own update policies (automatic checks off, manual updates still allowed), sets the updater services to start on demand
(not disabled) and disables their scheduled tasks. You update from the browser's About page whenever you want.

**New Anti-cheat page.** Riot's Vanguard Pre-Check (June 2026) and FACEIT now ask for Windows 11, Secure Boot, TPM 2.0, IOMMU, VBS and Memory Integrity.
The default Gaming tweaks (VBS off, mitigations off) stay as they are, as you asked. The new page shows a live check of everything the anti-cheats look at,
tells you which items are BIOS settings, and has switches for what Windows can change: Memory Integrity + VBS on, vulnerable-driver blocklist on, CPU
mitigations on. While a switch is on it replaces the conflicting default tweak; switch it off and the default returns. See `docs/ANTI-CHEAT.md`.

**PC-maker helper services (Extreme).** AMD External Events, AMD Crash Defender, Nahimic / A-Volute and the Realtek audio console service now start on
demand instead of at boot. Sound and graphics keep working; the Lenovo Fn-key and NVIDIA services are not touched.

## Version history

| Version | What it brought |
|---|---|
| **0.1** | First build: Python app with a graphical window, 108 tweaks, four modes, undo for everything it changes, Defender and Windows Update control, power plans, NVIDIA profile. Flagged by the AME Wizard as suspicious (cause never explained) and replaced. |
| **0.2** | Rewritten as plain PowerShell with a Ghost-Toolbox-style menu: type a number to toggle, nothing changes until you save. Reviewer notes, self-test, static test suite, build workflow. 0.2.1: two-pass design (machine-wide settings as TrustedInstaller, user settings as you) after the first real run stalled. 0.2.2: Windows' own dark theme instead of a forced accent colour (the taskbar had turned blue). |
| **0.3** | Review of the SapphireOS playbook: more services, scheduled tasks and apps, a background-apps policy, the process report. |
| **0.4** | Verify (compare what quietOS applied with what is true now, and fix it). Copilot removal that stops the app first. |
| **0.5** | App removal moved to the TrustedInstaller pass like Atlas and Sapphire do it; leftovers step; Start menu cache refresh; re-running the playbook repairs earlier failures; honest end-of-run summary. |
| **0.6 / 0.6.1 / 0.7** | (Edited with ChatGPT, reviewed and kept.) Reworked app removal (parent bundles, per-user fallback, provisioned packages), Copilot desktop installer handling, pre-checked "remove" options in the wizard, app and component audits, browser installed first, Windows 11 dark-taskbar fix, desktop icon defaults, News / Widgets taskbar policies, fix for a crash in Verify. |
| **0.8** | The menu no longer opens endless windows (the launcher's admin test needed a service Extreme disabled). Edge and Edge Update really removed with Microsoft's own uninstaller; Edge cannot return. Start menu cleanup. Expected-gone report written automatically after the first sign-in. Correction: versions 0.1-0.5 removed Edge with a script that downloaded a third-party program. |
| **1.0** | Defender found by location and verified; browser auto-updaters off; Anti-cheat page; PC-maker helper services in Extreme. |
| **1.0.1** | Hotfix for Windows 11: the playbook no longer halts on a leftover app; stale app records and the one-operation Verify bug fixed; Edge removal handles Microsoft's regional block; honest Defender handling with a guided Safe Mode step; Storm accent for the white taskbar. |

## How well is it tested?
- **89 automated tests** pass: the tweak engine against a simulated Windows (including the anti-cheat switching and the browser-updater changes), the playbook
  files, and static checks on every PowerShell script. There is no PowerShell in the build environment, so the scripts themselves are checked by reading and
  by a syntax checker, not run.
- **On real Windows 10 (version 0.8, Extreme):** it runs, and in-game behaviour (League of Legends) was good. The Defender and updater processes in the
  screenshots are what 1.0 targets; whether 1.0 clears them is **not yet confirmed**.
- **Windows 11:** the first run of 1.0 (Pro 26200.9711, Extreme) found the problems fixed in 1.0.1. 1.0.1 has not been run yet.
- No claim is made about an exact process count. Use the report in the menu (H, then R) to see what is left on your PC.

## Things to know
- Defender removal needs Tamper Protection and Real-time protection off before the playbook runs, and a restart afterwards. On Windows 10 and on Windows 11 below build 26100 Windows protects the core Defender services in a normal boot, so a one-time Safe Mode step (menu key D) is needed.
- The default Gaming mode turns VBS / Memory Integrity off. Vanguard Pre-Check and FACEIT want it on: use the Anti-cheat page. Windows 10 cannot meet the
  Windows 11 requirements, and FACEIT stopped supporting Windows 10 on 14 October 2026.
- With the browser updaters off, you update the browser yourself from its About page.
- Disabling Edge's updater means the WebView2 runtime no longer updates through it.
- Removed apps do not come back through undo; reinstall them from the Store.
- Protected Windows components are reported and left alone.

## Licence and credits
GPLv3. Atlas-derived files keep their upstream notices. Ideas for the lean-out were informed by a review of SapphireOS (no code copied).
Anti-cheat requirement lists come from Riot Support and FACEIT Support pages. See `NOTICE.md`.
