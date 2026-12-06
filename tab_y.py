
# y-dna-analyzer
# תוכנה לניתוח קבצי דנ"א ומציאת הענף המתאים בכרומוזום Y בעץ של YFull, כולל קבוצות אבותינו
# הפרויקט מאוחסן כאן: https://github.com/sgbmzm/y-mt-dna-analyzer
#
# הקובץ הזה הוא רק הממשק הגרפי (tkinter) של חלק ה-Y. כל הלוגיקה נמצאת בקובץ yda_core.py.
# אפשר להריץ אותו לבד (y-dna-analyzer.py) או בתוך התוכנה המשולבת (y-mt-dna-analyzer.py) - הפונקצייה build

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from yda_core import *  # noqa: F401,F403 - כל הלוגיקה
except ModuleNotFoundError as _e:
    if _e.name != "yda_core":
        raise  # חסרה ספרייה אחרת (לדוגמא yclade) - מציגים את השגיאה המקורית
    _msg = ("The file yda_core.py is missing.\n\n"
            "The Y-DNA part needs tab_y.py (the window) and yda_core.py (the logic) in the same folder.\n"
            "The program is run from y-mt-dna-analyzer.py.\n\n"
            "Download them from https://github.com/sgbmzm/y-mt-dna-analyzer")
    try:
        import tkinter as _tk
        from tkinter import messagebox as _mb
        _r = _tk.Tk(); _r.withdraw(); _mb.showerror("y-dna-analyzer", _msg)
    except Exception:
        print(_msg)
    sys.exit(1)

# יבוא הספריות הדרושות לממשק הגרפי
import tkinter as tk
import progress_bar
from tkinter import *
from tkinter import filedialog, messagebox, ttk
import traceback # ללכוד את כל השגיאות באופן מפורט
import webbrowser
import subprocess
import yda_core as _core
import app_lang
import hebrew_ui
import help_window
import tk_hebrew_fix as htk

last_user_file = None  # הקובץ האחרון שנפתח (בשביל החלפת שפה בתוכנה המשולבת)

# שפת הממשק (משותפת לשני החלקים). ברירת המחדל: אנגלית
LANG = "en"

# תרגום לעברית של הטקסטים בממשק (המפתח: הטקסט באנגלית)
HE = {
    "Information": "מידע (באנגלית)",
    "Download Files": "הורדת קבצים",
    "Are you sure you want to download/update required files?": "להוריד/לעדכן את הקבצים הדרושים?",
    "Download canceled": "ההורדה בוטלה",
    "The download was canceled.": "ההורדה בוטלה.",
    "Download required_files Complete": "ההורדה הושלמה",
    "All files were downloaded successfully.\nThe software will now close, and you need to restart it.": "כל הקבצים הורדו בהצלחה.\nהתוכנה תיסגר עכשיו, ויש לפתוח אותה מחדש.",
    "Download required_files Failed": "ההורדה נכשלה",
    "required files question": "קבצים דרושים",
    "The software is missing the required files. \nWould you like to download them now?": "חסרים לתוכנה קבצים דרושים.\nלהוריד אותם עכשיו?",
    "!!!!!!! Required files are missing !!!!!!!!\nThe software is useless without these files\nconnect to the internet and download them from the menu": "!!! חסרים קבצים דרושים !!!\nבלי הקבצים האלה התוכנה לא עובדת\nהתחבר לאינטרנט והורד אותם מהתפריט",
    "No DNA_file loaded": "לא נטען קובץ דנ\"א",
    "No DNA-file loaded": "לא נטען קובץ דנ\"א",
    "Check SNP or load DNA-file": "בדוק ווריאנט או טען קובץ דנ\"א",
    "No reference_file loaded": "לא נטען קובץ רפרנס",
    "No reference-file loaded": "לא נטען קובץ רפרנס",
    "Invalid input MRCA": "קלט לא תקין",
    "The search box should contain at least two variant names, separated by a comma.\nFor example: L243, ZS222": "בתיבת החיפוש צריכים להיות לפחות שני שמות של ווריאנטים, מופרדים בפסיק.\nלדוגמא: L243, ZS222",
    "Select Sample": "בחירת דגימה",
    "Multiple samples detected. Please select one:": "נמצאו כמה דגימות. בחר אחת:",
    "Select DNA file": "בחר קובץ דנ\"א",
    "Reference not Autodetected": "הרפרנס לא זוהה",
    "Autodetected Reference faild\nChoose hg19, hg38, or None.\n\nYes = hg38, No = hg19, Cancel = None": "זיהוי הרפרנס נכשל\nבחר hg19, hg38 או כלום.\n\nכן = hg38, לא = hg19, ביטול = כלום",
    "Waiting for Loading reference for this file ...": "ממתין לטעינת הרפרנס לקובץ הזה ...",
    "Waiting for Loading reference & DNA-file ...": "ממתין לטעינת הרפרנס וקובץ הדנ\"א ...",
    "female / incorrect reference \n(Too little Y positive variants)": "אישה / רפרנס לא נכון\n(מעט מדי ווריאנטים חיוביים של Y)",
    "Error": "שגיאה",
    "No matching SNPs were found in the file": "לא נמצאו בקובץ ווריאנטים מתאימים",
    "Analysis finished - no matching SNPs found.": "הניתוח הסתיים - לא נמצאו ווריאנטים מתאימים.",
    "Running clade calculation...": "מחשב את הענף...",
    "Analysis finished - no clades returned.": "הניתוח הסתיים - לא נמצא ענף.",
    "All variants entered are not currently on the Yfull tree.\nTherefore, it is not possible to determine a location on the tree.": "אף אחד מהווריאנטים לא נמצא כרגע בעץ של YFull.\nלכן אי אפשר לקבוע מיקום בעץ.",
    "Analysis finished successfully.": "הניתוח הסתיים בהצלחה.",
    "Yclade Warning": "אזהרה",
    "There is more than one top-scoring clade.\nDo you want to see the next one?": "יש יותר מענף אחד עם הציון הגבוה ביותר.\nלהציג את הבא?",
    "No Clades to save.": "אין ענפים לשמירה.",
    "Success": "הצלחה",
    "Waiting for Loading reference ...": "ממתין לטעינת הרפרנס ...",
    "user DNA_file_not_loaded": "לא נטען קובץ דנ\"א",
    "Reference file": "קובץ רפרנס",
    "Yclade": "הענף (Yclade)",
    "User DNA file": "קובץ הדנ\"א",
    "unload ref file": "נקה רפרנס",
    "unload dna file": "נקה קובץ דנ\"א",
    "Choose \nUser RAW-DNA File \nvcf/vcf.gz/txt/csv/gz/zip/bam": "בחר\nקובץ דנ\"א גולמי\nvcf/vcf.gz/txt/csv/gz/zip/bam",
    "open clade in Yfull Tree": "פתח את הענף בעץ של YFull",
    "open clade in FTDNA-Discover Tree": "פתח את הענף בעץ של FTDNA",
    "open AB in JewishDNA website": "פתח את הקבוצה באתר JewishDNA",
    "Save Clades to TXT": "שמור ענפים לקובץ TXT",
    "Check Y-SNP": "בדיקת ווריאנט Y",
    "Paste": "הדבק",
    "Check: SNP name / Genomic position": "בדוק: שם ווריאנט / מיקום גנומי",
    "NOTE: Each reference has different positions": "שים לב: לכל רפרנס יש מיקומים שונים",
    "Menu: Info & Options": "תפריט: מידע ואפשרויות",
    "open yda dir": "פתח את תיקיית הנתונים",
    "Download/Update required files": "הורדה/עדכון של הקבצים הדרושים",
    "Find multiple branches MRCA": "מציאת אב משותף לכמה ענפים",
}


def show_failure(en, he_text, tb_str):
    """שגיאה: דרך ui_parts.report_failure (אחת לכל התוכנה)"""
    import ui_parts
    ui_parts.report_failure("Y-DNA", en, he_text, tb_str)


def L(en, he=None):
    """טקסט בשפה הנוכחית, דרך app_lang.L (אחת לכל התוכנה). he=None: התרגום מהמילון HE"""
    import app_lang
    return app_lang.L(en, he if he is not None else HE.get(en, en))


# פונקצייה להצגת המידע על התוכנה
def update_required_files(ask=True):
    # שאלה למשתמש האם מעוניין להוריד את הקבצים (ask=False: כבר נשאל, ב"עדכון כל העצים והקבצים")
    proceed = not ask or messagebox.askyesno(
        L("Download Files"),
        L("Are you sure you want to download/update required files?")
    )
    if not proceed:
        messagebox.showinfo(L("Download canceled"), L("The download was canceled."))
        return

    # ממשג גרפי להצגת התקדמות ההורדה
    dl_bar = ttk.Progressbar(root, length=200, maximum=len(REQUIRED_FILES_DOWNLOAD))
    dl_bar.pack(in_=main_col, pady=5)
    root.update()

    def progress(i, total):
        dl_bar['value'] = i
        root.update()

    # הורדה ושמירה
    failed_files = download_required_files(progress=progress)

    # הסרת החלון לאחר סיום ההורדה
    dl_bar.destroy()

    # הודעה על הצלחה/כשל והחזרת טרו במקרה של ל הצלחה ופאלס במקרה של כשלון
    if not failed_files:
        messagebox.showinfo(L("Download required_files Complete"), L("All files were downloaded successfully.\nThe software will now close, and you need to restart it."))
        # הסרת החלון לאחר סיום ההורדה
        root.winfo_toplevel().destroy()
        return True
    else:
        messagebox.showerror(L("Download required_files Failed"), L("Failed to download:", "ההורדה נכשלה:") + "\n" + "\n".join(failed_files))
        return False


