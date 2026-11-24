# שפת הממשק (אנגלית / עברית) - משותפת לשני החלקים (Y ו-mtDNA) ולתוכנה המשולבת
# נשמרת בקובץ mtda_settings.json בתיקיית הנתונים של התוכנה (key "lang"). ברירת המחדל: אנגלית

import json
import os

SETTINGS_FILE = "mtda_settings.json"
RLE, PDF = "\u202b", "\u202c"


def get_lang(data_dir):
    try:
        with open(os.path.join(data_dir, SETTINGS_FILE), encoding="utf-8") as f:
            return json.load(f).get("lang", "en")
    except Exception:
        return "en"


def set_lang(data_dir, lang):
    try:
        path = os.path.join(data_dir, SETTINGS_FILE)
        try:
            with open(path, encoding="utf-8") as f:
                settings = json.load(f)
        except Exception:
            settings = {}
        settings["lang"] = lang
        os.makedirs(data_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings, f)
    except Exception:
        pass


def rtl(text):
    """כל שורה עטופה בסימני כיוון (RLE...PDF), כדי ש-Windows יציג אותה מימין לשמאל"""
    return "\n".join(RLE + x + PDF if x.strip() else x for x in str(text).split("\n"))


def confirm_hebrew(messagebox):
    """הודעה (באנגלית ובעברית) לפני מעבר לעברית. מחזירה True אם המשתמש אישר"""
    return messagebox.askokcancel(
        "Hebrew display / תצוגה בעברית",
        "The Hebrew display is less good than the English one: tkinter does not fully support right-to-left text,\n"
        "so words, numbers and branch names may appear in the wrong place in a line. Use it with care,\n"
        "and check important results in English.\n\n"
        "התצוגה בעברית פחות טובה מהתצוגה באנגלית: tkinter לא תומך באופן מלא בטקסט מימין לשמאל,\n"
        "ולכן מילים, מספרים ושמות ענפים עלולים לקפוץ למקום הלא נכון בשורה. יש להשתמש בזהירות,\n"
        "ולבדוק תוצאות חשובות באנגלית.\n\n"
        "Switch to Hebrew? / לעבור לעברית?")


# ---------- הסכמה לתנאי השימוש: בכניסה לתוכנה (פעם אחת לכל גרסה) ----------
DISCLAIMER_TITLE = "Terms of use / תנאי שימוש"
DISCLAIMER = (
    "The results of this program are estimates only, and may be wrong.\n"
    "They do not prove Jewish (or any other) ancestry, and must not be used alone for any decision.\n"
    "Use them with care, and only if you understand what they mean.\n"
    "All use is at your own responsibility; the authors are not responsible for any result or its use.\n\n"
    "תוצאות התוכנה הן הערכה בלבד, והן עלולות להיות שגויות.\n"
    "הן אינן מוכיחות מוצא יהודי (או כל מוצא אחר), ואין להסתמך עליהן לבדן בשום החלטה.\n"
    "יש להשתמש בהן בזהירות, ורק מי שמבין את משמעותן.\n"
    "כל שימוש הוא על אחריות המשתמש בלבד; לכותבי התוכנה אין אחריות על שום תוצאה או על השימוש בה.\n\n"
    "Do you agree? / האם אתה מסכים?")


def data_dir():
    try:
        from platformdirs import user_data_dir
        return user_data_dir(appname="y_mt_dna_analyzer", appauthor=False, roaming=False)
    except ImportError:
        return os.path.join(os.path.expanduser("~"), ".y_mt_dna_analyzer")


def accept_terms(root):
    """שואל פעם אחת לכל גרסה. אם המשתמש לא מסכים - התוכנה נסגרת. מחזיר True אם מותר להמשיך"""
    if os.environ.get("YMTDA_ACCEPT_TERMS") == "1":  # בדיקות אוטומטיות בלבד
        return True
    from tkinter import messagebox
    try:
        from app_version import APP_VERSION
    except Exception:
        APP_VERSION = "?"
    d = data_dir()
    path = os.path.join(d, SETTINGS_FILE)
    try:
        with open(path, encoding="utf-8") as f:
            settings = json.load(f)
    except Exception:
        settings = {}
    if settings.get("terms_accepted") == APP_VERSION:
        return True
    root.withdraw()
    ok = messagebox.askyesno(DISCLAIMER_TITLE, DISCLAIMER, parent=root)
    if not ok:
        root.destroy()
        return False
    settings["terms_accepted"] = APP_VERSION
    try:
        os.makedirs(d, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings, f)
    except Exception:
        pass
    root.deiconify()
    return True
