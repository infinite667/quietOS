# quietOS - the menu. Plain console, numbers toggle options, nothing is changed until you press S (or Ctrl+S).

$script:Draft = $null
$script:PageSize = 24

# ------------------------------------------------------------------ input
function Read-Choice([string]$Prompt = 'Type option') {
    Write-Host ''
    Write-Host ($Prompt + ': ') -NoNewline -ForegroundColor Yellow
    try {
        $buf = ''
        while ($true) {
            $k = [Console]::ReadKey($true)
            if ($k.Key -eq 'Enter') { Write-Host ''; return $buf.Trim() }
            if (($k.Key -eq 'S') -and (($k.Modifiers -band [ConsoleModifiers]::Control) -ne 0)) { Write-Host 'S'; return 'S' }
            if ($k.Key -eq 'Backspace') {
                if ($buf.Length -gt 0) { $buf = $buf.Substring(0, $buf.Length - 1); Write-Host "`b `b" -NoNewline }
                continue
            }
            if ([int]$k.KeyChar -ge 32) { $buf += $k.KeyChar; Write-Host $k.KeyChar -NoNewline }
        }
    }
    catch { return ([string](Read-Host)).Trim() }       # redirected input or a host without ReadKey
}
function Wait-Enter { [void](Read-Host 'Press Enter to continue') }
function Confirm-Yes([string]$Question) { return ((Read-Host ($Question + ' [y/N]')) -match '^[yY]') }

# ------------------------------------------------------------------ draft (what you are choosing, not yet saved)
function New-Draft {
    $sel = $script:State['selection']
    $mode = [string]$script:State['mode']
    if (-not $mode) { $mode = [string]$script:Cat['default_mode'] }
    $days = 90
    if ($script:State['settings']['pause_days']) { $days = [int]$script:State['settings']['pause_days'] }
    elseif ($script:State['updates']['pause_days']) { $days = [int]$script:State['updates']['pause_days'] }
    $script:Draft = @{
        mode = $mode; include = @(Get-List $sel['include']); exclude = @(Get-List $sel['exclude'])
        defender = (Get-DesiredSetting 'defender' $mode); updates = (Get-DesiredSetting 'updates' $mode); days = $days
    }
}
function Set-DraftMode([string]$Mode) {
    $d = $script:Draft
    $d['mode'] = $Mode; $d['include'] = @(); $d['exclude'] = @()
    $d['defender'] = [string]$script:Cat['default_settings']['defender'][$Mode]
    $d['updates'] = [string]$script:Cat['default_settings']['updates'][$Mode]
}
function Get-DraftWanted { return (Get-EffectiveIds $script:Draft['mode'] $script:Draft['include'] $script:Draft['exclude']) }
function Switch-DraftTweak([string]$Id) {
    $d = $script:Draft
    $inMode = Test-InMode $script:ById[$Id] $d['mode']
    $inc = @($d['include']); $exc = @($d['exclude'])
    $wanted = (Get-DraftWanted).Contains($Id)
    if (-not $wanted) {
        # the user's last choice wins: switch off any active tweak that conflicts with this one
        foreach ($other in $script:Tweaks) {
            $oid = [string]$other['id']
            if (($oid -ne $Id) -and ((Get-List $other['conflicts']) -contains $Id) -and (Get-DraftWanted).Contains($oid)) {
                $inc = @($inc | Where-Object { $_ -ne $oid })
                if (Test-InMode $other $d['mode']) { $exc = @($exc + $oid | Select-Object -Unique) }
            }
        }
    }
    if ($wanted) { $inc = @($inc | Where-Object { $_ -ne $Id }); if ($inMode) { $exc = @($exc + $Id | Select-Object -Unique) } }
    else { $exc = @($exc | Where-Object { $_ -ne $Id }); if (-not $inMode) { $inc = @($inc + $Id | Select-Object -Unique) } }
    $d['include'] = @($inc); $d['exclude'] = @($exc)
}
function Get-DraftPlan { return (Get-Plan $script:Draft['mode'] $script:Draft['include'] $script:Draft['exclude']) }
function Get-DraftChanges {
    $p = Get-DraftPlan
    $d = $script:Draft
    $defChange = ($d['defender'] -ne [string]$script:State['defender']['state'])
    $updChange = ($d['updates'] -ne [string]$script:State['updates']['state']) -or (($d['updates'] -eq 'paused') -and ([int]$d['days'] -ne [int]$script:State['updates']['pause_days']))
    $modeChange = ($d['mode'] -ne [string]$script:State['mode'])
    return @{ Plan = $p; Defender = $defChange; Updates = $updChange; Mode = $modeChange
        Count = ($p.ToApply.Count + $p.ToRevert.Count + [int]$defChange + [int]$updChange) }
}

