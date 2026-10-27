"""The generated playbook must be internally consistent: every wizard option has its action and vice versa,
and every command the playbook runs is accepted by the app's own command line parser."""
import os
import re
import shlex
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
os.environ.setdefault("QUIETOS_DATA", "/tmp/qos-playbook-test")


def _loader():
    class L(yaml.SafeLoader):
        pass

    def construct(loader, suffix, node):
        d = {"_t": suffix.rstrip(":")}
        if isinstance(node, yaml.MappingNode):
            d.update(loader.construct_mapping(node, deep=True))
        return d
    L.add_multi_constructor("!", construct)
    return L


class PlaybookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gen_playbook
        gen_playbook.main()
        cls.conf = ET.parse(ROOT / "playbook" / "playbook.conf").getroot()
        cls.yml = yaml.load((ROOT / "playbook" / "Configuration" / "custom.yml").read_text(encoding="utf-8"), Loader=_loader())

    def options(self):
        return [o.findtext("Name") for o in self.conf.iter() if o.tag in ("RadioOption", "CheckboxOption")]

    def test_conf_basics(self):
        self.assertEqual(self.conf.findtext("Name"), "quietOS")
        builds = [b.text for b in self.conf.find("SupportedBuilds")]
        self.assertEqual(builds, ["19044", "19045", "22631", "26100", "26200", "26300"])
        self.assertTrue(self.conf.findtext("UniqueId"))

    def test_default_options_exist(self):
        names = set(self.options())
        for page in self.conf.iter("RadioPage"):
            self.assertIn(page.get("DefaultOption"), names)

    def test_every_action_option_exists_in_wizard(self):
        names = set(self.options())
        used = {a["option"] for a in self.yml["actions"] if a.get("option")}
        self.assertTrue(used <= names, used - names)

    def test_every_wizard_option_is_handled_or_declared_noop(self):
        used = {a["option"] for a in self.yml["actions"] if a.get("option")}
        noop = {"defender-default", "updates-default", "browser-none"}
        missing = set(self.options()) - used - noop
        self.assertFalse(missing, missing)

    def test_commands_parse_with_the_app_cli(self):
        from quietos import cli
        parser = cli.build_parser()
        n = 0
        for a in self.yml["actions"]:
            if a.get("_t") == "run" and a.get("exe") == "quietOS.exe":
                ns = parser.parse_args(shlex.split(a["args"]))
                n += 1
                if ns.cmd == "opt":
                    if ns.kind == "keep":
                        self.assertIn(ns.value, cli.KEEP_MAP)
                    if ns.kind == "remove":
                        self.assertIn(ns.value, cli.REMOVE_MAP)
        self.assertGreater(n, 20)

    def test_keep_and_remove_maps_point_at_real_tweaks(self):
        from quietos import cli, tweaks
        for m in (cli.KEEP_MAP, cli.REMOVE_MAP):
            for ids in m.values():
                for i in ids:
                    self.assertIn(i, tweaks.BY_ID)

    def test_exactly_one_mode_runs(self):
        modes = [a for a in self.yml["actions"] if a.get("_t") == "run" and "apply-mode" in a.get("args", "")]
        self.assertEqual(len(modes), 4)
        self.assertEqual(len({a["option"] for a in modes}), 4)

    def test_paths_use_one_backslash(self):
        for a in self.yml["actions"]:
            if a.get("path"):
                self.assertEqual(a["path"], "%ProgramFiles%\\quietOS")


if __name__ == "__main__":
    unittest.main()
