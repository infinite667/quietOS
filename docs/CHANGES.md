# quietOS 1.1 (1.1.0) - 2026-10-28

Wizard text and the menu view, as requested after testing 1.0.2 and 1.0.3. Everything else is 1.0.3.

- **Playbook title** is "quietOS" (it was "quietOS v1.0.2"). The version is not shown in the AME Wizard title; the `Version` field stays, because AME compares it with the GitHub release tag.
- **Mode options** read: "Normal: theme and wallpaper only", "Optimized: privacy and debloating", "Gaming (recommended): gaming focused", "Extreme: maximum debloating, gaming focused". The mode page description is one sentence.
- **Defender page:** the Tamper Protection sentence is removed (that instruction stays on the playbook's start page and in AME's own requirement). The page says that Gaming and Extreme already remove Defender. AME's `DependsOn` attribute could hide the page for those modes, but it is only known to work for checkbox options, so it is not used.
- **Windows Update and Spectre/Meltdown pages:** one short sentence each and short option names (no top line any more).
- **Remove pages and browser page:** descriptions like "Checked apps are removed, untick to keep."; option names without explanations ("Remove Microsoft Edge", "Remove Copilot app and AI features", "Remove Game Bar and capture overlays"). The browser page says "Choose a browser to install." One line on the Edge page still discloses the one-file Edge download.
- **Menu view:** every screen now resets the window to the top-left after clearing it, and the first screen waits 400 ms for the window to finish resizing (`mode con`). This is the likely cause of the first screen opening scrolled down; it has not been seen fixed on a PC yet.
- Version 1.1.0 (called 1.1). 98 tests (was 96): new tests keep the wizard text short and the title free of a version, and check the view reset.

# quietOS 1.0.3 - 2026-10-28

Findings from the first run of 1.0.2 on Windows 11, plus the requests that came with it.

**Edge**
- 1.0.2 left Edge installed on that PC; the owner removed it with a community script. quietOS now has the same fallback: if Edge is still there after Microsoft's own signed `setup.exe` and the regional-policy step, it downloads ONE file (a modified copy of Microsoft's installer), checks its SHA-256 against a pinned value, and runs it. A wrong hash means the file is deleted and never run. On by default; `quietos.ps1 -Cli opt edge-fallback off` turns it off. The wizard label says so.
- When Edge is gone, quietOS deletes the Edge Update services, scheduled tasks and folders and Edge's shortcuts and startup entries.
- Deliberately NOT taken from the community script: removing WebView2 (other programs need it), editing Windows' app database with a SQLite library, and deleting Windows system folders.
- No more undo for Edge ("we don't need to rewind Edge"). The bundled third-party `RemoveEdge.ps1` that did the undo is removed, so the repository carries one third-party script less.

