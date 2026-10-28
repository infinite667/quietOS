"""Before/after measurements: processes, running services, RAM. Local file only, never uploaded."""
import json
import time

PS_METRICS = r"""
$os = Get-CimInstance Win32_OperatingSystem
[pscustomobject]@{
  procs = @(Get-Process).Count
  svcs  = @(Get-Service | Where-Object Status -eq 'Running').Count
  total = [math]::Round($os.TotalVisibleMemorySize / 1024)
  free  = [math]::Round($os.FreePhysicalMemory / 1024)
} | ConvertTo-Json -Compress
"""


def capture(system, label, conditions=""):
    data = {"ts": int(time.time()), "label": label, "conditions": conditions, "build": system.build(),
            "processes": None, "services_running": None, "ram_total_mb": None, "ram_used_mb": None, "ram_free_mb": None}
    try:
        import psutil
        vm = psutil.virtual_memory()
        data["processes"] = len(psutil.pids())
        if hasattr(psutil, "win_service_iter"):
            data["services_running"] = sum(1 for s in psutil.win_service_iter() if s.status() == "running")
        data["ram_total_mb"] = round(vm.total / 1048576)
        data["ram_free_mb"] = round(vm.available / 1048576)
        data["ram_used_mb"] = data["ram_total_mb"] - data["ram_free_mb"]
        if data["services_running"] is not None:
            return data
    except Exception:
        pass
    try:
        rc, out = system.ps(PS_METRICS, timeout=120)
        j = json.loads(out[out.index("{"):])
        data["processes"] = data["processes"] or j["procs"]
        data["services_running"] = j["svcs"]
        data["ram_total_mb"] = data["ram_total_mb"] or j["total"]
        data["ram_free_mb"] = data["ram_free_mb"] or j["free"]
        data["ram_used_mb"] = data["ram_total_mb"] - data["ram_free_mb"]
    except Exception:
        pass
    return data


def compare(before, after):
    """-> list of rows (label, before, after, delta, percent) for the numbers both sides have."""
    rows = []
    for key, label in (("processes", "Processes"), ("services_running", "Running services"),
                       ("ram_used_mb", "RAM used (MB)"), ("ram_free_mb", "RAM free (MB)")):
        b, a = (before or {}).get(key), (after or {}).get(key)
        if b is None or a is None:
            continue
        pct = round((a - b) / b * 100, 1) if b else 0.0
        rows.append((label, b, a, a - b, pct))
    return rows