# פונקצייה חשובה מאוד שטוענת את כל הקבצים הדרושים לפעילות התוכנה ומחזירה את המשתנים הדרושים
def get_required_files():

    # כל המשתנים הללו יהפכו לגלובליים לכל התוכנה ויוגדרו בפונקצייה זו
    global is_required_files_exist, ab_groups_snp_path, snps_hg38_path, Msnps_hg19_path, yda_tree_path, yda_tree_version, yfull_tree_data

    # מחפשים את הקבצים בתיקיית הנתונים של התוכנה ואחר כך בתיקייה שממנה רצה התוכנה
    paths = find_required_files()

    # אם לא נמצאו מנסים לעדכן את הקבצים ולהוריד אותם מהאינטרנט
    # שואלים ואז קוראים לפונקציית הורדת הקבצים ואם היא מצליחה היא מחזירה טרו ואז הקבצים בתיקייה הייעודית להם
    if paths is None:
        if messagebox.askyesno(L("required files question"), L("The software is missing the required files. \nWould you like to download them now?")) and update_required_files():
            paths = required_file_paths(lambda name: os.path.join(yda_dir_path, name))

    # משתנה גלובלי מאוד חשוב ששומר את המידע האם הקבצים הדרושים לתוכנה קיימים
    is_required_files_exist = paths is not None
    paths = paths or {}
    ab_groups_snp_path = paths.get("ab_groups_snp_path")
    snps_hg38_path = paths.get("snps_hg38_path")
    Msnps_hg19_path = paths.get("Msnps_hg19_path")
    yda_tree_path = paths.get("yda_tree_path")
    yda_tree_version = paths.get("yda_tree_version")

    # הודעה למשתמש אם הקבצים הדרושים חסרים
    if not is_required_files_exist:
        tk.Label(root, text=L("!!!!!!! Required files are missing !!!!!!!!\nThe software is useless without these files\nconnect to the internet and download them from the menu"), fg="blue", bg="yellow").pack(in_=main_col, pady=5)

    # אם יש את כל הקבצים הדרושים טוענים את עץ וייפול לשימוש בתוכנה כולל מידע על הגרסה
    if is_required_files_exist:
        import ui_wait  # בניית העץ (כשתי שניות): ברקע, והחלון ממשיך להגיב
        global tree_loading
        tree_loading = True
        try:
            yfull_tree_data = ui_wait.run(root, load_yfull_tree, paths)
        finally:
            tree_loading = False
        show_tree_version()
    else:
        yfull_tree_data = None

    # קבוצות אבותינו נטענות כבר עכשיו (כשהתוכנה נפתחת ממילא יש המתנה לטעינת העץ),
    # ולא אחרי קריאת הקובץ של המשתמש - שם זה הוסיף עוד שנייה של "קפיאה"
    global last_ab_data
    last_ab_data = None
    if yfull_tree_data is not None:
        try:
            get_ab_data()
        except Exception:
            last_ab_data = None  # ייטען שוב בחישוב עצמו (ושם תוצג השגיאה אם יש)


# הנתיבים הנוכחיים לקבצים הדרושים במבנה שפונקציות הליבה מקבלות
def current_paths():
    return {"ab_groups_snp_path": ab_groups_snp_path, "snps_hg38_path": snps_hg38_path, "Msnps_hg19_path": Msnps_hg19_path,
            "yda_tree_path": yda_tree_path, "yda_tree_version": yda_tree_version}

####################################################################################################
                # משתנים גלובליים עבור התוכנה
##########################################################################################################

ab_groups_snp_path = snps_hg38_path = Msnps_hg19_path = yda_tree_path = yda_tree_version = None
yfull_tree_data = None
tree_loading = False  # העץ נטען עכשיו (החלון ממשיך להגיב, ואפשר כבר ללחוץ על "פתח קובץ")

last_positive_snp_string = "" # שומר את רשימת הווריאנטים החיוביים שבהם משתמשים לחישוב הקלייד ב run_calculate_clade
user_evidence = None # שמות קנוניים של הווריאנטים החיוביים והשליליים של קובץ הדנ"א (לבדיקת התוצאה). None כשאין קובץ
last_clades = [] # שומר את רשימת התוצאות שיוצאת מפונקציית run_calculate_clade לצורך שימוש עתידי
last_yfull_link = "" # מחזיק את כתובת הקישור לעץ yfull למיקום הקלייד הסופי
last_ftdna_link = "" # מחזיק את כתובת הקישור לעץ ftdna למיקום הקלייד הסופי
last_ab_link = None # מחזיק לינק לקבוצת אבותינו רק אם האדם נמצא בתוך קבוצת אבותינו

reference_positions_dict = {}  # הרפרנס לפי מפתח מיקום גנומי (רשימת הווריאנטים בכל מיקום)
reference_names_dict = {}      # הרפרנס לפי מפתח שמות snp מחזיר מיקום גנומי מתאים
current_reference = None       # הרפרנס הטעון (ReferenceData מתוך yda_core)

user_snps_dict = {} # מילון ששומר את כל הווריאנטים של המשתמש מתוך קובץ הדנ"א שלו כשהמפתח הוא המיקום הגנומי לפי הרפרנס המתאים או הנבחר

user_loaded = False # משתנה ששומר האם יש קובץ דנא של נבדק-משתמש שנטען לתוכנה ומוכן לשימוש
last_dna_file = "" # שומר את שם קובץ הדנ"א של המשתמש
last_dna_file_info = "" # שומר נתוני מידע שונים על קובץ הדנא של המשתמש

reference_loaded = False # משתנה ששומר האם יש קובץ רפרנס שנטען לתוכנה ומוכן לשימוש
last_reference_file = "" # שומר את שם קובץ הרפרנס
last_reference_lifted = False # שומר האם הרפרנס שנטען הומר מ hg38 ל hg19 (עבור קבצי BAM של hg19)
last_ref_file_info = "" # שומר נתוני מידע שונים על קובץ הרפרנס

last_ab_data = None # מחזיק את הנתונים עבור כל קבוצות אבותינו ותתי הענפים שלהם

########################################################################################################

# פונקצייה לביטול טעינת קובץ הדנא של המשתמש וכל הנתונים שחושבו עליו
def reset_user():
    global last_clades, last_positive_snp_string, last_dna_file, last_dna_file_info, user_loaded
    global user_snps_dict, last_yfull_link, last_ftdna_link, last_ab_link, user_evidence
    global last_quality
    last_quality = None
    try:
        header.set_quality(None)
        header.set_link("")
    except NameError:
        pass
    last_clades = []
    user_evidence = None
    user_snps_dict = {}
    last_positive_snp_string = ""
    last_dna_file = ""
    user_loaded = False
    result_var.set("")
    show_result()
    hide_result_buttons()
    dna_loading_label.config(text="—", fg="gray45")
    yclade_label.config(text=L("Check SNP or load DNA-file"), fg="red")
    progress_bar.clear_result("y", L("none (cleared)", "אין (נוקה)"))
    last_dna_file_info = ""
    last_yfull_link = ""
    last_ftdna_link = ""
    last_ab_link = None
    last_alternatives.clear()


def mrca_text(query):
    """אב משותף (MRCA) לכמה מוטציות / ענפים, מופרדים בפסיק (לשונית "חיפוש בעץ")"""
    items = [x.strip().upper() for x in query.split(",") if x.strip()]
    if len(items) < 2:
        return L("Type at least two SNPs or branches, separated by a comma (for example L243, ZS222).",
                 "הקלד לפחות שתי מוטציות או ענפים, מופרדים בפסיק (למשל L243, ZS222).")
    try:
        node, info = find_mrca(yfull_tree_data, items)
    except Exception as e:
        return L(f"Could not find a common ancestor: {e}", f"לא נמצא אב משותף: {e}")
    return L(f"Common branch (MRCA) of {', '.join(items)}: {node}\nFormed about {info.formed:,} years ago; "
             f"common ancestor about {info.most_recent_common_ancestor:,} years ago",
             f"הענף המשותף (MRCA) של {', '.join(items)}: {node}\nנוצר לפני כ־{info.formed:,} שנה; "
             f"אב משותף לפני כ־{info.most_recent_common_ancestor:,} שנה")


