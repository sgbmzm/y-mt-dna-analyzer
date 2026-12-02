# y-mt-dna-analyzer
# תוכנה משולבת לניתוח קבצי דנ"א: הקו האבהי (כרומוזום Y) והקו האימהי (mtDNA), בעצים של YFull
# הפרויקט מאוחסן כאן: https://github.com/sgbmzm/y-mt-dna-analyzer
#
# החלון הזה רק מחבר בין שני החלקים:
#   yda_gui.py + yda_core.py    - כרומוזום Y (אפשר להריץ לבד: y-dna-analyzer.py)
#   mtda_gui.py + mtda_core.py  - mtDNA (אפשר להריץ לבד: mt-dna-analyzer.py)
# קובץ אחד (BAM, VCF, קובץ גולמי של 23andMe / FTDNA / MyHeritage / Ancestry) מכיל לרוב את שניהם - ולכן
# הכפתור "פתח קובץ דנ"א" למעלה שולח אותו לשני החלקים. קבצים של mtDNA בלבד (AB1, FASTA) הולכים רק לחלק של mtDNA.

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

MT_ONLY = (".ab1", ".abi", ".fasta", ".fa", ".fas", ".seq")
from app_version import APP_NAME, APP_VERSION  # noqa: E402
import app_lang  # noqa: E402
from mtda_core import mtda_dir_path as DATA_DIR  # noqa: E402 - התיקייה של שני החלקים


