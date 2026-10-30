# quietOS - engine: modes, plans, apply and undo, settings.

function Get-ModeIndex([string]$Mode) { return [array]::IndexOf(@($script:Cat['modes']), $Mode) }

function Test-InMode($t, [string]$Mode) {
    $lo = $t['min_mode']
    if ($null -eq $lo) { return $false }
    $i = Get-ModeIndex $Mode
    if ((Get-ModeIndex ([string]$lo)) -gt $i) { return $false }
    $hi = $t['max_mode']
    if (($null -ne $hi) -and ($i -gt (Get-ModeIndex ([string]$hi)))) { return $false }
    return $true
}

# -> HashSet of tweak ids that should be applied for a mode plus include/exclude lists
function Get-EffectiveIds([string]$Mode, $Include, $Exclude) {
    $set = New-Object 'System.Collections.Generic.HashSet[string]'
    foreach ($t in $script:Tweaks) { if (Test-InMode $t $Mode) { [void]$set.Add([string]$t['id']) } }
    foreach ($i in (Get-List $Include)) { if ($script:ById.ContainsKey([string]$i)) { [void]$set.Add([string]$i) } }
    foreach ($i in (Get-List $Exclude)) { [void]$set.Remove([string]$i) }
    # a tweak that conflicts with an active one is dropped (anti-cheat settings beat the performance tweaks they contradict)
    foreach ($t in $script:Tweaks) {
        if ($set.Contains([string]$t['id'])) { foreach ($c in (Get-List $t['conflicts'])) { [void]$set.Remove([string]$c) } }
    }
    return , $set
}

function Get-Plan([string]$Mode, $Include, $Exclude) {
    $target = Get-EffectiveIds $Mode $Include $Exclude
    $applied = $script:State['applied']
    $toApply = @(); $toRevert = @()
    foreach ($t in $script:Tweaks) {
        if ($target.Contains([string]$t['id']) -and (-not $applied.ContainsKey([string]$t['id']))) { $toApply += [string]$t['id'] }
    }
    for ($i = $script:Tweaks.Count - 1; $i -ge 0; $i--) {
        $id = [string]$script:Tweaks[$i]['id']
        if ($applied.ContainsKey($id) -and (-not $target.Contains($id))) { $toRevert += $id }
    }
    $stale = @($applied.Keys | Where-Object { -not $script:ById.ContainsKey([string]$_) })
    return @{ ToApply = $toApply; ToRevert = $toRevert; Stale = $stale; Target = $target }
}

function Get-DesiredSetting([string]$Which, [string]$Mode) {
    $o = $script:State['settings'][$Which]
    if ($o) { return [string]$o }
    return [string]$script:Cat['default_settings'][$Which][$Mode]
}

function Get-SkipReason($tw) {
    $b = Get-Build
    if (($b -lt [int]$tw['min_build']) -or ($b -gt [int]$tw['max_build']) -or (-not (Test-BuildOk $tw['builds']))) {
        return ('not for this Windows build (' + $b + ')')
    }
    $force = @(Get-List $script:State['selection']['force'])
    if ($tw['condition'] -and ($force -notcontains [string]$tw['id'])) {
        $r = Test-Condition ([string]$tw['condition']) (Get-Hardware)
        if (-not $r.Ok) { return [string]$r.Reason }
    }
    return $null
}

function Set-Applied([string]$Id, $Snapshot, $Skipped) {
    $script:State['applied'][$Id] = @{ ts = (Get-UnixTime); skipped = $Skipped }
    $script:State['snapshots'][$Id] = $Snapshot
}
function Set-Reverted([string]$Id) {
    $script:State['applied'].Remove($Id)
    $script:State['snapshots'].Remove($Id)
}

$script:JustApplied = @{}

function Get-OpLabel($op) {
    switch ($op['t']) {
        'reg' { return ('registry ' + $op['path'] + ' : ' + $op['name']) }
        'regkey' { return ('registry key ' + $op['path']) }
        'svc' { return ('service ' + $op['name']) }
        'task' { return ('scheduled task ' + $op['path']) }
        'appx' { return ('remove apps (' + @($op['names']).Count + ' patterns)') }
        'copilot_desktop' { return 'remove verified Copilot MSI; report non-MSI for manual removal' }
        'package' { return ('component package ' + (@($op['cabs']) -join ', ')) }
        default { return [string]$op['t'] }
    }
}

