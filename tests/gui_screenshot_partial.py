# צילום של חלק ה-mtDNA עם בדיקה חלקית (אזור הבקרה בלבד) - שורות ארוכות בתקציר ובאוכלוסיות,
# בגודל חלון כמו אצל המשתמש, לפני ואחרי בחירה בעכבר. python tests/gui_screenshot_partial.py LANG OUT_PREFIX
import os
import runpy
import sys
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
os.environ["YMTDA_ACCEPT_TERMS"] = "1"
lang, prefix = sys.argv[1], sys.argv[2]
MUTS = "16224C 16311C 16519C 16524G 73G 263G 315.1C 497T 195C"
_orig = tk.Tk.mainloop


def _all(w, cls):
    out = []
    for c in w.winfo_children():
        if isinstance(c, cls):
            out.append(c)
        out += _all(c, cls)
    return out


def _grab(root, name):
    from PIL import ImageGrab
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(f"{prefix}_{name}.png")


def _mainloop(self, *a):
    def go():
        _all(self, tk.Button)[1].invoke()  # הקלדת מוטציות (הכפתור השני: בחירת קובץ, הקלדה, ניקוי)
        self.after(800, fill)

    def fill():
        win = [w for w in self.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        win.nametowidget(str(_all(win, tk.Text)[0])).insert("1.0", MUTS)
        _all(win, tk.Radiobutton)[2].invoke()                      # טווחים
        e = _all(win, tk.Entry)[0]
        e.delete(0, "end")
        e.insert("end", "16024-16569,1-576")
        _all(win, tk.Button)[-1].invoke()                          # מצא הפלוגרופ
        self.after(2500, shots)

    def shots():
        nb = _all(self, ttk.Notebook)[0]
        _grab(self, "summary")
        box = _all(self, tk.Text)[0]
        info = []
        for t in _all(self, tk.Text):
            try:
                w = t.winfo_width()
                widths = [t.count(f"{i}.0", f"{i}.end", "xpixels") for i in range(1, int(t.index("end").split(".")[0]))]
                mx = max((x[0] for x in widths if x), default=0)
                info.append(f"text width={w} widest line={mx} last_w={getattr(t, '_last_w', None)}")
                if w > 1:
                    import tkinter.font as tkfont
                    for i in range(1, int(t.index("end").split(".")[0])):
                        tags = [x for x in t.tag_names(f"{i}.0") if x != "sel"]
                        f = next((t.tag_cget(x, "font") for x in tags if t.tag_cget(x, "font")), "") or t.cget("font")
                        txt = t.get(f"{i}.0", f"{i}.end")
                        info.append(f"  {i} tags={tags} layout={t.count(f'{i}.0', f'{i}.end', 'xpixels')} "
                                    f"measure={tkfont.Font(font=f).measure(txt)} len={len(txt)} bytes={len(txt.encode())} font={f}")
            except Exception as ex:
                info.append(str(ex))
        open(f"{prefix}_widths.txt", "w").write("\n".join(info))
        # בחירה בעכבר: גרירה על השורות 2-3
        b2 = box.bbox("2.0") or (5, 30, 5, 10)
        b3 = box.bbox("3.0") or (5, 50, 5, 10)
        box.event_generate("<Button-1>", x=box.winfo_width() - 30, y=b2[1] + 3)
        box.event_generate("<B1-Motion>", x=box.winfo_width() // 2, y=b3[1] + 3)
        box.event_generate("<ButtonRelease-1>", x=box.winfo_width() // 2, y=b3[1] + 3)
        self.after(500, lambda: (_grab(self, "summary_selected"), nb.select(3),
                                 self.after(800, lambda: (_grab(self, "population"), self.destroy()))))
    self.geometry("1254x830+0+0")
    self.after(6000, go)
    _orig(self)


tk.Tk.mainloop = _mainloop
import mtda_core  # noqa: E402
os.makedirs(mtda_core.mtda_dir_path, exist_ok=True)
with open(os.path.join(mtda_core.mtda_dir_path, "mtda_settings.json"), "w") as f:
    f.write('{"lang": "%s"}' % lang)
sys.argv = ["mtda_gui.py"]
runpy.run_path(os.path.join(ROOT, "mtda_gui.py"), run_name="__main__")  # חלק ה-mtDNA לבד (לבדיקה)
