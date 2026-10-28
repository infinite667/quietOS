# quietOS - hardware info, conditions, measurements, browser install, install (shortcuts and tasks).

function ConvertTo-CpuInfo([string]$Name) {
    $info = @{ name = $Name; vendor = 'unknown'; gen = $null; mitigation_benefit = $null }
    if ($Name -like '*Intel*') {
        $info['vendor'] = 'Intel'
        if ($Name -match 'Core\(TM\) Ultra|Core Ultra') { $info['gen'] = 15 }
        elseif ($Name -match 'i[3579]-(\d{4,5})') {
            $d = $Matches[1]
            if ($d.Length -eq 5) { $info['gen'] = [int]$d.Substring(0, 2) } else { $info['gen'] = [int]$d.Substring(0, 1) }
        }
        if ($null -ne $info['gen']) { $info['mitigation_benefit'] = ([int]$info['gen'] -le 10) }
    }
    elseif ($Name -like '*AMD*') {
        $info['vendor'] = 'AMD'
        if ($Name -match 'Ryzen\s+\d\s+(\d)(\d{3})') {
            $s = [int]$Matches[1]
            $info['gen'] = $s
            $info['mitigation_benefit'] = ($s -le 3)
        }
    }
    return $info
}

function Get-DiskKind($d) {
    $bus = [string]$d.BusType
    $media = [string]$d.MediaType
    if ($bus -match 'NVMe') { return 'NVMe' }
    if ($media -match 'SSD') { return 'SSD' }
    if ($media -match 'HDD') { return 'HDD' }
    return 'unknown'
}

function Get-Hardware {
    if ($script:Hw) { return $script:Hw }
    $hw = @{ build = (Get-Build); cpu = (ConvertTo-CpuInfo ''); gpus = @(); mem_gb = $null; laptop = $false; disks = @(); plan = ''; edition = ''; os = ''; model = '' }
    try {
        $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
        $hw['cpu'] = ConvertTo-CpuInfo ([string]$cpu.Name)
        $hw['gpus'] = @(Get-CimInstance Win32_VideoController | ForEach-Object { @{ name = [string]$_.Name; vendor = [string]$_.AdapterCompatibility } })
        $mem = (Get-CimInstance Win32_PhysicalMemory | Measure-Object Capacity -Sum).Sum
        if ($mem) { $hw['mem_gb'] = [math]::Round($mem / 1GB, 1) }
        $cs = Get-CimInstance Win32_ComputerSystem
        $hw['laptop'] = (@(2, 8) -contains [int]$cs.PCSystemType)
        $hw['model'] = (([string]$cs.Manufacturer + ' ' + [string]$cs.Model).Trim())
        $hw['os'] = [string](Get-CimInstance Win32_OperatingSystem).Caption
        $hw['disks'] = @(Get-PhysicalDisk -ErrorAction SilentlyContinue | ForEach-Object { @{ name = [string]$_.FriendlyName; kind = (Get-DiskKind $_); gb = [math]::Round($_.Size / 1e9) } })
        $ed = Get-RegValue 'HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion' 'EditionID'
        if ($ed) { $hw['edition'] = [string]$ed.Data }
        $pl = Invoke-Native 'powercfg.exe' @('/getactivescheme')
        if ($pl.Out -match '\(([^)]+)\)\s*$') { $hw['plan'] = $Matches[1] }
    }
    catch { }
    $script:Hw = $hw
    return $hw
}

function Test-HasNvidia($hw) {
    foreach ($g in @($hw['gpus'])) { if (($g['name'] + $g['vendor']) -match 'NVIDIA') { return $true } }
    return $false
}