# ------------------------------------------------------------------ drawing
function Write-Item([string]$Mark, [string]$Num, [string]$Text, [string]$Note = '', [bool]$Pending = $false) {
    $c = if ($Mark -eq '[X]') { 'Green' } else { 'DarkGray' }
    Write-Host ('   ' + $Mark) -NoNewline -ForegroundColor $c
    Write-Host (' ' + $Num.PadLeft(2) + ' ') -NoNewline -ForegroundColor White
    Write-Host ($(if ($Pending) { '*' } else { ' ' })) -NoNewline -ForegroundColor Yellow
    Write-Host $Text -NoNewline
    if ($Note) { Write-Host ('  ' + $Note) -NoNewline -ForegroundColor DarkGray }
    Write-Host ''
}
# Every screen starts at the top-left of the window. Without this the first screen could open scrolled down (the window is still
# being resized by `mode con` while the first screen is drawn), hiding the mode list until you went back to the menu.
function Reset-View {
    try { [Console]::SetWindowPosition(0, 0) } catch { }
    try { [Console]::SetCursorPosition(0, 0) } catch { }
}
$script:ViewSettled = $false
function Show-Banner {
    if (-not $script:ViewSettled) { Start-Sleep -Milliseconds 400; $script:ViewSettled = $true }     # let the window finish resizing once
    Clear-Host
    Reset-View
    $hw = Get-Hardware
    $d = $script:State['defender']; $u = $script:State['updates']
    $line = '=' * 100
    Write-Host $line -ForegroundColor DarkGray
    Write-Host '  quiet' -NoNewline -ForegroundColor White
    Write-Host 'OS' -NoNewline -ForegroundColor Green
    Write-Host ('  ' + $script:Version + '     The quieter we become, the more we perform.') -ForegroundColor DarkGray
    $mode = if ($script:State['mode']) { [string]$script:State['mode'] } else { 'not applied yet' }
    Write-Host ('  ' + $hw['os'] + '  build ' + $hw['build'] + '   |   applied mode: ' + $mode + '   |   Defender: ' + $d['state'] + '   |   Updates: ' + $u['state']) -ForegroundColor Gray
    Write-Host $line -ForegroundColor DarkGray
    if (Test-SafeMode) { Write-Host '  SAFE MODE: press D to finish the Defender removal, then choose 3 there to leave Safe Mode.' -ForegroundColor Green }
    elseif ($script:State['defender']['needs_safemode']) { Write-Host '  Defender: Windows refused the core change in normal mode. Press D to finish it in Safe Mode.' -ForegroundColor Yellow }
}
function Show-Pending {
    $c = Get-DraftChanges
    Write-Host ''
    if ($c.Count -eq 0) { Write-Host '  No unsaved changes.' -ForegroundColor DarkGray; return }
    Write-Host ('  Unsaved changes: ' + $c.Plan.ToApply.Count + ' to apply, ' + $c.Plan.ToRevert.Count + ' to undo' +
        $(if ($c.Defender) { ', Defender change' } else { '' }) + $(if ($c.Updates) { ', update setting change' } else { '' }) +
        '.   Press S to save and apply, P to preview.') -ForegroundColor Yellow
}

