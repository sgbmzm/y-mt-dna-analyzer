# רכיבים משותפים לשתי הלשוניות (Y-DNA ו-mtDNA), כדי ששתיהן ייראו ויתנהגו אותו דבר.
import tkinter as tk

import ui_style


class ResultHeader(tk.Frame):
    """ראש התוצאה של קו אחד: שם הענף (גדול), שורת הסבר, אזהרה, איכות הנתונים, שורות כפתורים, פרטים.
    כל לשונית רק ממלאת אותו בנתונים שלה"""

    def __init__(self, master, he, wrap=760):
        super().__init__(master)
        self.he = he
        anchor, justify = ("e", "right") if he else ("w", "left")
        opts = {"anchor": anchor, "justify": justify, "wraplength": wrap}
        self.name = tk.Label(self, text="", fg=ui_style.GREEN, font=ui_style.RESULT, anchor=anchor)
        self.name.pack(fill="x")
        self.age = tk.Label(self, text="", fg="gray25", font=ui_style.BODY, **opts)  # מתי נוצר הענף, ומתי חי האב / האם המשותפים האחרונים
        self.age.pack(fill="x")
        self.line = tk.Label(self, text="", fg=ui_style.GREEN, font=ui_style.BODY_BOLD, **opts)
        self.line.pack(fill="x")
        self.warn = tk.Label(self, text="", fg=ui_style.ORANGE, font=ui_style.BODY_BOLD, **opts)
        self.warn.pack(fill="x")
        # שורה נוספת שאפשר ללחוץ עליה (למשל ענפי כוהנים ולוויים, עם קישור לאתר)
        self.link = tk.Label(self, text="", font=ui_style.BODY_BOLD, cursor="hand2", **opts)
        self.link.pack(fill="x")
        self._link_cmd = None
        self.link.bind("<Button-1>", lambda e: self._link_cmd and self._link_cmd())
        self.quality = tk.Label(self, text="", fg=ui_style.MUTED, font=ui_style.SMALL, **opts)
        self.quality.pack(fill="x")
        self.buttons = tk.Frame(self)
        self.buttons.pack(fill="x", pady=(6, 4))
        self.rows = [tk.Frame(self.buttons), tk.Frame(self.buttons)]  # שתי שורות: נכנס גם בחלון צר
        for row in self.rows:
            row.pack(anchor=anchor)
        self.details = tk.Label(self, text="", fg="gray15", **opts)
        self.details.pack(fill="x", pady=(4, 0))

    def show_buttons(self, first, second=()):
        side = "right" if self.he else "left"
        self.hide_buttons(list(first) + list(second))
        for row, group in zip(self.rows, (first, second)):
            for b in group:
                b.pack(in_=row, side=side, padx=4, pady=2)

    @staticmethod
    def hide_buttons(buttons):
        for b in buttons:
            try:
                b.pack_forget()
            except tk.TclError:
                pass

    def set_age(self, formed=None, common=None, maternal=False):
        he = self.he
        parts = []
        if formed not in (None, "", "?"):
            parts.append(f"הענף נוצר לפני כ־{formed} שנה" if he else f"The branch formed about {formed} years ago")
        if common not in (None, "", "?"):
            who = ("האם המשותפת האחרונה" if maternal else "האב המשותף האחרון") if he else \
                ("the most recent common maternal ancestor" if maternal else "the most recent common paternal ancestor")
            parts.append(f"{who} של כל מי שנבדק בו חי{'תה' if maternal and he else ''} לפני כ־{common} שנה" if he else
                         f"{who} of everyone tested in it lived about {common} years ago")
        text = " · ".join(parts)
        self.age.config(text=text[:1].upper() + text[1:] if not he else text)

    def set_link(self, text="", color=None, command=None):
        self.link.config(text=text, fg=color or ui_style.BLUE)
        self._link_cmd = command

    def set_quality(self, quality):
        """quality: (רמה, טקסט) או None"""
        if not quality:
            self.quality.config(text="")
            return
        level, text = quality
        self.quality.config(text=text, fg={"low": ui_style.ORANGE, "medium": ui_style.BLUE,
                                           "good": ui_style.GREEN}.get(level, ui_style.MUTED))


def report_failure(part, en, he_text, tb_str, parent=None):
    """
    הדרך היחידה להציג שגיאה בתוכנה: הודעה ברורה בשפת הממשק (מה לא הצליח + השורה האחרונה של השגיאה),
    והפרטים הטכניים ביומן השגיאות error_log.txt בתיקיית הנתונים
    """
    import os
    from tkinter import messagebox
    import app_lang
    print(tb_str)
    try:
        from app_version import APP_VERSION
        os.makedirs(app_lang.data_dir(), exist_ok=True)
        with open(os.path.join(app_lang.data_dir(), "error_log.txt"), "a", encoding="utf-8") as f:
            f.write(f"--- {APP_VERSION} {part}: {en}\n{tb_str}\n")
    except Exception:
        pass
    last = (str(tb_str).strip().splitlines() or [""])[-1]
    L = app_lang.L
    messagebox.showerror(L("Error", "שגיאה"), L(en, he_text) + "\n\n" + last + "\n\n" +
                         L("Details were saved in the error log (Data & settings menu).",
                           "הפרטים נשמרו ביומן השגיאות (בתפריט 'נתונים והגדרות')."), parent=parent)


def report_header(he, part, tree_version, quality=None, source=""):
    """כותרת אחידה לכל דוח שנשמר: התוכנה וגרסתה, התאריך, הקובץ, גרסת העץ ואיכות הנתונים"""
    import datetime
    from app_version import APP_NAME, APP_VERSION
    tree_version = str(tree_version or "").replace("( !!!)", "").strip() or "?"
    lines = [f"{APP_NAME} {APP_VERSION}  -  {part}",
             ("תאריך: " if he else "Date: ") + datetime.date.today().isoformat()]
    if source:
        lines.append(("קובץ: " if he else "File: ") + str(source))
    lines.append(("התוצאה לפי העץ של YFull שפורסם עד עכשיו, גרסה: " if he else
                  "Result according to the YFull tree published so far, version: ") + tree_version)
    if quality:
        lines.append(quality[1])
    lines.append("https://github.com/sgbmzm/y-mt-dna-analyzer")
    return "\n".join(lines) + "\n" + "=" * 60 + "\n\n"
