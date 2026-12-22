# עברית בממשק: כל טקסט שמוצג על המסך עובר דרך המודול tk_hebrew_fix
# (https://github.com/sgbmzm/tk_hebrew_fix). מותקן כחבילה: pip install tk-hebrew-fix (גרסה 0.8 ומעלה).
#
# install() נקרא פעם אחת בתחילת התוכנה, לפני שנבנה החלון. מאז:
#   - טקסט של תוויות, כפתורים, תפריטים, לשוניות וטבלאות  -> htk.prepare (פעם אחת בדיוק)
#     ותווית עם wraplength נשברת לשורות מראש (htk.wrap_lines), כי שבירה של Tk עצמו הופכת עברית
#   - הודעות (messagebox.showinfo / askyesno ...)            -> הפונקציות של המודול עצמו (htk.showinfo ...):
#     בווינדוס חלון הודעה מימין לשמאל, ובשאר המערכות prepare_dialog
#   - חלונות בחירת קובץ                                    -> htk.prepare_dialog
#   - כותרות חלונות                                        -> htk.prepare_title
# לכן בקוד של התוכנה כותבים את הטקסט רגיל (בסדר הכתיבה), ואסור לקרוא בו ל-prepare בעצמו.
# מה שלא מכוסה כאן ונעשה בקוד עצמו: חלונות טקסט (htk.text_insert + htk.fix_text_widget),
# שדות הקלדה (htk.fix_entry + htk.entry_get), ותוויות עם textvariable (DisplayVar שלמטה).

import tkinter as tk
import tkinter.font as tkfont
from tkinter import commondialog, messagebox, ttk

import input_limits

try:
    import tk_hebrew_fix as htk
    if not hasattr(htk, "fix_shortcuts"):
        raise ImportError("tk-hebrew-fix is older than 0.8")
except ImportError:  # החבילה לא מותקנת, או ישנה מדי (הרצה מהקוד)
    import sys
    _msg = ("This program needs the Python package tk-hebrew-fix, version 0.8 or newer (Hebrew display).\n\n"
            "In Thonny: Tools -> Manage packages -> install:  tk-hebrew-fix\n"
            "(or in a terminal:  pip install --upgrade tk-hebrew-fix)\n\n"
            "Then close and reopen the program.")
    try:
        from tkinter import messagebox as _mb
        _r = tk.Tk()
        _r.withdraw()
        _mb.showerror("tk-hebrew-fix", _msg)
    except Exception:
        print(_msg)
    sys.exit(1)

_installed = False
_fonts = {}


def _font(widget, f):
    # לכל חלון ראשי גופנים משלו: אחרי החלפת שפה החלון נבנה מחדש, וגופן של החלון הקודם כבר לא קיים
    key = (id(widget.tk), str(f))
    if key not in _fonts:
        try:
            _fonts[key] = tkfont.Font(root=widget, font=f) if f else tkfont.nametofont("TkDefaultFont", root=widget)
        except Exception:
            _fonts[key] = None
    return _fonts[key]


def _opt(widget, cnf, name):
    if cnf and name in cnf:
        return cnf[name]
    try:
        return widget.cget(name)
    except Exception:  # הווידג'ט עוד לא נוצר, או שאין לו אפשרות כזו
        return None


def show(text, widget=None, cnf=None):
    """טקסט לתצוגה בווידג'ט של Tk. widget: אם יש לו wraplength - שבירה לשורות מראש"""
    if not isinstance(text, str) or not htk.has_hebrew(text):
        return text
    if widget is not None and htk.MODE != "native":
        wl = _opt(widget, cnf, "wraplength")
        try:
            wl = int(widget.winfo_fpixels(wl))
        except Exception:
            try:
                wl = int(wl or 0)
            except Exception:
                wl = 0
        font = _font(widget, _opt(widget, cnf, "font"))
        if font is not None and (wl > 0 or not all(htk.line_fits(x) for x in text.split("\n"))):
            # שבירה לפי רוחב התווית, וגם (בווינדוס) של שורה ארוכה מדי לציור בבת אחת
            text = "\n".join(htk.wrap_lines(text, font, wl if wl > 0 else 10 ** 6))
    return htk.prepare(text)


def _values(values):
    if isinstance(values, (list, tuple)):
        return type(values)(show(v) for v in values)
    return show(values)