**Taskbar, Start and sign-in (Gaming and Extreme)**
- The search button next to Start is hidden (`search_taskbar_hidden`: a copy of the privacy search tweak with the value 0, replacing it in these modes). Optimized keeps the icon.
- Microsoft Store is unpinned from the taskbar (`taskbar_unpin_store`, Windows' own "Unpin from taskbar" command).
- Windows 11: taskbar icons and Start on the left (the existing `TaskbarAl` tweak, now part of Gaming and Extreme). Windows may protect that value on some builds; it is tried, and Verify does not nag if it is refused.
- Windows 11: pinned apps in Start cleared (`start_clear_pins_win11`): Microsoft's pins policy with an empty list, applied once and released so you can pin your own apps. Best effort, see KNOWN-ISSUES. The "All apps" list cannot be removed.
- Lock and sign-in screens use the quietOS wallpaper (`lockscreen_quietos`, a 51 KB JPEG copied to `C:\Windows\Web\Screen`; Pro and Enterprise honour it, Home may ignore it).

**Other**
- Bug fix: the Windows 10 Start tile tweak used `New-Item -Force` on a policy key that holds other quietOS policies; it now creates the key only when it is missing.
- New op flag `optional` for values Windows may refuse (`TaskbarAl`, `TaskbarDa`): tried, never reported as drift.
- 154 tweaks (Optimized 69, Gaming 105, Extreme 124, 28 optional-only). 96 tests (was 91).

# quietOS 1.0.2 - 2026-10-28

Identity fix for the "intentionally malicious" flag in AME Wizard.

- **Removed `<ProductCode>32</ProductCode>` from `playbook.conf`.** That number identifies one specific registered playbook and had been copied from another playbook early in development (it was always marked "unverified"
  in the notes). A playbook that carries another product's code looks like an impersonation, which is the most likely reason AME Wizard called quietOS "intentionally malicious". Another playbook project reported the same flag, removed
  `ProductCode`, and saw "Unverified" instead. Expect "Unverified" for quietOS too; that is the normal state of a playbook that has not been through the team's verification.
- **No more placeholder links.** `<Git>` and `<Website>` used to point to `github.com/YOUR-USER/quietos`, an address that does not exist. They are now left out unless you supply your real address:
  `python tools/assemble_playbook.py --out quietOS-Playbook.apbx --repo-url https://github.com/<you>/quietos`.
- New `docs/CONTACT-AME.md`: where to reach the AME team, what to attach, what to say, and what to be upfront about.
- Tests: 91 (was 89). New tests fail if a `ProductCode` or a placeholder link ever comes back.
- Nothing else changed: the tweaks, the engine and the menu are the same as 1.0.1.

# quietOS 1.0.1 (hotfix) - 2026-10-28

Fixes the first Windows 11 run of 1.0. Details: docs/HOTFIX-1.0.1.md.

- **The playbook stopped at the end of the user pass** because a leftover app threw a hard error and the playbook halts on errors. Leftovers are now reported only; the mode passes cannot halt AME.
- **Stale provisioning records** ("cannot find the path") are no longer counted as failures; they are remembered and the apps stay blocked for new accounts.
- **Verify bug since 0.2:** an `if` expression assigned to a variable collapsed one-item arrays, so every one-operation tweak was skipped (and logged hundreds of "null/invalid operation" lines). Fixed; a test guards it.
- **Edge exit code 93** (Windows 11 outside the EEA): the script enables the documented "Edge is uninstallable" region policy (backup, JSON check, restore) and retries with Microsoft's own setup. No downloads.
- **Defender:** Windows protects the core service keys in a normal boot. Registry then Service Control Manager are tried and read back; a refusal is reported honestly instead of "removed"; new guided Safe Mode page (key D); package method on build 26100+ no longer misreports.
- **Taskbar:** the dark "Storm" accent is written after the theme activates (fixes the white taskbar on Windows 11), and Windows is told to refresh.
- New install summary file, new Defender commands, `TaskbarDa` failure downgraded. Tests: 89.

# quietOS 1.0.0 - 2026-10-28

First official release. Built on 0.8 after the user's test of 0.8 on Windows 10 (Extreme mode). Full cumulative notes: docs/RELEASE-NOTES.md.

- **Defender still running (Antimalware Service, Core Service, "AI Platform", "Session Helper").** Defender services are now found by name and by the folder their program
  lives in, every change is read back, and a failure of the core service is reported instead of "staged". Re-running the playbook repairs drift (a recorded "removed" is
  no longer trusted blindly). Added `MdCoreSvc`, `MDDlpSvc`, `SecurityHealthService`, web threat defense, SmartScreen and more policies. `defender check` command; the report lists Defender programs by path.
- **New: browser auto-updaters off in Gaming and Extreme** (`browser_updaters_manual`): Chrome/Google Updater, Brave and Firefox update policies (automatic checks off, manual allowed),
  updater services set to start on demand (not disabled, so in-browser updates still work), updater scheduled tasks disabled. Needed two new operations: services and tasks matched by name pattern
  (versioned names such as GoogleUpdaterService147.0.7690.0).
- **New: Anti-cheat category** with a live requirements check (Windows 11 25H2+, UEFI, Secure Boot, TPM 2.0, CPU virtualization, VBS, HVCI, IOMMU, test-signing, driver blocklist) and three
  switches (Memory Integrity + VBS, vulnerable-driver blocklist, CPU mitigations). They are never part of a mode, and while on they replace the conflicting default tweaks (new `conflicts` mechanism in both
  the Python reference and the PowerShell engine). Press A on the page to switch all on. `anticheat` and `opt anticheat on|off` commands. The same check is written into the process report.
- **New: PC-maker helper services** (AMD External Events / Crash Defender, Nahimic / A-Volute, Realtek audio console) set to start on demand in Extreme.
- Process report additions: "expected gone, still running" now covers the browser updaters and vendor helpers; ANTI-CHEAT REQUIREMENTS section.
- Tests: 81 (was 69). New behaviour tests on the simulated Windows: updaters become manual-start and nothing else is touched; vendor helpers only in Extreme and Windows audio/Lenovo Fn stay;
  anti-cheat on drops "VBS off", off restores the Gaming default.
- Docs: RELEASE-NOTES.md (cumulative), ANTI-CHEAT.md, testing log, known issues, reviewer notes, handoff prompt.

# quietOS 0.8.0 - 2026-10-28

Built on top of ChatGPT's 0.7 (which added 0.6, 0.6.1 and 0.7: reworked AppX removal, Copilot desktop MSI handling, wizard defaults, audits, null-snapshot fix).
All of that was reviewed and kept. 0.8 fixes what the user reported on real Windows after 0.7.

- **Menu opened endless empty command windows (my bug, present since 0.2).** The launcher asked `net session` whether it was elevated. That command needs the
  Server service (LanmanServer), which Extreme mode disables, so it always said "not administrator" and relaunched itself forever. The launcher now just runs
  PowerShell; `quietos.ps1` asks Windows directly, relaunches at most once, and has a guard against loops. The file-sharing-server tweak is optional-only now
  (it also breaks `net session` for installers and scripts).
- **Edge was not removed, and Edge Update stayed.** 0.7's replacement script only ran `setup.exe --uninstall`, skipped the updater's `AllowUninstall` switch, ignored Edge Update,
  and when Edge survived it logged a warning but still recorded the tweak as applied. New `quietOS-RemoveEdge.ps1` (Microsoft-signed binaries only, no downloads):
  stops Edge and its updater, sets `AllowUninstall`, runs the signed setup, removes startup entries, verifies, and exits non-zero if Edge is still there.
  The tweak also disables the Edge Update services, sets Microsoft's policies that block Edge Stable from being installed or updated (WebView2 untouched),
  and a surviving Edge is now a visible failure that a re-run retries.
- **New: Edge background policies** (`edge_no_background`, Optimized+): StartupBoostEnabled and BackgroundModeEnabled off, which matters when Edge is kept.
- **Defender still showed in the process list.** More services and policies are now handled on builds below 26100 (MDCoreSvc, WdBoot, SgrmBroker, web threat defense,
  SecurityHealthService, real-time/behaviour/IOAV policies, SmartScreen). The result is checked: see the next item.
- **New: "expected gone, still running" report.** The process report now ends with processes quietOS removed but that are still running (Defender, Edge, OneDrive, Copilot, Teams, Widgets,
  Cross Device, Xbox, Cortana, Skype...). It is written automatically, together with a Verify result, about four minutes after the first sign-in.
- **New: Start menu cleanup.** Windows 10: clears the Productivity/Explore tiles using Microsoft's Start layout policy (applied once, then released).
  Both: hides the recently-added and most-used lists. Windows 11: the "more pins" layout and no Recommended section.
- **New: NVIDIA telemetry container** service off in Gaming and Extreme.
- Script output is now written to the log line by line; unfinished app removal is a real failure instead of a quiet "ok"; re-running the playbook also retries scripts that left something behind.
- Correction to the reviewer notes: versions 0.1 to 0.5 removed Edge with a script that downloads a third-party program. See docs/FOR-REVIEWERS.md.
- Tests: 69 (was 61). New ones cover the launcher, the Server service, Edge, the Start menu tweaks, logging and Defender coverage.

# v0.7.0 - 2026-10-28

- Fixed user/system pass null saved-operation crash in Verify/AutoRepair (confirmed in Windows 11 Home 26200.9711 AME logs); guard invalid snapshots.
- Added Windows 11 dark taskbar reassertion, no-transparency setting, and reversible three-system-desktop-icon defaults.
- Reordered AME browser to first executable task after scripts copy, and desktop menu shortcut plus maintenance tasks to final step.
- Avoided ineffective SYSTEM retry for protected HKCU values.
- Replaced Edge's downloaded, prompting executable flow with a signed local Microsoft installer attempt and truthful post-removal verification.
- Expanded regression tests; see docs/RELEASE-0.7.md and docs/TESTING-v0.7.md.

## quietOS 0.6.1 hotfix (October 28, 2026)

- Fixes Copilot desktop non-MSI installation halting AME during Extreme user pass. The Win32 record is now categorized by known MSI metadata and product GUID; verified MSI is uninstalled using `msiexec`, while non-MSI/unknown records produce MANUAL ACTION warnings and the playbook continues. An AppX Copilot installation is handled by the existing AppX removal operation.
- User-pass final validation now fails only if a verified Copilot MSI uninstall entry remains; non-MSI records are explicitly listed as outstanding work in Verify, not silently claimed to be removed.
- Strengthens restoration of incomplete per-tweak snapshots to avoid indexing absent state entries after an interrupted prior run. Actual root cause of the Windows failure is not independently confirmed without the full error log.
- Windows 10: disables News and interests taskbar weather with `EnableFeeds=0` machine policy and `ShellFeedsTaskbarViewMode=2` current-user preference. Removing the Bing Weather AppX alone is not sufficient.
- Windows 11: disables Widgets policy and hides the Widgets taskbar button with `AllowNewsAndInterests=0` and `TaskbarDa=0`. Existing Web Experience Pack removal remains available in Gaming/Extreme.
- Both build-specific taskbar tweaks default to Optimized/Gaming/Extreme, skip unsupported builds, retain old values for reversal, and are visible in the quietOS console menu (Appearance).
- Preserves the 0.6 Extreme-mode AI cleanup, modern component audit, Xbox selection and AppX verification.
- Added hotfix regression tests (58 Python tests pass); static PowerShell lint and .apbx archive checks pass. Real Windows 10/11 and AME runtime behavior remains unverified by this build environment.

## quietOS 0.6.0 release build (October 2026)

- Extreme automatically enables CrossDeviceResume AppX removal (when present and removable), FabricAI service disabling, removable FabricAI and AI host AppX removal and guarded Microsoft Copilot desktop MSI uninstall.
- Optimized and Gaming keep these off by default but can enable individual tweaks in the console menu Experimental category.
- Fixed wizard selection initialization so it cannot silently exclude Extreme's new defaults. Removed experimental wizard checkboxes that implied disabling Extreme options.
- Expanded modern component audit for both CoreAI naming families and Copilot.
- Protected AppX packages are logged but never force-removed; non-MSI Copilot needs manual uninstall. No WinSxS edits, undocumented feature-ID changes, or modified Windows shell binaries.
- Packaged as a complete AME .apbx and Git-ready source; Windows runtime acceptance and performance are not yet validated.

# quietOS: version history

Note on version labels: the number inside the code stayed at 0.1.0 until the Sapphire round, then became 0.3.0, and now 0.5.0.
The "0.2" and "0.4" names below are release names used in the conversation (0.4 shipped with the label 0.3.0).

## 0.6.0 pre-release candidate (superseded by final release above)
- Reversible Microsoft-documented Search policy controls for web queries/results, search highlights, and File Explorer search history suggestions. The local Search UI and WSearch remain intact; policies may vary by edition/build. **Not** the undocumented SearchWebView feature-id change from ReviOS.
- Prechecked optional AME checkbox for removing the Edge Game Assist AppX package (untick to keep). Remains separate from Xbox services, controller drivers, and WebView2.
- Explicit OFF-by-default experimental AME checkboxes: separately packaged CrossDeviceResume AppX (pattern not independently confirmed), WSAIFabricSvc, removable CoreAI/AIX host AppX, and Microsoft Copilot Win32 MSI-only uninstall. Protected Windows AppX packages are never forced.
- Removed the AI Fabric service from the default Gaming diagnostic-service group. Removed CoreAI/AIX AppX removal from automatic Extreme defaults to avoid destructive unintended Windows servicing changes.
- Copilot Win32 MSI uninstall only accepts exact 'Copilot' / 'Microsoft Copilot' entries from a Microsoft publisher, extracts an MSI GUID, and invokes Microsoft's msiexec directly. Never evaluates arbitrary registry uninstall strings. Non-MSI installers are reported as needing manual removal, and selected removal fails verification when the app remains.
- New F (modern component audit) in the console Menu plus -Cli modern-audit shows Windows 11 modern app identity and selected services. Existing A/V/H>R reports retained.
- The downloadable source and playbook are **not Windows or AME tested**. Non-MSI Copilot, protected package handling, anti-cheat support, and actual process/RAM improvements require real Windows tests.

## 0.5.1  (WINDOWS TEST CANDIDATE; unverified on Windows)
- AME wizard checkbox pages now show REMOVE options pre-ticked for Edge, OneDrive, Outlook, Teams, Phone Link/Dev Home, Copilot, Photos, Snipping Tool, minor tools, Xbox application UI and Xbox overlays. Untick to keep. Xbox SERVICES remain unchecked by default because removing them can break Game Pass, sign-in and some peripherals. Normal mode ignores app-removal checkboxes; it remains theme/wallpaper only.
- On installation/re-run, the wizard resets earlier include/exclude choices before recording the new options; unchecked boxes protect those apps from the chosen mode. The console Menu can still toggle individual tweak IDs later.
- Xbox UI, Xbox overlays, and Xbox services are now separate catalog entries. Xbox package removal is narrowed from Microsoft.Xbox* to specific UI targets; identity provider and controller drivers are not included in Xbox UI/overlay removals.
- AppX removal enumerates bundles plus main packages, logs per-package errors, uses AllUsers with an installed-SID fallback, removes provisioning with error checking, and verifies both registered and provisioned inventory.
- User pass runs a final verification of the FULL selected removal plan, even when an earlier app tweak failed. It halts AME's remaining steps if registered/provisioned app removal fails or status is unknown; no false "all gone" success. Windows-protected AppX packages are reported but not forcibly removed.
- Existing Windows AppX deprovision markers are never removed on undo. App removal remains reinstall-required (NOT fully reversible).
- Console Menu: A = detailed app audit (registered, provisioned, protected and optional desktop-Copilot detection); H > R process report now includes process handles, private bytes and top handle users.
- Widgets removal covers Microsoft.WidgetsPlatformRuntime if present. Extreme's svchost grouping now changes only running shared-process Win32 svchost services, skipping drivers, critical services and gaming-related names.
- Existing Defender/VBS/Windows Update defaults remain unchanged in this test candidate, pending a separate decision on strict anti-cheat posture. No new anti-cheat claim is made.
- The tests and lint are STATIC checks. Run this in a Windows VM snapshot first. There is no guarantee every package can be removed on each Windows build.

## 0.5  (previous)
Fixes apps that stayed installed (Xbox, Copilot, Cortana, Skype) after a run.
- App removal now runs in the TrustedInstaller pass, the way Atlas and Sapphire do it (Sapphire's app task declares
  `privilege: TrustedInstaller`; Atlas stops the app before removing it). It used to run in the per-user pass, the weakest place.
- The app's processes are stopped first (Windows refuses to remove a running app: error 0x80073D02), then removal is retried,
  the provisioned copy is removed, and the result is checked. A second step in the user pass removes copies that belong only to the account.
- Honest results: the end of the log says `All the apps you asked to remove are gone.` or lists `APPS THAT ARE STILL INSTALLED`.
  Non-removable Windows system apps are left alone and reported as such.
- Start menu refresh: stale Xbox/Cortana/Skype entries come from the Start/Search host cache; their temporary state is cleared. Pins untouched.
- Re-running the playbook auto-repairs earlier failures (apps, registry values, services, tasks, hidden Settings pages).
  The menu's Save does not do this, so it never undoes a Windows setting the user changed.
- Wider lists: Xbox = everything named `Microsoft.Xbox*` plus the Gaming app; Cortana = Store app + Windows 10 system variant.

## 0.4
Fixes Copilot not being removed on Windows 10.
- Cause: removal failed (app running) but the code logged a quiet warning and reported success.
- App removal stops the app, retries, verifies. New Windows 11 policy `RemoveMicrosoftCopilotApp` (HKCU\Software\Policies\Microsoft\Windows\WindowsAI) added as a helper.
- New **Verify** (menu V, or `-Cli verify`): compares what quietOS recorded as applied with the live system; **F** re-applies only what is not in place.
- Edge and OneDrive removal got file-presence checks so Verify can see them.

## 0.3
Sapphire-informed lean-out (see SAPPHIRE-NOTES.md). Gaming 83 -> 91 tweaks, Extreme 89 -> 106, 130 tweaks total.
- Gaming: background-apps policy, Game DVR capture off, Widgets/Cross Device/Mail+Calendar removal, diagnostic and contacts services, ~25 more telemetry tasks.
- Extreme: more services, printing / file-sharing server / clipboard history / sensors off, BitLocker/TPM/disk-scan/Defender tasks, Windows AI host components, automatic maintenance off.
- Optional only: Bluetooth, VPN/proxy, SMB client, time sync, reserved storage.
- **Process report** (menu H then R, or `-Cli report`): every process, and every svchost with the services keeping it alive.
- Version label bumped to 0.3.0.

## 0.2.2  (theme)
- Taskbar was blue. Cause: the theme forced the accent colour onto the taskbar and Windows ignored the near-black value.
- Now uses the ReviOS method: Windows' own `dark.theme` + wallpaper, `ColorPrevalence = 0`, no forced accent.
  A new `regfix` operation removes the old near-black accent values only if they still hold exactly what an earlier build wrote.

## 0.2.1  (first real test fix)
- First real run in AME: stuck for many minutes. Cause: protected registry keys were written through Atlas's RunAsTI helper, which does not answer under AME; each call waited 15 minutes.
- Two-pass design: `apply-mode <mode> system` (no `runas`, so AME runs it as TrustedInstaller and protected settings are written directly)
  then `apply-mode <mode> user` (as the logged-in user for HKCU, theme, Edge/OneDrive).
- The TrustedInstaller helper is probed once (45 s); if it does not answer, later requests fail immediately and the log says so.
- Every operation now gets its own log line. Playbook commands use block scalars with single quotes only (the style ReviOS uses).

## 0.2  (the menu)
- The Python/GUI app and the compiled-exe idea were dropped. quietOS is now plain PowerShell: `quietOS-Menu.cmd`, `quietos.ps1`, `lib/*.ps1`.
  Reason: the AME Wizard flagged the Python-bootstrap playbook as "intentionally malicious" and compiled code could not be built or reviewed.
  The user agreed not to bypass the check; the plan is a transparent, readable playbook and contact with the AME team.
- Ghost-Toolbox-style console menu: type a number to toggle `[X]`; nothing changes until S (or Ctrl+S) and a confirmation; P previews; R restore points; H hardware and before/after numbers.
- Desktop and Start menu shortcut "quietOS Menu" with the quietOS icon (installed under Program Files; nothing hidden or disguised).
- `selftest` command, `-Cli` command set for the playbook, static test suite, GitHub workflow (real PowerShell parser on Windows).
- Reviewer notes (FOR-REVIEWERS.md): every action, file hashes, network use, security-sensitive parts.

## 0.1  (Python app era)
- 108 tweaks (75 imported from Atlas by `tools/import_atlas.py`), 276 operations, four modes (Normal, Optimized, Gaming, Extreme),
  snapshots of every changed value for undo, evidence tags, Defender and Windows Update control, quietOS Power Plan and Ultra plan, NVIDIA profile, hardware panel, before/after metrics.
- Python engine and customtkinter GUI; the playbook installed a private Python and downloaded NVIDIA Profile Inspector at install time.
- AME validation errors fixed: radio page with a top line must have at most 3 options; checkbox page at most 4 (pages split).
- Then flagged by the AME Wizard as "intentionally malicious" (cause unknown); five diagnostic playbooks were built; superseded by 0.2.
