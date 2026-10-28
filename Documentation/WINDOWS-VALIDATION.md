# quietOS 0.6 Windows test plan

**Full 0.6 release build - Windows runtime validation is still outstanding.** Use a disposable Windows VM and a snapshot.

1. Save a VM snapshot. Confirm Windows build (19044, 19045, 22631, 26100, 26200 or 26300); have local admin access and a browser installer on hand.
2. Run the 0.6 .apbx using AME Wizard. Normal is wallpaper/theme-only; other modes remove user-selected bloatware. On each removal page, checked means REMOVE and unchecked means KEEP.
3. In Optimized or Gaming, experimental CrossDeviceResume, AI Fabric, AI host and Copilot desktop switches are available in the quietOS Menu. Extreme applies these automatically on eligible builds, so first test it on a disposable VM snapshot. Uncheck Edge Game Assist in the wizard if you use it.
4. On reboot start quietOS Menu. Press F (modern audit), A (AppX audit), V (Verify), and H then R (process report). Record the complete file paths and take a clean idle baseline.
5. Next VM snapshot: test Edge Game Assist checked, verify Game Bar, Xbox controllers, and Xbox/Game Pass if relevant. Test the experimental toggles **one at a time** with reboot and rollback between tests.
6. For Copilot Win32: the automatic helper accepts only Microsoft-published MSI installations. Non-MSI Copilot is intentionally NOT uninstalled automatically; remove it via Windows Settings > Apps and report the audit result.
7. For Gaming test Steam/Epic/Xbox Game Pass (as applicable), at least two anti-cheat titles, Windows Hello, Bluetooth controllers, Store, local Search, restart and Windows Update. Document exact game/version/anti-cheat, not 'all compatible'.
8. For Extreme compare process count, total handles, private bytes, working set, and CPU idle after identical clean boots. Do not assume service-count reductions imply real gains.

Logs: C:\ProgramData\quietOS\logs\quietos-*.log, verify-*.txt, appx-audit-*.txt, modern-audit-*.txt, process-report-*.txt (if present).

Note: For previously applied app removals, switching off a tweak does not reinstall the removed package. Restoration may require Store/Windows reinstall. Avoid running on a production machine.

**No** protected binary renaming, WinSxS edits, custom Defender removal in new 0.6 experiments, bypass of AME screening, or automatic reinstall of an untrusted application.
