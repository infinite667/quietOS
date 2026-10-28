# quietOS 0.6.0 - release build

The deliverable is a complete AME Wizard .apbx (password `malte`), not a patch or a mockup.
No real Windows or AME installation is available to run in this environment. This is a functional release package with Windows runtime testing still outstanding.

## Mode matrix

| Feature | Normal | Optimized | Gaming | Extreme |
|---|---|---|---|---|
| Search web/highlight policy | No | Default | Default | Default |
| Edge Game Assist | Wizard checkbox | Wizard checkbox | Wizard checkbox | Wizard checkbox |
| CrossDeviceResume removable AppX | No | Menu option | Menu option | Automatic |
| AI Fabric service | No | Menu option | Menu option | Automatic |
| FabricAI removable AppX | No | Menu option | Menu option | Automatic |
| CoreAI/AIX removable host packages | No | Menu option | Menu option | Automatic |
| Desktop Microsoft Copilot Win32 MSI | No | Menu option | Menu option | Automatic |

Normal mode ignores wizard removal selections but the user can independently select an optional tweak after installation in the menu. Windows build constraints may skip the new components entirely.

## Known limitations

- AppX protected/nonremovable packages cannot be safely removed through supported AppX cmdlets and are explicitly logged.
- The source names of some newly announced Windows packages remain unverified across supported Windows builds; presence detection determines whether a change is made.
- Win32 Copilot is auto-uninstalled only if the exact Microsoft-published MSI entry is present; non-MSI installations are reported and cause a verification error when selected.
- SearchWebView and Start Experiences are not binary-deleted. Their background web integration is reduced through policies; more invasive removal is intentionally excluded due shell/update risk.
- APPX removals and Copilot uninstall are reinstall-to-undo, not automated reverse operations.
- Current gaming defaults around Defender, VBS/HVCI and updates retain the earlier project's behavior and have not been validated against all anti-cheat systems.

## First run

Use a recoverable Windows VM, install via AME Wizard, reboot, open quietOS Menu, run F (modern audit), A (AppX audit), V (Verify), and H -> R (process report). Save log output from C:\ProgramData\quietOS\logs\.