# -> @{ Ok = $true/$false; Reason = '...' }
function Test-Condition([string]$Name, $hw) {
    switch ($Name) {
        'desktop_only' { return @{ Ok = (-not $hw['laptop']); Reason = 'this is a laptop (hibernation is useful on battery)' } }
        'nvidia_gpu' {
            if (-not (Test-HasNvidia $hw)) { return @{ Ok = $false; Reason = 'no NVIDIA GPU detected' } }
            if ($hw['laptop']) {
                foreach ($g in @($hw['gpus'])) { if (($g['name'] + $g['vendor']) -notmatch 'NVIDIA') { return @{ Ok = $false; Reason = 'hybrid-graphics laptop (the profile has desktop-oriented global settings)' } } }
            }
            return @{ Ok = $true; Reason = '' }
        }
        'ssd_only' {
            $kinds = @($hw['disks'] | ForEach-Object { $_['kind'] })
            if ($kinds.Count -eq 0) { return @{ Ok = $false; Reason = 'drive types could not be detected, so SysMain was left on' } }
            if (($kinds -contains 'HDD') -or ($kinds -contains 'unknown')) { return @{ Ok = $false; Reason = 'a hard drive (or an unidentified drive) is present' } }
            return @{ Ok = $true; Reason = '' }
        }
        'cpu_mitigations' {
            $c = $hw['cpu']
            if ($c['mitigation_benefit'] -eq $true) { return @{ Ok = $true; Reason = '' } }
            if ($null -eq $c['mitigation_benefit']) { return @{ Ok = $false; Reason = 'CPU generation could not be identified, so mitigations were left on' } }
            return @{ Ok = $false; Reason = ([string]$c['name'] + ' is recent enough that mitigations cost little') }
        }
        default { return @{ Ok = $true; Reason = '' } }
    }
}

# ------------------------------------------------------------------ measurements (local only)
function Get-Metrics([string]$Label, [string]$Conditions) {
    $os = Get-CimInstance Win32_OperatingSystem
    $total = [int][math]::Round($os.TotalVisibleMemorySize / 1024)
    $free = [int][math]::Round($os.FreePhysicalMemory / 1024)
    return @{
        ts = (Get-UnixTime); label = $Label; conditions = $Conditions; build = (Get-Build)
        processes = @(Get-Process).Count
        services_running = @(Get-Service | Where-Object { $_.Status -eq 'Running' }).Count
        ram_total_mb = $total; ram_free_mb = $free; ram_used_mb = ($total - $free)
    }
}
function Get-MetricsCompare($Before, $After) {
    $rows = @()
    if ((-not $Before) -or (-not $After)) { return $rows }
    foreach ($pair in @(@('processes', 'Processes'), @('services_running', 'Running services'), @('ram_used_mb', 'RAM used (MB)'), @('ram_free_mb', 'RAM free (MB)'))) {
        $b = $Before[$pair[0]]; $a = $After[$pair[0]]
        if (($null -eq $b) -or ($null -eq $a)) { continue }
        $pct = if ($b) { [math]::Round((($a - $b) / $b) * 100, 1) } else { 0 }
        $rows += , @($pair[1], $b, $a, ($a - $b), $pct)
    }
    return $rows
}
function Save-Baseline { $script:State['baseline'] = Get-Metrics 'before' 'taken while the installer is still running (reads slightly high)'; Save-State }
function Save-After { $script:State['after'] = Get-Metrics 'after' 'taken after restart and idle'; Save-State }

# ------------------------------------------------------------------ browser (user's choice in the wizard)
$script:Browsers = @{
    brave   = @{ url = 'https://laptop-updates.brave.com/latest/winx64'; args = '/silent /install'; publisher = 'Brave Software' }
    chrome  = @{ url = 'https://dl.google.com/chrome/install/ChromeStandaloneSetup64.exe'; args = '/silent /install'; publisher = 'Google LLC' }
    firefox = @{ url = 'https://download.mozilla.org/?product=firefox-latest&os=win64&lang=en-US'; args = '/S'; publisher = 'Mozilla Corporation' }
}
function Install-Browser([string]$Name) {
    if (-not $script:Browsers.ContainsKey($Name)) { return @{ Ok = $false; Msg = ('unknown browser ' + $Name) } }
    $b = $script:Browsers[$Name]
    $exe = Join-Path $script:Tmp ($Name + '-' + [guid]::NewGuid().ToString('N').Substring(0, 6) + '-setup.exe')
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Write-Log ('  downloading ' + $Name + ' from the vendor...') 'dim'
        Invoke-WebRequest -Uri $b['url'] -OutFile $exe -UseBasicParsing
        $sig = Get-AuthenticodeSignature -FilePath $exe
        if ($sig.Status -ne 'Valid') { throw ('signature is ' + $sig.Status) }
        if ($sig.SignerCertificate.Subject -notlike ('*' + $b['publisher'] + '*')) { throw ('unexpected publisher: ' + $sig.SignerCertificate.Subject) }
        $p = Start-Process -FilePath $exe -ArgumentList $b['args'] -Wait -PassThru
        if ($p.ExitCode -ne 0) { throw ('installer exit code ' + $p.ExitCode) }
        return @{ Ok = $true; Msg = ($Name + ' installed') }
    }
    catch { return @{ Ok = $false; Msg = ($Name + ' installer failed: ' + $_.Exception.Message) } }
    finally { Remove-Item $exe -Force -ErrorAction SilentlyContinue }
}

