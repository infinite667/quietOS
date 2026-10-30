# quietOS - verify: compare what quietOS says it applied with what is actually true on this PC right now.
# Registry values, service start types, scheduled tasks, apps, optional features, hibernation, hidden Settings pages,
# power plan and component packages are checked. Operations that cannot be checked (theme, NVIDIA, Edge/OneDrive scripts,
# svchost split) are listed as not checked.

function Test-RegDataEqual($Cur, $Op) {
    $type = [string]$Op['type']
    switch ($type) {
        'REG_DWORD' { return ((([int64]$Cur.Data) -band 4294967295) -eq (([int64]$Op['data']) -band 4294967295)) }
        'REG_QWORD' { return ([int64]$Cur.Data -eq [int64]$Op['data']) }
        'REG_BINARY' { return ((ConvertTo-SnapData $Cur.Data) -eq (ConvertTo-SnapData (ConvertTo-RegData 'REG_BINARY' $Op['data']))) }
        'REG_MULTI_SZ' { return ((@($Cur.Data) -join '|') -eq (@($Op['data']) -join '|')) }
        default { return ([string]$Cur.Data -eq [string]$Op['data']) }
    }
}

# -> '' when in place, 'n/a' when it cannot be checked, otherwise a short description of what differs
function Test-OpState($op) {
    if ($op['optional']) { return '' }      # a value Windows may protect on some builds: tried when applying, never reported as drift
    switch ($op['t']) {
        'reg' {
            if (-not (Test-BuildOk $op['builds'])) { return '' }
            $cur = Get-RegValue $op['path'] $op['name']
            if ($op['delete']) { if ($cur) { return ('value still present: ' + $op['name']) } return '' }
            if ($null -eq $cur) { return ('missing: ' + $op['name'] + ' in ' + $op['path']) }
            if (-not (Test-RegDataEqual $cur $op)) { return ($op['name'] + ' is ' + [string]$cur.Data + ', expected ' + [string]$op['data']) }
            return ''
        }
        'regkey' { if (-not (Test-BuildOk $op['builds'])) { return '' }; if (Test-RegKey $op['path']) { return '' } return ('key missing: ' + $op['path']) }
        'svc' {
            $cur = Get-RegValue ($script:SvcKey + $op['name']) 'Start'
            if ($null -eq $cur) { return '' }
            if ([int]$cur.Data -ne [int]$op['start']) { return ('service ' + $op['name'] + ' start type is ' + $cur.Data + ', expected ' + $op['start']) }
            return ''
        }
        'task' {
            $tp = Split-TaskPath $op['path']
            $t = Get-ScheduledTask -TaskPath $tp[0] -TaskName $tp[1] -ErrorAction SilentlyContinue
            if (-not $t) { return '' }
            if ($t.State.ToString() -ne 'Disabled') { return ('task still enabled: ' + $op['path']) }
            return ''
        }
        'copilot_desktop' {
            $status = Get-QCopilotDesktopStatus
            if (@($status.Msi).Count -gt 0) { return ('Microsoft Copilot desktop MSI still installed (' + @($status.Msi).Count + ')') }
            if (@($status.Manual).Count -gt 0) { return ('MANUAL ACTION: Microsoft Copilot non-MSI entry remains (' + @($status.Manual).Count + '); uninstall via Settings > Apps') }
            return ''
        }
        'appx' {
            $state = Get-QAppxState $op
            $left = @()
            foreach ($p in @($state.Installed)) { $left += ('registered: ' + $p.PackageFullName) }
            foreach ($p in @($state.Provisioned)) { $left += ('provisioned: ' + $p.PackageName) }
            if ($left.Count -gt 0) { return ('AppX still present: ' + (($left | Select-Object -Unique) -join ', ')) }
            return ''
        }
        'svcmatch' {
            foreach ($name in (Get-RegSubKeys $script:ServicesRoot)) {
                if (-not (Test-NameLike $name $op['patterns'])) { continue }
                $cur = Get-RegValue ($script:ServicesRoot + '\' + $name) 'Start'
                if ($cur -and ([int]$cur.Data -ne [int]$op['start'])) { return ('service ' + $name + ' start type is ' + $cur.Data + ', expected ' + $op['start']) }
            }
            return ''
        }
        'taskmatch' {
            $on = @()
            foreach ($t in @(Get-ScheduledTask -ErrorAction SilentlyContinue)) {
                if ((Test-NameLike ([string]$t.TaskName) $op['patterns']) -and ($t.State.ToString() -ne 'Disabled')) { $on += [string]$t.TaskName }
            }
            if ($on.Count -gt 0) { return ('task still enabled: ' + ($on -join ', ')) }
            return ''
        }
        'dism_feature' {
            $f = Get-WindowsOptionalFeature -Online -FeatureName $op['name'] -ErrorAction SilentlyContinue
            if (-not $f) { return '' }
            $on = ($f.State.ToString() -eq 'Enabled')
            if ($on -ne [bool]$op['enable']) { return ('feature ' + $op['name'] + ' is ' + $f.State) }
            return ''
        }
        'hibernate' {
            $cur = Get-RegValue 'HKLM\SYSTEM\CurrentControlSet\Control\Power' 'HibernateEnabled'
            if ($cur -and ([int]$cur.Data -ne 0)) { return 'hibernation is still on' }
            return ''
        }
        'hidepage' {
            $h = Get-HiddenPages
            if ($null -eq $h['tokens']) { return '' }
            if (@($h['tokens']) -notcontains $op['page']) { return ('Settings page not hidden: ' + $op['page']) }
            return ''
        }
        'powerplan' {
            $want = if ($op['plan'] -eq 'quiet') { $script:QuietGuid } else { $script:UltraGuid }
            if ((Get-ActivePlanGuid) -ne $want) { return ('the quietOS ' + $op['plan'] + ' power plan is not the active plan') }
            return ''
        }
        'package' {
            foreach ($c in @($op['cabs'])) { if (-not (Test-PackageInstalled ([string]$c))) { return ('component package not installed: ' + $c) } }
            return ''
        }
        'ps' {
            if (-not $op['check_absent']) { return 'n/a' }
            $left = @()
            foreach ($f in @($op['check_absent'])) {
                $x = [Environment]::ExpandEnvironmentVariables([string]$f)
                if (Test-Path -LiteralPath $x) { $left += $x }
            }
            if ($left.Count -gt 0) { return ('still present: ' + ($left -join ', ')) }
            return ''
        }
        default { return 'n/a' }
    }
}

# -> array of @{ Id; Name; Problems = @(@{ Index; Text }) }
function Get-VerifyResults([string]$Scope = 'all', $Types = $null) {
    $out = @()
    foreach ($t in $script:Tweaks) {
        $id = [string]$t['id']
        $a = $script:State['applied'][$id]
        if (-not $a) { continue }
        if ($a['skipped'] -or $a['pending']) { continue }
        $snap = $script:State['snapshots'][$id]
        # NOT "$ops = if (...) { @(...) }": assigning an if-expression unrolls a one-item array into the bare item, so every
        # tweak with exactly one operation looked broken (0.7 logged hundreds of "null/invalid operation" lines for it)
        $ops = @()
        if ($snap) { $ops = @(Get-List $snap['ops']) }
        $bad = @()
        for ($i = 0; $i -lt $ops.Count; $i++) {
            $op = $ops[$i]
            # 0.6.x snapshots may contain null entries from an interrupted two-pass run.
            # Detect them BEFORE Get-OpScope and index operations; never stop the AME user pass.
            if ((Get-OpScope $op) -eq 'invalid') {
                Write-Log ('    previous snapshot ' + $id + ' has a null/invalid operation at index ' + $i + '; not auto-repairing it') 'warn'
                continue
            }
            if (($Scope -ne 'all') -and ((Get-OpScope $op) -ne $Scope)) { continue }
            if (($null -ne $Types) -and (@($Types) -notcontains [string]$op['t'])) { continue }
            try { $r = Test-OpState $op } catch { $r = 'could not check: ' + $_.Exception.Message }
            if (($r -ne '') -and ($r -ne 'n/a')) { $bad += , @{ Index = $i; Text = $r } }
        }
        if ($bad.Count -gt 0) { $out += , @{ Id = $id; Name = [string]$t['name']; Problems = @($bad) } }
    }
    return $out
}

function Invoke-Verify([bool]$Fix = $false) {
    $applied = @($script:State['applied'].Keys).Count
    Write-Log ('Checking ' + $applied + ' applied tweak(s) against this PC...') 'info'
    $res = @(Get-VerifyResults)
    $lines = New-Object System.Collections.ArrayList
    [void]$lines.Add('quietOS verify   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm') + '   build ' + (Get-Build) + '   mode ' + $script:State['mode'])
    [void]$lines.Add($applied.ToString() + ' tweaks recorded as applied, ' + $res.Count + ' have something that is not in place:')
    foreach ($r in $res) {
        [void]$lines.Add('')
        [void]$lines.Add('  ' + $r['Name'] + '   (' + $r['Id'] + ')')
        foreach ($p in @($r['Problems'])) { [void]$lines.Add('      - ' + $p['Text']) }
    }
    $path = Join-Path $script:LogDir ('verify-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.txt')
    Set-Content -Path $path -Value @($lines) -Encoding UTF8
    if ($Fix -and ($res.Count -gt 0)) {
        foreach ($r in $res) {
            Write-Log ('> repairing: ' + $r['Name']) 'info'
            Repair-Tweak $r['Id'] @($r['Problems'])
        }
        Save-State
        $after = @(Get-VerifyResults)
        Write-Log ('After repair, ' + $after.Count + ' tweak(s) still differ.') $(if ($after.Count -eq 0) { 'ok' } else { 'warn' })
        foreach ($r in $after) { foreach ($p in @($r['Problems'])) { Write-Log ('    still: ' + $r['Name'] + ': ' + $p['Text']) 'warn' } }
    }
    return @{ Path = $path; Lines = @($lines); Count = $res.Count }
}

