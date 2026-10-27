"""Hardware information (display only) and the checks that make some tweaks hardware-aware."""
import json
import re

PS_INFO = r"""
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1 Name, NumberOfCores, NumberOfLogicalProcessors
$gpus = @(Get-CimInstance Win32_VideoController | Select-Object Name, AdapterCompatibility, DriverVersion)
$mem = (Get-CimInstance Win32_PhysicalMemory | Measure-Object Capacity -Sum).Sum
$cs = Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, PCSystemType
$os = Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber
$disks = @(Get-PhysicalDisk -ErrorAction SilentlyContinue | Select-Object FriendlyName, MediaType, BusType, Size)
$plan = (powercfg /getactivescheme) -join ' '
$edition = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').EditionID
[pscustomobject]@{cpu=$cpu; gpus=$gpus; memBytes=$mem; cs=$cs; os=$os; disks=$disks; plan=$plan; edition=$edition} |
  ConvertTo-Json -Depth 4 -Compress
"""


def _as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def parse_cpu(name):
    """-> {'vendor','model','gen','mitigation_benefit'} (gen is None when it cannot be told)."""
    name = name or ""
    info = {"name": name, "vendor": "unknown", "gen": None, "mitigation_benefit": None}
    if "Intel" in name:
        info["vendor"] = "Intel"
        if re.search(r"Core\(TM\) Ultra|Core Ultra", name):
            info["gen"] = 15
        else:
            m = re.search(r"i[3579]-(\d{4,5})", name)
            if m:
                d = m.group(1)
                info["gen"] = int(d[:2]) if len(d) == 5 else int(d[0])
        if info["gen"] is not None:
            info["mitigation_benefit"] = info["gen"] <= 10
    elif "AMD" in name:
        info["vendor"] = "AMD"
        m = re.search(r"Ryzen\s+\d\s+(\d)(\d{3})", name)
        if m:
            series = int(m.group(1))
            info["gen"] = series
            info["mitigation_benefit"] = series <= 3        # Zen, Zen+, Zen 2
    return info


def collect(system):
    """Best effort. Never raises."""
    hw = {"build": system.build(), "cpu": parse_cpu(""), "gpus": [], "mem_gb": None, "laptop": False,
          "disks": [], "plan": "", "edition": "", "os": ""}
    try:
        rc, out = system.ps(PS_INFO, timeout=120)
        if rc != 0:
            return hw
        raw = json.loads(out[out.index("{"):])
    except Exception:
        return hw
    try:
        cpu = raw.get("cpu") or {}
        hw["cpu"] = parse_cpu(cpu.get("Name", ""))
        hw["cpu"]["cores"] = cpu.get("NumberOfCores")
        hw["cpu"]["threads"] = cpu.get("NumberOfLogicalProcessors")
        hw["gpus"] = [{"name": g.get("Name", ""), "vendor": g.get("AdapterCompatibility", "")} for g in _as_list(raw.get("gpus"))]
        if raw.get("memBytes"):
            hw["mem_gb"] = round(int(raw["memBytes"]) / 1024 ** 3, 1)
        hw["laptop"] = (raw.get("cs") or {}).get("PCSystemType") in (2, 8)
        hw["model"] = ((raw.get("cs") or {}).get("Manufacturer", "") + " " + (raw.get("cs") or {}).get("Model", "")).strip()
        hw["disks"] = [{"name": d.get("FriendlyName", ""), "kind": _disk_kind(d), "gb": round(int(d.get("Size") or 0) / 1e9)}
                       for d in _as_list(raw.get("disks"))]
        m = re.search(r"\(([^)]+)\)\s*$", raw.get("plan", ""))
        hw["plan"] = m.group(1) if m else raw.get("plan", "")
        hw["edition"] = raw.get("edition", "")
        hw["os"] = (raw.get("os") or {}).get("Caption", "")
    except Exception:
        pass
    return hw


def _disk_kind(d):
    bus = str(d.get("BusType", "")).lower()
    media = str(d.get("MediaType", "")).lower()
    if "nvme" in bus or bus == "17":
        return "NVMe"
    if "ssd" in media:
        return "SSD"
    if "hdd" in media:
        return "HDD"
    return "unknown"


def has_nvidia(hw):
    return any("nvidia" in (g["name"] + g["vendor"]).lower() for g in hw.get("gpus", []))


def check_condition(name, hw):
    """-> (ok, reason). Used to skip tweaks that don't make sense on this machine."""
    if name == "desktop_only":
        return (not hw.get("laptop"), "this is a laptop (hibernation is useful on battery)")
    if name == "nvidia_gpu":
        if not has_nvidia(hw):
            return False, "no NVIDIA GPU detected"
        if hw.get("laptop") and any("nvidia" not in (g["name"] + g["vendor"]).lower() for g in hw["gpus"]):
            return False, "hybrid-graphics laptop (the profile contains desktop-oriented global settings)"
        return True, ""
    if name == "ssd_only":
        kinds = [d["kind"] for d in hw.get("disks", [])]
        if not kinds:
            return False, "drive types could not be detected, so SysMain was left on"
        if "HDD" in kinds or "unknown" in kinds:
            return False, "a hard drive (or an unidentified drive) is present"
        return True, ""
    if name == "cpu_mitigations":
        c = hw.get("cpu", {})
        if c.get("mitigation_benefit"):
            return True, ""
        if c.get("mitigation_benefit") is None:
            return False, "CPU generation could not be identified, so mitigations were left on"
        return False, f"{c.get('name', 'this CPU')} is recent enough that mitigations cost little"
    return True, ""