# $Scope 'all' = every operation now. 'system' = machine-wide operations only (run as TrustedInstaller by AME); the
# parts that need the logged-in user are marked 'deferred' and finished later by Invoke-CompleteTweak with 'user'.
function Invoke-ApplyTweak([string]$Id, [string]$Scope = 'all') {
    $tw = $script:ById[$Id]
    Write-Log ('> ' + $tw['name']) 'info'
    $why = Get-SkipReason $tw
    if ($why) {
        Write-Log ('  - skipped: ' + $why) 'dim'
        Set-Applied $Id @{ ops = @(); entries = @() } $why
        return 'skipped'
    }
    $entries = @(); $errors = @(); $done = 0; $deferred = 0
    foreach ($op in @($tw['ops'])) {
        if (($Scope -ne 'all') -and ((Get-OpScope $op) -ne $Scope)) { $entries += , @{ deferred = $true }; $deferred++; continue }
        Write-Log ('    . ' + (Get-OpLabel $op)) 'dim'
        try { $entries += , (Invoke-OpApply $op); $done++ }
        catch { $entries += , @{ skipped = 'error' }; $errors += ([string]$op['t'] + ': ' + $_.Exception.Message) }
    }
    if (($done -eq 0) -and ($deferred -eq 0)) {
        $msg = if ($errors.Count -gt 0) { $errors[0] } else { 'nothing applied' }
        Write-Log ('  x failed: ' + $msg) 'err'
        return 'failed'
    }
    Set-Applied $Id @{ ops = @($tw['ops']); entries = @($entries) } $null
    $script:JustApplied[$Id] = $true
    if ($deferred -gt 0) { $script:State['applied'][$Id]['pending'] = $(if ($Scope -eq 'system') { 'user' } else { 'system' }) }
    if ($errors.Count -gt 0) { Write-Log ('  ok, with ' + $errors.Count + ' warning(s): ' + $errors[0]) 'warn' }
    elseif ($deferred -gt 0) { Write-Log '  ok (the part that needs your user account runs in the next step)' 'ok' }
    else { Write-Log '  ok' 'ok' }
    return 'applied'
}

function Invoke-CompleteTweak([string]$Id, [string]$Scope) {
    $a = $script:State['applied'][$Id]
    if ((-not $a) -or ([string]$a['pending'] -ne $Scope)) { return }
    $snap = $script:State['snapshots'][$Id]
    $ops = @(); $entries = @()
    if ($null -ne $snap) {
        $ops = @(Get-List $snap['ops'])
        $entries = @(Get-List $snap['entries'])
    }
    Write-Log ('> ' + $script:ById[$Id]['name'] + '  (' + $Scope + ' part)') 'info'
    if (($null -eq $snap) -or ($ops.Count -eq 0)) {
        Write-Log ('    warning: missing saved operation snapshot for ' + $Id + '; use Verify to repair.') 'warn'
        $a['pending'] = $null
        return
    }
    # A prior interrupted run can leave shorter snapshots; reconstruct deferred placeholders
    # rather than indexing a missing array and aborting AME.
    while ($entries.Count -lt $ops.Count) { $entries += , @{ deferred = $true } }
    $errors = 0
    for ($i = 0; $i -lt $ops.Count; $i++) {
        $e = $entries[$i]
        if ((Get-OpScope $ops[$i]) -eq 'invalid') {
            Write-Log ('    invalid older snapshot entry ' + $Id + ' at index ' + $i + '; skipped') 'warn'
            continue
        }
        if ((-not ($e -is [hashtable])) -or (-not $e['deferred'])) { continue }
        if ((Get-OpScope $ops[$i]) -ne $Scope) { continue }
        Write-Log ('    . ' + (Get-OpLabel $ops[$i])) 'dim'
        try { $entries[$i] = (Invoke-OpApply $ops[$i]) }
        catch { $entries[$i] = @{ skipped = 'error' }; $errors++; Write-Log ('    warning: ' + $_.Exception.Message) 'warn' }
    }
    $snap['entries'] = @($entries)
    $a['pending'] = $null
    if ($errors -eq 0) { Write-Log '  ok' 'ok' } else { Write-Log ('  ok, with ' + $errors + ' warning(s)') 'warn' }
}

