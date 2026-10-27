"""
NVIDIA profile import via NVIDIA Profile Inspector (MIT, bundled at build time into resources/nvidia/pi).
Before importing, the user's current customized profile settings are exported so they can be re-imported.
Profile Inspector cannot delete a profile, so a full reset to driver defaults needs NVIDIA Control Panel.
"""
import shutil
import uuid
from pathlib import Path

from . import paths

EXE = "nvidiaProfileInspector.exe"


def pi_dir():
    return paths.res("nvidia", "pi")


def available():
    return (pi_dir() / EXE).exists()


def _copy_work():
    work = paths.TMP_DIR / f"nvpi-{uuid.uuid4().hex[:8]}"
    shutil.copytree(pi_dir(), work)
    return work


def import_nip(system, nip, log=print):
    work = _copy_work()
    try:
        rc, out = system.run([str(work / EXE), "-silentImport", str(nip)], timeout=180)
        return rc, out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def apply_op(op, ctx):
    from .ops import OpError
    if not available():
        raise OpError("NVIDIA Profile Inspector is not bundled in this build")
    snap = {}
    work = _copy_work()
    try:
        before = paths.SNAP_DIR / "nvidia-before.nip"
        ctx.system.run([str(work / EXE), "-exportCustomized"], timeout=180)
        made = sorted(work.glob("*.nip"), key=lambda f: f.stat().st_mtime)
        if made:
            paths.SNAP_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(made[-1], before)
            snap["before"] = str(before)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    rc, out = import_nip(ctx.system, paths.res("nvidia", "quietOS.nip"), ctx.log)
    if rc != 0:
        raise OpError(f"Profile Inspector exited with {rc}: {out[-200:]}")
    return snap


def revert_op(op, snap, ctx):
    from .ops import OpError
    before = snap.get("before")
    if before and Path(before).exists():
        rc, out = import_nip(ctx.system, before, ctx.log)
        if rc != 0:
            raise OpError(f"could not re-import previous profile (exit {rc})")
    else:
        ctx.log("    No earlier NVIDIA settings were customized. To reset fully: NVIDIA Control Panel > Manage 3D settings > Restore.", "warn")
