# quietOS Edge removal (1.0.1). Microsoft's own, signed, locally installed binaries only.
# No downloads, no prompts, no third-party executables, no forced deletion of Edge files.
#
#  1. Stop Edge and its updater (processes, services, scheduled tasks). WebView2 is left alone: other programs use it.
#  2. Run Edge's installed, Microsoft-signed setup.exe with --uninstall (after setting the updater's AllowUninstall switch).
#  3. If Microsoft answers exit code 93 ("not allowed"), Windows is treating Edge as a protected component in this region
#     (outside the EEA). Windows keeps that decision in C:\Windows\System32\IntegratedServicesRegionPolicySet.json. quietOS
#     makes a backup, switches the policy "Edge is uninstallable" on for your device region, checks that the file is still
#     valid JSON, and runs Microsoft's setup again. The original file is put back once Edge is gone.
#  4. Remove Edge's startup entries, check the result, and exit non-zero if Edge is still there.
#
# Exit code 532 from Microsoft's setup means "restart needed"; that is reported as success-pending.
param()
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'

function Say([string]$m) { Write-Host ('quietOS Edge: ' + $m) }

function Get-EdgeExes {
    $found = @()
    foreach ($root in @(${env:ProgramFiles(x86)}, $env:ProgramFiles)) {
        if (-not $root) { continue }
        $exe = Join-Path $root 'Microsoft\Edge\Application\msedge.exe'
        if (Test-Path -LiteralPath $exe) { $found += $exe }
    }
    return @($found)
}

function Write-ProtectedFile([string]$Path, [string]$Content) {
    $enc = New-Object System.Text.UTF8Encoding($false)
    try { [IO.File]::WriteAllText($Path, $Content, $enc); return $true } catch { }
    try {
        # not running as TrustedInstaller: take ownership as administrator, write, then give the file back
        & takeown.exe /f $Path 2>&1 | Out-Null
        & icacls.exe $Path /grant '*S-1-5-32-544:F' 2>&1 | Out-Null
        [IO.File]::WriteAllText($Path, $Content, $enc)
        & icacls.exe $Path /setowner 'NT SERVICE\TrustedInstaller' 2>&1 | Out-Null
        & icacls.exe $Path /remove:g '*S-1-5-32-544' 2>&1 | Out-Null
        return $true
    }
    catch { Say ('could not write ' + $Path + ': ' + $_.Exception.Message); return $false }
}

function Get-DeviceRegion {
    foreach ($p in @('Registry::HKEY_USERS\.DEFAULT\Control Panel\International\Geo', 'HKCU:\Control Panel\International\Geo')) {
        try { $n = [string](Get-ItemProperty -Path $p -ErrorAction Stop).Name; if ($n) { return $n } } catch { }
    }
    return 'US'
}

# the bounds of the JSON object that contains a given position (brace matching; the file has no braces inside its strings)
function Get-JsonObjectBounds([string]$Text, [int]$Index) {
    $depth = 0; $start = -1
    for ($i = $Index; $i -ge 0; $i--) {
        $c = [string]$Text[$i]
        if ($c -eq '}') { $depth++ }
        elseif ($c -eq '{') { if ($depth -eq 0) { $start = $i; break } else { $depth-- } }
    }
    if ($start -lt 0) { return $null }
    $depth = 0; $end = -1
    for ($i = $start; $i -lt $Text.Length; $i++) {
        $c = [string]$Text[$i]
        if ($c -eq '{') { $depth++ }
        elseif ($c -eq '}') { $depth--; if ($depth -eq 0) { $end = $i; break } }
    }
    if ($end -lt 0) { return $null }
    return @($start, $end)
}

$script:RegionFile = Join-Path $env:windir 'System32\IntegratedServicesRegionPolicySet.json'
$script:RegionBackup = Join-Path (Join-Path $env:ProgramData 'quietOS') 'IntegratedServicesRegionPolicySet.json.bak'

