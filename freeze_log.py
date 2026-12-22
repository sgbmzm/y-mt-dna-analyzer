# יומן האטות: כשהחלון לא מגיב יותר מ-2 שניות, נרשם לקובץ כמה זמן ובאיזה חלק של התוכנה.
# כך אפשר לדעת בדיוק מה מקפיא את התוכנה אצל המשתמש (בקבצים ובמחשב שלו), בלי לנחש.
# הרישום בתהליך צדדי: הוא לא מאט את התוכנה. הקובץ נשאר קטן (נשמרות רק 40 ההאטות האחרונות).
import collections
import os
import sys
import threading
import time
import traceback

LOG_PATH = None
MIN_SECONDS = 2.0      # האטה קצרה מזה לא נרשמת
_KEEP = 40             # כמה האטות אחרונות שומרים בקובץ
_HERE = os.path.dirname(os.path.abspath(__file__))
_OWN_FILES = {"y-mt-dna-analyzer.py", "tab_y.py", "yda_core.py", "tab_mt.py", "mtda_core.py", "hebrew_ui.py",
              "help_window.py", "zip_open.py", "app_lang.py", "input_limits.py", "tk_hebrew_fix.py"}
_generation = [0]      # בפתיחה מחדש של החלון (החלפת שפה) המעקב הישן נעצר


def start(root, data_dir, version=""):
    """מתחיל לעקוב. root - החלון הראשי, data_dir - התיקייה שבה נשמר הקובץ"""
    global LOG_PATH
    try:
        os.makedirs(data_dir, exist_ok=True)
    except OSError:
        return
    LOG_PATH = os.path.join(str(data_dir), "freeze_log.txt")
    main_id = threading.main_thread().ident
    last = [time.time()]
    _generation[0] += 1
    gen = _generation[0]
    root.bind("<Destroy>", lambda e: _generation.__setitem__(0, _generation[0] + 1) if e.widget is root else None, add="+")

    def tick():
        last[0] = time.time()
        try:
            root.after(100, tick)
        except Exception:
            pass

    def watch():
        samples = collections.Counter()
        frozen_since = None
        while gen == _generation[0]:
            time.sleep(0.1)
            gap = time.time() - last[0]
            if gap > 0.5:
                if frozen_since is None:
                    frozen_since = last[0]
                frame = sys._current_frames().get(main_id)
                if frame is not None and _in_dialog(frame):
                    # חלון של המערכת פתוח (בחירת קובץ, הודעה) ומחכה למשתמש - זו לא תקיעה
                    last[0] = time.time()
                    samples = collections.Counter()
                    frozen_since = None
                    continue
                if frame is not None:
                    samples[_where(frame)] += 1
            elif frozen_since is not None:
                seconds = last[0] - frozen_since
                if seconds >= MIN_SECONDS:
                    _write(seconds, samples, version)
                samples = collections.Counter()
                frozen_since = None

    root.after(100, tick)
    threading.Thread(target=watch, daemon=True).start()


_DIALOG_FILES = {"commondialog.py", "messagebox.py", "filedialog.py", "simpledialog.py"}


def _in_dialog(frame):
    while frame is not None:
        if os.path.basename(frame.f_code.co_filename) in _DIALOG_FILES or frame.f_code.co_name in ("dialog_show", "wait_window"):
            return True
        frame = frame.f_back
    return False


def _where(frame):
    """השרשרת של הפונקציות של התוכנה שרצות עכשיו, והפונקציה האחרונה (גם אם היא של ספרייה)"""
    stack = traceback.extract_stack(frame)
    own = [f.name for f in stack if os.path.basename(f.filename) in _OWN_FILES or os.path.abspath(f.filename).startswith(_HERE)]
    last = f"{os.path.basename(stack[-1].filename)}:{stack[-1].name}" if stack else ""
    return " > ".join(own[-8:]) + f"   [{last}]"


def _write(seconds, samples, version):
    total = sum(samples.values()) or 1
    lines = [f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {version}  the window did not respond for {seconds:.1f} s"]
    for where, n in samples.most_common(6):
        lines.append(f"  {100 * n / total:3.0f}%  {where}")
    try:
        old = []
        if os.path.exists(LOG_PATH):
            with open(LOG_PATH, encoding="utf-8") as f:
                old = f.read().split("\n\n")
        entries = [e for e in old if e.strip()][-(_KEEP - 1):] + ["\n".join(lines)]
        with open(LOG_PATH, "w", encoding="utf-8") as f:
            f.write("\n\n".join(entries) + "\n")
    except OSError:
        pass


def open_log(master=None, he=True):
    """פותח את היומן בתוכנה הרגילה של המחשב לקובצי טקסט (משם אפשר להעתיק ולשלוח)"""
    from tkinter import messagebox
    if not LOG_PATH or not os.path.exists(LOG_PATH):
        messagebox.showinfo("יומן האטות" if he else "Slowdown log",
                            "לא נרשמו האטות (החלון לא נתקע יותר משתי שניות)." if he
                            else "No slowdowns were recorded (the window did not stop for more than two seconds).",
                            parent=master)
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(LOG_PATH)
        else:
            import subprocess
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", LOG_PATH])
    except Exception:
        messagebox.showinfo("יומן האטות" if he else "Slowdown log", LOG_PATH, parent=master)
