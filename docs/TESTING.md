# Testing quietOS (read this first)

Nothing here has been run on real Windows. It was checked statically, and the tweak logic was tested against a simulated
registry (in the Python reference implementation). Expect to find bugs. Use a VM or a spare PC, with a snapshot or backup.

## Before each run
1. Fresh Windows (10 22H2, 11 23H2, 24H2/25H2 or 26H2), x64, fully updated, **no pending updates**.
2. Windows Security > Virus and threat protection > Manage settings: turn off **Real-time protection** and **Tamper Protection**.
3. Take a VM snapshot. Plugged in, internet on (needed for the browser and AME's own checks).

## Run
1. AME Wizard: drag in `quietOS-Playbook.apbx`. Start with Gaming (the default). Restart when asked.
2. A shortcut named **quietOS Menu** (with the quietOS icon) is on the desktop and in the Start menu.

## First thing to do after the restart: the self test
Open a command prompt as administrator and run:
```
"C:\Program Files\quietOS\quietOS-Menu.cmd" selftest ti
```
Every line should say PASS. If any say FAIL, send me the screen text (and the newest file in `C:\ProgramData\quietOS\logs`).

## Using the menu
- Type a number and press Enter to switch an option on or off. `[X]` is on. A `*` marks a change you have not saved.
- **Nothing is changed until you press `S` (or Ctrl+S) and confirm.** `P` previews exactly what Save would do.
- `1-4` pick a mode (this resets the switches to that mode's defaults), `5` Defender, `6-8` Windows Update, `9` pause length.
- `20` and up open a tweak page; type `I 3` for details on item 3. `R` restore points, `H` hardware and before/after numbers, `Q` quit.
- To undo one tweak: switch it off on its page and save. To undo everything: `R`, then `U`.

## Verify: did everything really apply?
Open the menu and press **V**. It compares everything quietOS recorded as applied with what is actually true on the PC right now
(registry values, services, scheduled tasks, apps, optional features, power plan, Edge and OneDrive files) and lists anything
that is not in place. Press **F** to re-apply just those parts. From a command prompt: `quietos.ps1 -Cli verify` or `verify fix`.
The result is also saved as `C:\ProgramData\quietOS\logs\verify-*.txt`.

## Process report (after the playbook, once the desktop is idle for a few minutes)
Open the menu, press **H**, then **R**. It saves a report in `C:\ProgramData\quietOS\logs\process-report-*.txt` listing every process and every `svchost` with the services keeping it alive. Send me that file.

## What to check
| Area | Check |
|---|---|
| Look | Dark desktop with the quietOS wallpaper. |
| Menu | Opens from the desktop shortcut and asks for administrator rights. Pages load. Toggles show `[X]`. |
| Save | Toggle one harmless option, press P (preview), then S. The log shows it applied. Toggle it back and save: undone. |
| Defender | Removed: no MsMpEng.exe, no tray shield. Restore from the menu, restart, it is back. Remove again. |
| Updates | Paused: Windows Update page hidden. Menu option 7/8 changes it. The update window (`quietOS-Menu.cmd` `-Cli updates window`) shows the page. |
| Taskbar (Win 11) | Right-click an app on the taskbar: "End task" is there. |
| Power / NVIDIA | `powercfg /list` shows the plan. NVIDIA: the menu asks before downloading Profile Inspector. |
| Your games | Steam, Epic, Vanguard, Faceit and anything else you care about. |

## If a step seems stuck
- The log is `C:\ProgramData\quietOS\logs\quietos-*.log` (newest file). Each tweak writes a `>` line, then one indented `.` line per operation, then `ok` or `x failed`. The last line is what it is doing now.
- AME shows "reticulating splines" for any long step; that is not an error. Package steps (Defender, telemetry), DISM features and app removal take minutes.
- In Task Manager > Details: `TiWorker.exe`, `DismHost.exe` or `TrustedInstaller.exe` using CPU or disk means it is working.
- Leftover `.ps1` files without a `.done` file in `C:\ProgramData\quietOS\tmp` mean the TrustedInstaller helper did not answer.

## When something breaks, send me
- the newest files in `C:\ProgramData\quietOS\logs`
- the screen text of the menu or the self test
- your Windows build and edition (`winver`) and what you pressed

## If AME says there is no configuration
This build uses `Configuration/custom.yml` (as Atlas does). If your AME Wizard expects `main.yml`, rename it and repack.

## After the playbook: did the apps really go?
The end of the log (`C:\ProgramData\quietOS\logs`, newest file) says either `All the apps you asked to remove are gone.` or
lists `APPS THAT ARE STILL INSTALLED` with the reason for each. If you run the playbook again on the same PC, it first
repairs anything from the earlier run that did not stick. Otherwise open the menu, press **V**, then **F**.
Stale Start menu entries usually disappear after the Start cache refresh and a sign-out; restart Explorer or sign out if one remains.