# lift_hg38_to_hg19: טוען רפרנס hg38 וממיר את המיקומים ל hg19. משמש עבור קבצי BAM שמיושרים ל hg19
def load_reference(ref_path, lift_hg38_to_hg19=False):
    global reference_loaded, reference_positions_dict, reference_names_dict, last_reference_file, last_ref_file_info, last_reference_lifted, current_reference

    if not ref_path:
        return

    # חובה לרוקן את המידע הקודם לפני טעינת רפרנס חדש. בלי זה, כשעוברים מ hg19 ל hg38 או להפך,
    # המיקומים של שני הרפרנסים מתערבבים וזה משבש את זיהוי הווריאנטים
    reference_positions_dict = {}
    reference_names_dict = {}
    current_reference = None
    reference_loaded = False

    progress_bar.work(L(f"Loading the reference {os.path.basename(ref_path)} ...", f"טוען את הרפרנס {os.path.basename(ref_path)} ..."))

    def progress(n_rows):
        if progress_bar.active():
            progress_bar.work(L(f"Preparing the reference {os.path.basename(ref_path)} (only the first time): {n_rows:,} rows ...",
                                            f"מכין את הרפרנס {os.path.basename(ref_path)} (רק בפעם הראשונה): {n_rows:,} שורות ..."))
            return
        reference_loading_label.config(text=L(f"Indexing reference {os.path.basename(ref_path)} ...\n{n_rows:,} rows\n(only the first time)", f"מכין אינדקס לרפרנס {os.path.basename(ref_path)} ...\n{n_rows:,} שורות\n(רק בפעם הראשונה)"), fg="green")
        root.update()

    try:
        import ui_wait  # בניית האינדקס / קריאת הרפרנס (כמה שניות): ברקע, והחלון ממשיך להגיב
        current_reference = ui_wait.run(root, load_reference_data, ref_path, lift_hg38_to_hg19, progress=lambda n: None)
        reference_positions_dict, reference_names_dict = current_reference.positions, current_reference.names
        ref_file_info = current_reference.info
        ref_type = ref_file_info["ref"]
        reference_loaded = True
        show_reference_info(ref_path, ref_file_info)
        last_reference_file = ref_path
        last_reference_lifted = lift_hg38_to_hg19
        last_ref_file_info = ref_file_info

    except Exception as e:
        reference_positions_dict = {}
        reference_names_dict = {}
        current_reference = None
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(tb_str)
        show_failure("Could not load the reference file.", "לא הצלחתי לטעון את קובץ הרפרנס.", tb_str)


preset_sample = None  # התוכנה המשולבת כבר שאלה איזו דגימה (אותה דגימה לשני הקווים)


def ask_user_sample(sample_names):
    """פותח חלון עם Combobox לבחירת דגימה ומחזיר את הבחירה. מיועד ל VCF שיש בו כמה נדגמים"""
    if preset_sample in sample_names:
        return preset_sample
    selected_sample = {"name": None}  # dict כדי לשתף ערך בין הפונקציה והחלון

    def on_select():
        selected_sample["name"] = combo.get()
        top.destroy()  # סוגר את החלון

    top = Toplevel(root)
    top.title(L("Select Sample"))
    Label(top, text=L("Multiple samples detected. Please select one:")).pack(padx=10, pady=10)

    combo = ttk.Combobox(top, values=sample_names, state="readonly")
    combo.pack(padx=10, pady=5)
    combo.current(0)

    btn = Button(top, text="OK", command=on_select)
    btn.pack(pady=10)

    top.grab_set()          # מונע אינטראקציה עם החלון הראשי
    top.wait_window()       # מחכה לסגירת החלון

    return selected_sample["name"]


# פונקצייה לטעינת קובץ הדנא של המשתמש מסוגים שונים ומחברות בדיקה שונות
def _load_user_dna_file(file_path=None):

    # אם העץ עדיין נטען (פתחו קובץ מיד בפתיחת התוכנה) - מחכים שיסתיים, והחלון ממשיך להגיב
    if tree_loading:
        import time
        progress_bar.work(L("Loading the tree ...", "טוען את העץ ..."))
        while tree_loading:
            root.update()
            time.sleep(0.05)
    if yfull_tree_data is None:
        messagebox.showerror(L("Error", "שגיאה"), L("The YFull tree is not loaded. Download the required files from the menu.",
                                                    "העץ של YFull לא נטען. אפשר להוריד את הקבצים הדרושים מהתפריט."))
        return

    # כל פעם כשבוחרים קובץ דנא חדש הכל מתאפס ומחושב מהתחלה
    reset_user()

    # בחירת קובץ הנא של המשתמש (אם לא התקבל קובץ מבחוץ - מהתוכנה המשולבת)
    if not file_path:
        file_path = filedialog.askopenfilename(
            title=L("Select DNA file"),
            filetypes=[("DNA files", "*.txt *.csv *.gz *.zip *.vcf *.bam"), ("All files", "*.*")]
        )
    if not file_path:
        return
    global last_user_file
    last_user_file = file_path

    # בדיקה האם בקובץ יש מידע על הרפרנס שבו צריכים להשתמש עבורו ומידע נוסף
    global last_dna_file_info
    try:
        is_bam, last_dna_file_info = detect_user_dna_file(file_path)
    except BamFileError as e:
        messagebox.showerror(L("BAM file", "קובץ BAM"), str(e))
        return

    # בדיקת או בחירת הרפרנס המתאים לקובץ הדנא של המשתמש
    ref_auto_detect = last_dna_file_info["ref"]

    if not ref_auto_detect:
        choice = messagebox.askyesnocancel(L("Reference not Autodetected"), L("Autodetected Reference faild\nChoose hg19, hg38, or None.\n\nYes = hg38, No = hg19, Cancel = None"))
        ref_auto_detect = "hg38" if choice else "hg19" if (choice == False) else None

    # עבור BAM שמיושר ל hg19 משתמשים ברפרנס hg38 המלא וממירים את המיקומים שלו ל hg19
    ref_path, lift_hg38_to_hg19 = choose_reference(ref_auto_detect, is_bam, current_paths())

    global last_reference_file, reference_loaded, last_reference_lifted

    if not (last_reference_file == ref_path and last_reference_lifted == lift_hg38_to_hg19):
        reference_loaded = False

    if not reference_loaded:
        progress_bar.work(L("Waiting for Loading reference for this file ..."))
        progress_bar.work(L("Waiting for Loading reference & DNA-file ..."))
        # טעינת הרפרנס הנבחר
        load_reference(ref_path, lift_hg38_to_hg19=lift_hg38_to_hg19)

    # הצהרה על משתנים גלובליים הדרושים להלן
    global last_clades, last_positive_snp_string, last_dna_file, user_snps_dict, user_loaded

    # אם לא בחרו קובץ רפרנס מאפסים הכל ולא ממשיכים
    if not reference_loaded:
        reset_user()
        return

    last_clades = []
    last_positive_snp_string = ""
    last_dna_file = file_path

    progress_bar.work(L(f"Reading the file for Y-DNA: {os.path.basename(file_path)} ...", f"קורא את הקובץ ל-Y-DNA: {os.path.basename(file_path)} ..."))

    user_snps_dict = {}

    def progress(n, stage="reads", total=None):
        if stage == "positions":
            progress_bar.work(L(f"Checking the BAM positions: {n:,}" + (f" of {total:,}" if total else "") + " ...",
                                      f"בודק את המיקומים ב-BAM: {n:,}" + (f" מתוך {total:,}" if total else "") + " ..."), n, total)
        else:
            progress_bar.work(L(f"Reading the BAM: {n:,} Y-reads ...", f"קורא את ה-BAM: {n:,} קריאות של Y ..."))

    try:
        # קריאת הקובץ. אם זה VCF עם כמה נדגמים פותחים חלון לבחירת נדגם
        user = read_user_dna_file(file_path, last_dna_file_info, is_bam, ref_auto_detect, current_reference,
                                  choose_sample=lambda names: ask_user_sample(names), progress=progress)
        user_snps_dict = user.user_snps_dict
        last_positive_snp_string = user.positive_snp_string
        progress_bar.work(L("Preparing the Y-DNA result ...", "מכין את התוצאה של Y-DNA ..."))
        # הווריאנטים החיוביים והשליליים בשמות של עץ YFull, לבדיקת התוצאה (לא משתתפים בחישוב הענף)
        global user_evidence, last_user_data
        last_user_data = user  # גם לבדיקת אשכולות הכוהנים לפי ה-SNP של FTDNA
        import ui_wait  # בקובץ BAM יש מיליוני שמות: החישוב בתהליך צדדי, והחלון ממשיך להתעדכן
        user_evidence = ui_wait.run(root, lambda: (canonical_snps(user.positive_snps, yfull_tree_data),
                                                   canonical_snps(user.negative_snps, yfull_tree_data)))

        user.display_name = display_name
        global last_dna_display, last_quality
        last_quality = user.quality()
        header.set_quality(last_quality)
        last_dna_display = display_name
        dna_loading_label.config(fg="blue", text=L(user.summary_text(), user.summary_text()))
        user_loaded = True
        root.update()  # לצייר את החלון לפני חישוב הענף

        # אם יש פחות ממאה ווריאנטים חיוביים זה אומר שיש בעיה ואין מה לחשב את ענף וייפול המתאים
        if user.looks_female():  # BAM / CRAM של אישה: הקריאות על Y הן מאזורים שדומים ל-X - לא מציגים ענף מזויף
            show_no_data(L("There is no Y chromosome in this file - it is probably a woman's file.\n"
                           "(The few reads on Y are from regions that resemble X, so the paternal branch cannot be found.)",
                           "אין בקובץ הזה כרומוזום Y – כנראה שזה קובץ של אישה.\n"
                           "(הקריאות המעטות על Y הן מאזורים שדומים ל־X, ולכן אי אפשר לקבוע ענף אבהי.)"))
            progress_bar.clear_result("y", L("no Y in the file (probably a woman's file)", "אין Y בקובץ (כנראה קובץ של אישה)"))
        elif len(user.positive_snps) >= MIN_POSITIVE_SNPS_FOR_CLADE:
            run_calculate_clade()
        else:
            yclade_label.config(text=L("female / incorrect reference \n(Too little Y positive variants)"), fg="red")
            show_no_data(L("This file has almost no Y-chromosome data, so the paternal branch cannot be found.\n"
                           "This happens with a woman's file, or when the test does not include Y.",
                           "בקובץ הזה כמעט אין נתונים של כרומוזום Y, ולכן אי אפשר לקבוע את הענף האבהי.\n"
                           "זה קורה בקובץ של אישה, או כשהבדיקה אינה כוללת את Y."))
            progress_bar.clear_result("y", L("too few Y variants (a woman, or a wrong reference)", "מעט מדי ווריאנטים של Y (אישה, או רפרנס לא נכון)"))

        # הצבת כפתור ביטול הטעינה

    except NotDnaZipError as e: # קובץ זיפ שאינו קובץ דנ"א - מציגים הודעה ברורה בלי פירוט טכני
        messagebox.showerror(L("Error"), str(e))
        dna_loading_label.config(text="")
        yclade_label.config(text=L("Check SNP or load DNA-file"), fg="red")
    except Exception as e:
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(tb_str)
        show_failure("Could not read the DNA file.", "לא הצלחתי לקרוא את קובץ הדנ״א.", tb_str)
        dna_loading_label.config(text="")
        yclade_label.config(text=L("Check SNP or load DNA-file"), fg="red")


