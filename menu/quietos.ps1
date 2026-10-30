# quietOS - menu and engine. Start it from the "quietOS Menu" shortcut (quietOS-Menu.cmd asks for administrator rights).
# Scripted use (the AME playbook does this):  quietos.ps1 -Cli <command> [arguments]
#   anticheat [on|off] | defender check | status | list | opt <kind> <value> | apply-mode <mode> [system|user|preview] | defender status|remove|restore
#   updates normal|notify|paused [days] | updates window [hours] | updates drivers-off|drivers-on
#   verify [fix] | report | baseline | after | maintain | install | uninstall | browser <name> | revert-all | selftest [ti]
param(
    [string]$Cli = '',
    [switch]$Elevated,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$script:Root = $PSScriptRoot
$script:Res = Join-Path $script:Root 'resources'
$script:Quiet = $false
$script:Interactive = $false
foreach ($f in @('system', 'state', 'ops', 'features', 'extras', 'engine', 'verify', 'ui', 'selftest')) { . (Join-Path $script:Root ('lib\' + $f + '.ps1')) }

function Update-RestartFlag {
    try {
        $boot = [DateTimeOffset](Get-CimInstance Win32_OperatingSystem).LastBootUpTime
        $d = $script:State['defender']
        if ($d['pending_restart'] -and ($boot.ToUnixTimeSeconds() -gt [int64]$d['ts'])) { $d['pending_restart'] = $false; Save-State }
    }
    catch { }
}

# Elevation lives here, not in the .cmd launcher. The old launcher asked `net session` whether it was elevated, and that
# command needs the Server service (LanmanServer). With that service disabled it always said "no", so the launcher kept
# starting itself again and again. Here we ask Windows directly, relaunch at most once, and never loop.
if ((-not (Test-Admin)) -and (@('list') -notcontains $Cli)) {
    if ($Elevated) {
        Write-Host 'quietOS could not get administrator rights. Right-click "quietOS Menu" and choose Run as administrator.' -ForegroundColor Red
        try { [void](Read-Host 'Press Enter to close') } catch { }
        exit 1
    }
    $argText = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Elevated'
    if ($Cli) { $argText += ' -Cli ' + $Cli }
    foreach ($r in @($Rest)) { if ($r) { $argText += ' ' + $r } }
    try { Start-Process -FilePath 'powershell.exe' -ArgumentList $argText -Verb RunAs }
    catch { Write-Host ('quietOS needs administrator rights and the request was declined: ' + $_.Exception.Message) -ForegroundColor Red; exit 1 }
    exit 0
}
if ($Elevated -and (-not $Cli)) {
    try { $Host.UI.RawUI.WindowTitle = 'quietOS menu'; [void](& cmd.exe /c 'mode con: cols=110 lines=50') } catch { }
    try { Start-Sleep -Milliseconds 300; [Console]::SetWindowPosition(0, 0); [Console]::SetCursorPosition(0, 0) } catch { }
}

try {
    Initialize-Quiet
    $Rest = @(Get-List $Rest)
    $a1 = if ($Rest.Count -gt 0) { [string]$Rest[0] } else { '' }
    $a2 = if ($Rest.Count -gt 1) { [string]$Rest[1] } else { '' }
    $code = 0
    switch ($Cli) {
        '' { Update-RestartFlag; Start-Menu }
        'status' {
            $s = $script:State
            if ($Rest -contains '--json') { $s | ConvertTo-Json -Depth 6 }
            else { Write-Host ('mode: ' + $s['mode'] + '  applied tweaks: ' + $s['applied'].Count + '  defender: ' + $s['defender']['state'] + '  updates: ' + $s['updates']['state']) }
        }
        'list' {
            foreach ($t in $script:Tweaks) { Write-Host (([string]$t['id']).PadRight(46) + ([string]$(if ($t['min_mode']) { $t['min_mode'] } else { 'optional' })).PadRight(11) + ([string]$t['evidence']).PadRight(11) + $t['name']) }
        }
        'opt' { Invoke-Opt $a1 $a2 }
        'wizard-reset' { Invoke-Opt 'wizard-reset' '' }
        'wizard-keep' { Invoke-Opt 'wizard-keep' $a1 }
        'apply-mode' {
            $scope = 'all'
            if ($Rest -contains 'system') { $scope = 'system' } elseif ($Rest -contains 'user') { $scope = 'user' }
            $dry = (($Rest -contains '--dry-run') -or ($Rest -contains 'preview'))
            $s = Invoke-ApplyMode $a1 $dry $scope
            if (($scope -ne 'system') -and (@($s['failed']).Count -gt 0)) { throw ('mode application failed: ' + (@($s['failed']) -join ', ')) }
        }
        'defender' {
            switch ($a1) {
                'status' { Write-Host ('state: ' + $script:State['defender']['state'] + '  method: ' + (Get-DefenderMethod) + '  tamper protection on: ' + (Test-TamperOn)) }
                'safemode' {
                    if ($a2 -eq 'on') { if (Set-SafeBoot $true) { Write-Host 'Safe Mode is set for the next restart. After signing in, run: quietos.ps1 -Cli defender finish, then: quietos.ps1 -Cli defender safemode off' } else { Write-Host 'bcdedit refused'; $code = 1 } }
                    elseif ($a2 -eq 'off') { if (Set-SafeBoot $false) { Write-Host 'Safe Mode is cleared. Restart to return to normal.' } else { Write-Host 'bcdedit refused'; $code = 1 } }
                    else { Write-Host 'usage: defender safemode on|off' }
                }
                'finish' { $r = Remove-Defender; Write-Log $r.Msg $(if ($r.Ok) { 'ok' } else { 'err' }); if (-not $r.Ok) { $code = 1 } }
                'check' {
                    Write-Host ('recorded state: ' + $script:State['defender']['state'] + '   method: ' + (Get-DefenderMethod) + '   Tamper Protection on: ' + (Test-TamperOn))
                    $lo = @(Get-DefenderLeftovers)
                    if ($lo.Count -eq 0) { Write-Host 'every Defender service is disabled' } else { Write-Host ('NOT disabled: ' + ($lo -join ', ')) }
                    foreach ($l in @(Get-ExpectedGoneReport)) { Write-Host $l }
                }
                'remove' { $script:State['settings']['defender'] = 'removed'; $r = Remove-Defender; Write-Log $r.Msg $(if ($r.Ok) { 'ok' } else { 'err' }); if (-not $r.Ok) { $code = 1 } }
                'restore' { $script:State['settings']['defender'] = 'present'; $r = Restore-Defender; Write-Log $r.Msg $(if ($r.Ok) { 'ok' } else { 'err' }); if (-not $r.Ok) { $code = 1 } }
                default { Write-Host 'usage: defender status|check|remove|restore|finish|safemode on|off' }
            }
        }
        'updates' {
            switch ($a1) {
                'window' { $h = 6; if ($a2) { $h = [int]$a2 }; Write-Log (Open-UpdateWindow $h) 'ok' }
                'drivers-off' { Set-DriversOff $true }
                'drivers-on' { Set-DriversOff $false }
                default { $d = 90; if ($a2) { $d = [int]$a2 }; $script:State['settings']['updates'] = $a1; $script:State['settings']['pause_days'] = $d; Write-Log (Set-UpdateState $a1 $d) 'ok' }
            }
        }
        'verify' { $v = Invoke-Verify ($a1 -eq 'fix'); foreach ($l in @($v.Lines | Select-Object -First 60)) { Write-Host $l }; Write-Host ('full result: ' + $v.Path) }
        'modern-audit' { $rep = Save-ModernAudit; foreach ($l in @($rep.Lines | Select-Object -First 80)) { Write-Host $l }; Write-Host ('full modern audit: ' + $rep.Path) }
        'apps' { $rep = Save-AppxAudit; foreach ($l in @($rep.Lines | Select-Object -First 80)) { Write-Host $l }; Write-Host ('full audit: ' + $rep.Path) }
        'report' { $rep = Save-ProcessReport; foreach ($l in @($rep.Lines | Select-Object -First 40)) { Write-Host $l }; Write-Host ('full report: ' + $rep.Path) }
        'anticheat' {
            switch ($a1) {
                'on' { Invoke-Opt 'anticheat' 'on'; Write-Host 'anti-cheat settings recorded as ON; run apply-mode again (or press S in the menu) to apply them' }
                'off' { Invoke-Opt 'anticheat' 'off' }
                default { foreach ($l in @(Get-AntiCheatLines (Get-AntiCheatStatus))) { Write-Host $l } }
            }
        }
        'baseline' { Save-Baseline; Write-Log 'baseline saved' 'ok' }
        'after' { Save-After; Write-Log 'measurement saved' 'ok' }
        'after-first-run' {
            Update-RestartFlag
            Save-After
            try { [void](Save-ProcessReport) } catch { Write-Log ('process report failed: ' + $_.Exception.Message) 'warn' }
            try { [void](Invoke-Verify $false) } catch { Write-Log ('verify failed: ' + $_.Exception.Message) 'warn' }
            Unregister-ScheduledTask -TaskName 'quietOS first measurement' -Confirm:$false -ErrorAction SilentlyContinue
        }
        'maintain' { Update-RestartFlag; $m = Invoke-UpdateMaintain; if ($m) { Write-Log $m 'ok' } }
        'install' { Invoke-Install }
        'uninstall' { Invoke-Uninstall }
        'browser' { $r = Install-Browser $a1; Write-Log $r.Msg $(if ($r.Ok) { 'ok' } else { 'err' }); if (-not $r.Ok) { $code = 1 } }
        'revert-all' { Invoke-RevertAll }
        'selftest' { $script:Interactive = $false; $code = [int](Invoke-SelfTest ($a1 -eq 'ti')) }
        default { Write-Host ('unknown command: ' + $Cli); $code = 2 }
    }
    Save-State
    exit $code
}
catch {
    $msg = 'ERROR: ' + $_.Exception.Message + '  (' + $_.InvocationInfo.ScriptName + ':' + $_.InvocationInfo.ScriptLineNumber + ')'
    try {
        Write-Log $msg 'err'
        if ($_.ScriptStackTrace) { Write-Log ('  Script stack: ' + [string]$_.ScriptStackTrace) 'err' }
    }
    catch { Write-Host $msg -ForegroundColor Red }
    if ($Elevated -and (-not $Cli)) { try { Write-Host $msg -ForegroundColor Red; [void](Read-Host 'quietOS stopped with an error. Press Enter to close') } catch { } }
    exit 1
}