function Get-CategoryList { return @($script:Tweaks | ForEach-Object { [string]$_['category'] } | Sort-Object -Unique) }

function Show-Main {
    Show-Banner
    $d = $script:Draft
    $modes = @($script:Cat['modes'])
    Write-Host ''
    Write-Host "  MODE   (choosing a mode resets the switches below to that mode's defaults)" -ForegroundColor Cyan
    $notes = @{ normal = 'theme and wallpaper only'; optimized = 'privacy, safe app removal, quietOS Power Plan'
        gaming = 'Edge/OneDrive/Outlook/Teams out, Defender removed, updates paused, quietOS Ultra'; extreme = 'Gaming plus aggressive services, removable AI and continuity cleanup' }
    for ($i = 0; $i -lt $modes.Count; $i++) {
        $m = [string]$modes[$i]
        $title = $m.Substring(0, 1).ToUpper() + $m.Substring(1)
        Write-Item $(if ($d['mode'] -eq $m) { '[X]' } else { '[ ]' }) ([string]($i + 1)) ($title.PadRight(10) + $notes[$m]) '' ($d['mode'] -ne [string]$script:State['mode'] -and $d['mode'] -eq $m)
    }
    Write-Host ''
    Write-Host '  WINDOWS DEFENDER   (needs Tamper Protection off; both directions need a restart)' -ForegroundColor Cyan
    Write-Item $(if ($d['defender'] -eq 'removed') { '[X]' } else { '[ ]' }) '5' ('Defender removed   (type 5 to switch; now: ' + $d['defender'] + ')') '' ($d['defender'] -ne [string]$script:State['defender']['state'])
    Write-Host ''
    Write-Host '  WINDOWS UPDATE' -ForegroundColor Cyan
    $upd = @('normal', 'notify', 'paused'); $updText = @('Normal', 'Notify only', 'Paused (page hidden)')
    for ($i = 0; $i -lt 3; $i++) {
        Write-Item $(if ($d['updates'] -eq $upd[$i]) { '[X]' } else { '[ ]' }) ([string](6 + $i)) $updText[$i] '' (($d['updates'] -eq $upd[$i]) -and ($d['updates'] -ne [string]$script:State['updates']['state']))
    }
    Write-Item '[ ]' '9' ('Pause length: ' + $d['days'] + ' days   (type 9 to change)')
    Write-Host ''
    Write-Host '  TWEAKS   ([X] means REMOVE for Bloatware/Xbox apps; untick to keep)' -ForegroundColor Cyan
    $cats = Get-CategoryList
    $wanted = Get-DraftWanted
    for ($i = 0; $i -lt $cats.Count; $i++) {
        $all = @($script:Tweaks | Where-Object { [string]$_['category'] -eq $cats[$i] })
        $on = @($all | Where-Object { $wanted.Contains([string]$_['id']) }).Count
        $pend = @($all | Where-Object { $wanted.Contains([string]$_['id']) -ne $script:State['applied'].ContainsKey([string]$_['id']) }).Count
        Write-Host ('       ' + ([string](20 + $i)).PadLeft(2) + '  ' + $cats[$i].PadRight(24) + ($on.ToString() + ' of ' + $all.Count + ' on')) -NoNewline
        if ($pend -gt 0) { Write-Host ('   (' + $pend + ' unsaved)') -NoNewline -ForegroundColor Yellow }
        Write-Host ''
    }
    Write-Host ''
    Write-Host '  OTHER   ' -NoNewline -ForegroundColor Cyan
    Write-Host 'R restore    V verify    D Defender    A app audit    F modern audit    H hardware    P preview    S save/apply    Q quit' -ForegroundColor White
    Show-Pending
}

