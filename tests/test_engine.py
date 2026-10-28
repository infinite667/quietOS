import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
_tmp = tempfile.mkdtemp(prefix="qos-test-")
os.environ["QUIETOS_DATA"] = _tmp
os.environ["QUIETOS_NO_REFRESH"] = "1"
os.environ["QUIETOS_WINDIR"] = str(Path(_tmp) / "win")

from quietos import hardware, tweaks, updates  # noqa: E402
from quietos.engine import Engine             # noqa: E402
from quietos.state import State               # noqa: E402
from quietos.system import FakeSystem         # noqa: E402

MM = r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"


def make(build=26100, laptop=False, nvidia=False, cpu="Intel(R) Core(TM) i7-8700K"):
    sysx = FakeSystem(build=build)
    logs = []
    state = State(path=Path(tempfile.mkdtemp(dir=_tmp)) / "state.json")
    eng = Engine(system=sysx, state=state, log=lambda m, t="out": logs.append((t, m)))
    eng._hw = {"build": build, "cpu": hardware.parse_cpu(cpu), "laptop": laptop,
               "gpus": [{"name": "NVIDIA GeForce RTX 4070", "vendor": "NVIDIA"}] if nvidia else [],
               "disks": [], "plan": "", "edition": "Pro", "os": "", "mem_gb": 16}
    return eng, sysx, logs


class CatalogueTests(unittest.TestCase):
    def test_counts_and_ids(self):
        self.assertGreater(len(tweaks.TWEAKS), 90)
        self.assertEqual(len(tweaks.BY_ID), len(tweaks.TWEAKS))
        for m in tweaks.MODES:
            self.assertTrue(tweaks.effective_ids(m) is not None)
        # modes are cumulative (except power_quiet which is optimized-only)
        n, o, g, x = (len(tweaks.effective_ids(m)) for m in tweaks.MODES)
        self.assertEqual(n, 1)
        self.assertTrue(n < o < g <= x)
        self.assertIn("power_quiet", tweaks.effective_ids("optimized"))
        self.assertNotIn("power_quiet", tweaks.effective_ids("gaming"))
        self.assertIn("power_ultra", tweaks.effective_ids("gaming"))
        self.assertNotIn("svc_xbox", tweaks.effective_ids("extreme"))     # Xbox services never by default
        self.assertNotIn("appx_xbox", tweaks.effective_ids("extreme"))

    def test_every_op_is_known(self):
        from quietos import ops
        for t in tweaks.TWEAKS:
            for op in t["ops"]:
                self.assertIn(op["t"], ops.OPS, t["id"])

    def test_cpu_parsing(self):
        self.assertEqual(hardware.parse_cpu("Intel(R) Core(TM) i7-8700K CPU @ 3.70GHz")["gen"], 8)
        self.assertEqual(hardware.parse_cpu("13th Gen Intel(R) Core(TM) i9-13900K")["gen"], 13)
        self.assertTrue(hardware.parse_cpu("AMD Ryzen 7 3700X 8-Core Processor")["mitigation_benefit"])
        self.assertFalse(hardware.parse_cpu("AMD Ryzen 7 7800X3D")["mitigation_benefit"])
        self.assertIsNone(hardware.parse_cpu("Unknown CPU")["mitigation_benefit"])


