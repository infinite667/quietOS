# quietOS v0.7.0 - Release notes

*The quieter we become, the more we perform.*

quietOS 0.7 is a maintenance and usability release that also incorporates the improvements introduced in 0.6 and the 0.6.1 hotfix. It is a complete AME Wizard playbook for supported Windows 10/11 x64 builds, with four modes and a PowerShell companion menu.

## New in 0.7

### Reliability
- Fixed the AME halt **`Cannot index into a null array`** during automatic verification/repair. The trace from Windows 11 Home build 26200.9711 identified `Get-VerifyResults` -> `Get-OpScope` on a null/invalid saved operation entry, affecting both system and user passes. Invalid older snapshots are now detected and logged without attempting unsafe repair.
- User-owned registry keys that reject access no longer trigger a potentially ineffective 45-second TrustedInstaller fallback; permission issues are reported directly.
- AppX packages that Windows refuses to remove or deprovision are still reported as outstanding, rather than silently counted as removed.
- Edge removal no longer downloads and executes a third-party installer or invokes an interactive prompt. It only attempts a signed local Microsoft Edge installer; protected or unsuccessful removals remain visible in Verify. WebView2 stays installed.

### Windows desktop and appearance
- Improved Windows 11 dark-mode application: reassert **both Windows/system and app dark modes** after activating the theme, and disable taskbar translucency to avoid the light-looking taskbar. Wallpaper and theme behavior are preserved; verify after Explorer refresh and reboot.
- Desktop system icons are configured to show **This PC**, **User's Files**, and **Recycle Bin**, and hide **Network** and **Control Panel**. Existing personal desktop files/shortcuts are not deleted. These registry choices are reversible through the saved tweak snapshots.

### Installation sequence
1. Copy the quietOS scripts to Program Files (required to run the CLI).
2. Install the selected **Brave / Chrome / Firefox** browser immediately, before debloating. With **None**, no browser is installed. A failed selected-browser install halts before Edge can be removed.
3. Take baseline measurements, record wizard choices, apply machine-wide and then user-specific tweaks.
4. Refresh Explorer and finally create the **quietOS Menu** desktop/Start shortcuts and scheduled tasks.

## Included from 0.6.1
- Improved Copilot desktop installer classification. Microsoft-published Windows Installer (MSI) versions are eligible for the guarded uninstall; non-MSI installations are flagged for manual removal instead of running untrusted uninstall commands.
- Windows 10 **News and interests** weather and Windows 11 **Widgets** taskbar weather are disabled in Optimized/Gaming/Extreme, with registry snapshots for reversal.
- Defensive handling of interrupted user-pass snapshots and more diagnostic error stacks.

## Included from 0.6
- Reworked AppX removal: installed/parent bundles, per-user fallback, provisioned package checks, verification and more informative reporting.
- Preselected remove-by-default wizard options; uncheck to keep. Xbox apps, overlays, and services have separate choices.
- Windows 11 coverage for Widgets Platform Runtime, CrossDeviceResume, FabricAI/Windows AI Fabric, CoreAI/AIX (eligible packages), Edge Game Assist, and Copilot Desktop MSI.
- Experimental AI/CrossDevice cleanup is automatic in Extreme where eligible; individually selectable from the menu in Optimized and Gaming. Protected packages are not forcibly removed.
- Reversible Search web-result/highlight and Explorer suggestions policies.
- Menu audits: **A** apps, **F** modern components, **V** Verify; **H -> R** resource report with process handles and private memory.
- More selective service-host consolidation for Extreme, with documented compatibility tradeoffs.

## Compatibility and limitations
- **Windows runtime and anti-cheat compatibility have not been revalidated for 0.7.** Do not treat static tests as runtime confirmation; test with a VM snapshot or other recovery method.
- Windows may protect system components; those are reported and left intact. Provisioning can fail when Windows payload paths are absent and should be reviewed in the app audit.
- Theme appearance and the desktop icon refresh can require restarting Explorer or signing out. Different OEM themes and Windows 11 Home builds may behave differently.
- Edge, Copilot, and some Store app removal is not automatically reversible: reinstall the required application using a verified installer/store.
- On some games, disabling Defender/VBS/HVCI, Xbox services, or particular Windows components may impact anti-cheat or functionality. Select the required compatible configuration.

**License:** GPLv3. Atlas-derived files retain their upstream copyright/license notices. Project scripts are open for audit.
