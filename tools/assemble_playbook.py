#!/usr/bin/env python3
"""
Assemble the AME playbook (.apbx = a zip with password "malte", like Atlas and ReviOS).

  python tools/assemble_playbook.py --flavor python --out quietOS-Playbook.apbx
  python tools/assemble_playbook.py --flavor exe --exe dist/quietOS.exe --out quietOS-Playbook-exe.apbx

menu flavor  : ships the PowerShell menu (quietOS-Menu.cmd, quietos.ps1, lib\\, data\\catalog.json, resources\\). No compile, no Python,
               no downloads at install time. This is the default.
python flavor: ships the app source and bootstrap.ps1 (installs Python on the target PC). No compile step.
exe flavor   : ships the PyInstaller-built quietOS.exe.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gen_playbook  # noqa: E402

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "pi")        # 'pi' = the NVIDIA tool folder, fetched on the PC


def assemble(flavor, out, exe=None, zipper="auto"):
    flavor = flavor or "menu"
    gen_playbook.main(flavor)
    stage = tempfile.mkdtemp(prefix="qos-apbx-")
    pb = os.path.join(ROOT, "playbook")
    shutil.copy(os.path.join(pb, "playbook.conf"), stage)
    shutil.copy(os.path.join(pb, "playbook.png"), stage)
    shutil.copytree(os.path.join(pb, "Configuration"), os.path.join(stage, "Configuration"))
    ex = os.path.join(stage, "Executables")
    os.makedirs(ex)
    if flavor == "menu":
        import export_catalog
        app = os.path.join(ex, "quietOS")
        shutil.copytree(os.path.join(ROOT, "menu"), app, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "data"))
        os.makedirs(os.path.join(app, "data"))
        export_catalog_path = os.path.join(app, "data", "catalog.json")
        import json
        with open(export_catalog_path, "w", encoding="utf-8") as f:
            json.dump(export_catalog.build(), f, indent=1, ensure_ascii=True)
        keep_pi = shutil.ignore_patterns("__pycache__", "*.pyc")      # the NVIDIA tool folder is kept if CI bundled it
        shutil.copytree(os.path.join(ROOT, "resources"), os.path.join(app, "resources"), ignore=keep_pi)
        # CRLF for the launcher so cmd.exe parses it reliably
        cmd = os.path.join(app, "quietOS-Menu.cmd")
        data = open(cmd, "rb").read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        open(cmd, "wb").write(data)
    elif flavor == "python":
        shutil.copy(os.path.join(pb, "Executables", "bootstrap.ps1"), ex)
        pin = os.path.join(ROOT, "tools", "nvpi.sha256")
        if os.path.exists(pin) and open(pin).read().strip():
            shutil.copy(pin, ex)
        app = os.path.join(ex, "app")
        shutil.copytree(os.path.join(ROOT, "src"), os.path.join(app, "src"), ignore=IGNORE)
        shutil.copytree(os.path.join(ROOT, "resources"), os.path.join(app, "resources"), ignore=IGNORE)
    else:
        if not exe or not os.path.exists(exe):
            raise SystemExit("--exe is required for the exe flavor")
        shutil.copy(exe, os.path.join(ex, "quietOS.exe"))
    out = os.path.abspath(out)
    if os.path.exists(out):
        os.remove(out)
    seven = shutil.which("7z") or shutil.which("7zz")
    for cand in (r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe"):
        if not seven and os.path.exists(cand):
            seven = cand
    if zipper == "7z" and not seven:
        raise SystemExit("7-Zip was not found (needed to create the password-protected .apbx)")
    if zipper == "7z" or (zipper == "auto" and seven):
        subprocess.check_call([seven, "a", "-tzip", "-y", "-mx1", "-pmalte", out, "*"], cwd=stage, stdout=subprocess.DEVNULL)
    else:
        subprocess.check_call(["zip", "-r", "-X", "-q", "-P", "malte", out, "."], cwd=stage)
    shutil.rmtree(stage, ignore_errors=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--flavor", choices=["menu", "python", "exe"], default="menu")
    ap.add_argument("--out", required=True)
    ap.add_argument("--exe")
    ap.add_argument("--zipper", choices=["auto", "zip", "7z"], default="auto")
    ap.add_argument("--repo-url", default="", help="your real GitHub URL; written to playbook.conf (omitted when not given)")
    a = ap.parse_args()
    if a.repo_url:
        gen_playbook.REPO_URL = a.repo_url.strip()
    print("built", assemble(a.flavor, a.out, a.exe, a.zipper))