class ModeTests(unittest.TestCase):
    def test_sysmain_only_on_ssd_only(self):
        eng, _, _ = make()
        eng._hw["disks"] = [{"name": "a", "kind": "NVMe", "gb": 1000}, {"name": "b", "kind": "HDD", "gb": 2000}]
        self.assertIn("svc_sysmain", eng.apply_mode("extreme")["skipped"])
        eng2, _, _ = make()
        eng2._hw["disks"] = [{"name": "a", "kind": "NVMe", "gb": 1000}]
        self.assertIn("svc_sysmain", eng2.apply_mode("extreme")["applied"])

    def test_apply_and_revert_registry(self):
        eng, sysx, logs = make()
        sysx.reg_write(MM, "SystemResponsiveness", "REG_DWORD", 20)       # pre-existing user value
        s = eng.apply_mode("optimized")
        self.assertFalse(s["failed"], s["failed"])
        self.assertEqual(sysx.reg_read(MM, "SystemResponsiveness")[1], 10)
        # back to normal restores the original value
        eng.apply_mode("normal")
        self.assertEqual(sysx.reg_read(MM, "SystemResponsiveness")[1], 20)
        self.assertEqual(eng.state.applied_ids(), {"theme_dark"})

    def test_idempotent(self):
        eng, sysx, _ = make()
        eng.apply_mode("gaming")
        s2 = eng.apply_mode("gaming")
        self.assertEqual(s2["applied"], [])
        self.assertEqual(s2["reverted"], [])

    def test_gaming_to_optimized_swaps_power_plans(self):
        eng, sysx, _ = make()
        eng.apply_mode("gaming")
        self.assertIn("power_ultra", eng.state.applied_ids())
        s = eng.apply_mode("optimized")
        self.assertIn("power_ultra", s["reverted"])
        self.assertIn("power_quiet", s["applied"])
        self.assertNotIn("remove_edge", eng.state.applied_ids())

    def test_conditions(self):
        eng, _, _ = make(laptop=True, nvidia=False)
        s = eng.apply_mode("gaming")
        skipped = {t: eng.state.data["applied"][t]["skipped"] for t in s["skipped"]}
        self.assertIn("hibernate_off", skipped)            # laptop
        self.assertIn("nvidia_profile", skipped)            # no NVIDIA GPU
        eng2, _, _ = make(nvidia=True, cpu="AMD Ryzen 7 7800X3D")
        s2 = eng2.apply_mode("gaming")
        self.assertIn("mitigations_off", s2["skipped"])     # new CPU: left on
        eng3, _, _ = make(cpu="Intel(R) Core(TM) i7-8700K")
        s3 = eng3.apply_mode("gaming")
        self.assertIn("mitigations_off", s3["applied"])     # old CPU: applied

    def test_build_gating(self):
        eng, _, _ = make(build=19045)
        s = eng.apply_mode("gaming")
        self.assertIn("telemetry_package", s["skipped"])    # needs build >= 26100
        self.assertIn("ai_policies", s["skipped"])

    def test_keep_and_include_options(self):
        eng, _, _ = make()
        from quietos import cli
        cli.cmd_opt(eng, "keep", "edge")
        cli.cmd_opt(eng, "remove", "xbox-apps")
        s = eng.apply_mode("gaming")
        self.assertNotIn("remove_edge", eng.state.applied_ids())
        self.assertIn("appx_xbox", eng.state.applied_ids())

    def test_svchost_split_and_services(self):
        eng, sysx, _ = make()
        svc = r"HKLM\SYSTEM\CurrentControlSet\Services\%s"
        for name in ("Foo", "XblAuthManager", "DiagTrack"):
            sysx.reg_write(svc % name, "Start", "REG_DWORD", 2)
        eng.apply_mode("extreme")
        self.assertEqual(sysx.reg_read(svc % "Foo", "SvcHostSplitDisable")[1], 1)
        self.assertIsNone(sysx.reg_read(svc % "XblAuthManager", "SvcHostSplitDisable"))
        self.assertEqual(sysx.reg_read(svc % "DiagTrack", "Start")[1], 4)
        eng.apply_mode("normal")
        self.assertIsNone(sysx.reg_read(svc % "Foo", "SvcHostSplitDisable"))
        self.assertEqual(sysx.reg_read(svc % "DiagTrack", "Start")[1], 2)

    def test_revert_all_restores_everything(self):
        eng, sysx, _ = make()
        sysx.reg_write(MM, "SystemResponsiveness", "REG_DWORD", 20)
        before = dict(sysx.regs)
        eng.apply_mode("extreme")
        eng.revert_all()
        # every key that existed before is back to its original value
        for k, v in before.items():
            self.assertEqual(sysx.regs.get(k), v, k)
        self.assertEqual(eng.state.data["defender"]["state"], "present")
        self.assertEqual(eng.state.data["updates"]["state"], "normal")


