# mt-dna-analyzer
# תוכנה לניתוח דנ"א מיטוכונדריאלי (mtDNA) ומציאת ההפלוגרופ המתאים בעץ MTree של YFull
# הפרויקט מאוחסן כאן: https://github.com/sgbmzm/y-mt-dna-analyzer
#
# הקובץ הזה הוא רק הממשק הגרפי (tkinter) של חלק ה-mtDNA. כל הלוגיקה נמצאת בקובץ mtda_core.py.
# אפשר להריץ אותו לבד (mt-dna-analyzer.py) או בתוך התוכנה המשולבת (y-mt-dna-analyzer.py).

import os
import re
import sys
import platform
import subprocess
import traceback
import webbrowser
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from mtda_core import *  # noqa: F401,F403 - כל הלוגיקה
except ImportError:
    _msg = ("The file mtda_core.py is missing.\n\n"
            "The mtDNA part needs mtda_gui.py (the window) and mtda_core.py (the logic) in the same folder.\n"
            "The program is run from y-mt-dna-analyzer.py.\n\n"
            "Download them from https://github.com/sgbmzm/y-mt-dna-analyzer")
    try:
        import tkinter as _tk
        from tkinter import messagebox as _mb
        _r = _tk.Tk(); _r.withdraw(); _mb.showerror("mt-dna-analyzer", _msg)
    except Exception:
        print(_msg)
    sys.exit(1)


######################################################################################################
                    # הממשק הגרפי
######################################################################################################

import app_lang  # noqa: E402
import hebrew_ui  # noqa: E402
import tk_hebrew_fix as htk  # noqa: E402
import help_window  # noqa: E402
SETTINGS_FILE = app_lang.SETTINGS_FILE


