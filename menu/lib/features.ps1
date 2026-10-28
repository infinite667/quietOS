# quietOS - features: power plans, theme, NVIDIA profile, component packages, Defender, Windows Update control.

# ================================================================== power plans
$script:QuietGuid = '7a1c6b20-71e7-4a00-8000-717e70000001'
$script:UltraGuid = '7a1c6b20-71e7-4a00-8000-717e70000002'
$script:HighPerf = '8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c'
$script:Ultimate = 'e9a42b02-d5df-448d-aa00-03f14749eb61'
$script:Balanced = '381b4222-f694-41f0-9685-ff5bb260df2e'
$script:SubDisk = '0012ee47-9041-4b5d-9b77-535fba8b1442'
$script:SubUsb = '2a737441-1930-4402-8d77-b2bebba308a3'
$script:SubPcie = '501a4d13-42af-4429-9fd1-a8218c268e20'
$script:SubCpu = '54533251-82be-4824-96c1-47b60b740d00'
$script:SubDisplay = '7516b95f-f776-4464-8c53-06167f40cc99'

# sub-group, setting, AC value
$script:QuietAc = @(
    , @($script:SubUsb, '48e6b7a6-50f5-4782-a5d4-53bb8f07e226', 0)
    , @($script:SubUsb, 'd4e98f31-5ffe-4ce1-be31-1b38b384c009', 0)
    , @($script:SubDisk, 'd3d55efd-c1ff-424e-9dc3-441be7833010', 0)
    , @($script:SubDisk, 'd639518a-e56d-4345-8af2-b9f32fb26109', 0)
)
$script:UltraAc = $script:QuietAc + @(
    , @($script:SubPcie, 'ee12f906-d277-404b-b6da-e5fa1a576df5', 0)
    , @($script:SubDisk, '6738e2c4-e8a5-4a42-b16a-e040e769756e', 0)
    , @($script:SubDisk, 'fc7372b6-ab2d-43ee-8797-15e9841f2cca', 0)
    , @($script:SubUsb, '0853a681-27c8-4100-a2fd-82013e970683', 0)
    , @($script:SubDisplay, '3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e', 0)
    , @($script:SubCpu, '893dee8e-2bef-41e0-89c6-b55d0929964c', 100)
    , @($script:SubCpu, 'bc5038f7-23e0-4960-96da-33abaf5935ec', 100)
    , @($script:SubCpu, '0cc5b647-c1df-4637-891a-dec35c318583', 100)
    , @($script:SubCpu, '3b04d4fd-1cc7-4f23-ab1c-d1337819c4bb', 0)
)

function Get-ActivePlanGuid {
    $r = Invoke-Native 'powercfg.exe' @('/getactivescheme')
    if ($r.Out -match '[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}') { return $Matches[0].ToLower() }
    return $null
}

function Set-QuietPlan([string]$Plan, [bool]$Laptop) {
    $guid = if ($Plan -eq 'quiet') { $script:QuietGuid } else { $script:UltraGuid }
    $name = if ($Plan -eq 'quiet') { 'quietOS Power Plan' } else { 'quietOS Ultra' }
    $desc = if ($Plan -eq 'quiet') { 'The high-performance power plan of quietOS.' } else { 'The ultimate performance a Windows device can deliver.' }
    $list = Invoke-Native 'powercfg.exe' @('/list')
    if ($list.Out -notmatch $guid) {
        $made = $false
        if ($Plan -eq 'quiet') {
            foreach ($b in @($script:HighPerf, $script:Ultimate, $script:Balanced)) {
                $r = Invoke-Native 'powercfg.exe' @('/duplicatescheme', $b, $guid)
                if ($r.Code -eq 0) { $made = $true; break }
            }
        }
        else {
            if (-not $Laptop) {
                $r = Invoke-Native 'powercfg.exe' @('/import', (Join-Path $script:Res 'power\quietOS-Ultra.pow'), $guid)
                if ($r.Code -eq 0) { $made = $true }
            }
            foreach ($b in @($script:Ultimate, $script:HighPerf)) {
                if ($made) { break }
                $r = Invoke-Native 'powercfg.exe' @('/duplicatescheme', $b, $guid)
                if ($r.Code -eq 0) { $made = $true }
            }
        }
        if (-not $made) { throw 'could not create the power plan' }
    }
    [void](Invoke-Native 'powercfg.exe' @('/changename', $guid, $name, $desc))
    $rows = if ($Plan -eq 'quiet') { $script:QuietAc } else { $script:UltraAc }
    foreach ($row in $rows) { [void](Invoke-Native 'powercfg.exe' @('/setacvalueindex', $guid, [string]$row[0], [string]$row[1], [string]$row[2])) }
    $r = Invoke-Native 'powercfg.exe' @('/setactive', $guid)
    if ($r.Code -ne 0) { throw ('powercfg /setactive failed: ' + $r.Out) }
}

