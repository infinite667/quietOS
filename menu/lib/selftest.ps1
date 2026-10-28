# quietOS - self test. Run:  quietOS-Menu.cmd selftest      (or  quietOS-Menu.cmd selftest ti  to also test the TrustedInstaller helper)
# It only touches a throwaway registry key (HKCU\Software\quietOS-selftest) and prints PASS or FAIL for each check.

function Invoke-SelfTest([bool]$WithTI = $false) {
    $script:stPass = 0; $script:stFail = 0
    function Check([string]$Name, [scriptblock]$Test) {
        try {
            if (& $Test) { Write-Host ('  PASS  ' + $Name) -ForegroundColor Green; $script:stPass++ }
            else { Write-Host ('  FAIL  ' + $Name) -ForegroundColor Red; $script:stFail++ }
        }
        catch { Write-Host ('  FAIL  ' + $Name + '  :  ' + $_.Exception.Message) -ForegroundColor Red; $script:stFail++ }
    }
    $key = 'HKCU\Software\quietOS-selftest'
    Write-Host ''
    Write-Host 'quietOS self test' -ForegroundColor Cyan

    Check 'catalogue loaded' { $script:Tweaks.Count -gt 100 }
    $saved = $script:State['applied']
    $script:State['applied'] = @{}
    foreach ($m in @($script:Cat['modes'])) {
        $want = [int]$script:Cat['expected_counts'][$m]
        Check ('mode ' + $m + ' selects ' + $want + ' tweaks') { (Get-EffectiveIds $m @() @()).Count -eq $want }
    }
    Check 'plan for gaming from a clean state' { (Get-Plan 'gaming' @() @()).ToApply.Count -eq [int]$script:Cat['expected_counts']['gaming'] }
    $script:State['applied'] = $saved

    Check 'registry: DWORD above 2^31 round trip' {
        Set-RegValueDirect $key 'big' 'REG_DWORD' 4279176459
        $r = Get-RegValue $key 'big'
        ($r.Kind -eq 'REG_DWORD') -and ([BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$r.Data), 0) -eq 4279176459)
    }
    Check 'registry: string, expand string, qword' {
        Set-RegValueDirect $key 's' 'REG_SZ' 'hello'
        Set-RegValueDirect $key 'e' 'REG_EXPAND_SZ' '%windir%\x'
        Set-RegValueDirect $key 'q' 'REG_QWORD' 5000000000
        ((Get-RegValue $key 's').Data -eq 'hello') -and ((Get-RegValue $key 'e').Data -eq '%windir%\x') -and ([int64](Get-RegValue $key 'q').Data -eq 5000000000)
    }
    Check 'registry: binary and multi-string' {
        Set-RegValueDirect $key 'b' 'REG_BINARY' 'ff00a1'
        Set-RegValueDirect $key 'm' 'REG_MULTI_SZ' @('a', 'b')
        $b = (Get-RegValue $key 'b').Data
        $m = @((Get-RegValue $key 'm').Data)
        ($b.Length -eq 3) -and ($b[0] -eq 255) -and ($m.Count -eq 2) -and ($m[1] -eq 'b')
    }
    Check 'operation: set a value, then undo it (value did not exist before)' {
        $op = @{ t = 'reg'; path = $key; name = 'newval'; type = 'REG_DWORD'; data = 7 }
        $snap = Op-RegApply $op
        $a = (Get-RegValue $key 'newval').Data -eq 7
        Op-RegRevert $op $snap
        $a -and ($null -eq (Get-RegValue $key 'newval'))
    }
    Check 'operation: change an existing value, then restore the original' {
        Set-RegValueDirect $key 'orig' 'REG_DWORD' 20
        $op = @{ t = 'reg'; path = $key; name = 'orig'; type = 'REG_DWORD'; data = 10 }
        $snap = Op-RegApply $op
        $a = (Get-RegValue $key 'orig').Data -eq 10
        Op-RegRevert $op $snap
        $a -and ((Get-RegValue $key 'orig').Data -eq 20)
    }
    Check 'operation: key with empty default value, then remove it' {
        $op = @{ t = 'regkey'; path = ($key + '\Sub\InprocServer32') }
        $snap = Op-RegkeyApply $op
        $a = Test-RegKey $op['path']
        Op-RegkeyRevert $op $snap
        $a -and (-not (Test-RegKey $op['path']))
    }
    Check 'state: nested JSON round trip keeps arrays and hashtables' {
        $h = @{ a = @{ b = @(1, 2, @{ c = 'x' }) }; e = @() }
        $r = ConvertTo-Hash (($h | ConvertTo-Json -Depth 10) | ConvertFrom-Json)
        ($r['a']['b'][2]['c'] -eq 'x') -and ($r['a']['b'].Count -eq 3)
    }
    Check 'state: saved file can be read back' {
        $before = $script:State['history'].Count
        Add-Event 'selftest'
        Save-State
        Import-State
        $script:State['history'].Count -gt 0
    }
    Check 'hardware: Windows and CPU were detected' {
        $script:Hw = $null
        $hw = Get-Hardware
        Write-Host ('        ' + $hw['os'] + ' | ' + $hw['cpu']['name'] + ' | ' + ((@($hw['gpus'] | ForEach-Object { $_['name'] })) -join ', ')) -ForegroundColor DarkGray
        [bool]$hw['os'] -and [bool]$hw['cpu']['name']
    }
    Check 'power plans: the Windows built-in plans can be listed' { (Invoke-Native 'powercfg.exe' @('/list')).Code -eq 0 }
    if ($WithTI) {
        Check 'TrustedInstaller helper runs a command as SYSTEM/TrustedInstaller' {
            $r = Invoke-TI 'whoami'
            Write-Host ('        helper said: ' + $r.Out.Trim()) -ForegroundColor DarkGray
            ($r.Code -eq 0) -and ($r.Out -match '(?i)system|trustedinstaller')
        }
    }
    $hs = Split-RegPath $key
    $base = Open-RegBase $hs[0]
    try { $base.DeleteSubKeyTree($hs[1], $false) } catch { }
    $base.Close()
    Write-Host ''
    Write-Host ('  ' + $script:stPass + ' passed, ' + $script:stFail + ' failed') -ForegroundColor $(if ($script:stFail -eq 0) { 'Green' } else { 'Red' })
    if (-not $WithTI) { Write-Host '  Add "ti" (selftest ti) to also test the TrustedInstaller helper.' -ForegroundColor DarkGray }
    return $script:stFail
}
