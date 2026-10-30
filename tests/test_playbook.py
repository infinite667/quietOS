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
        gen_playbook.main("menu")
        cls.conf = ET.parse(ROOT / "playbook" / "playbook.conf").getroot()
        cls.yml = yaml.load((ROOT / "playbook" / "Configuration" / "custom.yml").read_text(encoding="utf-8"), Loader=_loader())

    def options(self):
        return [o.findtext("Name") for o in self.conf.iter() if o.tag in ("RadioOption", "CheckboxOption")]

    def test_selected_means_remove_and_unselected_means_keep(self):
        pages = list(self.conf.iter('CheckboxPage'))
        self.assertEqual(len(pages), 5)
        boxes = {x.findtext('Name'): x for page in pages for x in page.find('Options')}
        for name in ('remove-edge', 'remove-onedrive', 'remove-outlook', 'remove-teams',
                     'remove-devhome-phone', 'remove-ai', 'remove-photos', 'remove-snipping',
                     'remove-small-tools', 'remove-xbox-apps', 'remove-xbox-overlays',
                     'remove-edge-gameassist'):
            self.assertEqual(boxes[name].get('IsChecked'), 'true', name)
        self.assertEqual(boxes['remove-xbox-services'].get('IsChecked'), 'false')
        for name in ('remove-crossdevice-resume', 'remove-copilot-desktop', 'remove-fabric-ai', 'remove-ai-hosts'):
            self.assertNotIn(name, boxes, 'Experimental features must be menu-only in lower modes')
        calls = self._cli_commands()
        reset_index = next(i for i, (_a, tok) in enumerate(calls) if tok[0] == 'wizard-reset')
        checkbox_index = next(i for i, (_a, tok) in enumerate(calls) if tok[:2] == ['opt','remove-mode'])
        keeps = [tok[-1] for _a,tok in calls if tok[0] == 'wizard-keep']
        for key in ('crossdevice-resume','fabric-ai','ai-hosts','copilot-desktop'):
            self.assertNotIn(key, keeps, 'Cannot override Extreme automatic target: '+key)
        self.assertLess(reset_index, checkbox_index)
        for a, tok in calls:
            if tok[:2] == ['apply-mode','gaming'] and tok[2] == 'user':
                self.assertNotIn('handleExitCodes', a, 'a leftover app must never stop the whole installation')

    def test_070_browser_first_menu_last(self):
        calls = self._cli_commands()
        def find(tok):
            return [i for i, (_, c) in enumerate(calls) if c[:len(tok)] == tok]
        first_browser = find(['browser', 'brave'])[0]
        self.assertLess(first_browser, find(['baseline'])[0])
        self.assertLess(first_browser, find(['wizard-reset'])[0])
        self.assertLess(first_browser, find(['apply-mode', 'extreme', 'system'])[0])
        self.assertLess(find(['apply-mode','extreme','user'])[0], find(['install'])[0])
        self.assertEqual(find(['install']), [len(calls)-1])
        browser = calls[first_browser][0]
        self.assertEqual(browser['handleExitCodes'], {'!0':'halt'})

    def test_wizard_text_is_short(self):
        """1.1: the AME Wizard pages say little; the option names already tell what they do."""
        self.assertEqual(self.conf.findtext("Title"), "quietOS")              # no version in the title (the version lives on GitHub)
        modes = {o.findtext("Name"): o.findtext("Text") for pg in self.conf.iter("RadioPage") for o in pg.iter("RadioOption")}
        self.assertEqual(modes["mode-normal"], "Normal: theme and wallpaper only")
        self.assertEqual(modes["mode-optimized"], "Optimized: privacy and debloating")
        self.assertEqual(modes["mode-gaming"], "Gaming (recommended): gaming focused")
        self.assertEqual(modes["mode-extreme"], "Extreme: maximum debloating, gaming focused")
        pages = list(self.conf.iter("RadioPage")) + list(self.conf.iter("CheckboxPage"))
        for pg in pages:
            self.assertLessEqual(len(pg.get("Description")), 150, pg.get("Description"))
            self.assertIsNone(pg.find("TopLine"))
            for t in pg.iter("Text"):
                self.assertLessEqual(len(t.text), 60, t.text)
        # the Tamper Protection instruction belongs to the playbook's own start page, not to the Defender choice
        defender = [pg for pg in self.conf.iter("RadioPage") if pg.get("DefaultOption") == "defender-default"][0]
        self.assertNotIn("Tamper", defender.get("Description"))
        self.assertIn("Tamper Protection", self.conf.findtext("Description"))
        browser = [pg for pg in self.conf.iter("RadioPage") if pg.get("DefaultOption") == "browser-brave"][0]
        self.assertEqual(browser.get("Description"), "Choose a browser to install.")
        # the Edge download is still disclosed, in one line
        edge = [pg for pg in self.conf.iter("CheckboxPage") if "Edge:" in pg.get("Description")][0]
        self.assertIn("SHA-256", edge.get("Description"))

    def test_conf_has_no_borrowed_identity_and_no_placeholder_links(self):
        """A ProductCode names one specific registered playbook. Carrying another playbook's code made AME Wizard flag quietOS as malicious."""
        raw = (Path(__file__).resolve().parents[1] / "playbook" / "playbook.conf").read_text(encoding="utf-8")
        self.assertNotIn("ProductCode", raw)
        self.assertNotIn("YOUR-USER", raw)
        self.assertIsNone(self.conf.find("ProductCode"))
        self.assertEqual(self.conf.findtext("Name"), "quietOS")
        self.assertTrue(self.conf.findtext("UniqueId"))                    # our own id, not copied from anywhere

    def test_repo_url_is_written_only_when_given(self):
        import gen_playbook
        old = gen_playbook.REPO_URL
        try:
            gen_playbook.REPO_URL = "https://github.com/example/quietos"
            self.assertIn("<Git>https://github.com/example/quietos</Git>", gen_playbook.conf())
            gen_playbook.REPO_URL = ""
            self.assertNotIn("<Git>", gen_playbook.conf())
        finally:
            gen_playbook.REPO_URL = old

    def test_conf_basics(self):
        self.assertEqual(self.conf.findtext("Name"), "quietOS")
        builds = [b.text for b in self.conf.find("SupportedBuilds")]
        self.assertEqual(builds, ["19044", "19045", "22631", "26100", "26200", "26300"])
        self.assertTrue(self.conf.findtext("UniqueId"))

    def test_ame_radio_page_rule(self):
        """AME refuses to load a radio page that has a TopLine/BottomLine and more than 3 options."""
        for page in self.conf.iter("RadioPage"):
            n = len(page.find("Options"))
            if page.find("TopLine") is not None or page.find("BottomLine") is not None:
                self.assertLessEqual(n, 3, page.get("Description"))

    def test_ame_checkbox_page_rule(self):
        """AME refuses to load a checkbox page with more than 4 options."""
        for page in self.conf.iter("CheckboxPage"):
            self.assertLessEqual(len(page.find("Options")), 4, page.get("Description"))

    def test_no_page_is_oversized_at_all(self):
        for page in list(self.conf.iter("RadioPage")) + list(self.conf.iter("CheckboxPage")):
            self.assertLessEqual(len(page.find("Options")), 4)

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

    def _cli_commands(self):
        out = []
        for a in self.yml["actions"]:
            if a.get("_t") == "powerShell" and "-Cli" in a.get("command", ""):
                out.append((a, a["command"].split("-Cli", 1)[1].split()))
        return out

    def test_commands_are_understood_by_the_menu_cli(self):
        from quietos import cli, tweaks
        n = 0
        for a, tok in self._cli_commands():
            n += 1
            cmd = tok[0]
            self.assertIn(cmd, ("install", "baseline", "opt", "apply-mode", "browser", "wizard-reset", "wizard-keep"), tok)
            if cmd == "opt":
                kind, val = tok[1], tok[2]
                self.assertIn(kind, ("keep", "remove", "remove-mode", "defender", "updates", "mitigations"))
                if kind == "keep":
                    self.assertIn(val, cli.KEEP_MAP)
                if kind in ("remove", "remove-mode"):
                    self.assertIn(val, cli.REMOVE_MAP)
                if kind == "defender":
                    self.assertIn(val, ("removed", "present"))
                if kind == "updates":
                    self.assertIn(val, ("normal", "notify", "paused"))
                if kind == "mitigations":
                    self.assertIn(val, ("auto", "keep", "off"))
            if cmd == "wizard-keep":
                self.assertIn(tok[1], cli.KEEP_MAP)
            if cmd == "apply-mode":
                self.assertIn(tok[1], tweaks.MODES)
                self.assertIn(tok[2], ("system", "user"))
            if cmd == "browser":
                self.assertIn(tok[1], ("brave", "chrome", "firefox"))
        self.assertGreater(n, 20)

    def test_commands_use_no_double_quotes(self):
        """AME wraps single-line commands; double quotes inside them are what Atlas had to triple. Avoid them."""
        for a in self.yml["actions"]:
            if a.get("_t") == "powerShell":
                self.assertNotIn('"', a["command"].replace('"!0"', ""), a["command"])

    def test_keep_and_remove_maps_point_at_real_tweaks(self):
        from quietos import cli, tweaks
        for m in (cli.KEEP_MAP, cli.REMOVE_MAP):
            for ids in m.values():
                for i in ids:
                    self.assertIn(i, tweaks.BY_ID)

    def test_each_mode_runs_a_system_pass_then_a_user_pass(self):
        modes = [a for a in self.yml["actions"] if a.get("_t") == "powerShell" and "apply-mode" in a.get("command", "")]
        self.assertEqual(len(modes), 8)
        self.assertEqual(len({a["option"] for a in modes}), 4)
        for opt in {a["option"] for a in modes}:
            pair = [a for a in modes if a["option"] == opt]
            self.assertEqual(len(pair), 2)
            self.assertIn(" system", pair[0]["command"])
            self.assertNotIn("runas", pair[0])                        # AME default = TrustedInstaller
            self.assertIn(" user", pair[1]["command"])
            self.assertEqual(pair[1]["runas"], "currentUserElevated")

    def test_copy_step_runs_first_and_halts_on_failure(self):
        first = [a for a in self.yml["actions"] if a.get("_t") == "powerShell"][0]
        self.assertIn("Copy-Item", first["command"])
        self.assertEqual(first["handleExitCodes"], {"!0": "halt"})

    def test_exe_flavor_also_generates(self):
        import gen_playbook
        gen_playbook.main("exe")
        y = yaml.load((ROOT / "playbook" / "Configuration" / "custom.yml").read_text(encoding="utf-8"), Loader=_loader())
        exes = {a.get("exe") for a in y["actions"] if a.get("_t") == "run"}
        self.assertIn("quietOS.exe", exes)
        gen_playbook.main("python")
        gen_playbook.main("menu")          # leave the default flavor in place


if __name__ == "__main__":
    unittest.main()