# פונקציה שטוענת את הנתונים על קבוצות אבותינו וענפי הצאצאים שלהם (רק פעם אחת)
def get_ab_data():
    global last_ab_data
    if last_ab_data: #  אם כבר הנתונים נטענו אין צורך לטעון אותם שוב מהקובץ
        return
    last_ab_data = load_ab_data(ab_groups_snp_path, yfull_tree_data)
    global kl_rows
    try:
        kl_rows = _core.load_kl(yfull_tree_data)  # ענפי כוהנים ולוויים (לבית אבותם)
    except Exception as e:
        print("kohanim_leviim:", e)
        kl_rows = []


# פונקצייה שמחשבת על איזה ענף בעץ וויפול יושב הנבדק לפי הווריאנטים החיוביים שלו
# כברירת מחדל הענף הכי מדוייק הוא הענף הראשון במערך שמתקבל, שהוא בעל הציון סקור הכי גבוה
def _run_calculate_clade(Final_clade_index = 0):

    global last_positive_snp_string, last_clades, last_yfull_link, last_ftdna_link, last_ab_link
    result_var.set("") # תמיד לאפס קודם ולרוקן את הכיתוב הישן
    show_result()
    root.update_idletasks()  # לצייר את החלון לפני החישוב, כדי שלא יישאר שחור

    # קוראים לפונקצייה שמקימה את מערך המידע על קבוצות אבותינו (בדרך כלל כבר נטען כשהתוכנה נפתחה)
    get_ab_data()
    if not last_positive_snp_string:
        result_var.set(L("No matching SNPs were found in the file"))
        yclade_label.config(text=L("Analysis finished - no matching SNPs found."))
        return

    try:
        progress_bar.work(L("Calculating the Y-DNA branch ...", "מחשב את הענף של Y-DNA ..."))
        root.update()

        # קריאה ל־yclade עם מחרוזת אחת
        try:
            clades = yda_find_clade(last_positive_snp_string, yfull_tree_data)

        except Exception as e:
            tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
            print(tb_str)
            show_failure("Could not find the branch on the tree.", "לא הצלחתי למצוא את הענף בעץ.", tb_str)
            yclade_label.config(text="")
            return

        # כשיש קובץ דנ"א: בין ענפים עם אותו ציון, מקדימים את הענף עם פחות סתירות בדרך אליו
        if user_loaded and user_evidence:
            clades = order_ties_by_contradictions(clades, user_evidence[1], yfull_tree_data)
        
        # שמירת הנתונים במשתנה הגלובלי
        last_clades = clades

        if not clades:
            yclade_label.config(text=L("Analysis finished - no clades returned."))
            result_var.set(L("All variants entered are not currently on the Yfull tree.\nTherefore, it is not possible to determine a location on the tree."))
            return

        # חישוב כל מה שמוצג על הענף: שם, גיל, קבוצת אבותינו והלינקים
        positives, negatives = user_evidence if (user_loaded and user_evidence) else (None, None)
        # דירוג שני (חיוביים פחות שליליים): אם הוא משנה את הענף הראשון - מוצג הענף המשותף, ומתחתיו שתי האפשרויות
        conflict = None
        if positives is not None and Final_clade_index == 0:
            conflict = _core.negatives_check(clades, positives, negatives, yfull_tree_data)
        global last_alternatives
        last_alternatives = []
        if conflict:
            result = clade_result([_core.CladeLike(conflict["split"], yfull_tree_data)], 0, last_ab_data, yfull_tree_data,
                                  last_ref_file_info['ref'], user_loaded, positives=positives, negatives=negatives,
                                  include_group_details=False)
            result["warning"] = _core.conflict_text(conflict, last_ab_data, yfull_tree_data, include_groups=False)
            result["has_tie"] = False
            for nm in (conflict["best"][0], conflict["clean"][0]):
                if nm == conflict["split"]:  # הענף שמוצג (כשהשליליים רק לא מאפשרים לרדת עמוק) - כבר בקישור הראשי
                    continue
                last_alternatives.append((nm, f"https://www.yfull.com/tree/{nm}/",
                                          f"https://discover.familytreedna.com/y-dna/{nm}/tree/",
                                          _core.ab_verdict(nm, last_ab_data, yfull_tree_data)[1]))
        else:
            result = clade_result(clades, Final_clade_index, last_ab_data, yfull_tree_data, last_ref_file_info['ref'], user_loaded,
                                  positives=positives, negatives=negatives,
                                  include_group_details=False)
        last_ab_link = result["ab_link"]
        last_yfull_link = result["yfull_link"]
        last_ftdna_link = result["ftdna_link"]

        # הצגת התוצאה במסך
        # פרטי קבוצות אבותינו נפתחים בחלון ייעודי.
        # פרגרופ (כל תתי-הענפים שנבדקו שליליים): כוכבית אחרי השם, כמו ב-Clade Finder. הקישורים - לענף עצמו
        global last_full_details, last_group_details
        last_group_details = result["group_details"]
        global last_group_window
        last_group_window = result.get("group_window")
        if conflict:
            for name, _y, _f, _ab in last_alternatives:
                verdict, _ = _core.ab_verdict(name, last_ab_data, yfull_tree_data)
                last_group_details += f"\n\n{name}: {verdict}"
        last_full_details = result.get("full_details", "")
        global last_kl
        last_kl = _core.kl_match(result["name"], kl_rows, yfull_tree_data, last_user_data)  # ללשונית "שושלות יהודיות"
        if conflict:
            last_full_details = result["warning"] + "\n\n" + last_full_details
        show_result(result["name"] + ("*" if result.get("paragroup") else ""), warning=result.get("warning", ""),
                    level="red" if conflict else result.get("warning_level", "red"), evidence=result.get("evidence", ""))
        result_var.set(result["details"])
        if (Final_clade_index == 0 and user_loaded and last_user_data is not None and last_user_data.is_bam
                and _core.SAMTOOLS):
            try:  # כיסוי נמוך: "כנראה גם ענף צעיר יותר" לפי סבירות (שורה נוספת; התוצאה הראשית לא משתנה)
                import ui_wait
                deeper = ui_wait.run(root, _core.likely_deeper, last_user_data.file_path,
                                     last_user_data.file_info.get("y_name"), result["name"], yfull_tree_data, current_reference)
                if deeper:
                    result_var.set(L(f"Probably also a younger branch: {deeper[0]} (likelihood about {deeper[1]:.0%})",
                                     f"כנראה גם ענף צעיר יותר: {deeper[0]} (סבירות כ־{deeper[1]:.0%})") + "\n" + result_var.get())
            except Exception as e:
                print("likely deeper:", e)
        header.set_age(result.get("formed"), result.get("tmrca"))
        set_details_text(last_full_details)
        set_branches_text(clades_report_text(last_dna_file, last_reference_file, last_positive_snp_string, last_clades,
                                             getattr(yfull_tree_data, "version", "")))

        #######################################################################################
        # הצבת כפתורים שרלוונטיים לתוצאות
        # לאחר שיש תוצאות הנחת כפתורי הלינקים לאילנות וייפול ופטדנא וכפתור שמירת התוצאות
        show_result_buttons()
        #####################################################################################

        yclade_label.config(text=L("Analysis finished successfully."), fg="blue")

        # במקרה שיש יותר מענף אחד בציון הכי גבוה נותנת אופצייה להתקדם למיקום הבא ברשימת התוצאות
        if result["has_tie"]:
            yclade_label.config(text=L(more_result_warning(), more_result_warning()), fg="red")
            if messagebox.askyesno(L("Yclade Warning"), L("There is more than one top-scoring clade.\nDo you want to see the next one?")):
                return run_calculate_clade(Final_clade_index=result["next_index"])

    except Exception as e:
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(tb_str)
        show_failure("Could not complete the Y-DNA analysis.", "לא הצלחתי להשלים את ניתוח ה־Y-DNA.", tb_str)


