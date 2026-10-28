# quietOS 0.6.1 - Hotfix notes

Date: 2026-10-28

## Scope and the user report

Observed on the user's Windows installation running quietOS 0.6 Extreme: after the user pass tried the separate Microsoft Copilot desktop uninstall, the log reported a `non-MSI` installation, followed by `Cannot index into a null array`. AME Wizard halted on the `apply-mode extreme user` PowerShell action.

The exact original statement responsible for the null-array error has NOT been identified from a full stack trace. The changes below address the unsafe behavior and harden the most likely user-pass indexing path.

## Copilot installer handling

- `Microsoft.Copilot*` (Store/AppX): existing all-user AppX/provisioning removal and verification remain unchanged.
- Separately installed Win32 desktop Copilot, exact name `Copilot`/`Microsoft Copilot` and Microsoft publisher:
  - Windows Installer registry record with GUID key, or conventional `msiexec /I{GUID}`/`/X{GUID}` uninstall command: verified MSI candidate. Uses Windows' `msiexec.exe /x {GUID} /qn /norestart` and checks installed MSI entries afterward.
  - Unknown/non-MSI: never launch an arbitrary EXE or `UninstallString`. Report the version as `MANUAL ACTION` and continue the AME playbook. Users may remove it through Settings > Apps.
- The final user-pass gate blocks only when matching *MSI* entries remain. The Verify report still lists non-MSI installations as outstanding manual tasks. Non-MSI is NOT claimed removed.
- An interrupted previous run can leave a short operation snapshot; the completion routine now rebuilds missing deferred placeholders rather than indexing a nonexistent entry.

## Taskbar weather and Widgets

| Windows | Policy applied | Per-user preference | Modes |
|---|---|---|---|
| Windows 10 builds 19044/19045 | `HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Feeds\EnableFeeds=0` | `HKCU\Software\Microsoft\Windows\CurrentVersion\Feeds\ShellFeedsTaskbarViewMode=2` | Optimized/Gaming/Extreme |
| Windows 11 builds 22631+ (supported subset) | `HKLM\SOFTWARE\Policies\Microsoft\Dsh\AllowNewsAndInterests=0` | `HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced\TaskbarDa=0` | Optimized/Gaming/Extreme |

Removing `Microsoft.BingWeather*` does not disable Windows 10's News and interests taskbar. Windows 11's weather icon is part of Widgets. The new entries are reversible using saved registry snapshots in the quietOS Menu Appearance category. A sign-out or Explorer refresh may be required; if the policy is not honored on a Windows Home build, the per-user preference still provides a best-effort option.

## Installation / validation

1. Make a recoverable VM snapshot, or back up data on a test machine.
2. Open `quietOS-v0.6.1.apbx` with AME Wizard (archive password `malte`); repeat the same mode/checkbox selections when upgrading an existing 0.6 install.
3. Reboot/sign out. Confirm the weather/widget taskbar item is hidden; run `V` (Verify), `A` (AppX audit), `F` (modern audit), `H` -> `R` (process report).
4. If standalone Copilot still appears in Settings > Apps, use that built-in Uninstall UI for unsupported non-MSI installations. Do not assume it was removed.
5. Inspect `C:\ProgramData\quietOS\logs\quietos-*.log` and `verify-*.txt`; provide the exact failure statement and script stack if any error persists.

## Validation performed locally

- Python reference/static tests: 58 passed.
- PowerShell ASCII, balanced tokens and script sanity: passed.
- AME generator, password-protected ZIP creation and full archive extraction: checked.
- NOT performed: real Windows PowerShell 5.1 parse/execution, Windows 10/11 AppX execution, AME runtime execution, gaming/anti-cheat benchmarks.

## Sources for taskbar controls

- Microsoft Learn - Policy CSP: Feeds (Windows 10 News and interests): https://learn.microsoft.com/en-us/windows/client-management/mdm/policy-csp-feeds
- Microsoft Learn - Taskbar policy settings (Windows 11 Widgets): https://learn.microsoft.com/en-us/windows/configuration/taskbar/policy-settings
- Microsoft Support - Stay up to date with news and interests: https://support.microsoft.com/en-us/windows/experience/stay-up-to-date-with-news-and-interests
- Microsoft Support - Widgets in Windows: https://support.microsoft.com/en-us/windows/experience/personalization/stay-up-to-date-with-widgets-in-windows