function Show-Category([string]$Cat) {
    $items = @($script:Tweaks | Where-Object { [string]$_['category'] -eq $Cat })
    $page = 0
    $pages = [int][math]::Ceiling($items.Count / [double]$script:PageSize)
    $acRows = $null
    while ($true) {
        Show-Banner
        Write-Host ''
        Write-Host ('  ' + $Cat.ToUpper() + '   (page ' + ($page + 1) + ' of ' + $pages + ')   [X] on   * = unsaved change') -ForegroundColor Cyan
        if ($Cat -eq 'Anti-cheat') {
            if ($null -eq $acRows) { Write-Host '  Checking this PC...' -ForegroundColor DarkGray; $acRows = @(Get-AntiCheatStatus) }
            Write-Host '  WHAT THE ANTI-CHEATS CHECK   (read only; BIOS items cannot be changed from Windows)' -ForegroundColor White
            Show-AntiCheatRows $acRows
            Write-Host '  Riot Vanguard Pre-Check: Windows 11 25H2+, Secure Boot, TPM 2.0, IOMMU, VBS, HVCI.   FACEIT: Windows 11, Secure Boot, TPM 2.0, IOMMU, VBS.' -ForegroundColor DarkGray
            Write-Host '  The switches below turn on what Windows can change. While on, they replace the default VBS-off / mitigations-off tweaks.' -ForegroundColor Yellow
        }
        if ($Cat -eq 'Experimental') { Write-Host '  Extreme defaults these ON; in Optimized/Gaming they are optional. App removals require reinstall for undo.' -ForegroundColor Yellow }
        $wanted = Get-DraftWanted
        $start = $page * $script:PageSize
        $end = [math]::Min($start + $script:PageSize, $items.Count) - 1
        for ($i = $start; $i -le $end; $i++) {
            $t = $items[$i]
            $id = [string]$t['id']
            $on = $wanted.Contains($id)
            $pend = ($on -ne $script:State['applied'].ContainsKey($id))
            $name = [string]$t['name']
            if ($name.Length -gt 62) { $name = $name.Substring(0, 59) + '...' }
            $tag = switch ([string]$t['evidence']) { 'documented' { 'doc' } 'claimed' { 'claim' } 'preference' { 'pref' } default { 'reason' } }
            $extra = $tag + $(if ($t['restart']) { ', restart' } else { '' })
            Write-Item $(if ($on) { '[X]' } else { '[ ]' }) ([string]($i + 1)) $name ('(' + $extra + ')') $pend
        }
        Write-Host ''
        Write-Host '  Type a number to switch it on or off.   N next page   P previous page   B back   S save and apply   I info on an item (I 3)' -ForegroundColor DarkGray
        if ($Cat -eq 'Anti-cheat') { Write-Host '  A switch all anti-cheat settings on   R re-check this PC' -ForegroundColor DarkGray }
        Show-Pending
        $c = Read-Choice
        if ($c -match '^\d+$') {
            $n = [int]$c
            if (($n -ge 1) -and ($n -le $items.Count)) { Switch-DraftTweak ([string]$items[$n - 1]['id']) }
        }
        elseif ($c -match '^[iI]\s*(\d+)$') {
            $n = [int]$Matches[1]
            if (($n -ge 1) -and ($n -le $items.Count)) {
                $t = $items[$n - 1]
                Write-Host ''
                Write-Host ('  ' + $t['name']) -ForegroundColor White
                Write-Host ('  ' + $t['desc']) -ForegroundColor Gray
                Write-Host ('  evidence: ' + $t['evidence'] + '   undo: ' + $t['reversible'] + '   source: ' + $t['source']) -ForegroundColor DarkGray
                Wait-Enter
            }
        }
        else {
            switch ($c.ToUpper()) {
                'A' { if ($Cat -eq 'Anti-cheat') { foreach ($it in $items) { $x = [string]$it['id']; if (-not (Get-DraftWanted).Contains($x)) { Switch-DraftTweak $x } } } }
                'R' { if ($Cat -eq 'Anti-cheat') { $acRows = $null } }
                'N' { if ($page -lt ($pages - 1)) { $page++ } }
                'P' { if ($page -gt 0) { $page-- } }
                'B' { return }
                'S' { Invoke-DraftSave }
                'Q' { return }
            }
        }
    }
}

