"""
tk_hebrew_fix - עברית תקינה בתוכנות tkinter, בכל מערכת. קובץ אחד, בלי התקנה.
מאגר: https://github.com/sgbmzm/tk_hebrew_fix  (בעבר: hebrew_tk במאגר python-tk91-hebrew)

שימוש בסיסי, בראש התוכנה:

    import tkinter as tk
    import tk_hebrew_fix as htk

    tk.Label(root, text=htk.prepare("זריחה: 04:54:11"))       # כל טקסט ש-Tk מצייר
    root.title(htk.prepare_title("כוכבים וזמנים"))              # כותרת חלון (מערכת ההפעלה מציירת)
    messagebox.showinfo(htk.prepare_dialog("נשמר"), htk.prepare_dialog("הקובץ נשמר"))   # הודעות
    htk.text_insert(text_widget, "end", "שורה\\nשורה")          # במקום text_widget.insert
    htk.fix_text_widget(text_widget)                            # חלון טקסט: בחירה והעתקה בלי "קפיצה"
    htk.fix_entry(entry); value = htk.entry_get(entry)          # שדה הקלדה

המודול מזהה לבד את המערכת ואת גרסת ה-Tk, ובוחר מצב (MODE). כל המצבים נבדקו בצילומים;
ראו tests/small/RESULTS.md ו-docs/OPTIONS.md.
עובד עם הפייתון הרגיל (Tk 8.6). Tk 9.1 לא נדרש; אם הוא קיים (לינוקס), המודול מזהה אותו לבד.

  native - לינוקס עם Tk 9.1 ומעלה (שנבנה עם תמיכה בכתיבה מימין לשמאל).
           Tk מסדר בעצמו. הטקסט לא משתנה. בחירה, העתקה והקלדה תקינות.
  visual - לינוקס עם Tk 8.6. Tk לא מסדר כלום, ולכן כל שורה מסודרת מראש בסדר התצוגה
           (האלגוריתם הדו-כיווני של יוניקוד, rtl_text מ-primer1_GUI; זהה ל-FriBidi בבדיקות).
           התצוגה תקינה. העתקה תקינה רק דרך fix_text_widget. הקלדת עברית מוצגת הפוכה (אין פתרון).
           שורות ארוכות: לשבור עם wrap_lines ולהציג עם wrap="none".
  embed  - ווינדוס עם Tk 8.6 (הפייתון הרגיל). כל שורה עברית עטופה ב-RLE...PDF (תווים בלתי נראים).
           הטקסט נשאר בסדר הכתיבה. בחלון טקסט צריך fix_text_widget נגד ה"קפיצה" בלחיצה,
           ובשדה הקלדה fix_entry.
  win91  - ווינדוס עם Tk 9.1. סידור מיוחד מראש (rtl_text). התצוגה תקינה, אבל בחירה, העתקה והקלדה
           שבורות. עדיף לא להשתמש ב-Tk 9.1 בווינדוס.

תיקון אוטומטי (בייבוא): ב-Tk 9.1 ומעלה, Tk מוסיף לשורות "עבריות נקיות" בחלון טקסט תג אוטומטי
(tk_rtl_right) שמיישר לימין וגובר על יישור שהתוכנה קבעה (למשל מירכוז). המודול יוצר את התג מראש
בכל חלון טקסט ומוריד אותו לעדיפות הנמוכה ביותר, כך שהיישור של התוכנה גובר.

לכפות מצב (לבדיקה): משתנה הסביבה TK_HEBREW_FIX_MODE=native/visual/embed/win91.
"""

import os
import platform
import re
import sys


