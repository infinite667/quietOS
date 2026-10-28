# quietOS - operations. Each type has an *Apply that returns a small snapshot and a *Revert that puts things back.

# ------------------------------------------------------------------ registry value
function Op-RegApply($op) {
    if (-not (Test-BuildOk $op['builds'])) { return @{ skipped = 'build' } }
    $cur = Get-RegValue $op['path'] $op['name']
    $snap = @{ existed = ($null -ne $cur); type = $null; data = $null }
    if ($cur) { $snap['type'] = $cur.Kind; $snap['data'] = ConvertTo-SnapData $cur.Data }
    if ($op['delete']) { [void](Remove-RegValueSafe $op['path'] $op['name']) }
    else { Set-RegValueSafe $op['path'] $op['name'] $op['type'] $op['data'] }
    return $snap
}
function Op-RegRevert($op, $snap) {
    if ($snap['skipped']) { return }
    if ($snap['existed']) { Set-RegValueSafe $op['path'] $op['name'] $snap['type'] $snap['data'] }
    else { [void](Remove-RegValueSafe $op['path'] $op['name']) }
}

# ------------------------------------------------------------------ remove a value only if it still holds the value we wrote earlier
function Op-RegfixApply($op) {
    $cur = Get-RegValue $op['path'] $op['name']
    $want = [int64]$op['if_equals'] -band 4294967295
    if (($null -eq $cur) -or (-not ($cur.Data -is [int]))) { return @{ changed = $false } }
    if (([int64]$cur.Data -band 4294967295) -ne $want) { return @{ changed = $false } }
    $snap = @{ changed = $true; type = $cur.Kind; data = (ConvertTo-SnapData $cur.Data) }
    [void](Remove-RegValueSafe $op['path'] $op['name'])
    return $snap
}
function Op-RegfixRevert($op, $snap) {
    if ($snap['changed']) { Set-RegValueSafe $op['path'] $op['name'] $snap['type'] $snap['data'] }
}