# ---- השורה שבראש החלון המשותף (progress_bar): תמיד מראה את התוצאה של Y שמוצגת עכשיו, ומאיפה היא
on_result = None  # התוכנה המשולבת: לעדכן את "התוצאות שלי" אחרי כל שינוי בתוצאה


def report_y_result():
    if on_result:
        root.after(50, on_result)
    try:
        name = name_label.cget("text")
    except (NameError, tk.TclError):
        return
    if name:
        source = (last_dna_display or os.path.basename(last_dna_file)) if (user_loaded and last_dna_file) else \
            L("Y-SNP check", "בדיקת ווריאנט") + (" " + last_positive_snp_string[:30].replace("+", "") if last_positive_snp_string else "")
        progress_bar.set_result("y", name, source)
    elif progress_bar.panel is not None and progress_bar.panel.results.get("y", (None,))[0]:
        progress_bar.clear_result("y")  # הייתה תוצאה ועכשיו אין (הסבר מדויק יותר, אם יש, כבר נכתב במקום שבו זה קרה)


def run_calculate_clade(Final_clade_index=0):
    try:
        return _run_calculate_clade(Final_clade_index)
    finally:
        report_y_result()
        progress_bar.idle()


def load_user_dna_file(file_path=None):
    try:
        return _load_user_dna_file(file_path)
    finally:
        report_y_result()
        progress_bar.idle()


# פונקצייה לשמירת התוצאות המלאות של חישוב הענפים החיוביים מ run_calculate_clade
def save_clades_to_file():
    if not last_clades:
        messagebox.showinfo(L("Save", "שמירה"), L("There is no result to save yet.", "עוד אין תוצאה לשמור."))
        return
    file_path = filedialog.asksaveasfilename(
        initialfile=f"{os.path.basename(last_dna_file) if last_dna_file else getattr(last_clades[0], 'name', '')}_yclade_results.txt",
        defaultextension=".txt",
        filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
    )
    if not file_path:
        return
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            import ui_parts
            f.write(ui_parts.report_header(LANG == "he", "Y-DNA", getattr(yfull_tree_data, "version", ""), last_quality,
                                           os.path.basename(last_dna_file) if last_dna_file else ""))
            f.write(clades_report_text(last_dna_file, last_reference_file, last_positive_snp_string, last_clades,
                                       getattr(yfull_tree_data, "version", "")))
        messagebox.showinfo(L("Success"), L(f"Results saved to {file_path}", f"התוצאות נשמרו בקובץ {file_path}"))
    except Exception as e:
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(tb_str)
        show_failure("Could not save the file.", "לא הצלחתי לשמור את הקובץ.", tb_str)


# ------------------------
# פונקצייה לבדיקת שם סניפ או מיקום גנומי בנתוני המשתמש וברפרנס ומה הענף המתאים בוויפול ובאבותינו לווריאנט המבוקש
last_group_details = ""


def show_avotaynu():
    if not last_group_window:
        return
    state, headline, meaning, technical = last_group_window
    if last_alternatives:  # סתירה: שתי האפשרויות
        technical += "".join(f"\n{name}: {_core.ab_verdict(name, last_ab_data, yfull_tree_data)[0]}" for name, *_ in last_alternatives)
    link = (lambda: open_result_links(3)) if (last_ab_link or any(a[3] for a in last_alternatives)) else None
    help_window.groups_window(root.winfo_toplevel(), _core.LANG == "he",
                              L("Jewish groups - the direct paternal line", "קבוצות יהודיות – הקו האבהי הישיר"), state, headline, meaning,
                              L("Open the group on JewishDNA", "פתח את הקבוצה באתר JewishDNA"), link, technical,
                              L(f"Your branch on the direct paternal line: {last_home.get('name', '')}",
                                f"הענף שלך בקו האבהי הישיר: {last_home.get('name', '')}"))


GROUPS_BUTTON = ""
last_group_window = None


def group_info():
    """ללשונית "שושלות יהודיות": (state, headline, meaning, technical, פתיחת הקבוצה או None)"""
    if not last_group_window:
        return None
    state, headline, meaning, technical = last_group_window
    if last_alternatives:  # סתירה: שתי האפשרויות
        technical = (L("Two possibilities (the negative SNPs disagree):", "שתי אפשרויות (הווריאנטים השליליים סותרים):") + "".join(
            f"\n• {name}: {_core.ab_verdict(name, last_ab_data, yfull_tree_data)[0]}" for name, *_ in last_alternatives)
            + "\n\n" + technical)
    link = (lambda: open_result_links(3)) if (last_ab_link or any(a[3] for a in last_alternatives)) else None
    return state, headline, meaning, technical, link


def kohen_info():
    """ללשונית "שושלות יהודיות": (state, כותרת, מזהים בשורה משלהם, פירוט) או None"""
    if not last_kl:
        return None
    state = last_kl[0][0]
    rows = [r for s, r in last_kl if s == state]
    ids = ", ".join(_core.kl_name(r) for r in rows)
    headline = {"in": L("Your branch is inside a Kohen / Levite branch:", "הענף שלך נמצא בתוך ענף של כוהנים / לוויים:"),
                "maybe": L("Your branch may belong to a Kohen / Levite branch:", "ייתכן שהענף שלך שייך לענף של כוהנים / לוויים:"),
                "above": L("Below your branch there is a Kohen / Levite branch - your file does not reach deep enough to tell:",
                           "מתחת לענף שלך יש ענף של כוהנים / לוויים – הקובץ לא מגיע מספיק עמוק כדי לדעת:")}[state]
    details = "\n".join(  # התפוצה והגיל של כל ענף (בלי השורה הטכנית)
        (r.get("where") or "") + (f"  ·  TMRCA ~{r['tmrca']}" if r.get("tmrca") else "") for r in rows)
    return {"in": "in", "maybe": "maybe", "above": "unknown"}[state], headline, ids, details


def search_groups(query, ab_ok):
    """החלק "שושלות יהודיות" בתשובת החיפוש: קבוצת אבותינו (רק כשיש את הרשימה) וענפי כוהנים. (שורות, קישורים)"""
    t = yfull_tree_data
    clades = _last_search.get("clades") or []
    lines, links = [], []
    snp = _last_search.get("snp")
    if snp:  # מוטציה שאינה בעץ של YFull: אשכול כוהנים שמוגדר ב-FTDNA לפיה
        rows = [r for r in kl_rows if (r.get("ftdna") or "").split("-")[-1].upper() == snp]
        if rows:
            lines += [L("✓ This mutation defines a Kohen / Levite cluster (on the FTDNA tree):",
                        "✓ המוטציה הזו מגדירה אשכול של כוהנים / לוויים (בעץ של FTDNA):"),
                      "   " + ", ".join(_core.kl_name(r) for r in rows)]
            links.append((L("Open Leveitavotam", "פתח את 'לבית אבותם'"), _core.KL_SITE))
        return lines, links
    if t is None or not clades:
        return [], []
    for i, clade in enumerate(clades[:3]):
        if len(clades) > 1:
            lines.append(clade + ":")
        if ab_ok:
            try:
                _s, ab_link, category, rows_ab = _core.get_ab_from_clade(clade, last_ab_data, t)
                groups = ", ".join(r["AB-Group"] for r in rows_ab)
                lines.append({
                    "in": L(f"✓ Jewish group on the direct paternal line: {groups}\n   (a group of Jewish families with a common paternal ancestor)",
                            f"✓ קבוצה יהודית בקו האבהי הישיר:\n   {groups}\n   (קבוצה של משפחות יהודיות עם אב קדמון משותף)"),
                    "maybe": L(f"? Probably the Jewish group: {groups}\n   (not verified yet - not enough tests confirm it)",
                               f"? כנראה בקבוצה היהודית:\n   {groups}\n   (עדיין לא מאומת – אין מספיק בדיקות שמאשרות את זה)"),
                }.get(category, L("Jewish groups: ", "קבוצות יהודיות: ") + _core.ab_verdict(clade, last_ab_data, t)[0]))
                if ab_link and i == 0:
                    links.append((L("Open the group on JewishDNA", "פתח את הקבוצה באתר JewishDNA"), ab_link))
            except Exception:
                pass
        kl = _core.kl_match(clade, kl_rows, t)
        if kl:
            state = kl[0][0]
            rows = [r for s, r in kl if s == state]
            lines.append({"in": L("✓ This branch is inside a Kohen / Levite branch:", "✓ הענף הזה נמצא בתוך ענף של כוהנים / לוויים:"),
                          "maybe": L("? This branch may belong to a Kohen / Levite branch:", "? ייתכן שהענף הזה שייך לענף של כוהנים / לוויים:"),
                          "above": L("Below this branch there is a Kohen / Levite branch:", "מתחת לענף הזה יש ענף של כוהנים / לוויים:")}[state])
            lines.append("   " + ", ".join(_core.kl_name(r) for r in rows))
            if i == 0:
                links.append((L("Open Leveitavotam", "פתח את 'לבית אבותם'"), _core.KL_SITE))
    return lines, links