# ------------------------------------------------------------------ save, preview, restore, hardware
function Invoke-DraftSave {
    $c = Get-DraftChanges
    Write-Host ''
    if ($c.Count -eq 0) { Write-Host '  Nothing to save.' -ForegroundColor DarkGray; Wait-Enter; return }
    Write-Host ('  This will apply mode "' + $script:Draft['mode'] + '": ' + $c.Plan.ToApply.Count + ' tweak(s) to apply, ' + $c.Plan.ToRevert.Count + ' to undo.') -ForegroundColor Yellow
    if ($c.Defender) { Write-Host ('  Windows Defender will be ' + $(if ($script:Draft['defender'] -eq 'removed') { 'REMOVED (Tamper Protection must be off)' } else { 'restored' }) + '.') -ForegroundColor Yellow }
    if ($c.Updates) { Write-Host ('  Windows Update will be set to ' + $script:Draft['updates'] + '.') -ForegroundColor Yellow }
    if (-not (Confirm-Yes '  Apply these changes now?')) { return }
    $d = $script:Draft
    $sel = $script:State['selection']
    $sel['include'] = @($d['include']); $sel['exclude'] = @($d['exclude'])
    $modeDef = [string]$script:Cat['default_settings']['defender'][$d['mode']]
    $script:State['settings']['defender'] = $(if ($d['defender'] -ne $modeDef) { $d['defender'] } else { $null })
    $modeUpd = [string]$script:Cat['default_settings']['updates'][$d['mode']]
    $script:State['settings']['updates'] = $(if ($d['updates'] -ne $modeUpd) { $d['updates'] } else { $null })
    $script:State['settings']['pause_days'] = [int]$d['days']
    Save-State
    Write-Host ''
    $summary = Invoke-ApplyMode $d['mode'] $false
    New-Draft
    if ($summary['restart'] -or $script:State['defender']['pending_restart']) {
        if (Confirm-Yes '  Restart now to finish?') { Start-Process 'shutdown.exe' -ArgumentList '/r /t 10'; return }
    }
    Wait-Enter
}

function Invoke-DraftPreview {
    $d = $script:Draft
    $sel = $script:State['selection']
    $saveInc = $sel['include']; $saveExc = $sel['exclude']
    $sel['include'] = @($d['include']); $sel['exclude'] = @($d['exclude'])
    Write-Host ''
    [void](Invoke-ApplyMode $d['mode'] $true)
    $sel['include'] = $saveInc; $sel['exclude'] = $saveExc
    Write-Host ('  Defender would be: ' + $d['defender'] + '   Updates would be: ' + $d['updates'] + ' (' + $d['days'] + ' days)') -ForegroundColor DarkGray
    Wait-Enter
}