function Op-PowerApply($op) {
    $prev = Get-ActivePlanGuid
    $hw = Get-Hardware
    Set-QuietPlan $op['plan'] ([bool]$hw['laptop'])
    if (($op['plan'] -eq 'ultra') -and $hw['laptop']) { Write-Log '    laptop detected: Ultra uses AC-only overrides, battery behaviour is unchanged' 'dim' }
    return @{ previous = $prev; plan = $op['plan'] }
}
function Op-PowerRevert($op, $snap) {
    $guid = if ($snap['plan'] -eq 'quiet') { $script:QuietGuid } else { $script:UltraGuid }
    $prev = [string]$snap['previous']
    if ((-not $prev) -or ($prev -eq $script:QuietGuid) -or ($prev -eq $script:UltraGuid)) { $prev = $script:Balanced }
    [void](Invoke-Native 'powercfg.exe' @('/setactive', $prev))
    [void](Invoke-Native 'powercfg.exe' @('/delete', $guid))
}

# ================================================================== theme and wallpaper
$script:ThemeTemplate = @'
[Theme]
DisplayName=quietOS
ThemeId={8E1B3F7A-71E7-4A00-8000-717E70000003}
[Control Panel\Desktop]
Wallpaper={wallpaper}
Pattern=
MultimonBackgrounds=0
PicturePosition=4
WindowsSpotlight=0
[VisualStyles]
Path=%windir%\resources\themes\Aero\Aero.msstyles
ColorStyle=NormalColor
Size=NormalSize
SystemMode=Dark
AppMode=Dark
VisualStyleVersion=10
[MasterThemeSelector]
MTSM=RJSPBS
'@

function Get-WinDir { if ($env:QUIETOS_WINDIR) { return $env:QUIETOS_WINDIR } return $env:SystemRoot }

function Update-Desktop([string]$Wallpaper) {
    if ($env:QUIETOS_NO_REFRESH) { return }
    try {
        if (-not ('QuietOS.Native' -as [type])) {
            Add-Type -Namespace QuietOS -Name Native -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode, SetLastError = true)]
public static extern bool SystemParametersInfo(int uAction, int uParam, string lpvParam, int fuWinIni);
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode, SetLastError = true)]
public static extern System.IntPtr SendMessageTimeout(System.IntPtr hWnd, uint Msg, System.UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out System.UIntPtr lpdwResult);
'@
        }
        [void][QuietOS.Native]::SystemParametersInfo(20, 0, $Wallpaper, 3)
        $res = [UIntPtr]::Zero
        [void][QuietOS.Native]::SendMessageTimeout([IntPtr]0xFFFF, 26, [UIntPtr]::Zero, 'ImmersiveColorSet', 2, 5000, [ref]$res)
    }
    catch { }
}

