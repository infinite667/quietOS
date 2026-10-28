"""
quietOS theme: dark mode, near-black accent, quietOS wallpaper.

Registry parts are normal reg operations (so they snapshot/revert like everything else).
The 'theme' operation copies the wallpaper, writes the .theme file and refreshes the desktop.
Exact accent/title-bar behaviour differs a little between builds; validate on each build.
"""
import os
import shutil
from pathlib import Path

from . import paths

ACCENT_ABGR = 0xFF0F0D0B      # near-black #0b0d0f in AABBGGRR order
ACCENT_ARGB_HEX = "0XC40B0D0F"

THEMES_KEY = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Themes"
PERS = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
EXPLORER_ACCENT = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Accent"
DWM = r"HKCU\Software\Microsoft\Windows\DWM"
REG_OPS = [
    # Like ReviOS: dark mode only. No accent colour is forced, so the taskbar keeps Windows' standard dark look.
    {"t": "reg", "path": PERS, "name": "AppsUseLightTheme", "type": "REG_DWORD", "data": 0},
    {"t": "reg", "path": PERS, "name": "SystemUsesLightTheme", "type": "REG_DWORD", "data": 0},
    {"t": "reg", "path": PERS, "name": "ColorPrevalence", "type": "REG_DWORD", "data": 0},
    {"t": "reg", "path": PERS, "name": "EnableTransparency", "type": "REG_DWORD", "data": 0},
    {"t": "reg", "path": DWM, "name": "ColorPrevalence", "type": "REG_DWORD", "data": 0},
    # Clean up the near-black accent that an earlier quietOS build wrote (only if it still holds that exact value).
    {"t": "regfix", "path": DWM, "name": "AccentColor", "if_equals": ACCENT_ABGR},
    {"t": "regfix", "path": EXPLORER_ACCENT, "name": "AccentColorMenu", "if_equals": ACCENT_ABGR},
    {"t": "regfix", "path": EXPLORER_ACCENT, "name": "StartColorMenu", "if_equals": ACCENT_ABGR},
    {"t": "reg", "path": r"HKCU\Control Panel\Desktop", "name": "WallpaperStyle", "type": "REG_SZ", "data": "10"},
    {"t": "reg", "path": r"HKCU\Control Panel\Desktop", "name": "TileWallpaper", "type": "REG_SZ", "data": "0"},
]

# Desktop system-icons only. These keys control shell namespace icons, not user files or links.
DESKTOP_ICONS = {
    "{20D04FE0-3AEA-1069-A2D8-08002B30309D}": 0,  # This PC
    "{59031A47-3F72-44A7-89C5-5595FE6B30EE}": 0,  # User's Files
    "{645FF040-5081-101B-9F08-00AA002F954E}": 0,  # Recycle Bin
    "{F02C1A0D-BE21-4350-88B0-7367FC96EF3C}": 1,  # Network
    "{5399E694-6CE5-4D6C-8FCE-1D8870FDCBA0}": 1,  # Control Panel
}
DESKTOP_ICON_OPS = [
    {"t": "reg", "path": rf"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\{panel}",
     "name": guid, "type": "REG_DWORD", "data": flag}
    for panel in ("NewStartPanel", "ClassicStartMenu")
    for guid, flag in DESKTOP_ICONS.items()
]


# --- 1.0.1: the "Storm" accent colour --------------------------------------------------------------------------------
# On Windows 11 the taskbar can stay white when the accent colour is the default blue, even with dark mode on. Picking the
# dark preset "Storm" (#4C4A48, Personalization > Colors) fixes it. This writes what Windows writes when you pick it.
STORM = (0x4C, 0x4A, 0x48)                      # R, G, B of the preset named "Storm"


def _abgr(rgb, a=0xFF):
    r, g, b = rgb
    return (a << 24) | (b << 16) | (g << 8) | r


def _argb(rgb, a):
    r, g, b = rgb
    return (a << 24) | (r << 16) | (g << 8) | b


def _lighter(rgb, k):
    return tuple(round(c + (255 - c) * k) for c in rgb)


def _darker(rgb, k):
    return tuple(round(c * k) for c in rgb)


def _palette_hex(accent):
    """Eight swatches as Windows stores them: three lighter, the accent, three darker, one complement (R,G,B,0 each)."""
    colours = [_lighter(accent, 0.65), _lighter(accent, 0.45), _lighter(accent, 0.22), accent,
               _darker(accent, 0.75), _darker(accent, 0.55), _darker(accent, 0.35), (0x7A, 0x75, 0x74)]
    return "".join("%02X%02X%02X00" % c for c in colours)


