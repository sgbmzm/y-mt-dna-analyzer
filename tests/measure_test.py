# מדידה: האם הרוחב שהתוכנה מחשבת לשורה עברית שווה לרוחב שבו Tk מצייר אותה בפועל (בחלון טקסט).
# python tests/measure_test.py out.txt
import sys
import tkinter as tk
import tkinter.font as tkfont
import tk_hebrew_fix as htk

LINES = ["למה לא ודאי: הבדיקה חלקית. K1a9 נשען על T195C! (הופיעה 151 פעמים בעץ), A16524G (הופיעה 12 פעמים בעץ). לעתים רחוקות,",
         "כל מי שבענף חולק איתך אם משותפת רק בגיל של הענף - בענף עתיק, לפני אלפי שנים. להיות בענף שיש בו יהודים לא אומר שאתה יהודי,",
         "Hello world, plain English line for comparison 1234567890"]
root = tk.Tk()
out = [f"tk_hebrew_fix {htk.__version__} mode={htk.MODE}"]
for fdesc in (("Arial", 11), ("Arial", 11, "bold"), ("Arial", 12)):
    t = tk.Text(root, font=fdesc, wrap="none", width=300)
    t.pack()
    f = tkfont.Font(font=fdesc)
    for i, ln in enumerate(LINES, 1):
        htk.text_insert(t, "end", ln + "\n")
    root.update()
    for i, ln in enumerate(LINES, 1):
        laid = t.count(f"{i}.0", f"{i}.end", "xpixels")
        out.append(f"{fdesc} line{i}: raw={f.measure(ln)} prepared={f.measure(htk.prepare(ln))} tk_layout={laid}")
    t.destroy()
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out))
root.destroy()
