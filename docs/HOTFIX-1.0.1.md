# quietOS 1.0.1 - hotfix for the Windows 11 failure

Found by the first Windows 11 run of 1.0 (Windows 11 Pro 26200.9711, Extreme, AME 0.8.4). The playbook stopped before the end.

## What went wrong, from the log
| What the log showed | Cause | Fix |
|---|---|---|
| `PowerShell command ... apply-mode extreme user ... exit code 1 ... --> Halt.` The playbook stopped. | After removing apps, the engine ended with a hard error because one app (`Microsoft.Edge.GameAssist`) was still installed, and the playbook was set to halt on any error. One stubborn app stopped the whole installation. | A leftover app is now only reported (also in a new install summary file). The two mode passes can no longer halt the playbook. |
| 14 tweaks reported `x failed`, all `FAILED deprovision ...: The system cannot find the path specified` | Windows 11 keeps "provisioning records" whose files are already gone. Windows cannot remove them and they do nothing. A stricter check added in 0.6 counted them as failures. The apps themselves *were* removed. | Those records are recognised, remembered and ignored, and the apps are still blocked from coming back for new accounts. |
| Hundreds of lines `previous snapshot ... has a null/invalid operation at index N` | A genuine bug from my original code: in PowerShell, assigning an `if` expression turns a one-item array into the bare item. Every tweak with exactly one operation looked broken to Verify and was never verified or auto-repaired. | Fixed at the source. A test now fails if the pattern comes back. |
| `quietOS Edge: setup.exe finished with exit code 93`, Edge still installed | Exit 93 is Microsoft saying "not allowed". Outside the EEA, Windows 11 treats Edge as a protected component. | The Edge script now enables the documented "Edge is uninstallable" policy for your device region in `IntegratedServicesRegionPolicySet.json` (backup first, JSON validity check, original restored when Edge is gone) and tries again. Still only Microsoft's own binaries; no downloads. |
| `Windows refused to disable the Defender antivirus service ... Attempted to perform an unauthorized operation` for WinDefend, WdNisSvc, WdFilter, WdNisDrv, WdBoot and MdCoreSvc | Windows protects the core Defender service keys in a normal boot, even from TrustedInstaller and even with Tamper Protection off. This is also why Defender kept running on Windows 10 in 0.8: the changes were refused and only warnings were logged. | 1) The Service Control Manager is tried as a second route and every result is read back. 2) If Windows still refuses, quietOS no longer claims Defender is removed; it says so and adds a guided **Safe Mode** step (menu key **D**), where the protection is not loaded. 3) On Windows 11 build 26100+ the component package does the removal at the restart, so a refused service is no longer reported as a failure there. |
| (reported by the user) The Windows 11 taskbar stays white | The accent colour was the default blue. Choosing the dark preset **Storm** in Personalization > Colors fixes it. | quietOS now writes the Storm accent (all the values Windows writes), after the theme is activated, and tells Windows and Explorer to refresh. |

## Other changes
- `TaskbarDa` (the Widgets button) is protected by Windows on current builds; its failure is now logged as informational because the Widgets policy already covers it.
- End-of-run install summary (`install-summary-*.txt`): apps still installed, Edge still installed, Defender not fully removed, with what to do.
- Defender menu page (key **D**): status, restart into Safe Mode, finish removal, leave Safe Mode; warns about the BitLocker recovery key.
- New commands: `quietos.ps1 -Cli defender finish`, `defender safemode on|off`, `defender check`.
- Tests: 89 (was 81).

## What you do
1. Run the 1.0.1 playbook again on Windows 11. It should now run to the end.
2. Read `install-summary-*.txt` in `C:\ProgramData\quietOS\logs`. It lists anything left, with the next step.
3. If it says Defender is not fully removed: restart into Safe Mode (menu key **D**, option 1), press D again, choose 2, then 3.
4. If Edge is still installed after a restart, run the playbook once more or use menu V then F; the region policy is left enabled for that retry.