def _frozen_tk_library():
    """בתוכנה ארוזה (PyInstaller): אם ספריית הסקריפטים של Tk/Tcl נארזה כתיקייה בשם tk9.* / tcl9.*
    (למשל --add-data "/opt/python-tk91/lib/tk9.1:tk9.1"), להפנות אליה את Tk.
    בלי זה, Tk 9.1 מחפש אותה בנתיב של מחשב הבנייה ולא נפתח במחשב אחר."""
    if not getattr(sys, "frozen", False):
        return
    roots = [getattr(sys, "_MEIPASS", ""), os.path.dirname(sys.executable)]
    for var, prefix, marker in (("TK_LIBRARY", "tk9", "tk.tcl"), ("TCL_LIBRARY", "tcl9", "init.tcl")):
        if os.environ.get(var):
            continue
        for root in roots:
            try:
                names = sorted(os.listdir(root)) if root else []
            except OSError:
                continue
            for name in names:
                path = os.path.join(root, name)
                if name.startswith(prefix) and os.path.isfile(os.path.join(path, marker)):
                    os.environ[var] = path
                    break
            if os.environ.get(var):
                break


_frozen_tk_library()

import tkinter  # noqa: E402

__version__ = "0.5.0"

RLE, PDF, RLM, LRM = "‫", "‬", "‏", "‎"
_CONTROLS = re.compile("[‎‏‪-‮⁦-⁩]")
_SYSTEM = platform.system()
_TK = float(tkinter.TkVersion)
MODES = ("native", "visual", "embed", "win91")


# ---------------------------------------------------------------------------
# זיהוי
# ---------------------------------------------------------------------------

def _linux_tk_has_bidi():
    """Tk 9.1 בלינוקס מסדר עברית רק אם נבנה עם HarfBuzz. הספרייה נטענת יחד עם Tk."""
    try:
        import _tkinter  # noqa: F401
        with open("/proc/self/maps", encoding="utf-8", errors="ignore") as maps:
            return "harfbuzz" in maps.read()
    except Exception:
        return False


def _detect_mode():
    forced = os.environ.get("TK_HEBREW_FIX_MODE") or os.environ.get("HEBREW_TK_MODE")
    if forced in MODES:
        return forced
    if _SYSTEM == "Windows":
        return "win91" if _TK >= 9.1 else "embed"
    if _SYSTEM == "Darwin":
        return "native"   # לא נבדק במק
    return "native" if (_TK >= 9.1 and _linux_tk_has_bidi()) else "visual"


MODE = _detect_mode()
NATIVE_BIDI = MODE == "native"
TK_SHOWS_HEBREW = MODE == "native"          # תאימות לגרסה 0.1: אין צורך בשום טיפול
TEXT_IS_LOGICAL = MODE in ("native", "embed")   # הטקסט בחלון בסדר הכתיבה (בחירה והעתקה רגילות)


# ---------------------------------------------------------------------------
# rtl_text - סידור לפי האלגוריתם הדו-כיווני של יוניקוד (UAX #9), לשורה מימין לשמאל.
# מקור: primer1_GUI (ענף test-build-windows). נבדק מול FriBidi.
# ---------------------------------------------------------------------------

_MIRROR = {"(": ")", ")": "(", "[": "]", "]": "[", "{": "}", "}": "{",
           "<": ">", ">": "<", "«": "»", "»": "«"}


def _bidi_class(c):
    o = ord(c)
    if 0x0590 <= o <= 0x05FF or 0xFB1D <= o <= 0xFB4F or c == RLM:
        return "R"
    if c.isdigit() and c.isascii():
        return "EN"
    if c in "+-":
        return "ES"
    if c in ",.:/":
        return "CS"
    if c in "%#$°±":
        return "ET"
    if c in " \t":
        return "WS"
    if c.isalpha() or c == LRM:
        return "L"
    return "ON"


_OPEN, _CLOSE = "([{", ")]}"


def _strong(x):
    """לכללי N: מספר (EN) נחשב כמו עברית"""
    return "R" if x in ("R", "EN") else ("L" if x == "L" else None)


