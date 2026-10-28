"""
Extra tweaks for lowering idle process count, RAM and background activity (added in v0.3).

Where the ideas came from: a review of the SapphireOS playbook (no licence is stated for it, so nothing is copied).
Every entry here is written independently from public names: Windows service names, scheduled task paths, AppX
package names and Microsoft policy keys.

Tiering:
  gaming   safe and stable: removes things that spawn background processes, or are pure telemetry/diagnostics
  extreme  also removes features some people use (printing, file-sharing server, RDP host, clipboard history...)
  optional never part of a mode, you switch these on yourself in the menu

Honest note: disabling a service that is not running does not change the process count. What lowers the count is
emptying whole svchost groups and removing apps that start host processes. The menu's process report (H, then R)
shows what is still running, so the next round can be targeted.
"""

SRC = "quietOS (candidates informed by a SapphireOS review; written from documented names)"


def _svc(names, start=4):
    return [{"t": "svc", "name": n, "start": start} for n in names]


def _appx(names):
    return [{"t": "appx", "names": names}]


def _task(paths):
    return [{"t": "task", "path": p} for p in paths]


def _reg(path, name, data, typ="REG_DWORD"):
    return {"t": "reg", "path": path, "name": name, "type": typ, "data": data}


W = "\\Microsoft\\Windows\\"

GAMING_TASKS = [
    W + "Application Experience\\ProgramDataUpdater",
    W + "Application Experience\\StartupAppTask",
    W + "Customer Experience Improvement Program\\KernelCeipTask",
    W + "Autochk\\Proxy",
    W + "Feedback\\Siuf\\DmClient",
    W + "Feedback\\Siuf\\DmClientOnScenarioDownload",
    W + "Windows Error Reporting\\QueueReporting",
    W + "Maps\\MapsToastTask",
    W + "Maps\\MapsUpdateTask",
    W + "Power Efficiency Diagnostics\\AnalyzeSystem",
    W + "Shell\\FamilySafetyMonitor",
    W + "Shell\\FamilySafetyRefreshTask",
    W + "DiskFootprint\\Diagnostics",
    W + "Device Information\\Device",
    W + "Device Information\\Device User",
    W + "HelloFace\\FODCleanupTask",
    W + "WDI\\ResolutionHost",
    W + "SettingSync\\BackgroundUploadTask",
    W + "SettingSync\\NetworkStateChangeTask",
    W + "LanguageComponentsInstaller\\Installation",
    W + "LanguageComponentsInstaller\\ReconcileLanguageResources",
    W + "LanguageComponentsInstaller\\Uninstallation",
    W + "Speech\\SpeechModelDownloadTask",
    W + "UPnP\\UPnPHostConfig",
    W + "PI\\Sqm-Tasks",
]
EXTREME_TASKS = [
    W + "BitLocker\\BitLocker Encrypt All Drives",
    W + "BitLocker\\BitLocker MDM policy Refresh",
    W + "Chkdsk\\ProactiveScan",
    W + "Chkdsk\\SyspartRepair",
    W + "Data Integrity Scan\\Data Integrity Scan",
    W + "Data Integrity Scan\\Data Integrity Scan for Crash Recovery",
    W + "TPM\\Tpm-HASCertRetr",
    W + "TPM\\Tpm-Maintenance",
    W + "RecoveryEnvironment\\VerifyWinRE",
    W + "Sysmain\\ResPriStaticDbSync",
    W + "Sysmain\\WsSwapAssessmentTask",
    W + "Diagnosis\\Scheduled",
    W + "CloudExperienceHost\\CreateObjectTask",
    W + "NlaSvc\\WiFiTask",
    W + "Windows Defender\\Windows Defender Cache Maintenance",
    W + "Windows Defender\\Windows Defender Cleanup",
    W + "Windows Defender\\Windows Defender Scheduled Scan",
    W + "Windows Defender\\Windows Defender Verification",
]

