# quietOS Edge removal: uses only Microsoft's installed, signed Edge setup.exe.
# No downloads, prompts, process injection, forced deletion or third-party executables.
# Windows may refuse protected Edge removal; quietOS Verify reports any remaining copy.
param()
$ErrorActionPreference = 'Continue'
$roots = @(${env:ProgramFiles(x86)}, $env:ProgramFiles) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique
$candidates = @()
foreach ($root in $roots) {
    $appdir = Join-Path $root 'Microsoft\Edge\Application'
    if (-not (Test-Path $appdir)) { continue }
    $candidates += @(Get-ChildItem -Path $appdir -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        $setup = Join-Path $_.FullName 'Installer\setup.exe'
        if (Test-Path $setup) { $setup }
    })
}
if ($candidates.Count -eq 0) {
    Write-Host 'quietOS Edge: no local Edge setup.exe found; skipping unsupported uninstall.'
    return
}
$setupPath = [string]($candidates | Sort-Object -Descending | Select-Object -First 1)
try {
    $signature = Get-AuthenticodeSignature -FilePath $setupPath -ErrorAction Stop
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
        Write-Warning ('quietOS Edge: setup.exe signature/publisher check failed: ' + $setupPath)
        return
    }
    Get-Process -Name 'msedge' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    $args = '--uninstall --system-level --verbose-logging --force-uninstall'
    $p = Start-Process -FilePath $setupPath -ArgumentList $args -Wait -PassThru -WindowStyle Hidden -ErrorAction Stop
    if ($p.ExitCode -ne 0) {
        Write-Warning ('quietOS Edge: Microsoft setup returned exit code ' + $p.ExitCode)
    } else {
        Write-Host 'quietOS Edge: local Microsoft setup uninstall finished; checking installed state.'
    }
} catch {
    Write-Warning ('quietOS Edge: local uninstall unavailable: ' + $_.Exception.Message)
}