def load_settings():
    try:
        import json
        with open(os.path.join(mtda_dir_path, SETTINGS_FILE), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(settings):
    try:
        import json
        os.makedirs(mtda_dir_path, exist_ok=True)
        with open(os.path.join(mtda_dir_path, SETTINGS_FILE), "w", encoding="utf-8") as f:
            json.dump(settings, f)
    except Exception:
        pass


def run_gui(state=None, parent=None, on_lang=None, on_result=None):
    """
    parent=None: חלון עצמאי. אחרת - נבנה בתוך parent (מסגרת בתוכנה המשולבת), ומחזיר פונקציות לשימוש מבחוץ
    """
    import tkinter as tk
    import progress_bar
    from tkinter import filedialog, messagebox, ttk
    import mtda_core as _core
    settings = load_settings()
    _core.LANG = settings.get("lang", "en")  # ברירת המחדל: אנגלית
    he = _core.LANG == "he"

    def L(en, he_txt):
        """טקסט בשפה הנוכחית (רגיל - התצוגה עצמה מטופלת ב-hebrew_ui / tk_hebrew_fix)"""
        return he_txt if he else en

    standalone = parent is None
    if standalone:
        root = tk.Tk()
        if state is None and not app_lang.accept_terms(root):
            return None
        root.title(f"{APP_NAME} {APP_VERSION} (mtDNA) | by Dr. simcha-gershon Bohrer (PhD.)")
        # גודל החלון: 1100x760, אבל לא יותר מהמסך (במסכים קטנים, למשל מחשב נייד או Mac עם מסך 1024)
        _w = min(1100, root.winfo_screenwidth() - 40)
        _h = min(760, root.winfo_screenheight() - 90)
        root.geometry(f"{_w}x{_h}+10+10")
    else:
        root = parent

    g = state or {"rcrs": None, "mtree": None, "sample": None, "results": [], "selected": None, "pop": None, "file_text": None}

    # ---------- פונקציות ----------
    def set_status(text, color="black"):
        # בחלון המשותף: ההודעה בפס ההתקדמות שבראש החלון (מקום אחד לכל ההודעות). כחול = עבודה שרצה
        if progress_bar.active():
            if color == "blue":
                progress_bar.say(text)
            elif color == "red":
                progress_bar.fail(text, "mt")
            else:  # סוף עבודה: השורה למעלה מראה את התוצאות הנוכחיות
                progress_bar.idle()
        else:
            status_label.config(text=text, fg=color)
        root.update()

    def set_box(box, text):
        """text: מחרוזת, או רשימה של (טקסט, סגנון) להדגשה.
        עברית: השבירה לשורות נעשית בקוד (insert_rtl) וכל שורה עוברת דרך tk_hebrew_fix, כי שבירה של Tk עצמו
        הופכת את סדר השורות. בלשוניות התקציר והאוכלוסיות כל הטקסט מיושר לימין, ובשאר - שורות עם עברית"""
        if isinstance(text, str):
            # הדגשת שורות חשובות ברשימות
            text = [(x + ("\n" if i < len(text.split("\n")) - 1 else ""),
                     "warn" if x.startswith("!!!") else "caution_b" if x.startswith("!!") else
                     "good_b" if x.startswith(HEAD) else None)
                    for i, x in enumerate(text.split("\n"))]
        box.config(state="normal")
        box.delete("1.0", "end")
        if he:
            rtl_segments[box] = text
            insert_rtl(box, text)
        else:
            for chunk, tag in text:
                htk.text_insert(box, "end", chunk, (tag,) if tag else ())
        box.config(state="disabled")

    rtl_segments = {}
    fonts_cache = {}  # גופן -> (Font, מילון רוחב של כל תו). מדידה של כל תו פעם אחת במקום מדידת השורה אחרי כל מילה
                      # (בווינדוס כל מדידה איטית, ובקובץ עם הרבה שורות התוכנה "קפאה" לכמה שניות)

    def font_of(spec):
        import tkinter.font as tkfont
        key = str(spec)
        if key not in fonts_cache:
            fonts_cache[key] = (tkfont.Font(font=spec), {})
        return fonts_cache[key]

    def text_width(fw, text):
        """רוחב הטקסט בפיקסלים: סכום הרוחב של כל תו (כל תו נמדד פעם אחת בלבד)"""
        font, widths = fw
        total = 0
        for ch in text:
            w = widths.get(ch)
            if w is None:
                w = widths[ch] = font.measure(ch)
            total += w
        return total

    def insert_rtl(box, segs):
        all_rtl = box in (summary_box, pop_box, own_box)
        width = max(200, box.winfo_width() - 40)
        base = font_of(box.cget("font"))
        lines = [[]]  # כל שורה: רשימה של (טקסט, סגנון)
        for chunk, tag in segs:
            for i, part in enumerate(chunk.split("\n")):
                if i:
                    lines.append([])
                if part:
                    lines[-1].append((part, tag))
        for n, parts in enumerate(lines):
            line = "".join(p for p, _ in parts)
            tag = max(parts, key=lambda x: len(x[0]))[1] if parts else None
            f = box.tag_cget(tag, "font") if tag else ""
            font = font_of(f) if f else base
            rtl = ("rtl",) if all_rtl or htk.has_hebrew(line) else ()
            if len(parts) > 1 and (rtl or text_width(font, line) > width or not htk.line_fits(line)):
                parts = [(line, tag)]  # חלקים בסגנונות שונים באותה שורה עברית לא יוצגו בסדר הנכון - שורה אחת בסגנון אחד
            end = "\n" if n < len(lines) - 1 else ""
            if len(parts) > 1:
                for p, t in parts:
                    htk.text_insert(box, "end", p, (t,) if t else ())
                box.insert("end", end)
                continue
            out, cur, cur_w = [], "", 0
            space = text_width(font, " ")  # רוחב רווח אחד
            for word in line.split(" "):
                w = text_width(font, word)
                test = (cur + " " + word) if cur else word
                test_w = (cur_w + space + w) if cur else w
                # גם שורה צרה נשברת אם היא ארוכה מדי לציור בבת אחת (ווינדוס: עד 200 בתים - htk.line_fits)
                if cur and (test_w > width or not htk.line_fits(test)):
                    out.append(cur)
                    cur = "   " + word if line.startswith(" ") else word
                    cur_w = text_width(font, cur)
                else:
                    cur, cur_w = test, test_w
            out.append(cur)
            htk.text_insert(box, "end", "\n".join(out) + end, ((tag,) if tag else ()) + rtl)

    def rerender_rtl(box):
        if box in rtl_segments and box.winfo_width() != getattr(box, "_last_w", 0):
            box._last_w = box.winfo_width()
            y = box.yview()[0]
            box.config(state="normal")
            box.delete("1.0", "end")
            insert_rtl(box, rtl_segments[box])
            box.config(state="disabled")
            box.yview_moveto(y)

    def setup_tags(box, base_font):
        family, size = base_font
        box.tag_configure("title", font=(family, size + 8, "bold"), foreground="dark green")
        box.tag_configure("maybe", font=(family, size, "bold"), foreground="dark orange")
        box.tag_configure("warn", font=(family, size, "bold"), foreground="red")
        box.tag_configure("caution", foreground="#c05800")
        box.tag_configure("caution_b", font=(family, size, "bold"), foreground="#c05800")
        box.tag_configure("head", font=(family, size, "bold", "underline"))
        box.tag_configure("good", foreground="dark green")
        box.tag_configure("good_b", font=(family, size, "bold"), foreground="dark green")
        box.tag_configure("hint", font=(family, size, "bold"), foreground="#1f4fa0")
        box.tag_configure("rtl", justify="right")

    capture = []

    def show_text(text):
        if capture:
            capture[-1].append(text)
            return
        set_box(details, text)
        notebook.select(f_details)

    def search_text(q):
        """לשונית "חיפוש בעץ": הטקסט של החיפוש, בלי לשנות את התוצאה או את הלשונית"""
        selected = g.get("selected")
        capture.append([])
        try:
            check_search(q)
        finally:
            found = capture.pop()
            g["selected"] = selected
        return "\n".join(found)

    def load_required(ask=True):
        files_dir = find_required_files_dir()
        if not files_dir:
            if ask and messagebox.askyesno(L("Required files", "קבצים דרושים"), L("The software is missing the required files.\nWould you like to download them now?",
                                                                                   "חסרים לתוכנה הקבצים הדרושים.\nלהוריד אותם עכשיו?")):
                update_required_files(restart=False)
                files_dir = find_required_files_dir()
        if not files_dir:
            set_status(L("!!! Required files are missing - connect to the internet and download them from the menu !!!",
                         "!!! חסרים קבצים דרושים - התחבר לאינטרנט והורד אותם מהתפריט !!!"), "red")
            return
        set_status(L("Loading the YFull MTree ...", "טוען את העץ של YFull ..."), "blue")
        try:
            g["rcrs"], g["mtree"] = load_base_data(files_dir)
            g["files_dir"] = files_dir
            g["pop"] = load_population_summary(files_dir, g["mtree"])
        except Exception:
            messagebox.showerror(L("Error", "שגיאה"), traceback.format_exc())
            set_status(L("Failed loading the required files", "טעינת הקבצים הדרושים נכשלה"), "red")
            return
        show_tree_label()
        # בדיקה ברשת אם יש עץ חדש יותר: ברקע (בלי זה החלון נתקע כמה שניות בפתיחה, ויותר כשהרשת איטית)
        import threading
        found = {}

        def check():
            found["latest"] = get_latest_mtree_version()

        def wait(n=0):
            if "latest" in found:
                if found["latest"]:
                    try:
                        show_tree_label(found["latest"])
                    except tk.TclError:
                        pass
            elif n < 300:
                root.after(100, lambda: wait(n + 1))
        threading.Thread(target=check, daemon=True).start()
        root.after(100, wait)
        set_status(L("Ready. Choose a DNA file, or type mutations manually.", "מוכן. בחר קובץ DNA, או הקלד מוטציות."), "green")

    def show_tree_label(latest=None):
        version = g["mtree"].version
        mark = "" if not latest or latest == version else L(f"   (newer tree on YFull: {latest} - update from the menu)",
                                                            f"   (יש עץ חדש יותר ב-YFull: {latest} - עדכן מהתפריט)")
        tree_label.config(text=L(f"YFull MTree version: {version}  |  {len(g['mtree'].names):,} branches{mark}",
                                 f"גרסת העץ של YFull: {version}  |  {len(g['mtree'].names):,} ענפים{mark}"))

    def update_required_files(restart=True):
        if not messagebox.askyesno(L("Download Files", "הורדת קבצים"), L("Download / update the required files (rCRS + YFull MTree)?",
                                                                         "להוריד / לעדכן את הקבצים הדרושים (rCRS + העץ של YFull)?")):
            return
        pb = ttk.Progressbar(top, length=200, maximum=len(REQUIRED_FILES))
        pb.pack(side="left", padx=5)

        def prog(i, n):
            pb["value"] = i
            root.update()

        failed = download_required_files(prog)
        pb.destroy()
        if failed:
            messagebox.showerror(L("Download failed", "ההורדה נכשלה"), L("Failed to download the YFull MTree:\n\n", "הורדת העץ של YFull נכשלה:\n\n") + "\n".join(failed) +
                                 L("\n\nCheck the internet connection (a filter such as NetFree may block raw.githubusercontent.com).",
                                   "\n\nבדוק את החיבור לאינטרנט (סינון כמו נטפרי עלול לחסום את raw.githubusercontent.com)."))
        else:
            messagebox.showinfo(L("Download complete", "ההורדה הסתיימה"), L("All files were downloaded successfully.", "כל הקבצים הורדו בהצלחה."))
            if restart:
                load_required(ask=False)
                if g["sample"]:
                    calculate()

    def choose_file():
        if not g["mtree"]:
            messagebox.showerror(L("Error", "שגיאה"), L("The required files are not loaded", "הקבצים הדרושים לא נטענו"))
            return
        paths = filedialog.askopenfilenames(
            title=L("Choose a DNA file (several AB1 files of the same Sanger test can be chosen together)",
                    "בחר קובץ DNA (אפשר לבחור יחד כמה קבצי AB1 של אותה בדיקת סנגר)"),
            filetypes=[(L("DNA files", "קבצי DNA"), "*.bam *.vcf *.gz *.txt *.csv *.zip *.fasta *.fa *.fas *.ab1 *.abi *.seq"), (L("All files", "כל הקבצים"), "*.*")])
        if paths:
            import zip_open
            paths = zip_open.resolve(list(paths), root, he)  # zip עם סנגר / FASTA / BAM: הקבצים שבתוכו
            if paths:
                open_paths(paths)

    def open_paths(paths, vcf_cov=None, display=None):
        """פתיחת קובץ (או כמה קבצי AB1). vcf_cov: full / listed - אם כבר ידוע, בלי לשאול"""
        g["result_name"] = None
        if not g["mtree"]:
            return
        if len(paths) > 1 and not all(Path(x).suffix.lower() in (".ab1", ".abi") for x in paths):
            messagebox.showerror(L("Error", "שגיאה"), L("Several files can be chosen together only if they are all AB1 files (Sanger) of the same test",
                                                    "אפשר לבחור כמה קבצים יחד רק אם כולם קבצי AB1 (סנגר) של אותה בדיקה"))
            return
        path = paths[0] if len(paths) == 1 else paths
        names = display or ", ".join(Path(x).name for x in paths)
        clear_display()  # קודם כל מנקים את התוצאות הקודמות, ורק אחר כך קוראים את הקובץ החדש
        g["source_name"] = names
        set_status(L(f"Reading {names} ...", f"קורא את {names} ..."), "blue")
        if vcf_cov is None and isinstance(path, str) and re.search(r"\.vcf(\.gz)?$", path, re.I):
            vcf_cov = "full"
            if not messagebox.askyesno(L("VCF file", "קובץ VCF"), L("Is this VCF from a FULL mitochondrial sequence (whole genome / full mtDNA test)?\n\n"
                                                   "Yes = every position that is not in the file is like the reference (rCRS)\n"
                                                   "No = only the positions in the file are known",
                                                   "האם קובץ ה-VCF הזה הוא מרצף מיטוכונדריאלי מלא (גנום שלם / בדיקת mtDNA מלאה)?\n\n"
                                                   "כן = כל מיקום שלא מופיע בקובץ זהה לרפרנס (rCRS)\n"
                                                   "לא = ידועים רק המיקומים שבקובץ")):
                vcf_cov = "listed"
        vcf_cov = vcf_cov or "full"
        try:
            sample = load_sample(path, g["rcrs"], progress=lambda t: set_status(t, "blue"), mtree=g["mtree"], vcf_coverage=vcf_cov)
        except Exception as e:
            print(traceback.format_exc())
            messagebox.showerror(L("Error reading file", "שגיאה בקריאת הקובץ"), str(e))
            set_status(L("Failed reading the file", "קריאת הקובץ נכשלה"), "red")
            return
        g["sample"] = sample
        g["file_text"] = L(f"File: {names}   |   Sample: {sample.name}", f"קובץ: {names}   |   דגימה: {sample.name}")
        file_label.config(text=g["file_text"], fg="green")
        calculate()

    def manual_input():
        if not g["mtree"]:
            messagebox.showerror(L("Error", "שגיאה"), L("The required files are not loaded", "הקבצים הדרושים לא נטענו"))
            return
        win = tk.Toplevel(root)
        win.title(L("Type mutations, or paste a sequence", "הקלדת מוטציות, או הדבקת רצף"))
        tk.Label(win, justify="right" if he else "left", text=L(
            "Mutations relative to rCRS, for example:  73G 263G 750G 1438G 4769G 8860G 15326G 16519C\n"
            "or paste a DNA sequence (for example a Sanger read). Its place and direction are found automatically\n"
            "(also reverse and circular). Without quality data, every base of a pasted sequence is used.",
            "מוטציות ביחס ל-rCRS, לדוגמה:  73G 263G 750G 1438G 4769G 8860G 15326G 16519C\n"
            "או הדבק רצף DNA (למשל קריאת סנגר). המיקום והכיוון שלו נמצאים אוטומטית\n"
            "(גם הפוך ומעגלי). בלי נתוני איכות, כל בסיס ברצף המודבק נלקח בחשבון.")).pack(padx=10, pady=5)
        t = tk.Text(win, width=90, height=8, wrap="word")
        t.pack(padx=10, pady=5)
        try:
            t.insert("1.0", root.clipboard_get() if re.search(r"\d{2,5}[ACGT]", root.clipboard_get()) else "")
        except Exception:
            pass

        # מה נבדק: הרשימה עצמה לא אומרת את זה, וזה משנה מאוד את התוצאה
        cov = tk.LabelFrame(win, text=L("What was tested? (for a list of mutations - this changes the result a lot)",
                                        "מה נבדק? (לרשימת מוטציות - זה משנה מאוד את התוצאה)"))
        cov.pack(fill="x", padx=10, pady=5)
        mode = tk.StringVar(value="listed")
        tk.Radiobutton(cov, text=L("Only the positions in my list (everything else is unknown)  - the safe choice",
                                   "רק המיקומים שברשימה שלי (כל השאר לא ידוע)  - הבחירה הבטוחה"),
                       variable=mode, value="listed").pack(anchor="e" if he else "w")
        tk.Radiobutton(cov, text=L("The FULL mitochondrial sequence (every position not in the list is like rCRS)",
                                   "רצף מיטוכונדריאלי מלא (כל מיקום שלא ברשימה זהה ל-rCRS)"),
                       variable=mode, value="full").pack(anchor="e" if he else "w")
        row_r = tk.Frame(cov)
        row_r.pack(anchor="w", fill="x")
        tk.Radiobutton(row_r, text=L("These ranges (inside them, positions not in the list are like rCRS):",
                                     "הטווחים האלה (בתוכם, מיקום שלא ברשימה זהה ל-rCRS):"),
                       variable=mode, value="ranges").pack(side="left")
        ranges_entry = hebrew_ui.entry(tk.Entry(row_r, width=24), he)
        ranges_entry.pack(side="left", padx=4)
        presets = tk.Frame(cov)
        presets.pack(anchor="w", padx=24, pady=2)

        def preset(name):
            ranges_entry.delete(0, "end")
            ranges_entry.insert(0, COVERAGE_PRESETS[name])
            mode.set("ranges")

        for name in COVERAGE_PRESETS:
            tk.Button(presets, text=name, command=lambda n=name: preset(n)).pack(side="left", padx=2)

        def ok():
            text = t.get("1.0", "end")
            coverage = mode.get() if mode.get() != "ranges" else htk.entry_get(ranges_entry)
            win.destroy()
            clear_display()  # קודם כל מנקים את התוצאות הקודמות
            try:
                if looks_like_sequence(text):
                    seq = re.sub(r"[\s-]+", "", text).upper()
                    sample = process_sanger([("pasted sequence", seq, [40] * len(seq))], g["rcrs"], "pasted", source="pasted sequence")
                    label = L("Pasted sequence", "רצף מודבק")
                else:
                    sample = parse_mutation_list(text, g["rcrs"], coverage=coverage)
                    label = L("Manual mutation list (", "רשימת מוטציות ידנית (") + {
                        "listed": L("only the listed positions were tested", "נבדקו רק המיקומים שברשימה"),
                        "full": L("full sequence", "רצף מלא")}.get(coverage, L(f"tested: {coverage}", f"נבדק: {coverage}")) + ")"
            except Exception as e:
                messagebox.showerror(L("Error", "שגיאה"), str(e))
                return
            g["sample"] = sample
            g["file_text"] = label
            g["source_name"] = L("pasted sequence", "רצף שהודבק") if looks_like_sequence(text) else L("typed mutations", "מוטציות שהוקלדו")
            file_label.config(text=label, fg="green")
            calculate()

        tk.Button(win, text=L("Find haplogroup", "מצא הפלוגרופ"), command=ok).pack(pady=5)

    def clear_display():
        """ניקוי כל התוצאות של הדגימה הקודמת מהמסך (לפני טעינת דגימה חדשה)"""
        g["sample"], g["results"], g["selected"], g["file_text"] = None, [], None, None
        g["home"] = {}
        progress_bar.clear_result("mt")  # השורה שבראש החלון: אין יותר תוצאה של הקו האימהי
        rtl_segments.clear()
        file_label.config(text=L("No DNA file loaded", "לא נטען קובץ DNA"), fg="red")
        range_label.config(text="")
        result_tree.delete(*result_tree.get_children())
        for box in (summary_box, details, muts_box, pop_box, own_box):
            set_box(box, "")
        result_var.set("")
        maybe_var.set("")
        for b in result_buttons:
            b.pack_forget()
        root.update()

    def unload():
        clear_display()
        progress_bar.clear_result("mt", L("none (cleared)", "אין (נוקה)"))
        set_status(L("Ready.", "מוכן."), "green")

    def calculate():
        sample, mtree = g["sample"], g["mtree"]
        range_label.config(text=tested_range_text(sample) if sample else "")
        set_status(L("Calculating haplogroup ...", "מחשב הפלוגרופ ..."), "blue")
        g["results"] = score_tree(mtree, sample, top_n=15)
        result_tree.delete(*result_tree.get_children())
        for i, r in enumerate(g["results"]):
            result_tree.insert("", "end", iid=str(i), values=(i + 1, r["name"], f"{r['score']:.4f}", f"{r['found']}/{r['expected']}"))
        if g["results"]:
            best = g["results"][0]["name"]
            safe = g["results"].safe["name"] if g["results"].safe else best
            sf = g["results"].safe or {}
            set_box(summary_box, plain_summary_segments(mtree, sample, g["results"], include_groups=False, include_title=False))
            root.update()  # לצייר את החלון בין השלבים (בלי זה בווינדוס החלון נהיה שחור עד סוף החישוב)
            notebook.select(f_summary)
            lvl_en = sf.get("level", "possible")
            lvl_he = "סביר מאוד" if lvl_en == "very likely" else "אפשרי"
            pct = percent_text(sf.get("p_best", 0))
            shown = deeper_shown(g["results"])  # ענף אפשרי עם סיכוי נמוך לא מוצג (כמעט ניחוש)
            extra_en = "" if not shown else f"   ({lvl_en}: {best}, {pct})"
            extra_he = "" if not shown else f"   ({lvl_he}: {best}, {pct})"
            set_status(L(f"Haplogroup: {safe}{extra_en}", f"הפלוגרופ: {safe}{extra_he}"), "green")
            g["result_name"] = safe  # לשורת הסיכום בפס ההתקדמות
            progress_bar.set_result("mt", safe, g.get("source_name", ""))
            # התוצאה הגדולה היא תמיד הענף הוודאי. ענף עמוק יותר שאינו ודאי מוצג קטן ובסימן שאלה
            result_var.set(safe)
            show_result_buttons()
            note = broad_note(mtree, sample, g["results"])
            maybe_text = (L(note, note) if note else "" if not shown else
                          L(f"{'Probably' if lvl_en == 'very likely' else 'Maybe'} also a younger branch: {best} (likelihood {pct})",
                            f"{'כנראה' if lvl_en == 'very likely' else 'אולי'} גם ענף צעיר יותר: {best} (סבירות {pct})"))
            maybe_var.set(maybe_text)
            g["home"] = {"name": safe, "text": maybe_text, "quality": _core.sample_quality(sample)}
            set_box(muts_box, mutations_text(sample))
            if g["pop"]:
                set_box(pop_box, population_segments(mtree, sample, g["results"], g["pop"]))
            else:
                set_box(pop_box, L("The population summary is not available.\n\n", "סיכום האוכלוסיות לא זמין.\n\n") + _core.POPULATION_LOAD_ERROR)
            root.update()
            set_status(L("Comparing your sequence with the database (tab 'Your sequence') ...",
                         "משווה את הרצף שלך למאגר (לשונית 'הרצף שלך') ..."), "blue")
            try:
                import ui_wait  # ההשוואה למאגר ארוכה (בעיקר בפעם הראשונה): בתהליך צדדי, והחלון ממשיך להתעדכן
                set_box(own_box, ui_wait.run(root, private_segments, sample, g.get("files_dir")))
            except Exception as e:
                set_box(own_box, str(e))
            set_status(L(f"Haplogroup: {safe}", f"הפלוגרופ: {safe}"), "green")
            if on_result:
                on_result()
            g["selected"] = None  # רק לחיצה של המשתמש על שורה ברשימה קובעת ענף לקישורים
            result_tree.selection_set("0")
        else:
            g["result_name"] = None
            set_status(L("No result", "אין תוצאה"), "red")

    def on_select(_event=None):
        sel = result_tree.selection()
        if not sel or not g["sample"]:
            return
        r = g["results"][int(sel[0])]
        src = g["sample"].source
        src = L(src, {"manual mutation list": "רשימת מוטציות ידנית", "pasted sequence": "רצף מודבק",
                      "partial sequence": "רצף חלקי", "ab1": "סנגר (AB1)", "raw": "קובץ DNA גולמי"}.get(src, src))
        header = [HEAD + L("The file", "הקובץ"), L("Sample: ", "דגימה: ") + f"{g['sample'].name}  ({src})"] + \
            notes_lines(g["sample"]) + ["", HEAD + L("Result", "התוצאה"), safe_text(g["results"]), ""]
        text = "\n".join(header) + "\n" + node_details(g["mtree"], g["sample"], r["idx"])
        set_box(details, text)
        if int(sel[0]) != 0:  # בחירה של ענף אחר מהרשימה - מעבר ללשונית הפירוט
            notebook.select(f_details)

    def check_search(q=None):
        q = (q or htk.entry_get(entry_search)).strip()
        if not q or not g["mtree"]:
            return
        mtree = g["mtree"]
        if q.isdigit() and 1 <= int(q) <= 16569:
            show_text(position_details(mtree, g["sample"], int(q)))
            return
        idx = mtree.find(q)
        if idx is None:
            # חיפוש מוטציה בשמה, למשל A12720G
            hits = [(mtree.names[i], m.raw) for i in range(len(mtree.names)) for m in mtree.muts[i] if m.raw.upper() == q.upper()]
            if hits:
                show_text(L(f"Mutation {q} is on these branches:", f"המוטציה {q} נמצאת בענפים האלה:") + "\n" +
                          "\n".join(f"  {n}: {r}" for n, r in hits))
            else:
                show_text(L(f"'{q}' was not found (type a haplogroup name, a position, or a mutation like A12720G)",
                            f"'{q}' לא נמצא (אפשר להקליד שם של הפלוגרופ, מיקום, או מוטציה כמו A12720G)"))
            return
        g["selected"] = idx
        if g["sample"]:
            show_text(node_details(mtree, g["sample"], idx))
        else:
            exp = mtree.expected_state(idx, g["rcrs"])
            lines = [L("Haplogroup: ", "הפלוגרופ: ") + mtree.names[idx],
                     L("Path: ", "מסלול: ") + " > ".join(mtree.names[n] for n in mtree.path(idx)), ""]
            for n in mtree.path(idx)[1:]:
                lines.append(f"{mtree.names[n]:<16} " + ", ".join(m.raw for m in mtree.muts[n]))
            lines.append("")
            lines.append(L("Expected mutations relative to rCRS: ", "המוטציות הצפויות ביחס ל-rCRS: ") + " ".join(f"{p}{b}" for p, b in sorted(exp.items())))
            show_text("\n".join(lines))

    def paste():
        try:
            entry_search.delete(0, "end")
            entry_search.insert(0, root.clipboard_get().strip())
        except Exception:
            pass

    def save_report():
        if not g["sample"]:
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=f"{g['sample'].name}_mtDNA.txt")
        if path:
            Path(path).write_text(full_report(g["mtree"], g["sample"], g["results"]) + "\n", encoding="utf-8")

    def save_fasta():
        if not g["sample"]:
            return
        path = filedialog.asksaveasfilename(defaultextension=".fasta", initialfile=f"{g['sample'].name}_mtDNA.fasta")
        if path:
            Path(path).write_text(g["sample"].consensus_fasta(), encoding="utf-8")

    def save_hsd():
        if not g["sample"]:
            return
        path = filedialog.asksaveasfilename(defaultextension=".hsd", initialfile=f"{g['sample'].name}_mtDNA.hsd")
        if path:
            hg = g["results"][0]["name"] if g["results"] else "?"
            Path(path).write_text(hsd_line(g["sample"], hg), encoding="utf-8")

    def link_targets():
        """
        איזה ענף לפתוח באתר: אם המשתמש בחר בעצמו ענף (ברשימה או בחיפוש) - אותו.
        אחרת - הענף הוודאי, ואם יש ענף עמוק יותר שאינו ודאי שואלים אם לפתוח גם אותו
        """
        if g["selected"] is not None:
            return [g["selected"]]
        if not g["results"]:
            return []
        best = g["results"][0]["idx"]
        safe = g["results"].safe["idx"] if g["results"].safe else best
        targets = [safe]
        if best != safe and messagebox.askyesno(
                L("Open branch", "פתיחת ענף"), L(f"Opening the confirmed branch: {g['mtree'].names[safe]}\n\n"
                                                 f"Open also the possible (NOT confirmed) branch {g['mtree'].names[best]} ?",
                                                 f"נפתח הענף הוודאי: {g['mtree'].names[safe]}\n\n"
                                                 f"לפתוח גם את הענף האפשרי (שאינו ודאי) {g['mtree'].names[best]} ?")):
            targets.append(best)
        return targets

    def open_yfull():
        for idx in link_targets():
            webbrowser.open_new(yfull_mtree_link(g["mtree"].names[idx]))

    def open_ftdna():
        opened = set()
        for idx in link_targets():
            name, link = ftdna_branch(g["mtree"], idx)
            if not link or link in opened:
                continue
            opened.add(link)
            if name != g["mtree"].names[idx]:
                messagebox.showinfo("FTDNA", L(f"'{g['mtree'].names[idx]}' is a YFull name that does not exist in the FTDNA tree.\n"
                                               f"Opening the nearest branch with a classic name: {name}",
                                               f"'{g['mtree'].names[idx]}' הוא שם של YFull שלא קיים בעץ של FTDNA.\n"
                                               f"נפתח הענף הקרוב ביותר עם שם רגיל: {name}"))
            webbrowser.open_new(link)

    def open_dir():
        if is_windows:
            os.startfile(mtda_dir_path)
        else:
            subprocess.run(["open" if platform.system() == "Darwin" else "xdg-open", mtda_dir_path])

    # ---------- בניית החלון ----------
    top = tk.Frame(root)
    if standalone:  # בתוכנה המשולבת כל הפעולות בתפריטים שבראש החלון
        top.pack(fill="x", padx=8, pady=6)
    if standalone:  # בתוכנה המשולבת הקובץ נפתח מהכפתור שבראש החלון
        tk.Button(top, text=L("Choose DNA File\nbam / vcf / txt / zip / fasta / ab1", "בחר קובץ DNA\nbam / vcf / txt / zip / fasta / ab1"),
                  command=choose_file).pack(side="left", padx=4)
    tk.Button(top, text=L("Type mutations /\npaste sequence", "הקלד מוטציות /\nהדבק רצף"), command=manual_input).pack(side="left", padx=4)
    tk.Button(top, text=L("unload", "נקה"), command=unload).pack(side="left", padx=4)

    def switch_language():
        settings["lang"] = "en" if he else "he"
        save_settings(settings)
        if on_lang:  # בתוכנה המשולבת: שני החלקים מוחלפים יחד
            on_lang()
        elif standalone:
            root.destroy()
            run_gui(g)  # החלון נפתח מחדש בשפה החדשה, עם אותה דגימה
        else:
            for w in root.winfo_children():
                w.destroy()
            api.update(run_gui(g, parent=root, on_lang=on_lang))  # נבנה מחדש באותה מסגרת

    mb = tk.Menubutton(top, text=L("Menu: Info & Options", "תפריט: מידע ואפשרויות"), relief="raised", bg="gray87")
    mb.menu = tk.Menu(mb, tearoff=0)
    mb["menu"] = mb.menu
    if standalone:  # בתוכנה המשולבת החלפת השפה רק בכפתור שבראש החלון
        mb.menu.add_command(label="עברית / English", command=switch_language)
        mb.menu.add_separator()
    mb.menu.add_command(label=L("Save full report to TXT", "שמירת דוח מלא לקובץ TXT"), command=save_report)
    mb.menu.add_command(label=L("Export consensus FASTA (rCRS coordinates)", "ייצוא רצף FASTA (קואורדינטות rCRS)"), command=save_fasta)
    mb.menu.add_command(label=L("Export Haplogrep HSD", "ייצוא Haplogrep HSD"), command=save_hsd)
    mb.menu.add_separator()
    def edit_groups():
        path = os.path.join(mtda_dir_path, MB_GROUPS_FILE)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(MB_GROUPS_DEFAULT)
        messagebox.showinfo(L("Jewish groups file", "קובץ הקבוצות היהודיות"), L(
            f"The list of the Jewish mtDNA groups is in this file:\n{path}\n\n"
            "You can edit it (columns separated by ;). Delete the file to return to the built-in list.\n"
            f"Source: {MB_GROUPS_URL}",
            f"רשימת הקבוצות היהודיות נמצאת בקובץ הזה:\n{path}\n\n"
            "אפשר לערוך אותו (העמודות מופרדות ב-;). מחיקת הקובץ מחזירה את הרשימה המובנית.\n"
            f"מקור: {MB_GROUPS_URL}"))
        open_dir()

    mb.menu.add_command(label=L("Open mtda dir", "פתיחת תיקיית הנתונים"), command=open_dir)
    mb.menu.add_command(label=L("Edit the Jewish groups list (jewishdna.net)", "עריכת רשימת הקבוצות היהודיות (jewishdna.net)"), command=edit_groups)
    mb.menu.add_command(label=L("Download/Update required files", "הורדה / עדכון של הקבצים הדרושים"), command=update_required_files)
    mb.pack(side="right", padx=4)
    if standalone:  # בתוכנה המשולבת כפתור העזרה נמצא בראש החלון
        help_window.help_button(top, he, ("mt",)).pack(side="right", padx=4)
    expert_button = tk.Button(top, text=L("Candidate branches table (experts)", "טבלת ענפים מועמדים (למומחים)"))
    expert_button.pack(side="right", padx=4)

    result_row = tk.Frame(root)
    result_row.pack(fill="x", padx=8)
    result_var = hebrew_ui.DisplayVar(root)
    rside = "right" if he else "left"
    tk.Label(result_row, textvariable=result_var, fg="#1b7f3b", font=("Arial", 24, "bold")).pack(side=rside, padx=(4, 10))
    maybe_var = hebrew_ui.DisplayVar(root)
    tk.Label(result_row, textvariable=maybe_var, fg="#1f4fa0", font=("Arial", 12, "bold"),
             justify="right" if he else "left").pack(side=rside)

    def show_maternal_groups():
        if not g.get("results"):
            return
        state, headline, meaning, technical = _core.mb_groups_window(g["mtree"], g["sample"], g["results"])
        help_window.groups_window(root.winfo_toplevel(), he, GROUPS_BUTTON.replace("\n", " "), state, headline, meaning,
                                  L("Open the maternal groups on JewishDNA", "פתח את קבוצות אמותינו באתר JewishDNA"),
                                  lambda: webbrowser.open_new(MB_GROUPS_URL), technical,
                                  L(f"Your branch on the direct maternal line: {g.get('result_name') or ''}",
                                    f"הענף שלך בקו האימהי הישיר: {g.get('result_name') or ''}"))

    GROUPS_BUTTON = L("Check membership in Jewish groups\non the direct maternal line (JewishDNA)",
                      "בדיקת השתייכות לקבוצות יהודיות\nבקו האימהי הישיר (JewishDNA)")

    # שורת הכפתורים מתחת לתוצאה - באותו סדר כמו בלשונית Y: הקבוצות צמוד לתוצאה
    buttons_row = tk.Frame(root)
    buttons_row.pack(fill="x", padx=8, pady=(0, 4))
    result_buttons = [
        tk.Button(buttons_row, text=GROUPS_BUTTON, command=show_maternal_groups),
        tk.Button(buttons_row, text=L("Details (for experts)", "פירוט (למומחים)"), command=lambda: notebook.select(f_details)),
        tk.Button(buttons_row, text=L("Open in YFull MTree", "פתח ב־YFull MTree"), command=open_yfull),
        tk.Button(buttons_row, text=L("Open in FTDNA Discover", "פתח ב־FTDNA Discover"), command=open_ftdna),
    ]

    def show_result_buttons():
        for b in result_buttons:
            b.pack(side="right" if he else "left", padx=4)

    info = tk.Frame(root)
    info.pack(fill="x", padx=8)
    file_label = tk.Label(info, text=L("No DNA file loaded", "לא נטען קובץ DNA"), fg="red", anchor="e" if he else "w")
    file_label.pack(fill="x")
    # מה נבדק בפועל ברצף המיטוכונדרי (טווחים, או מיקומים מפוזרים בשבב) - בולט, מתחת לשורת הקובץ
    range_label = tk.Label(info, text="", fg="#1f4fa0", font=("Arial", 11, "bold"), anchor="e" if he else "w")
    range_label.pack(fill="x")
    tree_label = tk.Label(info, text="", anchor="e" if he else "w")
    tree_label.pack(fill="x")
    status_label = tk.Label(info, text="", anchor="e" if he else "w")
    if not progress_bar.active():  # בחלון המשותף ההודעות בפס ההתקדמות שבראש החלון
        status_label.pack(fill="x")

    mid = tk.PanedWindow(root, orient="horizontal")
    mid.pack(fill="both", expand=True, padx=8, pady=6)

    left = tk.Frame(mid)
    tk.Label(left, text=L("The 15 best-matching branches, by score. Click a row to see its details.",
                       "15 הענפים המתאימים ביותר, לפי ציון. לחיצה על שורה מציגה את הפירוט שלה."), wraplength=320,
             justify="right" if he else "left", anchor="e" if he else "w").pack(fill="x")
    result_tree = ttk.Treeview(left, columns=("n", "hg", "score", "found"), show="headings", height=10)
    for col, title, width in (("n", "#", 35), ("hg", L("Haplogroup", "הפלוגרופ"), 140), ("score", L("Score", "ציון"), 70), ("found", L("Found", "נמצאו"), 70)):
        result_tree.heading(col, text=title)
        result_tree.column(col, width=width, anchor="w")
    result_tree.pack(fill="both", expand=True)
    result_tree.bind("<<TreeviewSelect>>", on_select)

    def on_user_pick(_event=None):
        """בחירה של המשתמש עצמו (עכבר או מקלדת) - רק אז הקישורים יפתחו את הענף שנבחר"""
        sel = result_tree.selection()
        if sel and g["results"]:
            g["selected"] = g["results"][int(sel[0])]["idx"]

    result_tree.bind("<ButtonRelease-1>", on_user_pick)
    result_tree.bind("<KeyRelease-Up>", on_user_pick)
    result_tree.bind("<KeyRelease-Down>", on_user_pick)

    search = tk.LabelFrame(left, text=L("Check: haplogroup / position / mutation", "בדיקה: הפלוגרופ / מיקום / מוטציה"))
    search.pack(fill="x", pady=8)
    entry_search = hebrew_ui.entry(tk.Entry(search, width=22), he)
    entry_search.pack(padx=5, pady=3)
    entry_search.bind("<Return>", lambda e: check_search())
    row = tk.Frame(search)
    row.pack()
    tk.Button(row, text=L("Paste", "הדבק"), command=paste).pack(side="left", padx=3, pady=3)
    tk.Button(row, text=L("Check", "בדוק"), command=check_search).pack(side="left", padx=3, pady=3)
    mid.add(left, minsize=330)

    right = tk.Frame(mid)

    def make_text(parent, font):
        frame = tk.Frame(parent)
        t = tk.Text(frame, wrap="word", font=font, height=8)  # הגובה נקבע לפי החלון (fill / expand)
        bar = ttk.Scrollbar(frame, orient="vertical", command=t.yview)
        t.config(yscrollcommand=bar.set, state="disabled")
        hebrew_ui.text_box(t, he)  # בעברית: בחירה והעתקה של שורות שלמות, בלי "קפיצה"
        bar.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        return frame, t

    notebook = ttk.Notebook(right)
    notebook.pack(fill="both", expand=True)
    f_summary, summary_box = make_text(notebook, ("Arial", 12))
    # בעברית: Arial ולא Courier. בווינדוס ל-Courier New (וגם ל-David) אין את תווי הכיוון הבלתי נראים של
    # tk_hebrew_fix, ואז Windows מצייר אותם בגופן אחר ו-Tk מצייר כל גופן לבד - שורה מעורבת "קופצת"
    mono = ("Arial", 10) if he else ("Courier", 10)
    f_details, details = make_text(notebook, mono)
    f_muts, muts_box = make_text(notebook, mono)
    setup_tags(summary_box, ("Arial", 12))
    setup_tags(details, mono)
    setup_tags(muts_box, mono)
    notebook.add(f_summary, text=L("  Summary  ", "  תקציר  "))
    notebook.add(f_details, text=L("  Details (for experts)  ", "  פירוט (למומחים)  "))
    notebook.add(f_muts, text=L("  Sample mutations  ", "  המוטציות בדגימה  "))
    f_pop, pop_box = make_text(notebook, ("Arial", 11))
    setup_tags(pop_box, ("Arial", 11))
    pop_box.tag_configure("title_s", font=("Arial", 13, "bold"), foreground="dark green")
    notebook.add(f_pop, text=L("  Branch population  ", "  אוכלוסיית הענף  "))
    f_own, own_box = make_text(notebook, ("Arial", 11))
    setup_tags(own_box, ("Arial", 11))
    own_box.tag_configure("title_s", font=("Arial", 13, "bold"), foreground="dark green")
    notebook.add(f_own, text=L("  Your sequence  ", "  הרצף שלך  "))
    if he:  # בעברית הלשוניות מימין לשמאל: התקציר ראשון מימין
        for _tab in (f_details, f_muts, f_pop, f_own):
            notebook.insert(0, _tab)
    mid.add(right)
    mid.forget(left)  # טבלת הענפים המועמדים (למומחים) - רק בלחיצה

    experts_shown = [False]

    def toggle_experts():
        if experts_shown[0]:
            mid.forget(left)
            expert_button.config(text=L("Candidate branches table (experts)", "טבלת ענפים מועמדים (למומחים)"))
        else:
            mid.add(left, before=right, minsize=330)
            expert_button.config(text=L("Hide the candidate branches table", "הסתר את טבלת הענפים המועמדים"))
        experts_shown[0] = not experts_shown[0]

    expert_button.config(command=toggle_experts)
    if he:
        for _b in (summary_box, details, muts_box, pop_box, own_box):
            _b.config(wrap="none")  # השבירה לשורות נעשית בקוד (insert_rtl)
            _b.bind("<Configure>", lambda e, b=_b: root.after(200, lambda: rerender_rtl(b)))

    def start():
        if g["mtree"]:  # אחרי החלפת שפה: הנתונים כבר טעונים
            show_tree_label()
            set_status(L("Ready.", "מוכן."), "green")
            if g["sample"]:
                if g.get("file_text"):
                    file_label.config(text=g["file_text"], fg="green")
                calculate()
        else:
            load_required()

    root.after(100, start)
    def no_data(text):
        """אין בקובץ נתונים לקו הזה: הסבר ברור במקום התוצאה"""
        clear_display()
        g["sample"], g["result_name"] = None, None
        maybe_var.set(text)
        file_label.config(text="")
        g["home"] = {"name": "", "no_data": text}
        if on_result:
            on_result()

    api = {"open_paths": open_paths, "choose_file": choose_file, "clear": unload, "is_ready": lambda: bool(g["mtree"]), "state": g,
           "no_data": no_data, "search_text": search_text, "home": lambda: g.get("home") or {}, "groups": show_maternal_groups,
           "manual_input": manual_input, "toggle_experts": toggle_experts, "save_report": save_report,
           "save_fasta": save_fasta, "save_hsd": save_hsd, "open_dir": open_dir, "edit_groups": edit_groups,
           "update_files": update_required_files, "details": lambda: notebook.select(f_details),
           "result": lambda: g.get("result_name")}
    if standalone:
        root.mainloop()
    return api


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(run_cli(sys.argv[1:]))
    run_gui()
