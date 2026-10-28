# Anti-cheat (Riot Vanguard, FACEIT) and quietOS

quietOS keeps its tweaks as they are by default. In **Gaming** that includes "Disable Memory Integrity (VBS / HVCI)" and, on older CPUs,
"Disable Spectre/Meltdown mitigations". Both are performance choices, and both now conflict with what the big anti-cheats ask for.
So there is a separate **Anti-cheat** page in the menu (press its number on the main screen). It does two things.

## 1. It shows what the anti-cheats check (read only)
| Check | Vanguard Pre-Check | FACEIT | Can quietOS change it? |
|---|---|---|---|
| Windows 11 25H2 or newer (build 26200+) | yes | Windows 11 required since 14 Oct 2026 | no (Windows version) |
| UEFI boot, GPT disk | yes | yes | no (BIOS; MBR2GPT can convert the disk) |
| Secure Boot | yes | yes | no (BIOS) |
| TPM 2.0 | yes | yes | no (BIOS: fTPM / PTT) |
| CPU virtualization | needed for VBS | needed for VBS | no (BIOS: SVM / VT-x) |
| IOMMU / DMA protection | yes | yes | no (BIOS: IOMMU / VT-d) |
| VBS (virtualization-based security) | yes | yes | **yes, switch below** |
| Memory Integrity (HVCI) | yes | may be asked for | **yes, switch below** |
| Test-signing mode off | refused if on | refused if on | shown with the command to fix it |
| Vulnerable-driver blocklist | checked for vulnerable drivers | checked for vulnerable drivers | **yes, switch below** |

Sources: Riot Support "Vanguard security requirements" and "Vanguard Pre-Check" (June 2026), FACEIT Support "Windows Security
Requirements FAQ". Requirements change; check the vendor page if a game refuses to start.

## 2. It has switches for what Windows can change
- **Memory Integrity (HVCI) and virtualization-based security ON** - replaces the default "Disable Memory Integrity" tweak while on.
- **Microsoft vulnerable-driver blocklist ON.**
- **Keep CPU (Spectre / Meltdown) mitigations ON** - replaces the default "mitigations off" tweak while on.

Press **A** on that page to switch all three on, then **S** to save. Switching one of the default tweaks back on switches the conflicting
anti-cheat switch off (your last choice wins). Everything needs a restart. Command line: `quietos.ps1 -Cli anticheat` (status),
`-Cli opt anticheat on` / `off`.

## Honest notes
- Memory Integrity can cost a few percent performance on some systems, and an old driver that is not compatible can stop it from turning on
  (Windows Security > Device security > Core isolation lists the driver).
- Windows 10 cannot meet the Windows 11 requirements. FACEIT stopped supporting Windows 10 on 14 October 2026.
- Applying the Gaming mode again later keeps the default (VBS off) unless you switch the Anti-cheat page on again.
