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
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path
from queue import Empty, SimpleQueue
from time import monotonic
from threading import Event

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

MT_ONLY = (".ab1", ".abi", ".fasta", ".fa", ".fas", ".seq")
from app_version import APP_NAME, APP_VERSION  # noqa: E402
import app_lang  # noqa: E402
from mtda_core import mtda_dir_path as DATA_DIR  # noqa: E402 - התיקייה של שני החלקים


def build_kind(L):
    """איזו גרסה רצה: מותקנת / תיקייה / קובץ יחיד / אפליקציית Mac / פייתון"""
    if not getattr(sys, "frozen", False):
        return L("Python", "פייתון")
    exe = Path(sys.executable).resolve()
    if sys.platform == "darwin":
        return L("Mac app", "אפליקציית Mac")
    meipass = Path(getattr(sys, "_MEIPASS", exe.parent)).resolve()
    if meipass != exe.parent and meipass.parent != exe.parent:  # נפרס לתיקייה זמנית
        return L("single file", "קובץ יחיד")
    if "program files" in str(exe).lower():
        return L("installed", "מותקנת")
    return L("folder", "תיקייה")


def main(keep=None):
    """keep: מה שנשמר בהחלפת שפה - {"mt": המצב של חלק ה-mtDNA, "y_path": הקובץ האחרון של Y}"""
    keep = keep or {}
    he = app_lang.get_lang(DATA_DIR) == "he"

    def L(en, he_txt):
        """טקסט בשפה הנוכחית (רגיל - התצוגה עצמה מטופלת ב-hebrew_ui / tk_hebrew_fix)"""
        return he_txt if he else en

    root = tk.Tk()
    root.title(f"{APP_NAME} {APP_VERSION} · {build_kind(L)} | by Dr. simcha-gershon Bohrer (PhD.)")

    def report_error(exc, value, tb):
        """שגיאה לא צפויה בחלון: הודעה למשתמש ורישום ביומן (בלי זה בחבילה של קובץ אחד היא נעלמת בשקט)"""
        import traceback
        traceback.print_exception(exc, value, tb)
        if isinstance(value, tk.TclError) and "application has been destroyed" in str(value):
            return  # עבודה שנשארה מהחלון הקודם (אחרי החלפת שפה) - לא שגיאה של המשתמש
        try:
            root.winfo_exists()
        except tk.TclError:
            return
        text = "".join(traceback.format_exception(exc, value, tb))
        try:
            with open(os.path.join(DATA_DIR, "error_log.txt"), "a", encoding="utf-8") as f:
                f.write(f"--- {APP_VERSION} {build_kind(lambda en, he_: en)}\n{text}\n")
        except OSError:
            pass
        messagebox.showerror(L("Unexpected error", "שגיאה לא צפויה"),
                             L("Something went wrong. Details were saved in error_log.txt in the program's data folder.\n\n",
                               "משהו השתבש. הפרטים נשמרו בקובץ error_log.txt בתיקיית הנתונים של התוכנה.\n\n") + f"{exc.__name__}: {value}",
                             parent=root)

    root.report_callback_exception = report_error
    w = min(1250, root.winfo_screenwidth() - 40)
    h = min(800, root.winfo_screenheight() - 90)
    root.geometry(f"{w}x{h}+10+10")
    import freeze_log
    freeze_log.start(root, DATA_DIR, APP_VERSION)  # רושם לקובץ כשהחלון נתקע יותר משתי שניות, ובאיזה חלק

    import hebrew_ui
    notice = hebrew_ui.DisplayVar(root)
    notice.set(L("Use this software at your own risk. The developer is not responsible for the results.",
                 "השימוש בתוכנה הוא באחריות המשתמש בלבד. מפתח התוכנה אינו אחראי לתוצאות הניתוח."))
    tk.Label(root, textvariable=notice, bg="#fff3cd", anchor="e" if he else "w",
             padx=8, pady=4).pack(fill="x", padx=8, pady=(6, 0))

    top = tk.Frame(root)
    top.pack(fill="x", padx=8, pady=(6, 0))
    import progress_bar
    # פס ההתקדמות: מקום אחד לכל ההודעות (שם הקובץ, השלבים, מה קורה עכשיו)
    status = progress_bar.Panel(top, he)
    progress_bar.panel = status
    MT_STEP = ("mt", L("Maternal line (mtDNA)", "הקו האימהי (mtDNA)"))
    Y_STEP = ("y", L("Paternal line (Y-DNA)", "הקו האבהי (Y-DNA)"))

    SUPPORTED = L("Supported files: BAM, CRAM, VCF, raw DNA files of 23andMe / Ancestry / MyHeritage / FTDNA (also zip),\n"
                  "FASTA, Sanger AB1, or a list of mutations (in the mtDNA tab)",
                  "קבצים נתמכים: BAM, CRAM, VCF, קובצי DNA גולמיים של 23andMe / Ancestry / MyHeritage / FTDNA (גם zip),\n"
                  "FASTA, סנגר AB1, או רשימת מוטציות (בלשונית mtDNA)")



    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=4, pady=4)
    def scroll_tab():
        """לשונית שנגללת כשהחלון קטן מהתוכן (מסך קטן / הגדלה בווינדוס). כשיש מקום - התוכן ממלא את הלשונית"""
        outer = tk.Frame(notebook)
        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)
        canvas = tk.Canvas(outer, highlightthickness=0, borderwidth=0)
        canvas.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        inner = tk.Frame(canvas)
        window = canvas.create_window(0, 0, window=inner, anchor="nw")

        def fit(_event=None):
            width, height, need = canvas.winfo_width(), canvas.winfo_height(), inner.winfo_reqheight()
            canvas.itemconfigure(window, width=width, height=max(height, need))
            canvas.configure(scrollregion=(0, 0, width, max(height, need)))
            if need > height + 2:
                bar.grid(row=0, column=1, sticky="ns")
            else:
                bar.grid_remove()
                canvas.yview_moveto(0)

        canvas.bind("<Configure>", fit)
        last = [0]

        def watch():  # התוכן גדל (תוצאה, כפתורים): הגובה שהוא צריך משתנה בלי אירוע של שינוי גודל
            try:
                need = inner.winfo_reqheight()
                if need != last[0]:
                    last[0] = need
                    fit()
                canvas.after(400, watch)
            except tk.TclError:
                pass

        watch()
        outer.canvas = canvas
        return outer, inner

    def wheel(event):
        if event.widget.winfo_class() in ("Text", "Treeview", "Listbox", "Entry", "TCombobox"):
            return
        try:
            canvas = root.nametowidget(notebook.select()).canvas
        except Exception:
            return
        if canvas.yview() == (0.0, 1.0):
            return
        step = -1 if getattr(event, "num", 0) == 4 or getattr(event, "delta", 0) > 0 else 1
        canvas.yview_scroll(step * 3, "units")

    for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        root.bind_all(sequence, wheel, add="+")

    f_y, f_y_in = scroll_tab()
    f_mt, f_mt_in = scroll_tab()
    notebook.add(f_y, text=L("  Y-DNA (paternal line)  ", "  Y-DNA (הקו האבהי)  "))
    notebook.add(f_mt, text=L("  mtDNA (maternal line)  ", "  mtDNA (הקו האימהי)  "))

    parts = {}

    def clear_previous_sample():
        keep.pop("y_path", None)
        if "y" in parts:
            parts["y"].reset_user()
        parts["mt"]["clear"]()
        keep.pop("cram_bam", None)
        save_button.pack_forget()
        previous = keep.pop("cram_directory", None)
        if previous is not None:
            previous.cleanup()

    def open_file():
        if "mt" not in parts or status.flow:
            return
        paths = filedialog.askopenfilenames(
            title=L("Choose a DNA file (several AB1 files of the same Sanger test can be chosen together)",
                    "בחר קובץ דנ\"א (אפשר לבחור יחד כמה קבצי AB1 של אותה בדיקת סנגר)"),
            filetypes=[("DNA files (BAM, CRAM, VCF, raw files of 23andMe / FTDNA / MyHeritage / Ancestry, AB1, FASTA)",
                        "*.bam *.cram *.vcf *.gz *.txt *.csv *.zip *.fasta *.fa *.fas *.ab1 *.abi *.seq")])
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
        clear_previous_sample()
        if len(paths) == 1 and Path(paths[0]).suffix.lower() == ".cram":
            open_cram(paths[0])
            return
        names = ", ".join(Path(p).name for p in paths)
        if mt_only:
            # קובץ של mtDNA בלבד: תוצאה קודמת של Y (של אדם אחר) נמחקת, כדי לא לערבב בין אנשים
            if "y" in parts:
                parts["y"].dna_loading_label.config(text=L(f"{names}: this kind of file has no Y-DNA", f"{names}: בסוג הקובץ הזה אין Y-DNA"), fg="red")
            status.start(L("File: ", "קובץ: ") + names + L("   (this kind of file has only mtDNA - no Y-DNA)",
                                                              "   (בסוג הקובץ הזה יש רק mtDNA - אין בו Y-DNA)"), [MT_STEP])
            status.step(0, L("Reading the file ...", "קורא את הקובץ ..."))
            notebook.select(f_mt)
            parts["mt"]["open_paths"](paths)
            progress_bar.clear_result("y", L("none (this kind of file has no Y-DNA)", "אין (בסוג הקובץ הזה אין Y-DNA)"))
            status.finish()
            return
        executable = cram_executable()
        if len(paths) == 1 and Path(paths[0]).suffix.lower() == ".bam" and executable.is_file() \
                and cram_import.has_bam_index(paths[0]):  # בלי אינדקס: המנועים סורקים בעצמם, בלי סריקה כפולה
            check_bam(paths[0], executable)
            return
        analyze_paths(paths, names)

    def cram_executable():
        path = Path(__file__).resolve().parent / "cram_assets" / "bin" / (
            "samtools.exe" if sys.platform == "win32" else "samtools")
        if path.is_file() and sys.platform != "win32" and not os.access(path, os.X_OK):
            try:  # בחבילה של קובץ אחד הרשאת ההרצה יכולה ללכת לאיבוד
                path.chmod(0o755)
            except OSError:
                pass
        return path

    def elapsed_label(started):
        minutes, seconds = divmod(int(monotonic() - started), 60)
        hours, minutes = divmod(minutes, 60)
        return L("Elapsed time", "זמן שחלף") + f"  {hours:02d}:{minutes:02d}:{seconds:02d}"

    def file_operation(title, path, task, done, cancelled=None):
        started = monotonic()
        updates = SimpleQueue()
        stages = {
            "header": L("Reading the CRAM header and checking its reference…", "קורא את כותרת ה־CRAM ובודק את הייחוס…"),
            "index": L("No usable CRAI. Scanning the CRAM to build a temporary index…",
                       "אין CRAI תקין. סורק את ה־CRAM כדי ליצור אינדקס זמני…"),
            "extract": L("Extracting Y and MT using the CRAM index…", "מחלץ קריאות Y ו־MT בעזרת אינדקס ה־CRAM…"),
            "output-index": L("Indexing the extracted BAM…", "יוצר אינדקס ל־BAM שחולץ…"),
            "bam-index": L("Checking mapped BAM records using the index…", "בודק קריאות BAM ממופות בעזרת האינדקס…"),
            "bam-scan": L("No BAM index found. Scanning mapped records…", "לא נמצא אינדקס BAM. סורק רשומות ממופות…"),
        }
        dialog = tk.Toplevel(root)
        dialog.title(title)
        dialog.transient(root)
        dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        dialog.grab_set()
        try:
            size = Path(path).stat().st_size / (1024 ** 3)
        except OSError:
            size = None
        tk.Label(dialog, text=Path(path).name + (f"  ({size:.2f} GiB)" if size is not None else ""), padx=24, pady=8).pack()
        tk.Label(dialog, text=L("Large whole-genome files can take several minutes or longer.",
                                "קובץ גנום מלא גדול עשוי להצריך כמה דקות או יותר."),
                 padx=24).pack()
        phase = tk.Label(dialog, text=L("Opening file…", "פותח את הקובץ…"), pady=8)
        phase.pack()
        timer = tk.Label(dialog)
        timer.pack(pady=(0, 8))
        bar = ttk.Progressbar(dialog, mode="indeterminate")
        bar.pack(fill="x", padx=24, pady=(0, 15))
        bar.start()
        if cancelled is not None:
            def cancel():
                cancelled.set()
                cancel_button.config(state="disabled")

            cancel_button = tk.Button(dialog, text=L("Cancel", "ביטול"), command=cancel)
            cancel_button.pack(pady=(0, 10))
            dialog.protocol("WM_DELETE_WINDOW", cancel)

        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(task, updates.put)

        def poll():
            try:
                while True:
                    message = updates.get_nowait()
                    phase.config(text=stages.get(message, message))
            except Empty:
                pass
            timer.config(text=elapsed_label(started))
            if not future.done():
                dialog.after(200, poll)
                return
            executor.shutdown(wait=False)
            dialog.destroy()
            done(future, started)

        poll()

    def check_bam(path, executable):
        def finish(future, started):
            try:
                counts = future.result()
            except Exception as error:
                messagebox.showerror("BAM", import_error(error) + "\n" + elapsed_label(started), parent=root)
                return
            analyze_paths([path], Path(path).name, counts, started)

        file_operation("BAM", path, lambda progress: cram_import.inspect_bam(path, executable, progress), finish)

    def no_data(part):
        """אין בקובץ נתונים לקו הזה: הסבר ברור בלשונית ובשורה העליונה"""
        if part == "mt":
            parts["mt"]["no_data"](L("This file has no reads of the mitochondrial DNA (MT), so the maternal branch cannot be found.\n"
                  "This happens when the test or the file does not include MT.",
                  "בקובץ הזה אין קריאות של הדנ״א המיטוכונדריאלי (MT), ולכן אי אפשר לקבוע את הענף האימהי.\n"
                  "זה קורה כשהבדיקה או הקובץ אינם כוללים את ה־MT."))
            progress_bar.clear_result("mt", L("no MT in this file", "אין MT בקובץ"))
        elif "y" in parts:
            keep.pop("y_path", None)
            parts["y"].reset_user()
            parts["y"].show_no_data(L("This file has no reads of the Y chromosome, so the paternal branch cannot be found.\n"
                 "This happens with a woman's file, or when the test does not include Y.",
                 "בקובץ הזה אין קריאות של כרומוזום Y, ולכן אי אפשר לקבוע את הענף האבהי.\n"
                 "זה קורה בקובץ של אישה, או כשהבדיקה אינה כוללת את Y."))
            progress_bar.clear_result("y", L("no Y in this file", "אין Y בקובץ"))

    def analyze_paths(paths, names, counts=None, started=None):
        file_text = L("File: ", "קובץ: ") + names
        if counts:
            file_text += "".join(L(f"   ·   {key} reads: {counts.get(key, 0):,}", f"   ·   קריאות {key}: {counts.get(key, 0):,}")
                                 for key in ("Y", "MT"))
        status.start(file_text, [MT_STEP, Y_STEP])

        def tick():
            status.file_label.config(text=file_text + "   ·   " + elapsed_label(started))
            if status.flow:
                timer[0] = root.after(250, tick)

        timer = [None]
        if started is not None:
            tick()

        def finish_analysis():
            if timer[0] is not None:
                root.after_cancel(timer[0])
            status.finish()
            if started is not None:
                tick()
        status.step(0, L("Reading the file for mtDNA ...", "קורא את הקובץ ל-mtDNA ..."))
        notebook.select(f_mt)
        root.update()
        if counts is None or counts["MT"]:
            parts["mt"]["open_paths"](paths, display=names)
        else:
            no_data("mt")
        if "y" not in parts:
            status.step(1)
            progress_bar.clear_result("y", L("not available (a library is missing - see the Y-DNA tab)",
                                             "לא זמין (חסרה ספרייה - ראה בלשונית Y-DNA)"))
            finish_analysis()
            return
        status.step(1, L("Reading the file for Y-DNA ...", "קורא את הקובץ ל-Y-DNA ..."))
        notebook.select(f_y)
        root.update()
        if counts is None or counts["Y"]:
            keep["y_path"] = paths[0]
            parts["y"].display_name = names
            try:
                parts["y"].load_user_dna_file(paths[0])
            finally:
                parts["y"].display_name = None
        else:
            no_data("y")
        finish_analysis()

    tk.Button(top, text=L("Open DNA file\n(Y-DNA + mtDNA together)", "פתח קובץ דנ\"א\nY-DNA ו-mtDNA יחד"), font=("Arial", 10, "bold"),
              command=open_file).pack(side="left", padx=4)

    # קבצים נפרדים לכל קו (אותו אדם): פתיחה לחלק אחד בלבד. מוסתר בתפריט קטן כדי שיהיה כפתור פתיחה אחד בולט
    def separate(part):
        if "mt" not in parts or status.flow:
            return
        if part == "y":
            status.start(L("Separate file for Y-DNA only", "קובץ נפרד ל-Y-DNA בלבד"), [Y_STEP])
            status.step(0, L("Choose the file ...", "בחר את הקובץ ..."))
            if "y" not in parts:
                messagebox.showerror("Y-DNA", L("The Y-DNA part is not available (a library is missing - see the Y-DNA tab)", "החלק של Y-DNA לא זמין (חסרה ספרייה - ראה בלשונית Y-DNA)"))
                progress_bar.fail(L("Y-DNA is not available (a library is missing)", "Y-DNA לא זמין (חסרה ספרייה)"), "y")
                status.flow = False
                return
            notebook.select(f_y)
            parts["y"].load_user_dna_file()
            keep["y_path"] = getattr(parts["y"], "last_user_file", None)
        else:
            status.start(L("Separate file for mtDNA only", "קובץ נפרד ל-mtDNA בלבד"), [MT_STEP])
            status.step(0, L("Choose the file ...", "בחר את הקובץ ..."))
            notebook.select(f_mt)
            parts["mt"]["choose_file"]()
        status.finish()

    def save_extracted_bam(source, name, parent):
        target = filedialog.asksaveasfilename(parent=parent, defaultextension=".bam",
                                             filetypes=[("BAM", "*.bam")],
                                             initialfile=name + "_Y_MT.bam")
        if target:
            try:
                cram_import.save_bam(source, target)
                messagebox.showinfo("BAM", L("BAM and BAI saved.", "קובצי BAM ו־BAI נשמרו."), parent=parent)
            except OSError as error:
                messagebox.showerror("BAM", str(error), parent=parent)

    # שמירת Y ו-MT שחולצו מ-CRAM: כפתור בשורה העליונה, כל עוד הדגימה פתוחה (בלי חלון שעוצר את הניתוח)
    save_button = tk.Button(top, text=L("Save Y + MT\nas BAM", "שמור Y ו־MT\nכ־BAM"),
                            command=lambda: save_extracted_bam(*keep["cram_bam"], root) if keep.get("cram_bam") else None)

    def show_save_button():
        save_button.pack(side="left", padx=4)

    if keep.get("cram_bam"):  # אחרי החלפת שפה
        show_save_button()

    def import_error(error):
        import errno
        if isinstance(error, cram_import.WindowsInputPathError):
            return L(str(error), "Windows לא הצליחה לפתוח את הנתיב דרך SAMtools. "
                     "בחר נתיב שבו שם הקובץ וכל שמות התיקיות באותיות אנגליות.")
        if isinstance(error, OSError) and error.errno == errno.ENOSPC:
            return L("The drive used for temporary files is full. Free space for the extracted BAM and reference.",
                     "אין מקום בכונן הקבצים הזמניים. פנה מקום ל־BAM המחולץ ולקובצי הייחוס.")
        return str(error)

    ref_cache = Path(DATA_DIR) / "cram_reference_cache"  # רצפי ייחוס שהורדו מ-EBI (נשמרים לפעם הבאה)

    def offer_download(path, missing, reference):
        """רצפי ייחוס חסרים: הודעה, ורק באישור המשתמש - הורדה מהשרת הציבורי של EBI"""
        size = sum(m["LN"] for m in missing) / 1e6
        names = ", ".join(m["SN"] for m in missing)
        if not messagebox.askyesno("CRAM", L(
                f"To read this CRAM, reference sequences that are not in the program are needed: {names} "
                f"(about {size:,.0f} MB).\n\nDownload them now from the public reference server of EBI (ebi.ac.uk)?\n"
                "Only the identifier (MD5) of each reference sequence is sent - nothing from your DNA file. "
                "Each sequence is checked by its MD5 and kept for next time.",
                f"כדי לקרוא את ה־CRAM הזה צריך רצפי ייחוס שאינם בתוכנה: {names} (בערך {size:,.0f} MB).\n\n"
                "להוריד אותם עכשיו מהשרת הציבורי של EBI (ebi.ac.uk)?\n"
                "נשלח רק המזהה (MD5) של כל רצף ייחוס - שום דבר מקובץ הדנ״א שלך. "
                "כל רצף נבדק לפי ה־MD5 שלו ונשמר לפעם הבאה."), parent=root):
            return False
        cancelled = Event()

        def task(progress):
            for number, item in enumerate(missing, 1):
                progress(L(f"Downloading reference {number} of {len(missing)} from EBI: {item['SN']}",
                           f"מוריד רצף ייחוס {number} מתוך {len(missing)} מ־EBI: {item['SN']}"))
                cram_import.fetch_reference(item["M5"], ref_cache, cancelled)

        def done(future, started):
            try:
                future.result()
            except CancelledError:
                status.note(L("Download cancelled.", "ההורדה בוטלה."))
                return
            except Exception as error:
                messagebox.showerror("EBI", L("The download failed: ", "ההורדה נכשלה: ") + str(error), parent=root)
                return
            open_cram(path, reference, downloaded=True)

        file_operation("EBI", path, task, done, cancelled=cancelled)
        return True

    def open_cram(path, reference=None, downloaded=False):
        base = Path(__file__).resolve().parent / "cram_assets"
        executable = cram_executable()
        if not executable.is_file():
            messagebox.showerror("CRAM", L("Bundled CRAM tools are missing.", "רכיבי פענוח CRAM חסרים בחבילה."), parent=root)
            return
        temporary = cram_import.import_workspace(path, prefix="ymt-cram-")
        cancelled = Event()

        def finish(future, started):
            try:
                result = future.result()
                if cancelled.is_set():
                    raise CancelledError()
            except CancelledError:
                temporary.cleanup()
                status.file_label.config(text=Path(path).name)
                status.note(L("CRAM import cancelled.", "טעינת ה־CRAM בוטלה."))
                return
            except cram_import.MissingReference as error:
                temporary.cleanup()
                if not downloaded and offer_download(path, error.missing, reference):
                    return
                if reference is None and offer_reference(path, str(error)):
                    return
                messagebox.showerror("CRAM", import_error(error) + "\n" + elapsed_label(started), parent=root)
                return
            except Exception as error:
                temporary.cleanup()
                if reference is None and isinstance(error, RuntimeError) and offer_reference(path, str(error)):
                    return
                messagebox.showerror("CRAM", import_error(error) + "\n" + elapsed_label(started), parent=root)
                return
            messages = {
                "missing": L("absent from header", "חסר בכותרת"),
                "ambiguous": L("ambiguous chromosome name", "יש יותר משם אפשרי אחד"),
                "reference": L("reference not supported", "רצף הייחוס אינו נתמך"),
            }
            counts = {key: item.get("count", 0) for key, item in result["status"].items()}
            details = "\n".join(f"{key}: " + (L(f"{counts[key]:,} mapped records", f"{counts[key]:,} רשומות ממופות")
                                 if item["state"] == "count" else messages[item["state"]])
                                 for key, item in result["status"].items() if key in ("Y", "MT"))
            details = (result["build"] or L("Genome build unknown", "הרכבת הגנום לא זוהתה")) + "\n" + details
            details += "".join(f"\n{key}: {item['verification']}" for key, item in result["status"].items()
                               if item.get("verification") and key in ("Y", "MT"))
            if result.get("missing") and not downloaded and offer_download(path, result["missing"], reference):
                temporary.cleanup()
                return
            if reference is None and any(result["status"][key].get("state") == "reference" for key in ("Y", "MT")):
                if offer_reference(path, details):
                    temporary.cleanup()
                    return
            bam = result["bam"]
            if not bam:
                temporary.cleanup()
                if any(result["status"][key].get("state") == "count" for key in ("Y", "MT")):
                    status.file_label.config(text=L("File: ", "קובץ: ") + Path(path).name + L("   ·   Y reads: 0   ·   MT reads: 0", "   ·   קריאות Y: 0   ·   קריאות MT: 0"))
                    no_data("mt")
                    no_data("y")
                else:  # לא נקרא כלום (כותרת לא מוכרת): הפרטים הטכניים
                    messagebox.showinfo("CRAM", details + "\n" + elapsed_label(started), parent=root)
                return
            keep["cram_directory"] = temporary
            keep["cram_bam"] = (bam, Path(path).stem)
            show_save_button()
            analyze_paths([bam], Path(path).name, counts, started)

        file_operation("CRAM", path, lambda progress: cram_import.extract(
            path, temporary.name, base / "ref", executable, progress, local_reference=reference,
            cancelled=cancelled, downloaded=ref_cache), finish, cancelled=cancelled)

    def offer_reference(path, details):
        if not messagebox.askyesno("CRAM", details + "\n\n" +
                                   L("Choose an exact local reference FASTA and retry?",
                                     "לבחור קובץ FASTA מקומי של הייחוס המדויק ולנסות שוב?"), parent=root):
            return False
        reference = filedialog.askopenfilename(parent=root, filetypes=[("FASTA", "*.fa *.fasta *.fna *.fa.gz *.fasta.gz"), ("All files", "*")])
        if not reference:
            return False
        open_cram(path, reference)
        return True

    import cram_import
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
        if "mt" not in parts or status.flow:
            return
        app_lang.set_lang(DATA_DIR, "en" if he else "he")
        relaunch()

    tk.Button(top, text="עברית / English", command=switch_language).pack(side="right", padx=4)

    # עזרה: כפתור בולט. נפתח על החלק של הלשונית שפתוחה עכשיו
    def show_help():
        import help_window
        sections = help_window.help_texts(he, ("y", "mt"))
        on_mt = notebook.select() == str(f_mt)
        selected = len(sections) - 1 if on_mt else 0
        sections.append(("CRAM / BAM", L(
            "Use Open DNA file for CRAM and BAM. For CRAM, keep the matching CRAI beside it. The program can build a temporary index when needed. "
            "If prompted, choose the exact reference FASTA. The analysis continues by itself; the button 'Save Y + MT as BAM' (top row) saves the extracted reads with their BAI. "
            "For a large BAM, keep its BAI beside it.",
            "פתח CRAM או BAM בכפתור פתיחת קובץ דנ״א. ל־CRAM מומלץ לצרף את אינדקס ה־CRAI המתאים. כשנדרש, התוכנה בונה אינדקס זמני. "
            "אם מופיעה בקשה לרפרנס, בחר את קובץ ה־FASTA המדויק. הניתוח ממשיך מעצמו; הכפתור 'שמור Y ו־MT כ־BAM' (בשורה העליונה) שומר את הקריאות שחולצו עם אינדקס BAI. "
            "לקובץ BAM גדול מומלץ לצרף את אינדקס ה־BAI שלו.")))
        help_window.show_help(root, he, sections, select=selected)

    import help_window as _hw
    tk.Button(top, text=L("Help", "עזרה"), command=show_help, **_hw.BUTTON_STYLE).pack(side="right", padx=4)
    status.pack(side="left", padx=8, fill="x", expand=True)
    status.say(L("Loading the program (trees and data) ...", "טוען את התוכנה (העצים והנתונים) ..."))

    def start():
        import mtda_gui
        parts["mt"] = mtda_gui.run_gui(keep.get("mt"), parent=f_mt_in, on_lang=relaunch)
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
            tk.Label(f_y_in, text=msg, fg="red", justify="right" if he else "left", font=("Arial", 12)).pack(padx=20, pady=30, anchor="e" if he else "w")
            status.note(L("Ready for mtDNA only (the Y-DNA part needs a library - see the Y-DNA tab). ",
                          "מוכן ל-mtDNA בלבד (החלק של Y-DNA צריך ספרייה - ראה בלשונית Y-DNA). ") + SUPPORTED, "red")
            return
        yda_gui.on_switch_language = relaunch
        status.say(L("Loading the Y-DNA tree ...", "טוען את העץ של Y-DNA ..."))
        yda_gui.build(parent=f_y_in)
        parts["y"] = yda_gui

        def ready(n=0):
            # מוכן כששני החלקים סיימו להיטען (העץ של mtDNA נטען אחרי שהחלון נבנה)
            if status.steps:  # כבר נפתח קובץ
                return
            if not parts["mt"]["is_ready"]() and n < 600:
                root.after(100, lambda: ready(n + 1))
                return
            if status.results:  # אחרי החלפת שפה: התוצאות שכבר מוצגות
                status.render()
            elif parts["mt"]["is_ready"]():
                status.file_label.config(text=L("Ready. Open a DNA file.", "מוכן. פתח קובץ דנ\"א."), fg="dark green")
                status.note(SUPPORTED)  # לפני שנטען קובץ: אילו קבצים אפשר לפתוח
            else:  # העץ של mtDNA לא נטען: לא להשאיר "טוען את העץ" לתמיד
                status.note("")
        ready()
        if keep.get("y_path") and os.path.exists(keep["y_path"]):  # אחרי החלפת שפה: אותו קובץ שוב
            restored_path = keep["y_path"]
            root.after(300, lambda: yda_gui.load_user_dna_file(restored_path)
                       if keep.get("y_path") == restored_path and not status.flow else None)

    root.after(50, start)
    root.mainloop()


if __name__ == "__main__":
    main()
