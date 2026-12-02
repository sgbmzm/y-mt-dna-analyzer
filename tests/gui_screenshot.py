# צילומי מסך אוטומטיים של התוכנה (לבדיקה ב-GitHub Actions):
# python tests/gui_screenshot.py LANG OUT_PREFIX FILE [FILE ...]
# פותח את החלון, טוען את הקובץ, ומצלם את לשונית התקציר ואת לשונית האוכלוסיות
import os
import runpy
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
lang, prefix, files = sys.argv[1], sys.argv[2], sys.argv[3:]

filedialog.askopenfilenames = lambda **k: tuple(files)
messagebox.askyesno = lambda *a, **k: False
_orig = tk.Tk.mainloop


def _find(w, cls):
    for c in w.winfo_children():
        if isinstance(c, cls):
            return c
        r = _find(c, cls)
        if r:
            return r


def _buttons(w):
    out = []
    for c in w.winfo_children():
        if isinstance(c, tk.Button):
            out.append(c)
        out += _buttons(c)
    return out


def _grab(root, name):
    from PIL import ImageGrab
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(f"{prefix}_{name}.png")


def _mainloop(self, *a):
    def go():
        _buttons(self)[0].invoke()  # הכפתור הראשון: בחירת קובץ
        nb = _find(self, ttk.Notebook)
        self.after(1000, lambda: (_grab(self, "summary"), nb.select(3),
                                  self.after(800, lambda: (_grab(self, "population"), self.destroy()))))
    self.after(2500, go)
    _orig(self)


tk.Tk.mainloop = _mainloop
import mtda_core  # noqa: E402
os.makedirs(mtda_core.mtda_dir_path, exist_ok=True)
with open(os.path.join(mtda_core.mtda_dir_path, "mtda_settings.json"), "w") as f:
    f.write('{"lang": "%s"}' % lang)
sys.argv = ["mtda_gui.py"]
runpy.run_path(os.path.join(ROOT, "mtda_gui.py"), run_name="__main__")  # חלק ה-mtDNA לבד (לבדיקה)
