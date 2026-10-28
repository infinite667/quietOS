"""
Optional browser install used by the playbook wizard (Brave, Chrome, Firefox).
Downloads the vendor's own installer over HTTPS, checks that its Authenticode signature is valid and
belongs to the expected publisher, then installs silently. Browser settings are not modified.
"""
import urllib.request
import uuid

from . import paths

BROWSERS = {
    "brave": {"url": "https://laptop-updates.brave.com/latest/winx64", "args": "/silent /install", "publisher": "Brave Software"},
    "chrome": {"url": "https://dl.google.com/chrome/install/ChromeStandaloneSetup64.exe", "args": "/silent /install", "publisher": "Google LLC"},
    "firefox": {"url": "https://download.mozilla.org/?product=firefox-latest&os=win64&lang=en-US", "args": "/S", "publisher": "Mozilla Corporation"},
}


def install(system, name, log=print):
    if name not in BROWSERS:
        return False, f"unknown browser {name}"
    b = BROWSERS[name]
    paths.ensure_dirs()
    exe = paths.TMP_DIR / f"{name}-{uuid.uuid4().hex[:6]}-setup.exe"
    log(f"  downloading {name} from the vendor...", "dim")
    try:
        req = urllib.request.Request(b["url"], headers={"User-Agent": "quietOS"})
        with urllib.request.urlopen(req, timeout=60) as r, open(exe, "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
    except Exception as e:
        return False, f"download failed: {e}"
    script = (f"$s = Get-AuthenticodeSignature -FilePath '{exe}'\n"
              "if ($s.Status -ne 'Valid') { throw ('signature is ' + $s.Status) }\n"
              f"if ($s.SignerCertificate.Subject -notlike '*{b['publisher']}*') {{ throw ('unexpected publisher: ' + $s.SignerCertificate.Subject) }}\n"
              f"$p = Start-Process -FilePath '{exe}' -ArgumentList '{b['args']}' -Wait -PassThru\n"
              "exit $p.ExitCode")
    rc, out = system.ps(script, timeout=900)
    try:
        exe.unlink()
    except OSError:
        pass
    if rc != 0:
        return False, f"{name} installer failed: {out[-200:] or rc}"
    return True, f"{name} installed"