STORM_PALETTE_HEX = _palette_hex(STORM)         # 32 bytes
STORM_ABGR = _abgr(STORM)
STORM_START_ABGR = _abgr(_darker(STORM, 0.75))
STORM_ARGB = _argb(STORM, 0xC4)

ACCENT_OPS = [
    {"t": "reg", "path": EXPLORER_ACCENT, "name": "AccentColorMenu", "type": "REG_DWORD", "data": STORM_ABGR},
    {"t": "reg", "path": EXPLORER_ACCENT, "name": "StartColorMenu", "type": "REG_DWORD", "data": STORM_START_ABGR},
    {"t": "reg", "path": EXPLORER_ACCENT, "name": "AccentPalette", "type": "REG_BINARY", "data": STORM_PALETTE_HEX},
    {"t": "reg", "path": DWM, "name": "AccentColor", "type": "REG_DWORD", "data": STORM_ABGR},
    {"t": "reg", "path": DWM, "name": "ColorizationColor", "type": "REG_DWORD", "data": STORM_ARGB},
    {"t": "reg", "path": DWM, "name": "ColorizationAfterglow", "type": "REG_DWORD", "data": STORM_ARGB},
    {"t": "reg", "path": r"HKCU\Control Panel\Desktop", "name": "AutoColorization", "type": "REG_DWORD", "data": 0},
    # tell Windows and Explorer to re-read the colours now (no restart needed)
    {"t": "ps", "apply": "Send-ColorRefresh"},
]

THEME_TEMPLATE = """[Theme]
DisplayName=quietOS
ThemeId={{8E1B3F7A-71E7-4A00-8000-717E70000003}}
[Control Panel\\Desktop]
Wallpaper={wallpaper}
Pattern=
MultimonBackgrounds=0
PicturePosition=4
WindowsSpotlight=0
[VisualStyles]
Path=%windir%\\resources\\themes\\Aero\\Aero.msstyles
ColorStyle=NormalColor
Size=NormalSize
SystemMode=Dark
AppMode=Dark
VisualStyleVersion=10
[MasterThemeSelector]
MTSM=RJSPBS
"""


def _windir():
    env = os.environ.get("QUIETOS_WINDIR")
    if env:
        return Path(env)
    if os.name != "nt":                      # tests on Linux: never create a relative "C:\\Windows" folder
        import tempfile
        return Path(tempfile.gettempdir()) / "quietos-fake-windows"
    return Path(os.environ.get("SystemRoot", r"C:\Windows"))


def wallpaper_dest():
    return _windir() / "Web" / "Wallpaper" / "quietOS" / "quietOS.png"


def theme_dest():
    return _windir() / "Resources" / "Themes" / "quietOS.theme"


def _refresh(path):
    """Tell Windows to reload the wallpaper and colours (Windows only, best effort)."""
    if os.environ.get("QUIETOS_NO_REFRESH"):
        return
    try:
        import ctypes
        ctypes.windll.user32.SystemParametersInfoW(0x0014, 0, str(path), 3)
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "ImmersiveColorSet", 2, 5000, None)
    except Exception:
        pass


def apply_op(op, ctx):
    cur = ctx.system.reg_read(r"HKCU\Control Panel\Desktop", "Wallpaper")
    cur_theme = ctx.system.reg_read(THEMES_KEY, "CurrentTheme")
    snap = {"prev_wallpaper": cur[1] if cur else None, "prev_theme": cur_theme[1] if cur_theme else None}
    src = paths.res("theme", "quietOS.png")
    dst = wallpaper_dest()
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    theme_dest().parent.mkdir(parents=True, exist_ok=True)
    theme_dest().write_text(THEME_TEMPLATE.format(wallpaper=str(dst)), encoding="utf-16")
    ctx.system.reg_write(r"HKCU\Control Panel\Desktop", "Wallpaper", "REG_SZ", str(dst))
    ctx.system.reg_write(THEMES_KEY, "CurrentTheme", "REG_SZ", str(theme_dest()))
    _refresh(dst)
    return snap


def revert_op(op, snap, ctx):
    prev = snap.get("prev_wallpaper")
    if prev is not None:
        ctx.system.reg_write(r"HKCU\Control Panel\Desktop", "Wallpaper", "REG_SZ", prev)
    if snap.get("prev_theme") is not None:
        ctx.system.reg_write(THEMES_KEY, "CurrentTheme", "REG_SZ", snap["prev_theme"])
    else:
        ctx.system.reg_delete_value(THEMES_KEY, "CurrentTheme")
    _refresh(prev or "")
