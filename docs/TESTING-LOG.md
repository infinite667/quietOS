# What was tested, what was found, what was fixed

The AI that built this has never had Windows, PowerShell or AME available. Everything it can check is static. Everything real
comes from the user's own test runs, reported by dictation, in a virtual machine or on a PC with Windows 10 or 11 x64.

## AI-side checks (no Windows)
- 52 automated tests (`python -m unittest discover -s tests`): the tweak engine against a simulated registry and services (Python reference
  implementation), playbook YAML consistency (wizard limits, options, quoting), bundled resources, and static checks on the PowerShell
  (balanced braces and strings, ASCII only, launcher line endings, every called function defined or built in, every operation type has a handler,
  two-pass wiring, app-removal wiring, expected app names in the removal lists).
- `tools/lint_ps.py`: a small tokenising sanity checker (there is no PowerShell here). It catches typos, not logic errors.
- `quietos.ps1 -Cli selftest [ti]` is meant to be run on Windows (registry helpers, operation/undo logic, TrustedInstaller helper).
  The user has not reported a self-test result.

## Rounds with real Windows
| # | Environment | What happened | Root cause | Fix | Status |
|---|---|---|---|---|---|
| 1 | AME Wizard | "Radio page with a top/bottom line must not have more than 3 options", then "Checkbox page must not have more than 4 options" | AME wizard limits | Pages split; generator and tests enforce both limits | fixed, loaded |
| 2 | AME Wizard | Playbook loaded but flagged "intentionally malicious, reported to Ameliorated" (Python/exe flavor) | unknown (AME rules are not public). Suspects: runtime downloads in bootstrap, bundled TrustedInstaller helper and certificate-trust script, unknown author | Five progressive diagnostic playbooks built (result never reported back). The assistant refused to help bypass the check. User agreed; app replaced by a plain PowerShell menu (0.2) | the menu playbook was then applied by the user in AME; AME reviewers not contacted yet as far as known |
| 3 | Windows 11 x64, Extreme | Stuck "reticulating splines". Log: tweak 13/94 (Disable Windows Error Reporting) finished only with a warning "could not write ... Component Based Servicing ... DisableWerReporting: timed out waiting for the TrustedInstaller helper"; tweak 25/94 (diagnostic tracing) stuck the same way | RunAsTI.cmd does not answer under AME; every protected write waited the 15-minute timeout | 0.2.1: two-pass system/user design, helper probe and fail-fast, per-operation logging | user: "kind of fixed" (the wallpaper changed on re-run) |
| 4 | Windows 11 | Taskbar blue instead of ReviOS-style dark | Theme forced accent on the taskbar (ColorPrevalence = 1); the near-black accent was ignored | 0.2.2: ReviOS method (`dark.theme`), ColorPrevalence = 0, cleanup of the old accent values | fix delivered; user did not report the result |
| 5 | Windows | Extreme went from about 200 to about 100 processes; user wanted fewer, as in Sapphire | Far fewer services/apps/tasks handled than Sapphire | 0.3: Sapphire-informed additions, process report | user: Windows 10 with NVIDIA and AMD software and normal autostart is about 75 processes, "acceptable for 0.3" |
| 6 | Windows 10 | Copilot app still present although Gaming/Extreme should remove it | App removal failed (app running, error 0x80073D02) but code logged a quiet warning and reported success | 0.4: stop app, retry, verify; Verify/Fix feature; Windows 11 policy `RemoveMicrosoftCopilotApp` | user did not confirm |
| 7 | Windows 10 | Xbox apps (ticked for removal), Copilot, Cortana, Skype still installed/visible in Start | App removal ran from the per-user pass; Atlas and Sapphire run it as TrustedInstaller. Also stale Start cache and no end-of-run check | 0.5: removal in the TrustedInstaller pass, leftovers step, Start cache refresh, auto-repair on re-run, end-of-log summary | fix delivered; NOT yet confirmed by the user |

## Things we learned about AME (verified by reading Atlas, ReviOS and Sapphire, or by the user's runs)
- Root file `Configuration/custom.yml` is accepted (Atlas and Sapphire use it; ReviOS uses main.yml).
- Default context of `!powerShell` without `runas` is TrustedInstaller/SYSTEM; `runas: currentUserElevated` is the logged-in user, elevated. HKCU only makes sense in the second.
- Single-line commands with double quotes get mangled (Atlas triples its quotes). Use a block scalar `|` and single quotes only.
- Radio page with a top line: max 3 options. Checkbox page: max 4. Package password is `malte`.
- Native `!appx: {name: 'X*', type: family}` runs as TrustedInstaller and is what Atlas and Sapphire rely on.

## Things we learned about Windows PowerShell 5.1
- Script files without a BOM are read as ANSI: keep every `.ps1` pure ASCII.
- `Get-Date -UFormat %s` is wrong (local-time based): use `[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()`.
- Native commands writing to stderr become terminating errors under `$ErrorActionPreference = 'Stop'`: use the `Invoke-Native` wrapper.
- `ConvertTo-Json` needs `-Depth`; `ConvertFrom-Json` has a 2 MB limit (catalog is about 100 KB); returning `, @()` wraps empty arrays surprisingly.
- Windows refuses to remove a running Store app (0x80073D02): stop its processes first.