function Invoke-RevertTweak([string]$Id) {
    $snap = $script:State['snapshots'][$Id]
    $name = if ($script:ById.ContainsKey($Id)) { [string]$script:ById[$Id]['name'] } else { $Id }
    Write-Log ('< undo: ' + $name) 'info'
    $errs = 0
    if ($snap) {
        $ops = @(Get-List $snap['ops']); $entries = @(Get-List $snap['entries'])
        for ($i = [Math]::Min($ops.Count, $entries.Count) - 1; $i -ge 0; $i--) {
            if (($entries[$i] -is [hashtable]) -and $entries[$i]['deferred']) { continue }
            try { Invoke-OpRevert $ops[$i] $entries[$i] }
            catch { $errs++; Write-Log ('    warning: ' + $_.Exception.Message) 'warn' }
        }
    }
    Set-Reverted $Id
    if ($errs -eq 0) { Write-Log '  restored' 'ok' } else { Write-Log ('  restored with ' + $errs + ' warning(s)') 'warn' }
}

function Invoke-ApplySettings([string]$Mode, $Summary) {
    $want = Get-DesiredSetting 'defender' $Mode
    $cur = [string]$script:State['defender']['state']
    if ($want -ne $cur) {
        Write-Log ('> Windows Defender: ' + $(if ($want -eq 'removed') { 'remove' } else { 'restore' })) 'info'
        $r = if ($want -eq 'removed') { Remove-Defender } else { Restore-Defender }
        if ($r.Ok) { Write-Log ('  ok: ' + $r.Msg) 'ok'; $Summary['restart'] = $true }
        else { Write-Log ('  x ' + $r.Msg) 'err'; $Summary['failed'] += 'defender'; $Summary['notes'] += $r.Msg }
    }
    elseif (($want -eq 'removed') -and ($cur -eq 'removed')) { Repair-Defender }
    $wantU = Get-DesiredSetting 'updates' $Mode
    $curU = [string]$script:State['updates']['state']
    $days = 90
    if ($script:State['settings']['pause_days']) { $days = [int]$script:State['settings']['pause_days'] }
    elseif ($script:State['updates']['pause_days']) { $days = [int]$script:State['updates']['pause_days'] }
    $changed = ($wantU -ne $curU) -or (($wantU -eq 'paused') -and ($days -ne [int]$script:State['updates']['pause_days']))
    if ($changed) {
        Write-Log ('> Windows Update: ' + $wantU) 'info'
        try { Write-Log ('  ok: ' + (Set-UpdateState $wantU $days)) 'ok' }
        catch { Write-Log ('  x failed: ' + $_.Exception.Message) 'err'; $Summary['failed'] += 'updates' }
    }
}

