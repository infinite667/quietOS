# quietOS - menu and engine. Start it from the "quietOS Menu" shortcut (quietOS-Menu.cmd asks for administrator rights).
# Scripted use (the AME playbook does this):  quietos.ps1 -Cli <command> [arguments]
#   status | list | opt <kind> <value> | apply-mode <mode> [system|user|preview] | defender status|remove|restore
#   updates normal|notify|paused [days] | updates window [hours] | updates drivers-off|drivers-on
#   verify [fix] | report | baseline | after | maintain | install | uninstall | browser <name> | revert-all | selftest [ti]
param(
    [string]$Cli = '',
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

try {
    if ((-not (Test-Admin)) -and (@('list') -notcontains $Cli)) {
        Write-Host 'quietOS needs administrator rights. Start it from the "quietOS Menu" shortcut.' -ForegroundColor Red
        exit 1
    }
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
                'remove' { $script:State['settings']['defender'] = 'removed'; $r = Remove-Defender; Write-Log $r.Msg $(if ($r.Ok) { 'ok' } else { 'err' }); if (-not $r.Ok) { $code = 1 } }
                'restore' { $script:State['settings']['defender'] = 'present'; $r = Restore-Defender; Write-Log $r.Msg $(if ($r.Ok) { 'ok' } else { 'err' }); if (-not $r.Ok) { $code = 1 } }
                default { Write-Host 'usage: defender status|remove|restore' }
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
        'baseline' { Save-Baseline; Write-Log 'baseline saved' 'ok' }
        'after' { Save-After; Write-Log 'measurement saved' 'ok' }
        'after-first-run' {
            Update-RestartFlag
            Save-After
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
    exit 1
}
