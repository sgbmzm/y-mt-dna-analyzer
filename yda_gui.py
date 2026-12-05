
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
            "The Y-DNA part needs yda_gui.py (the window) and yda_core.py (the logic) in the same folder.\n"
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


def L(en, he=None):
    """טקסט בשפה הנוכחית. he=None: התרגום מהמילון HE. (רגיל - התצוגה עצמה מטופלת ב-hebrew_ui / tk_hebrew_fix)"""
    if LANG != "he":
        return en
    return he if he is not None else HE.get(en, en)


# פונקצייה להצגת המידע על התוכנה
def update_required_files():
    # שאלה למשתמש האם מעוניין להוריד את הקבצים
    proceed = messagebox.askyesno(
        L("Download Files"),
        L("Are you sure you want to download/update required files?")
    )
    if not proceed:
        messagebox.showinfo(L("Download canceled"), L("The download was canceled."))
        return

    # ממשג גרפי להצגת התקדמות ההורדה
    dl_bar = ttk.Progressbar(root, length=200, maximum=len(REQUIRED_FILES_DOWNLOAD))
    dl_bar.grid(in_=main_col, row=3, column=0, padx=5, pady=5)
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
        tk.Label(root, text=L("!!!!!!! Required files are missing !!!!!!!!\nThe software is useless without these files\nconnect to the internet and download them from the menu"), fg="blue", bg="yellow").grid(in_=main_col, row=3, column=0, padx=5, pady=5)

    # אם יש את כל הקבצים הדרושים טוענים את עץ וייפול לשימוש בתוכנה כולל מידע על הגרסה
    if is_required_files_exist:
        import ui_wait  # בניית העץ (כשתי שניות): ברקע, והחלון ממשיך להגיב
        yfull_tree_data = ui_wait.run(root, load_yfull_tree, paths)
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
    last_clades = []
    user_evidence = None
    user_snps_dict = {}
    last_positive_snp_string = ""
    last_dna_file = ""
    user_loaded = False
    result_var.set("")
    show_result()
    hide_result_buttons()
    dna_loading_label.config(text=L("No DNA_file loaded"), fg="red")
    yclade_label.config(text=L("Check SNP or load DNA-file"), fg="red")
    user_result_var.set("")
    user_result_label.config(text="", bg=user_result_label.master.cget("bg"))
    btn_unload_dna.grid_forget()
    progress_bar.clear_result("y", L("none (cleared)", "אין (נוקה)"))
    last_dna_file_info = ""
    last_yfull_link = ""
    last_ftdna_link = ""
    last_ab_link = None
    last_alternatives.clear()


# פונקצייה לביטול טעינת קובץ הרפרנס
def unload_ref():
    global reference_positions_dict, reference_names_dict, last_reference_file, last_ref_file_info, reference_loaded, current_reference
    reference_positions_dict = {}
    reference_names_dict = {}
    current_reference = None
    last_reference_file = ""
    last_ref_file_info = ""
    reference_loaded = False
    reference_loading_label.config(text=L("No reference_file loaded"), fg="red")
    btn_unload_ref.grid_forget()
    ref_result_var.set("")
    ref_result_label.config(text="", bg=ref_result_label.master.cget("bg"))
    reset_user() # מוסיפים ביטול של טעינת קובץ המשתמש כי בלי רפרנס אי אפשר להציג נתוני משתמש