function Show-Restore {
    while ($true) {
        Show-Banner
        Write-Host ''
        Write-Host '  RESTORE POINTS   everything quietOS changed, with the original values saved' -ForegroundColor Cyan
        $applied = $script:State['applied']
        if ($applied.Count -eq 0) { Write-Host '   Nothing applied yet.' -ForegroundColor DarkGray }
        else {
            $rows = @($applied.Keys | Sort-Object { [int]$applied[$_]['ts'] } -Descending)
            $shown = 0
            foreach ($id in $rows) {
                if ($shown -ge 40) { Write-Host ('   ... and ' + ($rows.Count - 40) + ' more') -ForegroundColor DarkGray; break }
                $name = if ($script:ById.ContainsKey([string]$id)) { [string]$script:ById[[string]$id]['name'] } else { [string]$id }
                if ($name.Length -gt 64) { $name = $name.Substring(0, 61) + '...' }
                $when = [DateTimeOffset]::FromUnixTimeSeconds([int64]$applied[$id]['ts']).LocalDateTime.ToString('yyyy-MM-dd HH:mm')
                $sk = if ($applied[$id]['skipped']) { '  (skipped: ' + $applied[$id]['skipped'] + ')' } else { '' }
                Write-Host ('   ' + $when + '  ' + $name + $sk)
                $shown++
            }
        }
        Write-Host ''
        Write-Host '  U undo EVERYTHING quietOS changed (asks first)   B back' -ForegroundColor White
        Write-Host '  To undo a single tweak: switch it off on its page and press S.' -ForegroundColor DarkGray
        $c = Read-Choice
        switch ($c.ToUpper()) {
            'B' { return }
            'U' {
                if (Confirm-Yes '  Undo everything, including Defender and update settings?') {
                    Write-Host ''
                    Invoke-RevertAll
                    New-Draft
                    if (Confirm-Yes '  Restart now?') { Start-Process 'shutdown.exe' -ArgumentList '/r /t 10'; return }
                    Wait-Enter
                }
            }
        }
    }
}

function Show-Hardware {
    while ($true) {
        Show-Banner
        $hw = Get-Hardware
        $cpu = $hw['cpu']
        Write-Host ''
        Write-Host '  HARDWARE   (information only; nothing is changed because of it)' -ForegroundColor Cyan
        Write-Host ('   Windows    ' + $hw['os'] + '  build ' + $hw['build'] + '  ' + $hw['edition'])
        Write-Host ('   CPU        ' + $cpu['name'] + '   generation: ' + $(if ($cpu['gen']) { $cpu['gen'] } else { 'unknown' }))
        Write-Host ('   GPU        ' + ((@($hw['gpus'] | ForEach-Object { $_['name'] }) -join ', ')))
        Write-Host ('   Memory     ' + $hw['mem_gb'] + ' GB    ' + $(if ($hw['laptop']) { 'laptop' } else { 'desktop' }) + '   ' + $hw['model'])
        foreach ($dk in @($hw['disks'])) { Write-Host ('   Drive      ' + $dk['name'] + '  (' + $dk['kind'] + ', ' + $dk['gb'] + ' GB)') }
        Write-Host ('   Power plan ' + $hw['plan'])
        Write-Host ''
        Write-Host '  BEFORE AND AFTER   (local only)' -ForegroundColor Cyan
        $rows = Get-MetricsCompare $script:State['baseline'] $script:State['after']
        if ($rows.Count -eq 0) { Write-Host '   No measurements yet. Press M (best after a restart and a few idle minutes).' -ForegroundColor DarkGray }
        else {
            Write-Host ('   ' + ''.PadRight(20) + 'before'.PadLeft(9) + 'after'.PadLeft(9) + 'change'.PadLeft(10))
            foreach ($r in $rows) {
                $col = if ($r[3] -lt 0) { 'Green' } elseif ($r[3] -gt 0) { 'Yellow' } else { 'Gray' }
                Write-Host ('   ' + ([string]$r[0]).PadRight(20) + ([string]$r[1]).PadLeft(9) + ([string]$r[2]).PadLeft(9) + (('{0:+#;-#;0} ({1:+0.#;-0.#;0}%)' -f $r[3], $r[4])).PadLeft(16)) -ForegroundColor $col
            }
        }
        Write-Host ''
        Write-Host '  M measure now   R process report (what is still running)   B back' -ForegroundColor White
        switch ((Read-Choice).ToUpper()) {
            'B' { return }
            'M' { Save-After }
            'R' {
                Write-Host ''
                Write-Host '  Collecting...' -ForegroundColor DarkGray
                $rep = Save-ProcessReport
                $top = @($rep.Lines | Select-Object -First 34)
                foreach ($l in $top) { Write-Host $l }
                Write-Host ''
                Write-Host ('  The full report (every process, and every svchost with its services) is saved here:') -ForegroundColor Cyan
                Write-Host ('  ' + $rep.Path) -ForegroundColor White
                Wait-Enter
            }
        }
    }
}

