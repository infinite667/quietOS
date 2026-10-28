# quietOS - base layer: logging, registry, TrustedInstaller helper.
# This file and every other .ps1 here is plain ASCII on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).

$script:KindToReg = @{ DWord = 'REG_DWORD'; String = 'REG_SZ'; ExpandString = 'REG_EXPAND_SZ'; Binary = 'REG_BINARY'; MultiString = 'REG_MULTI_SZ'; QWord = 'REG_QWORD' }
$script:RegToKind = @{
    REG_DWORD     = [Microsoft.Win32.RegistryValueKind]::DWord
    REG_SZ        = [Microsoft.Win32.RegistryValueKind]::String
    REG_EXPAND_SZ = [Microsoft.Win32.RegistryValueKind]::ExpandString
    REG_QWORD     = [Microsoft.Win32.RegistryValueKind]::QWord
    REG_BINARY    = [Microsoft.Win32.RegistryValueKind]::Binary
    REG_MULTI_SZ  = [Microsoft.Win32.RegistryValueKind]::MultiString
}

# ------------------------------------------------------------------ logging
function Write-Log {
    param([string]$Msg, [string]$Tag = 'out')
    if ($script:LogFile) {
        try { Add-Content -Path $script:LogFile -Value ('{0} {1}' -f (Get-Date -Format 'HH:mm:ss'), $Msg) } catch { }
    }
    if ($script:Quiet) { return }
    $color = switch ($Tag) { 'info' { 'Cyan' } 'ok' { 'Green' } 'warn' { 'Yellow' } 'err' { 'Red' } 'dim' { 'DarkGray' } default { 'Gray' } }
    Write-Host $Msg -ForegroundColor $color
}

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-List($x) {
    if ($null -eq $x) { return @() }
    return @($x)
}

function ConvertTo-Hash($o) {
    if ($null -eq $o) { return $null }
    if ($o -is [System.Management.Automation.PSCustomObject]) {
        $h = @{}
        foreach ($p in $o.PSObject.Properties) { $h[$p.Name] = ConvertTo-Hash $p.Value }
        return $h
    }
    if (($o -is [System.Collections.IEnumerable]) -and ($o -isnot [string])) {
        $list = New-Object System.Collections.ArrayList
        foreach ($i in $o) { [void]$list.Add((ConvertTo-Hash $i)) }
        return , $list.ToArray()
    }
    return $o
}

# ------------------------------------------------------------------ registry
function Split-RegPath([string]$Path) {
    $i = $Path.IndexOf('\')
    if ($i -lt 1) { throw "bad registry path: $Path" }
    $root = $Path.Substring(0, $i).ToUpper()
    $sub = $Path.Substring($i + 1)
    $hive = switch ($root) {
        'HKLM' { 'LocalMachine' } 'HKEY_LOCAL_MACHINE' { 'LocalMachine' }
        'HKCU' { 'CurrentUser' } 'HKEY_CURRENT_USER' { 'CurrentUser' }
        'HKCR' { 'ClassesRoot' } 'HKEY_CLASSES_ROOT' { 'ClassesRoot' }
        'HKU' { 'Users' } 'HKEY_USERS' { 'Users' }
        default { throw "unknown registry root: $root" }
    }
    return @($hive, $sub)
}

function Open-RegBase([string]$Hive) {
    return [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]$Hive, [Microsoft.Win32.RegistryView]::Registry64)
}

# -> $null if missing, else @{ Kind = 'REG_DWORD'; Data = ... }
function Get-RegValue([string]$Path, [string]$Name) {
    $hs = Split-RegPath $Path
    $base = Open-RegBase $hs[0]
    try {
        $k = $base.OpenSubKey($hs[1], $false)
        if ($null -eq $k) { return $null }
        try {
            $v = $k.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            if ($null -eq $v) { return $null }
            return @{ Kind = $script:KindToReg[$k.GetValueKind($Name).ToString()]; Data = $v }
        }
        finally { $k.Close() }
    }
    finally { $base.Close() }
}

