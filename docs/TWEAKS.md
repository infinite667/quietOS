# quietOS 1.1.0 tweak list

Generated from the tweak catalogue. Modes include everything from the modes below them.

## Annoyances

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Disable Tips | optimized | preference | reversible | Atlas: tweaks/qol/disable-tips.yml |
| Disable Settings Tips | optimized | preference | reversible | Atlas: tweaks/qol/disable-settings-tips.yml |
| Disable Windows Feedback | optimized | preference | reversible | Atlas: tweaks/qol/disable-windows-feedback.yml |
| Disable Windows Spotlight | optimized | preference | reversible | Atlas: tweaks/qol/disable-windows-spotlight.yml |
| Disable Windows 11 Settings Banner | optimized | preference | reversible | Atlas: tweaks/qol/disable-win11-settings-banner.yml |
| Disable Recommendations in the Start Menu | optimized | preference | reversible | Atlas: tweaks/qol/shell/no-recommendations-start-menu.yml |
| Disable Microsoft Copilot | optimized | documented | reversible | Atlas: tweaks/qol/taskbar/disable-copilot.yml |
| Disable Windows Chat | optimized | documented | reversible | Atlas: tweaks/qol/taskbar/disable-windows-chat.yml |
| Hide 'Meet Now' on Taskbar | optimized | preference | reversible | Atlas: tweaks/qol/taskbar/hide-meet-now.yml |
| Disable News and Interests | optimized | documented | reversible | Atlas: tweaks/qol/taskbar/disable-news-and-interests.yml |
| Disable Cloud Optimized Content on Taskbar | optimized | preference | reversible | Atlas: tweaks/qol/taskbar/disable-cloud-optimized-content.yml |
| Disable Automatic Updates for Apps in Store | optional only | preference | reversible | Atlas: tweaks/qol/disable-store-auto-updates.yml |
| Disable Spell Checking | optional only | preference | reversible | Atlas: tweaks/qol/disable-spell-checking.yml |

## Anti-cheat

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Memory Integrity (HVCI) and virtualization-based security ON | optional only | documented | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Microsoft vulnerable-driver blocklist ON | optional only | documented | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Keep CPU (Spectre / Meltdown) mitigations ON | optional only | documented | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |

## Appearance

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| quietOS dark theme and wallpaper | normal | preference | reversible | quietOS |
| Classic right-click menu (Windows 11) | optional only | preference | reversible | quietOS |
| Turn off transparency effects | optional only | preference | reversible | quietOS |
| Hide Windows 10 News and interests weather on taskbar | optimized | documented | reversible | Microsoft Learn: Policy CSP Feeds/FeedsEnabled; Microsoft Support News and interests |
| Hide Windows 11 Widgets weather on taskbar | optimized | documented | reversible | Microsoft Learn: Taskbar policy settings, Allow widgets; Microsoft Support Widgets |
| Windows 10: clear the Start menu tiles (Productivity, Explore) | optimized | claimed | hard | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Start menu: hide 'recently added' and 'most used' lists | optimized | documented | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Windows 11: Start without the Recommended section | optimized | claimed | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Windows 11: clear the pinned apps in Start | gaming | claimed | hard | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Sign-in and lock screen: use the quietOS wallpaper | gaming | claimed | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |

## Bloatware

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Remove sponsored third-party apps | optimized | preference | reinstall | quietOS |
| Remove preinstalled Microsoft apps | optimized | preference | reinstall | quietOS |
| Remove the new Outlook | gaming | preference | reinstall | quietOS |
| Remove Microsoft Teams (personal) | gaming | preference | reinstall | quietOS |
| Remove the Copilot app | gaming | preference | reinstall | quietOS |
| Remove Dev Home and Phone Link | gaming | preference | reinstall | quietOS |
| Remove Photos | optional only | preference | reinstall | quietOS |
| Remove Snipping Tool | optional only | preference | reinstall | quietOS |
| Remove Camera, Alarms, Sound Recorder, Sticky Notes, OneNote | optional only | preference | reinstall | quietOS |
| Remove Widgets (Windows Web Experience Pack) | gaming | reasoned | reinstall | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Remove Cross Device (Phone Link helper) | gaming | reasoned | reinstall | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Remove Mail and Calendar (old app) | gaming | preference | reinstall | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Remove Quick Assist, Family, Windows Backup and Edge DevTools (Extreme) | extreme | preference | reinstall | quietOS (candidates informed by a SapphireOS review; written from documented names) |

