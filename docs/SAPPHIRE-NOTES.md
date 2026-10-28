# What I learned from SapphireOS (v0.3 changes)

SapphireOS (HickerDicker/SapphireOS-Playbook, v0.0.4) is very lean. I read its configuration to find out why. **No licence is
stated in the package**, so nothing was copied: every new quietOS tweak is written from public names (service names, task
paths, AppX package names, Microsoft policy keys). Please check its repository licence before reusing anything of theirs.

## Why Sapphire has fewer processes
1. **Many more services are switched off** (about 245 entries). Most of the long list are *drivers* (no process at all), and a
   service that is not running changes nothing. What matters is the running user-mode services, because an `svchost.exe` only
   disappears when **every** service in its group stops.
2. **More apps that start host processes are removed:** Widgets (Windows Web Experience Pack), Cross Device, Copilot and the
   Windows AI components (Core AI, AIX), Mail and Calendar, Quick Assist and others.
3. **A machine policy that forbids background apps** (`LetAppsRunInBackground = 2`), which quietOS did not have.
4. **Scheduled tasks** are disabled by keyword (update, diagnosis, CEIP, BitLocker, TPM, speech, language, and so on).
5. Some trade-offs I will **not** copy (see below).

## What v0.3 adds
| Tier | Added |
|---|---|
| Gaming (stable) | background-app policy, Game DVR capture off, Widgets and Cross Device removal, Mail and Calendar removal, diagnostic/telemetry services, contacts store services, ~25 more telemetry/feedback/maps/language scheduled tasks |
| Extreme | more services (DPS, AutoPlay detection, RDP host, ICS, font cache and others), printing off, file-sharing server off, clipboard history off, sensors off (desktops), BitLocker/TPM/disk-scan/Defender tasks, Windows AI host components, automatic maintenance off |
| Optional only | Bluetooth, VPN/IP helper/proxy auto-detect, SMB client, time sync, reserved storage |

Gaming now selects 91 tweaks (was 83), Extreme 106 (was 89). Every item can be switched off on its menu page.

## What I deliberately did not copy
- **Disabling the `Themes` service** (Windows falls back to a basic look).
- **UAC turned off** (`EnableLUA = 0`), **process mitigations off**, **write-cache buffering off** (risks data loss on a power cut).
- **Renaming `StartMenuExperienceHost.exe` and `SearchHost.exe`** and installing Open-Shell: it removes two processes but
  breaks the Start menu and search, and breaks again after Windows updates.
- Disabling **EventSystem, VaultSvc, UsoSvc, Tcpip6, PEAUTH, SSDPSRV, QWAVE**: they break sign-in storage, updates, IPv6, DRM video or game networking.
- Memory tweaks that **raise** RAM use (`DisablePagingExecutive`, `DisablePageCombining`).

## Be realistic about numbers
Going from about 200 processes to about 100 is already most of what is possible without breaking Windows. Expect another
10 to 25 to come off, not 50. To find out exactly what is left on your PC, open the menu, press **H** and then **R**
(or run `quietos.ps1 -Cli report`). It saves a report that lists every process, and every `svchost` with the services that
keep it alive. Send me that file after applying Extreme and I can target what is left.
