"""Executes the GUI code against a fake toolkit so typos and logic errors surface without Windows.
This does NOT prove the real customtkinter calls are right - that needs a real run."""
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ["QUIETOS_DATA"] = tempfile.mkdtemp(prefix="qos-gui-")
os.environ["QUIETOS_NO_REFRESH"] = "1"
os.environ["QUIETOS_WINDIR"] = os.path.join(os.environ["QUIETOS_DATA"], "win")


class W:
    def __init__(self, *a, **k):
        self._val = ""
        self._text = k.get("text", "")

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: W()

    def get(self, *a):
        return self._val

    def set(self, v):
        self._val = v

    def cget(self, key):
        return self._text

    def configure(self, **k):
        if "text" in k:
            self._text = k["text"]

    def after(self, ms, fn=None, *a):
        return None

    def mainloop(self):
        return None

    def winfo_children(self):
        return []

    def select(self):
        self._val = 1

    def deselect(self):
        self._val = 0


fake = types.ModuleType("customtkinter")
for n in ("CTk", "CTkFrame", "CTkLabel", "CTkButton", "CTkSwitch", "CTkSegmentedButton", "CTkTextbox",
          "CTkProgressBar", "CTkScrollableFrame", "CTkSlider", "CTkFont", "CTkEntry"):
    setattr(fake, n, type(n, (W,), {}))
fake.set_appearance_mode = lambda m: None
sys.modules["customtkinter"] = fake
mb = types.ModuleType("tkinter")
mb.messagebox = types.SimpleNamespace(askyesno=lambda *a, **k: True, showinfo=lambda *a, **k: None,
                                       showwarning=lambda *a, **k: None)
sys.modules["tkinter"] = mb
sys.modules["tkinter.messagebox"] = mb.messagebox


class GuiSmoke(unittest.TestCase):
    def test_builds_and_handlers_run(self):
        from quietos import gui
        app = gui.App()
        app.select_mode("gaming")
        app.apply_mode(dry=True)
        import time
        for _ in range(50):
            app._poll_once = None
            try:
                while True:
                    item = app.q.get_nowait()
                    if item[0] == "done":
                        app.busy = False
                        if item[1]:
                            item[1](item[2])
            except Exception:
                pass
            if not app.busy:
                break
            time.sleep(0.05)
        app.refresh_all()
        app.select_mode("optimized")
        app.refresh_mode_plan()
        app._filter_tweaks()
        app._upd_changed()
        app.show("Tweaks")
        app._tweak_toggled("remove_edge")
        app.refresh_restore()
        app._show_hw({"cpu": {"name": "x"}, "gpus": [], "disks": [], "build": 1})
        app.engine.capture_baseline(); app.engine.capture_after()
        app.refresh_all()


if __name__ == "__main__":
    unittest.main()