def install():
    global _installed
    if _installed:
        return
    _installed = True

    # תוויות, כפתורים, תפריטים (text / label) - בכל יצירה ובכל config
    orig_options = tk.Misc._options

    def _options(self, cnf, kw=None):
        if kw:
            cnf = tk._cnfmerge((cnf, kw))
        elif cnf:
            cnf = tk._cnfmerge(cnf)
        if cnf and ("text" in cnf or "label" in cnf):
            cnf = dict(cnf)
            if isinstance(cnf.get("text"), str):
                cnf["text"] = show(cnf["text"], self, cnf)
            if isinstance(cnf.get("label"), str):
                cnf["label"] = show(cnf["label"])
        return orig_options(self, cnf)

    tk.Misc._options = _options

    # הודעות: הפונקציות של המודול (מקבלות טקסט רגיל). פונקציה שכבר הוחלפה (למשל בבדיקה אוטומטית) נשארת
    for name in ("showinfo", "showwarning", "showerror", "askquestion", "askyesno", "askokcancel",
                 "askretrycancel", "askyesnocancel"):
        if getattr(getattr(messagebox, name), "__module__", "") == "tkinter.messagebox":
            setattr(messagebox, name, getattr(htk, name))

    # חלונות בחירת קובץ (ההודעות כבר מטופלות במודול, ולכן לא נוגעים בהן כאן)
    orig_show = commondialog.Dialog.show

    def dialog_show(self, **options):
        self.options.update(options)
        if isinstance(self, messagebox.Message):
            return orig_show(self)
        for k in ("title", "message", "detail"):
            if isinstance(self.options.get(k), str):
                self.options[k] = htk.prepare_dialog(self.options[k])
        return orig_show(self)

    commondialog.Dialog.show = dialog_show

    # כותרות חלונות
    orig_title = tk.Wm.wm_title

    def wm_title(self, string=None):
        return orig_title(self, htk.prepare_title(string) if string else string)

    tk.Wm.wm_title = tk.Wm.title = wm_title

    # לשוניות
    orig_nb_add, orig_nb_tab = ttk.Notebook.add, ttk.Notebook.tab

    def nb_add(self, child, **kw):
        if "text" in kw:
            kw["text"] = show(kw["text"])
        return orig_nb_add(self, child, **kw)

    def nb_tab(self, tab_id, option=None, **kw):
        if "text" in kw:
            kw["text"] = show(kw["text"])
        return orig_nb_tab(self, tab_id, option, **kw)

    ttk.Notebook.add, ttk.Notebook.tab = nb_add, nb_tab

    # טבלאות (Treeview): כותרות עמודות ותאים
    orig_heading, orig_insert, orig_item = ttk.Treeview.heading, ttk.Treeview.insert, ttk.Treeview.item

    def heading(self, column, option=None, **kw):
        if "text" in kw:
            kw["text"] = show(kw["text"])
        return orig_heading(self, column, option, **kw)

    def insert(self, parent, index, iid=None, **kw):
        if "text" in kw:
            kw["text"] = show(kw["text"])
        if "values" in kw:
            kw["values"] = _values(kw["values"])
        return orig_insert(self, parent, index, iid, **kw)

    def item(self, item, option=None, **kw):
        if "text" in kw:
            kw["text"] = show(kw["text"])
        if "values" in kw:
            kw["values"] = _values(kw["values"])
        return orig_item(self, item, option, **kw)

    ttk.Treeview.heading, ttk.Treeview.insert, ttk.Treeview.item = heading, insert, item


class DisplayVar(tk.StringVar):
    """StringVar של תווית (textvariable). set מקבל טקסט רגיל, ומה שמוצג עובר דרך tk_hebrew_fix.
    label: התווית שמציגה אותו (לשבירה לשורות לפי ה-wraplength שלה). get מחזיר את הטקסט הרגיל"""

    def __init__(self, master=None, label=None):
        super().__init__(master)
        self.label = label
        self._raw = ""

    def set(self, value):
        self._raw = value
        return super().set(show(value, self.label) if isinstance(value, str) else value)

    def get(self):
        return self._raw


def text_box(widget, he):
    """חלון טקסט לקריאה בלבד (דוח). בעברית: בחירה והעתקה בלי 'קפיצה' (שורות שלמות)"""
    if he:
        htk.fix_text_widget(widget)
    else:
        htk.fix_text_widget(widget, whole_lines=False)  # העתקה של הטקסט המקורי, אם יש בו עברית
    return widget


def entry(widget, he):
    """שדה הקלדה. בעברית (בווינדוס): הקלדה מעורבת מוצגת נכון. את הערך קוראים עם htk.entry_get"""
    if he:
        htk.fix_entry(widget)
    return widget


def limit_paste(widget, kind, he):
    """שדה הקלדה או חלון טקסט: הדבקה שתעבור את הגבול (input_limits) נדחית כולה, עם הודעה, לפני שהיא נכנסת לשדה.
    תופס כל דרך הדבקה של Tk: Ctrl+V (גם במקלדת עברית), Shift+Insert, ובלינוקס גם הכפתור האמצעי של העכבר"""
    is_text = isinstance(widget, tk.Text)

    def now():
        """כמה תווים יש בשדה, וכמה מהם מסומנים (ההדבקה מחליפה אותם)"""
        if is_text:
            total = widget.count("1.0", "end-1c", "chars")
            chosen = widget.count("sel.first", "sel.last", "chars") if widget.tag_ranges("sel") else 0
            number = lambda x: (x[0] if isinstance(x, tuple) else x) or 0  # פייתון 3.13 מחזיר מספר, וקודם tuple
            return number(total), number(chosen)
        chosen = widget.index("sel.last") - widget.index("sel.first") if widget.selection_present() else 0
        return len(widget.get()), chosen

    def check(selection):
        def handler(_event):
            try:
                new = len(widget.selection_get(selection=selection))
            except tk.TclError:  # אין טקסט בלוח - Tk מטפל בזה כרגיל
                return None
            total, chosen = now()
            # בלינוקס Tk מחליף את המסומן רק בחלק מהמקרים. ההפרש זניח לעומת הגבול
            if not input_limits.too_long(kind, total - chosen + new):
                return None
            messagebox.showwarning("הדבקה" if he else "Paste", input_limits.message(kind, total - chosen + new, he),
                                   parent=widget.winfo_toplevel())
            return "break"
        return handler

    widget.bind("<<Paste>>", check("CLIPBOARD"))
    widget.bind("<<PasteSelection>>", check("PRIMARY"))
    return widget


def set_text(widget, text, tags=()):
    """מחליף את כל התוכן של חלון טקסט (גם אם הוא נעול) בטקסט, דרך htk.text_insert"""
    state = widget.cget("state")
    widget.config(state="normal")
    widget.delete("1.0", "end")
    htk.text_insert(widget, "end", text, *tags)
    widget.config(state=state)