# $Scope: 'all' (the menu) does everything in one go. The playbook runs two passes: 'system' (as TrustedInstaller, which
# can write protected settings without any helper) and then 'user' (as the logged-in user, for their registry hive and apps).
function Invoke-ApplyMode([string]$Mode, [bool]$Dry = $false, [string]$Scope = 'all') {
    if (@($script:Cat['modes']) -notcontains $Mode) { throw ('unknown mode ' + $Mode) }
    $sel = $script:State['selection']
    # AME checkboxes are pre-checked removal choices. Normal must remain theme-only.
    # wizard_only is cleared when AME finishes; the normal menu always uses include/exclude.
    $include = @(Get-List $sel['include'])
    if ($Mode -eq 'normal') {
        $wizard = @(Get-List $sel['wizard_only'])
        $include = @($include | Where-Object { $wizard -notcontains $_ })
    }
    $plan = Get-Plan $Mode $include $sel['exclude']
    $summary = @{ mode = $Mode; applied = @(); reverted = @(); skipped = @(); failed = @(); restart = $false; notes = @(); dry = $Dry }
    $label = if ($Dry) { ' (preview only, nothing is changed)' } else { '' }
    $passTxt = if ($Scope -eq 'all') { '' } else { ' [' + $Scope + ' pass]' }
    Write-Log ('=== quietOS ' + $Mode + ' mode' + $passTxt + $label + ': ' + $plan.ToApply.Count + ' to apply, ' + $plan.ToRevert.Count + ' to undo ===') 'info'
    if ($Dry) {
        foreach ($id in $plan.ToRevert) { Write-Log ('< would undo: ' + $script:ById[$id]['name']) 'dim' }
        foreach ($id in $plan.ToApply) {
            $why = Get-SkipReason $script:ById[$id]
            Write-Log ('> would apply: ' + $script:ById[$id]['name'] + $(if ($why) { '  (would skip: ' + $why + ')' } else { '' })) 'dim'
        }
        Write-Log ('Defender target: ' + (Get-DesiredSetting 'defender' $Mode) + '   Updates target: ' + (Get-DesiredSetting 'updates' $Mode)) 'dim'
        return $summary
    }
    if ($Scope -eq 'user') {
        $n = 0
        foreach ($t in $script:Tweaks) {
            $id = [string]$t['id']
            if ($script:State['applied'].ContainsKey($id) -and ([string]$script:State['applied'][$id]['pending'] -eq 'user')) {
                Invoke-CompleteTweak $id 'user'
                $n++
                Save-State
            }
        }
        Invoke-AutoRepair 'user'
        Invoke-AppxFinish $plan.Target
        try { [void](Write-InstallSummary) } catch { Write-Log ('summary failed: ' + $_.Exception.Message) 'warn' }
        # Win32 Copilot is separate from AppX: a remaining verified MSI is a failure,
        # but unknown/non-MSI installations only require a logged manual action.
        if ($plan.Target.Contains('copilot_desktop_msi')) {
            $copilot = Get-QCopilotDesktopStatus
            if (@($copilot.Msi).Count -gt 0) {
                Write-Log 'Copilot MSI uninstall entry remains. Uninstall it from Settings > Apps; the playbook continues.' 'warn'
            }
            if (@($copilot.Manual).Count -gt 0) {
                Write-Log ('Copilot Win32: ' + @($copilot.Manual).Count +
                    ' non-MSI installation(s) still present. Uninstall via Settings > Apps; playbook will continue.') 'warn'
            }
        }
        # The menu inherits the actual installed selections, not AME-only staging.
        if ($Mode -eq 'normal') {
            $sel['include'] = @(@(Get-List $sel['include']) | Where-Object { @(Get-List $sel['wizard_only']) -notcontains $_ })
        }
        $sel['wizard_only'] = @()
        Save-State
        Write-Log ('=== user pass done: ' + $n + ' tweak(s) completed ===') 'ok'
        return $summary
    }
    foreach ($id in $plan.Stale) { Set-Reverted $id }
    if (($Scope -eq 'system') -and ($plan.ToRevert.Count -gt 0)) {
        Write-Log ('note: ' + $plan.ToRevert.Count + ' tweak(s) that no longer belong to this mode are left alone here. Undo them from the quietOS menu.') 'warn'
    }
    $n = 0
    $revertList = @()
    if ($Scope -eq 'all') { $revertList = @($plan.ToRevert) }
    $total = $revertList.Count + $plan.ToApply.Count
    foreach ($id in $revertList) {
        $n++; Write-Log ('[' + $n + '/' + $total + ']') 'dim'
        Invoke-RevertTweak $id
        $summary['reverted'] += $id
        if ($script:ById.ContainsKey($id) -and $script:ById[$id]['restart']) { $summary['restart'] = $true }
    }
    foreach ($id in $plan.ToApply) {
        $n++; Write-Log ('[' + $n + '/' + $total + ']') 'dim'
        $r = Invoke-ApplyTweak $id $Scope
        if ($r -eq 'applied') { $summary['applied'] += $id; if ($script:ById[$id]['restart']) { $summary['restart'] = $true } }
        elseif ($r -eq 'skipped') { $summary['skipped'] += $id }
        else { $summary['failed'] += $id }
        Save-State
    }
    Invoke-ApplySettings $Mode $summary
    if ($Scope -eq 'system') { Invoke-AutoRepair 'system' }
    if ($Scope -eq 'all') {
        $appxIds = @($summary['applied'] | Where-Object { @($script:ById[$_]['ops'] | Where-Object { $_['t'] -eq 'appx' }).Count -gt 0 })
        if ($appxIds.Count -gt 0) { Invoke-AppxFinish }
    }
    $script:State['mode'] = $Mode
    Add-Event 'mode' @{ mode = $Mode; applied = $summary['applied'].Count; reverted = $summary['reverted'].Count; scope = $Scope }
    Save-State
    $tag = if ($summary['failed'].Count -eq 0) { 'ok' } else { 'warn' }
    Write-Log ('=== done' + $passTxt + ': ' + $summary['applied'].Count + ' applied, ' + $summary['reverted'].Count + ' undone, ' + $summary['skipped'].Count + ' skipped, ' + $summary['failed'].Count + ' failed ===') $tag
    if ($summary['restart'] -or $script:State['defender']['pending_restart']) { Write-Log 'Restart your PC to finish applying everything.' 'warn' }
    return $summary
}

