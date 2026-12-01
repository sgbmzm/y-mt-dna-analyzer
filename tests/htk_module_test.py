"""(עותק של tests/module_test.py מהמאגר tk_hebrew_fix) בדיקה של המודול tk_hebrew_fix עצמו (רצה ב-.github/workflows/test.yml), בחלון קטן. מצלם ובודק:
  1. תוויות עם prepare
  2. חלון טקסט עם text_insert + fix_text_widget: לחיצה באמצע שורה, גרירה על שתי שורות, העתקה.
     ההעתקה חייבת להחזיר את השורות המקוריות, והשורה לא נשארת חתוכה (dump).
  3. שדה הקלדה עם fix_entry: entry_get מחזיר בדיוק את מה שהוקלד.
  4. מירכוז בחלון טקסט (ב-Tk 9.1: התג האוטומטי בעדיפות הנמוכה ביותר).
שימוש:  python module_test.py <out.png>   (נכתב גם out.json; קוד יציאה 1 אם בדיקה נכשלה)
"""
import json
import os
import platform
import subprocess
import sys
import tkinter as tk

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tk_hebrew_fix as htk  # noqa: E402

LINES = ["זריחה: 04:54:11", "מיקום ה-SNP (ברצף) 12:30", "שלום world 2026"]
TYPED = "שלום 12:30 world (בדיקה)"
CENTER = ["ראש השנה: שבת", "1 ראש השנה: שבת", "Rosh Hashana"]


def main():
    out = sys.argv[1]
    res = {"info": htk.info(), "checks": {}}
    root = tk.Tk()
    root.geometry("+0+0")
    font = ("Arial", 13) if platform.system() == "Windows" else ("DejaVu Sans", 13)
    tk.Label(root, text=f"tk_hebrew_fix {htk.__version__} | mode={htk.MODE} | Tk {root.tk.call('info', 'patchlevel')}",
             font=("Courier", 10, "bold"), fg="blue").pack()
    for s in LINES:
        tk.Label(root, text=htk.prepare(s), font=font, anchor="e", width=30).pack()
    t = tk.Text(root, width=30, height=3, font=font, wrap="none", bd=1, relief="solid")
    t.tag_configure("r", justify="right")
    htk.text_insert(t, "1.0", "\n".join(LINES), "r")
    htk.fix_text_widget(t)
    t.pack(padx=6, pady=3)
    ent = tk.Entry(root, width=30, font=font, justify="right")
    htk.fix_entry(ent)
    ent.pack(padx=6, pady=3)
    c = tk.Text(root, width=30, height=3, font=font, wrap="none", bd=1, relief="solid")
    c.tag_configure("c", justify="center")
    htk.text_insert(c, "1.0", "\n".join(CENTER), "c")
    c.pack(padx=6, pady=3)

    def not_split(n):
        """השורה לא חתוכה: כל נקודת חיתוך בטקסט היא רק סימן (mark) כמו current, ולא חיתוך של ממש."""
        cuts = [i for k, v, i in t.dump(f"{n}.0", f"{n}.end", text=True)][1:]
        marks = {i for k, v, i in t.dump(f"{n}.0", f"{n}.end", mark=True)}
        return all(c in marks for c in cuts)

    def geom(n):
        x, y, wd, h, _ = t.dlineinfo(f"{n}.0")
        return x, y + h // 2, wd

    def run():
        try:
            body()
        except Exception:
            import traceback
            res["error"] = traceback.format_exc()
            res["ok"] = False
            print(res["error"])
            with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as fh:
                json.dump(res, fh, ensure_ascii=False, indent=1)
            root.destroy()

    def body():
        ck = res["checks"]
        x, y, wd = geom(2)
        t.event_generate("<ButtonPress-1>", x=x + wd // 2, y=y, time=1000)       # לחיצה באמצע שורה 2
        t.event_generate("<ButtonRelease-1>", x=x + wd // 2, y=y, time=1010)
        root.update()
        x1, y1, wd1 = geom(1)
        t.event_generate("<ButtonPress-1>", x=x1 + wd1 - 4, y=y1, time=3000)     # גרירה משורה 1 לשורה 2
        t.event_generate("<B1-Motion>", x=x + 5, y=y, state=0x100)
        t.event_generate("<ButtonRelease-1>", x=x + 5, y=y, time=3300, state=0x100)
        root.update()
        t.event_generate("<<Copy>>")
        root.update()
        try:
            copied = root.clipboard_get()
        except tk.TclError:
            copied = None
        res["copied"] = copied
        if htk.MODE == "native":
            ck["copy_is_logical"] = copied is not None and copied in "\n".join(LINES) and copied == htk.clean(copied)
        else:
            ck["copy_returns_original"] = copied == "\n".join(LINES[:2])
        res["line2_pieces"] = [v for k, v, i in t.dump("2.0", "2.end", text=True)]
        if htk.MODE in ("embed", "win91"):
            ck["line_not_split"] = not_split(2)
        x3, y3, wd3 = geom(3)                                                    # לחיצה בשורה 3
        t.event_generate("<ButtonPress-1>", x=x3 + wd3 - 4, y=y3, time=6000)
        t.event_generate("<ButtonRelease-1>", x=x3 + wd3 - 4, y=y3, time=6010)
        root.update()
        if htk.MODE in ("embed", "win91"):
            ck["line_not_split_after_clear"] = not_split(2)
        ent.focus_set()
        ent.icursor("end")
        for ch in TYPED:
            ent.insert("insert", ch)
            root.update()
        res["entry"] = htk.entry_get(ent)
        ck["entry_get"] = res["entry"] == TYPED
        names = list(c.tag_names())
        res["center_tags"] = names
        if htk._TK >= 9.1:
            ck["auto_tag_lowest"] = names[0] == "tk_rtl_right"
        root.update()
        rx, ry, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
        if platform.system() == "Windows":
            from PIL import ImageGrab
            ImageGrab.grab(bbox=(rx, ry, rx + w, ry + h)).save(out)
        else:
            subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{rx}+{ry}", out], check=True)
        res["ok"] = all(ck.values())
        with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
        print(json.dumps(res, ensure_ascii=True, indent=1))
        root.destroy()

    root.after(1200, run)
    root.after(60000, root.destroy)   # רשת ביטחון
    root.mainloop()
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