function Show-Verify {
    Show-Banner
    Write-Host ''
    Write-Host '  VERIFY   comparing what quietOS applied with what is true on this PC right now...' -ForegroundColor Cyan
    $v = Invoke-Verify $false
    Write-Host ''
    foreach ($l in @($v.Lines | Select-Object -First 45)) { Write-Host $l }
    Write-Host ''
    Write-Host ('  Saved: ' + $v.Path) -ForegroundColor DarkGray
    if ($v.Count -gt 0) {
        Write-Host ''
        Write-Host '  F fix them now (re-applies only the parts that are not in place)   B back' -ForegroundColor White
        if ((Read-Choice).ToUpper() -eq 'F') {
            Write-Host ''
            [void](Invoke-Verify $true)
            Wait-Enter
        }
    }
    else { Wait-Enter }
}

function Show-Defender {
    while ($true) {
        Show-Banner
        $d = $script:State['defender']
        Write-Host ''
        Write-Host '  WINDOWS DEFENDER' -ForegroundColor Cyan
        Write-Host ('   Recorded state: ' + $d['state'] + '     Tamper Protection on: ' + (Test-TamperOn) + '     In Safe Mode now: ' + (Test-SafeMode))
        $left = @(Get-DefenderLeftovers)
        if ($left.Count -eq 0) { Write-Host '   Every Defender service is disabled.' -ForegroundColor Green }
        else { foreach ($l in $left) { Write-Host ('   still active: ' + $l) -ForegroundColor Red } }
        Write-Host ''
        Write-Host '   Windows protects the core Defender services (WinDefend, WdFilter, ...) while it runs normally: even an' -ForegroundColor Gray
        Write-Host '   administrator or TrustedInstaller is refused. In Safe Mode that protection is not loaded, so the change works.' -ForegroundColor Gray
        Write-Host '   You only need this once. On Windows 11 build 26100 and newer the component package usually does it at the restart.' -ForegroundColor Gray
        if ($d['needs_safemode']) { Write-Host '   quietOS tried and Windows refused. Use the steps below.' -ForegroundColor Yellow }
        if (Test-SafeMode) { Write-Host '   YOU ARE IN SAFE MODE: choose 2 now, then 3 to leave Safe Mode.' -ForegroundColor Green }
        Write-Host ''
        Write-Host '   1  Restart into Safe Mode now' -ForegroundColor White
        Write-Host '   2  Finish Defender removal   (run this IN Safe Mode)' -ForegroundColor White
        Write-Host '   3  Leave Safe Mode and restart normally' -ForegroundColor White
        Write-Host '   B  back' -ForegroundColor White
        switch ((Read-Choice).ToUpper()) {
            'B' { return }
            '1' {
                Write-Host ''
                if (Test-BitLockerOn) { Write-Host '  BitLocker is on: Windows may ask for your recovery key after this restart. Have it ready.' -ForegroundColor Yellow }
                Write-Host '  After the restart sign in, open quietOS Menu, press D, choose 2, then 3.' -ForegroundColor Gray
                if (Confirm-Yes '  Restart into Safe Mode now?') {
                    if (Set-SafeBoot $true) { Start-Process 'shutdown.exe' -ArgumentList '/r /t 10'; Write-Host '  Restarting in 10 seconds...' -ForegroundColor Green; Wait-Enter }
                    else { Write-Host '  Could not set Safe Mode (bcdedit refused).' -ForegroundColor Red; Wait-Enter }
                }
            }
            '2' {
                Write-Host ''
                $r = Remove-Defender
                if ($r.Ok) { Write-Host ('  ' + $r.Msg) -ForegroundColor Green } else { Write-Host ('  ' + $r.Msg) -ForegroundColor Red }
                if ($r.Ok -and (Test-SafeMode) -and (Confirm-Yes '  Leave Safe Mode and restart now?')) {
                    if (Set-SafeBoot $false) { Start-Process 'shutdown.exe' -ArgumentList '/r /t 10'; Write-Host '  Restarting in 10 seconds...' -ForegroundColor Green }
                    else { Write-Host '  Could not leave Safe Mode automatically. Run: bcdedit /deletevalue {current} safeboot' -ForegroundColor Red }
                }
                Wait-Enter
            }
            '3' {
                Write-Host ''
                if (Confirm-Yes '  Leave Safe Mode and restart now?') {
                    if (Set-SafeBoot $false) { Start-Process 'shutdown.exe' -ArgumentList '/r /t 10'; Write-Host '  Restarting in 10 seconds...' -ForegroundColor Green }
                    else { Write-Host '  Could not change it. Run: bcdedit /deletevalue {current} safeboot' -ForegroundColor Red }
                    Wait-Enter
                }
            }
        }
    }
}

