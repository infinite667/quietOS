"""
Thin layer over everything that touches Windows: registry, processes, PowerShell,
TrustedInstaller. The engine only talks to this interface, so the exact same engine
code runs against FakeSystem in tests (and for the app's "preview" mode on non-Windows).
"""
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

from . import paths

try:                                    # Windows only
    import winreg
except ImportError:                     # pragma: no cover
    winreg = None

CREATE_NO_WINDOW = 0x08000000
PS_PRELUDE = (
    "$ErrorActionPreference = 'Stop'\n"
    "$ProgressPreference = 'SilentlyContinue'\n"
    "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
)


class SystemError_(Exception):
    pass


def split_reg_path(path):
    root, _, sub = path.partition("\\")
    return root.upper(), sub


class WinSystem:
    """Real implementation. Needs an elevated process for most operations."""

    def __init__(self):
        self._roots = {}
        self._types = {}
        if winreg:
            self._roots = {
                "HKLM": winreg.HKEY_LOCAL_MACHINE, "HKEY_LOCAL_MACHINE": winreg.HKEY_LOCAL_MACHINE,
                "HKCU": winreg.HKEY_CURRENT_USER, "HKEY_CURRENT_USER": winreg.HKEY_CURRENT_USER,
                "HKCR": winreg.HKEY_CLASSES_ROOT, "HKEY_CLASSES_ROOT": winreg.HKEY_CLASSES_ROOT,
                "HKU": winreg.HKEY_USERS, "HKEY_USERS": winreg.HKEY_USERS,
            }
            self._types = {
                "REG_DWORD": winreg.REG_DWORD, "REG_SZ": winreg.REG_SZ, "REG_EXPAND_SZ": winreg.REG_EXPAND_SZ,
                "REG_QWORD": winreg.REG_QWORD, "REG_BINARY": winreg.REG_BINARY, "REG_MULTI_SZ": winreg.REG_MULTI_SZ,
            }
        self._rev = {v: k for k, v in self._types.items()}

    # ---------------------------------------------------------------- registry
    def _open(self, path, access):
        root, sub = split_reg_path(path)
        if root not in self._roots:
            raise SystemError_(f"unknown registry root in {path}")
        return winreg.OpenKey(self._roots[root], sub, 0, access | winreg.KEY_WOW64_64KEY)

    def reg_read(self, path, name):
        """-> None if missing, else (type_name, data)."""
        try:
            with self._open(path, winreg.KEY_READ) as k:
                data, typ = winreg.QueryValueEx(k, name)
                return self._rev.get(typ, "REG_SZ"), data
        except FileNotFoundError:
            return None

    def reg_write(self, path, name, type_name, data):
        root, sub = split_reg_path(path)
        if type_name == "REG_DWORD":
            data = int(data) & 0xFFFFFFFF
        elif type_name == "REG_BINARY" and isinstance(data, str):
            data = bytes.fromhex(data)
        with winreg.CreateKeyEx(self._roots[root], sub, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
            winreg.SetValueEx(k, name, 0, self._types[type_name], data)

    def reg_delete_value(self, path, name):
        try:
            with self._open(path, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, name)
            return True
        except FileNotFoundError:
            return False

    def reg_subkeys(self, path):
        out = []
        try:
            with self._open(path, winreg.KEY_READ) as k:
                i = 0
                while True:
                    try:
                        out.append(winreg.EnumKey(k, i))
                        i += 1
                    except OSError:
                        break
        except FileNotFoundError:
            pass
        return out

    def reg_key_exists(self, path):
        try:
            self._open(path, winreg.KEY_READ).Close()
            return True
        except FileNotFoundError:
            return False

    def reg_create_key(self, path):
        root, sub = split_reg_path(path)
        winreg.CreateKeyEx(self._roots[root], sub, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY).Close()

    def reg_delete_key(self, path):
        """Delete a key that has no subkeys. Returns False if it is missing or not empty."""
        root, sub = split_reg_path(path)
        try:
            winreg.DeleteKeyEx(self._roots[root], sub, winreg.KEY_WOW64_64KEY, 0)
            return True
        except OSError:
            return False

    # ---------------------------------------------------------------- processes
    def run(self, args, timeout=300):
        """-> (returncode, combined output). args is a list or a single command string."""
        try:
            p = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                               encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                               creationflags=CREATE_NO_WINDOW)
            return p.returncode, (p.stdout or "") + (p.stderr or "")
        except subprocess.TimeoutExpired:
            return 124, "timed out"
        except OSError as e:
            return 127, str(e)

    def ps(self, script, timeout=600):
        paths.ensure_dirs()
        f = paths.TMP_DIR / f"{uuid.uuid4().hex[:10]}.ps1"
        body = PS_PRELUDE + "try {\n" + script + "\n} catch {\n  Write-Output ('ERROR: ' + $_.Exception.Message)\n  exit 1\n}\n"
        f.write_text(body, encoding="utf-8-sig")
        try:
            return self.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(f)], timeout)
        finally:
            try:
                f.unlink()
            except OSError:
                pass

    def ps_ti(self, script, timeout=900):
        """Run a PowerShell snippet as TrustedInstaller using the bundled RunAsTI helper.
        RunAsTI starts the program detached, so we wait for a marker file."""
        paths.ensure_dirs()
        helper = paths.res("scripts", "RunAsTI.cmd")
        if not helper.exists():
            return 126, f"RunAsTI helper missing: {helper}"
        uid = uuid.uuid4().hex[:10]
        ps1, out, done = (paths.TMP_DIR / f"{uid}.{ext}" for ext in ("ps1", "out", "done"))
        wrapper = (
            "$ErrorActionPreference = 'Stop'\n$ProgressPreference = 'SilentlyContinue'\n"
            f"$qosOut = '{out}'\n$qosDone = '{done}'\n$qosCode = 0\n"
            "try {\n  & {\n" + script + "\n  } *>&1 | Out-File -FilePath $qosOut -Encoding utf8\n"
            "  if ($LASTEXITCODE -is [int] -and $LASTEXITCODE -ne 0) { $qosCode = $LASTEXITCODE }\n"
            "} catch { ('ERROR: ' + $_.Exception.Message) | Out-File -FilePath $qosOut -Append -Encoding utf8; $qosCode = 1 }\n"
            "Set-Content -Path $qosDone -Value $qosCode\n"
        )
        ps1.write_text(wrapper, encoding="utf-8-sig")
        cmd = (f'cmd.exe /c ""{helper}" powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{ps1}""')
        try:
            subprocess.Popen(cmd, creationflags=CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            return 127, str(e)
        t0 = time.time()
        while time.time() - t0 < timeout:
            if done.exists():
                time.sleep(0.2)
                text = out.read_text(encoding="utf-8-sig", errors="replace") if out.exists() else ""
                try:
                    code = int(done.read_text().strip() or 0)
                except ValueError:
                    code = 1
                for f in (ps1, out, done):
                    try:
                        f.unlink()
                    except OSError:
                        pass
                return code, text
            time.sleep(0.5)
        return 124, "timed out waiting for TrustedInstaller helper"

    # ---------------------------------------------------------------- info
    def is_admin(self):
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    def build(self):
        r = self.reg_read(r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber")
        try:
            return int(r[1])
        except (TypeError, ValueError):
            return 0

    def is_windows(self):
        return True


class FakeSystem:
    """In-memory stand-in used by tests and for dry runs off Windows."""

    def __init__(self, build=26100):
        self.regs = {}
        self.commands = []
        self.ps_log = []
        self.ps_handlers = []        # (substring, rc, output)
        self._build = build
        self.admin = True

    @staticmethod
    def _k(path, name):
        root, sub = split_reg_path(path)
        return (root, sub.lower().rstrip("\\"), name.lower())

    def reg_read(self, path, name):
        v = self.regs.get(self._k(path, name))
        return None if v is None else (v[0], v[1])

    def reg_write(self, path, name, type_name, data):
        if type_name == "REG_DWORD":
            data = int(data) & 0xFFFFFFFF
        if type_name == "REG_BINARY" and isinstance(data, str):
            data = bytes.fromhex(data)
        self.regs[self._k(path, name)] = (type_name, data)

    def reg_delete_value(self, path, name):
        return self.regs.pop(self._k(path, name), None) is not None

    def reg_subkeys(self, path):
        root, sub = split_reg_path(path)
        sub = sub.lower().rstrip("\\")
        names = set()
        for (r, s, _n) in self.regs:
            if r == root and s.startswith(sub + "\\"):
                names.add(s[len(sub) + 1:].split("\\")[0])
        return sorted(names)

    def reg_key_exists(self, path):
        root, sub = split_reg_path(path)
        sub = sub.lower().rstrip("\\")
        return (root, sub) in getattr(self, "keys", set()) or any(
            r == root and (s == sub or s.startswith(sub + "\\")) for (r, s, _n) in self.regs)

    def reg_create_key(self, path):
        root, sub = split_reg_path(path)
        self.__dict__.setdefault("keys", set()).add((root, sub.lower().rstrip("\\")))

    def reg_delete_key(self, path):
        root, sub = split_reg_path(path)
        sub = sub.lower().rstrip("\\")
        if any(r == root and s.startswith(sub + "\\") for (r, s, _n) in self.regs):
            return False
        had = (root, sub) in self.__dict__.get("keys", set())
        self.__dict__.get("keys", set()).discard((root, sub))
        for k in [k for k in self.regs if k[0] == root and k[1] == sub]:
            del self.regs[k]
            had = True
        return had

    def run(self, args, timeout=300):
        self.commands.append(args)
        return 0, ""

    def _ps(self, script, ti):
        self.ps_log.append(("TI" if ti else "PS", script))
        for needle, rc, out in self.ps_handlers:
            if needle in script:
                return rc, out
        return 0, ""

    def ps(self, script, timeout=600):
        return self._ps(script, False)

    def ps_ti(self, script, timeout=900):
        return self._ps(script, True)

    def is_admin(self):
        return self.admin

    def build(self):
        return self._build

    def is_windows(self):
        return True


def get_system():
    if sys.platform == "win32" and winreg is not None:
        return WinSystem()
    return FakeSystem()