def _resolve(line):
    """הסוג הסופי של כל תו בשורה מימין לשמאל: 'R', 'L' או 'EN' (מספר שנשאר מספר).
    כללי W, ואחריהם N0 (זוגות סוגריים, BD16) ו-N1/N2 של UAX #9."""
    n = len(line)
    t = [_bidi_class(c) for c in line]
    for i in range(1, n - 1):                                   # W4
        if t[i] in ("ES", "CS") and t[i - 1] == "EN" and t[i + 1] == "EN":
            t[i] = "EN"
    i = 0
    while i < n:                                                # W5
        if t[i] == "ET":
            j = i
            while j < n and t[j] == "ET":
                j += 1
            if (i > 0 and t[i - 1] == "EN") or (j < n and t[j] == "EN"):
                for k in range(i, j):
                    t[k] = "EN"
            i = j
        else:
            i += 1
    t = ["ON" if x in ("ES", "ET", "CS") else x for x in t]     # W6
    last_strong = "R"
    for i in range(n):                                          # W7
        if t[i] in ("L", "R"):
            last_strong = t[i]
        elif t[i] == "EN" and last_strong == "L":
            t[i] = "L"

    # N0: זוג סוגריים מקבל כיוון אחד. בלי זה, "(GenBank)" ליד עברית יוצא עם סוגריים הפוכים
    pairs, stack = [], []
    for i, c in enumerate(line):                                # BD16
        if t[i] != "ON":
            continue
        if c in _OPEN:
            if len(stack) >= 63:
                break
            stack.append((_CLOSE[_OPEN.index(c)], i))
        elif c in _CLOSE:
            for k in range(len(stack) - 1, -1, -1):
                if stack[k][0] == c:
                    pairs.append((stack[k][1], i))
                    del stack[k:]
                    break
    for o, c in sorted(pairs):
        inside = {_strong(x) for x in t[o + 1:c]} - {None}
        if "R" in inside:                                       # N0 b
            d = "R"
        elif "L" in inside:                                     # N0 c
            d = "R"
            for k in range(o - 1, -1, -1):
                if _strong(t[k]):
                    d = _strong(t[k])
                    break
        else:                                                   # N0 d
            continue
        t[o] = t[c] = d

    i = 0
    while i < n:                                                # N1/N2
        if t[i] in ("WS", "ON"):
            j = i
            while j < n and t[j] in ("WS", "ON"):
                j += 1
            before = _strong(t[i - 1]) if i > 0 else "R"
            after = _strong(t[j]) if j < n else "R"
            d = before if before == after else "R"
            for k in range(i, j):
                t[k] = d
            i = j
        else:
            i += 1
    return t


def visual(line):
    """סדר התצוגה (משמאל לימין) של שורה אחת מימין לשמאל."""
    n = len(line)
    if n == 0:
        return line
    levels = [1 if x == "R" else 2 for x in _resolve(line)]     # I2
    chars = list(line)
    for i in range(n):                                          # L4
        if levels[i] == 1 and chars[i] in _MIRROR:
            chars[i] = _MIRROR[chars[i]]
    i = 0
    while i < n:                                                # L2
        if levels[i] == 2:
            j = i
            while j < n and levels[j] == 2:
                j += 1
            chars[i:j] = chars[i:j][::-1]
            i = j
        else:
            i += 1
    return "".join(chars[::-1])


def _embed_line(line):
    """שורה לווינדוס עם Tk 8.6: RLE...PDF, ובנוסף RLM/LRM בלתי נראה בכל מקום שבו סימן ניטרלי
    (סוגריים, רווח, נקודתיים) צמוד לכיוון אחר מזה שהוא צריך לקבל לפי האלגוריתם המלא.
    כך גם ווינדוס (שלא מיישם את כלל הסוגריים N0) מציג "(GenBank)" או "(Y-DNA + mtDNA יחד)" נכון.
    RLM נוסף תמיד מיד אחרי ה-RLE: בלעדיו, סוגריים בתחילת השורה מוצגים הפוכים (נבדק בצילום בווינדוס)."""
    t = _resolve(line)
    kind = [_bidi_class(c) for c in line]
    neutral = [k in ("WS", "ON", "CS", "ES", "ET") and t[i] != "EN" for i, k in enumerate(kind)]
    out = []
    n = len(line)
    for i, c in enumerate(line):
        if not neutral[i]:
            out.append(c)
            continue
        d = _strong(t[i])
        mark = RLM if d == "R" else LRM
        if (_strong(t[i - 1]) if i else "R") != d:            # השכן מימין בכתיבה (או תחילת השורה)
            out.append(mark)
        out.append(c)
        if (_strong(t[i + 1]) if i < n - 1 else "R") != d:    # השכן הבא (או סוף השורה)
            out.append(mark)
    return RLE + RLM + "".join(out) + PDF


def _windows_tk91_line(line):
    """שורה ל-Tk 9.1 בווינדוס: חלקים בסדר התצוגה, כל רצף עברי בסדר הכתיבה ומגודר ב-LRM."""
    v = visual(line)
    out = []
    i, n = 0, len(v)
    while i < n:
        if _bidi_class(v[i]) == "R":
            j = i + 1
            last_r = i
            while j < n:
                c = _bidi_class(v[j])
                if c == "R":
                    last_r = j
                elif c != "WS":
                    break
                j += 1
            out.append(LRM + v[i:last_r + 1][::-1] + LRM)
            i = last_r + 1
        else:
            out.append(v[i])
            i += 1
    return "".join(out)


# ---------------------------------------------------------------------------
# הכנת טקסט
# ---------------------------------------------------------------------------

def has_hebrew(text):
    return any(_bidi_class(c) == "R" for c in text)


def _prepare_line(line):
    if MODE == "native" or not has_hebrew(line):
        return line
    if MODE == "visual":
        return visual(line)
    if MODE == "embed":
        return line if line.startswith(RLE) else _embed_line(line)
    return _windows_tk91_line(line)


def prepare(text):
    """מכין טקסט (או רשימה של טקסטים) להצגה ב-Tk לפי המצב. לקרוא פעם אחת בלבד לכל טקסט."""
    if isinstance(text, (list, tuple)):
        return type(text)(prepare(x) for x in text)
    if not isinstance(text, str):
        return text
    return "\n".join(_prepare_line(x) for x in text.split("\n"))


reverse = prepare      # תאימות לשם הישן (גרסה 0.1 ו-reverse של התוכנות)


def prepare_title(text):
    """לכותרת חלון (root.title) ולחלונות שמערכת ההפעלה מציירת, לא Tk.
    בלינוקס מנהל החלונות מסדר בעצמו, ולכן הטקסט לא משתנה. בווינדוס: RLE...PDF."""
    if _SYSTEM != "Windows" or not isinstance(text, str) or not has_hebrew(text):
        return text
    return "\n".join(_embed_line(x) if has_hebrew(x) else x for x in text.split("\n"))


def prepare_dialog(text):
    """לטקסט של הודעות (messagebox) וחלונות בחירת קובץ (filedialog).
    בווינדוס ובמק מערכת ההפעלה מציירת אותם, ובלינוקס Tk מצייר אותם, ולכן הטיפול שונה."""
    if not isinstance(text, str) or not has_hebrew(text):
        return text
    if _SYSTEM == "Windows":
        return "\n".join(_embed_line(x) if has_hebrew(x) else x for x in text.split("\n"))
    if _SYSTEM == "Darwin":
        return text
    if MODE == "visual":
        # Tk שובר בעצמו שורות ארוכות בהודעה (ברוחב 3 אינץ'), ואז סדר השורות מתהפך.
        # לכן שוברים כאן מראש לשורות קצרות מהרוחב הזה, ורק אז מסדרים.
        text = "\n".join(_wrap_for_tk_dialog(text))
    return prepare(text)


def _wrap_for_tk_dialog(text):
    try:
        import tkinter.font as tkfont
        root = tkinter._default_root
        font = tkfont.nametofont("TkCaptionFont")      # הגופן של ההודעה ב-tk_messageBox בלינוקס
        width = int(root.winfo_fpixels("3i")) - 12      # רוחב השבירה של tk_messageBox בלינוקס
    except Exception:
        return text.split("\n")
    out = []
    for para in text.split("\n"):
        out.extend(wrap_lines(para, font, width) if para else [""])
    return out


def clean(text):
    """מסיר את תווי הכיוון הבלתי נראים (RLE, PDF, RLM, LRM וכו')."""
    return _CONTROLS.sub("", text) if isinstance(text, str) else text


def wrap_lines(text, font, width_px):
    """שובר טקסט (בסדר הכתיבה) לשורות לפי רוחב בפיקסלים, במילים שלמות.
    במצב visual: לשבור כך ולהציג עם wrap="none", כי שבירה של Tk עצמו מהפכת את סדר השורות."""
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            test = (cur + " " + word) if cur else word
            if cur and font.measure(test) > width_px:
                lines.append(cur)
                cur = word
            else:
                cur = test
        lines.append(cur)
    return lines


# ---------------------------------------------------------------------------
# חלון טקסט
# ---------------------------------------------------------------------------

def text_insert(widget, index, text, *tags):
    """כמו widget.insert, עם prepare, ושומר את השורות המקוריות כדי שההעתקה תחזיר אותן."""
    orig = getattr(widget, "_htk_orig", None)
    if orig is None:
        orig = widget._htk_orig = {}
    lines = text.split("\n")
    shown = [_prepare_line(x) for x in lines]
    for s, o in zip(shown, lines):
        if s != o:
            orig[s] = o
    return widget.insert(index, "\n".join(shown), *tags)


def _line_of(widget, index):
    return int(widget.index(index).split(".")[0])


def _refresh_lines(widget, first, last):
    """כותב מחדש שורות (אותו טקסט ואותם תגים), כדי לאחד חלקים שנחתכו בלחיצה.
    בווינדוס Tk 8.6 מצייר כל חלק לבד, ולכן שורה חתוכה 'קופצת'."""
    state = widget.cget("state")
    if state == "disabled":
        widget.configure(state="normal")
    try:
        last = min(last, _line_of(widget, "end-1c"))
        for n in range(max(first, 1), last + 1):
            start, end = f"{n}.0", f"{n}.end"
            content = widget.get(start, end)
            if not content:
                continue
            ranges = []
            for tag in widget.tag_names():
                if tag == "sel":
                    continue
                r = widget.tag_ranges(tag)
                for a, b in zip(r[0::2], r[1::2]):
                    a, b = str(a), str(b)
                    if widget.compare(b, "<=", start) or widget.compare(a, ">=", end):
                        continue
                    ca = 0 if widget.compare(a, "<", start) else int(a.split(".")[1])
                    cb = len(content) if widget.compare(b, ">", end) else int(b.split(".")[1])
                    ranges.append((tag, ca, cb))
            widget.delete(start, end)
            widget.insert(start, content)
            for tag, ca, cb in ranges:
                widget.tag_add(tag, f"{n}.{ca}", f"{n}.{cb}")
    finally:
        if state == "disabled":
            widget.configure(state="disabled")


def _selected_lines(widget):
    try:
        return _line_of(widget, "sel.first"), _line_of(widget, "sel.last")
    except tkinter.TclError:
        return None


