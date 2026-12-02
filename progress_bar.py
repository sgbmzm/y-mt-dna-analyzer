# פס ההתקדמות של התוכנה: מקום אחד בראש החלון שמראה מה קורה עכשיו.
# שורה 1: שם הקובץ. שורה 2: השלבים (אפור = עוד לא, כחול = עכשיו, ירוק = הסתיים, אדום = בעיה).
# שורה 3: מה קורה עכשיו, במילים פשוטות, ופס שמתמלא (או נע הלוך ושוב כשאי אפשר לדעת כמה נשאר).
# החלקים של התוכנה (yda_gui, mtda_gui) קוראים ל-say() וכו'. כשאין פס (כל חלק לבד) - הקריאות לא עושות כלום
import tkinter as tk
from tkinter import ttk

panel = None  # הפס של החלון הראשי, אם יש

COLORS = {"wait": "gray55", "now": "#0050c0", "done": "dark green", "fail": "red"}


class Panel(tk.Frame):
    def __init__(self, master, he):
        super().__init__(master)
        self.he = he
        side = "right" if he else "left"
        self.file_label = tk.Label(self, text="", font=("Arial", 10, "bold"), fg="gray20", anchor="e" if he else "w")
        self.file_label.pack(fill="x")
        self.steps_frame = tk.Frame(self)
        self.steps_frame.pack(fill="x")
        row = tk.Frame(self)
        row.pack(fill="x")
        self.bar = ttk.Progressbar(row, length=220, mode="determinate")
        self.msg = tk.Label(row, text="", font=("Arial", 10), anchor="e" if he else "w", justify="right" if he else "left")
        self.bar.pack(side="left" if he else "right", padx=6)
        self.msg.pack(side=side, fill="x", expand=True)
        self.steps = []
        self.step_labels = []
        self.current = -1
        self._moving = False
        self.bar_hidden = False
        self.hide_bar()

    # ---- השלבים
    def start(self, file_text, steps):
        """קובץ חדש: שם הקובץ ורשימת השלבים"""
        self.file_label.config(text=file_text)
        for w in self.steps_frame.winfo_children():
            w.destroy()
        self.steps, self.step_labels, self.current = list(steps), [], -1
        side = "right" if self.he else "left"
        for i, name in enumerate(self.steps):
            if i:
                tk.Label(self.steps_frame, text="←" if self.he else "→", fg="gray55", font=("Arial", 10)).pack(side=side)
            lab = tk.Label(self.steps_frame, text=f"{i + 1}. {name}", fg=COLORS["wait"], font=("Arial", 10))
            lab.pack(side=side, padx=3)
            self.step_labels.append(lab)
        self.update_idletasks()

    def step(self, i, text=""):
        """עוברים לשלב i (השלבים שלפניו - הסתיימו)"""
        for j, lab in enumerate(self.step_labels):
            if j < i:
                if lab.cget("fg") != COLORS["fail"]:
                    lab.config(fg=COLORS["done"], font=("Arial", 10))
            elif j == i:
                lab.config(fg=COLORS["now"], font=("Arial", 10, "bold"))
        self.current = i
        if text:
            self.say(text)

    def fail_step(self, i=None):
        i = self.current if i is None else i
        if 0 <= i < len(self.step_labels):
            self.step_labels[i].config(fg=COLORS["fail"], font=("Arial", 10, "bold"))

    def finish(self, text, color="dark green"):
        """כל השלבים הסתיימו: הכל ירוק, ושורת סיכום"""
        for lab in self.step_labels:
            if lab.cget("fg") != COLORS["fail"]:
                lab.config(fg=COLORS["done"], font=("Arial", 10))
        self.current = len(self.step_labels)
        self.hide_bar()
        self.msg.config(text=text, fg=color, font=("Arial", 10, "bold"))
        self.update_idletasks()

    # ---- מה קורה עכשיו
    def say(self, text, value=None, maximum=None, color="#0050c0"):
        """value / maximum: כמה כבר נעשה מתוך כמה (הפס מתמלא). בלי - הפס נע הלוך ושוב"""
        self.msg.config(text=text, fg=color, font=("Arial", 10))
        self.show_bar()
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
        """הודעה בלי עבודה שרצה (למשל: מוכן, או אילו קבצים נתמכים)"""
        self.hide_bar()
        self.msg.config(text=text, fg=color, font=("Arial", 10))

    def show_bar(self):
        if self.bar_hidden:
            self.bar.pack(side="left" if self.he else "right", padx=6, before=self.msg)
            self.bar_hidden = False

    def hide_bar(self):
        if self._moving:
            self.bar.stop()
            self._moving = False
        if not self.bar_hidden:
            self.bar.pack_forget()
            self.bar_hidden = True


# ---- קריאות מהחלקים של התוכנה (לא עושות כלום כשאין פס)
def active():
    return panel is not None


def say(text, value=None, maximum=None, color="#0050c0"):
    if panel is not None:
        try:
            panel.say(text, value, maximum, color)
        except tk.TclError:
            pass


def note(text, color="gray25"):
    """לפני שנפתח קובץ ההודעה של החלון הראשי (מוכן, אילו קבצים נתמכים) נשארת - לא מחליפים אותה"""
    if panel is not None and panel.steps:
        try:
            panel.note(text, color)
        except tk.TclError:
            pass


def fail(text):
    if panel is not None:
        try:
            panel.fail_step()
            panel.say(text, color="red")
            panel.hide_bar()
        except tk.TclError:
            pass
