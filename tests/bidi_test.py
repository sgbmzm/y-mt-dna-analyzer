# בדיקת תצוגת עברית מעורבת באנגלית ב-tkinter (צילום מסך). python tests/bidi_test.py out.png
import sys
import tkinter as tk
from PIL import ImageGrab

RLM, RLE, PDF = "‏", "‫", "‬"
lines = ["ההפלוגרופ שלך:  K1a1b1a", "ההפלוגרופ שלך: K1a1b1a", RLM + "ההפלוגרופ שלך:  K1a1b1a",
         "ההפלוגרופ שלך:  K1a1b1a" + RLM, RLE + "ההפלוגרופ שלך:  K1a1b1a" + PDF,
         "ענף K1a1b1a (הענף הוודאי שלך)", "לא נמצאו בעיות.", "לא נמצאו בעיות." + RLM,
         "קובץ: test.bam | דגימה: X", RLM + "קובץ: test.bam | דגימה: X", RLE + "קובץ: test.bam | דגימה: X" + PDF,
         "  ! לא נמצא אצל ספרדים (0 מתוך 655): אפשרי.", RLM + "  ! לא נמצא אצל ספרדים (0 מתוך 655): אפשרי." + RLM]
root = tk.Tk()
root.geometry("900x700+0+0")
t = tk.Text(root, font=("Arial", 13), height=16)
t.pack(fill="x")
t.tag_configure("r", justify="right")
t.tag_configure("big", font=("Arial", 18, "bold"))
for i, ln in enumerate(lines, 1):
    t.insert("end", f"{ln}\n", ("r", "big") if i <= 5 else ("r",))
for ln in (lines[0], lines[2], lines[8], lines[9]):
    tk.Label(root, text=ln, font=("Arial", 13), anchor="e").pack(fill="x")


def shot():
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(sys.argv[1])
    root.destroy()


root.after(1500, shot)
root.mainloop()
