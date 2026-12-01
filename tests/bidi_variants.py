# ניסוי: איך ווינדוס (Tk 8.6) מציג שורה עברית שמתחילה בסוגריים עם אנגלית. python tests/bidi_variants.py out.png
import os
import sys
import tkinter as tk
from PIL import ImageGrab

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tk_hebrew_fix as htk  # noqa: E402

RLE, PDF, RLM, LRM = htk.RLE, htk.PDF, htk.RLM, htk.LRM
LINES = ["(Y-DNA + mtDNA יחד)", "{names}: הסתיים - ראה", "(A) שלום", "[AB-1] קבוצה (X)"]
V = {
    "v1 module": lambda s: htk._embed_line(s),
    "v2 RLE RLM": lambda s: RLE + RLM + htk._embed_line(s)[1:],
    "v3 RLM RLE": lambda s: RLM + htk._embed_line(s),
    "v4 marks only": lambda s: htk._embed_line(s)[1:-1],
    "v5 RLM+marks": lambda s: RLM + htk._embed_line(s)[1:-1],
    "v6 RLE RLM..RLM PDF": lambda s: RLE + RLM + htk._embed_line(s)[1:-1] + RLM + PDF,
    "v7 visual": lambda s: htk.visual(s),
}
root = tk.Tk()
root.geometry("900x900+0+0")
t = tk.Text(root, font=("Arial", 13), height=40, wrap="none")
t.pack(fill="both")
t.tag_configure("r", justify="right")
for name, f in V.items():
    for ln in LINES:
        t.insert("end", f(ln) + "\n", ("r",))
    t.insert("end", name + "\n")


def shot():
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(sys.argv[1])
    root.destroy()


root.after(1500, shot)
root.mainloop()
