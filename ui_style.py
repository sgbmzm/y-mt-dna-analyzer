# העיצוב של כל התוכנה במקום אחד: גופנים, צבעים, כפתורים ותפריטים.
# כל החלונות (Y-DNA, mtDNA, החלון הראשי) משתמשים בו, כדי שהתוכנה תיראה כמו תוכנה אחת.
import os
import sys

FONT = "Arial"
BODY = (FONT, 10)
BODY_BOLD = (FONT, 10, "bold")
SMALL = (FONT, 9)
TITLE = (FONT, 13, "bold")
SECTION = (FONT, 11, "bold")
RESULT = (FONT, 24, "bold")

# לכל צבע משמעות אחת בלבד
GREEN = "#1b7f3b"    # תוצאה
ORANGE = "#c05800"   # אזהרה / אין נתונים
RED = "#c62828"      # שגיאה
BLUE = "#1f4fa0"     # עבודה שרצה / מידע
MUTED = "gray35"     # טקסט משני
BAR_BG = "#e9eef5"   # פס התפריטים
PANEL_BG = "#f6f8fb" # מסגרת התוצאות
BUTTON_BG = "#f2f5fa"
BUTTON_HOVER = "#dce7f7"

PRIMARY_BUTTON = {"bg": "#1f4fa0", "fg": "white", "activebackground": "#163c7a", "activeforeground": "white",
                  "font": (FONT, 12, "bold"), "relief": "flat", "padx": 18, "pady": 8, "cursor": "hand2"}


def apply(root):
    """ברירות מחדל לכל הווידג'טים שנוצרים אחרי הקריאה (מה שלא קובע לעצמו אחרת)"""
    for pattern, value in (
            ("*Font", BODY), ("*Button.font", BODY), ("*Label.font", BODY), ("*Menubutton.font", BODY),
            ("*Menu.font", BODY), ("*Button.padX", 12), ("*Button.padY", 4), ("*Button.relief", "raised"),
            ("*Button.borderWidth", 2), ("*Button.background", BUTTON_BG), ("*Button.activeBackground", BUTTON_HOVER),
            ("*Button.cursor", "hand2"), ("*Menubutton.relief", "flat"),
            ("*Menubutton.padX", 10), ("*Menubutton.padY", 4)):
        root.option_add(pattern, value)
    try:
        from tkinter import ttk
        style = ttk.Style(root)
        style.configure("TNotebook.Tab", font=BODY_BOLD, padding=(14, 5))
        style.configure("Treeview.Heading", font=BODY_BOLD)
    except Exception:
        pass
    set_icon(root)

    # מעבר עכבר מעל כפתור רגיל: צבע אחר, כדי שיהיה ברור שאפשר ללחוץ
    def enter(event):
        w = event.widget
        try:
            if str(w.cget("state")) != "disabled" and w.cget("bg") == BUTTON_BG:
                w.config(bg=BUTTON_HOVER)
                w._hovered = True
        except Exception:
            pass

    def leave(event):
        w = event.widget
        if getattr(w, "_hovered", False):
            try:
                w.config(bg=BUTTON_BG)
            except Exception:
                pass
            w._hovered = False

    root.bind_class("Button", "<Enter>", enter, add="+")
    root.bind_class("Button", "<Leave>", leave, add="+")


def resource(name):
    """נתיב לקובץ שמצורף לתוכנה (גם בחבילה של PyInstaller)"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    for path in (os.path.join(base, "assets", name), os.path.join(base, name)):
        if os.path.exists(path):
            return path
    return None


def set_icon(window):
    import tkinter as tk
    path = resource("app_icon_64.png")
    if not path:
        return
    try:
        image = tk.PhotoImage(master=window, file=path)
        window.iconphoto(True, image)
        window._app_icon = image  # שלא יימחק
    except Exception:
        pass
