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