## Components

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Remove Microsoft Edge and Edge Update | gaming | preference | reinstall | quietOS |
| Remove OneDrive | gaming | preference | reinstall | quietOS |
| Remove the Recall optional feature | extreme | reasoned | restart | quietOS |
| Turn off reserved storage (optional) | optional only | documented | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |

## Experimental

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Remove removable Windows AI host packages (Extreme; experimental) | extreme | reasoned | reinstall | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Remove CrossDeviceResume AppX when present (Extreme; experimental) | extreme | reasoned | reinstall | ReviOS 26.10 release notes (feature existence only; package identity unverified) |
| Disable Windows AI Fabric service (Extreme; experimental) | extreme | reasoned | restart | ReviOS 26.10 release notes and quietOS service inventory |
| Remove removable Windows FabricAI AppX (Extreme; experimental) | extreme | reasoned | reinstall | ReviOS 26.10 release notes; package identity remains unverified on real Windows |
| Remove verified Copilot desktop MSI; report non-MSI (Extreme) | extreme | reasoned | reinstall | quietOS 0.5.1 Copilot uninstall-entry audit; original guardrail implementation |

## Explorer

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Configure Explorer to Show All Files with File Extensions | optional only | preference | reversible | Atlas: tweaks/qol/explorer/show-files.yml |
| Open File Explorer to This PC | optional only | preference | reversible | Atlas: tweaks/qol/explorer/open-to-this-pc.yml |
| Enable Long Paths | optional only | preference | reversible | Atlas: tweaks/qol/explorer/enable-long-paths.yml |
| Revert to Classic Search | optional only | preference | reversible | Atlas: tweaks/qol/explorer/classic-search.yml |
| Hide Recent Items | optional only | preference | reversible | Atlas: tweaks/qol/explorer/hide-frequently-used-items.yml |
| Disable Aero Shake | optional only | preference | reversible | Atlas: tweaks/qol/shell/disable-aero-shake.yml |

## Gaming

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Disable Mouse Acceleration | gaming | preference | reversible | Atlas: tweaks/qol/disable-mouse-accel.yml |
| Disable Dynamic Lighting | gaming | preference | reversible | Atlas: tweaks/qol/disable-dynamic-lighting.yml |
| Enable DirectPlay and legacy components | gaming | documented | restart | quietOS |
| Apply the quietOS NVIDIA profile | gaming | claimed | reversible | quietOS |
| Turn off Game DVR background capture | gaming | claimed | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Remove Edge Game Assist app (optional selection) | optional only | preference | reinstall | ReviOS features list; Microsoft Edge Game Assist FAQ |

## Performance

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Disable Startup Delay | optimized | claimed | reversible | Atlas: tweaks/qol/startup-shutdown/disable-startup-delay.yml |
| Disable Menu Hover Delay | optimized | preference | reversible | Atlas: tweaks/qol/shell/disable-menu-delay.yml |
| Configure the Multimedia Class Scheduler Service | optimized | documented | reversible | Atlas: tweaks/performance/config-mmcss.yml |
| Respect Power Modes Windows Search Indexing | optimized | documented | reversible | Atlas: tweaks/performance/respect-power-modes-search.yml |
| Disable Background Apps | gaming | claimed | reversible | Atlas: tweaks/performance/disable-background-apps.yml |
| Prioritize Foreground Applications | gaming | claimed | reversible | Atlas: tweaks/performance/system/win32-priority-separation.yml |
| Configure Automatic Maintenance | gaming | claimed | reversible | Atlas: tweaks/performance/config-automatic-maintenance.yml |
| Disable SMB Bandwidth Throttling | gaming | claimed | reversible | Atlas: tweaks/networking/shares/disable-smb-bandwidth-throttling.yml |
| Decrease Shutdown Time | gaming | claimed | reversible | Atlas: tweaks/qol/startup-shutdown/decrease-shutdown-time.yml |
| Configure Visual Effects | extreme | claimed | reversible | Atlas: tweaks/qol/visual-effects.yml |
| Edge: no startup boost and no background mode | optimized | documented | reversible | quietOS |
| Stop apps running in the background (policy) | gaming | documented | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Turn off automatic maintenance and fault-tolerant heap (Extreme) | extreme | claimed | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |

## Power

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| quietOS Power Plan | optimized (only up to optimized) | claimed | reversible | quietOS |
| quietOS Ultra power plan | gaming | claimed | reversible | quietOS |
| Disable hibernation and Fast Startup | gaming | preference | restart | quietOS |

