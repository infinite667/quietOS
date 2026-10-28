"""Locations used by quietOS. Everything can be redirected with QUIETOS_DATA for tests."""
import os
import sys
from pathlib import Path

from . import APP_NAME

IS_WIN = os.name == "nt"
FROZEN = getattr(sys, "frozen", False)


def resource_dir() -> Path:
    """Bundled resources (scripts, packages, theme, nvidia, power)."""
    if FROZEN:
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "resources"
    return Path(__file__).resolve().parents[2] / "resources"


def _data_root() -> Path:
    override = os.environ.get("QUIETOS_DATA")
    if override:
        return Path(override)
    if IS_WIN:
        return Path(os.environ.get("ProgramData", r"C:\ProgramData")) / APP_NAME
    return Path.home() / ".quietos-dev"


DATA_DIR = _data_root()
STATE_DIR = DATA_DIR / ".state"          # hidden; holds state.json and snapshots
STATE_FILE = STATE_DIR / "state.json"
SNAP_DIR = STATE_DIR / "snapshots"
LOG_DIR = DATA_DIR / "logs"
TMP_DIR = DATA_DIR / "tmp"
PACKAGE_DIR = DATA_DIR / "packages"      # extracted CABs, repair source


def ensure_dirs():
    for d in (DATA_DIR, STATE_DIR, SNAP_DIR, LOG_DIR, TMP_DIR):
        d.mkdir(parents=True, exist_ok=True)


def res(*parts) -> Path:
    return resource_dir().joinpath(*parts)
