# צילום מסך אוטומטי של לשונית Y-DNA בתוכנה המשולבת (לבדיקה ב-GitHub Actions):
# python tests/gui_screenshot_y.py LANG OUT.png FILE SNP
# פותח את התוכנה המשולבת, טוען את הקובץ (בשביל הרפרנס), מנקה אותו, בודק ווריאנט בלשונית Y ומצלם
import os
import runpy
import sys
import tkinter as tk
from tkinter import filedialog, messagebox

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
lang, out, file, snp = sys.argv[1:5]
os.environ["YMTDA_ACCEPT_TERMS"] = "1"
filedialog.askopenfilenames = lambda **k: (file,)
for n in ("showinfo", "showerror", "showwarning"):
    setattr(messagebox, n, lambda *a, **k: None)
messagebox.askyesno = lambda *a, **k: False
messagebox.askyesnocancel = lambda *a, **k: False
_orig = tk.Tk.mainloop


def _button(w, text):
    for c in w.winfo_children():
        if isinstance(c, tk.Button) and text in str(c.cget("text")):
            return c
        r = _button(c, text)
        if r:
            return r


def _mainloop(self, *a):
    import yda_gui

    def go():
        _button(self, "mtDNA").invoke()  # הכפתור "פתח קובץ" (בלינוקס הטקסט מסודר מראש לתצוגה, ולכן רק מילה אחת)
        self.after(8000, check)

    def check():
        yda_gui.reset_user()  # בלי קובץ (בקובץ הבדיקה אין Y): הענף מחושב מהווריאנט עצמו
        yda_gui.entry_search.insert(0, snp)
        yda_gui.check_search_input()
        self.after(3000, grab)

    def grab():
        from PIL import ImageGrab
        self.update()
        x, y = self.winfo_rootx(), self.winfo_rooty()
        ImageGrab.grab(bbox=(x, y, x + self.winfo_width(), y + self.winfo_height())).save(out)
        try:  # הטקסט נשמר לקובץ (בחלון הפקודות של Windows אי אפשר להדפיס עברית)
            with open(out[:-4] + ".txt", "w", encoding="utf-8") as f:
                f.write(yda_gui.result_var.get())
        finally:
            self.destroy()
    self.after(20000, go)
    _orig(self)


tk.Tk.mainloop = _mainloop
import app_lang  # noqa: E402
import mtda_core  # noqa: E402
app_lang.set_lang(mtda_core.mtda_dir_path, lang)
sys.argv = ["y-mt-dna-analyzer.py"]
runpy.run_path(os.path.join(ROOT, "y-mt-dna-analyzer.py"), run_name="__main__")