# re-apply only the operations that are not in place; keep the original-value snapshots that were already taken
function Repair-Tweak([string]$Id, $Bad) {
    $snap = $script:State['snapshots'][$Id]
    if (-not $snap) { return }
    $ops = @(Get-List $snap['ops'])
    $entries = @(Get-List $snap['entries'])
    foreach ($b in $Bad) {
        $i = [int]$b['Index']
        if ($i -lt 0 -or $i -ge $ops.Count -or (Get-OpScope $ops[$i]) -eq 'invalid') {
            Write-Log ('    skip invalid repair operation: ' + $Id + ' index ' + $i) 'warn'
            continue
        }
        try {
            $r = Invoke-OpApply $ops[$i]
            $e = $entries[$i]
            if ((-not ($e -is [hashtable])) -or $e['skipped'] -or $e['deferred']) { $entries[$i] = $r }
            elseif (($ops[$i]['t'] -eq 'appx') -and $r['removed']) { $e['removed'] = @(@(Get-List $e['removed']) + @($r['removed'])) }
        }
        catch { Write-Log ('    could not fix: ' + $_.Exception.Message) 'warn' }
    }
    $snap['entries'] = @($entries)
}

# Run during the playbook so that re-running it repairs anything that did not stick the first time.
# Tweaks applied in this same run are skipped (they just had their chance), and only simple, safe operation types are touched.
function Invoke-AutoRepair([string]$Scope) {
    $types = @('appx', 'reg', 'svc', 'task', 'hidepage', 'regkey', 'ps')
    $res = @(Get-VerifyResults $Scope $types | Where-Object { -not $script:JustApplied.ContainsKey([string]$_['Id']) })
    if ($res.Count -eq 0) { return }
    Write-Log ('Found ' + $res.Count + ' earlier tweak(s) that are not fully in place. Repairing them.') 'warn'
    foreach ($r in $res) {
        Write-Log ('> repairing: ' + $r['Name']) 'info'
        Repair-Tweak ([string]$r['Id']) @($r['Problems'])
    }
    Save-State
}