# ------------------------------------------------------------------ main loop
function Start-Menu {
    $script:Interactive = $true
    $script:Quiet = $false
    Write-Host 'Reading your hardware...' -ForegroundColor DarkGray
    [void](Get-Hardware)
    New-Draft
    $cats = Get-CategoryList
    while ($true) {
        Show-Main
        $c = Read-Choice
        if ($c -match '^\d+$') {
            $n = [int]$c
            if (($n -ge 1) -and ($n -le 4)) { Set-DraftMode ([string]@($script:Cat['modes'])[$n - 1]) }
            elseif ($n -eq 5) {
                $script:Draft['defender'] = $(if ($script:Draft['defender'] -eq 'removed') { 'present' } else { 'removed' })
                if (($script:Draft['defender'] -eq 'removed') -and (Test-TamperOn)) {
                    Write-Host ''
                    Write-Host '  Tamper Protection is ON. Turn it off in Windows Security first or the removal will be refused.' -ForegroundColor Yellow
                    Wait-Enter
                }
            }
            elseif (($n -ge 6) -and ($n -le 8)) { $script:Draft['updates'] = @('normal', 'notify', 'paused')[$n - 6] }
            elseif ($n -eq 9) {
                $v = 0
                if ([int]::TryParse((Read-Host '  Pause length in days (7-365)'), [ref]$v)) { $script:Draft['days'] = [Math]::Max(7, [Math]::Min($v, 365)) }
            }
            elseif (($n -ge 20) -and ($n -lt (20 + $cats.Count))) { Show-Category $cats[$n - 20] }
        }
        else {
            switch ($c.ToUpper()) {
                'S' { Invoke-DraftSave }
                'P' { Invoke-DraftPreview }
                'R' { Show-Restore }
                'H' { Show-Hardware }
                'V' { Show-Verify }
                'D' { Show-Defender }
                'F' { $rep = Save-ModernAudit; Write-Host ''; foreach ($line in @($rep.Lines | Select-Object -First 70)) { Write-Host $line }; Write-Host ('  Full audit: ' + $rep.Path) -ForegroundColor Cyan; Wait-Enter }
                'A' { $rep = Save-AppxAudit; Write-Host ''; foreach ($line in @($rep.Lines | Select-Object -First 60)) { Write-Host $line }; Write-Host ('  Full audit: ' + $rep.Path) -ForegroundColor Cyan; Wait-Enter }
                'Q' {
                    if ((Get-DraftChanges).Count -gt 0) { if (-not (Confirm-Yes '  You have unsaved changes. Quit without saving?')) { continue } }
                    return
                }
            }
        }
    }
}
