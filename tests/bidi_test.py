# בדיקת תצוגה של שורות מעורבות קשות (סוגריים עם אנגלית ליד עברית) עם tk_hebrew_fix. python tests/bidi_test.py out.png
# כל שורה פעמיים: עם prepare (המודול), ואחריה (באפור) רק RLE...PDF - השיטה הישנה, להשוואה
import os
import sys
import tkinter as tk
from PIL import ImageGrab

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tk_hebrew_fix as htk  # noqa: E402

LINES = ["(Y-DNA + mtDNA יחד)",
         "יהודים לפי הצהרה עצמית (GenBank) 22 מתוך 236 (9.3%) מלא",
         "קבוצות אבותינו: נתונים של JewishDNA (jewishdna.net), עם Avotaynu Online",
         "מעל קבוצות אבותינו: [AB-049(A), AB-209, AB-714]",
         "אב משותף (TMRCA): לפני 7100 שנה",
         "מיקום ה-SNP (ברצף) 12:30",
         "{names}: הסתיים - ראה בשתי הלשוניות (Y-DNA / mtDNA)"]
root = tk.Tk()
root.geometry("900x760+0+0")
tk.Label(root, text=f"tk_hebrew_fix {htk.__version__} mode={htk.MODE}").pack(anchor="w")
t = tk.Text(root, font=("Arial", 13), height=15, wrap="none")
t.pack(fill="x")
t.tag_configure("r", justify="right")
t.tag_configure("old", justify="right", foreground="gray50")
for ln in LINES:
    htk.text_insert(t, "end", ln + "\n", ("r",))
    t.insert("end", (htk.RLE + ln + htk.PDF if htk.MODE == "embed" else ln) + "\n", ("old",))
for ln in LINES:
    tk.Label(root, text=htk.prepare(ln), font=("Arial", 13), anchor="e").pack(fill="x")


def shot():
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(sys.argv[1])
    root.destroy()


root.after(1500, shot)
root.mainloop()