function Enable-EdgeUninstallRegion {
    $file = $script:RegionFile
    if (-not (Test-Path -LiteralPath $file)) { Say 'the region policy file does not exist on this Windows; nothing to change.'; return $false }
    $region = Get-DeviceRegion
    $text = [IO.File]::ReadAllText($file)
    $idx = $text.IndexOf('Edge is uninstallable', [StringComparison]::OrdinalIgnoreCase)
    if ($idx -lt 0) { Say 'the policy "Edge is uninstallable" is not in the region file (this Windows build is laid out differently); not changing it.'; return $false }
    $b = Get-JsonObjectBounds $text $idx
    if ($null -eq $b) { Say 'could not find the boundaries of the Edge policy in the region file; not changing it.'; return $false }
    $block = $text.Substring($b[0], $b[1] - $b[0] + 1)
    $new = [regex]::Replace($block, '("defaultState"\s*:\s*)"disabled"', '$1"enabled"')
    if ($new -notmatch ('"' + [regex]::Escape($region) + '"')) {
        $m = [regex]::Match($new, '("enabled"\s*:\s*\[)')
        if ($m.Success) { $new = $new.Insert($m.Index + $m.Length, ' "' + $region + '",') }
    }
    if ($new -eq $block) { Say ('the Edge policy already allows region ' + $region + '.'); return $true }
    $full = $text.Substring(0, $b[0]) + $new + $text.Substring($b[1] + 1)
    try { $null = ($full | ConvertFrom-Json) } catch { Say 'the changed region file would not be valid JSON; leaving the original untouched.'; return $false }
    try {
        New-Item -ItemType Directory -Path (Split-Path $script:RegionBackup) -Force | Out-Null
        if (-not (Test-Path -LiteralPath $script:RegionBackup)) { Copy-Item -LiteralPath $file -Destination $script:RegionBackup -Force }
    }
    catch { Say ('could not make a backup of the region file, so not changing it: ' + $_.Exception.Message); return $false }
    if (Write-ProtectedFile $file $full) { Say ('enabled "Edge is uninstallable" for region ' + $region + ' (backup: ' + $script:RegionBackup + ')'); return $true }
    return $false
}

function Restore-EdgeRegionPolicy {
    if (-not (Test-Path -LiteralPath $script:RegionBackup)) { return }
    try {
        $orig = [IO.File]::ReadAllText($script:RegionBackup)
        if (Write-ProtectedFile $script:RegionFile $orig) { Say 'put the original region policy file back.' }
    }
    catch { Say ('could not restore the region file: ' + $_.Exception.Message) }
}

function Get-EdgeSetup {
    $setups = @()
    foreach ($root in @(${env:ProgramFiles(x86)}, $env:ProgramFiles)) {
        if (-not $root) { continue }
        $app = Join-Path $root 'Microsoft\Edge\Application'
        if (-not (Test-Path -LiteralPath $app)) { continue }
        foreach ($d in @(Get-ChildItem -LiteralPath $app -Directory -ErrorAction SilentlyContinue)) {
            $s = Join-Path $d.FullName 'Installer\setup.exe'
            if (Test-Path -LiteralPath $s) { $setups += $s }
        }
    }
    if ($setups.Count -eq 0) { return $null }
    return [string]($setups | Sort-Object -Descending | Select-Object -First 1)
}

# -> Microsoft setup's exit code, or $null when it could not be run
function Invoke-EdgeSetup {
    $setup = Get-EdgeSetup
    if (-not $setup) { Say 'Edge is installed but its setup.exe was not found, so it cannot be uninstalled from here.'; return $null }
    $sig = Get-AuthenticodeSignature -FilePath $setup
    if (($sig.Status -ne 'Valid') -or ([string]$sig.SignerCertificate.Subject -notmatch 'Microsoft Corporation')) {
        Say ('setup.exe is not validly signed by Microsoft (' + $sig.Status + '); not running it: ' + $setup)
        return $null
    }
    Say ('running Microsoft setup: ' + $setup)
    try {
        $p = Start-Process -FilePath $setup -ArgumentList '--uninstall --system-level --verbose-logging --force-uninstall' -PassThru -WindowStyle Hidden -ErrorAction Stop
        $null = $p.Handle      # keeps the exit code readable after a PassThru start
        if (-not $p.WaitForExit(300000)) { Say 'setup.exe did not finish within 5 minutes; stopping it.'; try { $p.Kill() } catch { }; return $null }
        Say ('setup.exe finished with exit code ' + $p.ExitCode)
        return [int]$p.ExitCode
    }
    catch { Say ('could not run setup.exe: ' + $_.Exception.Message); return $null }
}

