#!/usr/bin/env python3
"""Export the tweak catalogue (single source of truth) to JSON for the PowerShell menu."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from quietos import APP_VERSION, cli, tweaks as T  # noqa: E402


def build():
    return {
        "version": APP_VERSION,
        "modes": T.MODES,
        "mode_blurb": T.MODE_BLURB,
        "default_mode": T.DEFAULT_MODE,
        "default_settings": T.DEFAULT_SETTINGS,
        "keep_map": cli.KEEP_MAP,
        "remove_map": cli.REMOVE_MAP,
        "expected_counts": {m: len(T.effective_ids(m)) for m in T.MODES},
        "tweaks": T.TWEAKS,
    }


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "menu", "data", "catalog.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(build(), f, indent=1, ensure_ascii=True)
    print("wrote", out)
