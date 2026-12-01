# חלון העזרה (מידע על התוכנה), בעברית או באנגלית לפי שפת הממשק. נפתח מכפתור "עזרה" הבולט במסך הראשי.
# בעברית השבירה לשורות נעשית בקוד (htk.wrap_lines) וכל שורה עוברת דרך tk_hebrew_fix, כמו בדוחות.
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import hebrew_ui
import tk_hebrew_fix as htk

FONT = ("Arial", 11)
BUTTON_STYLE = {"bg": "#ffd54f", "activebackground": "#ffca28", "font": ("Arial", 11, "bold"), "relief": "raised", "bd": 2}


def help_texts(he, parts=("y", "mt")):
    """רשימה של (כותרת, טקסט) לחלקי התוכנה. חלק שלא זמין (למשל חסרה ספרייה) - לא מופיע"""
    out = []
    for part in parts:
        try:
            if part == "y":
                import yda_core as c
                out.append(("Y-DNA (הקו האבהי)" if he else "Y-DNA (paternal line)", c.INFORMATION_HE if he else c.INFORMATION))
            else:
                import mtda_core as c
                out.append(("mtDNA (הקו האימהי)" if he else "mtDNA (maternal line)", c.INFORMATION_HE if he else c.INFORMATION))
        except Exception:
            pass
    return out


def _fill(t, text, he):
    t.config(state="normal")
    t.delete("1.0", "end")
    if he:
        font = tkfont.Font(font=FONT)
        width = max(200, t.winfo_width() - 40)
        htk.text_insert(t, "end", "\n".join(htk.wrap_lines(text.strip("\n"), font, width)), ("rtl",))
    else:
        htk.text_insert(t, "end", text.strip("\n"))
    t.config(state="disabled")


def show_help(master, he, sections, select=0, title=None):
    """sections: רשימה של (כותרת, טקסט). כמה חלקים - כל אחד בלשונית"""
    win = tk.Toplevel(master)
    win.title(title or ("עזרה" if he else "Help"))
    win.geometry("780x620")
    tk.Button(win, text="סגור" if he else "Close", command=win.destroy).pack(side="bottom", pady=6)
    nb = ttk.Notebook(win) if len(sections) > 1 else None
    for title, text in sections:
        frame = tk.Frame(nb if nb else win)
        t = tk.Text(frame, wrap="none" if he else "word", font=FONT, padx=10, pady=8)
        sb = ttk.Scrollbar(frame, orient="vertical", command=t.yview)
        t.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        t.tag_configure("rtl", justify="right")
        hebrew_ui.text_box(t, he)
        t._last_w = 0

        def on_resize(_e=None, t=t, text=text):
            if t.winfo_width() > 1 and t.winfo_width() != t._last_w:
                t._last_w = t.winfo_width()
                _fill(t, text, he)

        t.bind("<Configure>", lambda e, f=on_resize: t.after(100, f), add="+")
        _fill(t, text, he)
        if nb:
            nb.add(frame, text=title)
        else:
            frame.pack(fill="both", expand=True)
    if nb:
        nb.pack(fill="both", expand=True)
        nb.select(min(select, len(sections) - 1))
    return win


def help_button(parent, he, parts, **pack_or_none):
    """כפתור עזרה בולט (צהוב). parts: אילו חלקים יוצגו ("y", "mt")"""
    return tk.Button(parent, text="עזרה" if he else "Help", **BUTTON_STYLE,
                     command=lambda: show_help(parent.winfo_toplevel(), he, help_texts(he, parts)))
