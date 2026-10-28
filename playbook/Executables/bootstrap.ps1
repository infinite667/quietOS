# quietOS bootstrap. Runs once inside the AME Wizard playbook (Python flavor).
# 1) copies the app to Program Files\quietOS\app
# 2) installs a private copy of Python (python.org installer, signature checked) if it is not there yet
# 3) installs customtkinter and psutil with pip
# 4) downloads NVIDIA Profile Inspector (MIT) for the NVIDIA profile feature
# 5) checks that the app imports. Any failure in 1-3 or 5 stops the playbook (exit 1).
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$root = Join-Path $env:ProgramFiles 'quietOS'
$app  = Join-Path $root 'app'
$py   = Join-Path $root 'python'
$pyexe = Join-Path $py 'python.exe'
$logDir = Join-Path $env:ProgramData 'quietOS\logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$log = Join-Path $logDir 'bootstrap.log'
function Log($m) { $line = "$(Get-Date -Format 'HH:mm:ss') $m"; Add-Content -Path $log -Value $line; Write-Output $line }

try {
    Log 'quietOS bootstrap started'

    # ---- 1. app files
    $src = Join-Path $PSScriptRoot 'app'
    if (-not (Test-Path $src)) { throw "app payload not found next to the script: $src" }
    New-Item -ItemType Directory -Path $root -Force | Out-Null
    if (Test-Path $app) { Remove-Item $app -Recurse -Force }
    Copy-Item -Path $src -Destination $app -Recurse -Force
    Log "copied the app to $app"

    # ---- 2. private Python
    if (-not (Test-Path $pyexe)) {
        $done = $false
        foreach ($v in '3.12.10', '3.12.8', '3.12.7') {
            $url = "https://www.python.org/ftp/python/$v/python-$v-amd64.exe"
            $tmp = Join-Path $env:TEMP "python-$v-amd64.exe"
            Log "downloading Python $v"
            try { Invoke-WebRequest -Uri $url -OutFile $tmp -UseBasicParsing } catch { Log "  not available: $($_.Exception.Message)"; continue }
            $sig = Get-AuthenticodeSignature -FilePath $tmp
            if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notlike '*Python Software Foundation*') {
                Remove-Item $tmp -Force -ErrorAction SilentlyContinue
                throw "the Python installer's signature is not valid ($($sig.Status))"
            }
            $instArgs = '/quiet InstallAllUsers=1 TargetDir="' + $py + '" PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Include_pip=1 Shortcuts=0 AssociateFiles=0'
            $p = Start-Process -FilePath $tmp -ArgumentList $instArgs -Wait -PassThru
            Remove-Item $tmp -Force -ErrorAction SilentlyContinue
            if ($p.ExitCode -eq 0 -and (Test-Path $pyexe)) { $done = $true; Log "installed Python $v"; break }
            Log "  installer exit code $($p.ExitCode)"
        }
        if (-not $done) { throw 'could not install Python (check the internet connection)' }
    } else {
        Log 'Python is already installed'
    }

    # ---- 3. packages
    Log 'installing customtkinter and psutil'
    # Windows PowerShell 5.1 turns native stderr lines into errors under 'Stop', so relax it around native programs.
    $ErrorActionPreference = 'Continue'
    & $pyexe -m pip install --disable-pip-version-check --no-warn-script-location 'customtkinter==5.2.2' 'psutil>=5.9' 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" }
    $pipCode = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($pipCode -ne 0) { throw 'pip could not install the packages' }

    # let `python -m quietos` find the app from anywhere
    Set-Content -Path (Join-Path $py 'Lib\site-packages\quietos.pth') -Value (Join-Path $app 'src') -Encoding Ascii
    Log 'registered the app with Python'

    # ---- 4. NVIDIA Profile Inspector (optional feature, failure is not fatal)
    try {
        $piDir = Join-Path $app 'resources\nvidia\pi'
        $zip = Join-Path $env:TEMP 'nvidiaProfileInspector.zip'
        Log 'downloading NVIDIA Profile Inspector'
        Invoke-WebRequest -Uri 'https://github.com/Orbmu2k/nvidiaProfileInspector/releases/download/2.4.0.31/nvidiaProfileInspector.zip' -OutFile $zip -UseBasicParsing
        $hash = (Get-FileHash $zip -Algorithm SHA256).Hash
        Log "  SHA256 $hash"
        $pinFile = Join-Path $PSScriptRoot 'nvpi.sha256'
        $pin = if (Test-Path $pinFile) { (Get-Content $pinFile -Raw).Trim() } else { '' }
        if ($pin -and $pin.ToLower() -ne $hash.ToLower()) { throw 'the download does not match the pinned hash' }
        New-Item -ItemType Directory -Path $piDir -Force | Out-Null
        Expand-Archive -Path $zip -DestinationPath $piDir -Force
        $exe = Get-ChildItem $piDir -Recurse -Filter 'nvidiaProfileInspector.exe' | Select-Object -First 1
        if ($exe -and $exe.DirectoryName -ne $piDir) { Copy-Item -Path (Join-Path $exe.DirectoryName '*') -Destination $piDir -Recurse -Force }
        Remove-Item $zip -Force -ErrorAction SilentlyContinue
        Log 'NVIDIA Profile Inspector ready'
    } catch {
        Log "WARNING: NVIDIA Profile Inspector was not installed ($($_.Exception.Message)). The NVIDIA profile will be skipped."
    }

    # ---- 5. does the app load?
    $ErrorActionPreference = 'Continue'
    & $pyexe -c "import quietos.gui, quietos.cli; print('import ok')" 2>&1 | ForEach-Object { Add-Content -Path $log -Value "$_" }
    $impCode = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($impCode -ne 0) { throw 'the quietOS app could not be loaded (see C:\ProgramData\quietOS\logs\bootstrap.log)' }
    Log 'quietOS bootstrap finished'
    exit 0
} catch {
    Log "ERROR: $($_.Exception.Message)"
    exit 1
}
