# אילו גופנים בווינדוס מציגים נכון שורה מעורבת עם תווי הכיוון של tk_hebrew_fix. python tests/font_test.py out.png
import json
import sys
import tkinter as tk
import tkinter.font as tkfont
import tk_hebrew_fix as htk

S = "סביר מאוד K1a9 (כ-97%)"
FONTS = ["david 12 bold", "David 12", "Arial 12 bold", "Tahoma 12", "{Segoe UI} 12", "Narkisim 12", "Miriam 12",
         "FrankRuehl 12", "{Times New Roman} 12", "{Courier New} 12", "TkDefaultFont"]
root = tk.Tk()
root.geometry("640x560+0+0")
info = {}
for f in FONTS:
    row = tk.Frame(root)
    row.pack(fill="x")
    tk.Label(row, text=f, width=18, anchor="w").pack(side="left")
    tk.Label(row, text=htk.prepare(S), font=f, fg="#1f4fa0").pack(side="right")
    fo = tkfont.Font(font=f)
    info[f] = {"actual": fo.actual("family"),
               "w_marks": {hex(ord(c)): fo.measure(c) for c in (htk.RLE, htk.PDF, htk.RLM, htk.LRM)}}


def shot():
    from PIL import ImageGrab
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + root.winfo_width(), y + root.winfo_height())).save(sys.argv[1])
    open(sys.argv[1][:-4] + ".txt", "w", encoding="utf-8").write(json.dumps(info, ensure_ascii=False, indent=1))
    root.destroy()


root.after(1000, shot)
root.mainloop()