function ConvertTo-RegData([string]$Type, $Data) {
    switch ($Type) {
        'REG_DWORD' {
            $u = [uint32]([int64]$Data -band 4294967295)
            return [BitConverter]::ToInt32([BitConverter]::GetBytes($u), 0)
        }
        'REG_QWORD' { return [int64]$Data }
        'REG_BINARY' {
            if ($Data -is [byte[]]) { return , $Data }
            $h = [string]$Data
            $b = New-Object byte[] ([int]($h.Length / 2))
            for ($i = 0; $i -lt $b.Length; $i++) { $b[$i] = [Convert]::ToByte($h.Substring(2 * $i, 2), 16) }
            return , $b
        }
        'REG_MULTI_SZ' { return , ([string[]]@($Data)) }
        default { return [string]$Data }
    }
}

function ConvertTo-SnapData($Data) {
    if ($Data -is [byte[]]) { return (($Data | ForEach-Object { $_.ToString('x2') }) -join '') }
    return $Data
}

function Set-RegValueDirect([string]$Path, [string]$Name, [string]$Type, $Data) {
    $hs = Split-RegPath $Path
    $base = Open-RegBase $hs[0]
    try {
        $k = $base.CreateSubKey($hs[1])
        try { $k.SetValue($Name, (ConvertTo-RegData $Type $Data), $script:RegToKind[$Type]) }
        finally { $k.Close() }
    }
    finally { $base.Close() }
}

function Remove-RegValueDirect([string]$Path, [string]$Name) {
    $hs = Split-RegPath $Path
    $base = Open-RegBase $hs[0]
    try {
        $k = $base.OpenSubKey($hs[1], $true)
        if ($null -eq $k) { return $false }
        try {
            $had = ($null -ne $k.GetValue($Name, $null))
            $k.DeleteValue($Name, $false)
            return $had
        }
        finally { $k.Close() }
    }
    finally { $base.Close() }
}

function Test-RegKey([string]$Path) {
    $hs = Split-RegPath $Path
    $base = Open-RegBase $hs[0]
    try {
        $k = $base.OpenSubKey($hs[1], $false)
        if ($null -eq $k) { return $false }
        $k.Close()
        return $true
    }
    finally { $base.Close() }
}

function New-RegKeyDirect([string]$Path) {
    $hs = Split-RegPath $Path
    $base = Open-RegBase $hs[0]
    try { $base.CreateSubKey($hs[1]).Close() } finally { $base.Close() }
}

function Remove-RegKeyDirect([string]$Path) {
    $hs = Split-RegPath $Path
    $base = Open-RegBase $hs[0]
    try {
        try { $base.DeleteSubKey($hs[1], $false); return $true } catch { return $false }
    }
    finally { $base.Close() }
}

function Get-RegSubKeys([string]$Path) {
    $hs = Split-RegPath $Path
    $base = Open-RegBase $hs[0]
    try {
        $k = $base.OpenSubKey($hs[1], $false)
        if ($null -eq $k) { return @() }
        try { return @($k.GetSubKeyNames()) } finally { $k.Close() }
    }
    finally { $base.Close() }
}

# ------------------------------------------------------------------ registry with TrustedInstaller fallback
$script:PsHive = @{ HKLM = 'HKEY_LOCAL_MACHINE'; HKCU = 'HKEY_CURRENT_USER'; HKCR = 'HKEY_CLASSES_ROOT'; HKU = 'HKEY_USERS' }
$script:PsKind = @{ REG_DWORD = 'DWord'; REG_SZ = 'String'; REG_EXPAND_SZ = 'ExpandString'; REG_QWORD = 'QWord'; REG_BINARY = 'Binary'; REG_MULTI_SZ = 'MultiString' }

