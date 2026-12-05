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


# השפה של הרגע הזה - אחת לכל התוכנה. נקבעת פעם אחת בפתיחה (ובהחלפת שפה) דרך use()
LANG = None


def use(lang):
    """קובע את השפה לכל החלקים: הממשק, ומנועי הניתוח (yda_core / mtda_core) שכותבים את הטקסטים של התוצאות"""
    global LANG
    LANG = "he" if lang == "he" else "en"
    import sys
    for name in ("yda_core", "mtda_core"):
        mod = sys.modules.get(name)
        if mod is None:
            try:
                mod = __import__(name)
            except Exception:
                continue
        mod.LANG = LANG
    return LANG


def L(en, he):
    """הטקסט בשפה הנוכחית. הפונקציה היחידה לתרגום בממשק (גם tab_y וגם tab_mt קוראים לה)"""
    return he if LANG == "he" else en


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


def data_dir():
    try:
        from platformdirs import user_data_dir
        return user_data_dir(appname="y_mt_dna_analyzer", appauthor=False, roaming=False)
    except ImportError:
        return os.path.join(os.path.expanduser("~"), ".y_mt_dna_analyzer")