## Privacy

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Disable Activity Feed | optimized | documented | reversible | Atlas: tweaks/privacy/disable-activity-feed.yml |
| Disable App Launch Tracking | optimized | documented | reversible | Atlas: tweaks/privacy/disable-app-launch-tracking.yml |
| Disable Device Health Attestation Monitoring and Reporting | optimized | documented | reversible | Atlas: tweaks/privacy/disable-device-monitoring.yml |
| Disable Experimentation | optimized | documented | reversible | Atlas: tweaks/privacy/disable-experimentation.yml |
| Disable Online Speech Recognition | optimized | documented | reversible | Atlas: tweaks/privacy/disable-online-speech-recognition.yml |
| Disable Performance Track | optimized | documented | reversible | Atlas: tweaks/privacy/disable-perf-track.yml |
| Disable OOBE Privacy Experience | optimized | documented | reversible | Atlas: tweaks/privacy/disable-privacy-experience.yml |
| Disable Resultant Set of Policy (RSoP) Logging | optimized | documented | reversible | Atlas: tweaks/privacy/disable-rsop-logging.yml |
| Disable Automatic Updates Of Speech Data | optimized | documented | reversible | Atlas: tweaks/privacy/disable-speech-auto-updates.yml |
| Do Not Use Diagnostic Data For Tailored Experiences | optimized | documented | reversible | Atlas: tweaks/privacy/disable-tailored-experiences.yml |
| Disable Most Frequently Used Applications | optimized | documented | reversible | Atlas: tweaks/privacy/disable-user-tracking.yml |
| Disable Website Access to Language List | optimized | documented | reversible | Atlas: tweaks/privacy/disable-web-lang-list-access.yml |
| Disable Windows Error Reporting | optimized | documented | reversible | Atlas: tweaks/privacy/disable-win-error-reporting.yml |
| Disallow Upload and Publish of User Activities | optimized | documented | reversible | Atlas: tweaks/privacy/disallow-user-activity-upload.yml |
| Configure Search on the Taskbar | optimized | documented | reversible | Atlas: tweaks/privacy/search-settings.yml |
| Search: hide the search button on the taskbar | gaming | preference | reversible | quietOS (derived from the imported search tweak) |
| Disable Advertising ID | optimized | documented | reversible | Atlas: tweaks/privacy/advertising/disable-advertising-info.yml |
| Disable Sync Provider Notifications | optimized | documented | reversible | Atlas: tweaks/privacy/advertising/disable-sync-provider-notifs.yml |
| Disable NVIDIA Control Panel Telemetry | optimized | documented | reversible | Atlas: tweaks/privacy/apps/disable-nvidia-telemetry.yml |
| Disable Office Telemetry | optimized | documented | reversible | Atlas: tweaks/privacy/apps/disable-office-telemetry.yml |
| Disable Settings Sync | optimized | documented | reversible | Atlas: tweaks/privacy/cloud/disable-setting-sync.yml |
| Disable Suggested Ways to Finish Setting Up Your Device | optimized | documented | reversible | Atlas: tweaks/privacy/cloud/disable-suggest-ways-to-finish-setup.yml |
| Disallow Message Service Cloud Sync | optimized | documented | reversible | Atlas: tweaks/privacy/cloud/disallow-message-cloud-sync.yml |
| Disable Key Management System Telemetry | optimized | documented | reversible | Atlas: tweaks/privacy/telemetry/disable-activation-telemetry.yml |
| Disable Customer Experience Improvement Program | optimized | documented | reversible | Atlas: tweaks/privacy/telemetry/disable-ceip.yml |
| Disable Diagnostic Tracing | optimized | documented | reversible | Atlas: tweaks/privacy/telemetry/disable-diagnostic-tracing.yml |
| Disable Input Telemetry | optimized | documented | reversible | Atlas: tweaks/privacy/telemetry/disable-input-telemetry.yml |
| Disallow Telemetry and Data Collection | optimized | documented | reversible | Atlas: tweaks/privacy/telemetry/disallow-data-collection.yml |
| Configure Content Delivery Manager | optimized | documented | reversible | Atlas: tweaks/debloat/config-content-delivery.yml |
| Disable Scheduled Tasks | optimized | documented | reversible | Atlas: tweaks/debloat/disable-scheduled-tasks.yml |
| Disable Program Compatibility Assistant (PCA) | gaming | documented | reversible | Atlas: tweaks/privacy/disable-pca.yml |
| Turn off Recall and AI data analysis | optimized | documented | reversible | quietOS |
| Remove telemetry components (package) | gaming | claimed | restart | quietOS |

## Search

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Disable web results in Windows Search (keep local search) | optimized | documented | reversible | Microsoft Learn: Search policy CSP and Windows privacy GPO reference |
| Disable Explorer search history suggestions | optimized | documented | reversible | Microsoft Learn: ADMX_WindowsExplorer DisableSearchBoxSuggestions |