function ConvertTo-PsRegPath([string]$Path) {
    $i = $Path.IndexOf('\')
    $root = $Path.Substring(0, $i).ToUpper()
    $h = $script:PsHive[$root]
    if (-not $h) { $h = $root }
    return 'Registry::' + $h + '\' + $Path.Substring($i + 1)
}

$script:SQ = [string][char]39
function ConvertTo-PsQuoted($s) {
    return $script:SQ + ([string]$s).Replace($script:SQ, $script:SQ + $script:SQ) + $script:SQ
}

function ConvertTo-PsLiteral([string]$Type, $Data) {
    switch ($Type) {
        'REG_DWORD' { return [string]([int64]$Data -band 4294967295) }
        'REG_QWORD' { return [string][int64]$Data }
        'REG_BINARY' {
            $h = if ($Data -is [byte[]]) { ($Data | ForEach-Object { $_.ToString('x2') }) -join '' } else { [string]$Data }
            $bytes = for ($i = 0; $i -lt $h.Length; $i += 2) { '0x' + $h.Substring($i, 2) }
            return '([byte[]]@(' + ($bytes -join ',') + '))'
        }
        'REG_MULTI_SZ' { return '@(' + ((@($Data) | ForEach-Object { ConvertTo-PsQuoted $_ }) -join ',') + ')' }
        default { return (ConvertTo-PsQuoted $Data) }
    }
}

function Set-RegValueSafe([string]$Path, [string]$Name, [string]$Type, $Data) {
    try { Set-RegValueDirect $Path $Name $Type $Data; return }
    catch [System.UnauthorizedAccessException] { }
    catch [System.Security.SecurityException] { }
    if ($Path -match '^(HKCU|HKEY_CURRENT_USER)\\') {
        throw ('user registry value is protected: ' + $Path + '\' + $Name + ' (not retrying as SYSTEM)')
    }
    $p = ConvertTo-PsQuoted (ConvertTo-PsRegPath $Path)
    $code = 'New-Item -Path ' + $p + ' -Force | Out-Null' + "`r`n" +
        'New-ItemProperty -Path ' + $p + ' -Name ' + (ConvertTo-PsQuoted $Name) + ' -Value ' + (ConvertTo-PsLiteral $Type $Data) +
        ' -PropertyType ' + $script:PsKind[$Type] + ' -Force | Out-Null'
    $r = Invoke-TI $code
    if ($r.Code -ne 0) { throw ('could not write ' + $Path + '\' + $Name + ' : ' + $r.Out) }
}

function Remove-RegValueSafe([string]$Path, [string]$Name) {
    try { return (Remove-RegValueDirect $Path $Name) }
    catch [System.UnauthorizedAccessException] { }
    catch [System.Security.SecurityException] { }
    if ($Path -match '^(HKCU|HKEY_CURRENT_USER)\\') {
        throw ('user registry value is protected: ' + $Path + '\' + $Name + ' (not retrying as SYSTEM)')
    }
    $p = ConvertTo-PsQuoted (ConvertTo-PsRegPath $Path)
    $r = Invoke-TI ('Remove-ItemProperty -Path ' + $p + ' -Name ' + (ConvertTo-PsQuoted $Name) + ' -ErrorAction SilentlyContinue')
    if ($r.Code -ne 0) { throw ('could not delete ' + $Path + '\' + $Name + ' : ' + $r.Out) }
    return $true
}

# Run a native program without Windows PowerShell 5.1 turning its stderr text into a terminating error.
function Invoke-Native {
    param([string]$Exe, [string[]]$ArgList = @())
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $out = (& $Exe @ArgList 2>&1 | Out-String)
        return @{ Code = [int]$LASTEXITCODE; Out = $out }
    }
    catch { return @{ Code = 1; Out = [string]$_.Exception.Message } }
    finally { $ErrorActionPreference = $old }
}

# ------------------------------------------------------------------ TrustedInstaller
# 1) Already SYSTEM/TrustedInstaller (what AME runs as by default): just run the code here, no helper needed.
# 2) Otherwise use Atlas's RunAsTI.cmd helper. It is checked once (45 seconds) before it is trusted; if it does not
#    answer, every later request fails immediately instead of waiting, and the log says so.
$script:TiProbed = $false
$script:TiBroken = $false

function Test-IsSystem {
    return ([Security.Principal.WindowsIdentity]::GetCurrent().User.Value -eq 'S-1-5-18')
}

function Invoke-TIRaw {
    param([string]$Code, [int]$TimeoutSec)
    $helper = Join-Path $script:Res 'scripts\RunAsTI.cmd'
    if (-not (Test-Path $helper)) { return @{ Code = 126; Out = ('RunAsTI helper missing: ' + $helper) } }
    $id = [guid]::NewGuid().ToString('N').Substring(0, 10)
    $ps1 = Join-Path $script:Tmp ($id + '.ps1')
    $out = Join-Path $script:Tmp ($id + '.out')
    $done = Join-Path $script:Tmp ($id + '.done')
    $lines = @(
        '$ErrorActionPreference = ''Stop''',
        '$ProgressPreference = ''SilentlyContinue''',
        '$qosCode = 0',
        'try {',
        '  & {',
        $Code,
        '  } *>&1 | Out-File -FilePath ''' + $out + ''' -Encoding utf8',
        '  if (($LASTEXITCODE -is [int]) -and ($LASTEXITCODE -ne 0)) { $qosCode = $LASTEXITCODE }',
        '} catch { (''ERROR: '' + $_.Exception.Message) | Out-File -FilePath ''' + $out + ''' -Append -Encoding utf8; $qosCode = 1 }',
        'Set-Content -Path ''' + $done + ''' -Value $qosCode'
    )
    Set-Content -Path $ps1 -Value ($lines -join "`r`n") -Encoding UTF8
    $cmdArgs = '/c ""' + $helper + '" powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + $ps1 + '""'
    $proc = Start-Process -FilePath 'cmd.exe' -ArgumentList $cmdArgs -WindowStyle Hidden -PassThru
    $t0 = Get-Date
    while (((Get-Date) - $t0).TotalSeconds -lt $TimeoutSec) {
        if (Test-Path $done) {
            Start-Sleep -Milliseconds 300
            $text = ''
            if (Test-Path $out) { $text = (Get-Content -Path $out -Raw -ErrorAction SilentlyContinue) }
            $codeTxt = [string](Get-Content -Path $done -Raw -ErrorAction SilentlyContinue)
            $c = 0
            [void][int]::TryParse($codeTxt.Trim(), [ref]$c)
            foreach ($f in @($ps1, $out, $done)) { Remove-Item -Path $f -Force -ErrorAction SilentlyContinue }
            return @{ Code = $c; Out = [string]$text }
        }
        Start-Sleep -Milliseconds 500
    }
    try { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue } catch { }
    return @{ Code = 124; Out = ('the TrustedInstaller helper did not answer within ' + $TimeoutSec + ' seconds (leftover files: ' + $ps1 + ')') }
}

function Invoke-TI {
    param([string]$Code, [int]$TimeoutSec = 60)
    if (Test-IsSystem) {
        try {
            $sb = [scriptblock]::Create($Code)
            $global:LASTEXITCODE = 0
            $out = (& $sb 2>&1 | Out-String)
            return @{ Code = [int]$global:LASTEXITCODE; Out = $out }
        }
        catch { return @{ Code = 1; Out = [string]$_.Exception.Message } }
    }
    if (-not $script:TiProbed) {
        $script:TiProbed = $true
        $p = Invoke-TIRaw 'Write-Output ok' 45
        if (($p.Code -ne 0) -or ($p.Out -notmatch 'ok')) {
            $script:TiBroken = $true
            Write-Log ('WARNING: the TrustedInstaller helper is not working here (' + ([string]$p.Out).Trim() + '). Settings that need it are skipped quickly instead of waiting. Inside AME Wizard this helper is not needed.') 'warn'
        }
        else { Write-Log 'TrustedInstaller helper: working' 'dim' }
    }
    if ($script:TiBroken) { return @{ Code = 125; Out = 'skipped: the TrustedInstaller helper is not available' } }
    return (Invoke-TIRaw $Code $TimeoutSec)
}

function Get-Build {
    if ($script:BuildCache) { return $script:BuildCache }
    $r = Get-RegValue 'HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion' 'CurrentBuildNumber'
    $b = 0
    if ($r) { [void][int]::TryParse([string]$r.Data, [ref]$b) }
    $script:BuildCache = $b
    return $b
}

function Test-BuildOk($Filters) {
    $b = Get-Build
    foreach ($f in (Get-List $Filters)) {
        if ("$f" -match '^\s*(<=|>=|==|=|<|>)\s*(\d+)') {
            $n = [int]$Matches[2]
            $ok = switch ($Matches[1]) { '<' { $b -lt $n } '<=' { $b -le $n } '>' { $b -gt $n } '>=' { $b -ge $n } default { $b -eq $n } }
            if (-not $ok) { return $false }
        }
    }
    return $true
}