## 0.5.1 test candidate (2026-10-28)
- Not run on Windows or AME. New checkbox defaults, AppX verifier and audit require user validation.
- Linux-side Python tests/static lint are the only checks. An AME successful load is NOT yet confirmed for 0.5.1.


## Rounds 8 and 9 (0.7 tested by the user; 0.8 is the answer)
Between 0.5 and 0.7 the project was also edited with ChatGPT (0.6, 0.6.1, 0.7). Findings from the user's tests of 0.7:

| # | Environment | What happened | Root cause | Fix (0.8) | Status |
|---|---|---|---|---|---|
| 8 | Windows, Extreme | Opening "quietOS Menu" opened new empty command windows again and again | The launcher tested for administrator rights with `net session`; that needs the Server service, which Extreme disables (my 0.3 tweak). So it always relaunched itself | Admin check moved into PowerShell with a one-shot guard; file-sharing-server tweak made optional | fix delivered; not yet confirmed |
| 9 | Windows | Edge not removed; Edge and Edge Update in the process list | 0.7's script lacked the `AllowUninstall` switch, ignored Edge Update, and a surviving Edge was logged but recorded as applied. (Atlas's original script downloads a third-party program, which 0.7 correctly removed.) | New Microsoft-only removal script, updater services/tasks disabled, install/update policies for Edge Stable, honest failure | fix delivered; not yet confirmed |
| 10 | Windows | Defender processes still listed although Defender should be removed in Extreme | Not diagnosed: possibly a restart still pending, Tamper Protection, or services the policy method (builds below 26100) did not cover | More services/policies, SmartScreen, and an "expected gone, still running" report that names each leftover and whether a restart is pending | needs the new report from the user |
| 11 | Windows | Start menu still showed Productivity/Explore tiles | No Start layout handling existed | Start layout reset (Windows 10) and Start settings (Windows 11) | fix delivered; not yet confirmed |
| 12 | Windows | Process count "still high" | Not diagnosed without data; Edge and Defender alone explain part of it | The automatic first-sign-in report will provide the data | needs the report |

What worked in 0.7 according to the user: it ran, Copilot and several other apps were removed, and the rest looked fine.


## Rounds 13 to 17 (0.8 tested by the user on Windows 10, Extreme; 1.0 is the answer)

| # | What was seen | Root cause | Fix in 1.0 | Status |
|---|---|---|---|---|
| 13 | Screenshots: Microsoft Defender Antimalware Service (about 113 MB), Core Service, "AI Platform" and "Session Helper" still running | Not proven (no log). Likely candidates: the core service start type was never changed or was refused; a recorded "removed" meant later runs skipped it; new Defender components not on the old lists. The old code reported "staged" even when changes failed | Find by name and by program location, read every change back, report a refused core service, repair on re-run, `defender check`, path-based leftover report | needs a real run |
| 14 | Four "Google Updater (x64)" processes at idle | Chrome's updater runs resident through its services and tasks | Policies + services on demand + tasks disabled for Chrome, Brave, Firefox (Gaming, Extreme) | needs a real run |
| 15 | Vanguard Pre-Check window: Windows 11 25H2 x, Secure Boot x, TPM 2.0 ok, VBS x, HVCI x, IOMMU ok | Windows 10 PC; default Gaming turns VBS/HVCI off. Vanguard Pre-Check and FACEIT now require them | Anti-cheat page with live check and switches that override the conflicting defaults | needs a real run on Windows 11 |
| 16 | Process list at idle about 90 to 100 (about 80 after removing everything): AMD External Events x2, Nahimic / A-Volute, Realtek Audio service x2, MoUSO worker, NVIDIA containers, Lenovo Fn service | OEM helper services start at boot | Start-on-demand for AMD events, Nahimic / A-Volute, Realtek console (Extreme only) | needs a real run |
| 17 | In-game behaviour (League of Legends) on Windows 10 | n/a | n/a | **confirmed good by the user** |

Not changed on purpose: NVIDIA containers (ShadowPlay / GeForce features), the Lenovo Fn-key service, MoUSO (needed for the update window).


## Rounds 18 to 24 (1.0 tested on Windows 11 Pro 26200.9711, Extreme, AME 0.8.4; 1.0.1 is the answer)