last_dna_display = None
last_quality = None
last_home = {}
kl_rows = []  # ענפי כוהנים ולוויים (לבית אבותם)
last_kl = []  # ענפי הכוהנים שקשורים לתוצאה (ללשונית "שושלות יהודיות")
_last_search = {"clades": []}  # הענפים של החיפוש האחרון (לחלק "שושלות יהודיות" בתשובה)
last_user_data = None
KL_COLORS = {"in": "dark green", "maybe": "#1f4fa0", "above": "gray35"}
display_name = None  # שם הקובץ להצגה, כשהקובץ שנקרא הוא קובץ ביניים (Y ו-MT שחולצו מ-CRAM)
last_full_details = ""  # הטקסט של חלון "כל הפרטים"
last_alternatives = []  # כשהשליליים משנים את התוצאה: [(שם, קישור YFull, קישור FTDNA, קישור קבוצה)] של שתי האפשרויות


def open_result_links(kind):
    """kind: 1 = YFull, 2 = FTDNA, 3 = קבוצת אבותינו. נפתח הענף שמוצג (המשותף, כשיש סתירה).
    כשיש שתי אפשרויות - שואלים אם לפתוח גם אותן (כמו ב-mtDNA: הענף הוודאי, ואחר כך האפשריים)"""
    main = {1: last_yfull_link, 2: last_ftdna_link, 3: last_ab_link}[kind]
    if main:
        webbrowser.open_new(main)
    alts = [(a[0], a[kind]) for a in last_alternatives if a[kind] and a[kind] != main]
    if alts and messagebox.askyesno(
            L("Open branch", "פתיחת ענף"),
            L("Open also the two possibilities (NOT confirmed):\n" + "\n".join(n for n, _l in alts) + " ?",
              "לפתוח גם את שתי האפשרויות (שאינן ודאיות):\n" + "\n".join(n for n, _l in alts) + " ?")):
        for _n, link in alts:
            webbrowser.open_new(link)


# צבע משפט הקבוצה היהודית לפי הקטגוריה
VERDICT_COLORS = {"in": "dark green", "maybe": "#c06000", "old": "gray30", "between": "gray30", "above": "gray30", None: "gray30"}


def show_tree_version():
    """גרסת העץ - באותו מקום ובאותו ניסוח כמו בלשונית mtDNA"""
    t = yfull_tree_data
    if t is None:
        return
    version = str(t.version).replace("( !!!)", "").strip()
    newer = "( !!!)" in str(t.version)
    tree_label.config(text=L(f"Result according to the YFull tree: version {version}  |  {len(t.graph):,} branches" + ("   · a newer tree is available - update from the 'Data & settings' menu" if newer else ""),
                             f"התוצאה לפי העץ של YFull: גרסה {version}  |  {len(t.graph):,} ענפים" + ("   · יש גרסה חדשה יותר של העץ – אפשר לעדכן בתפריט 'נתונים והגדרות'" if newer else "")))


def show_reference_info(ref_path, info):
    reference_loading_label.config(fg="blue", text=L(
        f"Reference: {os.path.basename(ref_path)}\nVariants: {len(reference_positions_dict):,}\nType: {info['ref']}\nDate: {info['creation_date']}",
        f"קובץ: {os.path.basename(ref_path)}\nמספר ווריאנטים: {len(reference_positions_dict):,}\nסוג: {info['ref']}\nתאריך: {info['creation_date']}"))


def check_on_ftdna():
    """כפתור: ממשיכים לרדת בעץ של FTDNA מהענף שנמצא ב-YFull. נשלח רק שם הענף"""
    if not (last_home or {}).get("name") or not user_evidence:
        return
    import ui_wait
    positives, negatives = user_evidence
    progress_bar.work(L("Checking on the FTDNA Discover tree ...", "בודק בעץ של FTDNA Discover ..."))
    try:
        res = ui_wait.run(root, _core.ftdna_descend, last_home["name"], positives, negatives, yfull_tree_data)
    except Exception:
        progress_bar.idle()
        show_failure("The FTDNA Discover check failed.", "הבדיקה בעץ FTDNA Discover נכשלה.", traceback.format_exc())
        return
    progress_bar.idle()
    text = _core.ftdna_descend_text(res)
    if res["start"] and messagebox.askyesno("FTDNA Discover", text + "\n\n" + L("Open the branch on the FTDNA site?", "לפתוח את הענף באתר של FTDNA?")):
        webbrowser.open_new(f"https://discover.familytreedna.com/y-dna/{res['node']['name']}/tree/")
    elif not res["start"]:
        messagebox.showinfo("FTDNA Discover", text)


def show_details():
    """"כל הפרטים": הלשונית הפנימית של הפירוט (כמו בלשונית mtDNA)"""
    try:
        details_nb.select(0)
    except (NameError, tk.TclError):
        pass


def show_result_buttons():
    """שורות הכפתורים מתחת לתוצאה (באותו סדר כמו בלשונית mtDNA): הקבוצות צמוד לתוצאה"""
    # הבדיקה בעץ FTDNA - רק כשיש קובץ דנ"א (בלי קובץ אין מה לבדוק)
    btn_ftdna_check.pack_forget()
    header.show_buttons((btn_details,), (btn_yfull, btn_ftdna, btn_save_results) +
                        ((btn_ftdna_check,) if user_loaded and user_evidence and _core.FTDNA_DESCEND_ENABLED else ()))
    details_nb.pack(fill="both", expand=True, pady=(10, 0))


def hide_result_buttons():
    try:
        header.hide_buttons((btn_ab, btn_details, btn_yfull, btn_ftdna, btn_save_results, btn_ftdna_check))
        details_nb.pack_forget()
    except NameError:
        pass


def show_no_data(text):
    """אין בקובץ נתונים לקו הזה: הסבר ברור במקום התוצאה"""
    show_result(warning=text, level="orange")
    hide_result_buttons()
    yclade_label.config(text="")


def show_result(name="", verdict="", category=None, warning="", level="red", evidence=""):
    try:  # לפני שיש תוצאה: הודעה אחת באמצע, במקום שטח ריק
        if name or warning:
            empty_label.pack_forget()
        else:
            empty_label.pack(fill="x", pady=40, before=header)
    except (NameError, tk.TclError):
        pass
    if not name:
        try:
            header.set_age()
        except NameError:
            pass
    """שם הענף (גדול), משפט הקבוצה היהודית, כמה חיוביים מול שליליים, ואזהרה על סתירה. בלי פרמטרים - ניקוי"""
    global last_home
    last_home = {"name": name, "warning": warning, "level": level, "evidence": evidence}  # למסך "התוצאות שלי"
    try:
        name_label.config(text=name)
        evidence_label.config(text=evidence, fg="dark green")
        warning_label.config(text=warning, fg="#c05800" if level == "orange" else "red")
    except (NameError, tk.TclError):
        pass


_snp_to_clades = {}
_search_ref = {}


import threading as _threading
_search_ref_lock = _threading.Lock()


def preload_search_reference(with_back=False):
    """טוען את הרפרנס לחיפוש בעץ (hg38) - בלי חלונות, אפשר מתהליכון רקע. נקרא כבר בפתיחת התוכנה,
    כדי שהחיפוש הראשון לא יחכה. בטוח לקריאה מכמה מקומות (נעילה)"""
    import threading, time
    if threading.current_thread() is not threading.main_thread():
        while tree_loading:  # ברקע: לא מתחרים בטעינת העץ
            time.sleep(0.2)
    with _search_ref_lock:
        if "ref" not in _search_ref and snps_hg38_path:
            cur = current_reference  # אם הקובץ הפתוח כבר טען את אותו רפרנס (hg38, בלי המרה) - משתמשים בו
            if cur is not None and getattr(cur, "path", None) == snps_hg38_path and not getattr(cur, "lifted", False):
                _search_ref["ref"] = cur
            else:
                _search_ref["ref"] = load_reference_data(snps_hg38_path, False, progress=lambda n: None)
            _search_ref["lift"] = _core.get_hg38_to_hg19_y_liftover()
        if with_back and "back" not in _search_ref and "ref" in _search_ref:
            ref, lift, back = _search_ref["ref"], _search_ref["lift"], {}
            for p38 in ref.positions.keys():
                hit = lift.convert(p38)
                if hit:
                    back[hit[0]] = p38
            _search_ref["back"] = back
    return _search_ref.get("ref")


