"""
quietOS power plans.

  quietOS Power Plan  (Optimized)       - based on High Performance, display/sleep untouched
  quietOS Ultra       (Gaming, Extreme) - imports the bundled plan (derived from the owner's plan),
                                          then sets CPU values explicitly so it never depends on defaults

Each plan has a fixed GUID, so applying twice never creates duplicates.
Laptops never get battery (DC) overrides: on a laptop the Ultra plan is built from Ultimate
Performance with AC-only changes instead of importing the full plan.
"""
import re

from . import paths

QUIET_GUID = "7a1c6b20-71e7-4a00-8000-717e70000001"
ULTRA_GUID = "7a1c6b20-71e7-4a00-8000-717e70000002"

HIGH_PERF = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"

NAMES = {
    "quiet": ("quietOS Power Plan", "The high-performance power plan of quietOS."),
    "ultra": ("quietOS Ultra", "The ultimate performance a Windows device can deliver."),
}

SUB_DISK = "0012ee47-9041-4b5d-9b77-535fba8b1442"
SUB_USB = "2a737441-1930-4402-8d77-b2bebba308a3"
SUB_PCIE = "501a4d13-42af-4429-9fd1-a8218c268e20"
SUB_CPU = "54533251-82be-4824-96c1-47b60b740d00"
SUB_DISPLAY = "7516b95f-f776-4464-8c53-06167f40cc99"

# (subgroup, setting, AC value, comment)
QUIET_AC = [
    (SUB_USB, "48e6b7a6-50f5-4782-a5d4-53bb8f07e226", 0, "USB selective suspend off"),
    (SUB_USB, "d4e98f31-5ffe-4ce1-be31-1b38b384c009", 0, "USB 3 link power management off"),
    (SUB_DISK, "d3d55efd-c1ff-424e-9dc3-441be7833010", 0, "secondary NVMe idle timeout 0"),
    (SUB_DISK, "d639518a-e56d-4345-8af2-b9f32fb26109", 0, "primary NVMe idle timeout 0"),
]
ULTRA_AC = QUIET_AC + [
    (SUB_PCIE, "ee12f906-d277-404b-b6da-e5fa1a576df5", 0, "PCIe link state power management off"),
    (SUB_DISK, "6738e2c4-e8a5-4a42-b16a-e040e769756e", 0, "hard disk never turns off"),
    (SUB_DISK, "fc7372b6-ab2d-43ee-8797-15e9841f2cca", 0, "NVMe NOPPME off (Atlas extra, to be measured)"),
    (SUB_USB, "0853a681-27c8-4100-a2fd-82013e970683", 0, "hub selective suspend timeout 0 (Atlas extra)"),
    (SUB_DISPLAY, "3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e", 0, "display never turns off on AC"),
]
# CPU values set explicitly on every machine
ULTRA_CPU = [
    (SUB_CPU, "893dee8e-2bef-41e0-89c6-b55d0929964c", 100, "minimum processor state 100 percent"),
    (SUB_CPU, "bc5038f7-23e0-4960-96da-33abaf5935ec", 100, "maximum processor state 100 percent"),
    (SUB_CPU, "0cc5b647-c1df-4637-891a-dec35c318583", 100, "core parking: minimum cores 100 percent"),
    (SUB_CPU, "3b04d4fd-1cc7-4f23-ab1c-d1337819c4bb", 0, "allow throttle states off (to be measured)"),
]

GUID_RE = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")


def _set_lines(guid, rows):
    return "\n".join(f"powercfg /setacvalueindex {guid} {sub} {st} {val} *> $null  # {c}" for sub, st, val, c in rows)


def build_script(plan, laptop, pow_path):
    guid = QUIET_GUID if plan == "quiet" else ULTRA_GUID
    name, desc = NAMES[plan]
    lines = ["$ErrorActionPreference = 'Continue'", f"$g = '{guid}'", "$have = (powercfg /list | Out-String) -match $g", "if (-not $have) {", "  $made = $false"]
    if plan == "quiet":
        bases = [HIGH_PERF, ULTIMATE, BALANCED]
        lines += [f"  foreach ($b in '{bases[0]}','{bases[1]}','{bases[2]}') {{",
                  "    powercfg /duplicatescheme $b $g *> $null",
                  "    if ($LASTEXITCODE -eq 0) { $made = $true; break }", "  }"]
    else:
        if not laptop:
            lines += [f"  powercfg /import '{pow_path}' $g *> $null", "  if ($LASTEXITCODE -eq 0) { $made = $true }"]
        lines += ["  if (-not $made) {", f"    powercfg /duplicatescheme {ULTIMATE} $g *> $null",
                  "    if ($LASTEXITCODE -eq 0) { $made = $true }", "  }",
                  f"  if (-not $made) {{ powercfg /duplicatescheme {HIGH_PERF} $g *> $null; if ($LASTEXITCODE -eq 0) {{ $made = $true }} }}"]
    lines += ["  if (-not $made) { throw 'could not create the power plan' }", "}"]
    lines.append(f"powercfg /changename $g '{name}' '{desc}' *> $null")
    lines.append(_set_lines("$g", QUIET_AC if plan == "quiet" else ULTRA_AC + ULTRA_CPU))
    lines.append("powercfg /setactive $g")
    lines.append("Write-Output 'PLAN-OK'")
    return "\n".join(lines)


def active_guid(system):
    rc, out = system.run(["powercfg.exe", "/getactivescheme"], timeout=30)
    m = GUID_RE.search(out or "")
    return m.group(0).lower() if m else None


def apply(system, plan, hw, log=print):
    prev = active_guid(system)
    pow_path = str(paths.res("power", "quietOS-Ultra.pow"))
    rc, out = system.ps(build_script(plan, bool(hw.get("laptop")), pow_path), timeout=120)
    if rc != 0 or ("PLAN-OK" not in out and system.is_windows() and out):
        raise RuntimeError("power plan: " + out[-300:])
    if plan == "ultra" and hw.get("laptop"):
        log("    laptop detected: Ultra uses AC-only overrides, battery behaviour is unchanged", "dim")
    return {"previous": prev, "plan": plan}


def revert(system, snap, log=print):
    guid = QUIET_GUID if snap.get("plan") == "quiet" else ULTRA_GUID
    prev = snap.get("previous") or BALANCED
    if prev.lower() in (QUIET_GUID, ULTRA_GUID):
        prev = BALANCED
    system.run(["powercfg.exe", "/setactive", prev], timeout=30)
    system.run(["powercfg.exe", "/delete", guid], timeout=30)


def apply_op(op, ctx):
    return apply(ctx.system, op["plan"], ctx.hw, ctx.log)


def revert_op(op, snap, ctx):
    revert(ctx.system, snap, ctx.log)