class DefenderUpdateTests(unittest.TestCase):
    def test_defender_toggle(self):
        eng, sysx, logs = make()
        eng.apply_mode("gaming")
        self.assertEqual(eng.state.data["defender"]["state"], "removed")
        self.assertEqual(eng.state.data["defender"]["method"], "package")
        ok, msg = eng.set_defender("present")
        self.assertTrue(ok, msg)
        self.assertEqual(eng.state.data["defender"]["state"], "present")
        self.assertTrue(eng.state.data["defender"]["pending_restart"])

    def test_tamper_protection_blocks(self):
        eng, sysx, _ = make()
        sysx.reg_write(r"HKLM\SOFTWARE\Microsoft\Windows Defender\Features", "TamperProtection", "REG_DWORD", 5)
        ok, msg = eng.set_defender("removed")
        self.assertFalse(ok)
        self.assertIn("Tamper Protection", msg)

    def test_old_build_uses_policy_method(self):
        eng, sysx, _ = make(build=22631)
        sysx.reg_write(r"HKLM\SYSTEM\CurrentControlSet\Services\WinDefend", "Start", "REG_DWORD", 2)
        ok, msg = eng.set_defender("removed")
        self.assertTrue(ok, msg)
        self.assertEqual(eng.state.data["defender"]["method"], "policy")
        self.assertEqual(sysx.reg_read(r"HKLM\SYSTEM\CurrentControlSet\Services\WinDefend", "Start")[1], 4)
        eng.set_defender("present")
        self.assertEqual(sysx.reg_read(r"HKLM\SYSTEM\CurrentControlSet\Services\WinDefend", "Start")[1], 2)

    def test_updates_states(self):
        eng, sysx, _ = make()
        pol = r"HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU"
        eng.set_updates("paused", 30)
        self.assertEqual(sysx.reg_read(pol, "AUOptions")[1], 2)
        self.assertIn("windowsupdate", sysx.reg_read(
            r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer", "SettingsPageVisibility")[1])
        ux = r"HKLM\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
        self.assertTrue(sysx.reg_read(ux, "PauseUpdatesExpiryTime")[1].endswith("Z"))
        updates.open_window(sysx, eng.state, 6)
        self.assertIsNone(sysx.reg_read(pol, "AUOptions"))               # pause lifted during the window
        eng.state.data["updates"]["window_until"] = 1                     # window expired
        self.assertEqual(updates.maintain(sysx, eng.state), "re-paused after update window")
        self.assertEqual(sysx.reg_read(pol, "AUOptions")[1], 2)
        eng.set_updates("normal")
        self.assertIsNone(sysx.reg_read(pol, "AUOptions"))
        self.assertIsNone(sysx.reg_read(r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer", "SettingsPageVisibility"))

    def test_hidden_pages_keep_foreign_entries(self):
        eng, sysx, _ = make()
        key = r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"
        sysx.reg_write(key, "SettingsPageVisibility", "REG_SZ", "hide:recovery;maps")
        eng.set_updates("paused", 30)
        eng.set_updates("normal")
        self.assertEqual(sysx.reg_read(key, "SettingsPageVisibility")[1], "hide:recovery;maps")


class MetricsTests(unittest.TestCase):
    def test_compare(self):
        from quietos import metrics
        rows = metrics.compare({"processes": 200, "ram_used_mb": 4000}, {"processes": 150, "ram_used_mb": 3000})
        self.assertEqual(rows[0][4], -25.0)


if __name__ == "__main__":
    unittest.main(verbosity=1)


class BuildFilterTests(unittest.TestCase):
    def test_end_task_is_windows_11_only(self):
        eng, sysx, _ = make(build=19045)
        eng.apply_mode("optimized")
        key = r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced\TaskbarDeveloperSettings"
        self.assertIsNone(sysx.reg_read(key, "TaskbarEndTask"))
        eng2, sysx2, _ = make(build=26100)
        eng2.apply_mode("optimized")
        self.assertEqual(sysx2.reg_read(key, "TaskbarEndTask")[1], 1)
        eng2.apply_mode("normal")
        self.assertIsNone(sysx2.reg_read(key, "TaskbarEndTask"))


class ClassicMenuTests(unittest.TestCase):
    def test_classic_menu_applies_and_cleans_up(self):
        eng, sysx, _ = make(build=26100)
        key = r"HKCU\Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32"
        s = eng.apply_mode("normal", include=["classic_menu"])
        self.assertIn("classic_menu", s["applied"])
        self.assertTrue(sysx.reg_key_exists(key))
        self.assertEqual(sysx.reg_read(key, ""), ("REG_SZ", ""))
        eng.apply_mode("normal", exclude=["classic_menu"], include=[])
        self.assertFalse(sysx.reg_key_exists(key))

    def test_classic_menu_skipped_on_windows_10(self):
        eng, sysx, _ = make(build=19045)
        s = eng.apply_mode("normal", include=["classic_menu"])
        self.assertIn("classic_menu", s["skipped"])


class ThemeTests(unittest.TestCase):
    ACC = r"HKCU\Software\Microsoft\Windows\DWM"
    EXP = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent"
    PERS = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"

    def test_storm_accent_is_written_and_the_taskbar_does_not_use_the_accent(self):
        from quietos import theme
        eng, sysx, _ = make()
        sysx.reg_write(self.ACC, "AccentColor", "REG_DWORD", 0xFFD77800)          # Windows' default blue
        sysx.reg_write(self.PERS, "ColorPrevalence", "REG_DWORD", 1)
        eng.apply_mode("normal")
        self.assertEqual(sysx.reg_read(self.PERS, "ColorPrevalence")[1], 0)       # no accent colour on Start and the taskbar
        self.assertEqual(sysx.reg_read(self.PERS, "AppsUseLightTheme")[1], 0)
        self.assertEqual(sysx.reg_read(self.PERS, "SystemUsesLightTheme")[1], 0)
        self.assertEqual(sysx.reg_read(self.ACC, "AccentColor")[1], theme.STORM_ABGR)
        self.assertEqual(sysx.reg_read(self.EXP, "AccentColorMenu")[1], theme.STORM_ABGR)
        self.assertEqual(sysx.reg_read(self.ACC, "ColorizationColor")[1], theme.STORM_ARGB)
        self.assertEqual(sysx.reg_read(r"HKCU\Control Panel\Desktop", "AutoColorization")[1], 0)

    def test_storm_is_the_windows_preset_and_the_palette_is_32_bytes(self):
        from quietos import theme
        self.assertEqual(theme.STORM, (0x4C, 0x4A, 0x48))                         # the preset named "Storm", #4C4A48
        self.assertEqual(len(theme.STORM_PALETTE_HEX), 64)                        # 8 swatches x 4 bytes
        self.assertEqual(theme.STORM_PALETTE_HEX[24:32], "4C4A4800")              # the accent itself is the 4th swatch
        self.assertEqual(theme.STORM_ABGR, 0xFF484A4C)                            # AABBGGRR

    def test_accent_values_come_after_the_theme_is_activated(self):
        ops = tweaks.BY_ID["theme_dark"]["ops"]
        kinds = [o["t"] for o in ops]
        storm = next(i for i, o in enumerate(ops) if o["t"] == "reg" and o.get("name") == "AccentColorMenu")
        self.assertLess(kinds.index("theme"), storm)
        self.assertEqual(ops[[o.get("name") for o in ops].index("AccentPalette")]["type"], "REG_BINARY")

    def test_the_old_near_black_accent_from_0_2_1_is_still_cleaned_up(self):
        eng, sysx, _ = make()
        sysx.reg_write(self.ACC, "AccentColor", "REG_DWORD", 0xFF0F0D0B)
        eng.apply_mode("normal")
        from quietos import theme
        self.assertEqual(sysx.reg_read(self.ACC, "AccentColor")[1], theme.STORM_ABGR)

    def test_undo_brings_the_previous_accent_back(self):
        eng, sysx, _ = make()
        sysx.reg_write(self.ACC, "AccentColor", "REG_DWORD", 0xFF123456)
        eng.apply_mode("normal")
        eng.revert_all()
        self.assertEqual(sysx.reg_read(self.ACC, "AccentColor")[1], 0xFF123456)


class V10Tests(unittest.TestCase):
    SVC = r"HKLM\SYSTEM\CurrentControlSet\Services\%s"
    DG = r"HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard"
    MM = r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management"

    def _services(self, sysx, names, start=2):
        for n in names:
            sysx.reg_write(self.SVC % n, "Start", "REG_DWORD", start)

    def test_browser_updaters_become_start_on_demand_not_disabled(self):
        eng, sysx, _ = make()
        self._services(sysx, ["GoogleUpdaterService147.0.7690.0", "GoogleUpdaterInternalService147.0.7690.0",
                              "gupdate", "gupdatem", "brave", "bravem", "SomethingElse", "BraveElevationService"])
        eng.apply_mode("gaming")
        for n in ("GoogleUpdaterService147.0.7690.0", "GoogleUpdaterInternalService147.0.7690.0", "gupdate", "gupdatem", "brave", "bravem"):
            self.assertEqual(sysx.reg_read(self.SVC % n, "Start")[1], 3, n)        # 3 = manual: in-browser updates still work
        for n in ("SomethingElse", "BraveElevationService"):
            self.assertEqual(sysx.reg_read(self.SVC % n, "Start")[1], 2, n)        # nothing else is touched
        self.assertEqual(sysx.reg_read(r"HKLM\SOFTWARE\Policies\Google\Update", "UpdateDefault")[1], 2)
        self.assertEqual(sysx.reg_read(r"HKLM\SOFTWARE\Policies\Google\Update", "AutoUpdateCheckPeriodMinutes")[1], 0)
        self.assertEqual(sysx.reg_read(r"HKLM\SOFTWARE\Policies\Mozilla\Firefox", "AppAutoUpdate")[1], 0)

    def test_browser_updaters_are_restored_on_undo(self):
        eng, sysx, _ = make()
        self._services(sysx, ["GoogleUpdaterService9.9", "brave"], start=2)
        eng.apply_mode("gaming")
        eng.apply_mode("optimized")
        self.assertEqual(sysx.reg_read(self.SVC % "brave", "Start")[1], 2)
        self.assertEqual(sysx.reg_read(self.SVC % "GoogleUpdaterService9.9", "Start")[1], 2)

    def test_browser_updaters_are_not_in_optimized_but_are_in_gaming_and_extreme(self):
        self.assertNotIn("browser_updaters_manual", tweaks.effective_ids("optimized"))
        self.assertIn("browser_updaters_manual", tweaks.effective_ids("gaming"))
        self.assertIn("browser_updaters_manual", tweaks.effective_ids("extreme"))

    def test_vendor_helpers_only_in_extreme(self):
        self.assertNotIn("svc_vendor_helpers", tweaks.effective_ids("gaming"))
        self.assertIn("svc_vendor_helpers", tweaks.effective_ids("extreme"))
        eng, sysx, _ = make()
        self._services(sysx, ["NahimicService", "A-Volute Nahimic", "RtkAudioUniversalService", "AudioSrv", "LenovoFnAndFunctionKeys"])
        eng.apply_mode("extreme")
        for n in ("NahimicService", "A-Volute Nahimic", "RtkAudioUniversalService"):
            self.assertEqual(sysx.reg_read(self.SVC % n, "Start")[1], 3, n)
        for n in ("AudioSrv", "LenovoFnAndFunctionKeys"):
            self.assertEqual(sysx.reg_read(self.SVC % n, "Start")[1], 2, n)       # Windows audio and the Lenovo Fn keys stay

    def test_anticheat_tweaks_are_never_part_of_a_mode(self):
        ac = {t["id"] for t in tweaks.TWEAKS if t["category"] == "Anti-cheat"}
        self.assertEqual(ac, {"ac_memory_integrity", "ac_driver_blocklist", "ac_cpu_mitigations"})
        for m in tweaks.MODES:
            self.assertTrue(ac.isdisjoint(tweaks.effective_ids(m)), m)

    def test_conflicts_point_at_real_tweaks_and_the_anticheat_one_wins(self):
        for t in tweaks.TWEAKS:
            for c in t.get("conflicts", []):
                self.assertIn(c, tweaks.BY_ID)
        g = tweaks.effective_ids("gaming")
        self.assertIn("vbs_off", g)
        both = tweaks.effective_ids("gaming", {"include": ["ac_memory_integrity", "ac_cpu_mitigations"]})
        self.assertNotIn("vbs_off", both)
        self.assertNotIn("mitigations_off", both)

    def test_turning_anticheat_on_undoes_vbs_off_and_turning_it_off_restores_the_default(self):
        eng, sysx, _ = make()
        sysx.reg_write(self.DG, "EnableVirtualizationBasedSecurity", "REG_DWORD", 1)      # the Windows default on this PC
        eng.apply_mode("gaming")
        self.assertEqual(sysx.reg_read(self.DG, "EnableVirtualizationBasedSecurity")[1], 0)   # default Gaming: VBS off
        eng.apply_mode("gaming", include=["ac_memory_integrity"])
        self.assertEqual(sysx.reg_read(self.DG, "EnableVirtualizationBasedSecurity")[1], 1)   # anti-cheat ready
        self.assertEqual(sysx.reg_read(self.DG + r"\Scenarios\HypervisorEnforcedCodeIntegrity", "Enabled")[1], 1)
        eng.apply_mode("gaming", include=[])
        self.assertEqual(sysx.reg_read(self.DG, "EnableVirtualizationBasedSecurity")[1], 0)   # back to the Gaming default