MORE = [
    # ------------------------------------------------------------------ gaming tier: stable
    dict(id="policy_no_background_apps", name="Stop apps running in the background (policy)",
         desc="Machine-wide Microsoft policy 'Let Windows apps run in the background: force deny'. Fewer background app "
              "processes. Store apps still work when opened; some stop live tiles and notifications while closed.",
         category="Performance", min_mode="gaming", evidence="documented", reversible="reversible",
         ops=[_reg(r"HKLM\SOFTWARE\Policies\Microsoft\Windows\AppPrivacy", "LetAppsRunInBackground", 2)]),
    dict(id="gamedvr_capture_off", name="Turn off Game DVR background capture",
         desc="Stops the Xbox Game Bar from recording in the background. Clips and Win+Alt+R recording stop working.",
         category="Gaming", min_mode="gaming", evidence="claimed", reversible="reversible",
         ops=[_reg(r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled", 0)]),
    dict(id="appx_widgets", name="Remove Widgets (Windows Web Experience Pack)",
         desc="Removes the Widgets host and the web view processes it starts. Windows 11 only; nothing happens on Windows 10.",
         category="Bloatware", min_mode="gaming", evidence="reasoned", reversible="reinstall",
         ops=_appx(["MicrosoftWindows.Client.WebExperience*", "*WebExperienceHost*", "Microsoft.WidgetsPlatformRuntime*"])),
    dict(id="appx_crossdevice", name="Remove Cross Device (Phone Link helper)",
         desc="Removes the Cross Device service host that starts with Windows 11 and supports Phone Link features.",
         category="Bloatware", min_mode="gaming", evidence="reasoned", reversible="reinstall",
         ops=_appx(["MicrosoftWindows.CrossDevice"])),
    dict(id="appx_mail_calendar", name="Remove Mail and Calendar (old app)",
         desc="Removes the classic Mail and Calendar app and its contact sync.",
         category="Bloatware", min_mode="gaming", evidence="preference", reversible="reinstall",
         ops=_appx(["microsoft.windowscommunicationsapps*"])),
    dict(id="svc_diag_more", name="More diagnostic and telemetry services",
         desc="Diagnostics service, WAP push, troubleshooting, app inventory, health experience, messaging, data usage. Settings > Data usage stops counting.",
         category="Services", min_mode="gaming", evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["diagsvc", "dmwappushservice", "TroubleshootingSvc", "InventorySvc", "whesvc",
                   "MessagingService", "DusmSvc"])),
    dict(id="svc_contacts_store", name="Contacts and calendar store services",
         desc="User data, unistore and contact index services used by Mail, Calendar, People and Phone Link.",
         category="Services", min_mode="gaming", evidence="reasoned", reversible="restart", restart=True,
         ops=_svc(["UserDataSvc", "UnistoreSvc", "PimIndexMaintenanceSvc"])),
    dict(id="tasks_background_more", name="More telemetry, feedback and background scheduled tasks",
         desc="Program data updater, startup app task, CEIP kernel task, feedback (Siuf), maps, family safety, language downloads, speech models, UPnP host config and similar. Tasks that do not exist on your build are skipped.",
         category="Services", min_mode="gaming", evidence="claimed", reversible="reversible",
         ops=_task(GAMING_TASKS)),
    # ------------------------------------------------------------------ extreme tier: some features stop working
    dict(id="svc_extra_more", name="More services (Extreme)",
         desc="Diagnostic policy, AutoPlay detection, AppLocker ID, Internet Connection Sharing, Remote Desktop host, auto time zone, game broadcast, data sharing, auto time, AllJoyn, App-V, graphics perf counters, port sharing, MSDTC, media sharing, font cache. Incoming Remote Desktop and AutoPlay stop working.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["DPS", "ShellHWDetection", "AppIDSvc", "SharedAccess", "SessionEnv", "TermService", "UmRdpService",
                   "tzautoupdate", "BcastDVRUserService", "DsSvc", "DsmSvc", "autotimesvc", "AJRouter", "AppVClient",
                   "GraphicsPerfSvc", "NetTcpPortSharing", "MSDTC", "WMPNetworkSvc", "FontCache",
                   "FontCache3.0.0.0", "MixedRealityOpenXRSvc"])),
    dict(id="svc_printing", name="Disable printing services (Extreme)",
         desc="Print spooler and its helpers. You cannot print or save to PDF through the print dialog until you switch this off.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["Spooler", "PrintNotify", "PrintScanBrokerService", "PrintDeviceConfigurationService",
                   "printworkflowusersvc"])),
    dict(id="svc_file_server", name="Disable the file-sharing server (Extreme)",
         desc="Other PCs can no longer open your shared folders. You can still reach shares on other PCs.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["LanmanServer"])),
    dict(id="svc_clipboard_history", name="Disable clipboard history service (Extreme)",
         desc="Win+V clipboard history and cloud clipboard stop working. Normal copy and paste is unaffected.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["cbdhsvc"])),
    dict(id="svc_sensors", name="Disable sensor services on desktops (Extreme)",
         desc="Sensor monitoring, sensor data and sensor service (auto-rotate, auto-brightness). Skipped on laptops.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="restart", restart=True,
         condition="desktop_only", ops=_svc(["SensorService", "SensrSvc", "SensorDataService"])),
    dict(id="tasks_background_extreme", name="Maintenance, BitLocker, TPM, disk-scan and Defender tasks (Extreme)",
         desc="BitLocker tasks, proactive disk checks, data integrity scans, TPM maintenance, WinRE verification, SysMain tasks and Defender tasks. Tasks that do not exist are skipped.",
         category="Services", min_mode="extreme", evidence="claimed", reversible="reversible",
         ops=_task(EXTREME_TASKS)),
    dict(id="appx_ai_components", name="Remove removable Windows AI host packages (Extreme; experimental)",
         desc="Removes the Copilot host, Core AI and the AI Experience (AIX) packages that run background host processes on 24H2 and newer. Some are protected on certain builds; those are skipped with a warning.",
         category="Experimental", min_mode="extreme", evidence="reasoned", reversible="reinstall", min_build=26100,
         ops=_appx(["Microsoft.Windows.Ai.Copilot*", "Windows.Client.CoreAI*", "MicrosoftWindows.Client.CoreAI*", "MicrosoftWindows.Client.AIX*"])),
    dict(id="appx_inbox_misc", name="Remove Quick Assist, Family, Windows Backup and Edge DevTools (Extreme)",
         desc="Small inbox apps that do not run in the background; removing them mainly frees disk space.",
         category="Bloatware", min_mode="extreme", evidence="preference", reversible="reinstall",
         ops=_appx(["MicrosoftCorporationII.QuickAssist*", "MicrosoftCorporationII.MicrosoftFamily*",
                    "*WindowsBackup*", "Microsoft.MicrosoftEdgeDevToolsClient*"])),
    dict(id="maintenance_off", name="Turn off automatic maintenance and fault-tolerant heap (Extreme)",
         desc="Windows will not run its nightly maintenance window, scheduled diagnostics, or the fault-tolerant heap. Updates and TRIM on SSDs still work.",
         category="Performance", min_mode="extreme", evidence="claimed", reversible="reversible",
         ops=[_reg(r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\Maintenance", "MaintenanceDisabled", 1),
              _reg(r"HKLM\SOFTWARE\Policies\Microsoft\Windows\ScheduledDiagnostics", "EnabledExecution", 0),
              _reg(r"HKLM\SOFTWARE\Microsoft\FTH", "Enabled", 0)]),

    # 0.6.1: taskbar weather is NOT the Microsoft.BingWeather AppX package.
    # Win10: News and interests uses Feeds policy; user taskbar preference supports Home.
    # Win11: Widgets is a different feature and should not be confused with Win10 Feeds.
    dict(id="taskbar_weather_win10_off", name="Hide Windows 10 News and interests weather on taskbar",
         desc="Disable Windows 10 News and interests using the machine Feeds policy and current-user taskbar setting. Does not rely on removing the Bing Weather app. Changes apply after Explorer refresh/sign-out; reversible.",
         category="Appearance", min_mode="optimized", evidence="documented", reversible="reversible",
         min_build=19044, max_build=19045,
         source="Microsoft Learn: Policy CSP Feeds/FeedsEnabled; Microsoft Support News and interests",
         ops=[_reg(r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Feeds", "EnableFeeds", 0),
              _reg(r"HKCU\Software\Microsoft\Windows\CurrentVersion\Feeds", "ShellFeedsTaskbarViewMode", 2)]),
    dict(id="taskbar_widgets_win11_off", name="Hide Windows 11 Widgets weather on taskbar",
         desc="Disable Windows 11 Widgets via policy and hide its taskbar icon for the current user. This is separate from removing the Web Experience Pack in Gaming/Extreme; reversible.",
         category="Appearance", min_mode="optimized", evidence="documented", reversible="reversible",
         min_build=22631,
         source="Microsoft Learn: Taskbar policy settings, Allow widgets; Microsoft Support Widgets",
         ops=[_reg(r"HKLM\SOFTWARE\Policies\Microsoft\Dsh", "AllowNewsAndInterests", 0),
              _reg(r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "TaskbarDa", 0)]),

    # v0.6: documented, reversible policy controls. This disables web results, NOT SearchHost itself.
    dict(id="search_web_results_off", name="Disable web results in Windows Search (keep local search)",
         desc="Microsoft Windows Search policies to stop web queries, results and suggestions. Local Start/Explorer search remains. Policy availability varies by Windows edition/build; does not remove SearchWebView binaries.",
         category="Search", min_mode="optimized", evidence="documented", reversible="reversible",
         source="Microsoft Learn: Search policy CSP and Windows privacy GPO reference",
         ops=[_reg(r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Search", "DisableWebSearch", 1),
              _reg(r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Search", "ConnectedSearchUseWeb", 0),
              _reg(r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Search", "EnableDynamicContentInWSB", 0)]),
    dict(id="search_explorer_suggestions_off", name="Disable Explorer search history suggestions",
         desc="Documented policy prevents File Explorer from displaying/storing recent search entries. Does not disable local search indexing.",
         category="Search", min_mode="optimized", evidence="documented", reversible="reversible",
         source="Microsoft Learn: ADMX_WindowsExplorer DisableSearchBoxSuggestions",
         ops=[_reg(r"HKCU\Software\Policies\Microsoft\Windows\Explorer", "DisableSearchBoxSuggestions", 1)]),
    dict(id="appx_edge_gameassist", name="Remove Edge Game Assist app (optional selection)",
         desc="Removes the Edge Game Assist widget if present, but retains WebView2, Xbox controllers and Gaming Services. Supports reinstall via Edge. Checked in the wizard, togglable from the menu; no proven idle FPS gain.",
         category="Gaming", min_mode=None, evidence="preference", reversible="reinstall", min_build=26100,
         source="ReviOS features list; Microsoft Edge Game Assist FAQ",
         ops=_appx(["Microsoft.Edge.GameAssist*"])),
    dict(id="appx_crossdevice_resume", name="Remove CrossDeviceResume AppX when present (Extreme; experimental)",
         desc="Only matches an AppX package explicitly named CrossDeviceResume, if any. Does not remove the CDP services or alter protected shell binaries. Phone pairing and continuity may stop. Extreme automatic, optional in lower modes; untested.",
         category="Experimental", min_mode="extreme", evidence="reasoned", reversible="reinstall", min_build=26100,
         source="ReviOS 26.10 release notes (feature existence only; package identity unverified)",
         ops=_appx(["MicrosoftWindows.CrossDeviceResume*"])),
    dict(id="svc_fabric_ai_optional", name="Disable Windows AI Fabric service (Extreme; experimental)",
         desc="Disable WSAIFabricSvc only when present. May affect Windows AI/agent experiences; not assumed to save RAM. Automatic in Extreme, optional in lower modes; requires reboot; revert restores previous start type.",
         category="Experimental", min_mode="extreme", evidence="reasoned", reversible="restart", restart=True, min_build=26100,
         source="ReviOS 26.10 release notes and quietOS service inventory",
         ops=_svc(["WSAIFabricSvc"])),
    dict(id="appx_fabric_ai", name="Remove removable Windows FabricAI AppX (Extreme; experimental)",
         desc="Removes a separately packaged Windows FabricAI app if present and removable. Protected OS components are never forced. Does not edit WinSxS, COM registrations or protected binaries. May affect AI experiences.",
         category="Experimental", min_mode="extreme", evidence="reasoned", reversible="reinstall", min_build=26100,
         source="ReviOS 26.10 release notes; package identity remains unverified on real Windows",
         ops=_appx(["MicrosoftWindows.Client.FabricAI*"])),
    dict(id="copilot_desktop_msi", name="Remove verified Copilot desktop MSI; report non-MSI (Extreme)",
         desc="For a separately installed Win32 Copilot only: uninstall an exact-name, Microsoft-published MSI by verified product GUID. Does not execute arbitrary uninstall strings; non-MSI installs are reported for manual uninstall without halting AME. Reinstall required for rollback.",
         category="Experimental", min_mode="extreme", evidence="reasoned", reversible="reinstall",
         source="quietOS 0.5.1 Copilot uninstall-entry audit; original guardrail implementation",
         ops=[{"t": "copilot_desktop"}]),

    # ------------------------------------------------------------------ optional only: you switch these on yourself
    dict(id="svc_bluetooth", name="Disable Bluetooth services (optional)",
         desc="Bluetooth support, audio gateway, AVCTP and the Bluetooth user service. Wireless headphones, mice and controllers stop working.",
         category="Services", min_mode=None, evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["bthserv", "BluetoothUserService", "BTAGService", "BthAvctpSvc"])),
    dict(id="svc_vpn_proxy", name="Disable VPN, IP helper and proxy auto-detect services (optional)",
         desc="Built-in VPN (SSTP, IKE, RAS), IPsec policy, IP Helper (IPv6 transition) and WinHTTP proxy auto-discovery. Breaks built-in VPNs and automatic proxy detection.",
         category="Services", min_mode=None, evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["RasMan", "SstpSvc", "IKEEXT", "PolicyAgent", "iphlpsvc", "WinHttpAutoProxySvc"])),
    dict(id="svc_smb_client", name="Disable the SMB client (optional)",
         desc="Network drives and shared folders on other PCs stop working. Some installers also use this.",
         category="Services", min_mode=None, evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["LanmanWorkstation", "lmhosts"])),
    dict(id="svc_time_sync", name="Disable time synchronisation (optional)",
         desc="The clock can drift, which can break secure connections and some anti-cheat checks. Leave this on unless you manage time yourself.",
         category="Services", min_mode=None, evidence="claimed", reversible="restart", restart=True,
         ops=_svc(["W32Time"])),
    dict(id="reserved_storage_off", name="Turn off reserved storage (optional)",
         desc="Windows keeps several GB free for updates. With updates paused you can reclaim it. Takes effect after a restart.",
         category="Components", min_mode=None, evidence="documented", reversible="reversible", restart=True,
         ops=[{"t": "ps",
               "apply": "DISM.exe /Online /Set-ReservedStorageState /State:Disabled",
               "revert": "DISM.exe /Online /Set-ReservedStorageState /State:Enabled",
               "ok_codes": [0], "native": True, "timeout": 300}]),
]

for _t in MORE:
    _t.setdefault("source", SRC)
