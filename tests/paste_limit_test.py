"""בדיקה: הדבקה של טקסט ענק נדחית כולה (input_limits), והדבקה רגילה עובדת כמו קודם - גם במקלדת עברית.
   python tests/paste_limit_test.py     (צריך חלון; בלינוקס בלי מסך: xvfb-run -a)
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tkinter as tk
from tkinter import messagebox

import hebrew_ui
import input_limits
import mtda_core

htk = hebrew_ui.htk
bad = 0
warnings = []
messagebox.showwarning = lambda title, text, **k: warnings.append(text)


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "FAIL  ") + name + (f"   {info}" if info else ""))


root = tk.Tk()
windows = sys.platform == "win32"
# F9 במקום מקש עברי (בשרת אין מקלדת עברית): מקש עם Ctrl שלא נתן אות אנגלית
htk.fix_shortcuts(root, actions={120 if windows else 75: "<<Paste>>"})


def clipboard(text):
    root.clipboard_clear()
    root.clipboard_append(text)
    root.update()


for he in (False, True):
    for kind, make in (("search", lambda: hebrew_ui.entry(tk.Entry(root), he)), ("snps", lambda: tk.Text(root, wrap="word", height=6)),
                       ("mutations", lambda: tk.Text(root, wrap="word", height=6)), ("ranges", lambda: hebrew_ui.entry(tk.Entry(root), he))):
        w = hebrew_ui.limit_paste(make(), kind, he)
        w.pack()
        root.update()
        w.focus_force()
        root.update()
        value = lambda: htk.entry_get(w) if isinstance(w, tk.Entry) else w.get("1.0", "end-1c")
        name, top = f"{kind} {'he' if he else 'en'}", input_limits.limit(kind)
        for how, key in (("Ctrl+V", {"keysym": "v", "state": 4}), ("Hebrew keyboard", {"keysym": "F9", "state": 4})):
            warnings.clear()
            clipboard("M172, ")
            w.event_generate("<Key>", **key)
            root.update()
            before = value()
            check(f"{name}, {how}: normal paste", before.endswith("M172, ") and not warnings, repr(before))
            clipboard("שורה של טקסט, 73G " * 60_000)  # יותר ממיליון תווים - כמה מאות עמודים
            start = time.time()
            w.event_generate("<Key>", **key)
            root.update()
            took = time.time() - start
            check(f"{name}, {how}: huge paste refused", value() == before and len(warnings) == 1 and took < 3, f"{took:.2f}s")
        # עד הגבול בדיוק - מותר, ועוד תו אחד - לא. וכשהכל מסומן, ההדבקה מחליפה אותו
        w.delete(0 if isinstance(w, tk.Entry) else "1.0", "end")
        warnings.clear()
        clipboard("A" * (top - 1))  # בווינדוס בעברית יש בשדה גם תו כיוון בלתי נראה אחד
        w.event_generate("<<Paste>>")
        root.update()
        check(f"{name}: up to the limit", len(value()) == top - 1 and not warnings)
        clipboard("AAA")
        w.event_generate("<<Paste>>")
        root.update()
        check(f"{name}: over the limit together with what is already there", len(value()) == top - 1 and len(warnings) == 1)
        w.destroy()

# הרצף המלא נכנס בכל צורת כתיבה מקובלת (שורות של 60, קבוצות של 10)
full = "A" * 16569
rows = "\n".join(" ".join(full[i:i + 60][k:k + 10] for k in range(0, 60, 10)) for i in range(0, len(full), 60))
check("a full mtDNA sequence fits", not input_limits.too_long("mutations", len(rows)), f"{len(rows)} characters")
sample = mtda_core.parse_mutation_list("73G " + "מילה " * 3000, "A" * 16569)
check("many unknown words: a short list of notes", len(sample.notes) < 30 and sample.calls.get(73) == "G", f"{len(sample.notes)} notes")
root.destroy()
print("\nall passed" if not bad else f"\n{bad} FAILED")
sys.exit(1 if bad else 0)
