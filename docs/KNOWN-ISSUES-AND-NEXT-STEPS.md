# Known issues and next steps (as of 1.0.1)

## Not yet confirmed on real hardware
000. **1.0.1 on Windows 11** (the next test): the playbook runs to the end; `install-summary-*.txt` lists what is left; Edge is gone (region policy step); the taskbar is dark (Storm accent); Defender: on build 26200 the package method should remove it at the restart, otherwise use the Safe Mode page (key D).
00. **1.0 on Windows 11** (the planned next test): menu opens once; Edge, Edge Update and the Defender programs are gone after a restart; the browser updater processes are gone;
   the Anti-cheat page matches what Vanguard's pre-check shows; Start menu. Send `process-report-*.txt` and `verify-*.txt` (written about four minutes after the first sign-in) and the end of the newest log.
   If Defender is still running: `quietos.ps1 -Cli defender check` and the Defender lines of the log.
0. **0.8 fixes:** menu opens normally (including with Extreme applied), Edge and Edge Update are gone, Start tiles gone, Defender processes gone after a restart.
   Send the `process-report-*.txt` and `verify-*.txt` written about four minutes after the first sign-in; the report ends with "EXPECTED GONE, STILL RUNNING".
1. **0.5 app removal.** Need the end of the newest log (`C:\ProgramData\quietOS\logs`) after a re-run: either "All the apps you asked to remove are gone." or the `APPS THAT ARE STILL INSTALLED` list with reasons.
2. **Windows 11.** Everything after the first Windows 11 run was tested on Windows 10 (build 19044/19045).
3. **Theme fix (0.2.2).** Dark taskbar after the ReviOS-style theme: not reported back.
4. **Self-test** (`quietOS-Menu.cmd selftest ti`): never reported.
5. **Defender removal, update pause, browser install, NVIDIA profile download, restore points / undo-all** through the menu: no results reported.
6. **GitHub workflow** (real PowerShell parser, optional NVIDIA Profile Inspector bundling, pack with 7-Zip): never run.

## Known limitations
- NVIDIA Profile Inspector is not bundled (the build environment has no network). The menu downloads it only after the user says yes; the playbook never downloads it.
- Ghost Start menu entries can remain until sign-out even after the app is gone.
- Non-removable Windows system apps are left alone (reported, not failed).
- The Python reference implementation (`src/quietos/`) owns the tweak catalogue and its tests; the PowerShell menu is a port that has no automatic test beyond static checks. Keep them in sync via `tools/export_catalog.py`.
- `quietOS-build-documentation.pdf` and `quietOS-playbook-plan.pdf` describe the old Python app and are out of date.
- AME's "intentionally malicious" check was never explained. Plan: contact the AME team (Discord/GitHub) with the source, `docs/FOR-REVIEWERS.md` and the hashes. Code signing: `docs/SIGNING.md`.

## Ideas, in rough order of value
1. Get the 0.5 log, fix whatever is still listed. Use Verify (menu V) on a finished install.
2. Send the **process report** (menu H then R) after Extreme to target the remaining svchost groups and host processes.
3. Add wizard options (or at least menu defaults) for the 0.3 additions people may want to keep: Bluetooth, printing, clipboard history, Remote Desktop.
4. Pin the Profile Inspector hash in `tools/nvpi.sha256` after the first CI run; bundle it in CI builds.
5. Regenerate the PDFs for the PowerShell version.
6. Consider a native-AME `!appx` block as an additional safety net if scripted removal still fails on some builds.

## Added in 0.8
- If Edge survives (some Windows 11 builds and regions refuse Edge's own uninstaller), the log shows Microsoft's exit code. The next option would be a menu action that
  downloads a reviewed remover **only after the user agrees**, like the NVIDIA tool. It must never run silently in the playbook.
- The Start tile reset uses a documented policy plus an Explorer restart and a simulated key press; it has never been run.
- Disabling the Edge updater means the WebView2 runtime no longer auto-updates through it. Consider a menu note or a monthly reminder.

## Added in 1.0
- The root cause of Defender still running on Windows 10 in 0.8 was not proven. If it persists in 1.0, the next step is the exact Defender lines from the log (the services it could not change and why).
  A Safe Mode route exists for stubborn cases but has not been built.
- Vendor helper services are matched by name pattern; PC makers use different names, so some may be missed. The process report lists what is left.
- Anti-cheat requirements change often. `docs/ANTI-CHEAT.md` has the sources; re-check them when a game refuses to start.
- Disabling the browser updaters means no automatic security updates for the browsers. Consider a reminder in the menu.

## Added in 1.0.1
- The Edge region-policy step edits a Windows system file (backup kept in ProgramData\quietOS, restored once Edge is gone). If a Windows update changes the file layout the step logs that and does nothing. Windows Update may bring Edge back.
- `Microsoft.Edge.GameAssist` could not be removed in the Windows 11 run (no error text). It depends on Edge; try again after Edge is gone (menu V then F).
- The Safe Mode step uses bcdedit and a restart; the BitLocker recovery key may be asked. It is never started automatically.
- The Storm palette values are an approximation of what Windows generates (the accent itself and the preset name are exact).
- Dozens of provisioned app records on that Windows 11 build were stale (the log shows 28 failed deprovision lines); they are now remembered in the state file (`stale_provisioned`).
