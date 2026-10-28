# quietOS 0.7 - Windows validation checklist

These are tests to run, not claims of successful Windows/AME validation.

## Before installation
- Use a Windows 10 19044/19045 or Windows 11 22631/26100/26200/26300 VM or PC with an image/restore option.
- Save the existing `C:\ProgramData\quietOS\.state` and logs if testing an upgrade; do not manually alter state JSON.
- Confirm selected browser choice, mode, optional Xbox choices and Windows build. Record before measurements.

## AME Wizard
- Load `quietOS-v0.7.0.apbx`. Password for inspection: `malte`.
- Verify browser installation occurs before `apply-mode`, including failure handling (no browser selected means no install).
- Confirm no `Cannot index into a null array` in system/user passes. Any invalid old snapshots should produce warnings rather than halt.
- Review AppX errors and ensure remaining registered/provisioned packages are reported, not silently claimed removed.
- Confirm the desktop/Start Menu `quietOS Menu` shortcut is created after applying mode and restarting Explorer.

## Desktop appearance
- Windows 11: verify both apps and taskbar/Start are dark, without unwanted bright/white taskbar. If changed only after sign-out, record that.
- Windows 10 and 11: verify This PC, User's Files, and Recycle Bin icons are shown; Network and Control Panel system icons hidden. Personal desktop files must remain untouched.
- In Optimized/Gaming/Extreme confirm weather/Widgets taskbar item is hidden after Explorer restart/sign-out; Normal is unchanged.

## After applying/rebooting
- Run `quietos.ps1 -Cli verify`, `-Cli apps`, `-Cli modern-audit`, `-Cli report` as administrator; or use menu V/A/F/H->R.
- Test app removal and reinstallation workflows, browsers, Windows Update, gaming launchers and anti-cheat for your own software; do not assume compatibility from process counts.
- Compare idle process count, memory and handles after a repeatable idle interval; examine remaining `svchost` services before requesting further disablements.
- Send the newest `quietos-*.log`, AME `Output.txt`/`Log.yml`, verify report, and process report if anything fails.

## Build checks completed off-Windows
- Python unittest suite including generator/static checks.
- PowerShell ASCII and local lint checks (not equivalent to Windows PowerShell 5.1 parsing).
- Generated encrypted APBX ZIP archive extraction and presence of entrypoint/configuration/catalogue.