| # | What was seen (from the user's Log.yml and Output.txt) | Root cause | Fix in 1.0.1 | Status |
|---|---|---|---|---|
| 18 | Playbook halted: `apply-mode extreme user ... exit code 1 ... handled with filter '!0' --> Halt` | `Invoke-AppxFinish` threw because `Microsoft.Edge.GameAssist` was still installed; the user pass was set to halt on any error | Leftovers are reported only; the pass cannot halt AME; install summary file | fix delivered, not yet run |
| 19 | 14 tweaks `x failed`, all `FAILED deprovision ...: The system cannot find the path specified` | Stale provisioning records (files already gone). The registered apps were removed fine. 0.6's stricter check counted the records as failures | Stale records remembered and ignored; deprovision marker still written | fix delivered |
| 20 | Hundreds of `previous snapshot X has a null/invalid operation at index N` | PowerShell collapses a one-item array assigned from an `if` expression. Every one-operation tweak looked broken and was never verified (bug present since 0.2; 0.7 only hid the symptom with a guard) | Fixed at the source, guarded by a test | fix delivered |
| 21 | `setup.exe finished with exit code 93`, Edge still installed | Microsoft does not allow removing Edge outside the EEA; the decision is read from a Windows region policy file | Enable the documented "Edge is uninstallable" policy for the device region (backup, validity check, restore), retry. Sources: Pureinfotech (tested on 25H2, April 2026), community edge-remover | fix delivered |
| 22 | `Windows refused to disable the Defender antivirus service ... Attempted to perform an unauthorized operation` (WinDefend, WdNisSvc, WdFilter, WdNisDrv, WdBoot, MdCoreSvc); Sense and web-threat services changed fine | Core Defender service keys are protected in a normal boot even from TrustedInstaller and with Tamper Protection off (Windows OS Hub, ElevenForum, LazyAdmin, MalwareTips agree: Safe Mode is the working route). Explains the Windows 10 result in 0.8. On build 26100+ the component package removes Defender at the restart, so my 1.0 check misreported | Registry then Service Control Manager, read back; refusal reported honestly and recorded as NOT removed; guided Safe Mode page (key D); package method not misreported | fix delivered |
| 23 | (user) Windows 11 taskbar stays white | Accent colour left at the default blue. Choosing the dark preset **Storm** in Personalization > Colors fixes it | Storm accent written after theme activation, colours refreshed | fix delivered |
| 24 | `warning: user registry value is protected ... TaskbarDa` | Windows protects that value; the Widgets policy covers it | Logged as informational | fix delivered |

Not found in this log: any result for the browser updaters, the anti-cheat page, or the process counts (the run stopped before the first sign-in report).


## Round 25 (the "intentionally malicious" flag, looked at again in October 2026)

| # | What was seen | Root cause | Fix in 1.0.2 | Status |
|---|---|---|---|---|
| 25 | AME Wizard showed quietOS as "intentionally malicious, reported to Ameliorated" (first seen with the very first build that loaded). The cause was never found; five diagnostic playbooks were built in round 2 and their results never came back | `playbook.conf` contained `<ProductCode>32</ProductCode>`, copied from another playbook (the early notes marked it "unverified"). A ProductCode names one registered playbook, so this looks like an impersonation. Another playbook project reported the same flag, removed the code on advice from an Ameliorated team member, and then saw "Unverified". Placeholder `YOUR-USER` repository links were also in the file | Removed the ProductCode; links only written when a real address is given; tests guard both | fix delivered; NOT yet seen on screen and NOT confirmed by the AME team |


## Round 26 (1.0.2 on Windows 11, by the owner)

| # | What was seen | Root cause | Fix in 1.0.3 | Status |
|---|---|---|---|---|
| 26 | The playbook loaded as **Unverified** (no longer "malicious"): the borrowed ProductCode was the cause | confirmed on screen | none needed | **confirmed by the owner** |
| 27 | Edge was still installed after the playbook; a community remover script removed it completely | Microsoft's own uninstaller (even with the regional policy step) was not enough on that PC; no log was sent, so the exact reason is unknown | hash-pinned fallback (the same trick as that script) plus a cleanup; WebView2 stays | fix delivered; NOT yet run |
| 28 | A search button next to Start, the Microsoft Store pinned on the taskbar, Start centred, default pinned apps in Start | cosmetic requests | `search_taskbar_hidden`, `taskbar_unpin_store`, `TaskbarAl` in Gaming/Extreme, `start_clear_pins_win11` | fix delivered; NOT yet run |
| 29 | The sign-in screen still showed the default Windows background | no lock screen image was set | `lockscreen_quietos` (image copied to `C:\Windows\Web\Screen`, `PersonalizationCSP` values) | fix delivered; NOT yet run |


## Round 30 (1.0.2 / 1.0.3 follow-up: wizard text and menu view, by the owner)

| # | What was seen | Root cause | Fix in 1.1 | Status |
|---|---|---|---|---|
| 30 | The AME Wizard showed "quietOS v1.0.2" and long descriptions on every page; the Tamper Protection sentence appeared on the Defender page even in Gaming and Extreme | wizard text written for completeness, not brevity | plain "quietOS" title and one-line pages | fix delivered; NOT yet seen on screen |
| 31 | When the menu opens, the window is scrolled down and the mode list is hidden; going back to the menu shows it at the top | the first screen is drawn while `mode con` is still resizing the window (likely; not reproduced here) | reset the view after every clear, one short wait before the first screen | fix delivered; NOT yet seen on a PC |
