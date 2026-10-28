# quietOS - state and snapshots. Stored under ProgramData\quietOS\.state (hidden, admin/SYSTEM only).
# It holds only what quietOS changed: which tweaks are applied and the original value of everything it touched.
# The menu lists all of it under "Restore points", so it is quiet but not secret.

function New-DefaultState {
    return @{
        version   = 1
        mode      = $null
        selection = @{ include = @(); exclude = @(); force = @(); wizard_only = @() }
        settings  = @{ defender = $null; updates = $null }
        applied   = @{}
        stale_provisioned = @{}
        snapshots = @{}
        defender  = @{ state = 'present'; method = $null; pending_restart = $false; ts = 0 }
        updates   = @{ state = 'normal'; pause_days = 90; paused_until = $null; window_until = $null; drivers_off = $false }
        baseline  = $null
        after     = $null
        history   = @()
    }
}

function Merge-State($Base, $New) {
    foreach ($k in @($New.Keys)) {
        if (($k -eq 'applied') -or ($k -eq 'snapshots')) { $Base[$k] = $New[$k]; continue }
        if (($New[$k] -is [hashtable]) -and ($Base[$k] -is [hashtable])) { Merge-State $Base[$k] $New[$k] }
        else { $Base[$k] = $New[$k] }
    }
}

function Initialize-Quiet {
    $script:Data = if ($env:QUIETOS_DATA) { $env:QUIETOS_DATA } else { Join-Path $env:ProgramData 'quietOS' }
    $script:StateDir = Join-Path $script:Data '.state'
    $script:StateFile = Join-Path $script:StateDir 'state.json'
    $script:LogDir = Join-Path $script:Data 'logs'
    $script:Tmp = Join-Path $script:Data 'tmp'
    foreach ($d in @($script:Data, $script:StateDir, $script:LogDir, $script:Tmp)) {
        if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d -Force | Out-Null }
    }
    $script:LogFile = Join-Path $script:LogDir ('quietos-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
    $json = Get-Content -Path (Join-Path $script:Root 'data\catalog.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $script:Cat = ConvertTo-Hash $json
    $script:Version = [string]$script:Cat['version']
    $script:Tweaks = @($script:Cat['tweaks'])
    $script:ById = @{}
    foreach ($t in $script:Tweaks) { $script:ById[$t['id']] = $t }
    Import-State
}

function Import-State {
    $script:State = New-DefaultState
    if (Test-Path $script:StateFile) {
        try {
            $raw = Get-Content -Path $script:StateFile -Raw -Encoding UTF8 | ConvertFrom-Json
            Merge-State $script:State (ConvertTo-Hash $raw)
        }
        catch { Write-Log ('could not read the saved state, starting fresh: ' + $_.Exception.Message) 'warn' }
    }
    if (-not ($script:State['stale_provisioned'] -is [hashtable])) { $script:State['stale_provisioned'] = @{} }
    foreach ($k in @('include', 'exclude', 'force', 'wizard_only')) { $script:State['selection'][$k] = @(Get-List $script:State['selection'][$k]) }
}

function Protect-StateDir {
    if ($script:Protected) { return }
    $script:Protected = $true
    [void](Invoke-Native 'attrib.exe' @('+h', '+s', $script:StateDir))
    [void](Invoke-Native 'icacls.exe' @($script:StateDir, '/inheritance:r', '/grant:r', '*S-1-5-32-544:(OI)(CI)F', '*S-1-5-18:(OI)(CI)F'))
}

function Save-State {
    $json = $script:State | ConvertTo-Json -Depth 30 -Compress
    $tmp = $script:StateFile + '.tmp'
    [IO.File]::WriteAllText($tmp, $json, (New-Object System.Text.UTF8Encoding($false)))
    Move-Item -Path $tmp -Destination $script:StateFile -Force
    Protect-StateDir
}

function Add-Event([string]$What, [hashtable]$Extra = @{}) {
    $e = @{ ts = (Get-UnixTime); event = $What }
    foreach ($k in $Extra.Keys) { $e[$k] = $Extra[$k] }
    $h = @(Get-List $script:State['history']) + @($e)
    if ($h.Count -gt 200) { $h = $h[($h.Count - 200)..($h.Count - 1)] }
    $script:State['history'] = $h
}

function Get-UnixTime { return [int][DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }
