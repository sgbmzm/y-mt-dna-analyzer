# פס ההתקדמות של התוכנה: מקום אחד בראש החלון שמראה מה קורה, ומה התוצאה הנוכחית של כל קו.
# שורה 1: הקובץ (או: שני הקווים ממקורות שונים).
# שורה 2: השלבים (אפור = אין / עוד לא, כחול = עכשיו, ירוק = יש תוצאה, אדום = בעיה), ולידם פס שמתמלא
#          (או נע הלוך ושוב כשאי אפשר לדעת כמה נשאר).
# שורה 3: בזמן עבודה - מה קורה עכשיו. אחר כך - התוצאה הנוכחית של כל קו.
# התוצאות נשמרות לפי קו (set_result / clear_result) ותמיד משקפות את מה שמוצג עכשיו בלשוניות:
# ניקוי קובץ, ניקוי רפרנס, בדיקת ווריאנט, קובץ נפרד לקו אחד - מעדכנים את השורה מיד,
# וכשהקו האימהי והקו האבהי באים ממקורות שונים מופיעה אזהרה לבדוק שזה אותו אדם.
# כשאין פס (כל חלק של התוכנה לבד) - הקריאות לא עושות כלום
import contextlib
import tkinter as tk
from tkinter import ttk

panel = None  # הפס של החלון הראשי, אם יש

COLORS = {"wait": "gray55", "now": "#0050c0", "done": "dark green", "fail": "red"}
PARTS = ("mt", "y")


class Panel(tk.Frame):
    def __init__(self, master, he):
        super().__init__(master)
        self.he = he
        self.L = (lambda en, h: h) if he else (lambda en, h: en)
        side = "right" if he else "left"
        self.file_label = tk.Label(self, text="", font=("Arial", 10, "bold"), fg="gray20", anchor="e" if he else "w")
        self.file_label.pack(fill="x")
        row = tk.Frame(self)
        row.pack(fill="x")
        self.bar = ttk.Progressbar(row, length=220, mode="determinate")
        self.steps_frame = tk.Frame(row)
        self.steps_frame.pack(side=side)
        self.bar_side = "left" if he else "right"
        self.msg = tk.Label(self, text="", font=("Arial", 10), anchor="e" if he else "w", justify="right" if he else "left")
        self.msg.pack(fill="x")
        # אזהרה (רק כשיש): בשורה משלה, בכתום, כדי שלא תתערבב עם שם הקובץ או התוצאות
        self.warn = tk.Label(self, text="", font=("Arial", 10, "bold"), fg="#c05800", anchor="e" if he else "w")
        self.steps = []          # [(קו, שם השלב)]
        self.step_labels = []
        self.flow = False        # באמצע פתיחת קובץ (התוצאות מוצגות רק בסוף)
        self.file_text = ""
        self.results = {}        # קו -> (תוצאה או None, מקור, הערה)
        self.failed = set()
        self._moving = False
        self.bar_hidden = True

    # ---- פתיחת קובץ: שלבים
    def start(self, file_text, steps):
        """steps: [(קו, שם השלב)], למשל [("mt", "הקו האימהי"), ("y", "הקו האבהי")]"""
        self.flow = True
        self.file_text = file_text
        self.failed = set()
        self.file_label.config(text=file_text, fg="gray20")
        for w in self.steps_frame.winfo_children():
            w.destroy()
        self.steps, self.step_labels = list(steps), []
        side = "right" if self.he else "left"
        for i, (_part, name) in enumerate(self.steps):
            if i:
                tk.Label(self.steps_frame, text="←" if self.he else "→", fg="gray55", font=("Arial", 10)).pack(side=side)
            lab = tk.Label(self.steps_frame, text=f"{i + 1}. {name}", fg=COLORS["wait"], font=("Arial", 10))
            lab.pack(side=side, padx=3)
            self.step_labels.append(lab)
        self.update_idletasks()

    def step(self, i, text=""):
        """עוברים לשלב i"""
        for j, lab in enumerate(self.step_labels):
            if j < i:
                part = self.steps[j][0]
                lab.config(fg=COLORS["fail"] if part in self.failed else COLORS["done"], font=("Arial", 10))
            elif j == i:
                lab.config(fg=COLORS["now"], font=("Arial", 10, "bold"))
        if text:
            self.say(text)

    def finish(self):
        """סוף פתיחת הקובץ: הצגת התוצאות"""
        self.flow = False
        self.render()

    # ---- מה קורה עכשיו
    def say(self, text, value=None, maximum=None, color="#0050c0"):
        """value / maximum: כמה כבר נעשה מתוך כמה (הפס מתמלא). בלי - הפס נע הלוך ושוב"""
        self.msg.config(text=text, fg=color, font=("Arial", 10))
        if self.bar_hidden:
            self.bar.pack(side=self.bar_side, padx=8)
            self.bar_hidden = False
        if value is not None and maximum:
            if self._moving:
                self.bar.stop()
                self._moving = False
            self.bar.config(mode="determinate", maximum=maximum, value=min(value, maximum))
        elif not self._moving:
            self.bar.config(mode="indeterminate")
            self.bar.start(15)
            self._moving = True
        self.update_idletasks()

    def note(self, text, color="gray25"):
        """הודעה בלי עבודה שרצה"""
        self.hide_bar()
        self.msg.config(text=text, fg=color, font=("Arial", 10))

    def hide_bar(self):
        if self._moving:
            self.bar.stop()
            self._moving = False
        if not self.bar_hidden:
            self.bar.pack_forget()
            self.bar_hidden = True

    # ---- התוצאה הנוכחית של כל קו
    def render(self):
        """השורות למעלה לפי התוצאות שמוצגות עכשיו בלשוניות (לא באמצע פתיחת קובץ)"""
        if self.flow:
            return
        self.hide_bar()
        if not self.results:
            self.msg.config(text="")  # לא להשאיר הודעה של עבודה שכבר נגמרה (למשל "טוען את העץ")
            return
        L = self.L
        names = {"mt": L("Maternal line", "הקו האימהי"), "y": L("Paternal line", "הקו האבהי")}
        shown, sources = [], {}
        for part in PARTS:
            if part not in self.results:
                continue
            res, source, why = self.results[part]
            if res:
                shown.append((part, f"{names[part]}: {res}"))
                if source:
                    sources[part] = source
            else:
                shown.append((part, f"{names[part]}: " + (why or L("no result", "אין תוצאה"))))
        # צבע השלבים לפי התוצאות: ירוק = יש, אפור = אין, אדום = נכשל
        for (part, _name), lab in zip(self.steps, self.step_labels):
            res = self.results.get(part, (None, "", ""))[0]
            lab.config(fg=COLORS["done"] if res else COLORS["fail"] if part in self.failed else COLORS["wait"],
                       font=("Arial", 10))
        mixed = len(sources) == 2 and sources["mt"] != sources["y"]
        if mixed:
            self.warn.config(text=L("The two lines come from different sources - check that it is the same person",
                                    "שני הקווים באים ממקורות שונים - בדוק שזה אותו אדם"))
            self.warn.pack(fill="x")
            texts = [t + (f"  ({L('from', 'מתוך')} {sources[p]})" if p in sources else "") for p, t in shown]
        else:
            self.warn.pack_forget()
            texts = [t for _p, t in shown]
            if sources:
                self.file_label.config(text=L("Source: ", "מקור: ") + next(iter(sources.values())), fg="gray20")
            elif self.file_text:
                self.file_label.config(text=self.file_text, fg="gray20")
        self.msg.config(text="   |   ".join(texts), fg="dark green", font=("Arial", 10, "bold"))


# ---- קריאות מהחלקים של התוכנה (לא עושות כלום כשאין פס)
def _safe(fn):
    if panel is not None:
        try:
            fn()
        except tk.TclError:
            pass


def active():
    return panel is not None


def say(text, value=None, maximum=None, color="#0050c0"):
    _safe(lambda: panel.say(text, value, maximum, color))


def work(text, value=None, maximum=None):
    """הדרך היחידה להודיע על עבודה שרצה, מכל חלק של התוכנה: ההודעה בפס שבראש החלון, והחלון ממשיך להתעדכן"""
    def go():
        panel.say(text, value, maximum)
        panel.winfo_toplevel().update()
    _safe(go)


@contextlib.contextmanager
def busy():
    """בזמן חישוב ארוך ברקע שלא התחיל מפתיחת קובץ: אי אפשר להתחיל פעולה אחרת (כמו באמצע פתיחת קובץ)"""
    before = panel.flow if panel is not None else False
    if panel is not None:
        panel.flow = True
    try:
        yield
    finally:
        if panel is not None:
            panel.flow = before


def note(text, color="gray25"):
    """לפני שיש תוצאה כלשהי ההודעה של החלון הראשי (מוכן, אילו קבצים נתמכים) נשארת - לא מחליפים אותה"""
    if panel is not None and (panel.steps or panel.results):
        _safe(lambda: panel.note(text, color))


def fail(text, part=None):
    def go():
        if part:
            panel.failed.add(part)
        panel.say(text, color="red")
        panel.hide_bar()
    _safe(go)


def set_result(part, result, source=""):
    """התוצאה שמוצגת עכשיו בלשונית של הקו (part: "mt" / "y"), ומאיפה היא (שם קובץ, או בדיקת ווריאנט)"""
    def go():
        panel.results[part] = (result, source, "")
        panel.failed.discard(part)
        panel.render()
    _safe(go)


def clear_result(part, why=""):
    """אין יותר תוצאה בלשונית של הקו (נוקה / נכשל). why: הסבר קצר"""
    def go():
        panel.results[part] = (None, "", why)
        panel.render()
    _safe(go)


def idle():
    """סוף עבודה שלא הייתה חלק מפתיחת קובץ (למשל בדיקת ווריאנט): בלי פס זז, ועם התוצאות"""
    def go():
        if not panel.flow:
            panel.hide_bar()
            panel.render()
    _safe(go)