# ------------------------------------------------------------------ what quietOS expected to be gone but is still running
# Shown at the end of the process report, and written automatically about four minutes after the first sign-in.
$script:ExpectedGone = @{
    remove_edge      = @('msedge', 'MicrosoftEdgeUpdate')
    remove_onedrive  = @('OneDrive', 'OneDriveStandaloneUpdater')
    appx_copilot     = @('Copilot')
    appx_teams       = @('ms-teams', 'Teams', 'msteams')
    appx_outlook     = @('olk')
    appx_widgets     = @('Widgets', 'WidgetService')
    appx_crossdevice = @('CrossDeviceService', 'CrossDeviceResume')
    appx_xbox        = @('GameBar', 'GameBarPresenceWriter', 'XboxPcApp', 'XboxPcAppFT')
    appx_ms_junk     = @('Cortana', 'Skype', 'SkypeApp', 'SkypeBackgroundHost', 'YourPhone', 'PhoneExperienceHost')
    browser_updaters_manual = @('GoogleUpdater', 'GoogleUpdate', 'BraveUpdate', 'maintenanceservice')
    svc_vendor_helpers      = @('NahimicService', 'RtkAudUService64')
}
$script:DefenderProcesses = @('MsMpEng', 'NisSrv', 'SecurityHealthService', 'SecurityHealthSystray', 'MpDefenderCoreService', 'smartscreen')

