"""Static checks for the PowerShell menu. There is no PowerShell in the build environment, so these catch typos and
wiring mistakes (undefined functions, missing operation handlers, wrong line endings, non-ASCII), not logic errors.
The real test is `quietOS-Menu.cmd selftest` on Windows."""
import glob
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

BUILTIN = set("""Add-Content Add-Type Clear-Host Copy-Item Disable-ScheduledTask Disable-WindowsOptionalFeature Enable-ScheduledTask
Enable-WindowsOptionalFeature Expand-Archive Get-AppxPackage Get-AppxProvisionedPackage Get-AuthenticodeSignature Get-ChildItem
Get-CimInstance Get-Content Get-Date Get-ItemProperty Get-FileHash Get-PhysicalDisk Get-Process Get-ScheduledTask Get-Service Get-WindowsOptionalFeature
Get-WindowsPackage Group-Object Invoke-WebRequest Join-Path Measure-Object Move-Item New-Item New-Object New-ScheduledTaskAction
New-ScheduledTaskPrincipal New-ScheduledTaskSettingsSet New-ScheduledTaskTrigger Out-Null Out-String Read-Host Register-ScheduledTask
Remove-AppxPackage Remove-AppxProvisionedPackage Remove-Item Select-Object Set-Content Sort-Object Start-Process Start-Sleep Stop-Process Test-Path
Unregister-ScheduledTask Where-Object Write-Host""".split())


def ps_files():
    return sorted(glob.glob(str(ROOT / "menu" / "**" / "*.ps1"), recursive=True))