# ------------------------------------------------------------------ install: desktop and Start menu shortcut, scheduled tasks
function New-QuietShortcut([string]$Path) {
    $sh = New-Object -ComObject WScript.Shell
    $lnk = $sh.CreateShortcut($Path)
    $lnk.TargetPath = Join-Path $script:Root 'quietOS-Menu.cmd'
    $lnk.WorkingDirectory = $script:Root
    $lnk.IconLocation = (Join-Path $script:Res 'theme\quietOS.ico') + ',0'
    $lnk.Description = 'quietOS menu'
    $lnk.WindowStyle = 1
    $lnk.Save()
    # "Run as administrator" flag
    $bytes = [IO.File]::ReadAllBytes($Path)
    $bytes[0x15] = $bytes[0x15] -bor 0x20
    [IO.File]::WriteAllBytes($Path, $bytes)
}
function Register-QuietTask([string]$Name, [string]$CliArgs, [string]$Delay) {
    Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
    $argText = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + (Join-Path $script:Root 'quietos.ps1') + '" -Cli ' + $CliArgs
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argText
    $trigger = New-ScheduledTaskTrigger -AtLogOn
    if ($Delay) { $trigger.Delay = $Delay }
    $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
}
function Invoke-Install {
    $desk = [Environment]::GetFolderPath('CommonDesktopDirectory')
    $start = [Environment]::GetFolderPath('CommonPrograms')
    New-QuietShortcut (Join-Path $desk 'quietOS Menu.lnk')
    New-QuietShortcut (Join-Path $start 'quietOS Menu.lnk')
    Register-QuietTask 'quietOS maintenance' 'maintain' $null
    Register-QuietTask 'quietOS first measurement' 'after-first-run' 'PT4M'
    Write-Log 'installed: desktop and Start menu shortcut "quietOS Menu", and two scheduled tasks (maintenance at logon, one-time first measurement)' 'ok'
}
function Invoke-Uninstall {
    Unregister-ScheduledTask -TaskName 'quietOS maintenance' -Confirm:$false -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName 'quietOS first measurement' -Confirm:$false -ErrorAction SilentlyContinue
    foreach ($d in @([Environment]::GetFolderPath('CommonDesktopDirectory'), [Environment]::GetFolderPath('CommonPrograms'))) {
        Remove-Item -Path (Join-Path $d 'quietOS Menu.lnk') -Force -ErrorAction SilentlyContinue
    }
    Write-Log 'removed the shortcuts and the scheduled tasks. Settings changed by quietOS stay as they are; run revert-all first to undo them.' 'ok'
}

