# python tests/gui_shots.py LANG OUT_PREFIX FILE  - the new layout: start, every tab, and the Search tab (SEARCH=a,b)
import faulthandler; faulthandler.dump_traceback_later(280, exit=True)
import os, sys, runpy, importlib.util
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path.insert(0, ROOT)
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
lang, prefix, files = sys.argv[1], sys.argv[2], sys.argv[3:]
filedialog.askopenfilenames = lambda **k: tuple(files)
messagebox.askyesno = lambda *a, **k: False
messagebox.showinfo = lambda *a, **k: print("INFO", a)
messagebox.showerror = lambda *a, **k: print("ERROR", a)
_orig = tk.Tk.mainloop
RUNS = []
def walk(w):
    for c in w.winfo_children():
        yield c; yield from walk(c)
def grab(root, name):
    from PIL import ImageGrab
    root.update(); root.update_idletasks()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(f"{prefix}_{name}.png")
def _mainloop(self, *a):
    def go():
        grab(self, "start")
        if os.environ.get("TYPED"): typed(); return
        if not files: self.destroy(); return
        import re
        clean = lambda t: re.sub(r"[\u200e\u200f\u2066-\u2069\u202a-\u202e]", "", str(t))
        b = next(w for w in walk(self) if isinstance(w, tk.Button) and w.cget("bg") == "#1f4fa0")
        b.invoke(); self.after(500, wait)
    def typed():
        """TYPED="M172, L24": File -> Type Y-DNA SNPs..., type them, Find branch, then a shot of every tab"""
        # by position: File menu item 4 (Y-DNA SNPs) before item 5 (mtDNA) - in Hebrew the labels are reordered for RTL
        lab = lambda m, i: m.entrycget(i, "label") if m.type(i) == "command" else ""
        menu, idx = next((m, 3) for m in walk(self) if isinstance(m, tk.Menu) and (m.index("end") or 0) >= 4
                         and "Y-DNA" in lab(m, 3) and "mtDNA" in lab(m, 4))
        menu.invoke(idx); self.update()
        win = [w for w in walk(self) if isinstance(w, tk.Toplevel)][-1]  # the window belongs to the Y tab, not to the main window
        box = next(w for w in walk(win) if isinstance(w, tk.Text))
        box.insert("1.0", os.environ["TYPED"]); self.update()
        next(w for w in walk(win) if isinstance(w, tk.Button)).invoke()
        self.after(500, wait)
    def wait(n=0):
        import builtins
        busy = any(isinstance(w, tk.Toplevel) for w in self.winfo_children())
        if n < 240 and (busy or n < 6): self.after(500, lambda: wait(n + 1)); return
        nb = next(w for w in walk(self) if isinstance(w, ttk.Notebook))
        for q in filter(None, os.environ.get("SEARCH", "").split(",")):
            host = next(w for w in walk(self) if hasattr(w, "focus_entry"))
            e = host.focus_entry; nb.select(host); self.update(); e.focus_force(); self.update(); e.delete(0, "end"); e.insert(0, q); e.event_generate("<Return>", when="tail"); self.update(); self.after(500); self.update()
            nb.select(host); self.update(); self.after(300); grab(self, "search_" + q)
        for i, t in enumerate(nb.tabs()):
            nb.select(t); self.update(); self.after(300); grab(self, f"tab{i}")
        if os.environ.get("SWITCH") and not RUNS:
            RUNS.append(1)
            b = next(w for w in walk(self) if isinstance(w, tk.Button) and ("English" in str(w.cget("text")) or "עברית" in str(w.cget("text"))))
            b.invoke(); return
        self.destroy()
    if RUNS:
        def after_switch():
            grab(self, "switched"); self.destroy()
        self.after(30000, after_switch); _orig(self); return
    self.after(int(os.environ.get("SHOT_DELAY", "8000")), go)
    _orig(self)
tk.Tk.mainloop = _mainloop
import app_lang, mtda_core
if lang != "auto": app_lang.set_lang(mtda_core.mtda_dir_path, lang)
sys.argv = ["y-mt-dna-analyzer.py"]
runpy.run_path(os.path.join(ROOT, "y-mt-dna-analyzer.py"), run_name="__main__")