def fix_text_widget(widget, whole_lines=None):
    """מתאים חלון טקסט לעברית לפי המצב:
      - whole_lines: בחירה בעכבר של שורות שלמות בלבד, והסמן תמיד בתחילת שורה.
        ברירת מחדל: בכל המצבים חוץ מ-native. נגד ה'קפיצה' בווינדוס ונגד העתקה הפוכה בלינוקס 8.6.
      - בווינדוס: אחרי כל לחיצה השורות שנגעו בהן נכתבות מחדש (שלא יישארו חתוכות).
      - העתקה (Ctrl+C): מחזירה את הטקסט המקורי בסדר הכתיבה, בלי תווים בלתי נראים.
    """
    if whole_lines is None:
        whole_lines = MODE != "native"
    if whole_lines:
        refresh = MODE in ("embed", "win91")
        state = {"anchor": 1, "touched": set()}

        def line_at(e):
            return _line_of(widget, f"@{e.x},{e.y}")

        def touch_and_refresh():
            if not refresh:
                return
            touched = state["touched"]
            sel = _selected_lines(widget)
            if sel:
                touched.update(range(sel[0], sel[1] + 1))
            touched.add(_line_of(widget, "insert"))
            widget.tag_remove("sel", "1.0", "end")
            for n in sorted(touched):
                _refresh_lines(widget, n, n)
            touched.clear()

        def press(e):
            state["anchor"] = line_at(e)
            touch_and_refresh()
            widget.tag_remove("sel", "1.0", "end")
            widget.mark_set("insert", f"{state['anchor']}.0")
            widget.focus_set()
            return "break"

        def motion(e):
            a, b = sorted((state["anchor"], line_at(e)))
            widget.tag_remove("sel", "1.0", "end")
            widget.tag_add("sel", f"{a}.0", f"{b}.end")
            return "break"

        def select_line(e):
            n = line_at(e)
            widget.tag_remove("sel", "1.0", "end")
            widget.tag_add("sel", f"{n}.0", f"{n}.end")
            return "break"

        for seq, fn in (("<Button-1>", press), ("<B1-Motion>", motion),
                        ("<Double-1>", select_line), ("<Triple-1>", select_line)):
            widget.bind(seq, fn)

    def copy(e=None):
        try:
            sel = widget.get("sel.first", "sel.last")
        except tkinter.TclError:
            return "break"
        orig = getattr(widget, "_htk_orig", {})
        out = "\n".join(clean(orig.get(x, x)) for x in sel.split("\n"))
        widget.clipboard_clear()
        widget.clipboard_append(out)
        return "break"

    widget.bind("<<Copy>>", copy)
    return widget


# ---------------------------------------------------------------------------
# שדה הקלדה
# ---------------------------------------------------------------------------

def fix_entry(entry):
    """בווינדוס (מצב embed): RLE בלתי נראה בתחילת השדה, כך שהקלדה מעורבת (עברית, מספרים, אנגלית)
    מוצגת נכון. נשמר גם אחרי מחיקה. לקרוא את הערך עם entry_get. בשאר המצבים לא עושה כלום."""
    if MODE != "embed":
        return entry

    def ensure(e=None):
        if not entry.get().startswith(RLE):
            entry.insert(0, RLE)
            if e is not None and entry.index("insert") == 0:
                entry.icursor(1)

    ensure()
    entry.bind("<KeyRelease>", ensure, add="+")
    entry.bind("<FocusIn>", ensure, add="+")
    return entry


def entry_get(entry):
    """הערך של שדה הקלדה, בלי תווי כיוון."""
    return clean(entry.get())


# ---------------------------------------------------------------------------
# תיקון אוטומטי: מירכוז ויישור ב-Tk 9.1 ומעלה
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# הודעות (messagebox) - מקבלות את הטקסט המקורי, בלי prepare.
# בווינדוס, כשיש עברית: חלון ההודעות של ווינדוס עם MB_RTLREADING | MB_RIGHT
# (טקסט מיושר לימין, שבירת שורות נכונה). Tk עצמו לא מעביר את הדגלים האלה, ולכן
# tkinter.messagebox מציג עברית מיושרת לשמאל. בשאר המערכות: tkinter.messagebox עם prepare_dialog.
# ---------------------------------------------------------------------------

_MB_TYPES = {"ok": 0x0, "okcancel": 0x1, "abortretryignore": 0x2, "yesnocancel": 0x3,
             "yesno": 0x4, "retrycancel": 0x5}
_MB_BUTTONS = {"ok": ["ok"], "okcancel": ["ok", "cancel"], "abortretryignore": ["abort", "retry", "ignore"],
               "yesnocancel": ["yes", "no", "cancel"], "yesno": ["yes", "no"], "retrycancel": ["retry", "cancel"]}
_MB_ICONS = {"error": 0x10, "question": 0x20, "warning": 0x30, "info": 0x40}
_MB_RESULT = {1: "ok", 2: "cancel", 3: "abort", 4: "retry", 5: "ignore", 6: "yes", 7: "no"}
_MB_RIGHT, _MB_RTLREADING, _MB_TASKMODAL = 0x00080000, 0x00100000, 0x00002000