def _search_reference():
    """הרפרנס המלא (hg38) לחיפוש בעץ. בדרך כלל כבר נטען ברקע בפתיחה; אם לא - נטען עכשיו, ברקע, והחלון ממשיך להגיב"""
    if "ref" not in _search_ref and snps_hg38_path:
        import ui_wait
        progress_bar.work(L("Preparing the search (only the first time) ...", "מכין את החיפוש (רק בפעם הראשונה) ..."))
        try:
            ui_wait.run(root, preload_search_reference)
        finally:
            progress_bar.idle()
    return _search_ref.get("ref")


def _hg19_to_hg38(pos):
    if "back" not in _search_ref:  # המרה הפוכה: רק למיקומים שיש ברפרנס (פעם אחת, ברקע)
        import ui_wait
        ui_wait.run(root, preload_search_reference, True)
    return _search_ref["back"].get(pos)


def _path_of(t, clade):
    path, node = [], clade
    while node is not None:
        path.append(node)
        node = next(iter(t.graph.predecessors(node)), None)
    return path[::-1]


def _file_lines(pos, build, ref_letter, alt):
    """שורות "בקובץ שלך" למיקום (בכל מצב: גם מיקום בלי שם, וגם מוטציה שאינה בעץ)"""
    if not (user_loaded and last_user_data is not None):
        return []
    user = last_user_data
    file_build = user.ref_type or (user.file_info or {}).get("ref")
    fpos = pos
    if file_build != build:
        lift = _search_ref.get("lift")
        hit = lift.convert(pos) if (lift and build == "hg38" and file_build == "hg19") else None
        if not hit:
            return ["", L(f"In your file: cannot be compared (the file is {file_build}, the position is {build})",
                          f"בקובץ שלך: אי אפשר להשוות (הקובץ ב־{file_build}, המיקום ב־{build})")]
        fpos = hit[0]
    try:
        import ui_wait
        state, detail = ui_wait.run(root, _core.position_in_file, user, fpos, ref_letter, alt)
    except Exception as e:
        return ["", L(f"In your file: could not be checked ({e})", f"בקובץ שלך: לא ניתן לבדוק ({e})")]
    text = {"derived": L("In your file: ✓ different from the reference (you have a mutation here)",
                         "בקובץ שלך: ✓ שונה מהרפרנס (יש לך מוטציה כאן)") if not alt else
                       L("In your file: ✓ you have it", "בקובץ שלך: ✓ יש לך את המוטציה הזו"),
            "ancestral": L("In your file: ✗ like the reference (no mutation here)", "בקובץ שלך: ✗ כמו ברפרנס (אין כאן מוטציה)"),
            "unclear": L("In your file: not clear (the reads do not agree)", "בקובץ שלך: לא ברור (הקריאות לא מסכימות)"),
            "not tested": L("In your file: this position was not tested", "בקובץ שלך: המיקום הזה לא נבדק")}[state]
    out = ["", text]
    if detail:
        out.append(L("Reads / letter in the file:", "הקריאות / האות בקובץ:"))
        out.append(f"{detail}")
    return out


def app_lang_he():
    import app_lang
    return app_lang.LANG == "he"


def search_lookup(query, build="hg38"):
    """חיפוש בעץ (לשונית "חיפוש בעץ"): לאיזה ענף שייכת מוטציה / מיקום / שם ענף, האם יהודי, ומה בקובץ שלך.
    לא משנה את התוצאה של המשתמש. build: הרפרנס של מיקום שהוקלד. מחזיר (טקסט, [(שם קישור, כתובת)])"""
    _last_search["clades"] = []
    _last_search["snp"] = None
    q = query.strip().upper()[:40]
    t = yfull_tree_data
    if not q or t is None:
        return L("The Y-DNA tree is not loaded yet.", "העץ של Y-DNA עדיין לא נטען."), []
    if not _snp_to_clades:
        for clade, snps in t.clade_snps.items():
            for snp_name in snps:
                _snp_to_clades.setdefault(snp_name, []).append(clade)
    ref = _search_reference()
    lift = _search_ref.get("lift")
    pos38, rows = None, []
    if ref is not None:
        pos38 = (int(q) if build == "hg38" else _hg19_to_hg38(int(q))) if q.isdigit() else ref.names.get(q)
        rows = [r for r in (ref.positions.get(pos38) or []) if isinstance(r, dict)] if pos38 else []
    lines = []
    if pos38:
        hit = lift.convert(pos38) if lift else None
        change = f"{rows[0].get('ref')}→{rows[0].get('alt')}" if rows else ""
        # שורה לכל ערך: תווית בעברית ואחריה ערך אחד, כדי שסדר הקריאה לא יתבלבל
        # כותרת בעברית, ומתחתיה שורה טכנית בלי עברית - כך סדר הקריאה לא מתבלבל
        lines.append(L("Position and change:", "מיקום ושינוי:"))
        lines.append(f"hg38: {pos38:,}   ·   hg19: {hit[0]:,}" if hit else f"hg38: {pos38:,}   ·   hg19: -")
        if change:
            lines[-1] += f"   ·   {change}"
    if q.isdigit() and not rows:
        # מיקום בלי שם: האות ברפרנס, ומה יש בקובץ הפתוח (אם יש)
        letter = _core.reference_letter(int(q), build)
        lines = [L(f"No known Y mutation at position {q} ({build}).", f"אין מוטציה ידועה של Y במיקום {q} ({build})."),
                 L("The letter in the reference:", "האות ברפרנס:"), f"{build}: {int(q):,}   ·   {letter or '?'}"]
        lines += _file_lines(int(q), build, letter, None)
        return "\n".join(lines), []
    clades, snp = ([q], None) if q in t.graph else ([], None)
    for name in [q] + [r["name"] for r in rows if r.get("name")]:
        if clades:
            break
        canon = t.snp_aliases.get(name, name)
        if canon in _snp_to_clades:
            clades, snp = list(_snp_to_clades[canon]), canon.split("/")[0]
    if not clades and pos38 and rows:
        # מוטציה עם שם ומיקום, שאינה בעץ של YFull (למשל רק בעץ של FTDNA): המיקום, השינוי, ומה יש בקובץ
        lines.insert(0, L(f"'{q}' is not on the YFull tree (it may be on the FTDNA tree).",
                          f"'{q}' לא נמצא בעץ של YFull (ייתכן שהוא בעץ של FTDNA)."))
        lines += _file_lines(pos38, "hg38", rows[0].get("ref"), rows[0].get("alt"))
        _last_search["snp"] = q  # אשכול כוהנים שמוגדר רק ב-FTDNA לפי ה-SNP הזה (ללשונית / למסגרת "שושלות יהודיות")
        return "\n".join(lines), [(L("Open in FTDNA Discover", "פתח ב־FTDNA Discover"),
                                   f"https://discover.familytreedna.com/y-dna/{q[:1].upper()}-{q}/tree/")] if q[:1].isalpha() else []
    if not clades:
        return L(f"'{q}' was not found in the YFull tree. Type a SNP name (for example Y3088), a position, or a branch "
                 "(for example J-FT245638).",
                 f"'{q}' לא נמצא בעץ של YFull. אפשר להקליד שם של מוטציה (למשל Y3088), מיקום, או שם של ענף (למשל J-FT245638)."), []
    clades.sort(key=lambda c: (not c.endswith("-" + (snp or q)), c))  # הענף שקרוי על שם המוטציה - ראשון
    _last_search["clades"] = list(clades)
    mine = (last_home.get("name") or "").rstrip("*") if (user_loaded and last_dna_file) else ""  # רק כשפתוח קובץ
    mine_path = set(_path_of(t, mine)) if mine in t.graph else set()
    if len(clades) > 1:
        lines.append(L(f"{snp} appears on {len(clades)} branches: the same change happened independently more than once, "
                       "so by itself it is not enough to decide a branch.",
                       f"{snp} מופיעה ב־{len(clades)} ענפים: אותו שינוי קרה בעץ יותר מפעם אחת, באופן בלתי תלוי, "
                       "ולכן היא לבדה לא מספיקה כדי לקבוע ענף."))
    if last_ab_data is None:
        try:
            get_ab_data()
        except Exception:
            pass
    links = []
    for i, clade in enumerate(clades):
        path = _path_of(t, clade)
        lines.append("")
        shown = q if (snp and q != snp and q.isalnum() and not q.isdigit()) else snp  # השם שהמשתמש הקליד
        head = (L(f"{shown} defines the branch {clade}", f"{shown} מגדירה את הענף {clade}") if snp
                else L(f"The branch {clade}", f"הענף {clade}"))
        if mine_path and (clade in mine_path or mine in path):
            head += L("  ← this is the one on your line", "  ← זה הענף שבקו שלך")
        lines.append(("■ " if len(clades) > 1 else "") + head)
        if snp and shown != snp:  # השם הראשי ב-YFull, בשורה משלו (כדי שהעברית והאנגלית לא יתערבבו)
            lines.append(L(f"(also called {snp})", "(נקראת גם:") + ("" if not app_lang_he() else f" {snp})"))
        age = t.clade_age_infos.get(clade)
        if age:
            lines.append(L(f"Formed about {age.formed:,} years ago; common ancestor about {age.most_recent_common_ancestor:,} years ago",
                           f"נוצר לפני כ־{age.formed:,} שנה; אב משותף לפני כ־{age.most_recent_common_ancestor:,} שנה"))
        lines.append(L(f"▸ Path in the tree ({len(path) - 1} branches, top to bottom)",
                       f"▸ המסלול בעץ ({len(path) - 1} ענפים, מלמעלה למטה)"))
        lines += [f"  › {node}" for node in path[1:]]
        if i == 0:
            links[:0] = [(L("Open in YFull", "פתח ב־YFull"), f"https://www.yfull.com/tree/{clade}/"),
                         (L("Open in FTDNA Discover", "פתח ב־FTDNA Discover"), f"https://discover.familytreedna.com/y-dna/{clade}/tree/")]
    if user_loaded and reference_loaded:  # יש קובץ: מה יש בו
        names = [q] + (t.snp_aliases.get(snp, snp).split("/") if snp else [])
        user_row = next((u for u in (lookup_snp(n, reference_positions_dict, reference_names_dict, user_snps_dict, True)[1]
                                     for n in names) if u), None)
        lines.append("")
        if user_row:
            reads = sum(int(x.split(":")[1]) for x in str(user_row.get("reads", "")).split() if ":" in x)
            strength = "" if not user_row.get("reads") else (
                L(" - strong evidence", " – ראיה חזקה") if reads >= 10 else L(" - fair evidence", " – ראיה סבירה") if reads >= 3
                else L(f" - only {reads} read(s), weak evidence", f" – רק {reads} קריאות, ראיה חלשה"))
            lines.append({"Yes": L(f"In your file: ✓ you have it{strength}", f"בקובץ שלך: ✓ יש לך את המוטציה הזו{strength}"),
                          "No": L(f"In your file: ✗ you do not have it (the original letter was found){strength}",
                                  f"בקובץ שלך: ✗ אין לך את המוטציה הזו (נמצאה האות המקורית){strength}")}.get(
                user_row.get("is_positive"), L("In your file: not clear (not enough reads)", "בקובץ שלך: לא ברור (אין מספיק קריאות)")))
        else:
            lines.append(L("In your file: this position was not tested", "בקובץ שלך: המיקום הזה לא נבדק"))
        if mine_path:
            c = clades[0]
            rel = (L(f"{c} is on the path to your branch ({mine}) - you are expected to have it.",
                     f"{c} נמצא במסלול לענף שלך ({mine}) – צפוי שיהיה לך.") if c in mine_path else
                   L(f"{c} is a younger sub-branch under your branch ({mine}).", f"{c} הוא תת־ענף צעיר יותר מתחת לענף שלך ({mine}).")
                   if mine in _path_of(t, c) else
                   L(f"{c} is on another branch of the tree, not on the line of your branch ({mine}).",
                     f"{c} נמצא בענף אחר של העץ, לא בקו של הענף שלך ({mine})."))
            lines.append(L("Link to your branch: ", "הקשר לענף שלך: ") + rel)
    return "\n".join(lines), links