# ------------------------------------------------------------------ registry key with an empty default value
function Op-RegkeyApply($op) {
    if (-not (Test-BuildOk $op['builds'])) { return @{ skipped = 'build' } }
    $parent = $op['path'].Substring(0, $op['path'].LastIndexOf('\'))
    $snap = @{ parent_existed = (Test-RegKey $parent); existed = (Test-RegKey $op['path']) }
    New-RegKeyDirect $op['path']
    Set-RegValueDirect $op['path'] '' 'REG_SZ' ''
    return $snap
}
function Op-RegkeyRevert($op, $snap) {
    if ($snap['skipped'] -or $snap['existed']) { return }
    [void](Remove-RegValueDirect $op['path'] '')
    [void](Remove-RegKeyDirect $op['path'])
    if (-not $snap['parent_existed']) { [void](Remove-RegKeyDirect $op['path'].Substring(0, $op['path'].LastIndexOf('\'))) }
}

# ------------------------------------------------------------------ services (Start value)
$script:SvcKey = 'HKLM\SYSTEM\CurrentControlSet\Services\'
function Op-SvcApply($op) {
    $path = $script:SvcKey + $op['name']
    $cur = Get-RegValue $path 'Start'
    if ($null -eq $cur) { return @{ missing = $true } }
    $snap = @{ start = [int]$cur.Data }
    if ([int]$cur.Data -ne [int]$op['start']) {
        Set-RegValueSafe $path 'Start' 'REG_DWORD' ([int]$op['start'])
        if ([int]$op['start'] -eq 4) { [void](Invoke-Native 'sc.exe' @('stop', [string]$op['name'])) }
    }
    return $snap
}
function Op-SvcRevert($op, $snap) {
    if ($snap['missing']) { return }
    Set-RegValueSafe ($script:SvcKey + $op['name']) 'Start' 'REG_DWORD' ([int]$snap['start'])
}

# ------------------------------------------------------------------ scheduled tasks
function Split-TaskPath([string]$p) {
    $i = $p.LastIndexOf('\')
    return @($p.Substring(0, $i + 1), $p.Substring($i + 1))
}
function Op-TaskApply($op) {
    $tp = Split-TaskPath $op['path']
    $t = Get-ScheduledTask -TaskPath $tp[0] -TaskName $tp[1] -ErrorAction SilentlyContinue
    if (-not $t) { return @{ missing = $true } }
    $was = ($t.State.ToString() -eq 'Disabled')
    try { Disable-ScheduledTask -TaskPath $tp[0] -TaskName $tp[1] -ErrorAction Stop | Out-Null }
    catch {
        $r = Invoke-TI ("Disable-ScheduledTask -TaskPath '" + $tp[0] + "' -TaskName '" + $tp[1] + "' | Out-Null")
        if ($r.Code -ne 0) { throw ('scheduled task ' + $op['path'] + ': ' + $r.Out) }
    }
    return @{ was_disabled = $was }
}
function Op-TaskRevert($op, $snap) {
    if ($snap['missing'] -or $snap['was_disabled']) { return }
    $tp = Split-TaskPath $op['path']
    try { Enable-ScheduledTask -TaskPath $tp[0] -TaskName $tp[1] -ErrorAction Stop | Out-Null }
    catch { [void](Invoke-TI ("Enable-ScheduledTask -TaskPath '" + $tp[0] + "' -TaskName '" + $tp[1] + "' | Out-Null")) }
}

# ------------------------------------------------------------------ apps
$script:Deprov = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Appx\AppxAllUserStore\Deprovisioned\'
# Windows refuses to remove an app that is running (error 0x80073D02, "resources it modifies are currently in use"),
# and several apps (Copilot, Phone Link, Widgets, Skype) start with Windows. App removal therefore runs in the
# TrustedInstaller/SYSTEM pass (like Atlas and Sapphire, whose app task declares privilege: TrustedInstaller): stop the
# app's processes first, retry, then check that it is really gone. Anything still installed is reported as a failure.
# Apps Windows marks as non-removable system apps are left alone and reported, not counted as failures.
function Stop-PackageProcesses($Pkg) {
    $loc = [string]$Pkg.InstallLocation
    if (-not $loc) { return }
    foreach ($proc in @(Get-Process -ErrorAction SilentlyContinue)) {
        try {
            if ($proc.Path -and $proc.Path.StartsWith($loc, [StringComparison]::OrdinalIgnoreCase)) {
                Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
            }
        }
        catch { }
    }
}

# Unlike Get-AppxPackage's default filter, this detects parent bundles too.
# Query errors are errors, NOT proof that the package has been removed.
function Get-QAppxInstalled([string]$Pattern, [bool]$AllUsers = $true) {
    $seen = @{}
    $args = @{ Name = $Pattern; ErrorAction = 'Stop' }
    if ($AllUsers) { $args['AllUsers'] = $true }
    foreach ($kind in @('Main', 'Bundle')) {
        $args['PackageTypeFilter'] = $kind
        foreach ($pkg in @(Get-AppxPackage @args)) {
            $full = [string]$pkg.PackageFullName
            if ($full -and (-not $seen.ContainsKey($full))) { $seen[$full] = $pkg }
        }
    }
    return @($seen.Values)
}
function Get-QAppxState($op) {
    $installed = New-Object System.Collections.ArrayList
    $protected = New-Object System.Collections.ArrayList
    $provisioned = New-Object System.Collections.ArrayList
    $seen = @{}
    $prov = @(Get-AppxProvisionedPackage -Online -ErrorAction Stop)
    foreach ($name in @($op['names'])) {
        foreach ($pkg in @(Get-QAppxInstalled ([string]$name))) {
            $full = [string]$pkg.PackageFullName
            if ($seen.ContainsKey($full)) { continue }
            $seen[$full] = $true
            if ($pkg.NonRemovable) { [void]$protected.Add($pkg) }
            else { [void]$installed.Add($pkg) }
        }
        foreach ($pkg in $prov) {
            if (([string]$pkg.DisplayName) -like ([string]$name)) {
                $key = 'prov:' + [string]$pkg.PackageName
                if ($seen.ContainsKey($key)) { continue }
                $seen[$key] = $true
                [void]$provisioned.Add($pkg)
            }
        }
    }
    return @{ Installed = @($installed.ToArray()); Protected = @($protected.ToArray()); Provisioned = @($provisioned.ToArray()) }
}
function Remove-OnePackage($Pkg) {
    $full = [string]$Pkg.PackageFullName
    if ($Pkg.NonRemovable) { return @{ Ok = $false; Protected = $true; Err = 'Windows protected package' } }
    $errors = @()
    for ($attempt = 1; $attempt -le 2; $attempt++) {
        Stop-PackageProcesses $Pkg
        try { Remove-AppxPackage -Package $full -AllUsers -ErrorAction Stop }
        catch { $errors += $_.Exception.Message }
        $left = @(Get-QAppxInstalled ([string]$Pkg.Name) | Where-Object { $_.PackageFullName -eq $full })
        if ($left.Count -eq 0) { return @{ Ok = $true; Protected = $false; Err = '' } }
        Start-Sleep -Seconds 2
    }
    # Individual SID fallback for Windows packages refusing -AllUsers.
    foreach ($info in @($Pkg.PackageUserInformation)) {
        if ([string]$info.InstallState -ne 'Installed') { continue }
        $sid = [string]$info.UserSecurityId
        if ($sid -notmatch '^S-1-') { continue }
        try { Remove-AppxPackage -Package $full -User $sid -ErrorAction Stop }
        catch { $errors += ($sid + ': ' + $_.Exception.Message) }
    }
    $left = @(Get-QAppxInstalled ([string]$Pkg.Name) | Where-Object { $_.PackageFullName -eq $full })
    return @{ Ok = ($left.Count -eq 0); Protected = $false; Err = (($errors | Select-Object -Unique) -join ' | ') }
}
function Op-AppxApply($op) {
    $removed = New-Object System.Collections.ArrayList
    $fail = @()
    $before = Get-QAppxState $op
    # Parent bundles first, then main packages; some versions need both.
    $ordered = @($before.Installed | Sort-Object @{Expression = { if ($_.IsBundle) { 0 } else { 1 } } }, PackageFullName)
    foreach ($pkg in $ordered) {
        $full = [string]$pkg.PackageFullName
        # Another earlier operation might already have removed this package.
        $existing = @(Get-QAppxInstalled ([string]$pkg.Name) | Where-Object { $_.PackageFullName -eq $full })
        if ($existing.Count -eq 0) { continue }
        $res = Remove-OnePackage $pkg
        if ($res.Ok) {
            [void]$removed.Add(@{ name = [string]$pkg.Name; pfn = [string]$pkg.PackageFamilyName })
            Write-Log ('    removed ' + $full) 'dim'
        }
        else {
            $fail += ($full + ': ' + $res.Err)
            Write-Log ('    FAILED ' + $full + ': ' + $res.Err) 'warn'
        }
    }
    foreach ($pkg in @($before.Provisioned)) {
        try {
            Remove-AppxProvisionedPackage -Online -PackageName ([string]$pkg.PackageName) -ErrorAction Stop | Out-Null
            Write-Log ('    deprovisioned ' + $pkg.PackageName) 'dim'
        }
        catch {
            $fail += ('provisioned ' + $pkg.PackageName + ': ' + $_.Exception.Message)
            Write-Log ('    FAILED deprovision ' + $pkg.PackageName + ': ' + $_.Exception.Message) 'warn'
        }
    }
    $after = Get-QAppxState $op
    foreach ($pkg in @($after.Installed)) { $fail += ('still registered: ' + $pkg.PackageFullName) }
    foreach ($pkg in @($after.Provisioned)) { $fail += ('still provisioned: ' + $pkg.PackageName) }
    foreach ($pkg in @($after.Protected)) { Write-Log ('    protected, left untouched: ' + $pkg.PackageFullName) 'warn' }
    if ($fail.Count -gt 0) { throw ('AppX removal incomplete: ' + (($fail | Select-Object -Unique) -join ' | ')) }
    # Windows manages deprovision markers when its provisioning operation succeeds.
    # Do not manufacture markers for third-party apps or erase unknown original markers on undo.
    return @{ removed = @($removed.ToArray()); protected = @($after.Protected | ForEach-Object { [string]$_.PackageFullName }) }
}
function Op-AppxLeftovers($op) {
    $gone = 0; $left = @()
    foreach ($n in @($op['names'])) {
        try { $pkgs = @(Get-QAppxInstalled ([string]$n) $false) }
        catch { $left += ('query ' + $n + ': ' + $_.Exception.Message); continue }
        foreach ($pkg in $pkgs) {
            if ($pkg.NonRemovable) { continue }
            Stop-PackageProcesses $pkg
            try { Remove-AppxPackage -Package ([string]$pkg.PackageFullName) -ErrorAction Stop; $gone++ }
            catch { $left += ($pkg.PackageFullName + ': ' + $_.Exception.Message) }
        }
    }
    return @{ Gone = $gone; Left = $left }
}
function Op-AppxRevert($op, $snap) {
    $items = @(Get-List $snap['removed'])
    if ($items.Count -eq 0) { return }
    $names = ($items | ForEach-Object { $_['name'] } | Sort-Object -Unique) -join ', '
    Write-Log ('    REINSTALL REQUIRED: removed AppX apps are not automatically restored: ' + $names) 'warn'
    Write-Log '    Existing deprovision markers are preserved; reinstall via Microsoft Store or supported app installer.' 'warn'
}

# ------------------------------------------------------------------ separately installed Microsoft Copilot (Win32)
# IMPORTANT: Microsoft ships Copilot through multiple install technologies. The AppX operation above
# handles the Store package. This operation only uninstalls a confirmed Microsoft-published MSI.
# Unrecognized/non-MSI entries are *reported*, never executed and never fatal to the playbook.
# We do not trust arbitrary UninstallString, QuietUninstallString, package-manager or EXE paths.
function Get-QCopilotMsiProduct($Entry) {
    if ($null -eq $Entry) { return '' }
    $guid = [guid]::Empty
    $keyName = [string]$Entry['KeyName']
    # Windows Installer uninstall entries have WindowsInstaller=1 and a GUID registry key.
    if ($Entry['WindowsInstaller'] -and [guid]::TryParse($keyName, [ref]$guid)) {
        return ('{' + $guid.ToString().ToUpperInvariant() + '}')
    }
    # Some genuine MSI entries omit the flag; accept only a conventional MSI command and
    # an explicitly captured GUID. The record was already restricted to Microsoft publisher.
    $command = [string]$Entry['Uninstall']
    $pattern = '(?i)^"?msiexec(?:\.exe)?"?\s+/(?:I|X)\s*(?<product>\{[0-9a-f-]{36}\})'
    $match = [regex]::Match($command.Trim(), $pattern)
    if ($match.Success) {
        $candidate = [string]$match.Groups['product'].Value
        if ([guid]::TryParse($candidate, [ref]$guid)) {
            return ('{' + $guid.ToString().ToUpperInvariant() + '}')
        }
    }
    return ''
}
function Get-QCopilotDesktopStatus {
    $records = @(Get-QCopilotDesktopRecords)
    $msi = @(); $manual = @()
    foreach ($entry in $records) {
        $product = Get-QCopilotMsiProduct $entry
        if ($product) { $msi += , @{ Entry = $entry; Product = $product } }
        else { $manual += , $entry }
    }
    return @{ Msi = @($msi); Manual = @($manual); Total = $records.Count }
}
function Op-CopilotDesktopApply($op) {
    $state = Get-QCopilotDesktopStatus
    if ($state.Total -eq 0) {
        Write-Log '    Copilot Win32: no matching desktop uninstall entry; nothing to remove.' 'dim'
        return @{ absent = $true; status = 'absent'; removed = @(); manual = @() }
    }
    $removed = @()
    foreach ($record in @($state.Msi)) {
        $product = [string]$record['Product']
        Write-Log ('    Microsoft Copilot MSI product ' + $product + ': uninstall') 'dim'
        $process = Start-Process -FilePath (Join-Path $env:WINDIR 'System32\msiexec.exe') -ArgumentList @('/x', $product, '/qn', '/norestart') -Wait -PassThru -ErrorAction Stop
        if (@(0, 3010, 1605) -notcontains [int]$process.ExitCode) {
            throw ('Copilot MSI uninstall exit code ' + $process.ExitCode + ', product ' + $product)
        }
        $removed += $product
    }
    $after = Get-QCopilotDesktopStatus
    if (@($after.Msi).Count -gt 0) {
        $products = @($after.Msi | ForEach-Object { [string]$_['Product'] })
        throw ('Copilot MSI uninstall incomplete: ' + ($products -join ', '))
    }
    $manual = @()
    foreach ($entry in @($after.Manual)) {
        $label = ([string]$entry['Name'] + ' ' + [string]$entry['Version']).Trim()
        $manual += $label
        Write-Log ('    MANUAL ACTION: ' + $label + ' uses a non-MSI/unknown installer; uninstall via Settings > Apps. Continuing playbook.') 'warn'
    }
    if ($manual.Count -eq 0) {
        Write-Log '    Copilot Win32: no matching desktop uninstall entries remain.' 'ok'
    }
    return @{ absent = $false; status = $(if ($manual.Count -gt 0) { 'manual' } else { 'removed' });
        removed = @($removed); manual = @($manual) }
}
function Op-CopilotDesktopRevert($op, $snap) {
    if ($snap -and @($snap['removed']).Count -gt 0) {
        Write-Log '    Copilot MSI removal requires reinstallation to undo; quietOS never runs unknown installers.' 'warn'
    }
}

# ------------------------------------------------------------------ generic script (Edge, OneDrive)
function Invoke-OpScript([string]$Code) {
    $Code = $Code.Replace('{res}', $script:Res)
    $sb = [scriptblock]::Create($Code)
    $global:LASTEXITCODE = 0
    $out = (& $sb 2>&1 | Out-String)
    return @{ Code = [int]$global:LASTEXITCODE; Out = $out }
}
function Op-PsApply($op) {
    $r = Invoke-OpScript $op['apply']
    $ok = @(0)
    if ($op['ok_codes']) { $ok = @($op['ok_codes'] | ForEach-Object { [int]$_ }) }
    $code = 0
    if ($op['native']) { $code = $r.Code }
    if ($ok -notcontains $code) { throw ($(if ($r.Out.Trim()) { $r.Out.Trim() } else { "exit code $code" })) }
    if ($op['verify_absent']) {
        $present = @()
        foreach ($item in @($op['check_absent'])) {
            $path = [Environment]::ExpandEnvironmentVariables([string]$item)
            if (Test-Path -LiteralPath $path) { $present += $path }
        }
        if ($present.Count -gt 0) {
            Write-Log ('    Windows did not remove this app; not claiming success: ' + ($present -join ', ')) 'warn'
            return @{ rc = 1; note = 'uninstall not completed; see Verify/manual removal' }
        }
    }
    return @{ rc = $code; note = $(if ($code -ne 0) { 'skipped by script' } else { '' }) }
}
function Op-PsRevert($op, $snap) {
    if ((-not $op['revert']) -or $snap['note']) { return }
    $r = Invoke-OpScript $op['revert']
    if (($r.Code -ne 0) -and ($op['native'])) { throw $r.Out.Trim() }
}

# ------------------------------------------------------------------ svchost split (fewer svchost processes)
$script:ServicesRoot = 'HKLM\SYSTEM\CurrentControlSet\Services'
function Op-SvchostSplitApply($op) {
    $changed = @{}
    # Only currently RUNNING, shared-process Win32 services hosted by svchost.exe can reduce idle PID count.
    # Fail closed if the service inventory is unavailable; never touch drivers or own-process services.
    $running = @(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop | Where-Object { $_.State -eq 'Running' })
    $excluded = @('RpcSs', 'RpcEptMapper', 'DcomLaunch', 'EventLog', 'Schedule', 'PlugPlay',
                  'CryptSvc', 'ProfSvc', 'UserManager', 'Winmgmt', 'BITS', 'wuauserv', 'UsoSvc',
                  'MpsSvc', 'BFE', 'Dhcp', 'Dnscache', 'NlaSvc', 'LanmanWorkstation', 'WinDefend',
                  'W32Time', 'AppXSvc', 'ClipSVC', 'StateRepository', 'BrokerInfrastructure')
    foreach ($svc in $running) {
        $name = [string]$svc.Name
        if (($name -match '(Xbl|Xbox|Gaming|Vanguard|vgc|EasyAntiCheat|BEService|BattlEye|^WpnUserService_|^CDPUserSvc_)') -or
            ($excluded -contains $name) -or ($name -match '_[0-9a-f]+$')) { continue }
        $p = $script:ServicesRoot + '\' + $name
        $type = Get-RegValue $p 'Type'
        $image = Get-RegValue $p 'ImagePath'
        if (($null -eq $type) -or ($null -eq $image)) { continue }
        # SERVICE_WIN32_SHARE_PROCESS = 0x20; do not touch SERVICE_KERNEL_DRIVER = 0x1 etc.
        if (([int]$type.Data -band 32) -eq 0) { continue }
        if (([string]$image.Data) -notmatch 'svchost\.exe') { continue }
        $cur = Get-RegValue $p 'SvcHostSplitDisable'
        if ($cur -and ([int]$cur.Data -eq 1)) { continue }
        try {
            Set-RegValueDirect $p 'SvcHostSplitDisable' 'REG_DWORD' 1
            if ($cur) { $changed[$name] = [int]$cur.Data } else { $changed[$name] = $null }
        }
        catch { Write-Log ('    svchost grouping skipped for ' + $name + ': ' + $_.Exception.Message) 'warn' }
    }
    Write-Log ('    eligible shared svchost services changed: ' + $changed.Count + '; reboot and compare PID/handles before trusting any gain') 'dim'
    return @{ changed = $changed }
}
function Op-SvchostSplitRevert($op, $snap) {
    $ch = $snap['changed']
    if ($null -eq $ch) { return }
    foreach ($name in @($ch.Keys)) {
        $p = $script:ServicesRoot + '\' + $name
        try {
            if ($null -eq $ch[$name]) { [void](Remove-RegValueDirect $p 'SvcHostSplitDisable') }
            else { Set-RegValueDirect $p 'SvcHostSplitDisable' 'REG_DWORD' ([int]$ch[$name]) }
        }
        catch { }
    }
}

# ------------------------------------------------------------------ hibernation
function Op-HibernateApply($op) {
    $cur = Get-RegValue 'HKLM\SYSTEM\CurrentControlSet\Control\Power' 'HibernateEnabled'
    [void](Invoke-Native 'powercfg.exe' @('/hibernate', 'off'))
    return @{ was = $(if ($cur) { [int]$cur.Data } else { $null }) }
}
function Op-HibernateRevert($op, $snap) {
    if (($null -eq $snap['was']) -or ([int]$snap['was'] -ne 0)) { [void](Invoke-Native 'powercfg.exe' @('/hibernate', 'on')) }
}

# ------------------------------------------------------------------ optional Windows features
function Op-DismFeatureApply($op) {
    $f = Get-WindowsOptionalFeature -Online -FeatureName $op['name'] -ErrorAction SilentlyContinue
    if (-not $f) { return @{ missing = $true } }
    $was = ($f.State.ToString() -eq 'Enabled')
    if ($op['enable'] -and (-not $was)) { Enable-WindowsOptionalFeature -Online -FeatureName $op['name'] -NoRestart -All | Out-Null }
    elseif ((-not $op['enable']) -and $was) { Disable-WindowsOptionalFeature -Online -FeatureName $op['name'] -NoRestart | Out-Null }
    return @{ was_enabled = $was }
}
function Op-DismFeatureRevert($op, $snap) {
    if ($snap['missing']) { return }
    if ($snap['was_enabled']) { Enable-WindowsOptionalFeature -Online -FeatureName $op['name'] -NoRestart -All | Out-Null }
    else { Disable-WindowsOptionalFeature -Online -FeatureName $op['name'] -NoRestart | Out-Null }
}

# ------------------------------------------------------------------ Settings page visibility (hide pages)
$script:PagesKey = 'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer'
function Get-HiddenPages {
    $cur = Get-RegValue $script:PagesKey 'SettingsPageVisibility'
    $val = ''
    if ($cur) { $val = [string]$cur.Data }
    if ($val.ToLower().StartsWith('showonly:')) { return @{ tokens = $null; orig = $val } }
    $tokens = @()
    if ($val.ToLower().StartsWith('hide:')) { $tokens = @($val.Substring(5).Split(';') | Where-Object { $_ }) }
    return @{ tokens = $tokens; orig = $val }
}
function Op-HidepageApply($op) {
    $h = Get-HiddenPages
    if ($null -eq $h['tokens']) { return @{ orig = $h['orig']; unchanged = $true } }
    $tokens = @($h['tokens'])
    if ($tokens -notcontains $op['page']) { $tokens += $op['page'] }
    Set-RegValueDirect $script:PagesKey 'SettingsPageVisibility' 'REG_SZ' ('hide:' + ($tokens -join ';'))
    return @{ orig = $h['orig']; existed = [bool]$h['orig'] }
}
function Op-HidepageRevert($op, $snap) {
    if ($snap['unchanged']) { return }
    $h = Get-HiddenPages
    if ($null -eq $h['tokens']) { return }
    $remaining = @($h['tokens'] | Where-Object { $_ -ne $op['page'] })
    $orig = [string]$snap['orig']
    $origTokens = @()
    if ($orig.ToLower().StartsWith('hide:')) { $origTokens = @($orig.Substring(5).Split(';') | Where-Object { $_ }) }
    if (($origTokens -contains $op['page']) -and ($remaining -notcontains $op['page'])) { $remaining += $op['page'] }
    if ($remaining.Count -gt 0) { Set-RegValueDirect $script:PagesKey 'SettingsPageVisibility' 'REG_SZ' ('hide:' + ($remaining -join ';')) }
    else { [void](Remove-RegValueDirect $script:PagesKey 'SettingsPageVisibility') }
}

# ------------------------------------------------------------------ which context an operation needs
# 'user'   = needs the logged-in user (their registry hive, their apps, their desktop)
# 'system' = machine-wide (HKLM, services, tasks, packages, power); runs fine as SYSTEM/TrustedInstaller
function Get-OpScope($op) {
    if ($null -eq $op -or $op -isnot [System.Collections.IDictionary]) { return 'invalid' }
    if (-not $op.Contains('t')) { return 'invalid' }
    switch ($op['t']) {
        'reg' { if ([string]$op['path'] -match '^(HKCU|HKEY_CURRENT_USER)\\') { return 'user' } return 'system' }
        'regfix' { if ([string]$op['path'] -match '^(HKCU|HKEY_CURRENT_USER)\\') { return 'user' } return 'system' }
        'regkey' { if ([string]$op['path'] -match '^(HKCU|HKEY_CURRENT_USER)\\') { return 'user' } return 'system' }
        'theme' { return 'user' }
        'appx' { return 'system' }
        'copilot_desktop' { return 'user' }
        'ps' { return 'user' }
        'nvidia' { return 'user' }
        default { return 'system' }
    }
}

# ------------------------------------------------------------------ dispatch
function Invoke-OpApply($op) {
    switch ($op['t']) {
        'reg' { return (Op-RegApply $op) }
        'regkey' { return (Op-RegkeyApply $op) }
        'regfix' { return (Op-RegfixApply $op) }
        'svc' { return (Op-SvcApply $op) }
        'task' { return (Op-TaskApply $op) }
        'appx' { return (Op-AppxApply $op) }
        'copilot_desktop' { return (Op-CopilotDesktopApply $op) }
        'ps' { return (Op-PsApply $op) }
        'svchost_split' { return (Op-SvchostSplitApply $op) }
        'hibernate' { return (Op-HibernateApply $op) }
        'dism_feature' { return (Op-DismFeatureApply $op) }
        'hidepage' { return (Op-HidepageApply $op) }
        'powerplan' { return (Op-PowerApply $op) }
        'theme' { return (Op-ThemeApply $op) }
        'nvidia' { return (Op-NvidiaApply $op) }
        'package' { return (Op-PackageApply $op) }
        default { throw ('unknown operation ' + $op['t']) }
    }
}
function Invoke-OpRevert($op, $snap) {
    switch ($op['t']) {
        'reg' { Op-RegRevert $op $snap }
        'regkey' { Op-RegkeyRevert $op $snap }
        'regfix' { Op-RegfixRevert $op $snap }
        'svc' { Op-SvcRevert $op $snap }
        'task' { Op-TaskRevert $op $snap }
        'appx' { Op-AppxRevert $op $snap }
        'copilot_desktop' { Op-CopilotDesktopRevert $op $snap }
        'ps' { Op-PsRevert $op $snap }
        'svchost_split' { Op-SvchostSplitRevert $op $snap }
        'hibernate' { Op-HibernateRevert $op $snap }
        'dism_feature' { Op-DismFeatureRevert $op $snap }
        'hidepage' { Op-HidepageRevert $op $snap }
        'powerplan' { Op-PowerRevert $op $snap }
        'theme' { Op-ThemeRevert $op $snap }
        'nvidia' { Op-NvidiaRevert $op $snap }
        'package' { Op-PackageRevert $op $snap }
        default { throw ('unknown operation ' + $op['t']) }
    }
}
