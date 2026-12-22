# y-mt-dna-analyzer
# תוכנה משולבת לניתוח קבצי דנ"א: הקו האבהי (כרומוזום Y) והקו האימהי (mtDNA), בעצים של YFull
# הפרויקט מאוחסן כאן: https://github.com/sgbmzm/y-mt-dna-analyzer
#
# החלון הזה רק מחבר בין שני החלקים:
#   tab_y.py + yda_core.py    - כרומוזום Y (אפשר להריץ לבד: y-dna-analyzer.py)
#   tab_mt.py + mtda_core.py  - mtDNA (אפשר להריץ לבד: mt-dna-analyzer.py)
# קובץ אחד (BAM, VCF, קובץ גולמי של 23andMe / FTDNA / MyHeritage / Ancestry) מכיל לרוב את שניהם - ולכן
# הכפתור "פתח קובץ דנ"א" למעלה שולח אותו לשני החלקים. קבצים של mtDNA בלבד (AB1, FASTA) הולכים רק לחלק של mtDNA.

import os
import threading
import re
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
DISPLAY_NAME = "Y-mt DNA Analyzer"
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
    he = app_lang.use(app_lang.get_lang(DATA_DIR)) == "he"  # השפה לכל התוכנה, במקום אחד
    L = app_lang.L

    root = tk.Tk()
    import hebrew_ui
    hebrew_ui.htk.fix_shortcuts(root)  # Ctrl+C / V / X / A גם כשהמקלדת בעברית. לכל חלון ראשי (החלפת שפה פותחת חלון חדש)
    import ui_style
    ui_style.apply(root)  # עיצוב אחד לכל החלונות
    if he:
        ttk.Style(root).configure("TNotebook", tabposition="ne")
    root.title(f"{DISPLAY_NAME} {APP_VERSION} · {build_kind(L)} | by Dr. Simcha-Gershon Bohrer (PhD)")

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

    # פס התפריטים: כל הפעולות במקום אחד (התפריטים עצמם מתמלאים אחרי שהחלקים נטענים)
    menubar = tk.Frame(root, bg=ui_style.BAR_BG)
    menubar.pack(fill="x")
    menus = {}
    for key, en, he_txt in (("file", "File", "קובץ"), ("tools", "Tools", "כלים"), ("data", "Data & settings", "נתונים והגדרות"),
                            ("help", "Help", "עזרה")):
        button = tk.Menubutton(menubar, text=L(en, he_txt), bg=ui_style.BAR_BG, activebackground="#d6e0ee")
        button.menu = tk.Menu(button, tearoff=0)
        button["menu"] = button.menu
        button.pack(side="right" if he else "left")
        menus[key] = button.menu

    # שורת עדכונים (מוצגת רק כשיש עדכון)
    update_bar = tk.Frame(root, bg="#e3f2fd")
    update_text = tk.Label(update_bar, bg="#e3f2fd", fg=ui_style.BLUE, font=ui_style.BODY_BOLD)
    update_action = tk.Button(update_bar)
    update_close = tk.Button(update_bar, text="✕", relief="flat", bg="#e3f2fd", command=lambda: update_bar.pack_forget())

    notice = hebrew_ui.DisplayVar(root)
    notice.set(L("Use this software at your own risk. The developer is not responsible for the results.",
                 "השימוש בתוכנה הוא באחריות המשתמש בלבד. מפתח התוכנה אינו אחראי לתוצאות הניתוח."))
    tk.Label(root, textvariable=notice, bg="#fff3cd", fg="gray25", font=ui_style.SMALL, anchor="e" if he else "w",
             padx=8, pady=2).pack(fill="x")

    top = tk.Frame(root)
    top.pack(fill="x", padx=8, pady=(6, 0))
    import progress_bar
    # פס ההתקדמות: מקום אחד לכל ההודעות (שם הקובץ, השלבים, מה קורה עכשיו)
    status = progress_bar.Panel(top, he)
    progress_bar.panel = status
    MT_STEP = ("mt", L("Maternal line (mtDNA)", "הקו האימהי (mtDNA)"))
    Y_STEP = ("y", L("Paternal line (Y-DNA)", "הקו האבהי (Y-DNA)"))

    SUPPORTED = L("Supported files: BAM, CRAM, VCF, raw DNA files of 23andMe / Ancestry / MyHeritage / FTDNA (also zip),\n"
                  "FASTA, Sanger AB1, or typed mtDNA mutations (File menu)",
                  "קבצים נתמכים: BAM, CRAM, VCF, קובצי DNA גולמיים של 23andMe / Ancestry / MyHeritage / FTDNA (גם zip),\n"
                  "FASTA, סנגר AB1, או מוטציות mtDNA מוקלדות (בתפריט קובץ)")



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

    f_home, f_home_in = scroll_tab()
    f_y, f_y_in = scroll_tab()
    f_mt, f_mt_in = scroll_tab()
    f_jew, f_jew_in = scroll_tab()
    f_search, f_search_in = scroll_tab()
    notebook.add(f_home, text=L("  My results  ", "  התוצאות שלי  "))
    notebook.add(f_y, text=L("  Y-DNA (paternal line)  ", "  Y-DNA (הקו האבהי)  "))
    notebook.add(f_mt, text=L("  mtDNA (maternal line)  ", "  mtDNA (הקו האימהי)  "))
    notebook.add(f_jew, text=L("  Jewish lineages  ", "  שושלות יהודיות  "))
    notebook.add(f_search, text=L("  Search the tree  ", "  חיפוש בעץ  "))
    if he:  # בעברית הלשוניות מימין לשמאל
        notebook.insert(0, f_y)
        notebook.insert(0, f_mt)
        notebook.insert(0, f_jew)
        notebook.insert(0, f_search)

    parts = {}

    def clear_previous_sample():
        keep.pop("y_path", None)
        if "y" in parts:
            parts["y"].reset_user()
        parts["mt"]["clear"]()
        keep.pop("cram_bam", None)
        keep.pop("cram_groups", None)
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
            groups = None
            if cram_executable().is_file():
                samples = cram_import.bam_samples(paths[0], cram_executable())
                if len(samples) > 1:
                    chosen = choose_sample(sorted(samples))
                    if chosen is None:
                        return
                    groups = samples[chosen]
            keep["cram_groups"] = groups
            open_cram(paths[0])
            return
        names = ", ".join(Path(p).name for p in paths)
        if mt_only:
            # קובץ של mtDNA בלבד: תוצאה קודמת של Y (של אדם אחר) נמחקת, כדי לא לערבב בין אנשים
            status.start(L("File: ", "קובץ: ") + names + L("   (this kind of file has only mtDNA - no Y-DNA)",
                                                              "   (בסוג הקובץ הזה יש רק mtDNA - אין בו Y-DNA)"), [MT_STEP])
            status.step(0, L("Reading the file ...", "קורא את הקובץ ..."))
            notebook.select(f_mt)
            parts["mt"]["open_paths"](paths)
            no_data("y", L("This kind of file (Sanger / FASTA) has only mtDNA, so it has no paternal line.",
                           "בסוג הקובץ הזה (סנגר / FASTA) יש רק mtDNA, ולכן אין בו את הקו האבהי."))
            status.finish()
            update_home()
            notebook.select(f_home)
            return
        executable = cram_executable()
        # קובץ של כמה אנשים (דגימות): שואלים פעם אחת, ואותה דגימה משמשת את שני הקווים
        if len(paths) == 1 and re.search(r"\.vcf(\.gz)?$", paths[0], re.I):
            names_in_vcf = vcf_samples(paths[0])
            if len(names_in_vcf) > 1:
                chosen = choose_sample(names_in_vcf)
                if chosen is None:
                    return
                import mtda_core
                mtda_core.VCF_SAMPLE = chosen
                if "y" in parts:
                    parts["y"].preset_sample = chosen
                try:
                    analyze_paths(paths, names + "  ·  " + chosen)
                finally:
                    mtda_core.VCF_SAMPLE = None
                    if "y" in parts:
                        parts["y"].preset_sample = None
                return
        if len(paths) == 1 and Path(paths[0]).suffix.lower() == ".bam" and executable.is_file():
            samples = cram_import.bam_samples(paths[0], executable)
            if len(samples) > 1:
                chosen = choose_sample(sorted(samples))
                if chosen is not None:
                    open_bam_sample(paths[0], chosen, samples[chosen], executable)
                return
        if len(paths) == 1 and Path(paths[0]).suffix.lower() == ".bam" and executable.is_file() \
                and cram_import.has_bam_index(paths[0]):  # בלי אינדקס: המנועים סורקים בעצמם, בלי סריקה כפולה
            check_bam(paths[0], executable)
            return
        analyze_paths(paths, names)

    def vcf_samples(path):
        import gzip
        try:
            opener = gzip.open if path.lower().endswith(".gz") else open
            with opener(path, "rt", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.startswith("#CHROM"):
                        return line.rstrip("\n").split("\t")[9:]
                    if not line.startswith("#"):
                        break
        except OSError:
            pass
        return []

    def choose_sample(names):
        """יש בקובץ כמה אנשים: איזה מהם לנתח"""
        dialog = tk.Toplevel(root)
        dialog.title(L("Several samples in the file", "כמה דגימות בקובץ"))
        dialog.transient(root)
        tk.Label(dialog, text=L(f"This file has {len(names)} samples (people). Which one should be analyzed?\n"
                                "The same sample is used for both lines.",
                                f"בקובץ הזה יש {len(names)} דגימות (אנשים). את מי לנתח?\n"
                                "אותה דגימה תשמש את שני הקווים."), padx=20, pady=12, justify="center").pack()
        combo = ttk.Combobox(dialog, values=names, state="readonly", width=40)
        combo.current(0)
        combo.pack(padx=20, pady=4)
        picked = {"name": None}

        def ok():
            picked["name"] = combo.get()
            dialog.destroy()

        tk.Button(dialog, text=L("Analyze", "נתח"), command=ok).pack(pady=12)
        dialog.grab_set()
        root.wait_window(dialog)
        return picked["name"]

    def open_bam_sample(path, sample, read_groups, executable):
        temporary = cram_import.import_workspace(path, prefix="ymt-bam-")

        def finish(future, started):
            try:
                bam = future.result()
            except Exception as error:
                temporary.cleanup()
                messagebox.showerror(L("BAM file", "קובץ BAM"), import_error(error), parent=root)
                return
            keep["cram_directory"] = temporary
            keep["cram_bam"] = (bam, Path(path).stem + "_" + sample)
            analyze_paths([bam], Path(path).name + "  ·  " + sample, None, started)

        file_operation("BAM", path, lambda progress: cram_import.extract_bam_sample(
            path, temporary.name, executable, read_groups, progress), finish)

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
                messagebox.showerror(L("BAM file", "קובץ BAM"), import_error(error) + "\n" + elapsed_label(started), parent=root)
                return
            analyze_paths([path], Path(path).name, counts, started)

        file_operation("BAM", path, lambda progress: cram_import.inspect_bam(path, executable, progress), finish)

    def no_data(part, text=None):
        """אין בקובץ נתונים לקו הזה: הסבר ברור בלשונית ובשורה העליונה"""
        if part == "mt":
            parts["mt"]["no_data"](text or L("This file has no reads of the mitochondrial DNA (MT), so the maternal branch cannot be found.\n"
                  "This happens when the test or the file does not include MT.",
                  "בקובץ הזה אין קריאות של הדנ״א המיטוכונדריאלי (MT), ולכן אי אפשר לקבוע את הענף האימהי.\n"
                  "זה קורה כשהבדיקה או הקובץ אינם כוללים את ה־MT."))
            progress_bar.clear_result("mt", L("no MT in this file", "אין MT בקובץ"))
        elif "y" in parts:
            keep.pop("y_path", None)
            parts["y"].reset_user()
            parts["y"].show_no_data(text or L("This file has no reads of the Y chromosome, so the paternal branch cannot be found.\n"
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
            update_home()
            notebook.select(f_home)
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

    tk.Button(top, text=L("Open DNA file", "פתח קובץ דנ״א"), command=open_file,
              **{**ui_style.PRIMARY_BUTTON, "font": (ui_style.FONT, 11, "bold"), "pady": 6}).pack(side="right" if he else "left", padx=4)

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
        update_home()

    def save_extracted_bam(source, name, parent):
        target = filedialog.asksaveasfilename(parent=parent, defaultextension=".bam",
                                             filetypes=[("BAM", "*.bam")],
                                             initialfile=name + "_Y_MT.bam")
        if target:
            try:
                cram_import.save_bam(source, target)
                messagebox.showinfo("BAM", L("BAM and BAI saved.", "קובצי BAM ו־BAI נשמרו."), parent=parent)
            except OSError as error:
                messagebox.showerror(L("BAM file", "קובץ BAM"), str(error), parent=parent)

    # שמירת Y ו-MT שחולצו מ-CRAM: כפתור בשורה העליונה, כל עוד הדגימה פתוחה (בלי חלון שעוצר את הניתוח)
    save_button = tk.Button(top, text=L("Save Y + MT\nas BAM", "שמור Y ו־MT\nכ־BAM"),
                            command=lambda: save_extracted_bam(*keep["cram_bam"], root) if keep.get("cram_bam") else None)

    def show_save_button():  # השמירה בתפריט "קובץ" (זמינה כל עוד הדגימה פתוחה)
        pass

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
        read_groups = keep.get("cram_groups")  # קובץ של כמה דגימות: הדגימה שנבחרה (גם בניסיון חוזר)
        base = Path(__file__).resolve().parent / "cram_assets"
        executable = cram_executable()
        if not executable.is_file():
            messagebox.showerror(L("CRAM file", "קובץ CRAM"), L("Bundled CRAM tools are missing.", "רכיבי פענוח CRAM חסרים בחבילה."), parent=root)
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
                messagebox.showerror(L("CRAM file", "קובץ CRAM"), import_error(error) + "\n" + elapsed_label(started), parent=root)
                return
            except Exception as error:
                temporary.cleanup()
                if reference is None and isinstance(error, RuntimeError) and offer_reference(path, str(error)):
                    return
                messagebox.showerror(L("CRAM file", "קובץ CRAM"), import_error(error) + "\n" + elapsed_label(started), parent=root)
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
                    update_home()
                    notebook.select(f_home)
                else:  # לא נקרא כלום (כותרת לא מוכרת): הפרטים הטכניים
                    messagebox.showinfo(L("CRAM file", "קובץ CRAM"), details + "\n" + elapsed_label(started), parent=root)
                return
            keep["cram_directory"] = temporary
            keep["cram_bam"] = (bam, Path(path).stem)
            show_save_button()
            analyze_paths([bam], Path(path).name, counts, started)

        file_operation("CRAM", path, lambda progress: cram_import.extract(
            path, temporary.name, base / "ref", executable, progress, local_reference=reference,
            cancelled=cancelled, downloaded=ref_cache, read_groups=read_groups), finish, cancelled=cancelled)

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

    tk.Button(menubar, text="English" if he else "עברית", command=switch_language, relief="flat", bg=ui_style.BAR_BG,
              font=ui_style.SMALL).pack(side="left" if he else "right", padx=6)

    # עזרה: כפתור בולט. נפתח על החלק של הלשונית שפתוחה עכשיו
    def show_help():
        import help_window
        import help_content
        import tab_jewish
        groups_present = tab_jewish.mb_available() or ("y" in parts and tab_jewish.ab_available(parts["y"]))
        sections = help_content.sections(he, groups_present)
        selected = 1 if notebook.select() in (str(f_y), str(f_mt)) else 0
        help_window.show_help(root, he, sections, select=selected)

    import help_window as _hw
    tk.Button(top, text=L("Help", "עזרה"), command=show_help, **_hw.BUTTON_STYLE).pack(side="left" if he else "right", padx=4)
    status.pack(side="right" if he else "left", padx=8, fill="x", expand=True)
    status.say(L("Loading the program (trees and data) ...", "טוען את התוכנה (העצים והנתונים) ..."))

    # ---------- "התוצאות שלי": שני הקווים במסך אחד ----------
    def open_path(path):
        import subprocess
        try:
            if sys.platform == "win32":
                os.startfile(path)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
        except OSError as error:
            messagebox.showerror(L("Error", "שגיאה"), str(error), parent=root)

    def home_card(column, title, info, groups_text, groups, details):
        card = tk.Frame(f_home_in, bg=ui_style.PANEL_BG, highlightthickness=1, highlightbackground="#d5dbe4")
        card.grid(row=1, column=column, sticky="nsew", padx=10, pady=10)
        bg = {"bg": ui_style.PANEL_BG}
        tk.Label(card, text=title, font=ui_style.SECTION, fg=ui_style.MUTED, **bg).pack(pady=(14, 4))
        if info.get("name"):
            tk.Label(card, text=info["name"], font=ui_style.RESULT, fg=ui_style.GREEN, **bg).pack(pady=(6, 4))
            if info.get("text"):
                tk.Label(card, text=info["text"], font=ui_style.BODY_BOLD, fg=info.get("color", ui_style.BLUE), wraplength=420,
                         justify="center", **bg).pack(padx=12, pady=(0, 8))
            if info.get("kl"):  # ענפי כוהנים ולוויים (לבית אבותם) - לחיצה פותחת את האתר
                import yda_core
                kl = tk.Label(card, text=info["kl"][0], font=ui_style.BODY_BOLD, fg=info["kl"][1], wraplength=420,
                              justify="center", cursor="hand2", **bg)
                kl.pack(padx=12, pady=(0, 6))
                kl.bind("<Button-1>", lambda e: __import__("webbrowser").open_new(yda_core.KL_SITE))
            if info.get("quality"):  # איכות הנתונים: רמזור
                level, text = info["quality"]
                color = {"low": ui_style.ORANGE, "medium": ui_style.BLUE, "good": ui_style.GREEN}.get(level, ui_style.MUTED)
                tk.Label(card, text=text, fg=color, font=ui_style.SMALL, wraplength=420, justify="center", **bg).pack(padx=12, pady=(0, 6))
            row = tk.Frame(card, **bg)
            row.pack(pady=(4, 16))
            side = "right" if he else "left"
            tk.Button(row, text=L("All details", "לכל הפרטים"), command=details).pack(side=side, padx=4)
        elif info.get("no_data"):
            tk.Label(card, text=info["no_data"], font=ui_style.BODY_BOLD, fg=ui_style.ORANGE, wraplength=420,
                     justify="center", **bg).pack(padx=16, pady=(18, 22))
        else:
            tk.Label(card, text=L("No result", "אין תוצאה"), fg=ui_style.MUTED, **bg).pack(pady=(18, 22))

    def update_home():
        try:  # הלשונית "שושלות יהודיות" מתעדכנת יחד עם "התוצאות שלי"
            jewish_tab[0].refresh()
        except (IndexError, tk.TclError):
            pass
        for w in f_home_in.winfo_children():
            w.destroy()
        y = {}
        if "y" in parts:
            last = parts["y"].last_home or {}
            if last.get("name") and (parts["y"].user_loaded or parts["y"].typed_input):
                warn = last.get("warning", "")
                y = {"name": last["name"], "text": warn or last.get("evidence", ""),
                     "color": ui_style.ORANGE if warn else ui_style.GREEN, "quality": parts["y"].last_quality}
            elif last.get("warning") and not last.get("name"):
                y = {"no_data": last["warning"]}
        mt = parts["mt"]["home"]() if "mt" in parts else {}
        f_home_in.grid_columnconfigure(0, weight=1, uniform="half")
        f_home_in.grid_columnconfigure(1, weight=1, uniform="half")
        f_home_in.grid_rowconfigure(1, weight=0)
        if not (y or mt):  # עוד לא נפתח קובץ: מסך פתיחה
            box = tk.Frame(f_home_in)
            box.grid(row=0, column=0, columnspan=2, pady=40)
            tk.Label(box, text=L(f"Welcome to {DISPLAY_NAME}", f"ברוכים הבאים ל־{DISPLAY_NAME}"), font=(ui_style.FONT, 18, "bold"),
                     fg=ui_style.BLUE).pack(pady=(0, 10))
            tk.Label(box, text=L("Find your branch on the direct paternal line (Y-DNA) and the direct maternal line (mtDNA),\n"
                                 "from the DNA file of a testing company.",
                                 "מציאת הענף שלך בקו האבהי הישיר (Y-DNA) ובקו האימהי הישיר (mtDNA),\n"
                                 "מתוך קובץ הדנ״א של חברת הבדיקה."), font=(ui_style.FONT, 12), justify="center").pack(pady=(0, 18))
            tk.Button(box, text=L("Open DNA file", "פתח קובץ דנ״א"), command=open_file, **ui_style.PRIMARY_BUTTON).pack(pady=(0, 16))
            tk.Label(box, text=SUPPORTED, fg=ui_style.MUTED, justify="center").pack(pady=(0, 10))
            tk.Label(box, text=L("Only want to check a mutation or a branch? Use the 'Search the tree' tab.",
                                 "רוצה רק לבדוק מוטציה או ענף? לשונית 'חיפוש בעץ'."), fg=ui_style.BLUE).pack(pady=(0, 8))
            tk.Label(box, text=L("Everything is calculated on your computer. Nothing from your DNA file is sent anywhere.",
                                 "הכל מחושב במחשב שלך. שום מידע מקובץ הדנ״א שלך לא נשלח לשום מקום."),
                     fg=ui_style.GREEN, font=ui_style.BODY_BOLD).pack()
            return
        tk.Label(f_home_in, text=L("Your results", "התוצאות שלך"), font=(ui_style.FONT, 16, "bold"), fg=ui_style.BLUE)\
            .grid(row=0, column=0, columnspan=2, pady=(14, 0))
        y_col, mt_col = (1, 0) if he else (0, 1)  # בעברית הקו האבהי מימין
        home_card(y_col, L("Paternal line · Y-DNA", "הקו האבהי · Y-DNA"), y,
                  None, None, lambda: (notebook.select(f_y), parts["y"].show_details()))
        home_card(mt_col, L("Maternal line · mtDNA", "הקו האימהי · mtDNA"), mt,
                  None, None, lambda: (notebook.select(f_mt), parts["mt"]["details"]()))
        tk.Label(f_home_in, text=L("Estimates only, according to the YFull trees published so far (a newer tree may give a "
                                   "younger branch). See Help for what the result means.",
                                   "הערכה בלבד, לפי העצים של YFull שפורסמו עד עכשיו (בעץ חדש יותר ייתכן ענף צעיר יותר). "
                                   "מה המשמעות של התוצאה: ראה עזרה."), fg=ui_style.MUTED, font=ui_style.SMALL)\
            .grid(row=2, column=0, columnspan=2, pady=(0, 10))

    # ---------- "חיפוש בעץ": לאיזה ענף שייכת מוטציה, האם הוא יהודי, ומה בקובץ שלך ----------
    def build_search():
        box = tk.Frame(f_search_in, padx=16, pady=12)
        box.pack(fill="both", expand=True)
        anchor, justify, side = ("e", "right", "right") if he else ("w", "left", "left")
        tk.Label(box, text=L("Search the tree", "חיפוש בעץ"), font=ui_style.TITLE, fg=ui_style.BLUE).pack(anchor=anchor)
        tk.Label(box, text=L("Which branch does a mutation belong to, is it a Jewish branch, and - if a file is open - "
                             "do you have it. Works without a DNA file too.",
                             "לאיזה ענף שייכת מוטציה, האם זה ענף יהודי, ואם פתוח קובץ – האם יש לך אותה. עובד גם בלי קובץ דנ״א."),
                 fg=ui_style.MUTED, wraplength=900, justify=justify).pack(anchor=anchor, pady=(2, 10))
        row = tk.Frame(box)
        row.pack(anchor=anchor)
        line = tk.StringVar(value="y")
        for value, text in (("y", L("Paternal line (Y-DNA)", "קו אבהי (Y-DNA)")), ("mt", L("Maternal line (mtDNA)", "קו אימהי (mtDNA)"))):
            tk.Radiobutton(row, text=text, variable=line, value=value, command=lambda: line_changed()).pack(side=side, padx=6)
        build = tk.StringVar(value="hg38")
        build_chosen = [False]  # המשתמש בחר hg19/hg38 בעצמו - לא לדרוס לפי הקובץ
        build_box = tk.Frame(row)  # רק לקו האבהי: במיטו יש מערכת מיקומים אחת
        build_box.pack(side=side)
        tk.Label(build_box, text=L("   A position is on:", "   מיקום שמוקלד הוא לפי:"), fg=ui_style.MUTED).pack(side=side, padx=(16, 2))
        for value in ("hg38", "hg19"):
            tk.Radiobutton(build_box, text=value, variable=build, value=value,
                           command=lambda: build_chosen.__setitem__(0, True)).pack(side=side)
        row2 = tk.Frame(box)
        row2.pack(anchor=anchor, pady=(6, 0))
        entry = hebrew_ui.entry(tk.Entry(row2, width=34, font=(ui_style.FONT, 12)), he)
        hebrew_ui.limit_paste(entry, "search", he)
        entry.pack(side=side, padx=4)
        hints = {"y": L("A mutation, a position or a branch, for example: Y3088 · J-FT245638 · J-L283",
                        "מוטציה, מיקום או ענף, למשל: Y3088 · J-FT245638 · J-L283"),
                 "mt": L("A mutation, a position or a branch, for example: T8286C · 16519 · K1a · H1b2a",
                         "מוטציה, מיקום או ענף, למשל: T8286C · 16519 · K1a · H1b2a")}
        hint = tk.Label(box, text=hints["y"], fg=ui_style.MUTED, font=ui_style.SMALL)
        hint.pack(anchor=anchor, padx=4)
        hint_y = tk.Label(box, text=L("Several Y branches separated by commas: their most recent common ancestor",
                                      "כמה ענפי Y מופרדים בפסיק: האב המשותף האחרון שלהם"), fg=ui_style.MUTED, font=ui_style.SMALL)
        hint_y.pack(anchor=anchor, padx=4)

        def line_changed():
            """הדוגמאות וההגדרות לפי הקו שנבחר"""
            hint.config(text=hints[line.get()])
            if line.get() == "y":
                build_box.pack(side=side)
                hint_y.pack(anchor=anchor, padx=4, after=hint)
            else:
                build_box.pack_forget()
                hint_y.pack_forget()
        links = tk.Frame(box)
        frame = tk.Frame(box)
        result = tk.Text(frame, height=22, wrap="none" if he else "word", font=(ui_style.FONT, 11), padx=10, pady=8,
                         relief="flat", highlightthickness=1, highlightbackground="#d5dbe4")
        bar = ttk.Scrollbar(frame, orient="vertical", command=result.yview)
        result.config(yscrollcommand=bar.set, state="disabled")
        hebrew_ui.text_box(result, he)
        for tag, opts in (("head", {"font": (ui_style.FONT, 12, "bold"), "foreground": ui_style.BLUE}),
                          ("good", {"foreground": ui_style.GREEN, "font": ui_style.BODY_BOLD}),
                          ("maybe", {"foreground": ui_style.ORANGE, "font": ui_style.BODY_BOLD}),
                          ("muted", {"foreground": ui_style.MUTED}), ("path", {"elide": True, "foreground": "gray25"}),
                          ("toggle", {"foreground": ui_style.BLUE, "underline": True})):
            result.tag_configure(tag, **opts)
        result.tag_configure("rtl", justify="right")
        result.tag_bind("toggle", "<Button-1>", lambda e: result.tag_configure(
            "path", elide=not result.tag_cget("path", "elide") in ("1", "true", True, 1)))
        result.tag_bind("toggle", "<Enter>", lambda e: result.config(cursor="hand2"))
        result.tag_bind("toggle", "<Leave>", lambda e: result.config(cursor=""))

        def show(text):
            import tkinter.font as tkfont
            import tk_hebrew_fix as htk
            result.config(state="normal")
            result.delete("1.0", "end")
            font = tkfont.Font(font=(ui_style.FONT, 11))
            width = max(300, result.winfo_width() - 40)
            for line in text.split("\n"):
                tags = ("head",) if line.startswith("■") or (not line.startswith(("✓", "?")) and (
                    " מגדירה את הענף " in line or " defines the branch " in line)) else \
                    ("good",) if line.startswith(("✓", "בקובץ שלך: ✓", "In your file: ✓")) else \
                    ("maybe",) if line.startswith(("?", "בקובץ שלך: ✗", "In your file: ✗")) else \
                    ("toggle",) if line.startswith("▸") else ("path",) if line.startswith("  ›") else \
                    ("muted",) if line.startswith("   (") else ()
                parts = htk.wrap_lines(line, font, width) if he else [line]
                htk.text_insert(result, "end", "\n".join(parts) + "\n", tags + (("rtl",) if he else ()))
            result.tag_configure("path", elide=True)
            result.config(state="disabled")

        searching = [False]

        def search(_event=None):
            # חיפוש אחד בכל פעם: לחיצה נוספת (או Enter) בזמן שחיפוש רץ ברקע לא מתחילה חיפוש מקונן
            if searching[0]:
                return
            searching[0] = True
            try:
                _search(_event)
            finally:
                searching[0] = False

        def _search(_event=None):
            import tk_hebrew_fix as htk
            q = htk.entry_get(entry).strip()
            if not q:
                return
            for w in links.winfo_children():
                w.destroy()
            if line.get() == "y":
                if "y" not in parts:
                    return
                y = parts["y"]
                if y.user_loaded and y.last_ref_file_info and not build_chosen[0]:  # ברירת מחדל: הרפרנס של הקובץ
                    build.set("hg19" if "hg19" in str(y.last_ref_file_info.get("ref", "")) else "hg38")
                text, found = (y.mrca_text(q), []) if "," in q else y.search_lookup(q, build.get())
                if "," not in q:  # "שושלות יהודיות": מסגרת נפרדת בתחתית התשובה (נבנית בלשונית שלה)
                    import tab_jewish
                    extra, extra_links = tab_jewish.search_section(q, y)
                    if extra:
                        text += "\n" + "\n".join(extra)
                        found = list(found) + extra_links
            else:
                text, found, jewish = parts["mt"]["search_lookup"](q) if "mt" in parts else ("", [], [])
                if jewish:  # "שושלות יהודיות": מסגרת נפרדת בתחתית התשובה, כמו בקו האבהי
                    text += "\n\n" + "\n".join(["── " + L("Jewish lineages", "שושלות יהודיות") + " ──"] + jewish)
            show(text)
            import webbrowser
            seen = set()
            for label, url in found:
                if url in seen:  # אותו קישור פעם אחת בלבד
                    continue
                seen.add(url)
                # "search:..." - הצעה לחפש שם אחר (למשל כשנראה שנפלה טעות באות), ולא כתובת באינטרנט
                action = (lambda u=url: search_for(u[7:])) if url.startswith("search:") else (lambda u=url: webbrowser.open_new(u))
                tk.Button(links, text=label, command=action).pack(side=side, padx=4)

        def search_for(name):
            entry.delete(0, "end")
            entry.insert(0, name)
            search()

        tk.Button(row2, text=L("Search", "חפש"), command=search, **{**ui_style.PRIMARY_BUTTON, "font": ui_style.BODY_BOLD,
                                                                   "pady": 3}).pack(side=side, padx=4)
        entry.bind("<Return>", search)
        links.pack(anchor=anchor, pady=(12, 4))
        frame.pack(fill="both", expand=True)
        bar.pack(side="right", fill="y")
        result.pack(side="left", fill="both", expand=True)
        f_search.focus_entry = entry

    build_search()
    jewish_tab = []  # הלשונית "שושלות יהודיות" (נבנית אחרי ששני החלקים נטענו)

    def check_updates(force=False):
        """פעם ביום, ברקע: עץ Y, עץ mtDNA, רשימת ענפי הכוהנים והתוכנה. אם יש משהו חדש - שורה אחת בראש החלון"""
        import threading
        import updates
        import mtda_core
        if not force and not updates.due(DATA_DIR):
            return
        if "y" not in parts or not parts["mt"]["is_ready"]() or parts["y"].yfull_tree_data is None:
            root.after(5000, lambda: check_updates(force))
            return
        args = (DATA_DIR, APP_VERSION, parts["y"].yfull_tree_data.version, parts["mt"]["state"]["mtree"].version,
                {"kohanim_leviim.csv": parts["y"]._core.kl_path()})
        box = {}
        threading.Thread(target=lambda: box.update(found=updates.check(*args)), daemon=True).start()

        def done():
            if "found" not in box:
                root.after(500, done)
                return
            show_updates(box["found"], force)
        done()

    def show_updates(found, told=False):
        import updates
        import webbrowser
        side = "right" if he else "left"
        for w in (update_text, update_action, update_close):
            w.pack_forget()
        if found.get("app"):
            update_text.config(text=L(f"A new version of the program is available ({found['app']}).",
                                      f"יש גרסה חדשה של התוכנה ({found['app']})."))
            update_action.config(text=L("To the download page", "לעמוד ההורדה"), command=lambda: webbrowser.open_new(updates.DOWNLOAD_PAGE))
        elif found.get("y") or found.get("mt") or found.get("lists"):
            what = []
            if "kohanim_leviim.csv" in found.get("lists", []):
                what.append(L("Kohen and Levite branches", "ענפי כוהנים ולוויים"))
            if found.get("y"):
                what.append(L("the Y-DNA tree", "עץ ה־Y"))
            if found.get("mt"):
                what.append(L("the mtDNA tree", "עץ ה־mtDNA"))
            update_text.config(text=L("An update is available: ", "יש עדכון: ") + L(" and ", " ו") .join(what))

            def apply():
                update_bar.pack_forget()
                if "kohanim_leviim.csv" in found.get("lists", []):
                    try:
                        updates.download_lists(["kohanim_leviim.csv"], {"kohanim_leviim.csv": parts["y"]._core.yda_dir_path})
                        y = parts["y"]
                        y.kl_rows = y._core.load_kl(y.yfull_tree_data)
                    except Exception as e:
                        messagebox.showerror(L("Update", "עדכון"), str(e), parent=root)
                if found.get("y"):
                    parts["y"].update_required_files()
                if found.get("mt"):
                    parts["mt"]["update_files"]()
            update_action.config(text=L("Update now", "עדכן עכשיו"), command=apply)
        else:
            if told:
                messagebox.showinfo(L("Updates", "עדכונים"), L("Everything is up to date.", "הכל מעודכן."), parent=root)
            return
        update_close.pack(side="left" if he else "right", padx=4)
        update_text.pack(side=side, padx=8, pady=3)
        update_action.pack(side=side, padx=4, pady=2)
        update_bar.pack(fill="x", after=menubar)

    def show_about():
        import help_window
        bin_dir = Path(__file__).resolve().parent / "cram_assets" / "bin"
        text = L(
            f"{DISPLAY_NAME} {APP_VERSION} ({build_kind(L)})\nBy Dr. Simcha-Gershon Bohrer (PhD)\n\n"
            "Finds the branch of the direct paternal line (Y-DNA) and of the direct maternal line (mtDNA) from a DNA file.\n\n"
            "Privacy: everything is calculated on your computer. The program uses the internet only to check once a day "
            "for updates (version numbers and the Kohen and Levite branch list), to download updates when you ask, and - only after "
            "you agree - to download a missing reference sequence for a CRAM file (only its MD5 identifier is sent). "
            "Nothing from your DNA file is sent.\n\n"
            "Data sources:\n"
            "- YTree and MTree © YFull (https://github.com/YFullTeam), licensed under CC BY 4.0 "
            "(https://creativecommons.org/licenses/by/4.0/). The trees are used as published, converted to the program's format.\n"
            "- SNP names and positions: ISOGG YBrowse (https://ybrowse.org), by Thomas Krahn.\n"
            "- Jewish groups: JewishDNA (jewishdna.net) with Avotaynu Online. Kohen and Levite branches: Leveitavotam "
            "(https://sgbmzm.github.io/leveitavotam/).\n"
            "- Mutations that are not on the YFull tree: the merged tree of Open Y (https://ysnp.info), by Michael "
            "Cooley - a merge of the public trees of FTDNA, YFull and TheYTree. The program uses a table built from "
            "its downloadable files (no automatic access to any company's site).\n"
            "- Reference sequences of chrY and mtDNA: UCSC / GRCh37 and GRCh38.\n\n"
            f"Components: samtools and HTSlib (MIT/Expat license; license texts in {bin_dir}), yclade, networkx, tk-hebrew-fix.\n\n"
            "The results are estimates only. Use at your own risk.",
            f"{DISPLAY_NAME} {APP_VERSION} ({build_kind(L)})\nמאת ד\"ר שמחה־גרשון בורר\n\n"
            "התוכנה מוצאת את הענף בקו האבהי הישיר (Y-DNA) ובקו האימהי הישיר (mtDNA) מתוך קובץ דנ״א.\n\n"
            "פרטיות: הכל מחושב במחשב שלך. התוכנה משתמשת באינטרנט רק כדי לבדוק פעם ביום אם יש עדכונים (מספרי גרסה "
            "ורשימת ענפי הכוהנים והלוויים), כדי להוריד עדכון כשתבקש, ורק באישורך – כדי להוריד רצף ייחוס חסר לקובץ CRAM "
            "(נשלח רק המזהה MD5 שלו). שום מידע מקובץ הדנ״א שלך לא נשלח.\n\n"
            "מקורות הנתונים:\n"
            "- העצים YTree ו־MTree © YFull ‏(https://github.com/YFullTeam), ברישיון CC BY 4.0 "
            "(https://creativecommons.org/licenses/by/4.0/). העצים משמשים כפי שפורסמו, אחרי המרה לפורמט של התוכנה.\n"
            "- שמות ומיקומים של מוטציות: ISOGG YBrowse ‏(https://ybrowse.org), של תומאס קראן.\n"
            "- הקבוצות היהודיות: JewishDNA ‏(jewishdna.net) עם Avotaynu Online. ענפי כוהנים ולוויים: לבית אבותם "
            "(https://sgbmzm.github.io/leveitavotam/).\n"
            "- מוטציות שאינן בעץ של YFull: העץ המאוחד של Open Y ‏(https://ysnp.info), של מייקל קולי – מיזוג של "
            "העצים הציבוריים של FTDNA, YFull ו-TheYTree. התוכנה משתמשת בטבלה שנבנית מהקבצים שהוא מפרסם להורדה "
            "(בלי שום גישה אוטומטית לאתר של חברה כלשהי).\n"
            "- רצפי הייחוס של chrY ושל mtDNA: ‏UCSC / GRCh37 ו־GRCh38.\n\n"
            f"רכיבים: samtools ו־HTSlib (רישיון MIT/Expat; נוסח הרישיון בתיקייה {bin_dir}), yclade, networkx, tk-hebrew-fix.\n\n"
            "התוצאות הן הערכה בלבד. השימוש באחריות המשתמש.")
        help_window.show_help(root, he, [("", text)], title=L("About", "אודות"))

    def fill_menus():
        def mt(name):
            return lambda: parts["mt"][name]() if "mt" in parts else None

        def y(func):
            return lambda: getattr(parts["y"], func)() if "y" in parts else None

        def save_bam():
            if keep.get("cram_bam"):
                save_extracted_bam(*keep["cram_bam"], root)
            else:
                messagebox.showinfo("BAM", L("Available after opening a CRAM file.", "זמין אחרי פתיחת קובץ CRAM."), parent=root)

        def clear_sample():
            if status.flow:
                return
            clear_previous_sample()
            status.file_label.config(text=L("Ready. Open a DNA file.", "מוכן. פתח קובץ דנ״א."), fg="dark green")
            status.note(SUPPORTED)
            update_home()
            notebook.select(f_home)

        def check_snp():
            notebook.select(f_search)
            f_search.focus_entry.focus_set()

        def experts():
            notebook.select(f_mt)
            mt("toggle_experts")()

        def typed():
            if status.flow:  # באמצע קריאת קובץ או יישור של רצף
                return
            notebook.select(f_mt)
            mt("manual_input")()

        def typed_y():
            """הקלדת ווריאנטים של Y = קלט חדש: אין בו mtDNA, והתוצאה של mtDNA מהקובץ הקודם נמחקת"""
            if "y" not in parts or status.flow:
                return
            notebook.select(f_y)
            parts["y"].typed_snps(on_typed=lambda: no_data("mt", L(
                "Typed Y-DNA SNPs have only the paternal line, so there is no maternal line.",
                "בווריאנטים של Y-DNA שהוקלדו יש רק את הקו האבהי, ולכן אין בהם את הקו האימהי.")))

        def update_everything():
            """פריט אחד: העצים והקבצים של שני הקווים, ורשימת ענפי הכוהנים מהמאגר"""
            if not messagebox.askyesno(L("Update", "עדכון"), L(
                    "Download again the trees and data files of both lines (internet is needed)?",
                    "להוריד מחדש את העצים ואת קובצי הנתונים של שני הקווים (צריך אינטרנט)?"), parent=root):
                return
            import updates
            try:
                import mtda_core
                targets = {"kohanim_leviim.csv": parts["y"]._core.yda_dir_path}
                updates.download_lists(list(targets), targets)
                if "y" in parts:
                    parts["y"].kl_rows = parts["y"]._core.load_kl(parts["y"].yfull_tree_data)
            except Exception:
                import traceback, ui_parts
                ui_parts.report_failure("update", "Could not download the Kohen and Levite branch list.", "לא הצלחתי להוריד את רשימת ענפי הכוהנים והלוויים.",
                                        traceback.format_exc(), parent=root)
            if "y" in parts:
                parts["y"].update_required_files(ask=False)
            if "mt" in parts:
                parts["mt"]["update_files"](ask=False)

        items = {
            "file": [(L("Open DNA file...", "פתח קובץ דנ״א..."), open_file),
                     (L("Open a file for Y-DNA only...", "פתח קובץ ל־Y-DNA בלבד..."), lambda: separate("y")),
                     (L("Open a file for mtDNA only...", "פתח קובץ ל־mtDNA בלבד..."), lambda: separate("mt")),
                     (L("Type Y-DNA SNPs...", "הקלד ווריאנטים של Y-DNA..."), typed_y),
                     (L("Type mtDNA mutations / paste a sequence...", "הקלד מוטציות mtDNA / הדבק רצף..."), typed),
                     None,
                     (L("Save the Y and MT extracted from CRAM as BAM...", "שמור את Y ו־MT שחולצו מ־CRAM כ־BAM..."), save_bam),
                     (L("Save the Y-DNA branches to TXT...", "שמור את ענפי Y-DNA לקובץ TXT..."), y("save_clades_to_file")),
                     (L("Save the full mtDNA report to TXT...", "שמור דוח mtDNA מלא לקובץ TXT..."), mt("save_report")),
                     (L("Export the mtDNA sequence (FASTA)...", "ייצוא רצף mtDNA ‏(FASTA)..."), mt("save_fasta")),
                     (L("Export mtDNA for Haplogrep (HSD)...", "ייצוא mtDNA ל־Haplogrep ‏(HSD)..."), mt("save_hsd")),
                     None,
                     (L("Clear the sample", "נקה את הדגימה"), clear_sample),
                     (L("Exit", "יציאה"), root.destroy)],
            "tools": [(L("Search the tree (mutation / position / branch)", "חיפוש בעץ (מוטציה / מיקום / ענף)"), check_snp),
                      None,
                      (L("mtDNA candidate branches table (experts)", "טבלת ענפים מועמדים mtDNA (למומחים)"), experts),
                      (L("Y-DNA details (experts)", "פירוט Y-DNA (למומחים)"), lambda: (notebook.select(f_y), y("show_details")())),
                      (L("mtDNA details (experts)", "פירוט mtDNA (למומחים)"), lambda: (notebook.select(f_mt), mt("details")()))],
            "data": [(L("Check for updates", "בדיקת עדכונים"), lambda: check_updates(force=True)),
                     None,
                     (L("Update all trees and files", "עדכון כל העצים והקבצים"), update_everything),
                     None,
                     (L("Open the data folder", "פתיחת תיקיית הנתונים"), lambda: open_path(DATA_DIR)),
                     (L("Slowdown log (to send to the developer)", "יומן האטות (לשליחה למפתח)"), lambda: freeze_log.open_log(root, he)),
                     (L("Error log", "יומן שגיאות"), lambda: open_path(os.path.join(DATA_DIR, "error_log.txt"))
                      if os.path.exists(os.path.join(DATA_DIR, "error_log.txt")) else
                      messagebox.showinfo(L("Error log", "יומן שגיאות"), L("No errors were recorded.", "לא נרשמו שגיאות."), parent=root)),
                     None,
                     ("English" if he else "עברית", switch_language)],
            "help": [(L("Help", "עזרה"), show_help),
                     (L("About", "אודות"), show_about)],
        }
        def tools_labels():  # "הצג" / "הסתר" לפי המצב הנוכחי
            shown = "mt" in parts and parts["mt"]["experts_shown"]()
            menus["tools"].entryconfig(experts_index[0], label=L(
                "Hide the mtDNA candidate branches table" if shown else "Show the mtDNA candidate branches table (experts)",
                "הסתר את טבלת הענפים המועמדים mtDNA" if shown else "הצג טבלת ענפים מועמדים mtDNA (למומחים)"))

        experts_index = [0]
        menus["tools"].configure(postcommand=tools_labels)
        for key, entries in items.items():
            menu = menus[key]
            menu.delete(0, "end")
            for entry in entries:
                if entry is None:
                    menu.add_separator()
                else:
                    menu.add_command(label=entry[0], command=entry[1])
                    if entry[1] is experts:
                        experts_index[0] = menu.index("end")

    def start():
        import tab_mt
        parts["mt"] = tab_mt.run_gui(keep.get("mt"), parent=f_mt_in,
                                     on_result=lambda: None if status.flow else update_home())
        # הקלדה / הדבקה של מוטציות מיטו = קלט חדש: אין בו Y, והתוצאה של Y מהקובץ הקודם נמחקת
        parts["mt"]["state"]["on_typed"] = lambda: no_data("y", L(
            "Typed mutations have only mtDNA, so there is no paternal line.",
            "במוטציות שהוקלדו יש רק mtDNA, ולכן אין בהן את הקו האבהי."))
        fill_menus()
        update_home()
        try:
            import tab_y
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
        tab_y.on_result = lambda: None if status.flow else update_home()
        status.say(L("Loading the Y-DNA tree ...", "טוען את העץ של Y-DNA ..."))
        tab_y.build(parent=f_y_in)
        parts["y"] = tab_y
        import tab_jewish
        jewish_tab.append(tab_jewish.JewishTab(f_jew_in, parts, he))
        # הכנת החיפוש בעץ ברקע (טעינת רשימת המוטציות), כדי שהחיפוש הראשון לא יחכה
        root.after(4000, lambda: threading.Thread(target=tab_y.preload_search_reference, kwargs={"with_back": True},
                                                  daemon=True).start())
        if cram_executable().is_file():  # קריאת BAM של Y מהירה דרך samtools (אותן תוצאות; בלעדיו - בפייתון)
            tab_y._core.SAMTOOLS = str(cram_executable())
        fill_menus()
        root.after(1500, update_home)
        root.after(8000, check_updates)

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
            def restore():
                if keep.get("y_path") == restored_path and not status.flow:
                    tab_y.load_user_dna_file(restored_path)
                    update_home()
            root.after(300, restore)

    root.after(50, start)
    root.mainloop()


if __name__ == "__main__":
    main()
