# Known issues and next steps (as of 0.5)

## Not yet confirmed on real hardware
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