# ---- 1. stop Edge and its updater
foreach ($n in @('msedge', 'MicrosoftEdgeUpdate', 'MicrosoftEdgeUpdateBroker', 'MicrosoftEdgeUpdateCore', 'identity_helper', 'msedge_pwa_launcher', 'pwahelper')) {
    Get-Process -Name $n -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}
foreach ($s in @('edgeupdate', 'edgeupdatem', 'MicrosoftEdgeElevationService')) {
    $svc = Get-Service -Name $s -ErrorAction SilentlyContinue
    if ($svc) {
        try { Stop-Service -Name $s -Force -ErrorAction Stop; Say ('stopped service ' + $s) } catch { Say ('could not stop service ' + $s + ': ' + $_.Exception.Message) }
    }
}
try {
    foreach ($t in @(Get-ScheduledTask -TaskName 'MicrosoftEdgeUpdate*' -ErrorAction SilentlyContinue)) {
        Disable-ScheduledTask -InputObject $t -ErrorAction SilentlyContinue | Out-Null
        Say ('disabled scheduled task ' + $t.TaskName)
    }
}
catch { Say ('scheduled tasks: ' + $_.Exception.Message) }

# ---- 2 and 3. uninstall with Microsoft's own setup.exe; allow it for this region if Microsoft says "not allowed"
$restartNeeded = $false
if (@(Get-EdgeExes).Count -eq 0) {
    Say 'Edge is not installed (no msedge.exe found). Nothing to uninstall.'
}
else {
    foreach ($view in @('Registry64', 'Registry32')) {
        try {
            $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine, [Microsoft.Win32.RegistryView]::$view)
            $k = $base.CreateSubKey('SOFTWARE\Microsoft\EdgeUpdateDev')
            $k.SetValue('AllowUninstall', 1, [Microsoft.Win32.RegistryValueKind]::DWord)
            $k.Close(); $base.Close()
        }
        catch { Say ('could not set AllowUninstall (' + $view + '): ' + $_.Exception.Message) }
    }
    $code = Invoke-EdgeSetup
    if ($code -eq 532) { $restartNeeded = $true }
    elseif (@(Get-EdgeExes).Count -gt 0) {
        if ($code -eq 93) { Say 'exit code 93 means Microsoft does not allow removing Edge in this region. Allowing it for this PC and trying once more.' }
        if (Enable-EdgeUninstallRegion) {
            Start-Sleep -Seconds 3
            Get-Process -Name 'msedge' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
            $code = Invoke-EdgeSetup
            if ($code -eq 532) { $restartNeeded = $true }
        }
    }
}

# ---- 4. startup entries
foreach ($hive in @('HKLM:', 'HKCU:')) {
    foreach ($sub in @('SOFTWARE\Microsoft\Windows\CurrentVersion\Run', 'SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run')) {
        $key = $hive + '\' + $sub
        if (-not (Test-Path $key)) { continue }
        $props = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        if ($null -eq $props) { continue }
        foreach ($name in @($props.PSObject.Properties.Name | Where-Object { $_ -like 'MicrosoftEdge*' })) {
            try { Remove-ItemProperty -Path $key -Name $name -ErrorAction Stop; Say ('removed startup entry ' + $name) } catch { }
        }
    }
}

# ---- verify
Start-Sleep -Seconds 2
$after = @(Get-EdgeExes)
if ($after.Count -eq 0) {
    Restore-EdgeRegionPolicy
    Say 'Edge is gone.'
    exit 0
}
if ($restartNeeded) {
    Say 'Microsoft setup asked for a restart to finish removing Edge. It will be gone after the next restart.'
    exit 0
}
Say ('STILL INSTALLED: ' + ($after -join ', '))
Say 'The region policy was left enabled so a retry (menu V, then F) or a restart can finish it. See the exit code above.'
exit 3