# פונקצייה לאפשרות חיפוש הענף המשותף לשני ווריאנטים. אפשרות זו נמצאת בתפריט
def searc_lca():

    try:
        # קבלת הקלט מהמשתמש
        search_input_raw = htk.entry_get(entry_search)  # לדוגמה: "l243, zs222"
        # הופכים את הקלט לרשימה. לדוגמא: [L243, ZS222]
        lca_snps_input = [snp.strip().upper() for snp in search_input_raw.split(",") if snp.strip()]

        # בדיקה אם יש לפחות שני ערכים. רק אם יש אפשר להמשיך
        if len(lca_snps_input) < 2:
            messagebox.showwarning(L("Invalid input MRCA"), L("The search box should contain at least two variant names, separated by a comma.\nFor example: L243, ZS222"))
            return  # לא ממשיכים עם הפונקציה

        # מציאת האב האחרון המשותף לכל הווריאנטים שברשימה וקבלת המידע המלא על הענף
        lca_node, lca_info = find_mrca(yfull_tree_data, lca_snps_input)

        # הצגת התוצאה למשתמש
        messagebox.showinfo("MRCA", L(f"for: {lca_snps_input}\nCommon clade is: {lca_node}\nformed: {lca_info.formed}\nTMRCA: {lca_info.most_recent_common_ancestor}",
                                      f"עבור: {lca_snps_input}\nהענף המשותף: {lca_node}\nנוצר: {lca_info.formed}\nאב משותף (TMRCA): {lca_info.most_recent_common_ancestor}"))

    # שגיאה יכולה להיות או בגלל שאין בעץ ווריאנט כמו שהוזן או בגלל שהוזנו ערכים לא תקינים כגון מספרים ומילים שונות
    except Exception as e:
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(tb_str)
        messagebox.showerror("searc_lca Error", f"{e}")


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

    busy(reference_loading_label, L(f"Loading the reference {os.path.basename(ref_path)} ...", f"טוען את הרפרנס {os.path.basename(ref_path)} ..."))

    def progress(n_rows):
        if progress_bar.active():
            busy(reference_loading_label, L(f"Preparing the reference {os.path.basename(ref_path)} (only the first time): {n_rows:,} rows ...",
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
        (None if COMBINED else btn_unload_ref.grid(in_=side_col, row=5, column=0, pady=(2, 8)))

    except Exception as e:
        reference_positions_dict = {}
        reference_names_dict = {}
        current_reference = None
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(tb_str)
        messagebox.showerror("load_reference Error", f"Failed to load reference: {tb_str}")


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
        messagebox.showerror("BAM Error", str(e))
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
        busy(dna_loading_label, L("Waiting for Loading reference for this file ..."))
        busy(yclade_label, L("Waiting for Loading reference & DNA-file ..."))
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

    busy(dna_loading_label, L(f"Reading the file for Y-DNA: {os.path.basename(file_path)} ...", f"קורא את הקובץ ל-Y-DNA: {os.path.basename(file_path)} ..."))

    user_snps_dict = {}

    def progress(n, stage="reads", total=None):
        if stage == "positions":
            busy(dna_loading_label, L(f"Checking the BAM positions: {n:,}" + (f" of {total:,}" if total else "") + " ...",
                                      f"בודק את המיקומים ב-BAM: {n:,}" + (f" מתוך {total:,}" if total else "") + " ..."), n, total)
        else:
            busy(dna_loading_label, L(f"Reading the BAM: {n:,} Y-reads ...", f"קורא את ה-BAM: {n:,} קריאות של Y ..."))

    try:
        # קריאת הקובץ. אם זה VCF עם כמה נדגמים פותחים חלון לבחירת נדגם
        user = read_user_dna_file(file_path, last_dna_file_info, is_bam, ref_auto_detect, current_reference,
                                  choose_sample=lambda names: ask_user_sample(names), progress=progress)
        user_snps_dict = user.user_snps_dict
        last_positive_snp_string = user.positive_snp_string
        busy(dna_loading_label, L("Preparing the Y-DNA result ...", "מכין את התוצאה של Y-DNA ..."))
        # הווריאנטים החיוביים והשליליים בשמות של עץ YFull, לבדיקת התוצאה (לא משתתפים בחישוב הענף)
        global user_evidence
        import ui_wait  # בקובץ BAM יש מיליוני שמות: החישוב בתהליך צדדי, והחלון ממשיך להתעדכן
        user_evidence = ui_wait.run(root, lambda: (canonical_snps(user.positive_snps, yfull_tree_data),
                                                   canonical_snps(user.negative_snps, yfull_tree_data)))

        user.display_name = display_name
        global last_dna_display, last_quality
        last_quality = user.quality()
        last_dna_display = display_name
        dna_loading_label.config(fg="blue", text=L(user.summary_text(), user.summary_text()))
        user_loaded = True
        root.update()  # לצייר את החלון לפני חישוב הענף

        # אם יש פחות ממאה ווריאנטים חיוביים זה אומר שיש בעיה ואין מה לחשב את ענף וייפול המתאים
        if len(user.positive_snps) >= MIN_POSITIVE_SNPS_FOR_CLADE:
            run_calculate_clade()
        else:
            yclade_label.config(text=L("female / incorrect reference \n(Too little Y positive variants)"), fg="red")
            show_no_data(L("This file has almost no Y-chromosome data, so the paternal branch cannot be found.\n"
                           "This happens with a woman's file, or when the test does not include Y.",
                           "בקובץ הזה כמעט אין נתונים של כרומוזום Y, ולכן אי אפשר לקבוע את הענף האבהי.\n"
                           "זה קורה בקובץ של אישה, או כשהבדיקה אינה כוללת את Y."))
            progress_bar.clear_result("y", L("too few Y variants (a woman, or a wrong reference)", "מעט מדי ווריאנטים של Y (אישה, או רפרנס לא נכון)"))

        # הצבת כפתור ביטול הטעינה
        (None if COMBINED else btn_unload_dna.grid(in_=side_col, row=2, column=0, pady=(2, 8)))

    except NotDnaZipError as e: # קובץ זיפ שאינו קובץ דנ"א - מציגים הודעה ברורה בלי פירוט טכני
        messagebox.showerror(L("Error"), str(e))
        dna_loading_label.config(text="")
        yclade_label.config(text=L("Check SNP or load DNA-file"), fg="red")
    except Exception as e:
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(tb_str)
        messagebox.showerror("load_user_dna_file Error", f"Failed reading file: {tb_str}")
        dna_loading_label.config(text="")
        yclade_label.config(text=L("Check SNP or load DNA-file"), fg="red")


# פונקציה שטוענת את הנתונים על קבוצות אבותינו וענפי הצאצאים שלהם (רק פעם אחת)
def get_ab_data():
    global last_ab_data
    if last_ab_data: #  אם כבר הנתונים נטענו אין צורך לטעון אותם שוב מהקובץ
        return
    last_ab_data = load_ab_data(ab_groups_snp_path, yfull_tree_data)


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
        busy(yclade_label, L("Calculating the Y-DNA branch ...", "מחשב את הענף של Y-DNA ..."))
        root.update()

        # קריאה ל־yclade עם מחרוזת אחת
        try:
            clades = yda_find_clade(last_positive_snp_string, yfull_tree_data)

        except Exception as e:
            tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
            print(tb_str)
            messagebox.showerror("yda_find_clade in run_calculate_clade Error", f"find_clade failed: {tb_str}")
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
        if conflict:
            last_full_details = result["warning"] + "\n\n" + last_full_details
        show_result(result["name"] + ("*" if result.get("paragroup") else ""), warning=result.get("warning", ""),
                    level="red" if conflict else result.get("warning_level", "red"), evidence=result.get("evidence", ""))
        result_var.set(result["details"])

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
        messagebox.showerror("run_calculate_clade Error", tb_str)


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


def check_search_input(*args, **kwargs):
    try:
        return _check_search_input(*args, **kwargs)
    finally:
        progress_bar.idle()  # בלי זה הפס למעלה נשאר "תקוע" על טעינת הרפרנס / חישוב הענף


def load_user_dna_file(file_path=None):
    try:
        return _load_user_dna_file(file_path)
    finally:
        report_y_result()
        progress_bar.idle()


# פונקצייה לשמירת התוצאות המלאות של חישוב הענפים החיוביים מ run_calculate_clade
def save_clades_to_file():
    if not last_clades:
        messagebox.showerror("save_clades_to_file Error", L("No Clades to save."))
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
            f.write(clades_report_text(last_dna_file, last_reference_file, last_positive_snp_string, last_clades,
                                       getattr(yfull_tree_data, "version", "")))
        messagebox.showinfo(L("Success"), L(f"Results saved to {file_path}", f"התוצאות נשמרו בקובץ {file_path}"))
    except Exception as e:
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(tb_str)
        messagebox.showerror("save_clades_to_file Error", f"Failed to save file: {tb_str}")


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
    help_window.groups_window(root.winfo_toplevel(), _core.LANG == "he", GROUPS_BUTTON, state, headline, meaning,
                              L("Open the group on JewishDNA", "פתח את הקבוצה באתר JewishDNA"), link, technical,
                              L(f"Your branch on the direct paternal line: {last_home.get('name', '')}",
                                f"הענף שלך בקו האבהי הישיר: {last_home.get('name', '')}"))


GROUPS_BUTTON = ""
last_group_window = None


last_dna_display = None
last_quality = None
last_home = {}
COMBINED = False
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


def busy(label, text, value=None, maximum=None):
    """הודעה על עבודה שרצה. בחלון המשותף - בפס ההתקדמות שבראש החלון (והתווית המקומית ריקה), אחרת - בתווית"""
    if progress_bar.active():
        label.config(text="")
        progress_bar.say(text, value, maximum)
    else:
        label.config(text=text, fg="green")
    root.update()


def show_reference_info(ref_path, info):
    reference_loading_label.config(fg="blue", text=L(
        f"Reference: {os.path.basename(ref_path)}\nVariants: {len(reference_positions_dict):,}\nType: {info['ref']}\nDate: {info['creation_date']}",
        f"קובץ: {os.path.basename(ref_path)}\nמספר ווריאנטים: {len(reference_positions_dict):,}\nסוג: {info['ref']}\nתאריך: {info['creation_date']}"))


def show_result_buttons():
    """שורת הכפתורים מתחת לתוצאה (באותו סדר כמו בלשונית mtDNA): הקבוצות צמוד לתוצאה"""
    hide_result_buttons()
    side = "right" if LANG == "he" else "left"
    rows = buttons_row.winfo_children()
    if not rows:  # שתי שורות, כדי שייכנסו גם בחלון צר
        rows = [tk.Frame(buttons_row), tk.Frame(buttons_row)]
        for r in rows:
            r.pack()
    for b in (btn_ab, btn_details):
        b.pack(in_=rows[0], side=side, padx=4, pady=2)
    for b in (btn_yfull, btn_ftdna, btn_save_results):
        b.pack(in_=rows[1], side=side, padx=4, pady=2)


def hide_result_buttons():
    for b in (btn_ab, btn_details, btn_yfull, btn_ftdna, btn_save_results):
        try:
            b.pack_forget()
        except (NameError, tk.TclError):
            pass


def show_no_data(text):
    """אין בקובץ נתונים לקו הזה: הסבר ברור במקום התוצאה"""
    show_result(warning=text, level="orange")
    hide_result_buttons()
    yclade_label.config(text="")


def show_result(name="", verdict="", category=None, warning="", level="red", evidence=""):
    """שם הענף (גדול), משפט הקבוצה היהודית, כמה חיוביים מול שליליים, ואזהרה על סתירה. בלי פרמטרים - ניקוי"""
    global last_home
    last_home = {"name": name, "warning": warning, "level": level, "evidence": evidence}  # למסך "התוצאות שלי"
    try:
        name_label.config(text=name)
        verdict_label.config(text=verdict, fg=VERDICT_COLORS.get(category, "gray30"))
        evidence_label.config(text=evidence, fg="dark green")
        warning_label.config(text=warning, fg="#c05800" if level == "orange" else "red")
    except (NameError, tk.TclError):
        pass


def _check_search_input(ref_search = True):

    global last_positive_snp_string

    # טוענים רפרנס לפי בחירת המשתמש אם עדיין לא נטען
    if not reference_loaded:
        choice = messagebox.askyesnocancel(L("Reference not Autodetected"), L("Autodetected Reference faild\nChoose hg19, hg38, or None.\n\nYes = hg38, No = hg19, Cancel = None"))
        ref_path = snps_hg38_path if choice else Msnps_hg19_path if (choice == False) else None
        yclade_label.config(text=L("Waiting for Loading reference ..."), fg="green")
        load_reference(ref_path) # טוען את קובץ הרפרנס שנבחר
        yclade_label.config(text=L("Check SNP or load DNA-file"), fg="red")

    if not reference_loaded:
        return

    # לשכוח את הכפתורים שאולי הונחו עבור החיפוש הקודם. אבל אם כן טעון דנא של משתמש אז לא למחוק אותם כי הם עבור הדנא של המשתמש
    if not user_loaded:
        yclade_label.config(text=L("Check SNP or load DNA-file"), fg="red")
        result_var.set("")
        show_result()
        hide_result_buttons()

    # לוקחים את מה שהמשתמש הקליד בתיבת החיפוש
    search_input = htk.entry_get(entry_search).strip().upper()[:30] # מסירים רווחים הופכים לאותיות גדולות וחותכים את כל מה שמעבר ל 30 תווים (יש שמות ווריאנטים ארוכים מ 10 תווים כמו IMS-JST022449)

    if not search_input:   # אם אין כלום בשדה החיפש
        return

    # חיפוש לפי מיקום גנומי (מספר) או לפי שם ווריאנט, ברפרנס ובנתוני המשתמש
    fields_reference, fields_user = lookup_snp(search_input, reference_positions_dict, reference_names_dict, user_snps_dict, user_loaded)

    # אם יש תוצאות מהרפרנס למיקום גנומי זה מציגים אותם בעמודת הרפרנס
    if fields_reference:
        ref_result_var.set(reference_rows_text(fields_reference))
        ref_result_label.config(fg="green", bg=ref_result_label.master.cget("bg"))
    else:
        ref_result_var.set(L(f"{search_input} not found in reference file", f"{search_input} לא נמצא בקובץ הרפרנס"))
        ref_result_label.config(fg="blue", bg="yellow")

    # אם יש תוצאות מהמשתמש למיקום גנומי זה מציגים בעמודת המשתמש
    if fields_user:
        user_result_var.set(_core.user_snp_text(fields_user))
        fg_for_user_result_label = "green" if fields_user["is_positive"] == "Yes" else "red"
        user_result_label.config(fg=fg_for_user_result_label, bg=user_result_label.master.cget("bg"))
    else:
        msg = L(f"{search_input} not found in user DNA_file", f"{search_input} לא נמצא בקובץ הדנ\"א") if user_loaded else L("user DNA_file_not_loaded")
        user_result_var.set(msg)
        user_result_label.config(fg="blue", bg="yellow")

    # רק במקרה שלא טענו קובץ דנא של נבדק אז מריצים את חישוב המיקום על עץ ווייפול עבור הווריאנט המבוקש כאילו שהוא חיובי כולל בדיקת קבוצת אבותינו המתאימה
    if not user_loaded and fields_reference:
        last_positive_snp_string = search_positive_snp_string(search_input, fields_reference)
        run_calculate_clade()


# פונקצייה להדבקה מהלוח
_snp_to_clades = {}
_search_ref = {}


def _search_reference():
    """הרפרנס המלא (hg38) לחיפוש בעץ - נטען פעם אחת, ברקע. hg19 מחושב בהמרה המובנית"""
    if "ref" not in _search_ref and snps_hg38_path:
        import ui_wait
        _search_ref["ref"] = ui_wait.run(root, load_reference_data, snps_hg38_path, False, progress=lambda n: None)
        _search_ref["lift"] = _core.get_hg38_to_hg19_y_liftover()
    return _search_ref.get("ref")


def _hg19_to_hg38(pos):
    if "back" not in _search_ref:  # המרה הפוכה: רק למיקומים שיש ברפרנס (פעם אחת, ברקע)
        import ui_wait
        ref, lift = _search_ref["ref"], _search_ref["lift"]

        def build():
            back = {}
            for p38 in ref.positions.keys():
                hit = lift.convert(p38)
                if hit:
                    back[hit[0]] = p38
            return back
        _search_ref["back"] = ui_wait.run(root, build)
    return _search_ref["back"].get(pos)


def _path_of(t, clade):
    path, node = [], clade
    while node is not None:
        path.append(node)
        node = next(iter(t.graph.predecessors(node)), None)
    return path[::-1]


def search_lookup(query, build="hg38"):
    """חיפוש בעץ (לשונית "חיפוש בעץ"): לאיזה ענף שייכת מוטציה / מיקום / שם ענף, האם יהודי, ומה בקובץ שלך.
    לא משנה את התוצאה של המשתמש. build: הרפרנס של מיקום שהוקלד. מחזיר (טקסט, [(שם קישור, כתובת)])"""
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
        lines.append(L(f"Position: hg38 {pos38:,} · hg19 {hit[0]:,}" if hit else f"Position: hg38 {pos38:,} · hg19 -",
                       f"מיקום: hg38 {pos38:,} · hg19 {hit[0]:,}" if hit else f"מיקום: hg38 {pos38:,} · hg19 -") +
                     (L(f" · change {change}", f" · שינוי {change}") if change else ""))
    elif q.isdigit():
        return L(f"No known Y mutation at position {q} ({build}).", f"אין מוטציה ידועה של Y במיקום {q} ({build})."), []
    clades, snp = ([q], None) if q in t.graph else ([], None)
    for name in [q] + [r["name"] for r in rows if r.get("name")]:
        if clades:
            break
        canon = t.snp_aliases.get(name, name)
        if canon in _snp_to_clades:
            clades, snp = list(_snp_to_clades[canon]), canon.split("/")[0]
    if not clades:
        return L(f"'{q}' was not found in the YFull tree. Type a SNP name (for example Y3088), a position, or a branch "
                 "(for example J-FT245638).",
                 f"'{q}' לא נמצא בעץ של YFull. אפשר להקליד שם של מוטציה (למשל Y3088), מיקום, או שם של ענף (למשל J-FT245638)."), []
    clades.sort(key=lambda c: (not c.endswith("-" + (snp or q)), c))  # הענף שקרוי על שם המוטציה - ראשון
    mine = (last_home.get("name") or "").rstrip("*") if user_loaded else ""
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
        head = (L(f"{snp} defines the branch {clade}", f"{snp} מגדירה את הענף {clade}") if snp else L(f"The branch {clade}", f"הענף {clade}"))
        if mine_path and (clade in mine_path or mine in path):
            head += L("  ← this is the one on your line", "  ← זה הענף שבקו שלך")
        lines.append(("■ " if len(clades) > 1 else "") + head)
        age = t.clade_age_infos.get(clade)
        if age:
            lines.append(L(f"Formed about {age.formed:,} years ago; common ancestor about {age.most_recent_common_ancestor:,} years ago",
                           f"נוצר לפני כ־{age.formed:,} שנה; אב משותף לפני כ־{age.most_recent_common_ancestor:,} שנה"))
        last = path[-10:]
        lines.append(L(f"Path in the tree (top to bottom{', last 10' if len(path) > 10 else ''}):",
                       f"המסלול בעץ (מלמעלה למטה{', 10 האחרונים' if len(path) > 10 else ''}):"))
        lines += [f"   {node}" for node in last]
        try:
            _s, ab_link, category, rows_ab = _core.get_ab_from_clade(clade, last_ab_data, t)
            groups = ", ".join(r["AB-Group"] for r in rows_ab)
            lines.append({
                "in": L(f"✓ Jewish group on the direct paternal line: {groups} - a group of Jewish families with a common "
                        "paternal ancestor", f"✓ קבוצה יהודית בקו האבהי הישיר: {groups} – קבוצה של משפחות יהודיות עם אב קדמון משותף"),
                "maybe": L(f"? Probably the Jewish group {groups} - not verified yet (not enough tests confirm it)",
                           f"? כנראה בקבוצה היהודית {groups} – עדיין לא מאומת (אין מספיק בדיקות שמאשרות את זה)"),
            }.get(category, L("Jewish groups: ", "קבוצות יהודיות: ") + _core.ab_verdict(clade, last_ab_data, t)[0]))
            if ab_link and i == 0:
                links.append((L("Open the group on JewishDNA", "פתח את הקבוצה באתר JewishDNA"), ab_link))
        except Exception:
            pass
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


def paste_from_clipboard():
    clipboard_text = root.clipboard_get().strip()[:30]
    entry_search.delete(0, tk.END)
    entry_search.insert(0, clipboard_text)

###############################################################################################################
                           # איזור הגדרת החלון הגראפי של התוכנה
###############################################################################################################

# הפונקצייה שהתוכנה המשולבת קובעת: מחליפה שפה בשני החלקים יחד
on_switch_language = None


def switch_language(parent=None):
    app_lang.set_lang(yda_dir_path, "en" if LANG == "he" else "he")
    if on_switch_language:
        on_switch_language()
    else:  # חלון עצמאי: נפתח מחדש בשפה החדשה
        root.destroy()
        build()


def build(parent=None):
    """בניית הממשק. parent=None: חלון עצמאי. אחרת - בתוך מסגרת של התוכנה המשולבת"""
    global name_label, verdict_label, warning_label, evidence_label, CENTER_WRAP, SIDE_WRAP, btn_ab, btn_check, btn_csv, btn_ftdna, btn_paste, btn_save_results, btn_details, btn_unload_dna, btn_unload_ref, btn_yfull, dna_loading_label, entry_search, mb, menubar, options_menu, ref_result_label, ref_result_var, reference_loading_label, result_label, result_var, root, user_result_label, user_result_var, yclade_label
    global LANG, COMBINED
    LANG = _core.LANG = app_lang.get_lang(yda_dir_path)
    COMBINED = parent is not None
    if parent is None:
        root = tk.Tk()
        if not app_lang.accept_terms(root):
            return
    else:
        root = parent
    #root.attributes("-topmost", True) # מבטיח שהחלון יהיה מעל כל האחרים
    # קביעת גודל התחלתי (רוחב x גובה)
    #root.geometry("650x500")

    # קביעת מינימום גודל
    #root.minsize(500, 500)

    # כותרת לחלון
    if parent is None:
        root.title(f"{APP_NAME} {APP_VERSION} (Y-DNA) | by Dr. simcha-gershon Bohrer (PhD.)")

    # שני חלקים: התוצאה (רחב), ובצד צר - הקובץ, הרפרנס ובדיקת וריאנט. בעברית הצד בשמאל
    global main_col, side_col, buttons_row
    he = LANG == "he"
    main_c, side_c = (2, 0) if he else (0, 2)
    root.grid_columnconfigure(main_c, weight=1)
    root.grid_columnconfigure(side_c, weight=0, minsize=290)
    root.grid_rowconfigure(0, weight=1)
    main_col = tk.Frame(root)
    main_col.grid(row=0, column=main_c, sticky="nsew")
    main_col.grid_columnconfigure(0, weight=1)
    ttk.Separator(root, orient="vertical").grid(row=0, column=1, sticky="ns", padx=4)
    side_col = tk.Frame(root)
    side_col.grid(row=0, column=side_c, sticky="nsew", padx=6, pady=6)
    side_col.grid_columnconfigure(0, weight=1)
    buttons_row = tk.Frame(main_col)
    buttons_row.grid(row=2, column=0, pady=(4, 8))

    def side_title(text, row):
        tk.Label(side_col, text=text, font=("Arial", 11, "bold"), fg="gray25").grid(row=row, column=0, sticky="e" if he else "w", pady=(6, 0))

    side_title(L("User DNA file", "קובץ הדנ\"א"), 0)
    side_title(L("Reference file", "קובץ הרפרנס"), 3)

    # כפתור לביטול טעינת קובץ הרפרנס # המיקום גריד שלו מתבצע בפונקציית טעינת הרפרנס
    btn_unload_ref = tk.Button(root, text=L("unload ref file"), command=unload_ref)

    # כפתור לביטול טעינת קובץ דנא של המשתמש # המיקום גריד שלו מתבצע בפונקציית טעינת קובץ דנא של המשתמש
    btn_unload_dna = tk.Button(root, text=L("unload dna file"), command=reset_user)

    # כפתור לבחירת קובץ הדנא של המשתמש
    btn_csv = tk.Button(root, text=L("Choose \nUser RAW-DNA File \nvcf/vcf.gz/txt/csv/gz/zip/bam"), command=load_user_dna_file)
    if parent is None:  # בתוכנה המשולבת הקובץ נפתח מהכפתור שבראש החלון
        btn_csv.grid(in_=side_col, row=2, column=0)

    # רוחב מקסימלי (בפיקסלים) לתוויות עם טקסט ארוך. שורה ארוכה יותר נשברת לשורה הבאה במקום להרחיב את החלון
    SIDE_WRAP = 270
    CENTER_WRAP = 640

    # תווית מידע על קובץ הרפרנס
    reference_loading_label = tk.Label(side_col, text=L("No reference-file loaded"), fg="red", wraplength=SIDE_WRAP,
                                       justify="right" if he else "left")
    reference_loading_label.grid(row=4, column=0, sticky="e" if he else "w")

    # תווית מידע על קובץ המשתמש
    dna_loading_label = tk.Label(side_col, text=L("No DNA-file loaded"), fg="red", wraplength=SIDE_WRAP,
                                 justify="right" if he else "left")
    dna_loading_label.grid(row=1, column=0, sticky="e" if he else "w")

    ###################################################################################
    # מחוץ לפונקציה, במקום שמתאים ל־GUI
    #sample_dropdown = ttk.Combobox(root, state="readonly")
    #sample_dropdown.grid(row=5, column=4, padx=5, pady=5)  # או כל מיקום אחר


    ####################################################################################################

    # תווית מידע על הצלחת חישוב yclade
    yclade_label = tk.Label(root, text=L("Check SNP or load DNA-file"), anchor="w", fg="red")
    yclade_label.grid(in_=main_col, row=0, column=0, padx=5, pady=(10, 0))

    # תווית מידע של תוצאת חישובי yclade
    # התוצאה: שם הענף גדול, משפט הקבוצה היהודית בולט, ומתחתיו הפרטים
    result_box = tk.Frame(main_col)
    result_box.grid(row=1, column=0, padx=5, pady=(4, 6))
    name_label = tk.Label(result_box, text="", fg="#1b7f3b", font=("Arial", 24, "bold"))
    name_label.pack()
    verdict_label = tk.Label(result_box, text="", font=("Arial", 13, "bold"), wraplength=CENTER_WRAP)
    verdict_label.pack(pady=(0, 4))
    evidence_label = tk.Label(result_box, text="", fg="gray10", font=("Arial", 11, "bold"), wraplength=CENTER_WRAP)
    evidence_label.pack(pady=(0, 4))
    warning_label = tk.Label(result_box, text="", fg="red", font=("Arial", 11, "bold"), wraplength=CENTER_WRAP)
    warning_label.pack(pady=(0, 6))
    result_var = hebrew_ui.DisplayVar(root)
    result_label = tk.Label(result_box, textvariable=result_var, fg="gray15", wraplength=CENTER_WRAP,
                            justify="right" if LANG == "he" else "left")
    result_var.label = result_label
    result_label.pack()

    # כפתורי לינקיף לעצים של y-dna. ולאתר גואיש דנא, וכפתור לשמירת תוצאות מלאות של yclade. # הגריד שלהם נמצא בפונקציית חישוב הקלייד
    btn_yfull = tk.Button(root, text=L("Open in YFull", "פתח ב־YFull"), command= lambda: open_result_links(1))
    btn_ftdna = tk.Button(root, text=L("Open in FTDNA Discover", "פתח ב־FTDNA Discover"), command= lambda: open_result_links(2))
    global GROUPS_BUTTON
    GROUPS_BUTTON = L("Check membership in Jewish groups\non the direct paternal line (AB)",
                      "בדיקת השתייכות לקבוצות יהודיות\nבקו האבהי הישיר (AB)")
    btn_ab = tk.Button(root, text=GROUPS_BUTTON, command=show_avotaynu)
    btn_save_results = tk.Button(root, text=L("Save branches to TXT", "שמור ענפים לקובץ TXT"), command=save_clades_to_file)
    # כל הפרטים של התוצאה בחלון נפרד (במסך הראשי רק התמצית)
    btn_details = tk.Button(root, text=L("All details of the result", "כל הפרטים של התוצאה"),
                            command=lambda: help_window.show_help(root.winfo_toplevel(), LANG == "he",
                                                                  [("", last_full_details)],
                                                                  title=L("Y-DNA result - all details", "תוצאת Y-DNA - כל הפרטים")))

    ##########################################################################################################3

    # בדיקת וריאנט: בצד, בשורה אחת
    ttk.Separator(side_col, orient="horizontal").grid(row=6, column=0, sticky="ew", pady=8)
    side_title(L("Check Y-SNP"), 7)
    check_row = tk.Frame(side_col)
    check_row.grid(row=8, column=0, sticky="e" if he else "w", pady=2)
    side = "right" if he else "left"
    entry_search = hebrew_ui.entry(tk.Entry(check_row, width=16), he)
    entry_search.pack(side=side, padx=2)
    btn_paste = tk.Button(check_row, text=L("Paste"), command=paste_from_clipboard)
    btn_paste.pack(side=side, padx=2)
    btn_check = tk.Button(side_col, text=L("Check: SNP name / Genomic position"), command=check_search_input)
    btn_check.grid(row=9, column=0, sticky="e" if he else "w", pady=2)
    ref_result_var = hebrew_ui.DisplayVar(root)
    ref_result_label = tk.Label(side_col, textvariable=ref_result_var, fg="green", wraplength=SIDE_WRAP, justify="right" if he else "left")
    ref_result_var.label = ref_result_label
    ref_result_label.grid(row=10, column=0, sticky="e" if he else "w")
    user_result_var = hebrew_ui.DisplayVar(root)
    user_result_label = tk.Label(side_col, textvariable=user_result_var, fg="green", wraplength=SIDE_WRAP, justify="right" if he else "left")
    user_result_var.label = user_result_label
    user_result_label.grid(row=11, column=0, sticky="e" if he else "w")
    tk.Label(side_col, text=L("NOTE: Each reference has different positions"), fg="gray40", font=("Arial", 8),
             wraplength=SIDE_WRAP).grid(row=12, column=0, sticky="e" if he else "w")
    if COMBINED:  # בתוכנה המשולבת בדיקת וריאנט נמצאת בלשונית "חיפוש בעץ"
        for w in side_col.grid_slaves():
            if int(w.grid_info().get("row", 0)) >= 6 and int(w.grid_info().get("row", 0)) <= 12:
                w.grid_remove()
    side_col.grid_rowconfigure(13, weight=1)

    # תפריט לחצנים נוספים לאפשרויות נוספות
    mb=  Menubutton ( side_col, text= L("Menu: Info & Options"), relief=RAISED ,bg="gray87")
    if not COMBINED:  # בתוכנה המשולבת כל הפעולות בתפריטים שבראש החלון
        mb.grid(column=0, row=14, sticky="e" if he else "w", pady=(8, 0))
    if parent is None:  # בתוכנה המשולבת כפתור העזרה נמצא בראש החלון
        help_window.help_button(side_col, LANG == "he", ("y",)).grid(column=0, row=15, sticky="e" if he else "w", pady=4)
    mb.menu =  Menu ( mb, tearoff = 0 )
    mb["menu"] =  mb.menu
    if parent is None:  # בתוכנה המשולבת החלפת השפה רק בכפתור שבראש החלון
        mb.menu.add_command(label="עברית / English", command=lambda: switch_language(parent))
        mb.menu.add_separator()
    mb.menu.add_command ( label= L("open yda dir"), command= lambda: subprocess.run(["explorer" if is_windows else "xdg-open", str(yda_dir_path)]))
    mb.menu.add_command ( label= L("Download/Update required files"), command= update_required_files)
    mb.menu.add_command ( label= L("Find multiple branches MRCA"), command= searc_lca)



    '''
    # אם רוצים תפריט רגיל בחלק העליון של המסך
    menubar = Menu(root)
    root.config(menu=menubar)
    options_menu = Menu(menubar, tearoff=0)
    options_menu.add_command(label="open_yda_dir", command=lambda: subprocess.run(["explorer" if is_windows else "xdg-open", str(yda_dir_path)]))
    options_menu.add_command(label="update_basic_files", command=update_required_files)
    menubar.add_cascade(label="Help & Options", menu=options_menu)
    '''

    ##########################################################################
    
    if reference_loaded and last_reference_file and last_ref_file_info:  # אחרי החלפת שפה: הרפרנס כבר טעון
        show_reference_info(last_reference_file, last_ref_file_info)

    # הבאת כל המשתנים של הקבצים הדרושים לתוכנה באמצעות פונקציית get_required_files() שהוגדרה למעלה
    # בגלל שיש בה משהו שלוקח זמן ואני רוצה שהחלון יוצג לפני שהיא רצה אני שם אותה להפעלה ב after אחרי עליית החלון הראשי
    root.after(100, get_required_files)  # 1000 מילישניות = שנייה אחת

    # זה מריץ כל הזמן את החלון הראשי שיהיה קיים תמיד (רק בחלון עצמאי)
    if parent is None:
        root.mainloop()


##fileformat=MyHeritage
##format=MHv1.0
##chip=GSA
##timestamp=2022-03-03 06:27:05 UTC
##reference=build37
# DOWNLOADED DATA WILL NO LONGER BE PROTECTED BY OUR SECURITY MEASURES.
#RSID CHROMOSOME POSITION RESULT # אין סולמית במקור
#rs547237130 1 72526 AA # אין סולמית במקור
# כרומוזום Y נקרא בקובץ:   Y


#AncestryDNA raw data download
#This file was generated by AncestryDNA at: 01/23/2021 17:05:38 UTC
#Data was collected using AncestryDNA array version: V2.0
#Data is formatted using AncestryDNA converter version: V1.0
#Below is a text version of your DNA file from Ancestry.com DNA, LLC.  THIS
#Genetic data is provided below as five TAB delimited columns.  Each line 
#corresponds to a SNP.  Column one provides the SNP identifier (rsID where 
#possible).  Columns two and three contain the chromosome and basepair position 
#of the SNP using human reference build 37.1 coordinates.  Columns four and five
#rsid chromosome position allele1 allele2 # אין סולמית במקור
#rs3131972 1 752721 G G # אין סולמית במקור
# כרומוזום Y נקרא בקובץ:   24


# This data file generated by 23andMe at: Fri Jul 31 00:41:13 2020
# This file contains raw genotype data, including data that is not used in 23andMe reports.
# This data has undergone a general quality review however only a subset of markers have been 
# individually validated for accuracy. As such, this data is suitable only for research, 
# educational, and informational use and not for medical or other use.
# Below is a text version of your data.  Fields are TAB-separated
# Each line corresponds to a single SNP.  For each SNP, we provide its identifier 
# (an rsid or an internal id), its location on the reference human genome, and the 
# genotype call oriented with respect to the plus strand on the human reference sequence.
# We are using reference human assembly build 37 (also known as Annotation Release 104).
# Note that it is possible that data downloaded at different times may be different due to ongoing 
# improvements in our ability to call genotypes. More information about these changes can be found at:
# https://you.23andme.com/p/24128f3ee36ceb87/tools/data/download/
# More information on reference human assembly builds:
# https://www.ncbi.nlm.nih.gov/assembly/GCF_000001405.13/
# rsid chromosome position genotype # יש סולמית במקור
#rs548049170 1 69869 TT # אין סולמית במקור
# כרומוזום Y נקרא בקובץ:   Y

# מייהירטייג: כתוב שם החברה, כתוב רפרנס 


if __name__ == "__main__":
    build()