function Invoke-RevertAll {
    for ($i = $script:Tweaks.Count - 1; $i -ge 0; $i--) {
        $id = [string]$script:Tweaks[$i]['id']
        if ($script:State['applied'].ContainsKey($id)) { Invoke-RevertTweak $id }
    }
    foreach ($id in @($script:State['applied'].Keys)) { Set-Reverted $id }
    if (($script:State['defender']['state'] -eq 'removed') -or $script:State['snapshots']['defender']) { $r = Restore-Defender; Write-Log $r.Msg 'ok' }
    if ($script:State['updates']['state'] -ne 'normal') { [void](Set-UpdateState 'normal' 90) }
    $script:State['mode'] = $null
    Save-State
}

# the wizard records its choices first, then apply-mode runs (same as the Python tool did)
function Invoke-Opt([string]$Kind, [string]$Value) {
    $sel = $script:State['selection']
    $inc = @(Get-List $sel['include']); $exc = @(Get-List $sel['exclude']); $force = @(Get-List $sel['force'])
    switch ($Kind) {
        'wizard-reset' { $inc = @(); $exc = @(); $force = @(); $sel['wizard_only'] = @(); $script:State['settings']['defender'] = $null; $script:State['settings']['updates'] = $null }
        'wizard-keep' { foreach ($id in (Get-List $script:Cat['keep_map'][$Value])) { $exc = @($exc + $id | Select-Object -Unique); $inc = @($inc | Where-Object { $_ -ne $id }) } }
        'remove-mode' {
            foreach ($id in (Get-List $script:Cat['remove_map'][$Value])) {
                $inc = @($inc + $id | Select-Object -Unique)
                $exc = @($exc | Where-Object { $_ -ne $id })
                $sel['wizard_only'] = @(@(Get-List $sel['wizard_only']) + $id | Select-Object -Unique)
            }
        }
        'keep' { foreach ($id in (Get-List $script:Cat['keep_map'][$Value])) { $exc = @($exc + $id | Select-Object -Unique); $inc = @($inc | Where-Object { $_ -ne $id }) } }
        'remove' { foreach ($id in (Get-List $script:Cat['remove_map'][$Value])) { $inc = @($inc + $id | Select-Object -Unique); $exc = @($exc | Where-Object { $_ -ne $id }) } }
        'anticheat' {
            $acIds = @($script:Tweaks | Where-Object { [string]$_['category'] -eq 'Anti-cheat' } | ForEach-Object { [string]$_['id'] })
            if ($Value -eq 'on') { foreach ($id in $acIds) { $inc = @($inc + $id | Select-Object -Unique); $exc = @($exc | Where-Object { $_ -ne $id }) } }
            else { foreach ($id in $acIds) { $inc = @($inc | Where-Object { $_ -ne $id }) } }
        }
        'defender' { $script:State['settings']['defender'] = $Value }
        'updates' { $script:State['settings']['updates'] = $Value }
        'edge-fallback' {
            if (@('on', 'off') -notcontains $Value) { throw 'edge-fallback must be on or off' }
            $script:State['settings']['edge_fallback'] = $Value
        }
        'mitigations' {
            $id = 'mitigations_off'
            if ($Value -eq 'off') { $inc = @($inc + $id | Select-Object -Unique); $exc = @($exc | Where-Object { $_ -ne $id }); $force = @($force + $id | Select-Object -Unique) }
            elseif ($Value -eq 'keep') { $exc = @($exc + $id | Select-Object -Unique); $inc = @($inc | Where-Object { $_ -ne $id }) }
            else { $exc = @($exc | Where-Object { $_ -ne $id }); $inc = @($inc | Where-Object { $_ -ne $id }); $force = @($force | Where-Object { $_ -ne $id }) }
        }
        default { throw ('unknown option kind ' + $Kind) }
    }
    $sel['include'] = @($inc); $sel['exclude'] = @($exc); $sel['force'] = @($force)
    Save-State
    Write-Log ('recorded ' + $Kind + ' = ' + $Value) 'dim'
}

