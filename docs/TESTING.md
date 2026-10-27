# Testing quietOS (read this first)

Nothing in this project has been run on real Windows. It was tested only against a simulated registry. Expect to find
bugs. Test in a VM or on a spare PC, with a snapshot or backup taken first.

## Before each run
1. Fresh Windows (10 22H2, 11 23H2, 11 24H2/25H2 or 26H2), x64. Fully updated, then **no pending updates**.
2. Windows Security > Virus and threat protection > Manage settings: turn **Real-time protection** and **Tamper Protection** off.
3. Take a VM snapshot.
4. Plugged in, internet on (browser download).

## Run
1. Open AME Wizard, drag in `quietOS-Playbook.apbx`, follow the pages. Start with Gaming (the default).
2. Restart when AME asks.
3. After the restart, wait about 5 minutes. A scheduled task records the "after" numbers.

## Check
- The desktop is dark with the quietOS wallpaper.
- Open quietOS (Start menu): Status shows the mode and a before/after card. Hardware page lists your hardware.
- Defender: Security page gone/hidden, no `MsMpEng.exe` in Task Manager, no shield in the tray.
- Defender toggle: Restore Defender, restart, check it is back. Remove it again, restart.
- Updates page: Paused, Windows Update page hidden. "Open update window": page is back, updates download. After the
  window, quietOS re-pauses (run `quietOS.exe maintain` to force the check).
- Mode switching: Optimized, Normal, back to Gaming. Registry values you had before come back when going down.
- Power: `powercfg /list` shows quietOS Ultra (Gaming/Extreme) or quietOS Power Plan (Optimized).
- NVIDIA: open NVIDIA Control Panel / Profile Inspector, settings imported (needs an NVIDIA GPU).
- Games and launchers you care about (Steam, Epic, Riot Vanguard, Faceit, etc.).

## What to send me when something breaks
- `C:\ProgramData\quietOS\logs\*.log` (newest few)
- Output of `"C:\Program Files\quietOS\quietOS.exe" status --json`
- Windows version/build and edition (`winver`)
- What you clicked and what you expected

## If AME says there is no configuration
This build uses `Configuration/custom.yml` (as Atlas does). If your AME Wizard expects the other name, rename it to
`main.yml` and repack.

## Undo
quietOS app > Restore > "Undo ALL quietOS changes", then restart. Removed apps must be reinstalled from the Microsoft Store.