# ------------------------------------------------------------------ process report (what is still running, and what keeps each svchost alive)
function Get-ProcessReport {
    $lines = New-Object System.Collections.ArrayList
    $procs = @(Get-Process)
    $os = Get-CimInstance Win32_OperatingSystem
    $used = [int][math]::Round(($os.TotalVisibleMemorySize - $os.FreePhysicalMemory) / 1024)
    $running = @(Get-CimInstance Win32_Service | Where-Object { $_.State -eq 'Running' })
    [void]$lines.Add('quietOS process report   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm') + '   Windows build ' + (Get-Build))
    $handles = [int64](($procs | Measure-Object -Property HandleCount -Sum).Sum)
    $private = [math]::Round((($procs | Measure-Object -Property PrivateMemorySize64 -Sum).Sum) / 1MB)
    [void]$lines.Add('Processes: ' + $procs.Count + '    running services: ' + $running.Count + '    RAM in use: ' + $used + ' MB')
    [void]$lines.Add('Process handles (sum): ' + $handles + '    process private bytes (sum): ' + $private + ' MB')
    [void]$lines.Add('Private bytes are not total committed memory; shared working sets must not be summed as unique RAM.')
    [void]$lines.Add('')
    [void]$lines.Add('BY NAME   (name, how many, working set in MB), biggest first')
    $groups = @($procs | Group-Object Name | ForEach-Object {
            $mb = [math]::Round((($_.Group | Measure-Object WorkingSet64 -Sum).Sum) / 1MB, 1)
            New-Object psobject -Property @{ Name = [string]$_.Name; Count = [int]$_.Count; MB = [double]$mb }
        } | Sort-Object MB -Descending)
    foreach ($g in $groups) { [void]$lines.Add('  ' + $g.Name.PadRight(34) + ([string]$g.Count).PadLeft(4) + ([string]$g.MB).PadLeft(10)) }
    [void]$lines.Add('')
    [void]$lines.Add('TOP PROCESSES BY HANDLES   (PID, handles, private MB, name)')
    foreach ($proc in @($procs | Sort-Object HandleCount -Descending | Select-Object -First 30)) {
        [void]$lines.Add('  ' + ([string]$proc.Id).PadRight(8) + ([string]$proc.HandleCount).PadLeft(7) +
            ([string][math]::Round($proc.PrivateMemorySize64 / 1MB)).PadLeft(10) + '  ' + $proc.ProcessName)
    }
    [void]$lines.Add('')
    [void]$lines.Add('EACH svchost.exe AND THE SERVICES THAT KEEP IT ALIVE   (an svchost only goes away when all of them stop)')
    $byPid = @{}
    foreach ($s in $running) {
        $k = [string]$s.ProcessId
        if (-not $byPid.ContainsKey($k)) { $byPid[$k] = New-Object System.Collections.ArrayList }
        [void]$byPid[$k].Add([string]$s.Name)
    }
    $sv = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'svchost.exe' } | Sort-Object ProcessId)
    foreach ($p in $sv) {
        $k = [string]$p.ProcessId
        $mb = [math]::Round($p.WorkingSetSize / 1MB, 1)
        $names = '(none listed)'
        if ($byPid.ContainsKey($k)) { $names = ($byPid[$k] -join ', ') }
        [void]$lines.Add('  PID ' + $k.PadRight(7) + ([string]$mb).PadLeft(7) + ' MB   ' + $names)
    }
    [void]$lines.Add('')
    [void]$lines.Add('RUNNING SERVICES THAT HAVE THEIR OWN PROCESS (not svchost)')
    $svPids = @{}
    foreach ($p in $sv) { $svPids[[string]$p.ProcessId] = $true }
    foreach ($s in @($running | Where-Object { -not $svPids.ContainsKey([string]$_.ProcessId) } | Sort-Object Name)) {
        [void]$lines.Add('  ' + ([string]$s.Name).PadRight(34) + [string]$s.PathName)
    }
    [void]$lines.Add('')
    try { foreach ($l in @(Get-ExpectedGoneReport)) { [void]$lines.Add($l) } } catch { [void]$lines.Add('expected-gone check failed: ' + $_.Exception.Message) }
    [void]$lines.Add('')
    [void]$lines.Add('ANTI-CHEAT REQUIREMENTS   (Vanguard Pre-Check and FACEIT; BIOS items cannot be changed from Windows)')
    try { foreach ($l in @(Get-AntiCheatLines (Get-AntiCheatStatus))) { [void]$lines.Add($l) } } catch { [void]$lines.Add('anti-cheat check failed: ' + $_.Exception.Message) }
    return @($lines)
}

function Save-ProcessReport {
    $lines = @(Get-ProcessReport)
    $path = Join-Path $script:LogDir ('process-report-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.txt')
    Set-Content -Path $path -Value $lines -Encoding UTF8
    return @{ Path = $path; Lines = $lines }
}