$script:ThemesKey = 'HKCU\Software\Microsoft\Windows\CurrentVersion\Themes'
function Op-ThemeApply($op) {
    $cur = Get-RegValue 'HKCU\Control Panel\Desktop' 'Wallpaper'
    $curTheme = Get-RegValue $script:ThemesKey 'CurrentTheme'
    $snap = @{ prev_wallpaper = $(if ($cur) { [string]$cur.Data } else { $null }); prev_theme = $(if ($curTheme) { [string]$curTheme.Data } else { $null }) }
    $win = Get-WinDir
    $dstDir = Join-Path $win 'Web\Wallpaper\quietOS'
    New-Item -ItemType Directory -Path $dstDir -Force | Out-Null
    $dst = Join-Path $dstDir 'quietOS.png'
    Copy-Item -Path (Join-Path $script:Res 'theme\quietOS.png') -Destination $dst -Force
    $themeDir = Join-Path $win 'Resources\Themes'
    New-Item -ItemType Directory -Path $themeDir -Force | Out-Null
    $themeFile = Join-Path $themeDir 'quietOS.theme'
    # Same method as ReviOS: start from Windows' own dark.theme and only change the wallpaper. No accent colour is forced,
    # so the taskbar and Start keep Windows' standard dark look.
    $base = Join-Path $themeDir 'dark.theme'
    if (Test-Path $base) {
        $lines = @(Get-Content -Path $base | ForEach-Object {
                if ($_ -match '^Wallpaper=') { 'Wallpaper=' + $dst }
                elseif ($_ -match '^DisplayName=') { 'DisplayName=quietOS' }
                elseif ($_ -match '^ThemeId=') { 'ThemeId={8E1B3F7A-71E7-4A00-8000-717E70000003}' }
                else { $_ }
            })
        Set-Content -Path $themeFile -Value $lines -Encoding Unicode
    }
    else {
        Set-Content -Path $themeFile -Value $script:ThemeTemplate.Replace('{wallpaper}', $dst) -Encoding Unicode
    }
    Set-RegValueDirect 'HKCU\Control Panel\Desktop' 'Wallpaper' 'REG_SZ' $dst
    Set-RegValueDirect $script:ThemesKey 'CurrentTheme' 'REG_SZ' $themeFile
    if (-not $env:QUIETOS_NO_REFRESH) {
        # applying the .theme file is what makes Windows switch the whole look; it opens Settings for a moment
        try {
            Start-Process -FilePath $themeFile
            Start-Sleep -Seconds 4
            Get-Process -Name 'SystemSettings' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        }
        catch { }
    }
    # A theme activation may overwrite Personalize values that were written earlier.
    # Re-assert the selected dark system AND app modes in the real interactive user's HKCU.
    if ((Get-Build) -ge 22000) {
        $personalize = 'HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
        foreach ($property in @('SystemUsesLightTheme', 'AppsUseLightTheme', 'ColorPrevalence')) {
            try { Set-RegValueDirect $personalize $property 'REG_DWORD' 0 }
            catch { Write-Log ('    Windows 11 dark-mode refresh: ' + $property + ': ' + $_.Exception.Message) 'warn' }
        }
        # Disable translucent taskbar blending where light wallpaper can make it appear white.
        # This value is also snapshotted as part of the normal theme operation below.
        try { Set-RegValueDirect $personalize 'EnableTransparency' 'REG_DWORD' 0 }
        catch { Write-Log ('    Windows 11 transparency setting: ' + $_.Exception.Message) 'warn' }
        Write-Log '    Windows 11: reasserted dark system/taskbar colours after applying theme' 'dim'
    }
    Update-Desktop $dst
    return $snap
}
function Op-ThemeRevert($op, $snap) {
    $prev = [string]$snap['prev_wallpaper']
    if ($snap['prev_wallpaper']) { Set-RegValueDirect 'HKCU\Control Panel\Desktop' 'Wallpaper' 'REG_SZ' $prev }
    if ($snap['prev_theme']) {
        Set-RegValueDirect $script:ThemesKey 'CurrentTheme' 'REG_SZ' ([string]$snap['prev_theme'])
        if ((-not $env:QUIETOS_NO_REFRESH) -and (Test-Path ([string]$snap['prev_theme']))) {
            try {
                Start-Process -FilePath ([string]$snap['prev_theme'])
                Start-Sleep -Seconds 4
                Get-Process -Name 'SystemSettings' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
            }
            catch { }
        }
    }
    else { [void](Remove-RegValueDirect $script:ThemesKey 'CurrentTheme') }
    Update-Desktop $prev
}

# ================================================================== NVIDIA profile (NVIDIA Profile Inspector, MIT)
function Get-PiDir { return (Join-Path $script:Res 'nvidia\pi') }
function Test-Pi { return (Test-Path (Join-Path (Get-PiDir) 'nvidiaProfileInspector.exe')) }

