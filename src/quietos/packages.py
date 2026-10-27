"""Windows component packages (the Atlas NoDefender / NoTelemetry CABs, GPLv3)."""
from . import paths


def cab_path(name):
    """name like 'Z-Atlas-NoDefender-Package' -> path of the bundled amd64 CAB."""
    d = paths.res("packages")
    for f in sorted(d.glob(f"{name}*amd64*.cab")) if d.exists() else []:
        return f
    return None


def _run(system, args, timeout=900):
    script = f"& '{paths.res('scripts', 'qos-package.ps1')}' {args}\n"
    return system.ps_ti(script, timeout=timeout)


def install(system, names, log=print):
    cabs = []
    for n in names:
        p = cab_path(n)
        if p is None:
            return 1, f"bundled package not found: {n}"
        cabs.append("'" + str(p) + "'")
    return _run(system, "-Install " + ",".join(cabs))


def uninstall(system, names, log=print):
    pats = ",".join(f"'*{n}*'" for n in names)
    return _run(system, "-Uninstall " + pats)


def installed(system, name):
    """True if a package whose name contains `name` is installed (needs DISM; Windows only)."""
    rc, out = system.ps("(Get-WindowsPackage -Online | Where-Object { $_.PackageName -like '*%s*' }).PackageName" % name, timeout=180)
    return rc == 0 and name.lower() in out.lower()


def apply_op(op, ctx):
    from .ops import OpError
    rc, out = install(ctx.system, op["cabs"], ctx.log)
    if rc != 0:
        raise OpError("package install failed: " + out[-300:])
    return {"cabs": op["cabs"]}


def revert_op(op, snap, ctx):
    from .ops import OpError
    rc, out = uninstall(ctx.system, snap.get("cabs", op["cabs"]), ctx.log)
    if rc != 0:
        raise OpError("package uninstall failed: " + out[-300:])