## Security hardening

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Restrict Anonymous Access | optimized | documented | reversible | Atlas: tweaks/networking/shares/restrict-anonymous-access.yml |
| Restrict Anonymous Enumeration of Shares | optimized | documented | reversible | Atlas: tweaks/networking/shares/restrict-anonymous-enumeration.yml |
| Blocks Anonymous Enumeration of SAM Accounts | optimized | documented | reversible | Atlas: tweaks/security/block-anonymous-enum-sam.yml |
| Disable Remote Assistance | optimized | documented | reversible | Atlas: tweaks/security/disable-remote-assistance.yml |
| Disable Windows Platform Binary Table Execution (WPBT) | gaming | documented | reversible | Atlas: tweaks/qol/system/disable-wpbt.yml |
| Disable PowerShell 2.0 | optimized | documented | restart | quietOS |

## Security trade-offs

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Disable Memory Integrity (VBS / HVCI) | gaming | documented | restart | quietOS |
| Disable Spectre/Meltdown mitigations (CPU-aware) | gaming | claimed | restart | quietOS |

## Services

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Telemetry and diagnostics services | optimized | claimed | restart | quietOS |
| Services both Atlas and ReviOS disable | gaming | claimed | restart | quietOS |
| Extra services (Extreme) | extreme | reasoned | restart | quietOS |
| Keep services grouped in shared svchost processes | extreme | claimed | restart | quietOS |
| Disable SysMain (Superfetch) | extreme | claimed | restart | quietOS |
| Disable Windows Search indexing | extreme | claimed | restart | quietOS |
| More diagnostic and telemetry services | gaming | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Contacts and calendar store services | gaming | reasoned | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| More telemetry, feedback and background scheduled tasks | gaming | claimed | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| More services (Extreme) | extreme | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Disable printing services (Extreme) | extreme | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Disable the file-sharing server (optional) | optional only | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Disable clipboard history service (Extreme) | extreme | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Disable sensor services on desktops (Extreme) | extreme | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Maintenance, BitLocker, TPM, disk-scan and Defender tasks (Extreme) | extreme | claimed | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Disable Bluetooth services (optional) | optional only | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Disable VPN, IP helper and proxy auto-detect services (optional) | optional only | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Disable the SMB client (optional) | optional only | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Disable time synchronisation (optional) | optional only | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| NVIDIA telemetry container service | gaming | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| Browser auto-updaters off (update from inside the browser) | gaming | documented | reversible | quietOS (candidates informed by a SapphireOS review; written from documented names) |
| PC-maker helper services (Extreme) | extreme | claimed | restart | quietOS (candidates informed by a SapphireOS review; written from documented names) |

## Taskbar

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Add 'End task' to the taskbar | optimized | documented | reversible | Atlas: tweaks/qol/taskbar/end-task.yml |
| Set Taskbar to Align Left | gaming | preference | reversible | Atlas: tweaks/qol/taskbar/set-to-left.yml |
| Disable Task View on Taskbar | optional only | preference | reversible | Atlas: tweaks/qol/taskbar/hide-task-view.yml |
| Disable Show Desktop Peek on Taskbar | optional only | preference | reversible | Atlas: tweaks/qol/taskbar/disable-desktop-peek.yml |
| Taskbar: unpin the Microsoft Store | gaming | preference | hard | quietOS (candidates informed by a SapphireOS review; written from documented names) |

## Windows Update

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Disable WU Auto-Reboot | optimized | documented | reversible | Atlas: tweaks/qol/windows-update/disable-auto-reboot.yml |
| Disable Delivery Optimization | optimized | documented | reversible | Atlas: tweaks/qol/windows-update/disable-delivery-optimization.yml |
| Restrict Windows Insider | optimized | documented | reversible | Atlas: tweaks/qol/windows-update/disable-insider.yml |
| Disable MSRT telemetry | optimized | documented | reversible | Atlas: tweaks/qol/windows-update/disable-msrt-telemetry.yml |
| Disable WU Nagging | optimized | preference | reversible | Atlas: tweaks/qol/windows-update/disable-nagging.yml |

## Xbox

| Tweak | From mode | Evidence | Undo | Source |
|---|---|---|---|---|
| Disable Xbox services | optional only | preference | restart | quietOS |
| Remove Xbox apps | optional only | preference | reinstall | quietOS |
| Remove Xbox Game Bar and capture overlays | optional only | preference | reinstall | quietOS |