# ------------------------------------------------------------------ after app removal
# Stale Start menu entries (ghost Xbox, Cortana, Skype tiles) are cached by the Start/Search hosts. Stopping them and
# emptying their temporary state makes Windows rebuild the list. Pins and settings are not touched.
function Clear-StartMenuCache {
    foreach ($n in @('StartMenuExperienceHost', 'SearchHost', 'SearchApp', 'ShellExperienceHost')) {
        Get-Process -Name $n -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    }
    $pk = Join-Path $env:LOCALAPPDATA 'Packages'
    foreach ($fam in @('Microsoft.Windows.StartMenuExperienceHost_cw5n1h2txyewy', 'Microsoft.Windows.Search_cw5n1h2txyewy', 'MicrosoftWindows.Client.CBS_cw5n1h2txyewy')) {
        $tmp = Join-Path (Join-Path $pk $fam) 'TempState'
        if (Test-Path $tmp) { Get-ChildItem -Path $tmp -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue }
    }
}

# remove the user's own leftover copies, report anything that is still installed, then refresh the Start menu
function Invoke-AppxFinish($Target = $null) {
    $script:AppxStillInstalled = @()
    $hadAppx = $false
    $gone = 0
    $leftAll = @()
    foreach ($t in $script:Tweaks) {
        $id = [string]$t['id']
        $a = $script:State['applied'][$id]
        if (($null -ne $Target) -and (-not $Target.Contains($id))) { continue }
        if ($a -and $a['skipped']) { continue }
        foreach ($op in @($t['ops'])) {
            if ($op['t'] -ne 'appx') { continue }
            $hadAppx = $true
            try { $r = Op-AppxLeftovers $op; $gone += [int]$r.Gone; $leftAll += @($r.Left) }
            catch { $leftAll += $_.Exception.Message }
        }
    }
    if (-not $hadAppx) { return }
    if ($gone -gt 0) { Write-Log ('Removed ' + $gone + ' more app copy/copies that belonged only to your account.') 'dim' }
    $still = @()
    foreach ($t in $script:Tweaks) {
        $id = [string]$t['id']
        $a = $script:State['applied'][$id]
        if (($null -ne $Target) -and (-not $Target.Contains($id))) { continue }
        if ($a -and $a['skipped']) { continue }
        foreach ($op in @($t['ops'])) {
            if ($op['t'] -ne 'appx') { continue }
            try { $s = Test-OpState $op } catch { $s = 'UNKNOWN - verification failed: ' + $_.Exception.Message }
            if ($s -and ($s -ne 'n/a')) { $still += $s }
        }
    }
    foreach ($e in @($leftAll)) { if ($e) { Write-Log ('    app user-pass error: ' + $e) 'warn' } }
    if (($still.Count -gt 0) -or (@($leftAll | Where-Object { $_ }).Count -gt 0)) {
        Write-Log 'APPS THAT ARE STILL INSTALLED (open the menu, press V, then F to try again):' 'warn'
        foreach ($s in ($still | Select-Object -Unique)) { Write-Log ('    ' + $s) 'warn' }
    }
    else { Write-Log 'All removable apps selected for removal are gone (registered and provisioned).' 'ok' }
    Clear-StartMenuCache
    # A leftover app is reported, never fatal: one stubborn app must not stop the whole installation (0.7 halted on Edge GameAssist).
    $script:AppxStillInstalled = @($still | Select-Object -Unique)
}
