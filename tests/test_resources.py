import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class Resources(unittest.TestCase):
    def test_bundled_files_exist(self):
        for rel in ("scripts/RunAsTI.cmd", "scripts/quietOS-RemoveEdge.ps1", "scripts/OneDriveRemove.cmd", "scripts/qos-package.ps1",
                    "power/quietOS-Ultra.pow", "theme/quietOS.png", "theme/quietOS.ico", "nvidia/quietOS.nip"):
            self.assertTrue((ROOT / "resources" / rel).exists(), rel)
        self.assertTrue(list((ROOT / "resources" / "packages").glob("Z-Atlas-NoDefender-Package*amd64*.cab")))
        self.assertTrue(list((ROOT / "resources" / "packages").glob("Z-Atlas-NoTelemetry-Package*amd64*.cab")))
        self.assertTrue((ROOT / "playbook" / "playbook.png").exists())

    def test_nip_is_real_utf16_and_parses(self):
        import xml.etree.ElementTree as ET
        raw = (ROOT / "resources" / "nvidia" / "quietOS.nip").read_bytes()
        self.assertEqual(raw[:2], b"\xff\xfe")
        root = ET.fromstring(raw.decode("utf-16").lstrip("\ufeff").split("?>", 1)[1])
        self.assertEqual(len(root.find("Profile").find("Settings")), 96)

    def test_resource_paths_in_tweaks_exist(self):
        import re
        from quietos import tweaks
        for t in tweaks.TWEAKS:
            for op in t["ops"]:
                for key in ("apply", "revert"):
                    for m in re.finditer(r"\{res\}\\\\?([\w\\./-]+)", op.get(key, "") or ""):
                        rel = m.group(1).replace("\\", "/")
                        self.assertTrue((ROOT / "resources" / rel).exists(), rel)

    def test_pow_is_a_registry_hive(self):
        self.assertEqual((ROOT / "resources" / "power" / "quietOS-Ultra.pow").read_bytes()[:4], b"regf")

    def test_python_files_compile(self):
        import py_compile
        for f in list((ROOT / "src").rglob("*.py")) + list((ROOT / "tools").glob("*.py")):
            py_compile.compile(str(f), doraise=True)


if __name__ == "__main__":
    unittest.main()