def _owner_hwnd(parent):
    try:
        w = parent or tkinter._default_root
        return int(w.winfo_toplevel().wm_frame(), 16), w
    except Exception:
        return 0, None


def _win_message(title, message, icon, type_, default, parent):
    import ctypes
    import threading
    flags = _MB_TYPES[type_] | _MB_ICONS.get(icon, 0x40) | _MB_RIGHT | _MB_RTLREADING
    buttons = _MB_BUTTONS[type_]
    if default in buttons:
        flags |= 0x100 * buttons.index(default)
    hwnd, widget = _owner_hwnd(parent)
    if not hwnd:
        flags |= _MB_TASKMODAL
    result = []

    def run():
        result.append(ctypes.windll.user32.MessageBoxW(hwnd, message, title, flags))

    # החלון נפתח בתהליכון נפרד, ובינתיים Tk ממשיך לצייר את החלון הראשי (כמו ב-tk_messageBox).
    t = threading.Thread(target=run, daemon=True)
    t.start()
    while t.is_alive():
        try:
            if widget is not None:
                widget.update()
        except Exception:
            pass
        t.join(0.02)
    return _MB_RESULT.get(result[0] if result else 2, "cancel")


def _message(title, message, icon, type_, default=None, parent=None, **options):
    title = "" if title is None else str(title)
    message = "" if message is None else str(message)
    if _SYSTEM == "Windows" and (has_hebrew(title) or has_hebrew(message)):
        try:
            return _win_message(title, message, icon, type_, default, parent)
        except Exception:
            pass
    from tkinter import messagebox as _mb
    opts = dict(icon=icon, type=type_, **options)
    if default:
        opts["default"] = default
    if parent is not None:
        opts["parent"] = parent
    return str(_mb.Message(title=prepare_title(title), message=prepare_dialog(message), **opts).show())


def showinfo(title=None, message=None, **options):
    return _message(title, message, options.pop("icon", "info"), "ok", **options)


def showwarning(title=None, message=None, **options):
    return _message(title, message, options.pop("icon", "warning"), "ok", **options)


def showerror(title=None, message=None, **options):
    return _message(title, message, options.pop("icon", "error"), "ok", **options)


def askquestion(title=None, message=None, **options):
    return _message(title, message, options.pop("icon", "question"), "yesno", **options)


def askyesno(title=None, message=None, **options):
    return askquestion(title, message, **options) == "yes"


def askokcancel(title=None, message=None, **options):
    return _message(title, message, options.pop("icon", "question"), "okcancel", **options) == "ok"


def askretrycancel(title=None, message=None, **options):
    return _message(title, message, options.pop("icon", "warning"), "retrycancel", **options) == "retry"


def askyesnocancel(title=None, message=None, **options):
    r = _message(title, message, options.pop("icon", "question"), "yesnocancel", **options)
    return None if r == "cancel" else r == "yes"


_installed = False


def install():
    """נקרא אוטומטית בייבוא. ב-Tk 9.1 ומעלה: התג האוטומטי tk_rtl_right בעדיפות הנמוכה ביותר."""
    global _installed
    if _installed or _TK < 9.1:
        return
    original_init = tkinter.Text.__init__

    def __init__(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        try:
            self.tag_configure("tk_rtl_right", justify="right")
            self.tag_lower("tk_rtl_right")
        except tkinter.TclError:
            pass

    tkinter.Text.__init__ = __init__
    _installed = True


install()


def info():
    return {
        "tk_hebrew_fix": __version__,
        "mode": MODE,
        "tk_version": str(tkinter.TkVersion),
        "platform": _SYSTEM,
        "native_bidi": NATIVE_BIDI,
        "tk_shows_hebrew": TK_SHOWS_HEBREW,
        "text_is_logical": TEXT_IS_LOGICAL,
        "tk_library_env": os.environ.get("TK_LIBRARY"),
        "frozen": bool(getattr(sys, "frozen", False)),
    }


if __name__ == "__main__":
    print(info())