function Get-ExpectedGoneReport {
    $lines = New-Object System.Collections.ArrayList
    $running = @{}
    foreach ($p in @(Get-Process -ErrorAction SilentlyContinue)) {
        $k = $p.ProcessName.ToLower()
        if ($running.ContainsKey($k)) { $running[$k]++ } else { $running[$k] = 1 }
    }
    $bad = 0
    foreach ($id in @($script:ExpectedGone.Keys | Sort-Object)) {
        $a = $script:State['applied'][$id]
        if ((-not $a) -or $a['skipped']) { continue }
        foreach ($n in @($script:ExpectedGone[$id])) {
            if ($running.ContainsKey($n.ToLower())) {
                $bad++
                $tw = if ($script:ById.ContainsKey($id)) { [string]$script:ById[$id]['name'] } else { $id }
                [void]$lines.Add('  STILL RUNNING: ' + $n + ' x' + $running[$n.ToLower()] + '   (quietOS tweak "' + $tw + '" should have removed it)')
            }
        }
    }
    if ([string]$script:State['defender']['state'] -eq 'removed') {
        foreach ($n in @($script:DefenderProcesses)) {
            if ($running.ContainsKey($n.ToLower())) {
                $bad++
                [void]$lines.Add('  STILL RUNNING: ' + $n + ' x' + $running[$n.ToLower()] + '   (Defender is recorded as removed' + $(if ($script:State['defender']['pending_restart']) { '; a restart is still pending' } else { '' }) + ')')
            }
        }
        # any running program that lives in a Defender folder, whatever its name (new components appear with platform updates)
        $byPath = @{}
        foreach ($p in @(Get-Process -ErrorAction SilentlyContinue)) {
            try { if ($p.Path -and ($p.Path -match '(?i)\\Windows Defender(\\| )')) { $byPath[$p.ProcessName] = $p.Path } } catch { }
        }
        foreach ($k in @($byPath.Keys | Sort-Object)) {
            if (@($script:DefenderProcesses) -notcontains $k) { $bad++; [void]$lines.Add('  STILL RUNNING: ' + $k + '   (program in a Defender folder: ' + $byPath[$k] + ')') }
        }
        foreach ($left in @(Get-DefenderLeftovers)) { [void]$lines.Add('  Defender service not disabled: ' + $left) }
        foreach ($sv in @('WinDefend', 'SecurityHealthService', 'MDCoreSvc')) {
            $v = Get-RegValue ('HKLM\SYSTEM\CurrentControlSet\Services\' + $sv) 'Start'
            if ($v -and ([int]$v.Data -ne 4)) { [void]$lines.Add('  service ' + $sv + ' start type is ' + $v.Data + ' (4 = disabled)') }
        }
    }
    $head = New-Object System.Collections.ArrayList
    [void]$head.Add('EXPECTED GONE, STILL RUNNING   (' + $bad + ' found)')
    if (($bad -eq 0) -and ($lines.Count -eq 0)) { [void]$head.Add('  Nothing that quietOS removed is running.') }
    return @(@($head) + @($lines))
}

# ------------------------------------------------------------------ end-of-run summary (never stops anything)
function Write-InstallSummary {
    $lines = New-Object System.Collections.ArrayList
    [void]$lines.Add('quietOS install summary   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm') + '   Windows build ' + (Get-Build) + '   mode ' + [string]$script:State['mode'])
    $n = 0
    foreach ($s in @($script:AppxStillInstalled | Where-Object { $_ })) { $n++; [void]$lines.Add('  APP STILL INSTALLED: ' + $s + '   (menu V, then F, tries again)') }
    $edgeApplied = $script:State['applied'].ContainsKey('remove_edge') -and (-not $script:State['applied']['remove_edge']['skipped'])
    if ($edgeApplied) {
        foreach ($root in @(${env:ProgramFiles(x86)}, $env:ProgramFiles)) {
            if ($root -and (Test-Path -LiteralPath (Join-Path $root 'Microsoft\Edge\Application\msedge.exe'))) {
                $n++; [void]$lines.Add('  EDGE IS STILL INSTALLED: Windows refused the uninstall. See the Edge lines in the log (the exit code from Microsoft setup is listed).')
                break
            }
        }
    }
    $d = $script:State['defender']
    if ($d['needs_safemode']) {
        $n++; [void]$lines.Add('  DEFENDER NOT FULLY REMOVED: Windows protects the core Defender services in normal mode. Finish in Safe Mode: open quietOS Menu, press D, and follow the steps (about two minutes).')
    }
    elseif ([string]$d['state'] -eq 'removed') {
        $left = @(Get-DefenderLeftovers)
        if (($left.Count -gt 0) -and ((Get-DefenderMethod) -ne 'package')) { $n++; [void]$lines.Add('  DEFENDER services not disabled: ' + ($left -join ', ')) }
        elseif ($d['pending_restart']) { [void]$lines.Add('  Defender: removal is staged and finishes at the next restart.') }
    }
    if ($n -eq 0) { [void]$lines.Add('  Nothing needs attention.') }
    $path = Join-Path $script:LogDir ('install-summary-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.txt')
    try { Set-Content -Path $path -Value @($lines) -Encoding UTF8 } catch { }
    foreach ($l in @($lines)) { Write-Log $l $(if ($l -match 'STILL|NOT FULLY|not disabled') { 'warn' } else { 'info' }) }
    return @{ Path = $path; Count = $n; Lines = @($lines) }
}
