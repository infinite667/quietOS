# Notices and credits

quietOS is released under the GNU General Public License v3 (see LICENSE).
I am not a lawyer; if you publish this, have the licensing checked.

## Downloaded at run time, never bundled or redistributed

- **Edge fallback file.** Only if Edge is still installed after Microsoft's own uninstaller and the regional policy step,
  `resources/scripts/quietOS-RemoveEdge.ps1` downloads `setup.x64.exe` from
  https://github.com/ShadowWhisperer/Remove-MS-Edge (path `_Source/`), checks it against a pinned SHA-256
  (`0950336e0d633eb645e0cf66780d2102a182caa184264d4f62146fe229f636e7`) and runs it with `--uninstall --system-level --force-uninstall`.
  The method (a modified copy of Microsoft's setup.exe that skips the regional check) comes from that project; the quietOS
  script around it is quietOS's own code, and none of that project's scripts are included. quietOS has not verified that
  project's licence; the file is fetched from its author on the user's PC and is not part of this repository or the playbook.
  It can be switched off with `quietos.ps1 -Cli opt edge-fallback off`.

## Code and data taken from other projects

**Atlas** (https://github.com/Atlas-OS/Atlas), GPL-3.0:
- `src/quietos/data/atlas_tweaks.json`: registry values, service start types and scheduled tasks imported from Atlas
  task files by `tools/import_atlas.py`. Every imported tweak names its source file.
- `resources/scripts/RunAsTI.cmd`: Atlas's revision of AveYo's LeanAndMean RunAsTI (he3als and Xyueta).
- `resources/scripts/OneDriveRemove.cmd`: Atlas `ONED.cmd`.
- `resources/scripts/qos-package.ps1`: adapted from Atlas `packageInstall.ps1`, itself modified from
  https://github.com/he3als/online-sxs.
- `resources/packages/*.cab`: Atlas component packages `Z-Atlas-NoDefender-Package` and `Z-Atlas-NoTelemetry-Package`
  (amd64), unchanged. Their sources are in the Atlas `utilities` repository.

**ReviOS Playbook** (https://github.com/meetrevision/playbook), CC BY-SA 4.0 (one-way compatible with GPLv3):
the lists of services and optional features were informed by it. No ReviOS scripts are included.

**NVIDIA Profile Inspector** (https://github.com/Orbmu2k/nvidiaProfileInspector), MIT: downloaded at build time
and bundled so the playbook is self-contained.

Python libraries used by the app: customtkinter (MIT), psutil (BSD-3-Clause), PyInstaller (GPL with bootloader exception).

## Provided by the project owner
`resources/power/quietOS-Ultra.pow` (the plan's settings; renamed at install time) and `resources/nvidia/quietOS.nip`
(re-encoded to UTF-16). Wallpaper and logo: `tools/make_wallpaper.py`, `tools/make_icon.py`.

## Security note: the test-root trust entry
The Atlas component packages are signed with a Microsoft test-root chain. To install them, `qos-package.ps1` creates the
registry entry `HKLM\SOFTWARE\Microsoft\SystemCertificates\ROOT\Certificates\8A334AA8052DD244A647306A76B8178FA215F344`
(this is what Atlas does). It is left in place because the DISM/SFC repair source needs it. This is the price of the
component-package method for removing Defender. If you do not want it, keep Defender or use the policy method.