def build(parent):
    """בניית לשונית Y-DNA בתוך parent (מסגרת בתוכנה)"""
    global name_label, warning_label, evidence_label, btn_ab, btn_ftdna, btn_save_results, btn_details, btn_yfull
    global dna_loading_label, reference_loading_label, result_label, result_var, root, yclade_label, header, GROUPS_BUTTON
    global LANG, main_col
    import ui_parts
    LANG = app_lang.use(app_lang.LANG or app_lang.get_lang(yda_dir_path))
    root = parent
    he = LANG == "he"
    anchor, justify = ("e", "right") if he else ("w", "left")

    # התוצאה (רחב), ובצד צר - הקובץ והרפרנס. בעברית הצד בשמאל
    main_c, side_c = (2, 0) if he else (0, 2)
    root.grid_columnconfigure(main_c, weight=1)
    root.grid_columnconfigure(side_c, weight=0, minsize=290)
    root.grid_rowconfigure(0, weight=1)
    main_col = tk.Frame(root, padx=14, pady=10)
    main_col.grid(row=0, column=main_c, sticky="nsew")
    ttk.Separator(root, orient="vertical").grid(row=0, column=1, sticky="ns", padx=4)
    side_col = tk.Frame(root)
    side_col.grid(row=0, column=side_c, sticky="nsew", padx=8, pady=8)

    yclade_label = tk.Label(main_col, text="", fg="gray35", font=("Arial", 9), anchor=anchor)
    yclade_label.pack(fill="x")
    header = ui_parts.ResultHeader(main_col, he)
    header.pack(fill="x")
    global empty_label, tree_label
    empty_label = tk.Label(main_col, text=L("No file has been opened yet. Open a DNA file with the button at the top,\n"
                                            "or look up a mutation in the 'Search the tree' tab.",
                                            "עוד לא נפתח קובץ. אפשר לפתוח קובץ דנ״א בכפתור שלמעלה,\n"
                                            "או לחפש מוטציה בלשונית 'חיפוש בעץ'."), fg="gray35", font=("Arial", 12))
    empty_label.pack(fill="x", pady=40, before=header)
    tree_label = tk.Label(main_col, text="", fg="gray30", anchor=anchor)
    tree_label.pack(side="bottom", fill="x", pady=(6, 0))
    name_label, evidence_label, warning_label = header.name, header.line, header.warn
    result_label = header.details
    result_var = hebrew_ui.DisplayVar(root)
    result_label.config(textvariable=result_var)
    result_var.label = result_label

    GROUPS_BUTTON = L("Check membership in Jewish groups\non the direct paternal line (AB)",
                      "בדיקת השתייכות לקבוצות יהודיות\nבקו האבהי הישיר (AB)")
    btn_ab = tk.Button(root, text=GROUPS_BUTTON, command=show_avotaynu)
    btn_details = tk.Button(root, text=L("Details (for experts)", "פירוט (למומחים)"), command=show_details)
    # "כל הפרטים" - בלשוניות פנימיות מתחת לתוצאה, באותה צורה כמו בלשונית mtDNA (מוצגות רק כשיש תוצאה)
    global details_nb, set_details_text, set_branches_text
    details_nb = ttk.Notebook(main_col)
    f_details, set_details_text = help_window.text_panel(details_nb, he)
    f_branches, set_branches_text = help_window.text_panel(details_nb, he, plain=True)
    details_nb.add(f_details, text=L("  Details (for experts)  ", "  פירוט (למומחים)  "))
    details_nb.add(f_branches, text=L("  Candidate branches (experts)  ", "  ענפים מועמדים (למומחים)  "))
    btn_yfull = tk.Button(root, text=L("Open in YFull", "פתח ב־YFull"), command=lambda: open_result_links(1))
    btn_ftdna = tk.Button(root, text=L("Open in FTDNA Discover", "פתח ב־FTDNA Discover"), command=lambda: open_result_links(2))
    global btn_ftdna_check
    btn_ftdna_check = tk.Button(root, text=L("Check the branch on the FTDNA Discover tree\n(needs internet)",
                                             "בדיקת הענף בעץ FTDNA Discover\n(דורש אינטרנט)"), command=check_on_ftdna)
    btn_save_results = tk.Button(root, text=L("Save branches to TXT", "שמור ענפים לקובץ TXT"), command=save_clades_to_file)

    def side_title(text):
        tk.Label(side_col, text=text, font=("Arial", 11, "bold"), fg="gray25", anchor=anchor).pack(fill="x", pady=(6, 0))

    side_title(L("User DNA file", "קובץ הדנ\"א"))
    dna_loading_label = tk.Label(side_col, text="—", fg="gray45", wraplength=270, justify=justify, anchor=anchor)
    dna_loading_label.pack(fill="x")
    side_title(L("Reference file", "קובץ הרפרנס"))
    reference_loading_label = tk.Label(side_col, text="—", fg="gray45", wraplength=270,
                                       justify=justify, anchor=anchor)
    reference_loading_label.pack(fill="x")

    if reference_loaded and last_reference_file and last_ref_file_info:  # אחרי החלפת שפה: הרפרנס כבר טעון
        show_reference_info(last_reference_file, last_ref_file_info)
    show_tree_version()
    root.after(100, get_required_files)