# ------------------------------------------------------------------ app audit (never changes Windows)
function Save-AppxAudit {
    $lines = New-Object System.Collections.ArrayList
    [void]$lines.Add('quietOS AppX audit   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm') + '   build ' + (Get-Build))
    [void]$lines.Add('Each selected tweak checks both registered and provisioned packages. Protected apps are never forced.')
    [void]$lines.Add('App removals require reinstall; switching a tweak off is NOT a full undo.')
    $active = Get-EffectiveIds ([string]$script:State['mode']) $script:State['selection']['include'] $script:State['selection']['exclude']
    foreach ($tw in $script:Tweaks) {
        $id = [string]$tw['id']
        if (-not $active.Contains($id)) { continue }
        foreach ($op in @($tw['ops'])) {
            if ($op['t'] -ne 'appx') { continue }
            [void]$lines.Add('')
            [void]$lines.Add($id + ': ' + $tw['name'])
            if ($id -eq 'appx_copilot') {
                foreach ($entry in @(Get-CopilotDesktopEntries)) {
                    [void]$lines.Add('  DESKTOP COPILOT DETECTED (not an AppX; uninstall separately): ' + $entry)
                }
            }
            try {
                $s = Get-QAppxState $op
                $status = if (@($s.Installed).Count + @($s.Provisioned).Count -gt 0) { 'INCOMPLETE' }
                    elseif (@($s.Protected).Count -gt 0) { 'PROTECTED ONLY' }
                    else { 'REMOVED / NOT PRESENT' }
                [void]$lines.Add('  status: ' + $status)
                foreach ($p in @($s.Installed)) { [void]$lines.Add('  registered: ' + $p.PackageFullName) }
                foreach ($p in @($s.Provisioned)) { [void]$lines.Add('  provisioned: ' + $p.PackageName) }
                foreach ($p in @($s.Protected)) { [void]$lines.Add('  protected: ' + $p.PackageFullName) }
            }
            catch { [void]$lines.Add('  UNKNOWN - query error: ' + $_.Exception.Message) }
        }
    }
    $path = Join-Path $script:LogDir ('appx-audit-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.txt')
    Set-Content -Path $path -Value @($lines) -Encoding UTF8
    return @{ Path = $path; Lines = @($lines) }
}

function Get-QCopilotDesktopRecords {
    $entries = @()
    foreach ($key in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
                      'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
                      'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*')) {
        foreach ($item in @(Get-ItemProperty -Path $key -ErrorAction SilentlyContinue)) {
            # Exact name and Microsoft publisher only. A broad prefix would match unrelated software.
            if (([string]$item.DisplayName -in @('Copilot', 'Microsoft Copilot')) -and
                ([string]$item.Publisher -match '^Microsoft( Corporation)?$')) {
                $entries += , @{ Name = [string]$item.DisplayName; Version = [string]$item.DisplayVersion;
                    Publisher = [string]$item.Publisher; Uninstall = [string]$item.UninstallString;
                    QuietUninstall = [string]$item.QuietUninstallString;
                    WindowsInstaller = [bool]([string]$item.WindowsInstaller -eq '1');
                    KeyName = [string]$item.PSChildName; Key = [string]$item.PSPath }
            }
        }
    }
    return @($entries)
}
function Get-CopilotDesktopEntries {
    return @(Get-QCopilotDesktopRecords | ForEach-Object { $_['Name'] + '  ' + $_['Version'] + '  ' + $_['Publisher'] })
}

