# SPDX-License-Identifier: GPL-3.0-only
#
# quietOS component package installer.
# Adapted from Atlas "packageInstall.ps1" (GPL-3.0-only), which is itself modified from
# https://github.com/he3als/online-sxs  -  credit to the Atlas team and he3als.
#
# What quietOS changed: non-interactive only, no Atlas module dependencies, no automatic
# Safe Mode fallback (that changes boot settings and could not be tested), repair source
# stored under ProgramData\quietOS, x64 only.
#
# Must run as TrustedInstaller/SYSTEM.
#   -Install   <full paths of .cab files>
#   -Uninstall <installed package name patterns, e.g. *Z-Atlas-NoDefender-Package*>
# Exit codes: 0 ok, 2 one or more packages failed, 3 unsupported platform.
param(
    [string[]]$Install,
    [string[]]$Uninstall,
    [string]$RepairRoot = "$env:ProgramData\quietOS\packages"
)

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'

if (-not ([Security.Principal.WindowsIdentity]::GetCurrent().User.Value -eq 'S-1-5-18')) {
    Write-Output 'ERROR: must run as TrustedInstaller/SYSTEM.'
    exit 3
}
$arm = ((Get-CimInstance -Class Win32_ComputerSystem).SystemType -match 'ARM64') -or ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64')
if ($arm) { Write-Output 'ERROR: ARM64 is not supported in this version.'; exit 3 }

$windir = [Environment]::GetFolderPath('Windows')
$failed = 0

# ---------------------------------------------------------------- uninstall
if ($Uninstall) {
    $installed = (Get-WindowsPackage -Online).PackageName
    foreach ($pattern in $Uninstall) {
        $hits = @($installed | Where-Object { $_ -like $pattern -and $_ -match 'amd64' })
        if ($hits.Count -eq 0) { Write-Output "INFO: nothing installed matching $pattern"; continue }
        foreach ($pkg in $hits) {
            try {
                Write-Output "INFO: removing $pkg"
                Remove-WindowsPackage -Online -PackageName $pkg -NoRestart -LogLevel 1 *> $null
            } catch {
                Write-Output "ERROR: $pkg failed to uninstall: $($_.Exception.Message)"
                $failed++
            }
        }
    }
}

# ---------------------------------------------------------------- install
function Install-Cab($cabPath) {
    Write-Output "INFO: installing $(Split-Path $cabPath -Leaf)"
    try {
        $cert = (Get-AuthenticodeSignature $cabPath).SignerCertificate
        if ($cert.Extensions.EnhancedKeyUsages.Value -ne '1.3.6.1.4.1.311.10.3.6') {
            Write-Output 'ERROR: certificate does not have the expected key usage.'
            return $false
        }
        # Same trust entry Atlas adds so the component package is accepted. It is not removed
        # afterwards because the repair source (below) needs it. See docs for the trade-off.
        $certRegPath = 'HKLM:\Software\Microsoft\SystemCertificates\ROOT\Certificates\8A334AA8052DD244A647306A76B8178FA215F344'
        if (-not (Test-Path $certRegPath)) { New-Item -Path $certRegPath -Force | Out-Null }
    } catch {
        Write-Output "ERROR: certificate check failed: $($_.Exception.Message)"
        return $false
    }
    try {
        Add-WindowsPackage -Online -PackagePath $cabPath -NoRestart -IgnoreCheck -LogLevel 1 *> $null
    } catch {
        Write-Output "ERROR: could not add package: $($_.Exception.Message)"
        return $false
    }
    return $true
}

# Fixes the DISM/SFC "source files could not be found" error for the manifests we add.
function Make-RepairSource {
    $version = '38655.38527.65535.65535'
    $src = Join-Path $RepairRoot 'WinSxS'
    $manifests = Get-ChildItem "$windir\WinSxS\Manifests" -File -Filter "*$version*" -ErrorAction SilentlyContinue
    if (-not $manifests -or $manifests.Count -eq 0) { Write-Output 'WARN: no manifests found, repair source not created.'; return }
    if (Test-Path $src -PathType Container) { Remove-Item $src -Force -Recurse }
    New-Item "$src\Manifests" -Force -ItemType Directory | Out-Null
    foreach ($m in $manifests) {
        New-Item -ItemType HardLink -Path "$src\Manifests\$($m.Name)" -Target $m.FullName | Out-Null
    }
    $key = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Policies\Servicing'
    if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
    Set-ItemProperty -Path $key -Name LocalSourcePath -Value $src -Type ExpandString -Force
}

if ($Install) {
    $ok = 0
    foreach ($cab in $Install) {
        if (-not (Test-Path $cab -PathType Leaf)) { Write-Output "ERROR: missing $cab"; $failed++; continue }
        if (Install-Cab $cab) { $ok++ } else { $failed++ }
    }
    if ($ok -gt 0) { Make-RepairSource }
}

if ($failed -gt 0) { Write-Output "RESULT: $failed failed"; exit 2 }
Write-Output 'RESULT: ok'
exit 0
