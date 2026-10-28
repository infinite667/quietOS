#!/usr/bin/env python3
"""
Build five progressively larger test playbooks so we can see which part makes AME Wizard flag the playbook.
Loading is enough to test; nothing has to be run.
  1 metadata only (playbook.conf + a one-line YAML)
  2 + the full YAML
  3 + bootstrap.ps1 (the script that downloads Python)
  4 + the app source and resources, but WITHOUT the TrustedInstaller helper and the component packages
  5 everything (the real playbook)
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gen_playbook  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
PB = os.path.join(ROOT, "playbook")
MIN_YML = "---\ntitle: quietOS\ndescription: diagnostic\nactions:\n  - !writeStatus: {status: 'diagnostic'}\n"
IGN = shutil.ignore_patterns("__pycache__", "*.pyc", "pi")
SLIM = shutil.ignore_patterns("__pycache__", "*.pyc", "pi", "scripts", "packages")


def build(n, name):
    gen_playbook.main("python")
    st = tempfile.mkdtemp(prefix="qos-diag-")
    for f in ("playbook.conf", "playbook.png"):
        shutil.copy(os.path.join(PB, f), st)
    os.makedirs(os.path.join(st, "Configuration"))
    ex = os.path.join(st, "Executables")
    os.makedirs(ex)
    open(os.path.join(ex, "placeholder.txt"), "w").write("diagnostic\n")
    if n == 1:
        open(os.path.join(st, "Configuration", "custom.yml"), "w").write(MIN_YML)
    else:
        shutil.copy(os.path.join(PB, "Configuration", "custom.yml"), os.path.join(st, "Configuration"))
    if n >= 3:
        shutil.copy(os.path.join(PB, "Executables", "bootstrap.ps1"), ex)
    if n >= 4:
        app = os.path.join(ex, "app")
        shutil.copytree(os.path.join(ROOT, "src"), os.path.join(app, "src"), ignore=IGN)
        shutil.copytree(os.path.join(ROOT, "resources"), os.path.join(app, "resources"), ignore=IGN if n == 5 else SLIM)
    out = os.path.abspath(os.path.join(OUT, name))
    if os.path.exists(out):
        os.remove(out)
    subprocess.check_call(["zip", "-r", "-X", "-q", "-P", "malte", out, "."], cwd=st)
    shutil.rmtree(st, ignore_errors=True)
    print("built", name, os.path.getsize(out) // 1024, "KB")


for i, nm in ((1, "test-1-metadata-only.apbx"), (2, "test-2-plus-yaml.apbx"), (3, "test-3-plus-bootstrap.apbx"),
              (4, "test-4-plus-app-no-TI-no-packages.apbx"), (5, "test-5-everything.apbx")):
    build(i, nm)