class MenuStaticChecks(unittest.TestCase):
    def test_sanity_checker_passes_on_every_script(self):
        import lint_ps
        for f in ps_files():
            self.assertEqual(lint_ps.check(f), [], f)

    def test_launcher_is_crlf_and_clean(self):
        raw = (ROOT / "menu" / "quietOS-Menu.cmd").read_bytes()
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))
        self.assertNotIn(b"x27", raw)
        self.assertIn(b"quietos.ps1", raw)

    def test_every_called_function_is_defined_or_builtin(self):
        text, defs = "", set()
        for f in ps_files():
            s = Path(f).read_text()
            text += s + "\n"
            defs |= set(re.findall(r"^\s*function\s+([A-Za-z][\w-]*)", s, re.M))
        t = re.sub(r"@'\n.*?\n'@", "", text, flags=re.S)
        t = re.sub(r"^\s*#.*$", "", t, flags=re.M)
        t = re.sub(r"'(?:[^']|'')*'", "''", t)
        t = re.sub(r'"(?:[^"`]|`.)*"', '""', t)
        calls = set(re.findall(r"(?<![\w$.\\/-])([A-Z][a-z]+-[A-Z][A-Za-z]+)\b", t))
        unknown = sorted(c for c in calls if c not in defs and c not in BUILTIN)
        self.assertEqual(unknown, [], "functions called but never defined (typo?)")

    def test_every_operation_type_in_the_catalogue_has_a_handler(self):
        import export_catalog
        ops_src = (ROOT / "menu" / "lib" / "ops.ps1").read_text()
        apply_types = set(re.findall(r"'(\w+)' \{ return \(Op-\w+Apply \$op\) \}", ops_src))
        revert_types = set(re.findall(r"'(\w+)' \{ Op-\w+Revert \$op \$snap \}", ops_src))
        used = {op["t"] for t in export_catalog.build()["tweaks"] for op in t["ops"]}
        self.assertTrue(used <= apply_types, used - apply_types)
        self.assertTrue(used <= revert_types, used - revert_types)
        defs = set()
        for f in ps_files():
            defs |= set(re.findall(r"^\s*function\s+([A-Za-z][\w-]*)", Path(f).read_text(), re.M))
        for fn in re.findall(r"\(?(Op-\w+(?:Apply|Revert))", ops_src):
            self.assertIn(fn, defs, fn)

    def test_catalogue_export_is_complete_and_json_safe(self):
        import export_catalog
        cat = export_catalog.build()
        text = json.dumps(cat, ensure_ascii=True)
        self.assertTrue(text.isascii())
        back = json.loads(text)
        self.assertEqual(len(back["tweaks"]), len(cat["tweaks"]))
        self.assertEqual(set(back["expected_counts"]), set(back["modes"]))
        for key in ("keep_map", "remove_map", "default_settings", "mode_blurb"):
            self.assertIn(key, back)

    def test_two_pass_support_is_wired_up(self):
        ops_src = (ROOT / "menu" / "lib" / "ops.ps1").read_text()
        eng = (ROOT / "menu" / "lib" / "engine.ps1").read_text()
        sysp = (ROOT / "menu" / "lib" / "system.ps1").read_text()
        self.assertIn("function Get-OpScope", ops_src)
        for fn in ("Invoke-CompleteTweak", "Get-OpScope $op"):
            self.assertIn(fn, eng)
        self.assertIn("'deferred'", eng.replace("deferred = $true", "'deferred'"))
        self.assertIn("Test-IsSystem", sysp)                          # no helper needed when already SYSTEM/TrustedInstaller
        self.assertIn("$script:TiBroken", sysp)                       # fail fast when the helper does not answer

    def test_app_removal_runs_in_the_trustedinstaller_pass_with_a_user_fallback(self):
        ops_src = (ROOT / "menu" / "lib" / "ops.ps1").read_text()
        eng = (ROOT / "menu" / "lib" / "engine.ps1").read_text()
        self.assertIn("'appx' { return 'system' }", ops_src)           # like Atlas and Sapphire: privilege TrustedInstaller
        for fn in ("Stop-PackageProcesses", "Op-AppxLeftovers", "NonRemovable"):
            self.assertIn(fn, ops_src)
        for fn in ("Invoke-AppxFinish", "Clear-StartMenuCache", "Invoke-AutoRepair"):
            self.assertIn(fn, eng + (ROOT / "menu" / "lib" / "verify.ps1").read_text())

    def test_the_apps_people_expect_gone_are_in_the_removal_lists(self):
        import export_catalog
        names = {n.lower() for t in export_catalog.build()["tweaks"] for o in t["ops"] if o["t"] == "appx" for n in o["names"]}
        for want in ("microsoft.copilot*", "microsoft.549981c3f5f10*", "microsoft.windows.cortana*", "microsoft.skypeapp*",
                     "microsoft.xboxapp*", "microsoft.xboxgamingoverlay*", "microsoft.gamingapp*", "msteams*", "microsoftteams*"):
            self.assertIn(want, names)

    def test_appx_gate_and_extreme_grouping_are_selective(self):
        ops = (ROOT / 'menu/lib/ops.ps1').read_text()
        eng = (ROOT / 'menu/lib/engine.ps1').read_text()
        ver = (ROOT / 'menu/lib/verify.ps1').read_text()
        self.assertIn('PackageTypeFilter', ops)
        self.assertIn('Remove-AppxProvisionedPackage -Online', ops)
        self.assertIn('Get-QAppxState $op', ver)
        self.assertIn('Invoke-AppxFinish $plan.Target', eng)
        self.assertIn("throw 'AppX verification failed", eng)
        self.assertIn('Get-CimInstance -ClassName Win32_Service', ops)
        self.assertIn(' -band 32', ops)

    def test_v06_experimental_operations_and_menu_are_wired(self):
        from quietos import tweaks
        self.assertEqual(tweaks.APP_VERSION if hasattr(tweaks, 'APP_VERSION') else __import__('quietos').APP_VERSION, '0.7.0')
        self.assertIn('search_web_results_off', tweaks.effective_ids('optimized'))
        self.assertIn('appx_ai_components', tweaks.effective_ids('extreme'))
        core = tweaks.BY_ID['appx_crossdevice']['ops'][0]['names']
        self.assertFalse(any(__import__('fnmatch').fnmatchcase('MicrosoftWindows.CrossDeviceResume', p) for p in core))
        self.assertNotIn('svc_fabric_ai_optional', tweaks.effective_ids('gaming'))
        self.assertIn('copilot_desktop_msi', tweaks.effective_ids('extreme'))
        self.assertIn('appx_crossdevice_resume', tweaks.effective_ids('extreme'))
        self.assertIn('svc_fabric_ai_optional', tweaks.effective_ids('extreme'))
        self.assertIn('appx_fabric_ai', tweaks.effective_ids('extreme'))
        self.assertNotIn('appx_fabric_ai', tweaks.effective_ids('gaming'))
        op = (ROOT / 'menu/lib/ops.ps1').read_text()
        exe = (ROOT / 'menu/lib/extras.ps1').read_text()
        ver = (ROOT / 'menu/lib/verify.ps1').read_text()
        cli = (ROOT / 'menu/quietos.ps1').read_text()
        self.assertIn("'copilot_desktop' { return 'user' }", op)
        self.assertIn('Get-QCopilotDesktopRecords', exe)
        self.assertIn('msiexec.exe', op)
        self.assertIn('copilot_desktop', ver)
        self.assertIn("'modern-audit'", cli)
        self.assertIn('Save-ModernAudit', (ROOT / 'menu/lib/ui.ps1').read_text())

    def test_experimental_mode_matrix_and_console_opt_in(self):
        from quietos import tweaks
        from quietos.cli import REMOVE_MAP
        mandatory = {'appx_ai_components', 'svc_fabric_ai_optional',
                     'appx_fabric_ai', 'appx_crossdevice_resume', 'copilot_desktop_msi'}
        self.assertTrue(mandatory <= tweaks.effective_ids('extreme'))
        self.assertTrue(mandatory.isdisjoint(tweaks.effective_ids('gaming')))
        self.assertTrue(mandatory.isdisjoint(tweaks.effective_ids('optimized')))
        for group in ('ai-hosts', 'fabric-ai', 'crossdevice-resume', 'copilot-desktop'):
            self.assertIn(group, REMOVE_MAP)
        self.assertEqual(set(REMOVE_MAP['fabric-ai']),
                         {'svc_fabric_ai_optional', 'appx_fabric_ai'})
        # In lower modes individual experimental switches are available in the console.
        self.assertTrue(mandatory <= tweaks.effective_ids('gaming', {'include': list(mandatory)}))

    def test_070_edge_is_local_signed_noninteractive(self):
        from quietos import tweaks
        op = tweaks.BY_ID['remove_edge']['ops'][0]
        self.assertTrue(op['verify_absent'])
        self.assertIn('quietOS-RemoveEdge.ps1', op['apply'])
        script = (ROOT / 'resources/scripts/quietOS-RemoveEdge.ps1').read_text()
        self.assertIn('Get-AuthenticodeSignature', script)
        self.assertIn('--system-level', script)
        self.assertNotIn('Invoke-WebRequest', script)
        self.assertNotIn('Read-Host', script)

    def test_070_null_snapshot_guard_and_dark_theme(self):
        ops = (ROOT / 'menu/lib/ops.ps1').read_text()
        ver = (ROOT / 'menu/lib/verify.ps1').read_text()
        eng = (ROOT / 'menu/lib/engine.ps1').read_text()
        feat = (ROOT / 'menu/lib/features.ps1').read_text()
        from quietos import theme, tweaks
        self.assertIn("return 'invalid'", ops)
        self.assertIn("(Get-OpScope $op) -eq 'invalid'", ver)
        self.assertIn("(Get-OpScope $ops[$i]) -eq 'invalid'", eng)
        self.assertIn('reasserted dark system/taskbar colours', feat)
        self.assertIn('DESKTOP_ICON_OPS', (ROOT / 'src/quietos/theme.py').read_text())
        for guid, val in theme.DESKTOP_ICONS.items():
            for panel in ('NewStartPanel', 'ClassicStartMenu'):
                self.assertTrue(any(x.get('name')==guid and x.get('data')==val and panel in x.get('path','') for x in tweaks.BY_ID['theme_dark']['ops']))

    def test_hotfix_061_copilot_non_msi_does_not_halt(self):
        ops = (ROOT / 'menu/lib/ops.ps1').read_text()
        engine = (ROOT / 'menu/lib/engine.ps1').read_text()
        verify = (ROOT / 'menu/lib/verify.ps1').read_text()
        extra = (ROOT / 'menu/lib/extras.ps1').read_text()
        self.assertIn('function Get-QCopilotMsiProduct', ops)
        self.assertIn('WindowsInstaller', extra)
        self.assertIn('WindowsInstaller', ops)
        self.assertIn('Get-QCopilotDesktopStatus', ops)
        self.assertIn('MANUAL ACTION:', ops)
        self.assertIn('Get-QCopilotDesktopStatus', engine)
        self.assertIn('@($copilot.Msi).Count', engine)
        self.assertIn('@($copilot.Manual).Count', engine)
        self.assertIn('Get-QCopilotDesktopStatus', verify)
        self.assertNotIn('Copilot Win32 uninstall incomplete:', ops)
        self.assertIn('while ($entries.Count -lt $ops.Count)', engine)

    def test_hotfix_061_taskbar_weather_is_build_aware_reversible(self):
        from quietos import tweaks
        w10 = tweaks.BY_ID['taskbar_weather_win10_off']
        w11 = tweaks.BY_ID['taskbar_widgets_win11_off']
        for name in ('optimized', 'gaming', 'extreme'):
            self.assertIn(w10['id'], tweaks.effective_ids(name))
            self.assertIn(w11['id'], tweaks.effective_ids(name))
        self.assertNotIn(w10['id'], tweaks.effective_ids('normal'))
        self.assertEqual(w10['min_build'],19044)
        self.assertEqual(w10['max_build'],19045)
        self.assertEqual(w11['min_build'],22631)
        ops10 = {o['name']: o for o in w10['ops']}
        ops11 = {o['name']: o for o in w11['ops']}
        self.assertEqual(ops10['EnableFeeds']['data'], 0)
        self.assertEqual(ops10['ShellFeedsTaskbarViewMode']['data'], 2)
        self.assertEqual(ops11['AllowNewsAndInterests']['data'], 0)
        self.assertEqual(ops11['TaskbarDa']['data'], 0)
        self.assertEqual(w10['reversible'], 'reversible')
        self.assertEqual(w11['reversible'], 'reversible')

    def test_conditions_used_by_tweaks_are_implemented_in_powershell(self):
        import export_catalog
        extras = (ROOT / "menu" / "lib" / "extras.ps1").read_text()
        for t in export_catalog.build()["tweaks"]:
            if t.get("condition"):
                self.assertIn("'" + t["condition"] + "'", extras, t["condition"])


if __name__ == "__main__":
    unittest.main()
