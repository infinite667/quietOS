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