# Downloads the tool only with the user's consent (menu). The playbook never downloads it automatically.
function Install-ProfileInspector {
    if (-not $script:Interactive) { return $false }
    Write-Host ''
    Write-Host 'The NVIDIA profile needs NVIDIA Profile Inspector (open source, MIT licence).' -ForegroundColor Yellow
    Write-Host 'It is downloaded from github.com/Orbmu2k/nvidiaProfileInspector (release 2.4.0.31).' -ForegroundColor Yellow
    $a = Read-Host 'Download it now? [y/N]'
    if ($a -notmatch '^[yY]') { return $false }
    try {
        $zip = Join-Path $script:Tmp 'nvidiaProfileInspector.zip'
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri 'https://github.com/Orbmu2k/nvidiaProfileInspector/releases/download/2.4.0.31/nvidiaProfileInspector.zip' -OutFile $zip -UseBasicParsing
        Write-Log ('  downloaded, SHA256 ' + (Get-FileHash $zip -Algorithm SHA256).Hash) 'dim'
        $dir = Get-PiDir
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        Expand-Archive -Path $zip -DestinationPath $dir -Force
        $exe = Get-ChildItem $dir -Recurse -Filter 'nvidiaProfileInspector.exe' | Select-Object -First 1
        if ($exe -and ($exe.DirectoryName -ne $dir)) { Copy-Item -Path (Join-Path $exe.DirectoryName '*') -Destination $dir -Recurse -Force }
        Remove-Item $zip -Force -ErrorAction SilentlyContinue
        return (Test-Pi)
    }
    catch { Write-Log ('  could not download it: ' + $_.Exception.Message) 'warn'; return $false }
}

