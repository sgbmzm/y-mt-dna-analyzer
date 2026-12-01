# פתיחת קובץ zip שבחר המשתמש: מה בתוכו, ומה לקרוא.
# zip שיש בו רק קבצי טקסט (למשל ההורדה של 23andMe / Ancestry / MyHeritage, או VCF של FTDNA) - נשאר כמו שהוא,
# וכל חלק של התוכנה פותח אותו בעצמו (כמו קודם).
# zip שיש בו קבצי סנגר (AB1), FASTA או BAM - הקבצים מחולצים לתיקייה זמנית:
#   כל קובצי ה-AB1 יחד = בדיקת סנגר אחת. קובץ מתאים אחד בלבד - נקרא. כמה סוגים שונים - המשתמש בוחר מרשימה.
import os
import tempfile
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import messagebox

import tk_hebrew_fix as htk

AB1 = (".ab1", ".abi")
FASTA = (".fasta", ".fa", ".fas", ".fna", ".seq")
BAM = (".bam",)
TEXT = (".txt", ".csv", ".tsv", ".vcf", ".gz")


def _kind(zf, name):
    ext = Path(name).suffix.lower()
    with zf.open(name) as f:
        head = f.read(4)
    if head == b"ABIF" or ext in AB1:
        return "ab1"
    if ext in BAM:
        return "bam"
    if ext in FASTA or head[:1] == b">":
        return "fasta"
    if ext in TEXT:
        return "text"
    return None


def _members(zf):
    out = []
    for name in zf.namelist():
        base = Path(name).name
        if name.endswith("/") or name.startswith("__MACOSX/") or base.startswith("."):
            continue
        out.append((name, _kind(zf, name)))
    return out


def _choose(master, he, options, zip_name):
    """רשימה לבחירה. options: [(תיאור, ערך)]. מחזיר את הערך שנבחר, או None"""
    win = tk.Toplevel(master)
    win.title("מה לקרוא מתוך הקובץ?" if he else "What to read from the file?")
    win.transient(master)
    tk.Label(win, text=(f"בקובץ {zip_name} יש כמה סוגים של קבצים.\nבחר מה לקרוא:" if he else
                        f"{zip_name} has several kinds of files.\nChoose what to read:"),
             justify="right" if he else "left", font=("Arial", 11)).pack(padx=12, pady=8, anchor="e" if he else "w")
    lb = tk.Listbox(win, width=70, height=min(12, len(options)), font=("Arial", 11), justify="right" if he else "left",
                    exportselection=False)
    for text, _v in options:
        lb.insert("end", htk.prepare(text))
    lb.selection_set(0)
    lb.pack(padx=12, pady=4, fill="both", expand=True)
    result = [None]

    def ok(_e=None):
        sel = lb.curselection()
        if sel:
            result[0] = options[sel[0]][1]
        win.destroy()

    lb.bind("<Double-1>", ok)
    row = tk.Frame(win)
    row.pack(pady=8)
    tk.Button(row, text="קרא" if he else "Read", width=10, command=ok).pack(side="right" if he else "left", padx=4)
    tk.Button(row, text="ביטול" if he else "Cancel", width=10, command=win.destroy).pack(side="right" if he else "left", padx=4)
    win.grab_set()
    master.wait_window(win)
    return result[0]


def resolve(paths, master, he):
    """paths: הקבצים שבחר המשתמש. מחזיר את הקבצים לקריאה (zip שצריך - מוחלף בקבצים שבתוכו), או None לביטול"""
    if len(paths) != 1 or not zipfile.is_zipfile(paths[0]):
        return paths
    zip_path = paths[0]
    zip_name = Path(zip_path).name
    with zipfile.ZipFile(zip_path) as zf:
        members = _members(zf)
        ab1 = [n for n, k in members if k == "ab1"]
        others = [(n, k) for n, k in members if k in ("fasta", "bam")]
        texts = [n for n, k in members if k == "text"]
        if not ab1 and not others:
            if texts:
                return paths  # zip רגיל של קובץ DNA (טקסט) - כמו קודם
            listing = "\n".join(Path(n).name for n, _k in members[:20]) or ("(ריק)" if he else "(empty)")
            messagebox.showerror(
                "zip",
                (f"בקובץ {zip_name} לא נמצא קובץ שהתוכנה יכולה לקרוא.\n\nמה שיש בו:\n{listing}" if he else
                 f"No file that the program can read was found in {zip_name}.\n\nIt contains:\n{listing}"),
                parent=master)
            return None
        options = []
        if ab1:
            names = ", ".join(Path(n).name for n in ab1)
            options.append(((f"סנגר: {names}" + (f" (כל {len(ab1)} הקבצים יחד, בדיקה אחת)" if len(ab1) > 1 else "")) if he else
                            (f"Sanger: {names}" + (f" (all {len(ab1)} files together, one test)" if len(ab1) > 1 else "")), ab1))
        label = {"fasta": "FASTA", "bam": "BAM"}
        for n, k in others:
            options.append((f"{label[k]}: {Path(n).name}", [n]))
        for n in texts:
            options.append(((f"קובץ טקסט (VCF / קובץ גולמי): {Path(n).name}" if he else
                             f"Text file (VCF / raw file): {Path(n).name}"), [n]))
        chosen = options[0][1] if len(options) == 1 else _choose(master, he, options, zip_name)
        if not chosen:
            return None
        out_dir = tempfile.mkdtemp(prefix="ymtda_zip_")
        out = []
        for n in chosen:
            target = os.path.join(out_dir, Path(n).name)
            with zf.open(n) as src, open(target, "wb") as dst:
                dst.write(src.read())
            out.append(target)
        return out
