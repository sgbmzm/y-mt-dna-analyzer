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


GROUP_STATES = {  # סימן וצבע לכל מצב (אחיד בשני הקווים)
    "in": ("✓", "#1b7f3b"), "maybe": ("?", "#1f4fa0"), "unknown": ("⚠", "#c05800"), "none": ("•", "gray30"),
}


def groups_window(master, he, title, state, headline, meaning, link_text, link_command, technical, branch_line=""):
    """חלון הקבוצות היהודיות: תשובה, מה זה אומר, הסתייגות, קישור, ולמטה פרטים טכניים (למומחים)"""
    import ui_style
    icon, color = GROUP_STATES.get(state, GROUP_STATES["none"])
    win = tk.Toplevel(master)
    win.title(title)
    win.transient(master)
    anchor, justify = ("e", "right") if he else ("w", "left")
    body = tk.Frame(win, padx=18, pady=14)
    body.pack(fill="both", expand=True)
    if branch_line:  # שורה ראשונה: הענף (עברית ושם באנגלית - בשורה משלה, כדי שלא יתערבבו)
        tk.Label(body, text=branch_line, font=(ui_style.FONT, 11, "bold"), fg="gray25", anchor=anchor).pack(fill="x")
    tk.Label(body, text=f"{icon} {headline}", font=(ui_style.FONT, 13, "bold"), fg=color, wraplength=620,
             justify=justify, anchor=anchor).pack(fill="x", pady=(2, 10))
    tk.Label(body, text=meaning, wraplength=620, justify=justify, anchor=anchor).pack(fill="x")
    tk.Label(body, text=("למה זה לא ודאי: הענף שלך הוא הערכה (בקובץ באיכות נמוכה – פחות ודאי); הקבוצה נבנית ממי שנבדק "
                         "והצטרף; והדנ״א מראה רק קו ביולוגי אחד מתוך אלפי אבות קדמונים. זו הערכה בלבד, לא הוכחה למוצא.")
             if he else ("Why this is not certain: your branch is an estimate (less certain in a low-quality file); the group "
                         "is built from those who tested and joined; and DNA shows only one biological line out of thousands "
                         "of ancestors. An estimate only, not proof of ancestry."),
             fg="gray35", font=ui_style.SMALL, wraplength=620, justify=justify, anchor=anchor).pack(fill="x", pady=(8, 10))
    row = tk.Frame(body)
    row.pack(fill="x")
    side = "right" if he else "left"
    if link_command:
        tk.Button(row, text=link_text, command=link_command).pack(side=side, padx=(0, 6))
    details = tk.Frame(body)
    shown = [False]

    def toggle():
        shown[0] = not shown[0]
        if shown[0]:
            details.pack(fill="both", expand=True, pady=(10, 0))
            more.config(text="הסתר פרטים נוספים" if he else "Hide more details")
        else:
            details.pack_forget()
            more.config(text="פרטים נוספים (למומחים)" if he else "More details (experts)")

    more = tk.Button(row, text="פרטים נוספים (למומחים)" if he else "More details (experts)", command=toggle)
    if technical.strip():
        more.pack(side=side, padx=6)
    t = tk.Text(details, height=10, wrap="none" if he else "word", font=FONT, padx=8, pady=6)
    t.pack(fill="both", expand=True)
    t.tag_configure("rtl", justify="right")
    hebrew_ui.text_box(t, he)
    t._last_w = 0
    t.bind("<Configure>", lambda e: (t.winfo_width() != t._last_w) and (setattr(t, "_last_w", t.winfo_width()) or _fill(t, technical, he)),
           add="+")
    tk.Button(win, text="סגור" if he else "Close", command=win.destroy).pack(side="bottom", pady=6)
    win.update_idletasks()
    win.minsize(700, 0)  # הגובה לפי התוכן (גדל כשפותחים את הפרטים הטכניים)
    return win


def text_panel(parent, he, plain=False):
    """תיבת טקסט לקריאה בלבד עם גלילה, שמסדרת עברית מחדש כשהרוחב משתנה. מחזיר (מסגרת, פונקציה להחלפת הטקסט).
    משמשת גם בחלון העזרה וגם בלשוניות "כל הפרטים" - צורה אחת לכל טקסט ארוך בתוכנה"""
    frame = tk.Frame(parent)
    # גובה קטן: הלשונית מתרחבת למקום הפנוי, ולא דוחפת את החלון לגלילה
    # plain: טקסט טכני ארוך (בעיקר אנגלית ומספרים) - נכנס כמו שהוא, בלי סידור מחדש של שורות (מהיר גם באלפי שורות)
    t = tk.Text(frame, wrap="none" if (he or plain) else "word", font=FONT, padx=10, pady=8, height=8)
    sb = ttk.Scrollbar(frame, orient="vertical", command=t.yview)
    t.config(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    t.pack(fill="both", expand=True)
    t.tag_configure("rtl", justify="right")
    if not plain:
        hebrew_ui.text_box(t, he)
    t._last_w = 0
    t._text = ""

    def fill():
        if plain:
            t.config(state="normal")
            t.delete("1.0", "end")
            t.insert("1.0", t._text)
            t.config(state="disabled")
        else:
            _fill(t, t._text, he)

    def on_resize(_e=None):
        if t.winfo_width() > 1 and t.winfo_width() != t._last_w:
            t._last_w = t.winfo_width()
            fill()

    def set_text(text):
        # רק כשהתיבה מוצגת: סידור טקסט ארוך לפי הרוחב לוקח זמן, ואין טעם לעשות אותו ללשונית שלא רואים
        t._text = text or ""
        t._last_w = 0
        if t.winfo_ismapped() and t.winfo_width() > 1:
            t._last_w = t.winfo_width()
            fill()

    t.bind("<Configure>", lambda e: t.after(100, on_resize), add="+")
    return frame, set_text


def show_help(master, he, sections, select=0, title=None):
    """sections: רשימה של (כותרת, טקסט). כמה חלקים - כל אחד בלשונית"""
    win = tk.Toplevel(master)
    win.title(title or ("עזרה" if he else "Help"))
    win.geometry("780x620")
    tk.Button(win, text="סגור" if he else "Close", command=win.destroy).pack(side="bottom", pady=6)
    nb = ttk.Notebook(win) if len(sections) > 1 else None
    for title, text in sections:
        frame, set_text = text_panel(nb if nb else win, he)
        set_text(text)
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