function Copy-PiWork {
    $work = Join-Path $script:Tmp ('nvpi-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
    Copy-Item -Path (Get-PiDir) -Destination $work -Recurse -Force
    return $work
}
function Import-Nip([string]$Nip) {
    $work = Copy-PiWork
    try {
        $p = Start-Process -FilePath (Join-Path $work 'nvidiaProfileInspector.exe') -ArgumentList @('-silentImport', ('"' + $Nip + '"')) -Wait -PassThru -WindowStyle Hidden
        return [int]$p.ExitCode
    }
    finally { Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue }
}
function Op-NvidiaApply($op) {
    if (-not (Test-Pi)) {
        if (-not (Install-ProfileInspector)) { throw 'NVIDIA Profile Inspector is not installed. Open the quietOS menu, switch the NVIDIA profile on and apply to download it.' }
    }
    $snap = @{}
    $work = Copy-PiWork
    try {
        $p = Start-Process -FilePath (Join-Path $work 'nvidiaProfileInspector.exe') -ArgumentList @('-exportCustomized') -Wait -PassThru -WindowStyle Hidden
        $made = @(Get-ChildItem $work -Filter '*.nip' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime)
        if ($made.Count -gt 0) {
            $before = Join-Path $script:StateDir 'nvidia-before.nip'
            Copy-Item -Path $made[-1].FullName -Destination $before -Force
            $snap['before'] = $before
        }
    }
    finally { Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue }
    $code = Import-Nip (Join-Path $script:Res 'nvidia\quietOS.nip')
    if ($code -ne 0) { throw ('Profile Inspector exited with ' + $code) }
    return $snap
}
function Op-NvidiaRevert($op, $snap) {
    if ($snap['before'] -and (Test-Path $snap['before'])) {
        $code = Import-Nip $snap['before']
        if ($code -ne 0) { throw ('could not re-import the previous NVIDIA profile (exit ' + $code + ')') }
    }
    else { Write-Log '    No earlier NVIDIA settings were customised. To reset fully: NVIDIA Control Panel > Manage 3D settings > Restore.' 'warn' }
}

# ================================================================== component packages (Atlas NoDefender / NoTelemetry, GPLv3)
function Get-CabPath([string]$Name) {
    $d = Join-Path $script:Res 'packages'
    if (-not (Test-Path $d)) { return $null }
    $f = Get-ChildItem -Path $d -Filter ($Name + '*amd64*.cab') | Select-Object -First 1
    if ($f) { return $f.FullName }
    return $null
}
function Invoke-PackageScript([string]$ArgText) {
    $script1 = '& ' + (ConvertTo-PsQuoted (Join-Path $script:Res 'scripts\qos-package.ps1')) + ' ' + $ArgText
    return (Invoke-TI $script1)
}
function Install-QuietPackages([string[]]$Names) {
    $cabs = @()
    foreach ($n in $Names) {
        $p = Get-CabPath $n
        if (-not $p) { return @{ Code = 1; Out = ('bundled package not found: ' + $n) } }
        $cabs += (ConvertTo-PsQuoted $p)
    }
    return (Invoke-PackageScript ('-Install ' + ($cabs -join ',')))
}
function Uninstall-QuietPackages([string[]]$Names) {
    $pats = ($Names | ForEach-Object { ConvertTo-PsQuoted ('*' + $_ + '*') }) -join ','
    return (Invoke-PackageScript ('-Uninstall ' + $pats))
}
function Test-PackageInstalled([string]$Name) {
    try { return [bool](Get-WindowsPackage -Online | Where-Object { $_.PackageName -like ('*' + $Name + '*') }) } catch { return $false }
}
function Op-PackageApply($op) {
    $r = Install-QuietPackages @($op['cabs'])
    if ($r.Code -ne 0) { throw ('package install failed: ' + $r.Out) }
    return @{ cabs = @($op['cabs']) }
}
function Op-PackageRevert($op, $snap) {
    $names = if ($snap['cabs']) { @($snap['cabs']) } else { @($op['cabs']) }
    $r = Uninstall-QuietPackages $names
    if ($r.Code -ne 0) { throw ('package uninstall failed: ' + $r.Out) }
}

# ================================================================== Windows Defender
$script:DefPkg = 'Z-Atlas-NoDefender-Package'
$script:PackageMinBuild = 26100
$script:TamperKey = 'HKLM\SOFTWARE\Microsoft\Windows Defender\Features'
$script:RunKey = 'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
$script:DefExtraOps = @(
    , @{ t = 'reg'; path = $script:RunKey; name = 'SecurityHealth'; delete = $true }
    , @{ t = 'hidepage'; page = 'windowsdefender' }
    , @{ t = 'reg'; path = 'HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Family options'; name = 'UILockdown'; type = 'REG_DWORD'; data = 1 }
    , @{ t = 'reg'; path = 'HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Device performance and health'; name = 'UILockdown'; type = 'REG_DWORD'; data = 1 }
    , @{ t = 'reg'; path = 'HKLM\SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Account protection'; name = 'UILockdown'; type = 'REG_DWORD'; data = 1 }
)
$script:DefPolicyOps = @(
    , @{ t = 'reg'; path = 'HKLM\SOFTWARE\Policies\Microsoft\Windows Defender'; name = 'DisableAntiSpyware'; type = 'REG_DWORD'; data = 1 }
    , @{ t = 'reg'; path = 'HKLM\SOFTWARE\Policies\Microsoft\Windows Defender\Real-Time Protection'; name = 'DisableRealtimeMonitoring'; type = 'REG_DWORD'; data = 1 }
    , @{ t = 'svc'; name = 'WinDefend'; start = 4 }
    , @{ t = 'svc'; name = 'WdFilter'; start = 4 }
    , @{ t = 'svc'; name = 'WdNisDrv'; start = 4 }
    , @{ t = 'svc'; name = 'WdNisSvc'; start = 4 }
    , @{ t = 'svc'; name = 'Sense'; start = 4 }
)

function Test-TamperOn {
    $r = Get-RegValue $script:TamperKey 'TamperProtection'
    return [bool]($r -and ([int]$r.Data -eq 5))
}
function Get-DefenderMethod { if ((Get-Build) -ge $script:PackageMinBuild) { return 'package' } return 'policy' }

function Invoke-OpList($OpList) {
    $snaps = @()
    foreach ($op in $OpList) {
        try { $snaps += , (Invoke-OpApply $op) }
        catch { Write-Log ('    warning: ' + $op['t'] + ' step failed: ' + $_.Exception.Message) 'warn'; $snaps += , @{ skipped = 'error' } }
    }
    return , $snaps
}
function Undo-OpList($OpList, $Snaps) {
    $s = @(Get-List $Snaps)
    for ($i = [Math]::Min($OpList.Count, $s.Count) - 1; $i -ge 0; $i--) {
        try { Invoke-OpRevert $OpList[$i] $s[$i] }
        catch { Write-Log ('    warning: could not restore ' + $OpList[$i]['t'] + ': ' + $_.Exception.Message) 'warn' }
    }
}

function Remove-Defender {
    if (Test-TamperOn) {
        return @{ Ok = $false; Msg = 'Tamper Protection is on. Open Windows Security > Virus & threat protection > Manage settings, turn Tamper Protection (and real-time protection) off, then try again.' }
    }
    $method = Get-DefenderMethod
    Write-Log ('  Defender removal method: ' + $method) 'dim'
    $mainSnaps = @()
    if ($method -eq 'package') {
        $r = Install-QuietPackages @($script:DefPkg)
        if ($r.Code -ne 0) { return @{ Ok = $false; Msg = ('Defender package install failed: ' + $r.Out + ' (restart and try again, or try from Safe Mode)') } }
    }
    else { $mainSnaps = Invoke-OpList $script:DefPolicyOps }
    $extraSnaps = Invoke-OpList $script:DefExtraOps
    $script:State['snapshots']['defender'] = @{ main = @($mainSnaps); extra = @($extraSnaps) }
    $script:State['defender'] = @{ state = 'removed'; method = $method; pending_restart = $true; ts = (Get-UnixTime) }
    Add-Event 'defender removed' @{ method = $method }
    Save-State
    return @{ Ok = $true; Msg = 'Defender removal staged. Restart to finish.' }
}

function Restore-Defender {
    $snap = $script:State['snapshots']['defender']
    $method = [string]$script:State['defender']['method']
    if (-not $method) { $method = Get-DefenderMethod }
    if ($method -eq 'package') {
        $r = Uninstall-QuietPackages @($script:DefPkg)
        if ($r.Code -ne 0) { return @{ Ok = $false; Msg = ('Defender package uninstall failed: ' + $r.Out) } }
    }
    elseif ($snap) { Undo-OpList $script:DefPolicyOps $snap['main'] }
    if ($snap -and $snap['extra']) { Undo-OpList $script:DefExtraOps $snap['extra'] }
    else { Set-RegValueDirect $script:RunKey 'SecurityHealth' 'REG_EXPAND_SZ' '%windir%\system32\SecurityHealthSystray.exe' }
    $script:State['snapshots'].Remove('defender')
    $script:State['defender'] = @{ state = 'present'; method = $null; pending_restart = $true; ts = (Get-UnixTime) }
    Add-Event 'defender restored'
    Save-State
    return @{ Ok = $true; Msg = 'Defender restore staged. Restart, then review Windows Security settings.' }
}

# ================================================================== Windows Update control
$script:WuPol = 'HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
$script:WuUx = 'HKLM\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings'

function Get-UpdateProfileOps([string]$Name, [int]$Days = 90) {
    if ($Name -eq 'normal') { return @() }
    $notify = @(
        , @{ t = 'reg'; path = ($script:WuPol + '\AU'); name = 'AUOptions'; type = 'REG_DWORD'; data = 2 }
        , @{ t = 'reg'; path = ($script:WuPol + '\AU'); name = 'NoAutoRebootWithLoggedOnUsers'; type = 'REG_DWORD'; data = 1 }
    )
    if ($Name -eq 'notify') { return $notify }
    $days = [Math]::Max(1, [Math]::Min($Days, 365))
    $now = (Get-Date).ToUniversalTime()
    $start = $now.ToString('yyyy-MM-ddTHH:mm:ssZ')
    $end = $now.AddDays($days).ToString('yyyy-MM-ddTHH:mm:ssZ')
    $pause = @(
        , @{ t = 'reg'; path = $script:WuUx; name = 'FlightSettingsMaxPauseDays'; type = 'REG_DWORD'; data = 365 }
        , @{ t = 'reg'; path = $script:WuUx; name = 'PauseFeatureUpdatesStartTime'; type = 'REG_SZ'; data = $start }
        , @{ t = 'reg'; path = $script:WuUx; name = 'PauseFeatureUpdatesEndTime'; type = 'REG_SZ'; data = $end }
        , @{ t = 'reg'; path = $script:WuUx; name = 'PauseQualityUpdatesStartTime'; type = 'REG_SZ'; data = $start }
        , @{ t = 'reg'; path = $script:WuUx; name = 'PauseQualityUpdatesEndTime'; type = 'REG_SZ'; data = $end }
        , @{ t = 'reg'; path = $script:WuUx; name = 'PauseUpdatesStartTime'; type = 'REG_SZ'; data = $start }
        , @{ t = 'reg'; path = $script:WuUx; name = 'PauseUpdatesExpiryTime'; type = 'REG_SZ'; data = $end }
        , @{ t = 'reg'; path = $script:WuUx; name = 'HideMCTLink'; type = 'REG_DWORD'; data = 1 }
        , @{ t = 'reg'; path = $script:WuUx; name = 'RestartNotificationsAllowed2'; type = 'REG_DWORD'; data = 0 }
        , @{ t = 'hidepage'; page = 'windowsupdate' }
    )
    return @($notify + $pause)
}
$script:UpdateDriverOps = @(
    , @{ t = 'reg'; path = $script:WuPol; name = 'ExcludeWUDriversInQualityUpdate'; type = 'REG_DWORD'; data = 1 }
    , @{ t = 'reg'; path = 'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching'; name = 'SearchOrderConfig'; type = 'REG_DWORD'; data = 0 }
)

function Undo-SnapKey([string]$Key) {
    $snaps = $script:State['snapshots'][$Key]
    if (-not $snaps) { return }
    $script:State['snapshots'].Remove($Key)
    $ops = @(Get-List $snaps['ops'])
    $entries = @(Get-List $snaps['entries'])
    for ($i = [Math]::Min($ops.Count, $entries.Count) - 1; $i -ge 0; $i--) {
        try { Invoke-OpRevert $ops[$i] $entries[$i] }
        catch { Write-Log ('    warning: could not restore an update setting: ' + $_.Exception.Message) 'warn' }
    }
}
function Apply-SnapKey([string]$Key, $OpList) {
    $entries = @()
    foreach ($op in $OpList) {
        try { $entries += , (Invoke-OpApply $op) }
        catch { Write-Log ('    warning: update step failed: ' + $_.Exception.Message) 'warn'; $entries += , @{ skipped = 'error' } }
    }
    $script:State['snapshots'][$Key] = @{ ops = @($OpList); entries = @($entries) }
}

function Set-UpdateState([string]$Name, [int]$Days = 90) {
    if (@('normal', 'notify', 'paused') -notcontains $Name) { throw "unknown update state $Name" }
    Undo-SnapKey 'updates'
    if ($Name -ne 'normal') { Apply-SnapKey 'updates' (Get-UpdateProfileOps $Name $Days) }
    $u = $script:State['updates']
    $u['state'] = $Name; $u['pause_days'] = $Days; $u['window_until'] = $null
    $u['paused_until'] = if ($Name -eq 'paused') { (Get-Date).ToUniversalTime().AddDays($Days).ToString('yyyy-MM-ddTHH:mm:ssZ') } else { $null }
    Add-Event 'updates' @{ state = $Name; days = $Days }
    Save-State
    switch ($Name) {
        'normal' { return 'Windows Update is back to Windows defaults.' }
        'notify' { return 'Windows will notify you instead of downloading automatically.' }
        default { return ('Updates paused for ' + $Days + ' days and the Windows Update page is hidden.') }
    }
}
function Set-DriversOff([bool]$Off) {
    Undo-SnapKey 'updates_drivers'
    if ($Off) { Apply-SnapKey 'updates_drivers' $script:UpdateDriverOps }
    $script:State['updates']['drivers_off'] = $Off
    Save-State
}
function Open-UpdateWindow([int]$Hours = 6) {
    if ($script:State['updates']['state'] -ne 'paused') { return 'Updates are not paused, nothing to open.' }
    $days = [int]$script:State['updates']['pause_days']
    Undo-SnapKey 'updates'
    $script:State['updates']['window_until'] = ((Get-UnixTime) + $Hours * 3600)
    $script:State['updates']['window_days'] = $days
    Add-Event 'update window opened' @{ hours = $Hours }
    Save-State
    try { Start-Process 'ms-settings:windowsupdate' } catch { }
    return ('Update window open for ' + $Hours + ' hours. quietOS pauses updates again afterwards.')
}
function Invoke-UpdateMaintain {
    $u = $script:State['updates']
    if ($u['window_until'] -and ((Get-UnixTime) -ge [int]$u['window_until'])) {
        $d = if ($u['window_days']) { [int]$u['window_days'] } else { [int]$u['pause_days'] }
        [void](Set-UpdateState 'paused' $d)
        return 're-paused after the update window'
    }
    return $null
}
