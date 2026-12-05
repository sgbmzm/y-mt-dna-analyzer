# שפת הממשק (אנגלית / עברית) - משותפת לשני החלקים (Y ו-mtDNA) ולתוכנה המשולבת
# נשמרת בקובץ mtda_settings.json בתיקיית הנתונים של התוכנה (key "lang"). ברירת המחדל: שפת מערכת ההפעלה

import json
import os

import hebrew_ui

# כל טקסט שמוצג עובר דרך tk_hebrew_fix (ראו hebrew_ui.py). לכן בקוד כותבים טקסט רגיל, בלי סימני כיוון
hebrew_ui.install()

SETTINGS_FILE = "mtda_settings.json"


def system_lang():
    """שפת מערכת ההפעלה: he או en (בפתיחה הראשונה, לפני שהמשתמש בחר שפה)"""
    try:
        if os.name == "nt":
            import ctypes
            return "he" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0D else "en"
        import locale
        names = [os.environ.get(k, "") for k in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE")]
        names.append(locale.getlocale()[0] or "")
        if any(n.lower().startswith(("he", "iw")) for n in names if n):
            return "he"
        if os.uname().sysname == "Darwin":
            import subprocess
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True, timeout=3).stdout
            first = out.replace("(", "").replace('"', "").strip().split(",")[0].strip().lower()
            return "he" if first.startswith(("he", "iw")) else "en"
    except Exception:
        pass
    return "en"


def get_lang(data_dir):
    try:
        with open(os.path.join(data_dir, SETTINGS_FILE), encoding="utf-8") as f:
            lang = json.load(f).get("lang")
        if lang in ("he", "en"):
            return lang
    except Exception:
        pass
    return system_lang()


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