def main(keep=None):
    """keep: מה שנשמר בהחלפת שפה - {"mt": המצב של חלק ה-mtDNA, "y_path": הקובץ האחרון של Y}"""
    keep = keep or {}
    he = app_lang.get_lang(DATA_DIR) == "he"

    def L(en, he_txt):
        """טקסט בשפה הנוכחית (רגיל - התצוגה עצמה מטופלת ב-hebrew_ui / tk_hebrew_fix)"""
        return he_txt if he else en

    root = tk.Tk()
    if not keep and not app_lang.accept_terms(root):  # תנאי השימוש (לא בפתיחה מחדש אחרי החלפת שפה)
        return
    root.title(f"{APP_NAME} {APP_VERSION} | by Dr. simcha-gershon Bohrer (PhD.)")
    w = min(1250, root.winfo_screenwidth() - 40)
    h = min(800, root.winfo_screenheight() - 90)
    root.geometry(f"{w}x{h}+10+10")
    import freeze_log
    freeze_log.start(root, DATA_DIR, APP_VERSION)  # רושם לקובץ כשהחלון נתקע יותר משתי שניות, ובאיזה חלק

    top = tk.Frame(root)
    top.pack(fill="x", padx=8, pady=(6, 0))
    import progress_bar
    # פס ההתקדמות: מקום אחד לכל ההודעות (שם הקובץ, השלבים, מה קורה עכשיו)
    status = progress_bar.Panel(top, he)
    progress_bar.panel = status
    MT_STEP = L("Maternal line (mtDNA)", "הקו האימהי (mtDNA)")
    Y_STEP = L("Paternal line (Y-DNA)", "הקו האבהי (Y-DNA)")

    def results_summary(with_mt=True, with_y=True):
        """שורת הסיכום בסוף: מה יצא בכל קו"""
        out = []
        if with_mt and "mt" in parts:
            r = parts["mt"]["result"]()
            out.append(L("maternal line: ", "הקו האימהי: ") + (r or L("no result", "אין תוצאה")))
        if with_y and "y" in parts:
            try:
                r = parts["y"].name_label.cget("text")
            except Exception:
                r = ""
            if not r:
                r = " ".join(str(parts["y"].yclade_label.cget("text")).split()) or L("no result", "אין תוצאה")
            out.append(L("paternal line: ", "הקו האבהי: ") + r)
        return L("Done - ", "הסתיים - ") + "   |   ".join(out)
    SUPPORTED = L("Supported files: BAM, VCF, raw DNA files of 23andMe / Ancestry / MyHeritage / FTDNA (also zip),\n"
                  "FASTA, Sanger AB1, or a list of mutations (in the mtDNA tab)",
                  "קבצים נתמכים: BAM, VCF, קובצי DNA גולמיים של 23andMe / Ancestry / MyHeritage / FTDNA (גם zip),\n"
                  "FASTA, סנגר AB1, או רשימת מוטציות (בלשונית mtDNA)")



    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=4, pady=4)
    f_y = tk.Frame(notebook)
    f_mt = tk.Frame(notebook)
    notebook.add(f_y, text=L("  Y-DNA (paternal line)  ", "  Y-DNA (הקו האבהי)  "))
    notebook.add(f_mt, text=L("  mtDNA (maternal line)  ", "  mtDNA (הקו האימהי)  "))

    parts = {}

    def open_file():
        paths = filedialog.askopenfilenames(
            title=L("Choose a DNA file (several AB1 files of the same Sanger test can be chosen together)",
                    "בחר קובץ דנ\"א (אפשר לבחור יחד כמה קבצי AB1 של אותה בדיקת סנגר)"),
            filetypes=[("DNA files (BAM, VCF, raw files of 23andMe / FTDNA / MyHeritage / Ancestry, AB1, FASTA)",
                        "*.bam *.vcf *.gz *.txt *.csv *.zip *.fasta *.fa *.fas *.ab1 *.abi *.seq")])
        if not paths:
            return
        import zip_open
        paths = zip_open.resolve(list(paths), root, he)  # zip עם סנגר / FASTA / BAM: הקבצים שבתוכו
        if not paths:
            return
        mt_only = all(Path(p).suffix.lower() in MT_ONLY for p in paths)
        if len(paths) > 1 and not mt_only:
            messagebox.showerror(L("One file at a time", "קובץ אחד בכל פעם"),
                                 L("Choose one DNA file (or several AB1 files of the same Sanger test).\n\n"
                                   "If the Y-DNA and the mtDNA of the same person are in two separate files, use "
                                   "'Separate files' next to this button.",
                                   "בחר קובץ דנ\"א אחד (או כמה קבצי AB1 של אותה בדיקת סנגר).\n\n"
                                   "אם ה-Y וה-mtDNA של אותו אדם נמצאים בשני קבצים נפרדים, השתמש ב'קבצים נפרדים' שליד הכפתור."))
            return
        names = ", ".join(Path(p).name for p in paths)
        if mt_only:
            # קובץ של mtDNA בלבד: תוצאה קודמת של Y (של אדם אחר) נמחקת, כדי לא לערבב בין אנשים
            if "y" in parts:
                parts["y"].reset_user()
                parts["y"].dna_loading_label.config(text=L(f"{names}: this kind of file has no Y-DNA", f"{names}: בסוג הקובץ הזה אין Y-DNA"), fg="red")
            status.start(L("File: ", "קובץ: ") + names + L("   (this kind of file has only mtDNA - no Y-DNA)",
                                                              "   (בסוג הקובץ הזה יש רק mtDNA - אין בו Y-DNA)"), [MT_STEP])
            status.step(0, L("Reading the file ...", "קורא את הקובץ ..."))
            notebook.select(f_mt)
            parts["mt"]["open_paths"](paths)
            status.finish(results_summary(with_y=False))
            return
        status.start(L("File: ", "קובץ: ") + names, [MT_STEP, Y_STEP])
        status.step(0, L("Reading the file for mtDNA ...", "קורא את הקובץ ל-mtDNA ..."))
        notebook.select(f_mt)
        root.update()
        parts["mt"]["open_paths"](paths)
        if "y" not in parts:
            status.step(1)
            progress_bar.fail(L("Y-DNA is not available (a library is missing - see the Y-DNA tab)",
                                "Y-DNA לא זמין (חסרה ספרייה - ראה בלשונית Y-DNA)"))
            return
        status.step(1, L("Reading the file for Y-DNA ...", "קורא את הקובץ ל-Y-DNA ..."))
        notebook.select(f_y)
        root.update()
        keep["y_path"] = paths[0]
        parts["y"].load_user_dna_file(paths[0])
        status.finish(results_summary())

    tk.Button(top, text=L("Open DNA file\n(Y-DNA + mtDNA together)", "פתח קובץ דנ\"א\nY-DNA ו-mtDNA יחד"), font=("Arial", 10, "bold"),
              command=open_file).pack(side="left", padx=4)

    # קבצים נפרדים לכל קו (אותו אדם): פתיחה לחלק אחד בלבד. מוסתר בתפריט קטן כדי שיהיה כפתור פתיחה אחד בולט
    def separate(part):
        if part == "y":
            status.start(L("Separate file for Y-DNA only", "קובץ נפרד ל-Y-DNA בלבד"), [Y_STEP])
            status.step(0, L("Choose the file ...", "בחר את הקובץ ..."))
            if "y" not in parts:
                messagebox.showerror("Y-DNA", L("The Y-DNA part is not available (a library is missing - see the Y-DNA tab)", "החלק של Y-DNA לא זמין (חסרה ספרייה - ראה בלשונית Y-DNA)"))
                progress_bar.fail(L("Y-DNA is not available (a library is missing)", "Y-DNA לא זמין (חסרה ספרייה)"))
                return
            notebook.select(f_y)
            parts["y"].load_user_dna_file()
            keep["y_path"] = getattr(parts["y"], "last_user_file", None)
            summary = results_summary(with_mt=False)
        else:
            status.start(L("Separate file for mtDNA only", "קובץ נפרד ל-mtDNA בלבד"), [MT_STEP])
            status.step(0, L("Choose the file ...", "בחר את הקובץ ..."))
            notebook.select(f_mt)
            parts["mt"]["choose_file"]()
            summary = results_summary(with_y=False)
        status.finish(summary + L("   (separate file - check that both tabs are of the same person)",
                                  "   (קובץ נפרד - בדוק ששתי הלשוניות הן של אותו אדם)"))

    sep = tk.Menubutton(top, text=L("Separate files...", "קבצים נפרדים..."), relief="raised", bg="gray87")
    sep.menu = tk.Menu(sep, tearoff=0)
    sep["menu"] = sep.menu
    sep.menu.add_command(label=L("Open a file for Y-DNA only (replaces only the Y-DNA tab)", "פתח קובץ ל-Y-DNA בלבד (מחליף רק את לשונית Y-DNA)"), command=lambda: separate("y"))
    sep.menu.add_command(label=L("Open a file for mtDNA only (replaces only the mtDNA tab)", "פתח קובץ ל-mtDNA בלבד (מחליף רק את לשונית mtDNA)"), command=lambda: separate("mt"))
    sep.menu.add_separator()
    sep.menu.add_command(label=L("Slowdown log (to send to the developer)", "יומן האטות (לשליחה למפתח)"),
                         command=lambda: freeze_log.open_log(root, he))
    sep.pack(side="left", padx=4)

    # החלפת שפה: לשני החלקים יחד. החלון נפתח מחדש בשפה החדשה, עם אותן תוצאות
    def relaunch():
        if "mt" in parts:
            keep["mt"] = parts["mt"].get("state")
        root.destroy()
        main(keep)

    def switch_language():
        if not he and not app_lang.confirm_hebrew(messagebox):
            return
        app_lang.set_lang(DATA_DIR, "en" if he else "he")
        relaunch()

    tk.Button(top, text="עברית / English", command=switch_language).pack(side="right", padx=4)

    # עזרה: כפתור בולט. נפתח על החלק של הלשונית שפתוחה עכשיו
    def show_help():
        import help_window
        sections = help_window.help_texts(he, ("y", "mt"))
        on_mt = notebook.select() == str(f_mt)
        help_window.show_help(root, he, sections, select=len(sections) - 1 if on_mt else 0)

    import help_window as _hw
    tk.Button(top, text=L("Help", "עזרה"), command=show_help, **_hw.BUTTON_STYLE).pack(side="right", padx=4)
    status.pack(side="left", padx=8, fill="x", expand=True)
    status.say(L("Loading the program (trees and data) ...", "טוען את התוכנה (העצים והנתונים) ..."))

    def start():
        import mtda_gui
        parts["mt"] = mtda_gui.run_gui(keep.get("mt"), parent=f_mt, on_lang=relaunch)
        try:
            import yda_gui
        except ModuleNotFoundError as e:
            # חסרה ספרייה של חלק ה-Y (yclade / networkx / platformdirs). חלק ה-mtDNA ממשיך לעבוד
            msg = L(f"The Y-DNA part needs the Python library '{e.name}', which is not installed.\n\n"
                   "In Thonny: Tools -> Manage packages -> install:  yclade,  networkx,  platformdirs\n"
                   "(or in a terminal:  pip install yclade networkx platformdirs)\n\n"
                   "Then close and reopen the program. The mtDNA tab works without them.",
                    f"החלק של Y-DNA צריך את ספריית הפייתון '{e.name}', שלא מותקנת.\n\n"
                    "ב-Thonny: Tools -> Manage packages -> להתקין:  yclade,  networkx,  platformdirs\n"
                    "(או בטרמינל:  pip install yclade networkx platformdirs)\n\n"
                    "אחר כך לסגור ולפתוח מחדש את התוכנה. לשונית mtDNA עובדת גם בלעדיהן.")
            tk.Label(f_y, text=msg, fg="red", justify="right" if he else "left", font=("Arial", 12)).pack(padx=20, pady=30, anchor="e" if he else "w")
            status.note(L("Ready for mtDNA only (the Y-DNA part needs a library - see the Y-DNA tab). ",
                          "מוכן ל-mtDNA בלבד (החלק של Y-DNA צריך ספרייה - ראה בלשונית Y-DNA). ") + SUPPORTED, "red")
            return
        yda_gui.on_switch_language = relaunch
        status.say(L("Loading the Y-DNA tree ...", "טוען את העץ של Y-DNA ..."))
        yda_gui.build(parent=f_y)
        parts["y"] = yda_gui

        def ready(n=0):
            # מוכן כששני החלקים סיימו להיטען (העץ של mtDNA נטען אחרי שהחלון נבנה)
            if status.steps:  # כבר נפתח קובץ
                return
            if not parts["mt"]["is_ready"]() and n < 600:
                root.after(100, lambda: ready(n + 1))
                return
            if parts["mt"]["is_ready"]():
                status.file_label.config(text=L("Ready. Open a DNA file.", "מוכן. פתח קובץ דנ\"א."), fg="dark green")
                status.note(SUPPORTED)  # לפני שנטען קובץ: אילו קבצים אפשר לפתוח
        ready()
        if keep.get("y_path") and os.path.exists(keep["y_path"]):  # אחרי החלפת שפה: אותו קובץ שוב
            root.after(300, lambda: yda_gui.load_user_dna_file(keep["y_path"]))

    root.after(50, start)
    root.mainloop()


if __name__ == "__main__":
    main()