# Read-only inventory of new Windows components. No guessing feature IDs or removing protected shell files.
function Save-ModernAudit {
    $lines = New-Object System.Collections.ArrayList
    [void]$lines.Add('quietOS modern component audit  ' + (Get-Date -Format 'yyyy-MM-dd HH:mm') + '  build ' + (Get-Build))
    [void]$lines.Add('Read only. Package identities and component availability vary between Windows builds.')
    foreach ($name in @('Microsoft.Edge.GameAssist*', 'MicrosoftWindows.CrossDevice*',
                         'MicrosoftWindows.CrossDeviceResume*', 'Microsoft.WidgetsPlatformRuntime*',
                         'Windows.Client.CoreAI*', 'MicrosoftWindows.Client.CoreAI*', 'MicrosoftWindows.Client.AIX*',
                         'Microsoft.Copilot*', 'Microsoft.Windows.Ai.Copilot*',
                         'MicrosoftWindows.Client.FabricAI*', 'MicrosoftWindows.Client.StartExperiences*')) {
        try {
            $s = Get-QAppxState @{ names = @($name) }
            [void]$lines.Add($name + '  registered=' + @($s.Installed).Count +
                '  provisioned=' + @($s.Provisioned).Count + '  protected=' + @($s.Protected).Count)
            foreach ($pkg in @($s.Installed)) { [void]$lines.Add('  installed: ' + $pkg.PackageFullName) }
            foreach ($pkg in @($s.Protected)) { [void]$lines.Add('  protected: ' + $pkg.PackageFullName) }
        }
        catch { [void]$lines.Add($name + '  UNKNOWN: ' + $_.Exception.Message) }
    }
    [void]$lines.Add('')
    [void]$lines.Add('Desktop Copilot Win32 installations:')
    foreach ($e in @(Get-CopilotDesktopEntries)) { [void]$lines.Add('  ' + $e) }
    [void]$lines.Add('  Empty means no matching exact-name, Microsoft-published uninstall entry.')
    foreach ($svc in @('WSAIFabricSvc', 'CDPSvc')) {
        $v = Get-RegValue ('HKLM\SYSTEM\CurrentControlSet\Services\' + $svc) 'Start'
        [void]$lines.Add($svc + ' start type: ' + $(if ($null -eq $v) { 'not present' } else { [string]$v.Data }))
    }
    $path = Join-Path $script:LogDir ('modern-audit-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.txt')
    Set-Content -Path $path -Value @($lines) -Encoding UTF8
    return @{ Path = $path; Lines = @($lines) }
}

# ------------------------------------------------------------------ anti-cheat requirements (read only)
# Riot Vanguard Pre-Check: Windows 11 25H2+, UEFI + Secure Boot, TPM 2.0, IOMMU, VBS, HVCI.
# FACEIT: Windows 11 (since 14 Oct 2026), Secure Boot, TPM 2.0, IOMMU + VBS.
function Get-AntiCheatStatus {
    $rows = New-Object System.Collections.ArrayList
    $build = Get-Build
    [void]$rows.Add(@{ Name = 'Windows 11 25H2 or newer'; Ok = ($build -ge 26200); Detail = ('build ' + $build); Fix = 'Windows 10 cannot meet this. FACEIT needs Windows 11 since 14 October 2026; Vanguard Pre-Check needs 25H2 (build 26200) or newer.' })
    $uefi = $true; $sb = $false
    try { $sb = [bool](Confirm-SecureBootUEFI) } catch { $uefi = $false }
    [void]$rows.Add(@{ Name = 'UEFI boot mode'; Ok = $uefi; Detail = $(if ($uefi) { 'UEFI' } else { 'legacy BIOS, or not detectable' }); Fix = 'Needs UEFI firmware and a GPT disk (the Windows tool MBR2GPT can convert the disk).' })
    [void]$rows.Add(@{ Name = 'Secure Boot'; Ok = $sb; Detail = $(if ($sb) { 'on' } else { 'off' }); Fix = 'BIOS/UEFI setting: Security > Secure Boot > Enabled (install the default keys).' })
    $tpm = $null
    try { $tpm = Get-CimInstance -Namespace 'root\cimv2\Security\MicrosoftTpm' -ClassName Win32_Tpm -ErrorAction Stop | Select-Object -First 1 } catch { }
    $tpmOk = [bool]($tpm -and ([string]$tpm.SpecVersion -like '2.0*'))
    [void]$rows.Add(@{ Name = 'TPM 2.0'; Ok = $tpmOk; Detail = $(if ($tpm) { 'spec ' + [string]$tpm.SpecVersion } else { 'not found' }); Fix = 'BIOS/UEFI setting: enable fTPM (AMD) or PTT (Intel).' })
    $dg = $null
    try { $dg = Get-CimInstance -Namespace 'root\Microsoft\Windows\DeviceGuard' -ClassName Win32_DeviceGuard -ErrorAction Stop } catch { }
    $vbs = [bool]($dg -and ([int]$dg.VirtualizationBasedSecurityStatus -eq 2))
    $hvci = [bool]($dg -and (@($dg.SecurityServicesRunning) -contains 2))
    $dma = [bool]($dg -and (@($dg.AvailableSecurityProperties) -contains 3))
    $virt = $false
    try {
        $virt = [bool](Get-CimInstance Win32_Processor | Select-Object -First 1).VirtualizationFirmwareEnabled
        if ([bool](Get-CimInstance Win32_ComputerSystem).HypervisorPresent) { $virt = $true }
    }
    catch { }
    if ($vbs) { $virt = $true }
    [void]$rows.Add(@{ Name = 'CPU virtualization'; Ok = $virt; Detail = $(if ($virt) { 'on' } else { 'off' }); Fix = 'BIOS/UEFI setting: SVM Mode (AMD) or Intel Virtualization Technology. VBS needs it.' })
    [void]$rows.Add(@{ Name = 'Virtualization-based security (VBS)'; Ok = $vbs; Detail = $(if ($vbs) { 'running' } else { 'not running' }); Fix = 'Switch on "Memory Integrity (HVCI) and VBS" below, then restart.' })
    [void]$rows.Add(@{ Name = 'Memory Integrity (HVCI)'; Ok = $hvci; Detail = $(if ($hvci) { 'running' } else { 'not running' }); Fix = 'Switch on "Memory Integrity (HVCI) and VBS" below, then restart. A driver that is not compatible can block it: Windows Security > Core isolation lists it.' })
    [void]$rows.Add(@{ Name = 'IOMMU / DMA protection'; Ok = $dma; Detail = $(if ($dma) { 'available to Windows' } else { 'not reported' }); Fix = 'BIOS/UEFI setting: IOMMU (AMD) or VT-d (Intel), and Kernel DMA Protection if listed.' })
    $ts = $false
    try { $ts = [bool]((Invoke-Native 'bcdedit.exe' @('/enum', '{current}')).Out -match '(?im)^\s*testsigning\s+Yes') } catch { }
    [void]$rows.Add(@{ Name = 'Test-signing mode off'; Ok = (-not $ts); Detail = $(if ($ts) { 'ON (anti-cheats refuse this)' } else { 'off' }); Fix = 'Run in an administrator prompt: bcdedit /set testsigning off, then restart.' })
    $bl = Get-RegValue 'HKLM\SYSTEM\CurrentControlSet\Control\CI\Config' 'VulnerableDriverBlocklistEnable'
    $blOk = ((-not $bl) -or ([int]$bl.Data -ne 0))
    [void]$rows.Add(@{ Name = 'Vulnerable-driver blocklist'; Ok = $blOk; Detail = $(if ($bl) { 'set to ' + $bl.Data } else { 'Windows default' }); Fix = 'Switch on "Microsoft vulnerable-driver blocklist" below.' })
    foreach ($pair in @(@('vgc', 'Riot Vanguard service (vgc)'), @('FACEIT', 'FACEIT anti-cheat service'))) {
        $sv = Get-Service -Name $pair[0] -ErrorAction SilentlyContinue
        [void]$rows.Add(@{ Name = $pair[1]; Info = $true; Ok = $true; Detail = $(if ($sv) { [string]$sv.Status } else { 'not installed' }); Fix = '' })
    }
    return @($rows)
}
function Show-AntiCheatRows($Rows) {
    foreach ($r in @($Rows)) {
        $label = ([string]$r['Name']).PadRight(38)
        if ($r['Info']) { Write-Host ('   [i]   ' + $label + [string]$r['Detail']) -ForegroundColor DarkGray; continue }
        if ($r['Ok']) { Write-Host ('   [OK]  ' + $label + [string]$r['Detail']) -ForegroundColor Green }
        else {
            Write-Host ('   [NO]  ' + $label + [string]$r['Detail']) -ForegroundColor Red
            Write-Host ('           -> ' + [string]$r['Fix']) -ForegroundColor DarkYellow
        }
    }
}
function Get-AntiCheatLines($Rows) {
    $out = @()
    foreach ($r in @($Rows)) {
        $tag = if ($r['Info']) { '[i]  ' } elseif ($r['Ok']) { '[OK] ' } else { '[NO] ' }
        $out += ('  ' + $tag + ([string]$r['Name']).PadRight(38) + [string]$r['Detail'] + $(if ((-not $r['Info']) -and (-not $r['Ok'])) { '   -> ' + [string]$r['Fix'] } else { '' }))
    }
    return @($out)
}
