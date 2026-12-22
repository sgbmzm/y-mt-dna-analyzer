# y-dna-analyzer - הלוגיקה של התוכנה (בלי ממשק גרפי)
# הפרויקט מאוחסן כאן: https://github.com/sgbmzm/y-mt-dna-analyzer (יחד עם חלק ה-mtDNA)
#
# בקובץ הזה נמצאת כל הלוגיקה: קריאת קבצי הדנ"א (VCF, BAM, קבצי גלם של החברות), טעינת הרפרנס,
# חישוב הענף בעץ וויפול, קבוצות אבותינו, והטקסטים של התוצאות. אין כאן tkinter.
# הממשק הגרפי נמצא בקובץ tab_y.py.
#
# אפשר גם להריץ את הקובץ הזה לבד משורת הפקודה, לדוגמא:
#   python yda_core.py my_file.bam
#   python yda_core.py my_file.vcf --out report.txt
#   python yda_core.py --snps "M172+, L24+"

import traceback # ללכוד את כל השגיאות באופן מפורט
import csv
import os
import re
import gzip
import zipfile
import io
import platform
from urllib.request import urlopen, Request
import time
from pathlib import Path
import json
import struct # עבור קריאת קבצי BAM
import zlib # עבור קריאת קבצי BAM
import bisect # עבור קריאת קבצי BAM
import base64 # עבור קובץ ה chain המוטמע להמרת מיקומים
import hashlib # לזיהוי שינויים בקובץ הרפרנס עבור האינדקס השמור
from array import array # עבור קריאת קבצי BAM

# שפת הטקסטים של התוצאות: "en" (ברירת המחדל) או "he". הממשק קובע אותה לפני ההרצה
LANG = "en"


def T(en, he):
    """טקסט בשפה הנוכחית"""
    return he if LANG == "he" else en
import sys
from platformdirs import user_data_dir
from yclade import tree, snps, find, const
import networkx as nx

# משתנה ששומר את תאריך הגרסה של התוכנה עבור הדפסה בשורת הכותרת של התוכנה
try:
    from app_version import APP_NAME, APP_VERSION  # גרסת התוכנה (קובץ אחד לכל התוכנה)
except ImportError:
    APP_NAME, APP_VERSION = "y-mt-dna-analyzer", "unknown"

# בדיקת הענף היהודי בעץ FTDNA (העמודה "FTDNA branch" בקובץ הקבוצות), והכפתור "בדיקת הענף בעץ FTDNA Discover".
# שתיהן כבויות: תנאי השימוש של FamilyTreeDNA אוסרים גישה אוטומטית לאתר ("robot, spider, or other devices or any
# other means to access, scrape, or crawl"). לא להפעיל לפני שמתקבלת רשות מפורשת מ-FTDNA.
# כדי להפעיל אחרי שתהיה רשות - לשנות ל-True (וגם לבדוק את ftdna_descend: 404 נחשב בטעות "אין אינטרנט")
FTDNA_CHECK_ENABLED = False
FTDNA_DESCEND_ENABLED = False

# משתנה מאוד חשוב שקובע האם מערכת ההפעלה הנוכחית היא ווינדוס כי אם היא לא אז אי אפשר לעשות חלק מהפעולות
is_windows = platform.system() == "Windows"

# תוכן המידע על התוכנה
INFORMATION = '''
This project is hosted here:
https://github.com/sgbmzm/y-mt-dna-analyzer/tree/main

This software analyzes raw DNA files.
Such as files from the testing companies Ancestry, 23andME, MyHeritage, FTDNA, as well as BIG-Y VCF files or whole genome WGS.
BAM files (aligned to hg19 or hg38) are also supported, including low-coverage WGS. For a large whole-genome BAM, put its .bai index next to it so only the Y chromosome is read. A BAM aligned to hg19 is analyzed with the full HG38 reference, converted (lifted over) to hg19 positions.
From the above files, only the lines dealing with the Y chromosome are read. Everything else is skipped.

This software has two modes of operation:
1. With raw DNA file: Used to find the appropriate branch on the yfull tree for the raw DNA file, and also used to manually check whether a particular variant is positive or negative in the subject using the search box, by searching by SNP name or by genomic position.
The raw DNA files can be loaded into the software as they come from the testing company, even without extraction.

2. Without raw DNA file: Used to search for information on a specific variant on the Y chromosome, using the search box, by searching by SNP name or by genomic position, and also to find the appropriate branch on the yfull tree for the specific variant typed in the search box. This mode is only possible when no user DNA file is loaded.
A mutation that is not on the YFull tree (for example one that is only on the FTDNA tree) gets an approximate location: the nearest branch above it that is on the YFull tree, from the merged tree of Open Y (https://ysnp.info - the public trees of FTDNA, YFull and TheYTree).
All modes of operation require loading an appropriate reference file, HG19 or HG38. The appropriate reference for a raw DNA file is usually identified automatically. If not automatically detected, and in the case of no raw DNA file, the user must select which reference to load.

Note: The genomic position is different between the two references for each variant.

The HG38 reference file is updated every day with new variant names.
You can re-download and update all files needed for the software, including the references, through the menu.

The Yclade column also contains information for the "Avotaynu" branch, i.e. the AB where the corresponding branch is located, or information about ABs that are below the corresponding branch in the case that the corresponding branch is an ancient branch.
Next to each AB the communities of its members are shown (Ashkenazi, Sephardic, Mizrahi...), as in the table of jewishdna.net. No community means it was not reported.

How "in AB" is decided:
The Jewish branch of each AB is the most specific branch known for it. On jewishdna.net the branch appears both in the group name and in the links to the YFull tree; when the SNP in the group name is below the linked branch, the branch of the name is used.
- in AB: inside the Jewish branch of an AB that was verified, or whose branch is younger than 2000 years (TMRCA).
- maybe in AB: inside the Jewish branch of an AB that was not verified and is 2000-3500 years old.
- NOT in AB: the branch of the AB is older than 3500 years and not verified. It is too old to be all Jewish; there are Jews somewhere below it, but the Jewish part is not known.
- in the line of AB, not in its Jewish part: inside the linked branch of the AB, but older than the branch in its name (the Jewish part is a younger sub-branch).
- the branch is too old: there are ABs in its sub-branches (younger branches), and the file does not reach them.

Negative SNPs:
The branch is found by yclade from the POSITIVE SNPs only. The negative SNPs of the file are checked afterwards on the path
from the root of the tree to the branch that was found. A single negative SNP here and there is normal noise. A strong
warning is shown when a whole branch on the path is negative (2 or more SNPs, none positive), or when many of the SNPs
tested on the path are negative (3 or more, and at least 10%).
Why a positive branch can contradict negatives on its path:
1. A recurrent mutation: the same SNP arose again in another, unrelated line. One positive SNP of this kind can pull the
   result into a wrong part of the tree - and then the SNPs of the real path come out negative. This is the main reason
   to check the result.
2. Reading errors: low coverage (few reads), a low-quality chip call, or contamination can give a false negative
   (or a false positive).
3. Chip files: a SNP on the opposite DNA strand (A/T, C/G) can be read the wrong way.
4. hg19 files: a position that was converted (lifted over) wrongly, or a SNP in a repeated / palindromic region of Y.
5. The tree: a SNP placed on a branch that is not reliable for everyone in it.
A second ranking is made for the top 50 branches, with ideas of YSEQ Clade Finder (hprovyn/clade-finder): each branch
on the path is judged by itself - the share of its tested SNPs that are positive, from -1 (all negative) to +1 (all
positive) - so one negative in a mostly positive branch (a reading error, common in chips) hardly matters, and a fully
negative branch counts a whole point against. Negatives on the last branch itself are not counted (the branch may split
in the future), but when that branch has more negatives than positives, the result goes up to the branch above it.
If it puts the same branch first - fine. If another branch comes first, the negatives change the result: the
branch shown big is the one common to both possibilities (where they split), the two possibilities are listed under it
(each with its positives, negatives and Jewish group), and the Jewish group is decided by the common branch. The YFull /
FTDNA / group buttons open the common branch, and ask whether to open the two possibilities too.
A star after the branch name (for example J-L243*) means: the sub-branches of this branch that were tested are all
negative - probably in the branch itself and not in one of its known sub-branches (a "paragroup", as in Clade Finder).
What to do: save the clades to TXT and look at the next results; check the negative SNPs in the reads (BAM) or by a
targeted test.

The information about AB is not always accurate for two reasons:
1. Only for some of the ABs is it known which branch they are on in the tree.
2. Sometimes there is an error in the database for the corresponding branch. I try to check and update the information so that it is more accurate. The database can be updated - along with all the other files - through the menu.
All information about the ABs is here:
https://jewishdna.net/index.html

Data sources: the Avotaynu groups are data of JewishDNA (jewishdna.net), in collaboration with
Avotaynu Online (https://avotaynuonline.com). All rights to these data belong to them. The trees: YFull (yfull.com).

'''

INFORMATION_FTDNA = '''
Checking the FTDNA tree:
For some ABs the FTDNA tree splits the Jewish part deeper than the YFull tree. For such an AB the groups file has the name of its Jewish branch in FTDNA (column "FTDNA branch").
When a DNA file is loaded and the result is inside such an AB (or near it), the software gets this branch from the FTDNA tree (one small file, saved on the computer for 30 days) and checks its SNPs in the DNA file:
positive - the subject is in the Jewish branch by FTDNA. NEGATIVE - he is not. not tested - the file has no reads/data for these SNPs (common in chip files).
Without internet the saved copy is used. If there is no saved copy, only this check is skipped.
'''
if FTDNA_CHECK_ENABLED:
    INFORMATION += INFORMATION_FTDNA

INFORMATION_HE = '''
המאגר של התוכנה:
https://github.com/sgbmzm/y-mt-dna-analyzer/tree/main

התוכנה מנתחת קובצי DNA גולמיים, לקו האבהי (כרומוזום Y).
למשל קבצים של חברות הבדיקה Ancestry, 23andME, MyHeritage, FTDNA, וגם קובצי VCF של BIG-Y או גנום מלא (WGS).
גם קובצי BAM (מיושרים ל-hg19 או ל-hg38) נתמכים, כולל WGS בכיסוי נמוך. בקובץ גנום מלא גדול, כדאי לשים את קובץ האינדקס .bai לידו, ואז נקרא רק כרומוזום Y. קובץ BAM שמיושר ל-hg19 מנותח עם הרפרנס המלא של HG38, אחרי המרה (lift over) למיקומים של hg19.
מהקבצים האלה נקראות רק השורות של כרומוזום Y. כל השאר מדולג.

לתוכנה שני אופני עבודה:
1. עם קובץ DNA גולמי: מציאת הענף המתאים לקובץ על העץ של YFull, וגם בדיקה ידנית אם ווריאנט מסוים חיובי או שלילי אצל הנבדק, בעזרת תיבת החיפוש - לפי שם ה-SNP או לפי מיקום גנומי.
אפשר לטעון את קובצי ה-DNA הגולמיים כמו שהם מגיעים מחברת הבדיקה, גם בלי לחלץ אותם.

2. בלי קובץ DNA גולמי: חיפוש מידע על ווריאנט מסוים בכרומוזום Y, בעזרת תיבת החיפוש, לפי שם ה-SNP או לפי מיקום גנומי, וגם מציאת הענף המתאים לווריאנט שהוקלד. אפשרי רק כשלא נטען קובץ DNA של משתמש.
מוטציה שאינה בעץ של YFull (למשל כזו שנמצאת רק בעץ של FTDNA) מקבלת מיקום משוער: הענף הקרוב מעליה שכן נמצא בעץ של YFull, מתוך העץ המאוחד של Open Y ‏(https://ysnp.info – העצים הציבוריים של FTDNA, YFull ו-TheYTree).
בכל אופני העבודה צריך לטעון קובץ רפרנס מתאים, HG19 או HG38. הרפרנס המתאים לקובץ DNA גולמי מזוהה בדרך כלל אוטומטית. אם הוא לא זוהה, או כשאין קובץ DNA, המשתמש בוחר איזה רפרנס לטעון.

שים לב: לכל ווריאנט יש מיקום גנומי שונה בכל אחד משני הרפרנסים.

קובץ הרפרנס HG38 מתעדכן כל יום בשמות של ווריאנטים חדשים.
אפשר להוריד מחדש ולעדכן את כל הקבצים שהתוכנה צריכה, כולל הרפרנסים, דרך התפריט.

בעמודה Yclade יש גם מידע על קבוצת "אבותינו" (AB): באיזו AB נמצא הענף, או אילו AB נמצאות בתתי-הענפים שלו, כשהענף עתיק.
ליד כל AB מופיעות העדות של חבריה (אשכנזים, ספרדים, מזרחיים...), כמו בטבלה של jewishdna.net. אם לא מופיעה עדה - היא לא צוינה.

איך נקבע "בתוך AB":
הענף היהודי של כל AB הוא הענף המדויק ביותר שידוע לה. באתר jewishdna.net הענף מופיע גם בשם הקבוצה וגם בקישורים לעץ של YFull. כשה-SNP שבשם הקבוצה נמצא מתחת לענף שבקישור, משתמשים בענף שבשם.
- in AB (בתוך AB): בתוך הענף היהודי של AB שאומתה, או שהענף שלה צעיר מ-2000 שנה (TMRCA).
- maybe in AB (אולי בתוך AB): בתוך הענף היהודי של AB שלא אומתה, וגילה 2000-3500 שנה.
- NOT in AB (לא בתוך AB): הענף של ה-AB עתיק מ-3500 שנה ולא אומת. הוא עתיק מדי כדי להיות כולו יהודי; יש יהודים איפשהו מתחתיו, אבל החלק היהודי לא ידוע.
- בקו של AB, אבל לא בחלק היהודי שלה: בתוך הענף שבקישור של ה-AB, אבל ישן יותר מהענף שבשם שלה (החלק היהודי הוא תת-ענף צעיר יותר).
- הענף ישן מדי: יש קבוצות AB בתתי-הענפים (הצעירים יותר) של הענף הזה, והקובץ לא מגיע עד אליהן.

ווריאנטים שליליים:
הענף נמצא על ידי yclade לפי הווריאנטים החיוביים בלבד. אחר כך נבדקים הווריאנטים השליליים שבקובץ, לאורך המסלול
משורש העץ עד הענף שנמצא. ווריאנט שלילי אחד פה ושם הוא רעש רגיל. אזהרה בולטת מוצגת כשענף שלם במסלול שלילי
(2 ווריאנטים ומעלה, ואף אחד חיובי), או כשהרבה מהווריאנטים שנבדקו במסלול שליליים (3 ומעלה, ולפחות 10%).
למה ענף חיובי יכול לסתור שליליים במסלול שלו:
1. מוטציה חוזרת: אותו ווריאנט הופיע שוב בקו אחר, שאינו קשור. ווריאנט חיובי אחד כזה יכול למשוך את התוצאה לחלק
   שגוי של העץ - ואז הווריאנטים של המסלול האמיתי יוצאים שליליים. זו הסיבה העיקרית לבדוק את התוצאה.
2. טעויות קריאה: כיסוי נמוך (מעט קריאות), קריאה באיכות נמוכה בשבב, או זיהום, יכולים לתת שלילי שגוי (או חיובי שגוי).
3. קובצי שבב: ווריאנט על הגדיל ההפוך של ה-DNA (A/T, C/G) יכול להיקרא הפוך.
4. קובצי hg19: מיקום שהומר (lift over) לא נכון, או ווריאנט באזור חוזר / פלינדרומי של כרומוזום Y.
5. העץ: ווריאנט שמשויך לענף, אבל לא אמין אצל כל מי שבענף.
לענפים המובילים (50) נעשה דירוג שני, עם רעיונות של Clade Finder של YSEQ (hprovyn/clade-finder): כל ענף במסלול נשפט
לבד - כמה מהווריאנטים שנבדקו בו חיוביים, מ-1- (כולם שליליים) עד 1+ (כולם חיוביים). כך שלילי אחד בענף שרובו חיובי
(טעות קריאה, נפוץ בשבב) כמעט לא משנה, וענף שכולו שלילי מוריד נקודה שלמה. שליליים בענף האחרון עצמו לא נספרים (אולי
הוא יתפצל בעתיד), אבל כשבענף הזה יותר שליליים מחיוביים, התוצאה עולה לענף שמעליו. אם גם בדירוג הזה אותו ענף ראשון - בסדר. אם ענף אחר ראשון, השליליים משנים את התוצאה: בגדול מוצג הענף המשותף לשתי האפשרויות (נקודת
הפיצול), מתחתיו שתי האפשרויות (לכל אחת החיוביים, השליליים והקבוצה היהודית שלה), והקבוצה היהודית נקבעת לפי
הענף המשותף. הכפתורים של YFull / FTDNA / הקבוצה פותחים את הענף המשותף, ושואלים אם לפתוח גם את שתי האפשרויות.
כוכבית אחרי שם הענף (לדוגמא J-L243*) אומרת: תתי-הענפים של הענף הזה שנבדקו כולם שליליים - כנראה בענף עצמו ולא באחד
מתתי-הענפים הידועים שלו ("פרגרופ", כמו ב-Clade Finder).
מה לעשות: לשמור את הענפים לקובץ TXT ולבדוק את התוצאות הבאות; לבדוק את הווריאנטים השליליים בקריאות (BAM) או בבדיקה ממוקדת.

המידע על AB לא תמיד מדויק, משתי סיבות:
1. רק לחלק מקבוצות ה-AB ידוע באיזה ענף בעץ הן נמצאות.
2. לפעמים יש טעות במאגר לגבי הענף המתאים. אני מנסה לבדוק ולעדכן את המידע כדי שיהיה מדויק יותר. אפשר לעדכן את המאגר - יחד עם כל שאר הקבצים - דרך התפריט.
כל המידע על קבוצות ה-AB נמצא כאן:
https://jewishdna.net/index.html

מקורות הנתונים: קבוצות אבותינו הן נתונים של JewishDNA (jewishdna.net), בשיתוף
Avotaynu Online (https://avotaynuonline.com). כל הזכויות על הנתונים האלה שייכות להם. העצים: YFull (yfull.com).

'''

INFORMATION_FTDNA_HE = '''
בדיקה בעץ של FTDNA:
בחלק מקבוצות ה-AB, העץ של FTDNA מפצל את החלק היהודי עמוק יותר מהעץ של YFull. לקבוצה כזו יש בקובץ הקבוצות את השם של הענף היהודי שלה ב-FTDNA (העמודה "FTDNA branch").
כשנטען קובץ DNA והתוצאה בתוך קבוצה כזו (או קרוב אליה), התוכנה מביאה את הענף הזה מהעץ של FTDNA (קובץ קטן אחד, שנשמר במחשב ל-30 יום) ובודקת את ה-SNP שלו בקובץ ה-DNA:
חיובי - לפי FTDNA הנבדק בענף היהודי. שלילי - הוא לא בו. לא נבדק - אין בקובץ קריאות / נתונים ל-SNP האלה (נפוץ בקובצי שבב).
בלי אינטרנט משתמשים בעותק השמור. אם אין עותק שמור, רק הבדיקה הזו מדולגת.
'''
if FTDNA_CHECK_ENABLED:
    INFORMATION_HE += INFORMATION_FTDNA_HE

#####################################################################################

# נתיב לתיקיית הנתונים של קבצים הדרושים לתוכנה
yda_dir_path = user_data_dir(appname="y_mt_dna_analyzer", appauthor=False, roaming=False)  # תיקייה אחת לשני החלקים (Y ו-mtDNA)
# יצירת התיקייה אם לא קיימת ולא תהיה שגיאה אם כן קיימת
os.makedirs(yda_dir_path, exist_ok=True)

#######################################################################################################

# פונקצייה שמחזירה את מספר הגרסה העדכנית ביותר של עץ וויפול
def get_latest_yfull_tree_version() -> str:
    url = "https://raw.githubusercontent.com/YFullTeam/YTree/master/current_version.txt"
    try:
        with urlopen(url, timeout=10) as resp:
            return resp.read().decode("utf-8").strip()
    except Exception as e:
        tb_str = traceback.format_exc() # תופס את כל הפרטים אודות השגיאה ולא רק את נוסח השגיאה עצמה שזה e
        print(f"get_latest_yfull_tree_version Eror: {tb_str}")
        return None  # ערך ברירת מחדל

######################################################################################################
                    # איזור הטיפול בקבצים הדרושים לתוכנה
######################################################################################################
# פונקצייה לקבל מיקום מוחלט של קובץ שאמור להיות כלול בתוכנה
# ראו: https://stackoverflow.com/questions/7674790/bundling-data-files-with-pyinstaller-onefile/44352931#44352931
def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

######################################################################################################
                    # איזור הטיפול בקבצים הדרושים לתוכנה
######################################################################################################

# טבלת הגישור של Open Y: מוטציה שאינה בעץ של YFull -> הענף הקרוב מעליה שכן נמצא בעץ (ראו openy_bridge למטה)
OPENY_BRIDGE_FILE = "openy_bridge.tsv.gz"

# שמות הקבצים הדרושים לתוכנה, והכתובות שמהן מורידים אותם
REPO_RAW ="https://raw.githubusercontent.com/sgbmzm/y-mt-dna-analyzer/main/required_files/"
REPO_LARGE = "https://github.com/sgbmzm/y-mt-dna-analyzer/releases/download/required_large_files/"
# לכל קובץ: רשימת כתובות לנסות לפי הסדר (המאגר, ולעצים - גם ישירות מ-YFull)
REQUIRED_FILES_DOWNLOAD = [
    ((REPO_LARGE + "yda_yfull_tree_version.txt", "https://raw.githubusercontent.com/YFullTeam/YTree/master/current_version.txt"),
     "yda_yfull_tree_version.txt"),
    ((REPO_LARGE + "yda_yfull_tree.json", "https://raw.githubusercontent.com/YFullTeam/YTree/master/current_tree.json"),
     "yda_yfull_tree.json"),
    ((REPO_RAW + "Msnps_hg19.vcf.gz",), "Msnps_hg19.vcf.gz"),
    ((REPO_LARGE + "Msnps_hg38.vcf.gz",), "Msnps_hg38.vcf.gz"),
    ((REPO_LARGE + OPENY_BRIDGE_FILE,), OPENY_BRIDGE_FILE),
]

# הורדות שאינן חובה: אם הן נכשלות לא מודיעים למשתמש על כישלון (התוכנה עובדת גם בלעדיהן)
OPTIONAL_DOWNLOADS = (OPENY_BRIDGE_FILE,)


def required_file_paths(get_path):
    """מחזיר מילון של הנתיבים לקבצים הדרושים. get_path מקבל שם קובץ ומחזיר נתיב מלא"""
    return {
        "ab_groups_snp_path": get_path("ab_groups_snp.csv"),
        "snps_hg38_path": get_path("Msnps_hg38.vcf.gz"),
        "Msnps_hg19_path": get_path("Msnps_hg19.vcf.gz"),
        "yda_tree_path": get_path("yda_yfull_tree.json"),
        "yda_tree_version": get_path("yda_yfull_tree_version.txt"),
        "openy_bridge_path": get_path(OPENY_BRIDGE_FILE),
    }


# קבצים שאינם חובה: בלי קובץ הקבוצות אין מידע על הקבוצות היהודיות, ובלי טבלת הגישור של Open Y
# החיפוש בעץ עובד בדיוק כמו קודם - רק בלי המידע על מוטציות שאינן בעץ של YFull
OPTIONAL_FILES = ("ab_groups_snp_path", "openy_bridge_path")


def find_required_files():
    """
    מחפש את הקבצים הדרושים: קודם בתיקיית הנתונים של התוכנה, ואם אפילו אחד מהם חסר שם - בתיקייה שממנה רצה התוכנה.
    מחזיר מילון נתיבים, או None אם הקבצים לא נמצאים באף אחד מהמקומות.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    # תיקיית הנתונים, תוך התוכנה הארוזה (EXE), ליד הקוד, ובתיקיית required_files (כמו במאגר)
    bases = (yda_dir_path, resource_path(""), here, os.path.join(here, "required_files"),
             os.path.join(os.path.abspath("."), "required_files"))
    for base in bases:
        paths = required_file_paths(lambda name, b=base: os.path.join(b, name))
        if all(os.path.exists(f) for k, f in paths.items() if k not in OPTIONAL_FILES):
            # הקבצים שאינם חובה מחפשים בכל המקומות (הם עשויים להיות בתיקייה אחרת, או לא להיות בכלל)
            for key, name in (("ab_groups_snp_path", "ab_groups_snp.csv"), ("openy_bridge_path", OPENY_BRIDGE_FILE)):
                if not os.path.exists(paths[key]):
                    paths[key] = next((os.path.join(b, name) for b in bases
                                       if b and os.path.exists(os.path.join(b, name))), None)
            return paths
    return None


def download_required_files(progress=None):
    """
    מוריד את כל הקבצים הדרושים לתיקיית הנתונים של התוכנה.
    progress(i, total) נקרא אחרי כל קובץ. מחזיר רשימה של הקבצים שנכשלו (ריקה אם הכל הצליח)
    """
    save_dir = Path(yda_dir_path)
    save_dir.mkdir(parents=True, exist_ok=True)
    failed_files = []
    for i, (urls, filename) in enumerate(REQUIRED_FILES_DOWNLOAD, start=1):
        save_path = save_dir / filename
        errors = []
        for url in urls:
            try:
                with urlopen(url) as response:
                    data = response.read()
                    # בודק שלא ייווצר קובץ אם הוא ריק ואין בו מידע כי לא הצליחו להוריד
                    if not data:
                        raise ValueError("Downloaded file is empty")
                    with open(save_path, "wb") as out_file:
                        out_file.write(data)
                errors = []
                break
            except Exception as e:
                errors.append(f"{url}: {e}")
        if errors:
            print("\n".join(errors))
            if filename not in OPTIONAL_DOWNLOADS:
                failed_files.append(f"{filename} ({'; '.join(errors)})")
        if progress:
            progress(i, len(REQUIRED_FILES_DOWNLOAD))
    return failed_files


def load_yfull_tree(paths):
    """טוען את עץ וויפול לשימוש בתוכנה כולל מידע על הגרסה. אם יש באתר גרסה חדשה יותר מוסיפים סימני קריאה לגרסה"""
    with open(paths["yda_tree_version"], "r", encoding="utf-8") as f:
        string_version = f.readline().strip()  # קורא את השורה הראשונה ומסיר רווחים/סוף שורה
    # זה בודק מה הגרסה האחרונה ואם אין חיבור לרשת או כל שגיאה אחרת זה מחזיר none.
    # הבדיקה ברשת רצה במקביל לבניית העץ (שגם היא לוקחת זמן), כדי שהחלון לא יחכה לאינטרנט
    import threading
    found = {}
    checker = threading.Thread(target=lambda: found.update(v=get_latest_yfull_tree_version()), daemon=True)
    checker.start()
    tree_data = tree.yfull_tree_to_tree_data(Path(paths["yda_tree_path"]), version=string_version)
    checker.join(0.5)
    latest_tree_version = found.get("v")
    # רק אם משתמשים בעץ שנמצא בתיקיית הנתונים (yda_dir_path in yda_tree_path) ויש גרסה עדכנית יותר באתר
    if latest_tree_version and (yda_dir_path in paths["yda_tree_path"]) and latest_tree_version != string_version:
        # מוסיפים סימני קריאה למספר הגרסה
        string_version += "( !!!)"
        try:
            tree_data.version = string_version
        except Exception:
            return tree.yfull_tree_to_tree_data(Path(paths["yda_tree_path"]), version=string_version)
    return tree_data


######################################################################################################
                    # איזור עץ וויפול וקבוצות אבותינו
######################################################################################################

# פונקצייה שבודקת אילו ווריאנטים נמצאים בעץ yfull ואיזה לא קיימים שם
# הפונקצייה חייבת לקבל טיפוסי נתונים של yclade: "yclade YTreeData type" + "yclade SnpResults type"
def yda_yclade_warn_unknown_snps(tree: "yclade YTreeData type", snps: "yclade SnpResults type") -> None:
    """Log a warning if the query contains SNPs not contained in the Yfull tree."""
    snps_in_yfull_tree = set(tree.snp_aliases.keys()) | set(snp for clade_snps in tree.clade_snps.values() for snp in clade_snps)
    all_snps = snps.positive | snps.negative  # כל ה-SNPs שהוזנו
    snps_not_in_yfull_tree = all_snps - snps_in_yfull_tree
    return snps_in_yfull_tree, snps_not_in_yfull_tree, all_snps


def lowest_common_ancestor_multiple(tree_data, snp_list):
    """
    מקבלת רשימה של שמות SNP או ענפים ומחזירה את הצומת האחרון שמחבר את כולם בעץ.
    מבצעת נירמול של שמות ה-SNP ומוודאת שהצמתים קיימים.
    """
    def get_canonical_node(snp_name):
        snp_results = snps.SnpResults(positive={snp_name.rstrip("+-")}, negative=set())
        snp_results_normalized = snps.normalize_snp_results(
            snp_results=snp_results,
            snp_aliases=tree_data.snp_aliases
        )
        if not snp_results_normalized.positive:
            raise ValueError(f"SNP {snp_name} not found in tree after normalization")
        canonical_snp = next(iter(snp_results_normalized.positive))

        n = _snp_node(tree_data, canonical_snp)
        if n is not None:
            return n
        raise ValueError(f"No matching node found for {snp_name}")

    nodes = [get_canonical_node(snp) for snp in snp_list]

    # מציאת הצמתים המשותפים של כל הענפים
    ancestor_sets = [set(nx.ancestors(tree_data.graph, n)) | {n} for n in nodes]
    common_ancestors = set.intersection(*ancestor_sets)

    if not common_ancestors:
        return None

    # האב האחרון = הצומת הכי נמוך בעץ
    depths = _tree_depths(tree_data)
    lca = max(common_ancestors, key=lambda n: depths.get(n, 0))
    return lca


def _tree_depths(tree_data):
    """עומק כל ענף בעץ (מספר האבות שלו), מחושב פעם אחת לכל עץ. מחליף len(nx.ancestors(...)) שהיה איטי מאוד
    כשנקרא אלפי פעמים (התוכנה "קפאה" לכמה שניות אחרי קריאת קובץ)"""
    depths = getattr(tree_data, "_yda_depths", None)
    if depths is None:
        g = tree_data.graph
        depths = {}
        stack = [(n, 0) for n in g if g.in_degree(n) == 0]
        while stack:
            n, d = stack.pop()
            depths[n] = d
            stack.extend((c, d + 1) for c in g.successors(n))
        try:
            tree_data._yda_depths = depths
        except Exception:
            pass
    return depths


def _snp_node(tree_data, canonical_snp):
    """הענף הראשון (בסדר של clade_snps) שה-SNP מגדיר אותו, עם אינדקס שנבנה פעם אחת לכל עץ"""
    index = getattr(tree_data, "_yda_snp_node", None)
    if index is None:
        index = {}
        for n, snps_set in tree_data.clade_snps.items():
            for x in snps_set:
                index.setdefault(x, n)
        try:
            tree_data._yda_snp_node = index
        except Exception:
            pass
    return index.get(canonical_snp)


# פונקצייה מאוד חשובה שמחזירה את שמות כל ענפי הצאצאים שתחת ענף מסויים בוויפול
def get_clade_and_descendants_lists(tree_data, snp_name: str, include_descendants: bool = True, merge_snps: bool = False):
    
    """מחזיר שתי רשימות מקבילות:
       - כל שמות תתי הענפים (או רק הענף עצמו)
       - כל ה-SNPים של אותם קליידים (או רשימה אחת מאוחדת אם merge_snps=True)
       בסדר מהשורש לעלים.
       
       פרמטרים:
           include_descendants: True - מחזיר את הענף וכל הצאצאים, False - רק הענף
           merge_snps: True - מחזיר את כל ה-SNPים של הענף והצאצאים כרשימה אחת מאוחדת
    """
    
    # נירמול ה-SNP לפי אליאסים
    snp_results = snps.SnpResults(positive={snp_name.rstrip("+-")}, negative=set())
    snp_results_normalized = snps.normalize_snp_results(
        snp_results=snp_results,
        snp_aliases=tree_data.snp_aliases
    )
    if not snp_results_normalized.positive:
        raise ValueError(f"SNP {snp_name} לא נמצא בעץ לאחר נירמול")
    canonical_snp = next(iter(snp_results_normalized.positive))

    # מציאת הצומת הקנוני בעץ
    node = _snp_node(tree_data, canonical_snp)
    if node is None:
        raise ValueError(f"לא נמצא צומת מתאים ל-{snp_name}")

    # קביעת הצמתים לכלול
    if include_descendants:
        descendants = nx.descendants(tree_data.graph, node)
        #ancestors = nx.ancestors(tree_data.graph, node) # אם רוצים להחזיר את האבות ולא את הצאצאים
        nodes = [node] + list(descendants)
    else:
        nodes = [node]

    # מיון לפי סדר מהשורש לעץ
    depths = _tree_depths(tree_data)
    nodes_sorted = sorted(nodes, key=lambda n: depths.get(n, 0))

    # יצירת הרשימות
    branch_names = nodes_sorted
    snps_list = [tree_data.clade_snps.get(n, set()) for n in nodes_sorted]

    if merge_snps:
        snps_list = [set().union(*snps_list)]  # מאחד את כל ה-SNPים לרשימה אחת

    return branch_names#, snps_list

# clades = yclade.find_clade(snp_string) זו הדרך הרגילה אבל היא ארוכה כי צריך כל פעם לטעון את העץ מחדש
# לכן עושים את זה כך ישר על yfull_tree_data שכבר טעננו פעם אחת
# זה במקום yclade.find_clade
def yda_find_clade(snp_string, yfull_tree_data):
    snp_results = snps.parse_snp_results(snp_string)
    snp_results = snps.normalize_snp_results(snp_results=snp_results, snp_aliases=yfull_tree_data.snp_aliases)
    clades = find.get_ordered_clade_details(tree=yfull_tree_data, snps=snp_results)
    # yclade מחזיר את הענפים ממוינים לפי ציון מהגבוה לנמוך, אבל הסדר בין ענפים עם אותו ציון
    # תלוי בסדר פנימי אקראי של פייתון ויכול להשתנות מהרצה להרצה. כדי שאותו קובץ ייתן תמיד אותה תוצאה,
    # ממיינים ענפים עם ציון שווה לפי השם. הסדר בין ציונים שונים לא משתנה
    clades = sorted(clades, key=lambda c: (-c.score, c.name))
    return clades


def typed_snp_string(text):
    """ווריאנטים שהמשתמש הקליד (מופרדים בפסיקים / רווחים / שורות) -> מחרוזת ל-yclade. בלי סימן = חיובי; מינוס = שלילי"""
    items = [x.strip() for x in str(text).replace("\n", ",").replace(" ", ",").split(",") if x.strip()]
    return ", ".join(x if x.endswith(("+", "-")) else x + "+" for x in items)


def find_mrca(yfull_tree_data, lca_snps_input):
    """מוצא את הענף האחרון המשותף לכל הווריאנטים ברשימה. מחזיר (שם הענף, מידע הגיל שלו)"""
    lca_node = lowest_common_ancestor_multiple(yfull_tree_data, lca_snps_input)
    lca_info = yfull_tree_data.clade_age_infos.get(lca_node)
    return lca_node, lca_info


def node_and_descendants(tree_data, node):
    """רשימת הענף וכל הצאצאים שלו, מהשורש לעלים (כמו get_clade_and_descendants_lists, אבל מקבלת שם ענף ולא SNP)"""
    nodes = [node] + list(nx.descendants(tree_data.graph, node))
    depths = _tree_depths(tree_data)
    return sorted(nodes, key=lambda n: depths.get(n, 0))


def ab_group_clades(row, yfull_tree_data):
    """
    מחזיר את רשימת הענפים של קבוצת אבותינו (הענף המגדיר וכל הצאצאים שלו), או None אם לא נמצא.
    שם SNP לבד מתאים לפעמים בעץ לענף בהפלוגרופ אחר לגמרי (לדוגמא Y11410 שייך גם ל C-V20 וגם ל R-Y11410).
    לכן אם הענף שנמצא לפי ה SNP לא באותו הפלוגרופ כמו שם הקבוצה (לדוגמא R1b-Z2103-FGC14595),
    משתמשים בענף בשם המלא (לדוגמא R-Y11410) אם הוא קיים בעץ
    """
    snp = row['Final SNP']
    haplogroup_letter = (row.get('Group') or "")[:1].upper()
    clades = None
    try:
        clades = get_clade_and_descendants_lists(yfull_tree_data, snp)
    except Exception:
        pass
    if haplogroup_letter and (not clades or clades[0][:1].upper() != haplogroup_letter):
        full_name = f"{haplogroup_letter}-{snp}"
        if full_name in yfull_tree_data.graph:
            clades = node_and_descendants(yfull_tree_data, full_name)
    return clades


# ספי גיל (TMRCA לפי YFull) לענף היהודי של קבוצה שלא אומתה ידנית (snp_verified):
# עד 2000 שנה - "בתוך הקבוצה". 2000 עד 3500 - "אולי בתוך הקבוצה". מעל 3500 - הענף עתיק מכדי להיות יהודי כולו,
# ולכן מי שבתוכו לא נחשב "בתוך" הקבוצה (ידוע רק שיש יהודים איפשהו מתחתיו).
# קבוצה מאומתת נחשבת "בתוך" בכל גיל - האימות הידני גובר
AB_IN_MAX_AGE = 2000
AB_MAYBE_MAX_AGE = 3500


def clade_tmrca(yfull_tree_data, clade):
    age_info = yfull_tree_data.clade_age_infos.get(clade)
    return getattr(age_info, "most_recent_common_ancestor", None) if age_info else None


def ab_jewish_branch(row, yfull_tree_data):
    """
    קובע לקבוצת אבותינו את הענף היהודי שלה ואת רמת הוודאות. מחזיר (רשימת הענפים, רמה, גיל).
    הענף היהודי הוא הענף המדויק ביותר שיש: באתר הענף מופיע גם בשם הקבוצה (לדוגמא R1b-...-FT259902)
    וגם בקישורים לעץ YFull (ממנו נבנה Final SNP). אם ה SNP של השם נמצא מתחת ל Final SNP באותו קו,
    הוא הענף היהודי, ו Final SNP הוא רק ענף שהיהודים נמצאים איפשהו מתחתיו.
    בקבוצה מאומתת (snp_verified) הענף היהודי הוא Final SNP, כי אותו אימתו.
    רמה: "in" - בתוך הקבוצה, "maybe" - אולי (לא אומת וגיל 2000-3500), "old" - ענף עתיק מכדי להיות יהודי כולו
    """
    final_clades = row['sub_clades']
    verified = str(row.get('snp_verified', '')).strip().lower() == 'true'
    jewish_clades = final_clades
    if not verified:
        name_snp = (row.get('Group') or '').split('-')[-1]
        if name_snp and name_snp != row['Final SNP']:
            name_clades = ab_group_clades(dict(row, **{'Final SNP': name_snp}), yfull_tree_data)
            final_clean = {c.replace("*", "") for c in final_clades}
            if name_clades and name_clades[0] != final_clades[0] and name_clades[0].replace("*", "") in final_clean:
                jewish_clades = name_clades
    age = clade_tmrca(yfull_tree_data, jewish_clades[0])
    if verified or (age is not None and age <= AB_IN_MAX_AGE):
        level = "in"
    elif age is None or age <= AB_MAYBE_MAX_AGE:
        level = "maybe"
    else:
        level = "old"
    return jewish_clades, level, age


def load_ab_data(ab_groups_snp_path, yfull_tree_data):
    """טוען מקובץ את הנתונים על קבוצות אבותינו ומוסיף לכל קבוצה את ענפי הצאצאים שלה בעץ הנוכחי"""
    ab_data = []
    if not ab_groups_snp_path or not os.path.exists(ab_groups_snp_path):
        return ab_data  # אין רשימת קבוצות

    # טעינת כל שורה בקובץ לתוך מילון
    with open(ab_groups_snp_path, newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile, delimiter=',')  # אם הקובץ מופרד בפסיקים
        for row in reader:
            # כל שורה היא מילון עם שמות העמודות כמפתחות
            ab_data.append(row)

    # מעבר על כל השורות והוספת נתונים על תתי הענפים של כל ענף במידה וידוע ה- SNP המגדיר
    # תמיד בודקים מחדש מהם תתי הענפים כי לפעמים יש עדכונים בעץ שמשפיעים על תתי הענפים
    for row in ab_data:
        if row['Final SNP'] not in (None, '', 'None'): # בהמשך אולי להוסיף and row['snp_verified'] not in (None, '', 'None')
            # אם ה SNP לא קיים בעץ הנוכחי (לדוגמא אחרי עדכון של עץ וויפול) מדלגים רק על הקבוצה הזו
            # בלי זה שגיאה בשורה אחת הייתה מפילה את כל חישוב הענף
            clades = ab_group_clades(row, yfull_tree_data)
            if clades:
                row['sub_clades'] = clades
                row['jewish_clades'], row['jewish_level'], row['jewish_age'] = ab_jewish_branch(row, yfull_tree_data)
            else:
                print(f"get_ab_data: skipping {row['AB-Group']} ({row['Final SNP']}): not found in the YFull tree")

    # מיון לפי המספר שב־AB-Group
    ab_data.sort(key=lambda r: int(r["AB-Group"].split("-")[1]))
    return ab_data


# פונקצייה שמקבלת שם של ענף לדוגמא J2 או J-L243 ומחזירה את השם של הווריאנט שמגדיר אותו או את אחד מהם
def get_snp_from_clade(clade: str, yfull_tree_data):
    if "-" not in clade: # לדוגמא J2 שלא בנוי J2-M172 ולכן אין לנו שם ווריאנט
        clade_snp = list(yfull_tree_data.clade_snps[clade])[0] # מחזיר אחד מהווריאנטים שמגדירים את הענף הנוכחי
    else:
        # הוצאת שם הווריאנט מתוך שם הענף דוגמא: J-L243 נהיה L243
        clade_snp = clade.split("-")[-1]
    return clade_snp


# פונקצייה מאוד חשובה שמחזירה את הקשר בין ענף לבין קבוצות אבותינו
# מחזירה (ab_string, ab_link). ab_link הוא הקישור לקבוצה כשהענף נמצא מתחת לענף של קבוצה מסויימת
# הרמות, לפי סדר העדיפות בתצוגה:
#   in AB          - בתוך הענף היהודי של קבוצה (מאומתת, או צעירה מ 2000 שנה)
#   maybe in AB    - בתוך הענף היהודי של קבוצה שלא אומתה וגילה 2000-3500 שנה
#   old branch     - בתוך ענף של קבוצה שעתיק מ 3500 שנה ולא אומת: לא נחשב בתוך הקבוצה
#   above the Jewish part - מתחת ל Final SNP של הקבוצה אבל מעל הענף שבשם הקבוצה (החלק היהודי)
#   above ABs      - יש קבוצות שנמצאות מתחת לענף הזה
def get_ab_from_clade(clade: str, ab_data, yfull_tree_data):
    ab_link = None
    
    # מוציאם משם הקלייד את הווריאנט שמגדיר אותו באמצעות פונקצייה
    clade_snp = get_snp_from_clade(clade, yfull_tree_data)
    # חישוב כל הענפים שתחת הענף מחזיר רשימה
    clade_sub_clades = [c.replace("*", "") for c in get_clade_and_descendants_lists(yfull_tree_data, clade_snp)]
    clade_clean = clade.replace("*", "")
    
    found = {"in": [], "maybe": [], "old": [], "between": [], "above": []}
    link_for = {}

    # עוברים על כל קבוצה ובודקים מה הקשר בינה לבין הענף המבוקש
    for row in ab_data:
        if not row.get('sub_clades'):
            continue
        final_clean = {s.replace("*", "") for s in row['sub_clades']}
        jewish_clean = {s.replace("*", "") for s in row['jewish_clades']}
        group_link = f"https://jewishdna.net/{row['AB-Group']}.html"
        
        if clade_clean in jewish_clean:
            found[row['jewish_level']].append(row)
            link_for[row['jewish_level']] = group_link
        elif clade_clean in final_clean:
            found["between"].append(row)
            link_for["between"] = group_link
        # בדיקה האם אחד מתתי הענפים של הענף המבוקש נמצא בתוך אחת מקבוצות אבותינו
        elif any(c in final_clean for c in clade_sub_clades):
            found["above"].append(row)
    
    # העדות של כל קבוצה במילים (בלי פסיקים בתוך שם - split_ab_string מפצל לפי פסיקים)
    def names(rows, with_age=False):
        return ", ".join(f"{r['AB-Group']}{communities_text(r['Communities'])}"
                         + (f" ~{r['jewish_age']}y" if with_age and r.get('jewish_age') is not None else "") for r in rows)
    
    # הקטגוריה שמוצגת והקבוצות שלה (עבור שורת הסיכום וההערות)
    category = next((k for k in ("in", "maybe", "old", "between", "above") if found[k]), None)
    category_rows = found[category] if category else []

    # בכותרות אסור שיהיו פסיקים, כי split_ab_string מפצל את הרשימה לפי פסיקים
    if found["in"]:
        ab_string, ab_link = T('in AB: ', 'בקבוצת אבותינו: ') + f'\n[{names(found["in"])}]', link_for["in"]
    elif found["maybe"]:
        ab_string, ab_link = T(f'maybe in AB (not verified - branch {AB_IN_MAX_AGE}-{AB_MAYBE_MAX_AGE} years old): ', f'אולי בקבוצת אבותינו (לא מאומת - ענף בן {AB_IN_MAX_AGE}-{AB_MAYBE_MAX_AGE} שנה): ') + f'\n[{names(found["maybe"], True)}]', link_for["maybe"]
    elif found["old"]:
        ab_string, ab_link = (T(f'NOT in AB: the branch of this AB is too old (over {AB_MAYBE_MAX_AGE} years) to be all Jewish\n'
                                f'there are Jews somewhere below it - the Jewish part is not known: ',
                                f'לא בקבוצת אבותינו: הענף של הקבוצה ישן מדי (מעל {AB_MAYBE_MAX_AGE} שנה) כדי שכולו יהיה יהודי\n'
                                f'יש יהודים באחד מתתי-הענפים שלו - החלק היהודי לא ידוע: ') + f'\n[{names(found["old"], True)}]'), link_for["old"]
    elif found["between"]:
        ab_string, ab_link = T('in the line of AB, but not yet in its Jewish part (a younger sub-branch): ',
                               'בקו של קבוצת אבותינו, אבל עדיין לא בחלק היהודי שלה (תת-ענף צעיר יותר): ') + f'\n[{names(found["between"])}]', link_for["between"]
    elif found["above"]:
        ab_string = T('Jewish groups in the sub-branches (younger branches) of this branch: ',
                      'קבוצות אבותינו שבתתי-הענפים (הצעירים יותר) של הענף הזה: ') + f'\n[{names(found["above"])}]'
    else:
        ab_string = ""
    # מחזירים את המחרוזת, את הלינק, ואת הקטגוריה והקבוצות שלה
    return ab_string, ab_link, category, category_rows


def split_ab_string(ab_string: str, per_line: int = 5) -> str:
    """
    מקבל מחרוזת ארוכה עם ערכים מופרדים בפסיקים
    ומחזיר מחרוזת מפוצלת לשורות, כך שכל שורה מכילה per_line ערכים.
    """
    items = [x.strip() for x in ab_string.split(",") if x.strip()]
    lines = []
    for i in range(0, len(items), per_line):
        lines.append(", ".join(items[i:i+per_line]))
    return "\n".join(lines)


def canonical_snps(names, yfull_tree_data):
    """הופך רשימת שמות ווריאנטים (כגון "M172+" או "A1,A2") לקבוצה של השמות הקנוניים בעץ YFull"""
    # בקובץ BAM יש מאות אלפי שמות (רובם שליליים, הרבה חוזרים): קודם בלי כפילויות, ורק אז המרה לשמות של העץ
    aliases = yfull_tree_data.snp_aliases
    result = set()
    for item in set(names):
        item = str(item)
        for name in (item.split(",") if "," in item else (item,)):
            name = name.strip().rstrip("+-")
            if name:
                result.add(aliases.get(name, name))
    return result


def path_evidence(clade, positives, negatives, yfull_tree_data):
    """
    סופר את הווריאנטים שנבדקו בדרך מהשורש אל הענף, ומתחת לענף.
    positives / negatives - קבוצות של שמות קנוניים (מ canonical_snps)
    """
    graph = yfull_tree_data.graph
    root = next(n for n in graph if graph.in_degree(n) == 0)
    path = nx.shortest_path(graph, root, clade)
    path_pos = path_neg = 0
    negative_clades = []
    negative_counts = {}  # ענף בדרך שכולו שלילי -> כמה ווריאנטים שליליים נבדקו בו
    negative_snps = []    # (שם הווריאנט, הענף) - כל השליליים במסלול, כדי שאפשר יהיה לבדוק אותם
    final_neg = 0  # שליליים בענף האחרון עצמו: לא נספרים כסתירה (כמו ב-Clade Finder) - אולי הענף יתפצל בעתיד
    for node in path:
        node_snps = yfull_tree_data.clade_snps.get(node, set())
        p = len(node_snps & positives)
        n = len(node_snps & negatives)
        negative_snps += [(s, node) for s in sorted(node_snps & negatives)]
        if node == clade:
            final_neg = n
            path_pos += p
            continue
        path_pos += p
        path_neg += n
        if n and not p:  # ענף בדרך שכל הווריאנטים שנבדקו בו שליליים - סתירה ממשית
            negative_clades.append(node)
            negative_counts[node] = n
    below_pos = below_neg = 0
    for node in nx.descendants(graph, clade):
        node_snps = yfull_tree_data.clade_snps.get(node, set())
        below_pos += len(node_snps & positives)
        below_neg += len(node_snps & negatives)
    return {"path_pos": path_pos, "path_neg": path_neg, "final_neg": final_neg, "negative_clades": negative_clades,
            "negative_counts": negative_counts, "negative_snps": negative_snps,
            "below_pos": below_pos, "below_neg": below_neg}


# מתי להזהיר בבולט שהענף שנמצא סותר את השליליים במסלול שלו.
# ווריאנט שלילי אחד פה ושם הוא רעש רגיל (טעות קריאה, כיסוי נמוך). מזהירים כשיש ענף במסלול שכל הווריאנטים שנבדקו בו
# שליליים, ולפחות WARN_BRANCH_NEG מהם, או כשבסך הכל לפחות WARN_PATH_NEG שליליים והם לפחות WARN_PATH_RATIO מהנבדקים במסלול
WARN_BRANCH_NEG = 2
WARN_PATH_NEG = 3
WARN_PATH_RATIO = 0.10


def contradiction_level(ev):
    """"red" - ענף שלם במסלול שלילי (סתירה ממשית). "orange" - הרבה שליליים מפוזרים (אולי טעויות קריאה / שבב). "" - בסדר"""
    if any(c >= WARN_BRANCH_NEG for c in ev.get("negative_counts", {}).values()):
        return "red"
    tested = ev["path_pos"] + ev["path_neg"]
    if ev["path_neg"] >= WARN_PATH_NEG and tested and ev["path_neg"] / tested >= WARN_PATH_RATIO:
        return "orange"
    return ""


def negatives_meaning(ev):
    """הסבר במילים פשוטות (לחלון כל הפרטים): מה המשמעות של השליליים במסלול, וכמה הם סותרים את התוצאה"""
    tested = ev["path_pos"] + ev["path_neg"]
    neg = ev["path_neg"]
    pct = f"{100 * neg / tested:.0f}%" if tested else "0%"
    lines = [T("A negative SNP = the file shows the ancestral (old) letter at a place where this branch has a mutation. "
               "Every negative on the path seemingly says \"not this branch\", but a few of them are normal: "
               "reading errors, mostly in chips and low-coverage files.",
               "ווריאנט שלילי = בקובץ מופיעה האות הקדומה (הישנה) במקום שבו לענף הזה יש מוטציה. "
               "כל שלילי במסלול אומר לכאורה \"לא הענף הזה\", אבל כמה שליליים הם דבר רגיל: "
               "טעויות קריאה, בעיקר בשבב ובקבצים עם כיסוי נמוך."),
             T(f"On the path to this branch {tested} SNPs were tested: {ev['path_pos']} positive and {neg} negative ({pct}).",
               f"במסלול לענף הזה נבדקו {tested} ווריאנטים: {ev['path_pos']} חיוביים ו-{neg} שליליים ({pct}).")]
    level = contradiction_level(ev)
    if not neg:
        lines.append(T("Do they contradict the result? No - there are no negatives on the path.",
                       "האם הם סותרים את התוצאה? לא - אין שליליים במסלול."))
    elif not level:
        lines.append(T("Do they contradict the result? No - only a few, as expected from reading errors. The result is not affected.",
                       "האם הם סותרים את התוצאה? לא - יש מעט, כמו שמצפים מטעויות קריאה. התוצאה לא מושפעת."))
    elif level == "orange":
        lines.append(T("Do they contradict the result? Probably not - there are quite a few, but they are scattered on different branches "
                       "and no branch on the path is all negative. This is what reading errors look like. "
                       "The result is probably right; a targeted test of a few of them can confirm.",
                       "האם הם סותרים את התוצאה? כנראה שלא - יש לא מעט, אבל הם מפוזרים בענפים שונים, ואין ענף במסלול שכולו שלילי. "
                       "כך נראות טעויות קריאה. התוצאה כנראה נכונה; בדיקה ממוקדת של כמה מהם יכולה לאשר."))
    else:
        strong = [n for n, c in ev.get("negative_counts", {}).items() if c >= WARN_BRANCH_NEG]
        lines.append(T("Do they contradict the result? Yes, really - in these branches on the path everything that was tested is negative: "
                       + ", ".join(strong[:6]) + ". The result may be wrong at this point. "
                       "It is worth checking these SNPs (in the reads, or by a targeted test).",
                       "האם הם סותרים את התוצאה? כן, באמת - בענפים האלה במסלול כל מה שנבדק שלילי: "
                       + ", ".join(strong[:6]) + ". ייתכן שהתוצאה לא נכונה מהנקודה הזו. "
                       "כדאי לבדוק את הווריאנטים האלה (בקריאות, או בבדיקה ממוקדת)."))
    if ev.get("final_neg"):
        lines.append(T(f"{ev['final_neg']} negatives on the branch itself are not counted (the branch may split in the future).",
                       f"{ev['final_neg']} שליליים בענף עצמו לא נספרים (אולי הענף יתפצל בעתיד)."))
    return lines


def contradiction_warning(ev):
    """אזהרה (או "") כשהענף שנמצא סותר הרבה ווריאנטים שליליים במסלול שלו"""
    level = contradiction_level(ev)
    strong = [(n, c) for n, c in ev.get("negative_counts", {}).items() if c >= WARN_BRANCH_NEG]
    tested = ev["path_pos"] + ev["path_neg"]
    many = ev["path_neg"] >= WARN_PATH_NEG and tested and ev["path_neg"] / tested >= WARN_PATH_RATIO
    if not level:
        return ""
    if level == "orange":  # שליליים מפוזרים בלבד - יכולים להיות טעויות קריאה, ובשבב זה נפוץ
        return T(f"Note: {ev['path_neg']} of the {tested} SNPs tested on the path are negative, scattered on different branches.\n"
                 f"In chip files and low-coverage files some of them may be reading errors. They are listed in the details below.",
                 f"שים לב: {ev['path_neg']} מתוך {tested} הווריאנטים שנבדקו במסלול שליליים, מפוזרים בענפים שונים.\n"
                 f"בקובצי שבב ובקבצים עם כיסוי נמוך חלק מהם יכולים להיות טעויות קריאה. הרשימה שלהם בפרטים למטה.")
    parts = []
    if strong:
        names = ", ".join(f"{n} ({c})" for n, c in strong[:4]) + (" ..." if len(strong) > 4 else "")
        parts.append(T(f"on the path to this branch, every SNP tested in {names} is NEGATIVE",
                       f"במסלול לענף הזה, כל הווריאנטים שנבדקו ב-{names} שליליים"))
    if many:
        parts.append(T(f"{ev['path_neg']} of the {tested} SNPs tested on the path are negative",
                       f"{ev['path_neg']} מתוך {tested} הווריאנטים שנבדקו במסלול שליליים"))
    return T("⚠ Worth checking - part of the data in the file does not fit this branch. The branch may be wrong, "
             "and the right one is probably a close branch. Details: 'All details of the result'.",
             "⚠ כדאי לבדוק – חלק מהנתונים בקובץ לא מתאימים לענף הזה. ייתכן שהענף שגוי, והענף הנכון כנראה ענף קרוב. "
             "הפרטים: 'כל הפרטים של התוצאה'.") + "\n(" + "; ".join(parts) + ")"


def order_ties_by_contradictions(clades, negatives, yfull_tree_data):
    """
    בין ענפים עם אותו ציון, מקדים את הענף שיש פחות סתירות (ווריאנטים שליליים) בדרך אליו.
    בשוויון גם בזה - לפי השם. הסדר בין ציונים שונים לא משתנה
    """
    if not negatives or not clades:
        return clades
    # רק השליליים במסלול (בלי הענף האחרון עצמו, כמו ב-path_evidence). בלי לעבור על כל הצאצאים -
    # בקובץ BAM עם הרבה חיוביים מקריים יש ענפים גבוהים בעץ ברשימה, ומעבר על הצאצאים שלהם "הקפיא" את התוכנה
    memo = {}
    empty = set()

    def contradictions(c):
        total = 0
        for node in nx.ancestors(yfull_tree_data.graph, c.name):
            total += _branch_counts(node, empty, negatives, yfull_tree_data, memo)[1]
        return total
    ordered, i = [], 0
    while i < len(clades):
        j = i
        while j < len(clades) and clades[j].score == clades[i].score:
            j += 1
        group = clades[i:j]
        if len(group) > 1:
            group = sorted(group, key=lambda c: (contradictions(c), c.name))
        ordered.extend(group)
        i = j
    return ordered


def safe_branch(clades, final_clade_index, yfull_tree_data):
    """הענף המשותף לכל הענפים שקיבלו את אותו הציון כמו הענף שמוצג (None אם אין תיקו)"""
    score = clades[final_clade_index].score
    tied = [c.name for c in clades if c.score == score]
    if len(tied) < 2:
        return None
    graph = yfull_tree_data.graph
    common = set.intersection(*[set(nx.ancestors(graph, n)) | {n} for n in tied])
    depths = _tree_depths(yfull_tree_data)
    return max(common, key=lambda n: depths.get(n, 0)) if common else None


######################################################################################################
                    # דירוג שני: חיוביים פחות שליליים
######################################################################################################
# yclade מדרג לפי החיוביים בלבד (השליליים לא נותנים לו, כי בקובץ עם כיסוי נמוך חלק מהם טעויות קריאה).
# כאן מדרגים שוב את הענפים המובילים לפי חיוביים פחות שליליים במסלול (כמו הציון של yclade עם שליליים).
# אותו ענף ראשון בשני הדירוגים - אישור. ענף ראשון שונה - סתירה: מוצג בגדול הענף המשותף לשניהם (נקודת הפיצול),
# ומתחתיו שתי האפשרויות. הקישורים פותחים את הענף המשותף, ואפשר לבחור לפתוח גם את שתי האפשרויות (כמו ב-mtDNA)

RANK2_TOP_N = 50  # כמה ענפים מובילים מדרגים שוב


class CladeLike:
    """ענף שלא חייב להיות ברשימה של yclade (למשל נקודת הפיצול) - עם אותם שדות שצריך להצגה"""

    def __init__(self, name, yfull_tree_data):
        self.name = name
        self.age_info = yfull_tree_data.clade_age_infos.get(name)
        self.score = None


def _path_counts(name, positives, negatives, yfull_tree_data, memo):
    """(חיוביים, שליליים) במסלול משורש העץ עד הענף - בלי הצאצאים (מהיר)"""
    tot_p = tot_n = 0
    for node in list(nx.ancestors(yfull_tree_data.graph, name)) + [name]:
        p, n = _branch_counts(node, positives, negatives, yfull_tree_data, memo)
        tot_p += p
        tot_n += n
    return tot_p, tot_n


def _branch_counts(node, positives, negatives, yfull_tree_data, memo):
    """(חיוביים, שליליים) שנבדקו בענף אחד"""
    if node not in memo:
        s = yfull_tree_data.clade_snps.get(node, set())
        memo[node] = (len(s & positives), len(s & negatives))
    return memo[node]


def branch_fraction_score(name, positives, negatives, yfull_tree_data, memo):
    """
    הציון של הדירוג השני, ברעיון של Clade Finder (YSEQ, hprovyn/clade-finder) - כל ענף נשפט לבד:
    לכל ענף במסלול שנבדק בו משהו: חלק החיוביים מהנבדקים בו, בין -1 (כולם שליליים) ל-1 (כולם חיוביים).
    כך שלילי בודד בענף שרובו חיובי (טעות קריאה, נפוץ בשבב) כמעט לא מזיז, וענף שכולו שלילי מוריד נקודה שלמה.
    (Clade Finder נותן לכל ענף משקל לפי מספר הווריאנטים שלו. בבדיקה על העץ זה העדיף ענפים ישנים עם אלפי ווריאנטים
    על סמך חיובי אחד, ולכן כאן לכל ענף אותו משקל.)
    השליליים בענף האחרון עצמו לא נספרים (אולי הוא יתפצל בעתיד, וחלק מהווריאנטים שלו יהיו בתת-ענף אחר)
    """
    total = 0.0
    for node in list(nx.ancestors(yfull_tree_data.graph, name)) + [name]:
        p, n = _branch_counts(node, positives, negatives, yfull_tree_data, memo)
        if node == name:
            n = 0
        if p + n:
            total += -1 + 2 * p / (p + n)
    return total


def back_off(name, positives, negatives, yfull_tree_data, memo):
    """כמו Clade Finder: כשבענף האחרון נבדקו יותר שליליים מחיוביים - עולים לענף שמעליו (עד ענף שאין בו יותר שליליים)"""
    graph = yfull_tree_data.graph
    while True:
        p, n = _branch_counts(name, positives, negatives, yfull_tree_data, memo)
        parents = list(graph.predecessors(name))
        if n <= p or not parents:
            return name
        name = parents[0]


def paragroup(name, positives, negatives, yfull_tree_data, memo=None):
    """
    True כשנבדקו תתי-ענפים ישירים של הענף, וכולם שליליים (ואין שום חיובי מתחת לענף).
    כמו ב-Clade Finder מסמנים אז את הענף ב-* (פרגרופ): כנראה בענף עצמו, ולא באחד מתתי-הענפים הידועים שלו
    """
    if positives is None or negatives is None:
        return False
    memo = {} if memo is None else memo
    graph = yfull_tree_data.graph
    children = list(graph.successors(name))
    tested = [c for c in children if sum(_branch_counts(c, positives, negatives, yfull_tree_data, memo))]
    if not tested or any(_branch_counts(c, positives, negatives, yfull_tree_data, memo)[0] for c in tested):
        return False
    return not any(_branch_counts(d, positives, negatives, yfull_tree_data, memo)[0] for d in nx.descendants(graph, name))


def negatives_check(clades, positives, negatives, yfull_tree_data, top_n=RANK2_TOP_N):
    """
    הדירוג השני על הענפים המובילים (branch_fraction_score, ועם back_off). None אם הענף הראשון נשאר ראשון גם כשסופרים את השליליים.
    אחרת מילון: best = (שם, חיוביים, שליליים) של הראשון לפי yclade, clean = אותו דבר לראשון לפי הדירוג השני,
    split = הענף המשותף לשניהם (נקודת הפיצול)
    """
    if not clades or not negatives:
        return None
    memo = {}
    names = [c.name for c in clades[:top_n]]
    first = names[0]
    score2 = {n: branch_fraction_score(n, positives, negatives, yfull_tree_data, memo) for n in names}
    top2 = max(score2.values())
    counts = {n: _path_counts(n, positives, negatives, yfull_tree_data, memo) for n in names}
    # בשוויון בדירוג השני: הענף עם יותר חיוביים (כמו yclade), ואז לפי הסדר של yclade
    clean = sorted((n for n in names if score2[n] >= top2 - 1e-9), key=lambda n: (-counts[n][0], names.index(n)))[0]
    clean = back_off(clean, positives, negatives, yfull_tree_data, memo)
    if clean == first:
        return None
    if clean not in counts:
        counts[clean] = _path_counts(clean, positives, negatives, yfull_tree_data, memo)
    graph = yfull_tree_data.graph
    common = (set(nx.ancestors(graph, first)) | {first}) & (set(nx.ancestors(graph, clean)) | {clean})
    if clean in common:  # הענף הנקי הוא אב של הראשון: אין שתי אפשרויות שונות, רק פחות עמוק
        return {"best": (first, *counts[first]), "clean": (clean, *counts[clean]), "split": clean}
    depths = _tree_depths(yfull_tree_data)
    split = max(common, key=lambda n: depths.get(n, 0)) if common else first
    split = back_off(split, positives, negatives, yfull_tree_data, memo)
    return {"best": (first, *counts[first]), "clean": (clean, *counts[clean]), "split": split}


def ab_verdict(name, ab_data, yfull_tree_data):
    """משפט הקבוצה היהודית של ענף, וקישור לקבוצה (או None)"""
    _s, ab_link, category, rows = get_ab_from_clade(name, ab_data, yfull_tree_data)
    groups = ", ".join(r['AB-Group'] for r in rows)
    return T(AB_SUMMARY, AB_SUMMARY_HE)[category].format(groups=groups, count=len(rows)), ab_link


def conflict_text(conflict, ab_data, yfull_tree_data, include_groups=True):
    """האזהרה כשהשליליים משנים את הענף הראשון: הענף המשותף ושתי האפשרויות"""
    (b, bp, bn), (c, cp, cn) = conflict["best"], conflict["clean"]
    bv = " - " + ab_verdict(b, ab_data, yfull_tree_data)[0] if include_groups else ""
    cv = " - " + ab_verdict(c, ab_data, yfull_tree_data)[0] if include_groups else ""
    if conflict["split"] == c:  # הענף הנקי נמצא מעל הענף הראשון: השליליים לא מאפשרים לרדת עמוק כל כך
        return T(
            f"⚠ The negative SNPs do not support going as deep as {b}. Shown: {c}, the deepest branch they support.\n"
            f"{b}: {bp} positive, {bn} negative on its path{bv}\n"
            f"{c}: {cp} positive, {cn} negative on its path{cv}\n"
            f"Check the negative SNPs (reads / a targeted test). See Help.",
            f"⚠ הווריאנטים השליליים לא מאפשרים לרדת עד {b}. מוצג {c}, הענף העמוק ביותר שהם מאפשרים.\n"
            f"{b}: {bp} חיוביים, {bn} שליליים במסלול שלו{bv}\n"
            f"{c}: {cp} חיוביים, {cn} שליליים במסלול שלו{cv}\n"
            f"כדאי לבדוק את הווריאנטים השליליים (בקריאות / בבדיקה ממוקדת). ראה עזרה.")
    return T(
        f"⚠ The negative SNPs change the result. Shown: the branch common to both possibilities ({conflict['split']}).\n"
        f"Possibility 1: {b} - the most positive SNPs ({bp}), but {bn} negative on its path{bv}\n"
        f"Possibility 2: {c} - {cp} positive, {cn} negative on its path{cv}\n"
        f"Which one is right: check the negative SNPs (reads / a targeted test). See Help.",
        f"⚠ הווריאנטים השליליים משנים את התוצאה. מוצג הענף המשותף לשתי האפשרויות ({conflict['split']}).\n"
        f"אפשרות 1: {b} - הכי הרבה חיוביים ({bp}), אבל {bn} שליליים במסלול שלו{bv}\n"
        f"אפשרות 2: {c} - {cp} חיוביים, {cn} שליליים במסלול שלו{cv}\n"
        f"מי מהן נכונה: כדאי לבדוק את הווריאנטים השליליים (בקריאות / בבדיקה ממוקדת). ראה עזרה.")


AB_SUMMARY_HE = {
    "in": "בקבוצה יהודית {groups}",
    "maybe": "אולי בקבוצה יהודית {groups} (לא מאומת)",
    "old": "לא בקבוצה יהודית ידועה (ענף ישן של {groups})",
    "between": "אי אפשר לדעת אם יהודי: בקו של {groups}, אבל עדיין לא בחלק היהודי שלה (החלק היהודי הוא תת-ענף צעיר יותר, והקובץ לא מגיע עד אליו)",
    "above": "אי אפשר לדעת אם יהודי: הענף שנמצא ישן מדי. בתתי-הענפים שלו (הצעירים יותר) יש {count} קבוצות יהודיות, והקובץ לא מגיע עד אף אחת מהן",
    None: "אין קבוצה יהודית ידועה",
}

# הכותרת במסך הראשי: קצרה, ובשורה השנייה ההסבר
AB_HEADLINE_HE = {
    "in": "בקבוצה יהודית {groups}",
    "maybe": "אולי בקבוצה יהודית {groups}\n(לא מאומת)",
    "old": "לא בקבוצה יהודית ידועה\n(ענף ישן של {groups})",
    "between": "אי אפשר לדעת אם יהודי\n(בקו של {groups}, אבל החלק היהודי שלה הוא תת-ענף צעיר יותר, והקובץ לא מגיע עד אליו)",
    "above": "אי אפשר לדעת אם יהודי\n(הענף ישן מדי: בתתי-הענפים שלו יש {count} קבוצות יהודיות, והקובץ לא מגיע עד אף אחת מהן)",
    None: "אין קבוצה יהודית ידועה",
}
AB_HEADLINE = {
    "in": "In Jewish group {groups}",
    "maybe": "Maybe in Jewish group {groups}\n(not verified)",
    "old": "Not in a known Jewish group\n(old branch of {groups})",
    "between": "Cannot tell if Jewish\n(in the line of {groups}, but its Jewish part is a younger sub-branch, and the file does not reach it)",
    "above": "Cannot tell if Jewish\n(the branch is too old: {count} Jewish groups are in its sub-branches, and the file does not reach any of them)",
    None: "No known Jewish group",
}

def _one_group(text):
    """דקדוק כשיש קבוצה אחת בלבד בתתי-הענפים"""
    return (text.replace("יש 1 קבוצות יהודיות, והקובץ לא מגיע עד אף אחת מהן", "יש קבוצה יהודית אחת, והקובץ לא מגיע אליה")
                .replace("have 1 Jewish groups, and the file does not reach any of them", "have 1 Jewish group, and the file does not reach it")
                .replace("1 Jewish groups are in its sub-branches, and the file does not reach any of them",
                         "1 Jewish group is in its sub-branches, and the file does not reach it"))


def ab_details(category, rows, yfull_tree_data, notes=()):
    """הפרטים למומחים של הקו האבהי, מסודרים: אתה בתוך / אפשרי (מתחתיך) / הערות"""
    title = {"in": T("You are inside:", "אתה בתוך:"),
             "maybe": T("Probably inside (not verified):", "כנראה בתוך (לא מאומת):"),
             "old": T("Inside the branch, but it is too old to be all Jewish:", "בתוך הענף, אבל הוא ישן מדי כדי שכולו יהיה יהודי:"),
             "between": T("In the line of (not yet in its Jewish part - your file does not reach it):",
                          "בקו של (עדיין לא בחלק היהודי – הקובץ לא מגיע אליו):"),
             "above": T("Possible (below your branch - your file does not reach):", "אפשרי (מתחתיך – הקובץ לא מגיע):")}.get(category)
    out = []
    if title and rows:
        out.append(title)
        for r in rows:
            jc = (r.get("jewish_clades") or r.get("sub_clades") or [""])[0].replace("*", "")
            age = r.get("jewish_age")
            line = f"• {r['AB-Group']}{communities_text(r.get('Communities'))}"
            if jc:
                line += T(f" – the Jewish branch: {jc}", f" – הענף היהודי: {jc}")
            if age is not None:
                line += T(f", common ancestor ~{age} years ago", f", אב משותף לפני כ-{age} שנה")
            out.append(line)
    out += ["", T("Notes:", "הערות:")] + [f"• {n}" for n in notes] + [
        "• " + T("Data of JewishDNA (jewishdna.net), with Avotaynu Online", "הנתונים: JewishDNA ‏(jewishdna.net), עם Avotaynu Online")]
    return "\n".join(out).strip("\n")


def ab_window(name, category, verdict, technical_lines, rows=None, yfull_tree_data=None):
    """חלון הקבוצות של הקו האבהי: (מצב, כותרת, מה זה אומר, פרטים טכניים) - בשפה פשוטה"""
    state = {"in": "in", "maybe": "maybe", "between": "unknown", "above": "unknown"}.get(category, "none")
    headline = verdict[:1].upper() + verdict[1:]
    meaning = {"above": "unknown", "between": "unknown"}.get(category, category)
    meaning = {
        "in": T("Avotaynu groups are groups of Jewish families whose direct paternal line goes back to a common ancestor. "
                "Your branch is inside one of them, so your direct paternal line probably belongs to it too.",
                "קבוצות \"אבותינו\" הן קבוצות של משפחות יהודיות, שהקו האבהי הישיר שלהן מגיע לאב קדמון משותף. "
                "הענף שלך נמצא בתוך אחת מהן, ולכן כנראה גם הקו האבהי שלך שייך לה."),
        "maybe": T("Your branch is probably in this Jewish group, but the link is not verified yet.",
                   "הענף שלך כנראה בקבוצה היהודית הזו, אבל השיוך עדיין לא מאומת."),
        "unknown": T("Your file does not reach deep enough in the tree to tell. A more detailed test (for example Big Y or a "
                     "full genome) can answer this.",
                     "הקובץ שלך לא מגיע מספיק עמוק בעץ כדי לדעת. בדיקה מפורטת יותר (למשל Big Y או ריצוף גנום מלא) יכולה לענות על השאלה."),
        "old": T("Your branch is an older branch, and the Jewish group split from it later. This does not rule out Jewish "
                 "ancestry - only that your direct paternal line is not in a known Jewish group.",
                 "הענף שלך ישן יותר, והקבוצה היהודית התפצלה ממנו מאוחר יותר. זה לא שולל מוצא יהודי – רק שהקו האבהי הישיר שלך "
                 "לא נמצא בקבוצה יהודית מוכרת."),
    }.get(meaning, T("No Jewish group is known for your branch. This does not rule out Jewish ancestry - only that there "
                      "is no known group for this branch.",
                      "לענף שלך לא ידועה קבוצה יהודית. זה לא שולל מוצא יהודי – רק שאין קבוצה מוכרת לענף הזה."))
    technical = ab_details(category, rows or [], yfull_tree_data, technical_lines)
    return state, headline, meaning, technical


# האותיות בעמודה Communities, לפי המקרא של jewishdna.net (Jewishtable.html). Y - לפי הטבלה הנפרדת של יהודי תימן.
# K - לא מופיעה במקרא, ולכן לא מוצגת כעדה
COMMUNITIES = {
    "A": ("Ashkenazi", "אשכנזים"), "S": ("Sephardic", "ספרדים"), "M": ("Mizrahi", "מזרחיים"), "Y": ("Yemenite", "תימנים"),
    "I": ("Iberian descendants", "צאצאים בחצי האי האיברי"), "R": ("Romaniote", "רומניוטים"), "J": ("Indian Jews", "יהודי הודו"),
    "B": ("Bukharian", "בוכרים"), "C": ("Mountain Jews", "יהודי ההרים"), "G": ("Samaritans", "שומרונים"),
}


def communities_text(codes):
    """' (אשכנזים / ספרדים)' לפי קודי העדות, או '' אם לא צוינו"""
    words = [T(*COMMUNITIES[c]) for c in (x.strip() for x in str(codes or "").split(",")) if c in COMMUNITIES]
    return f" ({' / '.join(words)})" if words else ""


AB_SUMMARY = {
    "in": "in Jewish group {groups}",
    "maybe": "maybe in Jewish group {groups} (not verified)",
    "old": "not in a known Jewish group (old branch of {groups})",
    "between": "cannot tell if Jewish: in the line of {groups}, but not yet in its Jewish part (a younger sub-branch, which the file does not reach)",
    "above": "cannot tell if Jewish: the branch found is too old. Its sub-branches (younger) have {count} Jewish groups, and the file does not reach any of them",
    None: "no known Jewish group",
}



######################################################################################################
                    # בדיקה בעץ של FTDNA
######################################################################################################
# לחלק מהקבוצות העץ של FTDNA מפצל את החלק היהודי עמוק יותר מעץ YFull.
# בקובץ הקבוצות, בעמודה "FTDNA branch", כתוב שם הענף היהודי בעץ של FTDNA (לדוגמא J-FT245501 לקבוצה AB-238).
# האתר של FTDNA שומר לכל ענף קובץ JSON קטן עם הענף וכל הענפים שמתחתיו (האתר עצמו טוען אותו כשפותחים את העץ).
# בקובץ יש רק שמות של ווריאנטים, בלי מיקומים. לכן משווים אותם לווריאנטים החיוביים והשליליים
# שכבר נמצאו בקובץ הדנ"א לפי הרפרנס (ברפרנס hg38 יש גם את רוב השמות של FTDNA).
# מורידים רק את הענף של הקבוצה הרלוונטית, ושומרים עותק במחשב ל-30 יום.

FTDNA_TREE_URL = "https://discover.familytreedna.com/resources/classictree-y/{}.json"
FTDNA_CACHE_DAYS = 30
FTDNA_TIMEOUT = 10  # שניות


def _ftdna_cache_path(branch):
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", branch)
    return os.path.join(yda_dir_path, "ftdna_trees", f"{safe}.json")


def _ftdna_read_cache(path, branch):
    try:
        with open(path, encoding="utf-8") as f:
            node = json.load(f)
        return node if node.get("name") == branch else None
    except Exception:
        return None


def get_ftdna_tree(branch, online=True):
    """
    מחזיר (node, status). node הוא הענף מעץ FTDNA (מילון עם name, variants, synonyms, tmrca, children) או None.
    status: "saved" / "downloaded" / "old saved copy" / סיבת הכישלון
    """
    path = _ftdna_cache_path(branch)
    cached = _ftdna_read_cache(path, branch) if os.path.exists(path) else None
    if cached and time.time() - os.path.getmtime(path) < FTDNA_CACHE_DAYS * 86400:
        return cached, "saved"
    if not online:
        return (cached, "old saved copy") if cached else (None, "offline")
    try:
        req = Request(FTDNA_TREE_URL.format(branch), headers={"User-Agent": "y-mt-dna-analyzer (https://github.com/sgbmzm/y-mt-dna-analyzer)"})
        with urlopen(req, timeout=FTDNA_TIMEOUT) as r:
            data = json.loads(r.read().decode("utf-8"))
        node = data.get("node") if isinstance(data, dict) else None
        if not node or node.get("name") != branch:
            raise ValueError("unexpected content")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(node, f)
        os.replace(tmp, path)
        return node, "downloaded"
    except Exception as e:
        reason = f"no internet or blocked: {type(e).__name__}"
        return (cached, "old saved copy") if cached else (None, reason)


def _ftdna_year(tmrca):
    year = (tmrca or {}).get("mean")
    if year is None or not (tmrca or {}).get("known", True):
        return ""
    return T(f"{-year} BCE", f"שנת {-year} לפנה״ס") if year < 0 else T(f"{year} CE", f"שנת {year} לספירה")


def ftdna_node_counts(node, positives, negatives, yfull_tree_data):
    """כמה מהווריאנטים של ענף FTDNA חיוביים וכמה שליליים בקובץ הדנ"א"""
    names = canonical_snps(list(node.get("variants") or []) + list(node.get("synonyms") or []), yfull_tree_data)
    return len(names & positives), len(names & negatives)


def ftdna_descend(clade, positives, negatives, yfull_tree_data, max_tries=25):
    """
    הכפתור "בדיקת הענף בעץ FTDNA Discover": מוריד את הענף של התוצאה מעץ FTDNA (לפי שם הענף ב-YFull, או לפי ה-SNP
    שלו), ויורד בעץ של FTDNA כל עוד הקובץ חיובי לענף צעיר יותר (ובלי שליליים בו).
    מחזיר מילון: start, path [שמות], node (הענף האחרון), status. start=None כשלא נמצא ענף ב-FTDNA
    """
    clade = clade.replace("*", "")
    letter = clade.split("-")[0]
    snps = [x for group in sorted(yfull_tree_data.clade_snps.get(clade, [])) for x in group.split("/") if x]
    names = [clade] + [f"{letter}-{x}" for x in snps][:max_tries]  # השמות השקולים (S8223/ZS222 -> J-S8223, J-ZS222)
    node, status, start = None, "", None
    for name in dict.fromkeys(names):
        node, status = get_ftdna_tree(name)
        if node:
            start = name
            break
        if "no internet" in status:
            break
    if not node:
        return {"start": None, "path": [], "node": None, "status": status}
    path = [node["name"]]
    while True:
        best, best_p = None, 0
        for c in node.get("children") or []:
            p, n = ftdna_node_counts(c, positives, negatives, yfull_tree_data)
            if p > best_p and n == 0:
                best, best_p = c, p
        if not best:
            break
        node = best
        path.append(node["name"])
    return {"start": start, "path": path, "node": node, "status": status}


def ftdna_descend_text(res):
    """הטקסט לחלון התוצאה של הכפתור"""
    if not res["start"]:
        if "no internet" in (res["status"] or ""):
            return T("The FTDNA Discover check is not available now (no internet, or the site did not answer).",
                     "הבדיקה בעץ FTDNA Discover לא זמינה כרגע (אין אינטרנט, או שהאתר לא ענה).")
        return T("This branch was not found on the FTDNA Discover tree.", "הענף הזה לא נמצא בעץ של FTDNA Discover.")
    node = res["node"]
    year = _ftdna_year(node.get("tmrca"))
    modern = node.get("modern") or []
    countries = {}
    for m in modern:
        c = m.get("country_name") or "?"
        countries[c] = countries.get(c, 0) + 1
    top = ", ".join(f"{c} ({n})" for c, n in sorted(countries.items(), key=lambda x: -x[1])[:5])
    lines = []
    if len(res["path"]) == 1:
        lines.append(T(f"FTDNA Discover: {node['name']} - your file has no younger branch below it on the FTDNA tree.",
                       f"לפי העץ של FTDNA Discover: {node['name']} – בקובץ שלך אין ענף צעיר יותר מתחתיו בעץ של FTDNA."))
    else:
        lines.append(T(f"FTDNA Discover: {node['name']}", f"לפי העץ של FTDNA Discover: {node['name']}"))
        lines.append(T("Path below your YFull branch: ", "המסלול מתחת לענף שלך ב-YFull: ") + " > ".join(res["path"]))
    if year:
        lines.append(T(f"Common ancestor about {year} (FTDNA estimate)", f"אב משותף בערך {year} (הערכה של FTDNA)"))
    if modern:
        lines.append(T(f"Testers in this branch: {len(modern)}", f"נבדקים בענף הזה: {len(modern)}") + (f"  ·  {top}" if top else ""))
    lines.append(T("Only the branch name was sent to FTDNA - not your file.", "ל-FTDNA נשלח רק שם הענף – לא הקובץ שלך."))
    return "\n".join(lines)


def ftdna_check_group(row, positives, negatives, yfull_tree_data, online=True, max_lines=8):
    """
    בודק את הענף היהודי של הקבוצה בעץ FTDNA מול קובץ הדנ"א.
    מחזיר (state, lines). state: "positive" / "negative" / "mixed" / "not tested" / None (אין ענף FTDNA או אין נתונים)
    """
    branch = (row.get("FTDNA branch") or "").strip()
    if not branch:
        return None, []
    gid = row["AB-Group"]
    node, status = get_ftdna_tree(branch, online)
    if node is None:
        return None, [T(f"FTDNA {branch} (Jewish branch of {gid}): could not get the FTDNA tree ({status})", f"FTDNA {branch} (הענף היהודי של {gid}): לא ניתן לקבל את העץ של FTDNA ({status})")]

    p, n = ftdna_node_counts(node, positives, negatives, yfull_tree_data)
    if p and not n:
        state, verdict = "positive", T("positive - in the Jewish branch by FTDNA", "חיובי - בענף היהודי לפי FTDNA")
    elif n and not p:
        state, verdict = "negative", T("NEGATIVE - not in the Jewish branch by FTDNA", "שלילי - לא בענף היהודי לפי FTDNA")
    elif p and n:
        state, verdict = "mixed", T("unclear - some SNPs positive and some negative", "לא ברור - חלק מהווריאנטים חיוביים וחלק שליליים")
    else:
        state, verdict = "not tested", T("not tested in this file", "לא נבדק בקובץ הזה")
    year = _ftdna_year(node.get("tmrca"))
    nv = len(node.get('variants') or [])
    lines = [T(f"FTDNA {branch} (Jewish branch of {gid}{', TMRCA about ' + year if year else ''}):",
               f"FTDNA {branch} (הענף היהודי של {gid}{', אב משותף לפני כ-' + year if year else ''}):"),
             T(f"  {verdict} ({p} positive, {n} negative of {nv} SNPs)", f"  {verdict} ({p} חיוביים, {n} שליליים מתוך {nv} ווריאנטים)")]

    # ענפי FTDNA מתחת לענף היהודי שנבדקו בקובץ
    below, total = [], 0
    def walk(x, depth):
        nonlocal total
        for c in x.get("children") or []:
            total += 1
            cp, cn = ftdna_node_counts(c, positives, negatives, yfull_tree_data)
            if cp or cn:
                below.append(f"  {'  ' * depth}{c['name']}: " + T(f"{cp} positive, {cn} negative", f"{cp} חיוביים, {cn} שליליים"))
            walk(c, depth + 1)
    walk(node, 0)
    if below:
        lines += below[:max_lines] + ([T(f"  ... ({len(below) - max_lines} more)", f"  ... (עוד {len(below) - max_lines})")] if len(below) > max_lines else [])
    elif total:
        lines.append(T(f"  below it in FTDNA: {total} branch{'es' if total != 1 else ''}, none tested in this file", f"  מתחתיו ב-FTDNA: {total} ענפים, אף אחד לא נבדק בקובץ הזה"))
    if status == "old saved copy":
        lines.append(T("  (FTDNA tree from an old saved copy - no internet)", "  (העץ של FTDNA מעותק שמור ישן - אין אינטרנט)"))
    return state, lines


def clade_result(clades, final_clade_index, ab_data, yfull_tree_data, ref_type, run_for_user, positives=None, negatives=None, ftdna_online=True, include_group_details=True):
    """
    מחשב את כל מה שמוצג על ענף אחד מתוך תוצאות yclade.
    מחזיר מילון: name, tmrca, formed, ab_string, yfull_link, ftdna_link, ab_link, text, next_index, has_tie
    has_tie אומר שלענף הבא ברשימה יש אותו ציון (ואז אולי אחד מהם שגוי)
    """
    Final_clade = clades[final_clade_index]

    # קבלת מידע על קבוצת אבותינו שהענף נמצא בה או שהיא נמצאת תחת הענף באמצעות פונקציה
    ab_string, ab_link, ab_category, ab_rows = get_ab_from_clade(Final_clade.name, ab_data, yfull_tree_data)

    # חלקי חלון "כל הפרטים" (הכל שם, מסודר בפרקים). במסך הראשי רק התמצית
    sec_ab, sec_snps, sec_neg = [], [], []
    safe_line = ""
    brief = []
    # בטיחות: קח שדות רק אם קיימים
    name = getattr(Final_clade, "name", "Unknown")
    age_info = getattr(Final_clade, "age_info", None)
    tmrca = getattr(age_info, "most_recent_common_ancestor", "Unknown") if age_info else "Unknown"
    formed = getattr(age_info, "formed", "Unknown") if age_info else "Unknown"

    yfull_link = f"https://www.yfull.com/tree/{name}/" if name != "Unknown" else False
    ftdna_link = f"https://discover.familytreedna.com/y-dna/{name}/tree/" if name != "Unknown" else False

    # פיצול רשימת ה AB לפי 5 לשורה
    ab_string_multiline = split_ab_string(ab_string, per_line=5)

    # שורת סיכום בראש התוצאה
    group_names = ", ".join(r['AB-Group'] for r in ab_rows)
    verdict = _one_group(T(AB_SUMMARY, AB_SUMMARY_HE)[ab_category].format(groups=group_names, count=len(ab_rows)))
    summary = T(f"SUMMARY: {name} - ", f"סיכום: {name} - ") + verdict

    # שורות נוספות מתחת לקבוצות אבותינו
    extra = []
    # הערות על הקבוצה (מהטור Note בקובץ הקבוצות), רק כשהענף בתוך הקבוצה או אולי בתוכה
    if ab_category in ("in", "maybe"):
        extra += [f"{r['AB-Group']}: {r['Note']}" for r in ab_rows if r.get('Note')]
        sec_ab += [f"{r['AB-Group']}: {r['Note']}" for r in ab_rows if r.get('Note')]
    # כמה ווריאנטים נבדקו בדרך לענף ומתחתיו (רק כשיש קובץ דנ"א)
    warning = ""
    warning_level = ""
    evidence = ""
    neg_list = ""
    neg_meaning = []
    is_para = False
    if positives is not None and negatives is not None:
        ev = path_evidence(name, positives, negatives, yfull_tree_data)
        neg_meaning = negatives_meaning(ev)
        warning = contradiction_warning(ev)
        warning_level = contradiction_level(ev)
        evidence = T(f"On the path to this branch: {ev['path_pos']} positive SNPs, {ev['path_neg']} negative",
                     f"במסלול לענף הזה: {ev['path_pos']} ווריאנטים חיוביים, {ev['path_neg']} שליליים")
        # במסך הראשי לא מציגים מספרים של חיוביים ושליליים: מי שלא מכיר את הנושא חושב שכל שלילי אומר שהתוצאה לא נכונה.
        # כשאין בעיה - משפט אחד פשוט. כשיש בעיה - האזהרה (כתומה או אדומה) מסבירה. המספרים בחלון "כל הפרטים"
        evidence = "" if warning_level else T("✓ Reliable result - the data in the file fit this branch, with no contradictions",
                                               "✓ תוצאה אמינה – הנתונים בקובץ מתאימים לענף הזה, בלי סתירות")
        if ev["negative_snps"]:
            items = ", ".join(f"{s} ({n})" for s, n in ev["negative_snps"][:20])
            more = len(ev["negative_snps"]) - 20
            neg_list = (T("Negative SNPs on the path (SNP and branch): ", "הווריאנטים השליליים במסלול (ווריאנט וענף): ") + items +
                        (T(f" ... and {more} more", f" ... ועוד {more}") if more > 0 else ""))
            # בחלון הפרטים: שורה לכל ענף, והווריאנטים השליליים שלו (שם ראשון בלבד מכל קבוצת שמות נרדפים)
            by_branch = {}
            for snp, node in ev["negative_snps"]:
                by_branch.setdefault(node, []).append(snp.split("/")[0])
            sec_neg += [f"{node}: {', '.join(v)}" for node, v in by_branch.items()]
        extra.append(T(f"SNPs on the path to this branch: {ev['path_pos']} positive, {ev['path_neg']} negative",
                         f"ווריאנטים בדרך לענף הזה: {ev['path_pos']} חיוביים, {ev['path_neg']} שליליים"))
        sec_snps.append(extra[-1])
        if ev["final_neg"]:
            sec_snps.append(T(f"negative on the branch itself: {ev['final_neg']} - not counted as a contradiction "
                              "(the branch may split in the future, as in YSEQ Clade Finder)",
                              f"שליליים בענף עצמו: {ev['final_neg']} - לא נחשבים סתירה "
                              "(אולי הענף יתפצל בעתיד, כמו ב-Clade Finder של YSEQ)"))
            extra.append(T(f"negative on the branch itself: {ev['final_neg']} - not counted as a contradiction "
                           "(the branch may split in the future, as in YSEQ Clade Finder)",
                           f"שליליים בענף עצמו: {ev['final_neg']} - לא נחשבים סתירה "
                           "(אולי הענף יתפצל בעתיד, כמו ב-Clade Finder של YSEQ)"))
        is_para = paragroup(name, positives, negatives, yfull_tree_data)
        if is_para:
            brief.append(T(f"* all the tested sub-branches are negative: probably in {name} itself",
                           f"* כל תתי-הענפים שנבדקו שליליים: כנראה בענף {name} עצמו"))
            extra.append(T(f"{name}*: all the sub-branches of {name} that were tested are negative - "
                           "probably in the branch itself and not in one of its known sub-branches (paragroup, as in YSEQ Clade Finder)",
                           f"{name}*: כל תתי-הענפים של {name} שנבדקו שליליים - "
                           "כנראה בענף עצמו ולא באחד מתתי-הענפים הידועים שלו (פרגרופ, כמו ב-Clade Finder של YSEQ)"))
        if ev["negative_clades"]:
            extra.append(T("negative only in: ", "שליליים רק ב: ") + ", ".join(ev["negative_clades"][:5]) + (" ..." if len(ev["negative_clades"]) > 5 else ""))
            sec_snps.append(T("branches on the path where every tested SNP is negative: ", "ענפים במסלול שבהם כל מה שנבדק שלילי: ") +
                            ", ".join(ev["negative_clades"]))
        below_tested = ev["below_pos"] + ev["below_neg"]
        # "לא נבדק" (אין קריאות מספיק טובות / לא בשבב) שונה מ"נבדק ונמצא שלילי" - בניסוח לא מערבבים ביניהם
        desc = nx.descendants(yfull_tree_data.graph, name) if name in yfull_tree_data.graph else set()
        known = sum(len(yfull_tree_data.clade_snps.get(d, ())) for d in desc)
        if not desc:
            brief.append(T("This is a final branch of the tree (no known sub-branches).", "זה ענף סופי בעץ (אין לו תתי־ענפים ידועים)."))
        elif below_tested == 0:
            brief.append(T(f"This branch has {len(desc):,} known sub-branches ({known:,} SNPs). None of their SNPs was tested in "
                           "your file (no good enough reads), so it cannot tell whether you are in one of them.",
                           f"לענף הזה יש {len(desc):,} תתי־ענפים ידועים ({known:,} מוטציות). אף אחת מהן לא נבדקה בקובץ שלך "
                           "(אין קריאות מספיק טובות), ולכן אי אפשר לדעת אם אתה באחד מהם."))
        else:
            brief.append(T(f"Sub-branches: {below_tested:,} of their {known:,} SNPs were tested in your file "
                           f"({ev['below_pos']} positive, {ev['below_neg']} negative); the rest were not tested.",
                           f"תתי־הענפים: {below_tested:,} מתוך {known:,} המוטציות שלהם נבדקו בקובץ שלך "
                           f"({ev['below_pos']} חיוביות, {ev['below_neg']} שליליות); השאר לא נבדקו."))
        if below_tested == 0:
            extra.append(T("in the sub-branches of this branch: no SNP was tested - this file cannot reach a younger branch", "בתתי-הענפים של הענף הזה: אף ווריאנט לא נבדק - הקובץ הזה לא יכול להגיע לענף צעיר יותר"))
        else:
            extra.append(T(f"in the sub-branches of this branch: {below_tested} SNPs tested ({ev['below_pos']} positive)", f"בתתי-הענפים של הענף הזה: {below_tested} ווריאנטים נבדקו ({ev['below_pos']} חיוביים)"))
        sec_snps.append(extra[-1])
    # בדיקת הענף היהודי בעץ FTDNA, לקבוצות שיש להן ענף כזה (רק כשיש קובץ דנ"א, ורק כשהבדיקה מופעלת)
    if FTDNA_CHECK_ENABLED and positives is not None and negatives is not None and ab_category in ("in", "maybe", "old", "between"):
        for r in ab_rows:
            state, lines = ftdna_check_group(r, positives, negatives, yfull_tree_data, online=ftdna_online)
            extra += lines
            sec_ab += lines
            branch = (r.get("FTDNA branch") or "").strip()
            if state == "positive":
                add = T(f"\nFTDNA: in the Jewish branch {branch} ({r['AB-Group']})", f"\nFTDNA: בענף היהודי {branch} ({r['AB-Group']})")
                summary += add
                verdict += add
            elif state == "negative":
                add = T(f"\nFTDNA: NOT in the Jewish branch {branch} ({r['AB-Group']})", f"\nFTDNA: לא בענף היהודי {branch} ({r['AB-Group']})")
                summary += add
                verdict += add
    # מקור הנתונים של קבוצות אבותינו
    if ab_category:
        extra.append(T("Avotaynu groups: data of JewishDNA (jewishdna.net), with Avotaynu Online",
                       "קבוצות אבותינו: נתונים של JewishDNA, באתר jewishdna.net, עם Avotaynu Online"))
    # במקרה של תיקו - הענף המשותף לכל הענפים עם הציון הגבוה
    safe = safe_branch(clades, final_clade_index, yfull_tree_data)
    if safe and safe != name:
        extra.append(T(f"top results disagree - safe branch (common to all of them): {safe}", f"התוצאות המובילות לא מסכימות - ענף בטוח (משותף לכולן): {safe}"))
        brief.append(extra[-1])
        safe_line = extra[-1]

    if LANG == "he":
        run_he = 'קובץ הדנ"א' if run_for_user else 'בדיקת ווריאנט'
        head = (f"{summary}\n"
                f"הורץ עבור: {run_he}\n"
                f"הענף לפי YFull (רפרנס {ref_type}):\n"
                f"גרסת העץ של YFull: {yfull_tree_data.version}\n"
                f" שם: {name}\n"
                f" אב משותף (TMRCA): לפני {tmrca} שנה\n"
                f" נוצר (FORMED): לפני {formed} שנה\n")
    else:
        head = (f"{summary}\n"
                f"run for:     {'User DNA-file' if run_for_user else 'check Y-SNP button'}\n"
                f"YFull predicted clade (used ref {ref_type}):\n"
                f"yfull tree version: {yfull_tree_data.version}\n"
                f" Name:    {name}\n"
                f" TMRCA:   {tmrca} ybp\n"
                f" FORMED:  {formed} ybp\n")
    text = (
        (warning + "\n" if warning else "") +
        head +
        f"{ab_string_multiline}"
        + "".join(f"\n{line}" for line in extra)
    )

    # המסך הראשי: השם גדול, הכותרת של הקבוצה היהודית, חיוביים מול שליליים, ושורה או שתיים חשובות.
    # כל השאר בחלון "כל הפרטים", מסודר בפרקים
    headline = _one_group(T(AB_HEADLINE, AB_HEADLINE_HE)[ab_category].format(groups=group_names, count=len(ab_rows)))
    for add in (verdict[len(_one_group(T(AB_SUMMARY, AB_SUMMARY_HE)[ab_category].format(groups=group_names, count=len(ab_rows)))):],):
        headline += add  # תוספת FTDNA (בענף היהודי / לא בו)
    # הגיל מוצג מתחת לשם הענף (ResultHeader.set_age), לא ברשימה
    run_txt = T("User DNA file" if run_for_user else "Y-SNP check", 'קובץ הדנ"א' if run_for_user else "בדיקת ווריאנט")
    H = "■ "
    parts = [H + T("The branch", "הענף"),
             f"{name}" + ("*" if is_para else ""),
             T(f"Common ancestor (TMRCA): {tmrca} years ago   |   Formed: {formed} years ago",
               f"אב משותף (TMRCA): לפני {tmrca} שנה   |   נוצר: לפני {formed} שנה"),
             T(f"YFull tree {yfull_tree_data.version}, reference {ref_type}, run for: {run_txt}",
               f"עץ YFull {yfull_tree_data.version}, רפרנס {ref_type}, הורץ עבור: {run_txt}")]
    if safe_line:
        parts.append(safe_line)
    group_parts = [H + T("Avotaynu (Jewish) groups", "קבוצות אבותינו (יהודיות)"), verdict]
    ab_lines = [x.strip().strip("[]").strip() for x in ab_string_multiline.strip("\n").split("\n") if x.strip().strip("[]").strip()]
    group_parts += ab_lines + sec_ab
    if ab_category:
        group_parts.append(T("Data of JewishDNA (jewishdna.net), with Avotaynu Online", "נתונים של JewishDNA, באתר jewishdna.net, עם Avotaynu Online"))
    if include_group_details:
        parts += [""] + group_parts
    group_window = ab_window(name, ab_category, verdict, sec_ab, ab_rows, yfull_tree_data)
    if sec_snps:
        parts += ["", H + T("SNPs of the file", "הווריאנטים של הקובץ")] + sec_snps

    if is_para:
        parts.append(T(f"{name}*: all the sub-branches of {name} that were tested are negative - probably in the branch itself "
                       "(paragroup, as in YSEQ Clade Finder)",
                       f"{name}*: כל תתי-הענפים של {name} שנבדקו שליליים - כנראה בענף עצמו (פרגרופ, כמו ב-Clade Finder של YSEQ)"))
    if neg_meaning:
        parts += ["", H + T("What do the negative SNPs mean?", "מה המשמעות של הווריאנטים השליליים?")] + neg_meaning
    if sec_neg:
        parts += ["", H + T("Negative SNPs on the path (branch: SNPs)", "הווריאנטים השליליים במסלול (ענף: ווריאנטים)")] + sec_neg
        parts.append(T("In chip files and low-coverage files some of them may be reading errors. See Help.",
                       "בקובצי שבב ובקבצים עם כיסוי נמוך חלק מהם יכולים להיות טעויות קריאה. ראה עזרה."))
    full_details = "\n".join(x for x in parts if x is not None)
    details = "\n".join(brief)
    # שליליים מפוזרים (כתום) - כנראה טעויות קריאה: לא במסך הראשי (מבלבל), רק ההסבר בחלון הפרטים.
    # במסך הראשי נשארת רק סתירה ממשית (אדום)
    if warning_level == "orange":
        warning, warning_level = "", ""
        evidence = T("✓ Reliable result - the data in the file fit this branch, with no contradictions",
                     "✓ תוצאה אמינה – הנתונים בקובץ מתאימים לענף הזה, בלי סתירות")

    # בדיקה בטוחה עם wrap-around
    next_index = (final_clade_index + 1) % len(clades)
    has_tie = len(clades) >= 2 and clades[final_clade_index].score == clades[next_index].score

    return {"name": name, "tmrca": tmrca, "formed": formed, "ab_string": ab_string,
            "yfull_link": yfull_link, "ftdna_link": ftdna_link, "ab_link": ab_link,
            "text": text, "next_index": next_index, "has_tie": has_tie,
            "verdict": verdict, "ab_category": ab_category, "details": details, "warning": warning,
            "warning_level": warning_level, "evidence": evidence, "paragroup": is_para,
            "headline": headline, "full_details": full_details,
            "group_details": "\n".join(group_parts), "group_window": group_window}


MORE_RESULT_WARNING = "\n\nwarning!: There is more result with the same 'score'\nOne of them may be wrong \nsave results and check it"
MORE_RESULT_WARNING_HE = "\n\nאזהרה: יש עוד תוצאה עם אותו 'ציון'\nאחת מהן אולי שגויה\nשמור את התוצאות ובדוק"


def more_result_warning():
    return T(MORE_RESULT_WARNING, MORE_RESULT_WARNING_HE)


def clades_report_text(dna_file, reference_file, positive_snp_string, clades, tree_version=""):
    """הטקסט של קובץ התוצאות המלאות (כל הענפים שחזרו מ yclade)"""
    lines = [f"{APP_NAME} {APP_VERSION} | YFull YTree {tree_version or 'unknown'}\n\n"]
    lines.append(f"Source DNA_file: {os.path.basename(dna_file)}\n")
    lines.append(f"Reference SNPs loaded: {os.path.basename(reference_file)}\n\n")
    lines.append(f"SNPs used for YClade analysis:\n{positive_snp_string}\n\n")
    lines.append(f"The above SNPs can used in https://predict.yseq.net/clade-finder/index.php\n")

    lines.append("\n\nClades returned by yclade:\n")
    lines.append("\nNote: clade with highest score expected to be accurate prediction")
    lines.append("\nif ultiple clades share the highest score Some of them may be incorrect.\n\n")

    for clade in clades:
        name = getattr(clade, 'name', '')
        score = getattr(clade, 'score', '')
        age = getattr(clade, 'age_info', None)
        formed = getattr(age, 'formed', '') if age else ''
        tmrca = getattr(age, 'most_recent_common_ancestor', '') if age else ''
        yfull_link = f"https://www.yfull.com/tree/{name}" if name != "Unknown" else ""
        lines.append(f"Name: {name},     Score: {score}, Formed: {formed}, TMRCA: {tmrca},   Link: {yfull_link}\n\n")
    return "".join(lines)


######################################################################################################
                    # איזור פתיחת קבצים וזיהוי סוג הקובץ
######################################################################################################

class NotDnaZipError(ValueError):
    """קובץ זיפ שהקובץ הראשון בו לא נראה כמו קובץ דנ"א (ההודעה מוצגת למשתמש כמו שהיא)"""


# פונקצייה לפתיחת קבצים שונים כל קובץ לפי סוג הפתיחה הדרוש
def universal_opener(file_path, only_dna_if_zip=False):
    # אם זה קובץ דחוס בשיטת gz
    if file_path.endswith(".gz"):
        return gzip.open(file_path, "rt", encoding="utf-8")

    # אם זה קובץ דחוס בשיטת zip
    elif file_path.endswith(".zip"):
        zf = zipfile.ZipFile(file_path, "r")
        # מניחים שמעוניינים דווקא בקובץ הראשון שיש בזיפ
        first_file_in_zip = zf.namelist()[0]
        ####################################################
        # בדיקה אם רוצים דווקא קובץ זיפ של מייהירטייג ולא שיבחרו סתם זיפ אחר
        if only_dna_if_zip:
            lower_file_name = first_file_in_zip.lower()
            # תנאי: שיהיה גם במחרוזת השם "myheritage" וגם שהסיומת תתאים לקובץ של מייהירטייג
            # וגם שהסיומת לא תהיה vcf כי אם כן זה קובץ של ftdna של תוצאות big-y
            if ("dna" not in lower_file_name and not lower_file_name.endswith(".csv") and not lower_file_name.endswith(".vcf")):
                zf.close()
                raise NotDnaZipError(f"Not Fund 'dna' in first filename in zip: {first_file_in_zip}")
        ####################################################
        # אם לא רוצים לוודא מייהירטייג אז מחזירים את הקובץ הראשון בזיפ
        inner_file = zf.open(first_file_in_zip)
        return io.TextIOWrapper(inner_file, encoding="utf-8")

    # אם זה קובץ רגיל
    else:
        return open(file_path, "rt", encoding="utf-8")

# פונקצייה שמחזירה את השם של הקובץ הראשון בתוך זיפ שבדרך כלל הוא העיקרי
def get_first_file_name_in_zip(zip_path):
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            return zf.namelist()[0]  # מחזיר את השם של הקובץ הראשון
    except:
        return None


# זה מיוחד לקבצי y של ftdna למי שעושה בדיקת פמילי פינדר שלא כתוב בהם איזה רפרנס הם אבל הם hg38
# פונקצייה שבודקת האם מסתיים רק ב gz ולא לדוגמא vcf.gz
def is_gz_only(filename):
    parts = filename.lower().split(".")
    return parts[-1] == "gz" and len(parts) == 2  # רק סיומת אחת לפני ה-gz

# פונקצייה שמנסה למצוא שם של הקובץ הפנימי שדחוס ב gz
def get_gz_internal_filename(filepath):
    try:
        with open(filepath, 'rb') as f:
            header = f.read(10)          # קופצים על ההדר
            if header[2] != 8 or not header[3] & 0x08:  # בדיקה קצרה: קומפרסיה = deflate ו-FNAME
                return None
            name = b''
            while (b := f.read(1)) not in (b'', b'\x00'):
                name += b
            return name.decode('latin-1')
    except:
        return None


# פונקצייה לבדיקה האם כתוב בקובץ באיזה רפרנס הוא משתמש באיזה תאריך נוצר ומי היוצר
def detect_headlines(file_path):
    
    ref = None
    creator = "unknown"
    creation_date = "unknown"
       
    #######################################################################
    
    if is_gz_only(file_path): # אם זה קובץ שמסתיים רק ב gz ולא vcf.gz וכדומה
        '''
        # זה בוטל כי ftdna הפסיקו לתת שם haplocaller. 
        #internal_name = get_gz_internal_filename(file_path) # מנסה למצוא האם יש שם לקובץ הפנימי שבתוך הדחיסה
        # אם יש שם ובתוך השם יש את המילה haplocaller סימן שזה קובץ y של ftdna ואני יודע שהוא hg38
        #if internal_name and "haplocaller" in internal_name:
        '''
        # כרגע אין ברירה, וכל קובץ gz לבד אנו מניחים שהוא של ftdna וכלל מידע על Y
        ref = "hg38"
        creator = "ftdna"
        creation_date = "unknown"
        #return {"ref": ref, "creator": creator, "creation_date": creation_date}

   ############################################################################
    
    ref_map = {
        "hg19": ["build 37", "build37", "grch37", "hg19"], # build37 בלי רווח מופיע בקבצים של מייהירטייג: ##reference=build37
        "hg38": ["build 38", "build38", "grch38", "hg38", "hg 38"],
    }
    
    with universal_opener(file_path) as f:
        for line in f:
            if not line.startswith("#"):
                break  # יציאה – כבר עברנו את ה-header
            
            # מקטין את השורה לאותיות קטנות
            lower_line = line.lower()
            
            # בודק האם כתוב מה התאריך
            if "date=" in lower_line:
                creation_date = lower_line.split("date=", 1)[1].strip()
            
            # בודק האם מופיע שם החברה בכותרות הקובץ ואם לא מופיע מחזיר "unknown"
            for a_creator in ["myheritage", "23andme", "ancestry"]:
                if a_creator in lower_line:
                    creator = a_creator
            
            # בודק מה הרפרנס שכתוב בקובץ שבו עשו שימוש ליצירת הקובץ 
            for a_ref, keys in ref_map.items():
                if any(k in lower_line for k in keys):
                    ref = a_ref
    # החזרת כל הנתונים הסופיים שנאספו כמילון
    return {"ref": ref, "creator": creator, "creation_date": creation_date}

##########################################################################################################
                    # איזור טעינת קובץ הרפרנס (אינדקס חסכוני בזיכרון + שמירת אינדקס מוכן בתיקיית הנתונים)
##########################################################################################################
# במקום ליצור מילון פייתון לכל אחת מ 3 מיליון השורות של הרפרנס (איטי, ותופס כ 1.4 ג'יגה זיכרון),
# שומרים את תוכן הקובץ כפי שהוא, ולצידו אינדקס קטן של מיקומים גנומיים ממוינים ושל המקום של כל שורה בקובץ.
# שורה מפוענחת רק כשמבקשים אותה. האינדקס נשמר בתיקיית הנתונים של התוכנה, ובפעמים הבאות נטען בפחות משנייה.
# הממשק נשאר כמו של המילונים הקודמים: reference_positions_dict.get(pos) מחזיר רשימה של מילונים
# {"pos", "name", "ref", "alt"}, ו- reference_names_dict.get(name) מחזיר מיקום גנומי.

REF_CACHE_VERSION = 1  # להעלות את המספר אם משנים את אופן בניית האינדקס, כדי שאינדקסים ישנים ייבנו מחדש

# שורת רפרנס תקינה: מתחילה ב chrY או ChrY ויש בה לפחות 5 עמודות. העמודה השנייה היא המיקום הגנומי
_REF_LINE_PATTERN = re.compile(rb"^(?:chrY|ChrY)[^\t\n]*\t([^\t\n]*)\t[^\t\n]*\t[^\t\n]*\t", re.M)
_COMPLEMENT = str.maketrans("ACGT", "TGCA")


def _parse_reference_line(data, offset):
    """מפענח שורת רפרנס בדיוק כמו שהקוד הישן עשה. מחזיר (מיקום, שמות, ref, alt) או None אם השורה לא תקינה"""
    end = data.find(b"\n", offset)
    line = data[offset:end if end != -1 else len(data)].decode("utf-8", errors="replace")
    fields = line.split("\t")
    try:
        pos = int(fields[1].strip().strip('"'))
        snp_names = fields[2].strip().strip('"')
        ref = fields[3].strip().strip('"').upper()
        alt = fields[4].strip().strip('"').upper()
    except Exception:
        return None
    return pos, snp_names, ref, alt


class ReferenceIndex:
    """מחליף את המילון reference_positions_dict: מיקום גנומי -> רשימת הווריאנטים במיקום הזה"""

    def __init__(self, data, positions, offsets, flips, n_unique):
        self.data = data            # תוכן קובץ הרפרנס (לא דחוס)
        self.positions = positions  # מיקומים גנומיים ממוינים (אחרי המרה ל hg19 אם צריך)
        self.offsets = offsets      # המקום של כל שורה בתוך data
        self.flips = flips          # עבור רפרנס מומר: 1 אם צריך להפוך את הבסיסים (גדיל הפוך), אחרת None
        self.n_unique = n_unique    # מספר המיקומים השונים (כמו len של המילון הישן)

    def __len__(self):
        return self.n_unique

    def __contains__(self, pos):
        return self.get(pos) is not None

    def keys(self):
        """כל המיקומים הגנומיים השונים, ממוינים"""
        previous = None
        for pos in self.positions:
            if pos != previous:
                yield pos
                previous = pos

    def get(self, pos, default=None):
        if not isinstance(pos, int):
            return default
        i = bisect.bisect_left(self.positions, pos)
        variants = []
        while i < len(self.positions) and self.positions[i] == pos:
            parsed = _parse_reference_line(self.data, self.offsets[i])
            if parsed:
                _, snp_names, ref, alt = parsed
                if self.flips is not None and self.flips[i]:
                    ref, alt = ref.translate(_COMPLEMENT), alt.translate(_COMPLEMENT)
                variants.append({"pos": pos, "name": snp_names, "ref": ref, "alt": alt})
            i += 1
        return variants if variants else default


class ReferenceNameIndex:
    """מחליף את המילון reference_names_dict: שם ווריאנט -> מיקום גנומי.
    מחפש את השם ישירות בתוכן הקובץ (לוקח שבריר שנייה), במקום להחזיק מילון של 3 מיליון שמות בזיכרון."""

    def __init__(self, data, liftover):
        self.data = data
        self.liftover = liftover

    def get(self, snp_name, default=None):
        if not snp_name:
            return default
        result = self._find(snp_name, ignore_case=False)
        if result is None:
            # תיבת החיפוש הופכת את הטקסט לאותיות גדולות, ולכן שמות עם אותיות קטנות ברפרנס (לדוגמא Page63) לא נמצאו.
            # אם לא נמצא בדיוק כפי שהוקלד, מחפשים שוב בלי הבדל בין אותיות גדולות לקטנות
            result = self._find(snp_name, ignore_case=True)
        return default if result is None else result

    def _find(self, snp_name, ignore_case):
        data = self.data
        needle = snp_name.encode("utf-8")
        if ignore_case:
            occurrences = (m.start() for m in re.finditer(re.escape(needle), data, re.IGNORECASE))
            wanted = snp_name.upper()
            name_matches = lambda names: wanted in (n.upper() for n in names)
        else:
            def occurrences():
                i = data.find(needle)
                while i != -1:
                    yield i
                    i = data.find(needle, i + 1)
            occurrences = occurrences()
            name_matches = lambda names: snp_name in names
        result = None
        checked_lines = set()
        for i in occurrences:
            line_start = data.rfind(b"\n", 0, i) + 1
            if line_start in checked_lines:
                continue
            checked_lines.add(line_start)
            if data.startswith((b"chrY", b"ChrY"), line_start):
                parsed = _parse_reference_line(data, line_start)
                if parsed and parsed[1] != "." and name_matches(parsed[1].split(",")):
                    pos = parsed[0]
                    if self.liftover:
                        lifted = self.liftover.convert(pos)
                        pos = lifted[0] if lifted else None
                    if pos is not None:
                        result = pos  # כמו במילון הישן: אם השם מופיע כמה פעמים, המופע האחרון בקובץ קובע
        return result


def _reference_cache_path(ref_path, lift_hg38_to_hg19):
    suffix = "_lifted_hg19" if lift_hg38_to_hg19 else ""
    return os.path.join(yda_dir_path, f"ref_index_{os.path.basename(ref_path)}{suffix}.bin")


def build_reference_index(ref_path, lift_hg38_to_hg19=False, progress=None):
    """טוען קובץ רפרנס ומחזיר (ReferenceIndex, ReferenceNameIndex). משתמש באינדקס שמור אם הוא מתאים לקובץ"""
    with open(ref_path, "rb") as f:
        raw = f.read()
    source_hash = hashlib.sha1(raw).hexdigest()
    data = gzip.decompress(raw) if ref_path.endswith(".gz") else raw
    del raw
    liftover = get_hg38_to_hg19_y_liftover() if lift_hg38_to_hg19 else None

    # כל מה שהאינדקס תלוי בו. אם משהו מזה השתנה (קובץ אחר, עדכון של הרפרנס, שינוי בקוד ההמרה) - בונים מחדש
    cache_key = {
        "version": REF_CACHE_VERSION,
        "source_sha1": source_hash,
        "lift": bool(lift_hg38_to_hg19),
        "chain_sha1": hashlib.sha1("".join(HG38_TO_HG19_CHRY_CHAIN_B64).encode()).hexdigest() if lift_hg38_to_hg19 else None,
        "byteorder": sys.byteorder,
    }
    cache_path = _reference_cache_path(ref_path, lift_hg38_to_hg19)

    # ניסיון לטעון אינדקס שמור
    try:
        with open(cache_path, "rb") as f:
            header = json.loads(f.readline().decode("utf-8"))
            if {k: header.get(k) for k in cache_key} == cache_key:
                n = header["n"]
                positions, offsets = array("i"), array("q")
                positions.frombytes(f.read(4 * n))
                offsets.frombytes(f.read(8 * n))
                flips = None
                if lift_hg38_to_hg19:
                    flips = array("b")
                    flips.frombytes(f.read(n))
                if len(positions) == n and len(offsets) == n and (flips is None or len(flips) == n) \
                        and (n == 0 or offsets[-1] < len(data)):
                    return ReferenceIndex(data, positions, offsets, flips, header["n_unique"]), ReferenceNameIndex(data, liftover)
    except Exception:
        pass  # אין אינדקס שמור, או שהוא פגום - בונים מחדש

    # בניית האינדקס: מעבר אחד על כל השורות
    rows_pos, rows_off, rows_flip = array("i"), array("q"), array("b")
    for count, m in enumerate(_REF_LINE_PATTERN.finditer(data)):
        if progress and count % 500000 == 0:
            progress(count)
        try:
            pos = int(m.group(1).strip().strip(b'"'))
        except ValueError:
            continue
        flip = 0
        if liftover:
            lifted = liftover.convert(pos)
            if not lifted:  # מיקום שאין לו מקבילה ב hg19
                continue
            pos, flip = lifted[0], 1 if lifted[1] else 0
        rows_pos.append(pos)
        rows_off.append(m.start())
        rows_flip.append(flip)

    # מיון יציב לפי מיקום, כך שבתוך אותו מיקום נשמר הסדר שבקובץ (כמו ברשימות של המילון הישן)
    order = sorted(range(len(rows_pos)), key=rows_pos.__getitem__)
    positions = array("i", (rows_pos[i] for i in order))
    offsets = array("q", (rows_off[i] for i in order))
    flips = array("b", (rows_flip[i] for i in order)) if liftover else None
    del order, rows_pos, rows_off, rows_flip
    n_unique = sum(1 for i in range(len(positions)) if i == 0 or positions[i] != positions[i - 1])

    # שמירת האינדקס לפעם הבאה. קודם לקובץ זמני ואז החלפה, כדי שלא יישאר קובץ חצי כתוב
    try:
        header = dict(cache_key, n=len(positions), n_unique=n_unique)
        tmp_path = cache_path + ".tmp"
        with open(tmp_path, "wb") as f:
            f.write((json.dumps(header) + "\n").encode("utf-8"))
            f.write(positions.tobytes())
            f.write(offsets.tobytes())
            if flips is not None:
                f.write(flips.tobytes())
        os.replace(tmp_path, cache_path)
    except Exception as e:
        print(f"could not save reference index: {e}")

    return ReferenceIndex(data, positions, offsets, flips, n_unique), ReferenceNameIndex(data, liftover)

class ReferenceData:
    """רפרנס טעון: positions (מיקום -> רשימת ווריאנטים), names (שם -> מיקום), info, path, lifted"""
    def __init__(self, positions, names, info, path, lifted):
        self.positions = positions
        self.names = names
        self.info = info
        self.path = path
        self.lifted = lifted


def load_reference_data(ref_path, lift_hg38_to_hg19=False, progress=None):
    """
    טוען קובץ רפרנס ומחזיר ReferenceData. זורק שגיאה אם הטעינה נכשלה.
    lift_hg38_to_hg19: טוען רפרנס hg38 וממיר את המיקומים ל hg19. משמש עבור קבצי BAM שמיושרים ל hg19
    progress(n_rows) נקרא בזמן בניית האינדקס (רק בפעם הראשונה)
    """
    ref_file_info = detect_headlines(ref_path)
    positions, names = build_reference_index(ref_path, lift_hg38_to_hg19, progress=progress)
    if lift_hg38_to_hg19:
        ref_file_info["ref"] = "hg19 (lifted over from hg38)"
    return ReferenceData(positions, names, ref_file_info, ref_path, lift_hg38_to_hg19)


##########################################################################################################
                    # איזור תמיכה בקבצי BAM (פייתון טהור - בלי pysam, כדי שיעבוד גם בווינדוס)
##########################################################################################################
# קובץ BAM הוא קובץ דחוס בבלוקים של BGZF (סוג של gzip) שמכיל קריאות מיושרות לגנום.
# כאן קוראים רק את הקריאות של כרומוזום Y, ובכל מיקום גנומי שיש ברפרנס סופרים איזה בסיס מופיע בקריאות.
# אם יש לצד הקובץ אינדקס bai קופצים ישר לכרומוזום Y, ואם אין סורקים את כל הקובץ (מתאים לקבצים שחולצו רק ל Y).

# ספי איכות לקריאות BAM
BAM_MIN_MAPQ = 30          # איכות מיפוי מינימלית של הקריאה
BAM_MIN_BASEQ = 20         # איכות מינימלית של הבסיס הבודד
BAM_MIN_READS = 1          # מספר קריאות מינימלי במיקום כדי לקבוע אלל. נמדד שאפילו קריאה אחת אמינה מאוד (כ-0.1% טעות)
BAM_MIN_ALLELE_FRACTION = 2/3  # האלל המוביל חייב להופיע לפחות בשני שליש מהקריאות במיקום

# דגלים של קריאות שמדלגים עליהן: לא ממופה, משני, נכשל בבקרת איכות, כפילות, משלים
BAM_SKIP_FLAGS = 0x4 | 0x100 | 0x200 | 0x400 | 0x800

# אורך כרומוזום Y בכל רפרנס - כך מזהים לאיזה רפרנס מיושר קובץ ה BAM
BAM_Y_LENGTHS = {59373566: "hg19", 57227415: "hg38"}
BAM_Y_NAMES = ("chrY", "Y", "chr24", "24", "NC_000024.9", "NC_000024.10")

# קטע קובץ ה chain של UCSC (hg38ToHg19.over.chain.gz) רק עבור chrY -> chrY, דחוס ב gzip ומקודד ב base64
# משמש להמרת מיקומים מ hg38 ל hg19 עבור קבצי BAM שמיושרים ל hg19, כדי שאפשר יהיה להשתמש ברפרנס hg38 המלא והעדכני
# מקור: https://hgdownload.soe.ucsc.edu/goldenPath/hg38/liftOver/hg38ToHg19.over.chain.gz
HG38_TO_HG19_CHRY_CHAIN_B64 = (
    "H4sIAAAAAAAC/42cy5IjyY1F14yv4F4mM38/PmWWY73p2Wih/1/oXMDJYFYic9QqVniRQQ93OB4XF6D++vt//+9fz1LH3r2utZ5/"
    "/f3v/3n2WcpsuT//8cyJ/55ljFlLbufjXWftY9wfr5V3HflZ2lXbKvmRV+W/R9fH1xp9MN61nDfmGLnmR3rkulte15w15Uctqa5z"
    "x1gPPr9qr1zzldO0axvp0R5T/158faZ1Zd5KfPeqS4Nx5bzHYzxKuXKrvMMn0y65+Fw7P/qjXqtpAVfxe3LqDz0lXX35o5Jdhp7T"
    "88XaCx/m4ZMsvykXv6s0v1kryEzRubarDHt3T9acrqYN18Z3qn2ae7L3V2u219bmg0+4vT+4hTu7rXBcs/W8ebOnnfcRUE6syHfl"
    "IpLQuXTbLOLg7aXdNL7IbaXZ3Y2lSYDMZbdX/xaH5pvePsn2a/HNjoz067DZ2N4jt86ZMv1iHp+g9Netevo1/fu5u1yKz84uHhzS"
    "Gghos1feSY/9KNwwph1GXkeOxf5ZbVZEkzb3bY5O90/WZ29P+zsXvw4TMEcztp/60jWXywS13me08/laPwdc29SqUnvrZ5mjsiL7"
    "x0uHcy1VOjoTR1GT/XehvihuS229Nbf3NnjUanu+vttrn8OfWouO0J7/OoB5RrlIL9s1S/cNldeOtgnfNDqXo9OjTt9P7WeePI/W"
    "tcJ5rZ11YM11rzb06VEGBzyn6QWizMXubzMll35drNfVPCXMQN/M3abFzvJE+jy9saC6H8O1y5Vv6DEVFdbakk4aCxwvG6p1Vz8w"
    "zhvZ4CUwzfPha4ZmhsYHzc8844CGy6yV5dphe5UlNVY3uHvmno+s9irHZaTm720XEW8h2iObWvs+Zj/xT77DPtxB9N3dpEYufkgl"
    "LRc9mtllMkkGe8SFaKbvi2nTa2klm7jaMnckw9so9dZdms1MvO7ejkCGLye3zSMl+i2Ltc+kUyaJnIYLYBydltPLbiLI4qympTJs"
    "1PFjPtoc2bJVzL4kMSarM73u5zyzmedMWLoWVjYrtFVk35kigQ9wzo9surHnS4VXnb5ELKjnbCeIwg+c0exzty8WlNviTFGcPuvL"
    "i7U15q71uv6yOMSBERqCKNQHQQX3p/eyvfdnIOprj0mc0XvD3surXazqiI4Fzn2E2LaLp+ZjaZXA4+LsyNO/sBKO+LWwXbCnmoN1"
    "nbiICk1b4Nd1/fOJw905PfEKJfXnbO1CUfd74qI1rB2E3Yay1KZBX6Ok7xPjZXJfSYOBMdenYi6uliPt2DS6Stga+CrUCCnjhdyc"
    "1nGqeHAdeUdzq8vgKPMxpIwoHggNlUXfiN9tNHwwUTp7/FquWnmvbTPIcnnsRCnlKuVft4VjNGAuU77Fe6wCQ+yr+mngBjjS+kAm"
    "C2f9kgsyGiWCI8AKgo0JaPL6r+TS5iV3g33gAodMla0aAugysoZ3m/gl+Wj073rp/Ozli4iKdKPZwOAHDs/8ZTV8wnplHn1IaEmS"
    "mrJkxFgNOFSXUu3HqvFcfWRDBnglMIYbF193HILj0Ex6d6zsEKK95PcKeqX1ccux88WvclS84IAi/Sorlf6UlvCPFsqRE/2U4x6m"
    "NUNxKSOnTCzJCY3DpqV62q35lC1Pwmd54fuWME9zLEP0Pe5XYWXI5/ItxNBNDIhgEFqPHHJae7rLeqsNu8Q52xlUIgd6Ne/Nrz83"
    "nzC1miIl6m1rR9h9xZd+3/w+e2awcCIVhaw6xLMNRVizIXOm2t9EtdZD98zRjm6gGVIB/SUnjmeVjy9T8KhNoO0YXYiJAEc4rW8L"
    "Vbg0rRJuUsjo6GIVDEUbsBy8FBp9Nono+2jf9li0Do5Gg7U1+HOPyABnWpcGuPRWn13LbzU5VMxnr5z0gQct9eMkZ3o9HqeA6QQi"
    "BogSVzRoHM2IRawhAwTEQEokDHEeW8oJQeX4m4a+IO+qJTWPQHvl90J6JwxHij7ayNsUfSpZCRZCWJrdzhp41DjrYVDBn7sOnFjS"
    "9qw8gVCjY2vIZZGBgBzv4yrv02q7HU1Hc9kNJ5+zeVesHq3oy/fR5JDkD5qMdxm6fsEJfeO1PzQhB+eMmPbkspjgh/SMTzjm4ja6"
    "ZSr8sTxjmCXxbwG0Tl6FglZ3Y1npFX8sX1LA3yQPfMqCSSPGHbJHfofjL2JHPMX89JxlzVjsGMURe9naigCqHAI7dSmzxEXsATlt"
    "E+rOGDwK1YFmSh6UCXzIS17ptbBEYhUtjPABOrFIgkh7tLAlfOULy3ICeTfhbP0Z5po4aUDslPd+rI6OILfe7HW9Upkk19Tsdck3"
    "FFyb/XXduAJbm3tGi8RpN1ukHl5/dVCTHAKl7RLKxEiOg7Rn16QMtaSJwr5j68L3RCFhADVqtYHS8u/aVHEXACoN+I7zAkRpT21x"
    "vWmYFxTGUA675JSvhcpkQeLOna8lECvDfeNq22rmPvBN6deoBCDnPRKfYdmolNjscg6tw9R5HizTDrxj2XjbZFqvdLsolytCKViH"
    "e/ZUb2yG9FoYOusSwGQAWM3RIgF9mKNCZ8kD1a5byl3kDLrQb93Y9v5AgdhWqKuayXSVFDIUR0dXhg041fTEhZLqCmgViyRTEWQq"
    "XCtsgL6ToJmpJMZd9FLO9fbnfJXUNcRdEw+lwazQN7+HTHejJNTiKZbIAzEKRFKdQPJ0fSvw8+eSHyXKEhrXrmYqWdnWg4xoKWkS"
    "LhsKP5xlgmKBplLqwaxdqDRH3lJJSg/hIwl4Tfd+IrckLsu2Ya4VvCmCQh5dyUzzvN+MfCYRIa5aY/wZBOoBCTceQUR1RIsi5y92"
    "zJzhbqFLQujFBgqTz4bRX4MIiS/jNa5a3qj9fZaoP4ofPa+tKTMGByn7/UGB9RgUmFWL4SNi1J4O6Kxv+KGw1WrowciI2u3KIkGv"
    "E/+XfPKzbM3bxLDhAxB01Tm/fSX+DGwX+Qwd07AB6XToK0nUszl0kDlZBanp3sYqQkgNEVKrHS0jq7gfCIYJI4iMW6YAVuozRhQZ"
    "rs51CIhAaCMBI0K/QOJYIkK2XvimfPJ9sDJQjc9xSJbBA3qmKLElLISBF1OvvuE1Dsp4r5UEduzQp5srZ9DBHyPy6e7KNRAv8SRV"
    "KxtgPllWFz+Ykc905Ic3u5/YewqwNdaFRjEbz/gmmY4FsCLL0glscyKibXQTIb7rJQe+9AdFeEwDykZtkoptsZu4a8JKNT42KxuA"
    "DcR9iM0bIhlOfoHIAIsPYW2RwpBXjSwBv1v1AmzhPoTn5ryM9GlF4KcZ3Da6bJakSDpI4/bDcjYSOJ1Kw1FlPVNMTwXAEw0eog7l"
    "7XACepuX8kC4Hb5PmlJQL15gShwebq8rYrI/YFT32UvtxnkPZTodEvFO4KC6v2v97h6HiYY1knIfCgaSMsc+iLcZMSpbU4wGSBbC"
    "8kOWJqqONM0UUGQze9oSPfLu4huzMbZCViAy8C5A4khY++SU2YS8+sOYOGhD43Bxlux8yEV2vSBdHqbIl84WZrqKmRTHqohrSLol"
    "o/KV1ZEOslzBqSW+OWfjH4aB8EyU5wtgUD0PySnmC2AUEZOM4DFQJEzEWOIidh28M3SmEj+fiJ7PyiTwcALkb1EraIQZxCTzNVAC"
    "2f4+jN9BCYa99DRsHo8MCZ0OUfkiCve5ChF4lg/0wQVtySkrEULiqCQ7nyJMFdffC52pziDlA7AoVWUiLPibqUPciNbWFZYDnJdx"
    "TarG6CimE43CcU1E8P0s8UCRE4RsK4YHxuqrhzEECF/uGMJUaCbMQL93kjDiEP9CXCZL0HHVaYWzQx7W+zHaNNgNTujk0A/5W14O"
    "votcDFUU3Oyb1NsljFxd/7N4kkaOKL1P7J103LlhZH2riPRGj8JAPUS4JKrOu8B513BnlZTQt4iMn9AtFEIsMbZ8ON/PoE4RAtRc"
    "RJ5pgLuKYeMGA/jZkP3KX5PxgbbGG62smkZoDXylVIPoacyYOELFij9F7/EFrFGwV5HLiTeIK3HgYAcxhA+5F2prRinxdba6oaeJ"
    "N8q5+7SKBZUXkn+WbUUzhyIyC6PVUK5bLKwvAgoN15ENt4MXRovFwtjEAktcwX74ERIMRQqerr+wXM8UFCDfpN3r0ZNSUohRzOZs"
    "QLwPUwYx4f5og0X4NnIG2zahPyvXvRRuXrRPjlgfw0DLzLJXqWdMj5Y5b6dFrGiquApM7240bRqH4G93vKdiu3Ooa3iIfitdBIaU"
    "i988D2dOLiRRuAes5X4GOCncFKZiXBLAqoYOmOVBIbivWUJecm5s6j133yNcP/QZmM94KhDnDpUCr99ezh29TslivTITQgNxkuhy"
    "QBzKmu8nlpCAaLL86XGl71gNJ87J1VB5slwbgKKJ/FMpD2yF5o92qjDtfmIO/UFd2LixCQuEF3JxMJmjflAeMyvClocRsej3OrW3"
    "fuNjonMLzSx1nJwNSPNX/LTpeJxkkxQbCpES1W3AJHU1igrYPgKwwV49jgqUXeetB2LfkQ+Y6mSd5RZWoeoVOmiQeHVTItuK/ZvS"
    "NQ3QiPoclOqmVTpOmTMJP83iRRacnRMT7weDSkK5ETBStgGUYhhRVSVMPlgqDgHZl6BQe+9K3Rdhikl5rFs6tsGT5deySZO5ITpB"
    "87hucj8tRzkADlbcrnvaNmKnQOUl+QBHR0o2RYj0m71vBP7QwxFxk7vSKb8SOQOqwa4EPL1jPk0iVZXynjyHhy+iEcwNp5fC5EXa"
    "ZAPSrfys6HdVpdrbG+arNUSbMaJ/vZoiDLuKPCCDgFcCDmJV3YFKswxF8Nuw4FVeVfPTrqJKiMp5qnn4g5YB9exfqlZ8WnDhDyvz"
    "X+30dHj3yfRV4Q79qvMk0wY7Q0GJJjIyGEhJDpRVLUyKePcpwDyFLoV2iO7MVAkDmkCSzukrSIJYh+/+4LRzjP76cu5gC979XjtI"
    "ifoqibrCpUDSm1utP5AfPqcGoMOYLmDOfKggqRppk6gBTkLmwOuTPVMScT8yrFliAqikDfZNKf7kESUsar6A2XrngeL12g+5yU7m"
    "EpFDTOWIOfHBItzgcLco6xfjwSbvh+SwFn1AuB1MGT+UUEourxjfnuB3nZA6eN6Tk97FeHJZNkJQJWyMGEBA8bwqBiBjohw1NPGH"
    "Sp85gptJ3XcR/g/8tc39dZz+mDGRCvD2gd6jB2os0Gm9w5LYoxUnK90gxMlawmTF1NWzFiD9ttziKjdyJOaHeRZVUbInH8wUR9Mt"
    "hX7zrmJm1qScmO/JMeNw5c7/vbsNfot1XaJ7QoYm816vCjo4RPUv1NqMgvYsaBIl4xDW8Fn8i6JSuxdy689nEQtyU3W32b4V6OA6"
    "APubbA0uEEqTY2z7VSfX67qLkUUnEeIGCc8HIWHnNPrH6Ss7ErAqd0IHGN+xJ7QykljVlGNQQlfLS7Xww09MXHjn9BYgtCHgsEVf"
    "5VtS1H3C0MqB2ePQqBkXH2Dper7R45hqGMh3zY6NhVwhZ7ONGz8mGRKpWNhNpAIs4WjVEec0ar/NHeoszOwRAejWBgTpGIjwwbqB"
    "t5BYEh/yLuHModZKAATk6QcFWiI4ihhV0NB1fytD/gNLrHheXUg4Ebqq6Vno+oNtWWOFiYMlWJZBpB/iCMl3uaWFd1jKfMr4YHJy"
    "cBKKqHhENCuoTwp9NHG6DkMwzqoSvMOMpBqJaGJvx3wBBhHLSG0aGakOMJV5RKZlNW6S5arVs+nP9cHN6HmRMQ25MEPjpeY4GKRX"
    "YR+nrmJFUyJNcqkCGC+Gn48JeRJXDxvsGOYpGXKnilkrPO2tssgHeiHUfxcvqRXemnuDSCzqdEohNIC7Z1ZqB7wj6Yp5XiDibm2Q"
    "6vB4P6e22HeXZArMIK/fqRLiJwO6X8RKiRF/z51iMgOvaptmMHMc0TAjz1tB0qZPWzywiH3xsUPtAG/OhK68qPk7m4oTKEooK6iK"
    "7QNqKrJ5lMOYZiuXi7e96aS40D26itFvPjFyZ6ukfAaCOhgVqnGtffM9sdfHQVrxlAHw6lfallYBwBMCIjzBEK/x/83NrcsCJ15/"
    "lv9+7vUxN/lewEiojU9JiOq2KTB/JD1Ul7IBUUrAqqrpmAK7+gsgx9Gf9zMgz8KK4xQRYIOb9P4qdhqqPIkiESY4jy4e/p39Y9qR"
    "51LliwunGSmMQuRaXv1RvKU3COBulY+iVm08BOwQlV/SzbfmzBL63yr2IauBcoU+EsDiqRogUdnHVosVdZos+h9g3VWjIPoqy1U5"
    "xrwfsIYiBBkKlRzVbymJ6ecDaqOe1s6cVKfew+pPquKR4sipchTM1L8YLv4lCuCbCGbFVwaltaiTdYkI8wGRjwatSaqSVX56M2Ux"
    "Ej1+xrB0irGIUuJDMxZBP2ruauhBd5a61tlAU0PmFt94px+maBHytRTKBvcdX50QbWiOH9EzRVhafsFsed0NbDv0/9XcwrxZ9C+K"
    "BOEGiy5FInWCUyS/KlYKNF4RtzukTHJgypM54aLeTjb4uSviRlBGwV0udVSBa2dQLx1W3pywLHWzDmL8dWe0hKTozJfi7fDBDmcl"
    "L9eGfLBsbog4jPqDNxphcja9vkt0X6Gg6KSZPhAXQu6fZGjickQjXLdF97uM80Vflxptz+AbKtTaqZM3JVcaqFeSZMIaYKjA3XP3"
    "+UPp3oD5qeHHYHY4sVtEJiIg+O30ZeoaxHgMSEUAXWvAeKr5kYJu8YH8M3Lpn/jbeua+l9hAuLPatZb9XRbqZWCnujbrHAMhJ1XT"
    "x0079rg2AaGZfbB7TBFkozbVU0CaCaxXYyPe6aZNS1wNWl2x1wYhQ/8Zq4zQpO4++47JyxL2YKCswoI+WCNUEtjFfgbkgHgFMuw2"
    "P80xjLVZWYkus81Qwamfbx8MoRxoEECxup3e86YZAFk181q7mw1WZJSAma6CkQ2m1ozSQA9/zA0xUmOZEzCP8GN0BpfiWRqoTG2Q"
    "KjgV/Vro5t5WCMB308/xfDDDNj28Od7WB5gNcw8Vt1l3/pg70hUQihJACnYjDN+ofzkD3I1+E1PkUcfNq4ZFz1Ws4AF+CyE30ALH"
    "YgPoBSbpamdRj8B73hJXu5QbLCPtU4kLQ54bOBomGcsSeNcv9m6isM0RcyPD6gBVFYEfkGlKXqZZ2ShpSKah+tkHCVmiHhn0fpri"
    "5RBWAyraPAM4TApGTDPUgPWeFwwSepFkSrd/oK/1M5Qz0AIgIoCa68u8oQmSaLXs1xl0GXdVNe2ylI3Sv97VlHtTJzv6ZSnOVkQA"
    "PQ47h8pWxZq4sqn6J5cLHOvq21R/JwzKEhVOdnPdLQX64cj3ZxGnFcPU9BcqNuOWz8C8DeFavyS4jdH6uKL8xbofbDBy/71aVGTx"
    "WbyN9Szf3bBpxkIXmyd2KQUCwoDJaqoPUERCGcpHKkD6ddNtK4Btjs51mTF0tqTBBup7QSC4PYi88sknxr8psVTUBquFPLH64bYP"
    "cHcut6xfY97KQok/hLaGaJ0mjj2q5ODmqKY3agLqILyBQklRd0+RlekSuWkpRNGWfKCm1qQfO6OEd1NnDxPEqdzYB3vu2Hus/fHz"
    "GtXSxqcgckxm4rmSXUYLraYpuvqAVKDqx4MkPnfdM4cdCuQiOg4uK4SRFG+6J25qVn7q17LKMz94nDEiT4caqDuAaw7I65PDJh8g"
    "Y/2UHEEI995yGMG5gR1Yj3H0MUMmx+tUWVLLkzqw9bNnr7XdXYw9KjRDkZlOAO7jMGi/efABitbUQJfah33E7dz6gUPWpYa0HrOJ"
    "ELABABq7g1xRja99TBtGquKpfJkt9m140jNAZzgKdRN/Nr6VqGpVplVMuPwghKoeGh8QjGj7xOj1a+sPcnPEHSoG6DSYPaYemLPe"
    "XTj6ldKyCvRNGo6IOaniu7L9SOGHVKinM8BRiHkr9cuK42mzuuZ02TWOqjRCnIH94glTaNYzfnNfAXipanK3yyo/qPDcLxUWCMXR"
    "8H+z8OHda8jiW5e0WptrbBmifE8tG31R38wUiV/KB2YJhJDMnXH5wT9Y+coHaKMKA118yIdwR2hpFhKLYfgQCZEmnAF5lUgrwPz1"
    "wc5HFkGkLdsuo/xwYnXeJ6YVQyd9AJawjUZIZdnlBxSbBZ5tgMaocxc1gCNW4eU/1vOQxWhDAAA="
)


class BgzfReader:
    """קורא פשוט לקבצי BGZF (הפורמט הדחוס של BAM) כולל קפיצה למיקום וירטואלי מתוך אינדקס"""

    def __init__(self, path):
        self.f = open(path, "rb")
        self.buf = b""
        self.pos = 0

    def close(self):
        self.f.close()

    def _read_block(self):
        header = self.f.read(12)
        if len(header) < 12:
            return None
        if header[:4] != b"\x1f\x8b\x08\x04":
            raise ValueError("Not a BGZF/BAM file")
        xlen = struct.unpack("<H", header[10:12])[0]
        extra = self.f.read(xlen)
        bsize = None
        i = 0
        while i + 4 <= len(extra):
            si1, si2, slen = extra[i], extra[i + 1], struct.unpack("<H", extra[i + 2:i + 4])[0]
            if si1 == 66 and si2 == 67 and slen == 2:
                bsize = struct.unpack("<H", extra[i + 4:i + 6])[0]
            i += 4 + slen
        if bsize is None:
            raise ValueError("BGZF block without BSIZE")
        rest = self.f.read(bsize + 1 - 12 - xlen)
        return zlib.decompress(rest[:-8], -15)

    def seek_virtual(self, voffset):
        self.f.seek(voffset >> 16)
        self.buf = self._read_block() or b""
        self.pos = voffset & 0xFFFF

    def read(self, n):
        while len(self.buf) - self.pos < n:
            block = self._read_block()
            if block is None:
                break
            self.buf = self.buf[self.pos:] + block
            self.pos = 0
        data = self.buf[self.pos:self.pos + n]
        self.pos += len(data)
        return data


def bam_read_header(bgzf):
    """קורא את הכותרת של קובץ BAM ומחזיר את הטקסט ואת רשימת הכרומוזומים ואורכם"""
    if bgzf.read(4) != b"BAM\x01":
        raise ValueError("Not a BAM file")
    l_text = struct.unpack("<i", bgzf.read(4))[0]
    text = bgzf.read(l_text).decode("utf-8", errors="replace")
    n_ref = struct.unpack("<i", bgzf.read(4))[0]
    refs = []
    for _ in range(n_ref):
        l_name = struct.unpack("<i", bgzf.read(4))[0]
        name = bgzf.read(l_name).rstrip(b"\x00").decode()
        l_ref = struct.unpack("<i", bgzf.read(4))[0]
        refs.append((name, l_ref))
    return text, refs


def bam_detect_info(file_path):
    """מחזיר מידע על קובץ BAM: הרפרנס (hg19/hg38/None), שם כרומוזום Y והאינדקס שלו, ושם הדגימה"""
    bgzf = BgzfReader(file_path)
    try:
        text, refs = bam_read_header(bgzf)
    finally:
        bgzf.close()
    y_index, y_name, y_length = None, None, None
    for i, (name, length) in enumerate(refs):
        if name in BAM_Y_NAMES:
            y_index, y_name, y_length = i, name, length
            break
    sample = "unknown"
    for line in text.splitlines():
        if line.startswith("@RG"):
            for field in line.split("\t"):
                if field.startswith("SM:"):
                    sample = field[3:]
                    break
            break
    return {"ref": BAM_Y_LENGTHS.get(y_length), "y_index": y_index, "y_name": y_name, "y_length": y_length,
            "sample": sample, "creator": "bam", "creation_date": "unknown"}


def bam_find_index(file_path):
    """מחפש קובץ אינדקס bai לצד קובץ ה BAM"""
    for candidate in (file_path + ".bai", file_path[:-4] + ".bai"):
        if os.path.exists(candidate):
            return candidate
    return None


def bai_first_offset(bai_path, ref_index):
    """מחזיר את המיקום הווירטואלי הראשון של כרומוזום מסויים מתוך אינדקס bai, או None אם אין"""
    with open(bai_path, "rb") as f:
        data = f.read()
    if data[:4] != b"BAI\x01":
        return None
    p = 4
    n_ref = struct.unpack_from("<i", data, p)[0]; p += 4
    for r in range(n_ref):
        n_bin = struct.unpack_from("<i", data, p)[0]; p += 4
        best = None
        for _ in range(n_bin):
            bin_id, n_chunk = struct.unpack_from("<Ii", data, p); p += 8
            for c in range(n_chunk):
                beg = struct.unpack_from("<Q", data, p + c * 16)[0]
                if r == ref_index and bin_id != 37450 and (best is None or beg < best):
                    best = beg
            p += n_chunk * 16
        n_intv = struct.unpack_from("<i", data, p)[0]; p += 4 + n_intv * 8
        if r == ref_index:
            return best
    return None


# קובץ של אישה: ב-BAM / CRAM של אישה יש קריאות ש"נופלות" על Y (אזורים שדומים ל-X, הצנטרומר, PAR2), ומהן יצא ענף מזויף.
# בגבר רוב הקריאות האיכותיות (MAPQ>=30) של Y נמצאות באזורים הייחודיים לזכר; באישה כמעט אף אחת.
# נמדד ב-1000 Genomes (tests/sex_diag.sh): גברים 65%-75%, אישה כ-3% (גם ב-1% מהקריאות). hg38 בלבד
MSY_RANGES_HG38 = ((2_781_480, 10_000_000), (12_000_000, 23_000_000))
MSY_MIN_FRACTION = 0.25
MSY_MIN_READS = 200  # פחות קריאות איכותיות מזה - אי אפשר לדעת


def _in_msy(pos_1based):
    return any(a <= pos_1based < b for a, b in MSY_RANGES_HG38)


def bam_msy_stats_samtools(file_path, y_name, executable):
    """(קריאות איכותיות ב-Y, מהן באזורים הייחודיים לזכר) - דרך samtools view -c"""
    import subprocess
    kwargs = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    base = [str(executable), "view", "-c", "-q", str(BAM_MIN_MAPQ), "-F", str(BAM_SKIP_FLAGS), str(file_path)]
    total = int(subprocess.run(base + [y_name], capture_output=True, text=True, **kwargs).stdout.strip() or 0)
    regions = [f"{y_name}:{a}-{b - 1}" for a, b in MSY_RANGES_HG38]
    msy = int(subprocess.run(base + regions, capture_output=True, text=True, **kwargs).stdout.strip() or 0)
    return total, msy


def bam_count_alleles(file_path, y_index, positions_1based, progress=None, stats=None):
    """
    סופר לכל מיקום ברשימה כמה קריאות יש לכל בסיס בכרומוזום Y.
    מחזיר מילון: מיקום (1-based) -> מילון ספירות כגון {"A": 3, "G": 1}
    """
    targets = sorted(set(p - 1 for p in positions_1based))  # BAM עובד במיקומים שמתחילים מאפס
    n_t = len(targets)
    counts = [array("H", bytes(2 * n_t)) for _ in range(4)]  # ספירות A C G T לכל מיקום יעד
    base_index = {1: 0, 2: 1, 4: 2, 8: 3}  # קידוד הבסיסים ב BAM: A=1 C=2 G=4 T=8
    consumes_ref = (True, False, True, True, False, False, False, True, True)  # M I D N S H P = X

    bgzf = BgzfReader(file_path)
    try:
        bam_read_header(bgzf)
        bai = bam_find_index(file_path)
        offset = bai_first_offset(bai, y_index) if bai else None
        if offset is not None:
            bgzf.seek_virtual(offset)
        seen_y = False
        n_reads = 0
        while True:
            size_bytes = bgzf.read(4)
            if len(size_bytes) < 4:
                break
            block = bgzf.read(struct.unpack("<i", size_bytes)[0])
            ref_id, pos, l_read_name, mapq, _bin, n_cigar, flag, l_seq = struct.unpack_from("<iiBBHHHi", block, 0)
            if ref_id != y_index:
                if seen_y:  # הקובץ ממוין, אז אחרי Y כבר אין עוד קריאות של Y
                    break
                continue
            seen_y = True
            n_reads += 1
            if progress and n_reads % 50000 == 0:
                progress(n_reads)
            if flag & BAM_SKIP_FLAGS or mapq < BAM_MIN_MAPQ or n_cigar == 0 or l_seq == 0:
                continue
            if stats is not None:  # לזיהוי קובץ של אישה
                stats["q30"] = stats.get("q30", 0) + 1
                if _in_msy(pos + 1):
                    stats["msy"] = stats.get("msy", 0) + 1
            p = 32 + l_read_name
            cigar = struct.unpack_from(f"<{n_cigar}I", block, p); p += 4 * n_cigar
            seq_start = p
            qual_start = p + (l_seq + 1) // 2

            # מציאת מיקומי היעד שנמצאים בטווח של הקריאה
            ref_end = pos + sum(c >> 4 for c in cigar if consumes_ref[c & 0xF])
            t = bisect.bisect_left(targets, pos)
            if t >= n_t or targets[t] >= ref_end:
                continue

            r, q = pos, 0
            for c in cigar:
                op, length = c & 0xF, c >> 4
                if op in (0, 7, 8):  # M = X - יישור של בסיסים מול הרפרנס
                    end = r + length
                    while t < n_t and targets[t] < end:
                        tp = targets[t]
                        if tp >= r:
                            qi = q + (tp - r)
                            if block[qual_start + qi] >= BAM_MIN_BASEQ:
                                b = block[seq_start + (qi >> 1)]
                                code = (b >> 4) if (qi & 1) == 0 else (b & 0xF)
                                bi = base_index.get(code)
                                if bi is not None and counts[bi][t] < 65535:
                                    counts[bi][t] += 1
                        t += 1
                    r, q = end, q + length
                elif op in (2, 3):  # D N - חסר בקריאה
                    r += length
                    while t < n_t and targets[t] < r:
                        t += 1
                elif op in (1, 4):  # I S - קיים רק בקריאה
                    q += length
                if t >= n_t:
                    break
    finally:
        bgzf.close()

    result = {}
    bases = "ACGT"
    for i in range(n_t):
        if progress and i % 500000 == 0 and i:
            try:
                progress(i, "positions")  # כדי שהחלון לא ייתקע (מיליוני מיקומים)
            except TypeError:
                pass
        c = [counts[0][i], counts[1][i], counts[2][i], counts[3][i]]
        if any(c):
            result[targets[i] + 1] = {bases[k]: c[k] for k in range(4) if c[k]}
    return result


SAMTOOLS = os.environ.get("YDA_SAMTOOLS")  # נתיב ל-samtools (נקבע בחלון הראשי). כשיש - קריאת BAM מהירה דרך mpileup


def bam_count_alleles_samtools(file_path, y_name, positions_1based, executable, progress=None):
    """
    אותן ספירות כמו bam_count_alleles, דרך samtools mpileup (בשפת C - מהיר פי כמה).
    אותם ספים: MAPQ>=30, BaseQ>=20, בלי קריאות לא ממופות/משניות/QC/כפולות/משלימות.
    -B: בלי BAQ. -x: בלי טיפול בחפיפה של זוג קריאות. -A: גם זוגות "יתומים". -d 0: בלי הגבלת עומק
    """
    import subprocess
    import tempfile
    targets = sorted(set(positions_1based))
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        for p in targets:
            f.write(f"{y_name}\t{p}\n")
        pos_file = f.name
    command = [str(executable), "mpileup", "-B", "-x", "-A", "-d", "0", "-q", str(BAM_MIN_MAPQ), "-Q", str(BAM_MIN_BASEQ),
               "--ff", str(BAM_SKIP_FLAGS), "-l", pos_file, "-r", y_name, "--no-output-ins", "--no-output-ins",
               "--no-output-del", "--no-output-del", "--no-output-ends", str(file_path)]
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = 0x08000000  # בלי חלון שחור
    result = {}
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kwargs)
    try:
        for n, line in enumerate(proc.stdout):
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5 or parts[3] == "0":
                continue
            c = {}
            for ch in parts[4].upper():
                if ch in "ACGT":
                    c[ch] = c.get(ch, 0) + 1
            if c:
                result[int(parts[1])] = c
            if progress and n % 200000 == 0 and n:
                try:
                    progress(n, "positions")
                except TypeError:
                    pass
        err = proc.stderr.read()
        if proc.wait() != 0:
            raise RuntimeError(f"samtools mpileup failed: {err.strip()[-300:]}")
    finally:
        try:
            os.remove(pos_file)
        except OSError:
            pass
    return result


def bam_call_allele(base_counts):
    """מחליט מה האלל במיקום לפי הספירות. מחזיר את האלל או None אם אין מספיק קריאות או שאין הסכמה"""
    if not base_counts:
        return None
    total = sum(base_counts.values())
    allele, top = max(base_counts.items(), key=lambda x: x[1])
    if top < BAM_MIN_READS or top < BAM_MIN_ALLELE_FRACTION * total:
        return None
    return allele


class ChainLiftOver:
    """המרת מיקומים בין רפרנסים לפי קובץ chain של UCSC (כאן רק chrY)"""

    def __init__(self, chain_text):
        blocks = []  # (t_start, t_end, q_start, q_strand, q_size, score)
        lines = iter(chain_text.splitlines())
        for line in lines:
            if not line.startswith("chain"):
                continue
            h = line.split()
            score, t_start, q_size, q_strand, q_start = int(h[1]), int(h[5]), int(h[8]), h[9], int(h[10])
            for line in lines:
                parts = line.split()
                if not parts:
                    break
                size = int(parts[0])
                blocks.append((t_start, t_start + size, q_start, q_strand, q_size, score))
                if len(parts) == 1:
                    break
                t_start += size + int(parts[1])
                q_start += size + int(parts[2])
        blocks.sort()
        # בקובץ chain יכולים להיות כמה קטעים חופפים (משרשראות שונות). כדי שכל המרה תהיה חיפוש בינארי מהיר,
        # בונים פעם אחת טבלה של קטעים שלא חופפים: בכל קטע נבחר הבלוק עם הציון הגבוה ביותר
        # (ובשוויון - הבלוק שמתחיל מאוחר יותר, בדיוק כמו בגרסה הקודמת והאיטית של הפונקצייה)
        bounds = sorted({b[0] for b in blocks} | {b[1] for b in blocks})
        segments = []  # (start, end, index of block)
        for left, right in zip(bounds, bounds[1:]):
            best = None
            for i, b in enumerate(blocks):
                if b[0] <= left and right <= b[1] and (best is None or (b[5], i) > (blocks[best][5], best)):
                    best = i
            if best is None:
                continue
            if segments and segments[-1][1] == left and segments[-1][2] == best:
                segments[-1] = (segments[-1][0], right, best)  # איחוד עם הקטע הקודם אם זה אותו בלוק
            else:
                segments.append((left, right, best))
        self.blocks = blocks
        self.segments = segments
        self.seg_starts = [seg[0] for seg in segments]

    def convert(self, pos_1based):
        """ממיר מיקום (1-based). מחזיר (מיקום חדש, האם הגדיל הפוך) או None אם אין מקבילה"""
        p = pos_1based - 1
        i = bisect.bisect_right(self.seg_starts, p) - 1
        if i < 0:
            return None
        seg_start, seg_end, block_index = self.segments[i]
        if p >= seg_end:
            return None
        t_start, t_end, q_start, q_strand, q_size, score = self.blocks[block_index]
        q = q_start + (p - t_start)
        if q_strand == "-":
            return (q_size - 1 - q) + 1, True
        return q + 1, False


_hg38_to_hg19_y = None

def get_hg38_to_hg19_y_liftover():
    global _hg38_to_hg19_y
    if _hg38_to_hg19_y is None:
        chain_text = gzip.decompress(base64.b64decode("".join(HG38_TO_HG19_CHRY_CHAIN_B64))).decode()
        _hg38_to_hg19_y = ChainLiftOver(chain_text)
    return _hg38_to_hg19_y

def process_bam_file(file_path, bam_info, ref_type, reference_positions_dict, progress=None):
    """
    קורא קובץ BAM ומחזיר (positive_snps, user_snps_dict) באותו מבנה שמשמש לשאר סוגי הקבצים.
    בודק את הקריאות רק במיקומים שיש ברפרנס הטעון. progress(n_reads) נקרא כל 50,000 קריאות
    """
    allele_counts = None
    stats = {}
    if SAMTOOLS and bam_find_index(file_path) and bam_info.get("y_name"):
        try:  # מהיר: samtools mpileup. בכל תקלה - חזרה לקריאה הרגילה (בפייתון), עם אותן תוצאות
            allele_counts = bam_count_alleles_samtools(file_path, bam_info["y_name"], reference_positions_dict.keys(),
                                                       SAMTOOLS, progress=progress)
            stats["q30"], stats["msy"] = bam_msy_stats_samtools(file_path, bam_info["y_name"], SAMTOOLS)
        except Exception as e:
            print("samtools mpileup:", e, file=sys.stderr)
            allele_counts = None
    if allele_counts is None:
        stats = {}
        allele_counts = bam_count_alleles(file_path, bam_info["y_index"], reference_positions_dict.keys(), progress=progress,
                                          stats=stats)
    bam_info["msy"] = (stats.get("q30", 0), stats.get("msy", 0))

    positive_snps = []
    negative_snps = []  # ווריאנטים שהנבדק שלילי בהם (משמש רק לבדיקת התוצאה, לא לחישוב הענף)
    bam_user_snps = {}
    for k, (pos, base_counts) in enumerate(allele_counts.items()):
        if progress and k % 100000 == 0 and k:
            try:
                progress(k, "positions", len(allele_counts))  # כדי שהחלון לא ייתקע (בקובץ BAM גדול יש מיליוני מיקומים)
            except TypeError:
                pass
        allele_str = bam_call_allele(base_counts)
        counts_str = " ".join(f"{b}:{n}" for b, n in sorted(base_counts.items()))
        bam_user_snps[pos] = {"chrom": "Y", "pos": pos, "ref_type": ref_type, "snp_name": "?",
                              "allele": allele_str or "?", "is_positive": "?", "reads": counts_str}
        if not allele_str: # אין מספיק קריאות או שאין הסכמה בין הקריאות
            continue
        for ref_info in reference_positions_dict.get(pos, []):
            if allele_str == ref_info["alt"]:
                positive_snps.append(f"{ref_info['name']}+")
                bam_user_snps[pos]["is_positive"] = "Yes"
                bam_user_snps[pos]["snp_name"] = ref_info["name"]
            elif allele_str == ref_info["ref"]:
                negative_snps.append(ref_info["name"])
                if bam_user_snps[pos]["is_positive"] != "Yes":
                    bam_user_snps[pos]["is_positive"] = "No"
                    bam_user_snps[pos]["snp_name"] = ref_info["name"]
    return positive_snps, bam_user_snps, negative_snps


######################################################################################################
                    # איזור קריאת קובץ הדנ"א של המשתמש
######################################################################################################

class BamFileError(Exception):
    """שגיאה בקריאת הכותרת של קובץ BAM (ההודעה מוצגת למשתמש כמו שהיא)"""


def detect_user_dna_file(file_path):
    """
    מזהה את סוג קובץ הדנ"א ומחזיר (is_bam, file_info).
    file_info כולל: ref (hg19/hg38/None), creator, creation_date, ועבור BAM גם y_index ו sample
    """
    # קובץ BAM הוא קובץ בינארי ולכן המידע עליו (רפרנס, שם הדגימה) נלקח מהכותרת הבינארית שלו
    is_bam = file_path.lower().endswith(".bam")
    if is_bam:
        try:
            file_info = bam_detect_info(file_path)
        except Exception as e:
            raise BamFileError(f"Failed reading BAM header:\n{e}")
        if file_info["y_index"] is None:
            raise BamFileError("No Y chromosome (chrY / Y) found in this BAM file.")
    else:
        file_info = detect_headlines(file_path)
    return is_bam, file_info


def choose_reference(ref_auto_detect, is_bam, paths):
    """
    מחזיר (ref_path, lift_hg38_to_hg19) לפי הרפרנס של הקובץ ("hg19" / "hg38" / None).
    עבור BAM שמיושר ל hg19 משתמשים ברפרנס hg38 המלא והעדכני וממירים את המיקומים שלו ל hg19
    (קובץ הרפרנס hg19 קטן בהרבה ולכן נותן ענף פחות מדוייק)
    """
    ref_path = paths["Msnps_hg19_path"] if ref_auto_detect == "hg19" else paths["snps_hg38_path"] if ref_auto_detect == "hg38" else None
    lift_hg38_to_hg19 = is_bam and ref_auto_detect == "hg19"
    if lift_hg38_to_hg19:
        ref_path = paths["snps_hg38_path"]
    return ref_path, lift_hg38_to_hg19


def is_vcf_dna_file(file_path):
    """האם הקובץ הוא VCF (כולל ביג Y של פטדנא שהוא בזיפ רגיל אבל הוא VCF)"""
    is_ftdna_big_y_vcf = file_path.endswith(".zip") and get_first_file_name_in_zip(file_path) and get_first_file_name_in_zip(file_path).endswith(".vcf")
    return bool(file_path.endswith(".vcf") or file_path.endswith(".vcf.gz") or is_ftdna_big_y_vcf)


def vcf_sample_names(file_path):
    """מחזיר (headers, sample_names) של קובץ VCF. אם יש כמה דגימות המשתמש צריך לבחור אחת"""
    with universal_opener(file_path, only_dna_if_zip=True) as f:
        headers = []
        sample_names = []

        for line in f:
            line = line.strip()
            if not line or line.startswith("##"):
                continue

            if line.startswith("#CHROM"):
                headers = line.split("\t")
                sample_names = headers[9:]
                break
    return headers, sample_names


class UserDnaData:
    """התוצאה של קריאת קובץ הדנ"א של המשתמש"""
    def __init__(self, file_path, file_info, is_bam, is_vcf_file, sample_name, ref_type, user_snps_dict, positive_snps, negative_snps=None):
        self.file_path = file_path
        self.file_info = file_info
        self.is_bam = is_bam
        self.is_vcf_file = is_vcf_file
        self.sample_name = sample_name
        self.ref_type = ref_type              # הרפרנס של הקובץ כפי שזוהה או נבחר (hg19 / hg38)
        self.user_snps_dict = user_snps_dict  # כל שורות Y של המשתמש לפי מיקום גנומי
        self.positive_snps = positive_snps    # רשימת הווריאנטים החיוביים כגון "M172+"
        self.negative_snps = negative_snps or []  # שמות הווריאנטים השליליים (רק לבדיקת התוצאה)

    def looks_female(self):
        """BAM / CRAM (hg38) שבו כמעט אין קריאות איכותיות באזורים הייחודיים לזכר: קובץ של אישה (ענף Y מזויף)"""
        q30, msy = (self.file_info or {}).get("msy") or (0, 0)
        ref = self.ref_type or (self.file_info or {}).get("ref")
        return bool(self.is_bam and ref == "hg38" and q30 >= MSY_MIN_READS and msy < MSY_MIN_FRACTION * q30)

    @property
    def positive_snp_string(self):
        return ", ".join(self.positive_snps)

    display_name = None  # שם להצגה, כשהקובץ שנקרא הוא קובץ ביניים (למשל Y ו-MT שחולצו מ-CRAM)

    def quality(self):
        """איכות הנתונים במילים פשוטות: (רמה, טקסט) או None. רמה: low / medium / good / chip. מחושב פעם אחת"""
        if not hasattr(self, "_quality"):
            self._quality = self._compute_quality()
        return self._quality

    def _compute_quality(self):
        if self.is_bam and self.file_info.get("marker_positions"):
            reads = 0
            for snp in self.user_snps_dict.values():
                for item in str(snp.get("reads", "")).split():
                    try:
                        reads += int(item.split(":")[1])
                    except (IndexError, ValueError):
                        pass
            mean = reads / self.file_info["marker_positions"]
            level = "low" if mean < 3 else "medium" if mean < 10 else "good"
            return level, {
                "low": T(f"Data quality: low - about {mean:.1f} reads per position on average. The main branch is reliable; "
                         "younger branches and single-SNP checks are less certain.",
                         f"איכות הנתונים: נמוכה – בממוצע כ־{mean:.1f} קריאות לכל מיקום. הענף הראשי אמין, ענפים צעירים "
                         "ובדיקה של מוטציה בודדת פחות ודאיים."),
                "medium": T(f"Data quality: medium - about {mean:.0f} reads per position on average.",
                            f"איכות הנתונים: בינונית – בממוצע כ־{mean:.0f} קריאות לכל מיקום."),
                "good": T(f"Data quality: good - about {mean:.0f} reads per position on average.",
                          f"איכות הנתונים: טובה – בממוצע כ־{mean:.0f} קריאות לכל מיקום.")}[level]
        if not self.is_vcf_file and not self.is_bam:
            return "chip", T(f"Test type: chip - {len(self.user_snps_dict):,} positions on Y were tested. Good for the main "
                             "branch; younger branches are usually not tested.",
                             f"סוג הבדיקה: שבב – נבדקו {len(self.user_snps_dict):,} מיקומים ב־Y. מתאים לענף הראשי; "
                             "ענפים צעירים לרוב לא נבדקים.")
        return None

    def summary_text(self):
        """הטקסט שמוצג על הקובץ אחרי הטעינה: קצר, כל פרט פעם אחת, תווית לפני המספר"""
        name = self.display_name or os.path.basename(self.file_path)
        sample = self.sample_name if self.is_vcf_file else self.file_info.get("sample") if self.is_bam else None
        lines = [T("File: ", "קובץ: ") + name]
        if sample:
            lines.append(T("Sample: ", "דגימה: ") + str(sample))
        lines.append(T("Reference: ", "רפרנס: ") + str(self.ref_type))
        if self.is_bam and "marker_positions" in self.file_info:
            called = sum(snp["allele"] != "?" for snp in self.user_snps_dict.values())
            lines.append(T(f"Y positions with reads: {len(self.user_snps_dict):,} of {self.file_info['marker_positions']:,}",
                           f"מיקומים עם קריאות: {len(self.user_snps_dict):,} מתוך {self.file_info['marker_positions']:,}"))
            lines.append(T(f"With a clear base: {called:,}", f"עם בסיס ברור: {called:,}"))
        else:
            lines.append(T(f"Y rows in the file: {len(self.user_snps_dict):,}", f"שורות בקובץ (Y): {len(self.user_snps_dict):,}"))
        lines.append(T(f"Positive Y variants: {len(self.positive_snps):,}", f"מספר הווריאנטים החיוביים: {len(self.positive_snps):,}"))
        quality = self.quality()
        if quality:
            lines.append(quality[1].split(" – ")[0].split(" - ")[0])
        return "\n".join(lines)


# מספר מינימלי של ווריאנטים חיוביים כדי לחשב ענף. פחות מזה אומר שזו אישה או שהרפרנס לא נכון
MIN_POSITIVE_SNPS_FOR_CLADE = 100


def read_user_dna_file(file_path, file_info, is_bam, ref_type, reference, choose_sample=None, progress=None):
    """
    קורא את קובץ הדנ"א של המשתמש ומחזיר UserDnaData.
    reference: ReferenceData טעון. ref_type: הרפרנס של הקובץ (hg19/hg38).
    choose_sample(sample_names): נקרא אם ב VCF יש כמה דגימות, ומחזיר את שם הדגימה שנבחרה (או None לראשונה).
    progress(n_reads): עבור BAM, נקרא כל 50,000 קריאות.
    """
    reference_positions_dict = reference.positions
    positive_snps = []
    negative_snps = []  # ווריאנטים שהנבדק שלילי בהם (משמש רק לבדיקת התוצאה, לא לחישוב הענף)
    user_snps_dict = {}
    sample_name = None

    # חייבים לדעת אם זה vcf או לא כי מבנה העמודות ב vcf שונה מהקבצים של החברות הרגילות
    is_vcf_file = is_vcf_dna_file(file_path)

    ###############################################################################
    # בדיקה האם זה vcf הכולל דגימות של נדגמים רבים.
    # אם כן נותנים למשתמש לבחור נדגם אחד מהם שעליו להמשיך להריץ את התוכנה
    if is_vcf_file:
        headers, sample_names = vcf_sample_names(file_path)
        # אם יש כמה דגימות – נותנים לבחור דגימה
        if len(sample_names) >1:
            sample_name = choose_sample(sample_names) if choose_sample else sample_names[0]
            # קובע את הטור של הנדגם בתוך ה vcf ואם לא אז 0 זה הטור הראשון כלומר הנדגם הראשון
            sample_index = headers.index(sample_name) - 9 if sample_name else 0
        else:
            sample_index = 0
            sample_name = sample_names[0]
    ###############################################################################

    if is_bam:
        # קובץ BAM: סופרים את הבסיסים בקריאות בכל מיקום שיש ברפרנס
        positive_snps, user_snps_dict, negative_snps = process_bam_file(file_path, file_info, reference.info["ref"], reference_positions_dict, progress=progress)
        file_info = {**file_info, "marker_positions": len(reference_positions_dict)}
        return UserDnaData(file_path, file_info, is_bam, is_vcf_file, sample_name, ref_type, user_snps_dict, positive_snps, negative_snps)

    # פתיחת הקובץ וקריאת כל השורות לקבוע איזה ווריאנטים יש בכרומוזום Y
    with universal_opener(file_path, only_dna_if_zip=True) as f:
        header_found = False
        for line in f:
            line = line.strip()
            if not line or line.startswith("##") or line.startswith("#"):
                continue

            if is_vcf_file:
                header_found = True

            # השורה הראשונה בלי # היא ה-header
            if not header_found:
                # מזהים אוטומטית פסיקים או טאבים
                delimiter = "\t" if "\t" in line else ","
                header = [h.strip().strip('"') for h in line.split(delimiter)]
                header_found = True
                continue

            # מזהים את הדלימיטר בשורה הנוכחית אם זה טאב או פסיק ולפי זה נדע מה מפריד בין טור לטור בקובץ
            delimiter = "\t" if "\t" in line else ","

            # מפצלים את השורה לפי הדילמיטר. ל פעם שיש דילימטר בשורה זה אומר שמתחיל חלק חדש וכך קובעים את הטורים
            # כאן אסור לעשות סטריפים כי זה מאט מאוד ומטפל בהמון ערכים שאנחנו לא צריכים. לכן עושים את הספליט אחר כך רק על הערכים שמשתמשים בהם
            parts = line.split(delimiter) 

            # דילוג על שורות לא תקינות אם אין בשורה לפחות 4 טורים
            if len(parts) < 4:
                continue  

            if is_vcf_file:
                # לקובץ ויסיאף יש סדר מסויים ומוקפד לעמודות
                # הסטריפים מנקים רווחים ומרכאות
                chrom, pos_str, rsid, ref, alt = (p.strip().strip('"') for p in parts[:5])
                vcf_filter = parts[6].strip() if len(parts) > 6 else ""
                pos = int(pos_str) # המרת המיקום הגנומי למספר
                format_fields = [f.strip().strip('"') for f in parts[8].split(":")]   # לדוגמה ["GT","AD","DP","GQ","PL"]
                #sample_index נקבע כבר למעלה וזה אומר מה הטור שבו עמודת הדגימה של הנבדק שאותו אנו רוצים
                sample_info = [s.strip().strip('"') for s in parts[9 + sample_index].split(":")] # זה מכיל את כל המידע על נתוני הנבדק הנוכחי וכדלהלן
                sample_dict = dict(zip(format_fields, sample_info)) # הופך למילון: {"GT":"0/0", "AD":"13,0", ...}
                # עכשיו אפשר לגשת בצורה בטוחה:
                gt_str = sample_dict.get("GT") # לוקח רק את החלק של ה־GT (למשל "0/1" או "1/1"
                ad_str = sample_dict.get("AD") # לוקח כמה קריאות לכל ווריאנט לדוגמא: 17,0 אומר 17 קריאות כמו הרפרנס ואפס קריאות כמו ה-אלט 
                dp_str = sample_dict.get("DP") # כמה קריאות היו בסך הכל
                pl_str = sample_dict.get("PL") # הסתברויות לכל קריאה

                ####################################################################
                # --- טיפול מיוחד במקרה של ALT="." בקבצי big-y של ftdna---
                if ad_str is not None:
                    # אם יש רק מספר אחד, כלומר רק REF
                    if "," not in ad_str and alt == ".":
                        ad_str = f"{ad_str},0"  # תוסיף ",0" בשביל לשמור פורמט אחיד
                ####################################################################

                '''
                # הכנה לבדיקת איכות הקריאה לפי עומק הקריאה של החיובי לעומת השלילי
                if ad_str:
                    ref_count, alt_count = map(int, ad_str.split(","))
                    # תנאים:
                    # 1. ALT לפחות פי 3 מ-REF
                    # 2. ALT לפחות 10 קריאות
                    if not alt_count >= 3 * ref_count and alt_count >= 5:
                        continue
                '''

                alleles = [int(a) for a in re.split("[/|]", gt_str or "") if a.isdigit()] # gt_str יכול להיות None אם אין שדה GT
                if any(a > 0 for a in alleles): # כלומר אם יש שם משהו שהוא 1 אז יש משהו חיובי וזה אומר שהוא כמו ה alt
                    is_positive = "Yes"
                    # אם יש כמה אללים חלופיים (לדוגמא ALT="A,C") לוקחים את האלל שה GT מצביע עליו ולא תמיד את הראשון
                    alt_list = alt.split(",")
                    alt_number = next(a for a in alleles if a > 0)
                    alleles_str = alt_list[alt_number - 1] if alt_number <= len(alt_list) else alt
                else:
                    is_positive = "No"
                    alleles_str = ref

            else: # זה לא ויסיאף אלא קובץ שרובו אוטוזומלי מהחברות הקטנות כמו מייהירטייג אנססטרי וכו ומכיל מעט מידע על כרומזום Y
                # השדות הראשונים תמיד הם: rsid, chrom, pos, alleles
                # הסטריפים מנקים רווחים ומרכאות
                rsid, chrom, pos_str, alleles_str = (p.strip().strip('"') for p in parts[:4])
                pos = int(pos_str) # המרת המיקום הגנומי למספר
                ad_str = ""
                is_positive = "?"
                ref, vcf_filter = "", ""

            # עושה אלל אחד גדול גם היה קטן וגם אם היו שניים יחד
            allele_str = alleles_str.upper().strip()[0] if alleles_str else ""

            # נרמול שם הכרומוזום כדי שיהיה אפשר לבדוק באופן אחיד שמדובר בשורה של כרומוזום Y
            chrom = chrom.replace("chr", "").upper()
            if chrom not in ("Y", "24"):
                continue

            ###################################################################################################
            # המיקומים הללו בקובץ של מייהירטייג תמיד חיובי לכולם כולל נשים ולכן להוסיף אחריהם סימני שאלה וזה גם גורם שחישוב ענף וויפול לא יבוצע על פיהם
            # צריך להשתמש בשורה הזו מאוד בזהירות כי זה יכול לשבש את כל החישוב.
            # 14515040 גורם לדגימה שאמורה להיות מעל אבותינו 49 להיות במקום אחר
            # 6892233 גורם לדגימה שאמורה להיות מעל אבותינו 67 להיות במקום אחר
            if file_info["creator"] == "myheritage" and pos in [14515040, 6892233]:
                allele_str += "???" # או פשוט לדלג על השורה באמצעות: continue אבל אז מאבדים מידע
            ###################################################################################################

            # הוספת השורה למילון המשתמש לאחר שוודאנו שמובר בשורה של Y
            user_snps_dict[pos] = {"chrom": chrom, "pos": pos, "ref_type": ref_type, "snp_name": "?", "allele": allele_str, "is_positive": is_positive, "ad-R/A": ad_str}
            if is_vcf_file:  # למוטציות הפרטיות: האלל ברפרנס, הסינון של הקובץ, והאם המיקום מוכר (יש לו שם)
                user_snps_dict[pos].update({"ref": ref.upper()[:1], "filter": vcf_filter,
                                            "known": bool(reference_positions_dict.get(pos))})

            # זה בודק האם יש מפתח מיקום גנומי כזה במילון הרפרנס ומחזיר רשימה של מילון אחד או יותר עבור מיקום גנומי זה
            # לפעמים יש למיקום גנומי אחד כמה ווריאנטים ואז מקבלים רשימה עם כמה איברים
            # אם יש רק ווריאנט אחד למיקום גנומי זה מקבלים רשימה עם איבר אחד
            ref_infos = reference_positions_dict.get(pos)

            # אם זה מחזיר none אז אין מידע ברפרנס על המיקום הגנומי הזה ולכן פשוט מדלגים עליו כי אי אפשר לבדוק האם חיובי או שלילי ומה שם הווריאנט
            if not ref_infos:
                continue

            # עוברים על כל הווראינטים שיש ברפרנס למיקום הגנומי הנוכחי
            # רק ווריאנטים שעוברים את הביקורת החיובית כאן יכולים להיות מחושבים לחישוב הענף בווייפול
            # הגדרת Yes או No עבור is_positive חיונית בעיקר עבור קבצי דנ"א שאינם vcf, שאצלם בלי בדיקה זו אי אפשר לדעת האם חיוביים או שליליים
            for ref_info in ref_infos:
                if allele_str == ref_info["alt"]:
                    s = f"{ref_info['name']}+"
                    positive_snps.append(s)
                    user_snps_dict[pos]["is_positive"] = "Yes"   # או "כן" / "+" או כל מה שאתה רוצה
                    user_snps_dict[pos]["snp_name"] = ref_info['name']
                # לא לדרוס "Yes" שנקבע עבור ווריאנט אחר באותו מיקום גנומי
                elif allele_str == ref_info["ref"] or allele_str == ".":
                    negative_snps.append(ref_info['name'])
                    if user_snps_dict[pos]["is_positive"] != "Yes":
                        user_snps_dict[pos]["is_positive"] = "No"
                        user_snps_dict[pos]["snp_name"] = ref_info['name']

    return UserDnaData(file_path, file_info, is_bam, is_vcf_file, sample_name, ref_type, user_snps_dict, positive_snps, negative_snps)


######################################################################################################
                    # איזור חיפוש ווריאנט לפי שם או מיקום גנומי
######################################################################################################

def lookup_snp(search_input, reference_positions_dict, reference_names_dict, user_snps_dict, user_loaded):
    """
    מחפש ווריאנט לפי שם או מיקום גנומי (search_input כבר אחרי strip ו upper).
    מחזיר (fields_reference, fields_user): רשימת הווריאנטים ברפרנס, והשורה של המשתמש (או False)
    """
    # אם הקליד מספר זה מיקום גנומי ובודקים ברפרנס ובנתוני המשתמש מה כתוב בשורה המתאימה למיקום גנומי זה
    if search_input.isdigit():
        pos = int(search_input)
    # אם זה לא מספר אז מניחים שזה שם ווראינט ומחפשים אותו במילון של שמות הווראינטים שברפרנס
    else:
        pos = reference_names_dict.get(search_input)
    fields_reference = reference_positions_dict.get(pos)
    fields_user = user_snps_dict.get(pos) if user_loaded else False
    return fields_reference, fields_user


def reference_rows_text(fields_reference):
    """אם יש כמה ווריאנטים לאותו מיקום גנומי זה יציג כל אחד בשורה נפרדת"""
    out = []
    for item in fields_reference:
        if isinstance(item, dict) and "name" in item:
            out.append(T(f"{item.get('name')}: position {item.get('pos')}, {item.get('ref')} > {item.get('alt')}",
                         f"{item.get('name')}: מיקום {item.get('pos')}, {item.get('ref')} > {item.get('alt')}"))
        else:
            out.append(str(item))
    return "\n".join(out)


def user_snp_text(fields_user):
    """השורה של המשתמש במיקום שחיפשו - בצורה קריאה (חיובי / שלילי, הבסיס בקובץ, מספר הקריאות)"""
    if not isinstance(fields_user, dict):
        return str(fields_user)
    state = {"Yes": T("POSITIVE", "חיובי"), "No": T("negative", "שלילי")}.get(fields_user.get("is_positive"), T("unknown", "לא ידוע"))
    lines = [T(f"In the DNA file: {state}", f"בקובץ הדנ\"א: {state}"),
             T(f"position {fields_user.get('pos')}, base in the file: {fields_user.get('allele', '?')}",
               f"מיקום {fields_user.get('pos')}, הבסיס בקובץ: {fields_user.get('allele', '?')}")]
    if fields_user.get("reads"):
        lines.append(T(f"reads: {fields_user['reads']}", f"קריאות: {fields_user['reads']}"))
    return "\n".join(lines)


def search_positive_snp_string(search_input, fields_reference):
    """
    מחרוזת ווריאנטים חיוביים עבור חישוב ענף של ווריאנט שחיפשו (כשאין קובץ דנ"א).
    במקרה שבחיפוש הוזן מספר אז מדובר במיקום גנומי וייתכן שיש כמה ווריאנטים במיקום גנומי זה
    אבל אם הוזן משהו שאינו מספר אז מדובר בשם של ווריאנט וצריך לוודא שלוקחים רק את הווריאנט המבוקש
    """
    positive_snps = fields_reference if search_input.isdigit() else [item for item in fields_reference if search_input in item['name']]
    # שם שנמצא רק בחיפוש בלי הבדל בין אותיות גדולות לקטנות (לדוגמא PAGE63 עבור Page63)
    if not positive_snps and not search_input.isdigit():
        positive_snps = [item for item in fields_reference if search_input.upper() in item['name'].upper()]
    return ", ".join(f"{item['name']}+" for item in positive_snps)


######################################################################################################
                    # הרצה משורת הפקודה (בלי ממשק גרפי)
######################################################################################################
# python yda_core.py file.bam [--out report.txt]
# python yda_core.py --snps "M172+, L24+"

def run_cli(argv):
    import argparse
    ap = argparse.ArgumentParser(description="y-dna-analyzer: find the Y-DNA branch on the YFull tree (and the Avotaynu group)")
    ap.add_argument("file", nargs="?", help="DNA file: BAM / VCF / raw DNA file from a testing company (txt/csv/gz/zip)")
    ap.add_argument("--snps", help='list of positive SNPs, e.g. "M172+, L24+" (instead of a file)')
    ap.add_argument("--ref", choices=["hg19", "hg38"], help="reference of the file, if it is not detected automatically")
    ap.add_argument("--sample", help="sample name, for a VCF with several samples (default: the first)")
    ap.add_argument("--out", help="save the full clade results to this file")
    args = ap.parse_args(argv)

    if not args.file and not args.snps:
        ap.print_help()
        return 1

    paths = find_required_files()
    if not paths:
        print("Required files are missing - downloading ...", file=sys.stderr)
        failed = download_required_files()
        if failed:
            print("Download failed:\n" + "\n".join(failed), file=sys.stderr)
            return 1
        paths = find_required_files()
    yfull_tree_data = load_yfull_tree(paths)
    ab_data = load_ab_data(paths["ab_groups_snp_path"], yfull_tree_data)

    if args.snps:
        positive_snp_string = args.snps
        ref_type, run_for_user, dna_file, ref_file = "-", False, "", ""
    else:
        try:
            is_bam, file_info = detect_user_dna_file(args.file)
        except BamFileError as e:
            print(e, file=sys.stderr)
            return 1
        ref_auto_detect = file_info["ref"] or args.ref
        if not ref_auto_detect:
            print("The reference of this file was not detected. Run again with --ref hg19 or --ref hg38", file=sys.stderr)
            return 1
        ref_path, lift = choose_reference(ref_auto_detect, is_bam, paths)
        print(f"Loading reference {os.path.basename(ref_path)} ...", file=sys.stderr)
        reference = load_reference_data(ref_path, lift,
                                        progress=lambda n: print(f"Indexing reference: {n:,} rows (only the first time)", file=sys.stderr))
        def choose_sample(names):
            if args.sample:
                if args.sample not in names:
                    raise ValueError(f"sample {args.sample} not in the file: {', '.join(names)}")
                return args.sample
            print(f"Several samples in the file ({', '.join(names)}) - using {names[0]}. Use --sample to choose.", file=sys.stderr)
            return names[0]
        user = read_user_dna_file(args.file, file_info, is_bam, ref_auto_detect, reference, choose_sample=choose_sample,
                                  progress=lambda n: print(f"Reading BAM: {n:,} Y-reads ...", file=sys.stderr))
        print(user.summary_text())
        print()
        if user.looks_female():
            q30, msy = user.file_info["msy"]
            print(f"No Y in this file - probably a woman's file (only {msy:,} of {q30:,} good Y reads in the male-specific regions)")
            return 0
        if len(user.positive_snps) < MIN_POSITIVE_SNPS_FOR_CLADE:
            print("female / incorrect reference \n(Too little Y positive variants)")
            return 0
        positive_snp_string = user.positive_snp_string
        ref_type, run_for_user, dna_file, ref_file = reference.info["ref"], True, args.file, ref_path

    clades = yda_find_clade(positive_snp_string, yfull_tree_data)
    positives = negatives = None
    if not args.snps:
        positives, negatives = canonical_snps(user.positive_snps, yfull_tree_data), canonical_snps(user.negative_snps, yfull_tree_data)
        clades = order_ties_by_contradictions(clades, negatives, yfull_tree_data)
    if not clades:
        print("All variants entered are not currently on the Yfull tree.\nTherefore, it is not possible to determine a location on the tree.")
        return 0
    result = clade_result(clades, 0, ab_data, yfull_tree_data, ref_type, run_for_user, positives=positives, negatives=negatives)
    print(result["text"])
    if not args.snps and user.is_bam and SAMTOOLS:
        try:
            deeper = likely_deeper(args.file, user.file_info.get("y_name"), result["name"], yfull_tree_data, reference)
            if deeper:
                print(f"LIKELY DEEPER: {deeper[0]} ({deeper[1]:.0%})")
        except Exception as e:
            print("likely deeper:", e, file=sys.stderr)
    if result["has_tie"]:
        print(MORE_RESULT_WARNING)
    print(f"\n{result['yfull_link']}")
    if result["ab_link"]:
        print(result["ab_link"])
    if args.out:
        Path(args.out).write_text(clades_report_text(dna_file, ref_file, positive_snp_string, clades), encoding="utf-8")
        print(f"\nResults saved to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(run_cli(sys.argv[1:]) or 0)


# ---------------------------------------------------------------------------------------------
# ענפי כהנים ולוויים - לפי האתר "לבית אבותם" (https://sgbmzm.github.io/leveitavotam/), סעיפים 11, 11b ו-14.
# הנתונים בקובץ kohanim_leviim.csv. kind: kohen / levi. status: confirmed (מוגדר באתר) / provisional (זמני).
# yfull: הענף בעץ של YFull. כשאין - הענף נמצא לפי ה-SNP שבשם של FTDNA (אם הוא קיים בעץ של YFull).
# below=1: האשכול נמצא איפשהו מתחת לענף הזה (ולכן רק "אולי").
# approx=1: הענף לא קיים בעץ של YFull. yfull הוא הענף הקרוב ביותר מעליו, לפי המסלול שלו ב-FTDNA Discover
# זה מידע גנטי בלבד: התוכנה לא קובעת יחוס
KL_FILE = "kohanim_leviim.csv"
KL_SITE = "https://sgbmzm.github.io/leveitavotam/"


def kl_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (yda_dir_path, resource_path(""), resource_path("required_files"), os.path.join(here, "required_files")):
        if d and os.path.exists(os.path.join(d, KL_FILE)):
            return os.path.join(d, KL_FILE)
    return None


def load_kl(yfull_tree_data):
    """הענפים מהקובץ, עם הענף שלהם בעץ הנוכחי (שורה שלא נמצאה בעץ - מדולגת)"""
    path = kl_path()
    if not path or yfull_tree_data is None:
        return []
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            clade = None
            for name in ((row.get("yfull") or "").strip(), (row.get("ftdna") or "").strip()):
                if clade or not name:
                    continue
                if name in yfull_tree_data.graph:
                    clade = name
                    continue
                snp, letter = name.split("-")[-1], name[:1].upper()
                if f"{letter}-{snp}" in yfull_tree_data.graph:
                    clade = f"{letter}-{snp}"
                    continue
                try:  # שם חלופי של ה-SNP (למשל M12205 -> R-Y2619)
                    found = get_clade_and_descendants_lists(yfull_tree_data, snp, include_descendants=False)
                    if found and found[0][:1].upper() == letter:
                        clade = found[0]
                except Exception:
                    pass
            if clade:
                rows.append(dict(row, clade=clade))
    return rows


def kl_match(clade, kl_rows, yfull_tree_data, user=None):
    """
    הענפים של כהנים / לוויים שקשורים לענף: [(מצב, שורה)].
    in - הענף בתוך ענף מוגדר. maybe - בתוך ענף זמני, או בתוך ענף שהאשכול נמצא איפשהו מתחתיו.
    above - הענף מעל ענף כזה (צעיר מ-3500 שנה): הקובץ לא מגיע מספיק עמוק כדי לדעת
    """
    if not clade or not kl_rows:
        return []
    import networkx as nx
    graph = yfull_tree_data.graph
    clade = clade.replace("*", "")
    if clade not in graph:
        return []
    ancestors = nx.ancestors(graph, clade) | {clade}
    out = []
    pos = {s.rstrip("+") for s in (getattr(user, "positive_snps", None) or [])}
    neg = set(getattr(user, "negative_snps", None) or [])
    for row in kl_rows:
        c = row["clade"]
        snp = (row.get("ftdna") or "").split("-")[-1]
        if row.get("approx") and snp and (snp in pos or snp in neg):
            # ה-SNP שמגדיר את האשכול ב-FTDNA נבדק בקובץ (המיקום שלו ב-Msnps_hg38): חיובי - בתוך; שלילי - לא
            if snp in pos:
                sure = row.get("status") == "confirmed" and not row.get("below")
                out.append(("in" if sure else "maybe", row))
            continue
        if row.get("approx"):
            # האשכול לא קיים בעץ של YFull, ו-c הוא רק הענף הקרוב ביותר מעליו (לפי המסלול ב-FTDNA).
            # מי שנמצא בדיוק ב-c - ייתכן שהוא באשכול, אבל הקובץ לא יכול לדעת. מי שבתת-ענף אחר של c - לא באשכול
            if c == clade:
                age = clade_tmrca(yfull_tree_data, clade)
                if age is not None and age <= AB_MAYBE_MAX_AGE:
                    out.append(("above", row))
                continue
        if c in ancestors:
            sure = row.get("status") == "confirmed" and not row.get("below")
            out.append(("in" if sure else "maybe", row))
        elif c in nx.descendants(graph, clade):
            age = clade_tmrca(yfull_tree_data, clade)
            if age is not None and age <= AB_MAYBE_MAX_AGE:
                out.append(("above", row))
    order = {"in": 0, "maybe": 1, "above": 2}
    out.sort(key=lambda x: order[x[0]])
    return out


def kl_name(row):
    kind = row.get("kind")
    if row.get("status") == "confirmed" and row["id"].startswith("CB"):
        return T(f"Kohen branch {row['id']}", f"ענף כוהנים {row['id']}")
    if kind == "levi":
        return T(f"Levite branch ({row.get('ab') or row['clade']})", f"ענף לוויים ({row.get('ab') or row['clade']})")
    name = row.get("ftdna") if row.get("approx") else row["clade"]
    # סעיף 11b באתר: יש בענף כוהנים, אבל הוא עדיין לא הוגדר שם כענף כוהנים (בעיקר בגלל מיעוט נדגמים)
    return T(f"{name} - a branch with Kohanim, not yet defined as a Kohen branch",
             f"{name} – ענף שיש בו כוהנים, אבל עדיין לא הוגדר כענף כוהנים")


def kl_search_lines(relation, rows):
    """
    שורות על ענפי כוהנים / לוויים בתשובת "חיפוש בעץ". כל המידע הזה הוא מהאתר "לבית אבותם", וכך נאמר בכותרת.
    relation: "defines" (המוטציה שחיפשו מגדירה את הענף), "in", "maybe", "above",
    "is" (חיפשו את הענף עצמו, והוא עדיין לא מוגדר באתר)
    """
    if not rows:
        return []
    if relation == "defines" and all(r.get("status") == "confirmed" for r in rows):
        head = T("✓ According to the Leveitavotam site, this mutation defines a Kohen / Levite branch:",
                 "✓ לפי האתר 'לבית אבותם', המוטציה הזו מגדירה ענף של כוהנים / לוויים:")
    else:
        head = {"defines": T("? According to the Leveitavotam site, this mutation defines this branch:",
                             "? לפי האתר 'לבית אבותם', המוטציה הזו מגדירה את הענף הבא:"),
                "in": T("✓ According to the Leveitavotam site, this branch is inside a Kohen / Levite branch:",
                        "✓ לפי האתר 'לבית אבותם', הענף הזה נמצא בתוך ענף של כוהנים / לוויים:"),
                "maybe": T("? According to the Leveitavotam site, this branch may belong to:",
                           "? לפי האתר 'לבית אבותם', ייתכן שהענף הזה שייך לענף הבא:"),
                "is": T("? According to the Leveitavotam site, this is:", "? לפי האתר 'לבית אבותם', זהו:"),
                "above": T("According to the Leveitavotam site, below this branch there is:",
                           "לפי האתר 'לבית אבותם', מתחת לענף הזה נמצא:")}[relation]
    lines = [head]
    for r in rows:
        lines.append("   " + kl_name(r))
        if len(rows) <= 3:  # הגיל והתפוצה לפי האתר (כשיש הרבה ענפים - רק השמות)
            if r.get("tmrca"):
                lines.append(T(f"   Its common ancestor according to the site: about {r['tmrca']} years ago",
                               f"   האב המשותף שלו לפי האתר: לפני כ־{r['tmrca']} שנה"))
            if r.get("where"):
                lines.append(T("   Where, according to the site: ", "   תפוצה לפי האתר: ") + r["where"])
    return lines


def kl_text(matches):
    """שורה אחת (או ריק): מה הקשר של הענף לענפי הכוהנים / הלוויים. (טקסט, מצב)"""
    if not matches:
        return "", None
    state = matches[0][0]
    rows = [r for s, r in matches if s == state]
    names = ", ".join(kl_name(r) for r in rows[:3]) + (" ..." if len(rows) > 3 else "")
    if state == "in":
        text = T(f"✓ Your branch is inside {names}", f"✓ הענף שלך נמצא בתוך {names}")
    elif state == "maybe":
        text = T(f"? Your branch may belong to {names}", f"? ייתכן שהענף שלך שייך ל{names}")
    else:
        text = T(f"Under your branch there is {names} - your file does not reach deep enough to tell",
                 f"מתחת לענף שלך יש {names} – הקובץ לא מגיע מספיק עמוק כדי לדעת")
    return text + T("  (according to Leveitavotam ›)", "  (לפי 'לבית אבותם' ›)"), state


def kl_details(matches):
    """פירוט למומחים: כל ענף, הגיל והתפוצה"""
    if not matches:
        return ""
    lines = [T("■ Kohen and Levite branches (Leveitavotam)", "■ ענפי כוהנים ולוויים (לבית אבותם)")]
    for state, r in matches:
        st = {"in": T("inside", "בתוך"), "maybe": T("maybe", "אולי"), "above": T("below your branch", "מתחת לענף שלך")}[state]
        age = f"  ·  TMRCA ~{r['tmrca']}" if r.get("tmrca") else ""
        where = r["clade"] if not r.get("approx") else T(f"{r['ftdna']} (FTDNA; on YFull under {r['clade']})",
                                                          f"{r['ftdna']} (FTDNA; ב־YFull מתחת ל־{r['clade']})")
        lines.append(f"{kl_name(r)}  ·  {where}" + (f"  ·  {r['ab']}" if r.get("ab") else "") + f"  ·  {st}{age}")
        if r.get("where"):
            lines.append("   " + r["where"])
    lines.append(T("Genetic information only - it does not determine lineage status. " + KL_SITE,
                   "מידע גנטי בלבד – אינו קובע יחוס. " + KL_SITE))
    return "\n".join(lines)



# ---------------------------------------------------------------------------------------------
# כיסוי נמוך (BAM / CRAM): "כנראה גם ענף צעיר יותר" לפי סבירות, מתחת לענף שנמצא.
# כל קריאה נספרת לפי הסיכוי שלה לטעות (איכות הבסיס ואיכות המיפוי), בלי ספים קשיחים; רצפה אחת: MAPQ/BaseQ >= 10
# (מתחת לזה - בעיקר אזורים חוזרניים). הראיות מצטברות לכל תת-ענף מכל ה-SNP השקולים שלו.
# בכל צעד: p(תת-ענף) = e^S / (1 + Σ e^S) מול "נשארים כאן"; יורדים כל עוד הסבירות המצטברת >= LIKELY_MIN.
# התוצאה הראשית לא משתנה - זו שורה נוספת בלבד. דורש samtools.
import math as _math
LIKELY_MIN = 0.9
LIKELY_FLOOR_Q = 10


def _subtree_positions(clade, tree, reference, max_nodes=4000):
    """לכל תת-ענף מתחת ל-clade: קבוצת המיקומים של ה-SNP שלו (מעבר אחד על הרפרנס, בלי חיפוש שם-שם)"""
    import networkx as nx
    nodes = list(nx.descendants(tree.graph, clade))[:max_nodes]
    node_names = {n: {x for g in tree.clade_snps.get(n, []) for x in str(g).split("/") if x} for n in nodes}
    wanted = set().union(*node_names.values()) if node_names else set()
    name_pos = {}
    data = getattr(reference.positions, "data", None)
    if data is not None:  # מעבר אחד על תוכן קובץ הרפרנס (VCF): chrom, pos, name
        for line in data.split(b"\n"):
            parts = line.split(b"\t", 3)
            if len(parts) > 2:
                try:
                    nm = parts[2].decode("ascii")
                except UnicodeDecodeError:
                    continue
                if nm in wanted:
                    name_pos[nm] = int(parts[1])
    return {n: {name_pos[x] for x in names if x in name_pos} for n, names in node_names.items()}


def likely_deeper(bam_path, y_name, clade, tree, reference, executable=None):
    """מחזיר (ענף, סבירות) כשיש ענף צעיר יותר בסבירות >= LIKELY_MIN, אחרת None"""
    import subprocess
    import tempfile
    executable = executable or SAMTOOLS
    clade = clade.replace("*", "")
    if not executable or getattr(reference, "lifted", False) or clade not in tree.graph:
        return None
    node_pos = _subtree_positions(clade, tree, reference)
    positions = sorted(set().union(*node_pos.values())) if node_pos else []
    if not positions:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        for p in positions:
            f.write(f"{y_name}\t{p}\n")
        pos_file = f.name
    cmd = [str(executable), "mpileup", "-B", "-x", "-A", "-d", "0", "-q", str(LIKELY_FLOOR_Q), "-Q", str(LIKELY_FLOOR_Q),
           "--ff", str(BAM_SKIP_FLAGS), "--output-MAPQ", "--no-output-ins", "--no-output-ins", "--no-output-del",
           "--no-output-del", "--no-output-ends", "-l", pos_file, "-r", y_name, str(bam_path)]
    kwargs = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    llr = {}
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, **kwargs).stdout
    finally:
        try:
            os.remove(pos_file)
        except OSError:
            pass
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 7 or parts[3] == "0":
            continue
        pos = int(parts[1])
        infos = reference.positions.get(pos) or []
        if not infos:
            continue
        ref_a, alt_a = infos[0]["ref"], infos[0]["alt"]
        s = 0.0
        for b, bq, mq in zip(parts[4].upper(), parts[5], parts[6]):
            e = max(10 ** (-(ord(bq) - 33) / 10), 10 ** (-(ord(mq) - 33) / 10), 0.001)
            w = _math.log((1 - e) / e)
            if b == alt_a:
                s += w
            elif b == ref_a:
                s -= w
        llr[pos] = s
    current, prob = clade, 1.0
    children = lambda n: list(tree.graph.successors(n))
    while True:
        scores = {c: sum(llr.get(p, 0.0) for p in node_pos.get(c, ())) for c in children(current)}
        scores = {c: s for c, s in scores.items() if s != 0.0}
        if not scores:
            break
        m = max(max(scores.values()), 0.0)
        z = _math.exp(-m) + sum(_math.exp(s - m) for s in scores.values())
        best = max(scores, key=scores.get)
        p_best = _math.exp(scores[best] - m) / z
        if prob * p_best < LIKELY_MIN:
            break
        current, prob = best, prob * p_best
    return (current, prob) if current != clade else None


######################################################################################################
                    # טבלת הגישור של Open Y (מוטציות שאינן בעץ של YFull)
######################################################################################################
# מוטציות רבות קיימות בעץ של FTDNA ולא בעץ של YFull, ולכן חיפוש שלהן לא החזיר שום תוצאה.
# Open Y (https://ysnp.info) ממזג את העצים הציבוריים של FTDNA, YFull ו-TheYTree לעץ אחד.
# מהקבצים שלו נבנית מראש (additions/build_openy_bridge.py, ב-GitHub) טבלה שבה לכל מוטציה כזו:
# הענף שלה בעץ המאוחד, והענף הקרוב מעליה שכן נמצא בעץ של YFull. כך החיפוש נותן מיקום משוער גם למוטציות האלה,
# בלי שום גישה אוטומטית לאתר של FTDNA. הטבלה גם אומרת לכל ענף של YFull אילו תתי-ענפים יש מתחתיו בעץ המאוחד.
#
# הקובץ הוא טקסט דחוס, ובו שתי מחרוזות ממוינות (מוטציות, ואחר כך ענפים) - ולכן החיפוש בו הוא חיפוש בינארי,
# בלי להחזיק מילון של מאות אלפי שמות בזיכרון.

OPENY_SITE = "https://ysnp.info"
_openy_cache = {}


def load_openy_bridge(path):
    """
    טוען את טבלת הגישור. מחזיר מילון (data, snps, clades, meta) או None אם אין קובץ / הוא לא תקין.
    נטען פעם אחת (לפי הנתיב וזמן השינוי של הקובץ)
    """
    if not path or not os.path.exists(path):
        return None
    key = (path, os.path.getmtime(path))
    if key in _openy_cache:
        return _openy_cache[key]
    try:
        with gzip.open(path, "rb") as f:
            data = f.read()
        meta = {}
        start = 0
        while data.startswith(b"#", start) and not data.startswith(b"##", start):
            end = data.index(b"\n", start)
            parts = data[start + 1:end].decode("utf-8", "replace").split(" ", 1)
            meta[parts[0]] = parts[1] if len(parts) > 1 else ""
            start = end + 1
        split = data.index(b"\n##clades\n", start)
        bridge = {"data": data, "snps": (start, split + 1), "clades": (split + len(b"\n##clades\n"), len(data)),
                  "meta": meta}
    except Exception as e:
        print(f"openy bridge: {e}", file=sys.stderr)
        return None
    _openy_cache.clear()
    _openy_cache[key] = bridge
    return bridge


def _openy_find(bridge, region, key):
    """חיפוש בינארי של שורה שמתחילה ב-key ואחריו טאב, בתוך מחרוזת ממוינת של שורות"""
    data = bridge["data"]
    low, high = bridge[region]
    needle = key.encode("utf-8") + b"\t"
    while low < high:
        middle = (low + high) // 2
        line_start = data.rfind(b"\n", low, middle) + 1
        if line_start < low:
            line_start = low
        line_end = data.find(b"\n", line_start, high)
        if line_end == -1:
            line_end = high
        line = data[line_start:line_end]
        if line.startswith(needle):
            return line.decode("utf-8", "replace").split("\t")
        if line < needle:
            low = line_end + 1
        else:
            high = line_start
    return None


def openy_snp(bridge, name):
    """
    מוטציה שאינה בעץ של YFull -> {"clade": הענף הקרוב מעליה בעץ של YFull, "levels": כמה ענפים למעלה,
    "branch": הענף שלה בעץ המאוחד}. None אם היא לא בטבלה (או שהיא כן בעץ של YFull)
    """
    if not bridge or not name:
        return None
    row = _openy_find(bridge, "snps", name.strip().upper())
    if not row or len(row) < 4:
        return None
    try:
        levels = int(row[2])
    except ValueError:
        return None
    return {"clade": row[1], "levels": levels, "branch": row[3]}


def openy_deeper(bridge, clade):
    """תתי-הענפים שבעץ המאוחד נמצאים ישירות מתחת לענף, ואינם בעץ של YFull (רובם מהעץ של FTDNA)"""
    if not bridge or not clade:
        return []
    row = _openy_find(bridge, "clades", clade.replace("*", ""))
    return row[1].split() if row and len(row) > 1 else []


def openy_credit():
    """שורת הקרדיט לטבלה (מוצגת בחיפוש כשמשתמשים בה)"""
    return T(f"Location from the merged tree of Open Y ({OPENY_SITE}) - the public trees of FTDNA, YFull and TheYTree.",
             f"המיקום לפי העץ המאוחד של Open Y ‏({OPENY_SITE}) – העצים הציבוריים של FTDNA, YFull ו-TheYTree.")


# שמות של מוטציות שהתגלו ונקראו ב-FTDNA (FT, FTA...FTZ, BY) - רק לפיהן מציעים לפתוח את הדף של FTDNA
FTDNA_NAME_PATTERN = re.compile(r"^(?:FT[A-Z]?|BY)\d+$")


# ---------------------------------------------------------------------------------------------
# בדיקה ידנית של מיקום (לשונית "חיפוש בעץ"): האות ברפרנס (מהרצף של Y שבתוכנה, cram_assets/ref),
# ומה יש בקובץ הפתוח במיקום הזה - גם במיקום שאין לו שם, וגם במוטציה שאינה בעץ של YFull.
BUNDLED_Y = {"hg38": "ce3e31103314a704255f3cd90369ecce", "hg19": "1fa3474750af0948bdf97d5a0ee52e51"}


def reference_letter(pos, build):
    import gzip
    md5 = BUNDLED_Y.get(build)
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (resource_path(os.path.join("cram_assets", "ref")), os.path.join(here, "cram_assets", "ref")):
        path = os.path.join(d, f"{md5}.gz") if md5 else ""
        if path and os.path.exists(path):
            with gzip.open(path, "rb") as f:
                f.seek(pos - 1)
                b = f.read(1)
            return b.decode("ascii", "replace").upper() if b else None
    return None


def bam_counts_at(file_path, bam_info, pos):
    """ספירת האותיות בקריאות במיקום אחד (אותם ספים כמו בניתוח). מהיר עם samtools ואינדקס"""
    if SAMTOOLS and bam_find_index(file_path) and bam_info.get("y_name"):
        try:
            return bam_count_alleles_samtools(file_path, bam_info["y_name"], [pos], SAMTOOLS).get(pos, {})
        except Exception as e:
            print("samtools:", e, file=sys.stderr)
    return bam_count_alleles(file_path, bam_info["y_index"], [pos]).get(pos, {})


def position_in_file(user, pos, ref_letter, alt=None):
    """
    מה יש בקובץ במיקום (במערכת המיקומים של הקובץ). מחזיר (מצב, פירוט):
    מצב: "derived" (שונה מהרפרנס / יש את המוטציה), "ancestral" (כמו הרפרנס), "unclear", "not tested"
    """
    if user.is_bam:
        counts = bam_counts_at(user.file_path, user.file_info, pos)
        total = sum(counts.values())
        if not total:
            return "not tested", ""
        detail = ", ".join(f"{b}: {n}" for b, n in sorted(counts.items(), key=lambda x: -x[1]))
        top, n = max(counts.items(), key=lambda x: x[1])
        if n < BAM_MIN_ALLELE_FRACTION * total:
            return "unclear", detail
        if alt and top == alt or (not alt and ref_letter and top != ref_letter):
            return "derived", detail
        if top == ref_letter:
            return "ancestral", detail
        return "unclear", detail
    row = user.user_snps_dict.get(pos)
    if not row:
        return "not tested", ""
    allele = (row.get("allele") or "").strip("?")
    detail = allele + (f"  (AD {row['ad-R/A']})" if row.get("ad-R/A") else "")
    if row.get("is_positive") == "Yes" and user.is_vcf_file:
        return "derived", detail
    if alt and allele == alt or (not alt and ref_letter and allele and allele != ref_letter):
        return "derived", detail
    if allele and allele == ref_letter:
        return "ancestral", detail
    return "unclear", detail


# ---------------------------------------------------------------------------------------------
# "חיפוש בעץ" לקו האבהי - קוד משותף לתוכנה במחשב (tab_y) ולאפליקציית האנדרואיד (yda_android).
# כמו mt_search_lookup של mtda_core: לאיזה ענף שייכת מוטציה / מיקום / שם ענף, האם יהודי, ומה בקובץ הפתוח.
# הפונקציות לא שומרות מצב: את העץ, הרפרנס והקובץ מקבלים כפרמטרים.

_snp_to_clades_cache = {}  # id(העץ) -> {שם מוטציה: [ענפים]}


def y_path_of(t, clade):
    """המסלול בעץ מהשורש עד הענף (כולל השורש, שאין לו שם)"""
    path, node = [], clade
    while node is not None:
        path.append(node)
        node = next(iter(t.graph.predecessors(node)), None)
    return path[::-1]


def y_mrca_text(t, query):
    """אב משותף (MRCA) לכמה מוטציות / ענפים, מופרדים בפסיק"""
    items = [x.strip().upper() for x in query.split(",") if x.strip()]
    if len(items) < 2:
        return T("Type at least two SNPs or branches, separated by a comma (for example L243, ZS222).",
                 "הקלד לפחות שתי מוטציות או ענפים, מופרדים בפסיק (למשל L243, ZS222).")
    try:
        node, info = find_mrca(t, items)
    except Exception as e:
        return T(f"Could not find a common ancestor: {e}", f"לא נמצא אב משותף: {e}")
    return T(f"Common branch (MRCA) of {', '.join(items)}: {node}\nFormed about {info.formed:,} years ago; "
             f"common ancestor about {info.most_recent_common_ancestor:,} years ago",
             f"הענף המשותף (MRCA) של {', '.join(items)}: {node}\nנוצר לפני כ־{info.formed:,} שנה; "
             f"אב משותף לפני כ־{info.most_recent_common_ancestor:,} שנה")


def _y_file_lines(user, lift, pos, build, ref_letter, alt, run):
    """שורות "בקובץ שלך" למיקום (בכל מצב: גם מיקום בלי שם, וגם מוטציה שאינה בעץ)"""
    if user is None:
        return []
    file_build = user.ref_type or (user.file_info or {}).get("ref")
    fpos = pos
    if file_build != build:
        hit = lift.convert(pos) if (lift and build == "hg38" and file_build == "hg19") else None
        if not hit:
            return ["", T(f"In your file: cannot be compared (the file is {file_build}, the position is {build})",
                          f"בקובץ שלך: אי אפשר להשוות (הקובץ ב־{file_build}, המיקום ב־{build})")]
        fpos = hit[0]
    try:
        state, detail = run(position_in_file, user, fpos, ref_letter, alt)
    except Exception as e:
        return ["", T(f"In your file: could not be checked ({e})", f"בקובץ שלך: לא ניתן לבדוק ({e})")]
    text = {"derived": T("In your file: ✓ different from the reference (you have a mutation here)",
                         "בקובץ שלך: ✓ שונה מהרפרנס (יש לך מוטציה כאן)") if not alt else
                       T("In your file: ✓ you have it", "בקובץ שלך: ✓ יש לך את המוטציה הזו"),
            "ancestral": T("In your file: ✗ like the reference (no mutation here)", "בקובץ שלך: ✗ כמו ברפרנס (אין כאן מוטציה)"),
            "unclear": T("In your file: not clear (the reads do not agree)", "בקובץ שלך: לא ברור (הקריאות לא מסכימות)"),
            "not tested": T("In your file: this position was not tested", "בקובץ שלך: המיקום הזה לא נבדק")}[state]
    out = ["", text]
    if detail:
        out.append(T("Reads / letter in the file:", "הקריאות / האות בקובץ:"))
        out.append(f"{detail}")
    return out


def y_search_lookup(t, query, build="hg38", ref=None, lift=None, hg19_to_hg38=None, user=None, user_ref=None, mine="",
                    run=None, bridge=None):
    """
    חיפוש בעץ לקו האבהי. לא משנה את התוצאה של המשתמש. מחזיר (טקסט, [(שם קישור, כתובת)], מצב);
    מצב = {"clades": [...], "snp": ...} - בשביל y_search_groups (החלק "שושלות יהודיות" בתשובה).
    t: עץ YFull. build: הרפרנס של מיקום שהוקלד. ref: הרפרנס המלא hg38 (positions / names), lift: hg38 -> hg19.
    hg19_to_hg38(pos): המרה הפוכה (רק כשמקלידים מיקום ב-hg19). user: הקובץ הפתוח (או None), user_ref: הרפרנס שלו.
    mine: הענף של המשתמש (רק כשפתוח קובץ). run(func, *args): להרצת בדיקה בקובץ (במחשב - ברקע, והחלון ממשיך להגיב)
    bridge: טבלת הגישור של Open Y (load_openy_bridge), למוטציות שאינן בעץ של YFull. בלעדיה התשובה כמו קודם
    """
    run = run or (lambda func, *args: func(*args))
    state = {"clades": [], "snp": None}
    q = query.strip().upper()[:40]
    if not q or t is None:
        return T("The Y-DNA tree is not loaded yet.", "העץ של Y-DNA עדיין לא נטען."), [], state
    # שם של ענף כמו שכותבים אותו ב-FTDNA (J-FTF8525, J1-ZS222), שאינו שם של ענף ב-YFull: מחפשים את המוטציה שעל שמה הוא נקרא
    branch_name = re.match(r"^[A-Z][0-9A-Z]{0,14}-([A-Z]+[0-9][0-9A-Z.]*)$", q)
    typed_branch = ""
    if branch_name and q not in t.graph:
        typed_branch, q = q, branch_name.group(1)
    snp_to_clades = _snp_to_clades_cache.get(id(t))
    if snp_to_clades is None:
        snp_to_clades = {}
        for clade, snps in t.clade_snps.items():
            for snp_name in snps:
                snp_to_clades.setdefault(snp_name, []).append(clade)
        _snp_to_clades_cache.clear()
        _snp_to_clades_cache[id(t)] = snp_to_clades
    pos38, rows = None, []
    if ref is not None:
        pos38 = ((int(q) if build == "hg38" else (hg19_to_hg38(int(q)) if hg19_to_hg38 else None)) if q.isdigit()
                 else ref.names.get(q))
        rows = [r for r in (ref.positions.get(pos38) or []) if isinstance(r, dict)] if pos38 else []
        # הוקלד שם: רק שמות של אותו שינוי בדיוק (באותו מיקום ייתכן גם שינוי אחר, והוא מוטציה אחרת)
        typed = next((r for r in rows if q in str(r.get("name") or "").upper().split(",")), None)
        if typed and not q.isdigit():
            rows = [typed] + [r for r in rows if r is not typed and (r.get("ref"), r.get("alt")) == (typed.get("ref"), typed.get("alt"))]
    lines = []
    if pos38:
        hit = lift.convert(pos38) if lift else None
        change = f"{rows[0].get('ref')}→{rows[0].get('alt')}" if rows else ""
        # כותרת בעברית, ומתחתיה שורה טכנית בלי עברית - כך סדר הקריאה לא מתבלבל
        lines.append(T("Position and change:", "מיקום ושינוי:"))
        lines.append(f"hg38: {pos38:,}   ·   hg19: {hit[0]:,}" if hit else f"hg38: {pos38:,}   ·   hg19: -")
        if change:
            lines[-1] += f"   ·   {change}"
    if q.isdigit() and not rows:
        # מיקום בלי שם: האות ברפרנס, ומה יש בקובץ הפתוח (אם יש)
        letter = reference_letter(int(q), build)
        lines = [T(f"No known Y mutation at position {q} ({build}).", f"אין מוטציה ידועה של Y במיקום {q} ({build})."),
                 T("The letter in the reference:", "האות ברפרנס:"), f"{build}: {int(q):,}   ·   {letter or '?'}"]
        lines += _y_file_lines(user, lift, int(q), build, letter, None, run)
        return "\n".join(lines), [], state
    clades, snp = ([q], None) if q in t.graph else ([], None)
    for name in [q] + [r["name"] for r in rows if r.get("name")]:
        if clades:
            break
        canon = t.snp_aliases.get(name, name)
        if canon in snp_to_clades:
            clades, snp = list(snp_to_clades[canon]), canon.split("/")[0]
    # מוטציה שאינה בעץ של YFull: הענף הקרוב מעליה, לפי טבלת הגישור של Open Y (רק כשלא נמצאה בעץ עצמו)
    approx, used_openy = None, False
    if not clades and bridge is not None:
        for name in [q] + [n.strip().upper() for r in rows for n in str(r.get("name") or "").split(",")]:
            approx = openy_snp(bridge, name)
            if approx:
                approx["name"] = name  # השם שנמצא בטבלה (כשהוקלד מיקום, או שם אחר של אותה מוטציה)
                break
    # הוקלד שם ענף עם אות הפלוגרופ שאינה מתאימה למוטציה (R-FTF8525 במקום J-FTF8525): לא מתקנים בשקט, אלא שואלים.
    # הקישור "search:..." הוא כפתור שמחפש את השם המוצע (לא כתובת באינטרנט)
    found_in = [approx["branch"]] if approx else clades
    if typed_branch and found_in and not any(c[:1] == typed_branch[:1] for c in found_in):
        meant = f"{found_in[0][:1]}-{q}"
        return "\n".join([
            T("? The haplogroup letter is probably a typing mistake.", "? כנראה נפלה טעות באות של ההפלוגרופ."),
            T(f"You typed {typed_branch}, but the mutation {q} is on branch {', '.join(found_in[:3])}.",
              f"הקלדת {typed_branch}, אבל המוטציה {q} נמצאת בענף {', '.join(found_in[:3])}."),
            T(f"Did you mean {meant}? If so, click the button. If not, check the name and type it again.",
              f"האם התכוונת אל {meant}? אם כן, לחץ על הכפתור. אם לא, בדוק את השם והקלד שוב.")]), \
            [(T(f"Yes, search {meant}", f"כן, חפש {meant}"), f"search:{meant}")], state
    if approx:
        clades, snp = [approx["clade"]], None
        state["approx"] = dict(approx, snp=approx["name"])
        shown_name = approx["name"] if approx["name"] != q else q
        if shown_name != q:
            lines.append(T(f"The mutation at this position is {shown_name}.",
                           f"המוטציה במיקום הזה היא {shown_name}."))
        if approx["levels"]:
            up = T("one branch up" if approx["levels"] == 1 else f"{approx['levels']} branches up",
                   "ענף אחד למעלה" if approx["levels"] == 1 else f"{approx['levels']} ענפים למעלה")
            lines.append(T(f"'{shown_name}' is not on the YFull tree. On the merged tree it is branch {approx['branch']},",
                           f"המוטציה {shown_name} אינה בעץ של YFull. בעץ המאוחד היא בענף {approx['branch']},"))
            lines.append(T(f"and the nearest branch above it that is on the YFull tree ({up}) is:",
                           f"והענף הקרוב מעליה שכן נמצא בעץ של YFull ({up}) הוא:"))
        else:
            lines.append(T(f"'{shown_name}' is not a name on the YFull tree, but its branch on the merged tree "
                           f"({approx['branch']}) is on the YFull tree as:",
                           f"'{shown_name}' אינו שם בעץ של YFull, אבל הענף שלו בעץ המאוחד ‏({approx['branch']}) "
                           f"נמצא בעץ של YFull בשם:"))
    if not clades and pos38 and rows:
        # מוטציה עם שם ומיקום, שאינה בעץ של YFull ואינה בטבלת הגישור: המיקום, השינוי, ומה יש בקובץ
        first = [T(f"'{q}' is not on the YFull tree, and not on the merged tree of Open Y either."
                   if bridge is not None else f"'{q}' is not on the YFull tree (it may be on the FTDNA tree).",
                   f"'{q}' לא נמצא בעץ של YFull, וגם לא בעץ המאוחד של Open Y."
                   if bridge is not None else f"'{q}' לא נמצא בעץ של YFull (ייתכן שהוא בעץ של FTDNA).")]
        if FTDNA_NAME_PATTERN.match(q):
            # המוטציה רשומה ב-YBrowse ושמה ניתן לה ב-FTDNA: ייתכן שהיא כבר בעץ שלהם, והמשתמש יראה זאת בדפדפן
            first.append(T("Its name was given by FTDNA, so it may already be on their tree, which is newer than the "
                           "merged tree. You can open their site and search for it there.",
                           "את שמה נתנו ב-FTDNA, ולכן ייתכן שהיא כבר בעץ שלהם, שמעודכן יותר מהעץ המאוחד. "
                           "אפשר לפתוח את האתר שלהם ולחפש אותה שם."))
        lines[:0] = first
        lines += _y_file_lines(user, lift, pos38, "hg38", rows[0].get("ref"), rows[0].get("alt"), run)
        state["snp"] = q  # אשכול כוהנים שמוגדר רק ב-FTDNA לפי ה-SNP הזה
        # כתובת של ענף דורשת את אות ההפלוגרופ, והיא לא ידועה כאן - לכן נפתח דף החיפוש הראשי
        return "\n".join(lines), [(T("Open FTDNA Discover", "פתח את FTDNA Discover"), "https://discover.familytreedna.com/")], state
    if not clades:
        return T(f"'{q}' was not found in the YFull tree. Type a SNP name (for example Y3088), a position, or a branch "
                 "(for example J-FT245638).",
                 f"'{q}' לא נמצא בעץ של YFull. אפשר להקליד שם של מוטציה (למשל Y3088), מיקום, או שם של ענף (למשל J-FT245638)."), \
            [], state
    clades.sort(key=lambda c: (not c.endswith("-" + (snp or q)), c))  # הענף שקרוי על שם המוטציה - ראשון
    state["clades"] = list(clades)
    mine = (mine or "").rstrip("*")
    # לשורש העץ אין שם: בלי ענף של המשתמש אין "הקו שלך" (אחרת כל ענף נראה כאילו הוא בקו של המשתמש)
    mine_path = set(y_path_of(t, mine)) if mine and mine in t.graph else set()
    if len(clades) > 1:
        lines.append(T(f"{snp} appears on {len(clades)} branches: the same change happened independently more than once, "
                       "so by itself it is not enough to decide a branch.",
                       f"{snp} מופיעה ב־{len(clades)} ענפים: אותו שינוי קרה בעץ יותר מפעם אחת, באופן בלתי תלוי, "
                       "ולכן היא לבדה לא מספיקה כדי לקבוע ענף."))
    links = []
    for i, clade in enumerate(clades):
        path = y_path_of(t, clade)
        lines.append("")
        shown = q if (snp and q != snp and q.isalnum() and not q.isdigit()) else snp  # השם שהמשתמש הקליד
        head = (T(f"{shown} defines the branch {clade}", f"{shown} מגדירה את הענף {clade}") if snp
                else T(f"The branch {clade}", f"הענף {clade}"))
        if mine_path and (clade in mine_path or mine in path):
            head += T("  ← this is the one on your line", "  ← זה הענף שבקו שלך")
        lines.append(("■ " if len(clades) > 1 else "") + head)
        if snp and shown != snp:  # השם הראשי ב-YFull, בשורה משלו (כדי שהעברית והאנגלית לא יתערבבו)
            lines.append(T(f"(also called {snp})", f"(נקראת גם: {snp})"))
        age = t.clade_age_infos.get(clade)
        if age and approx and approx["levels"]:
            # הגיל הוא של הענף שמעל, ולא של המוטציה שחיפשו: הענף שלה צעיר יותר, ואין לו גיל ב-YFull
            lines.append(T(f"The age of {clade} (not of {shown_name}): formed about {age.formed:,} years ago; "
                           f"common ancestor about {age.most_recent_common_ancestor:,} years ago",
                           f"הגיל של {clade} (לא של {shown_name}): נוצר לפני כ־{age.formed:,} שנה; "
                           f"אב משותף לפני כ־{age.most_recent_common_ancestor:,} שנה"))
            lines.append(T(f"The branch of {shown_name} is below it, so it is not older, and may be much younger.",
                           f"הענף של {shown_name} נמצא מתחתיו, ולכן אינו עתיק ממנו, וייתכן שהוא צעיר בהרבה."))
        elif age:
            lines.append(T(f"Formed about {age.formed:,} years ago; common ancestor about {age.most_recent_common_ancestor:,} years ago",
                           f"נוצר לפני כ־{age.formed:,} שנה; אב משותף לפני כ־{age.most_recent_common_ancestor:,} שנה"))
        # העץ של FTDNA מפצל ענפים עמוק יותר מהעץ של YFull: מה יש מתחת לענף הזה בעץ המאוחד (שורת מידע בלבד)
        below = openy_deeper(bridge, clade) if bridge is not None else []
        if below:
            used_openy = True
            shown_below = ", ".join(below[:4]) + (" ..." if len(below) > 4 else "")
            lines.append(T(f"Below it, the merged tree has {len(below)} direct sub-branch(es) that the YFull tree does not "
                           f"have (mostly from FTDNA): {shown_below}",
                           f"מתחתיו יש בעץ המאוחד {len(below)} תתי־ענפים ישירים שאינם בעץ של YFull (רובם מהעץ של FTDNA): "
                           f"{shown_below}"))
        lines.append(T(f"▸ Path in the tree ({len(path) - 1} branches, top to bottom)",
                       f"▸ המסלול בעץ ({len(path) - 1} ענפים, מלמעלה למטה)"))
        lines += [f"  › {node}" for node in path[1:]]
        if i == 0:
            links[:0] = [(T("Open in YFull", "פתח ב־YFull"), f"https://www.yfull.com/tree/{clade}/"),
                         (T("Open in FTDNA Discover", "פתח ב־FTDNA Discover"),
                          f"https://discover.familytreedna.com/y-dna/{approx['branch'] if approx else clade}/tree/")]
    if user is not None and user_ref is not None:  # יש קובץ: מה יש בו
        names = [q] + (t.snp_aliases.get(snp, snp).split("/") if snp else [])
        user_row = next((u for u in (lookup_snp(n, user_ref.positions, user_ref.names, user.user_snps_dict, True)[1]
                                     for n in names) if u), None)
        lines.append("")
        if user_row:
            reads = sum(int(x.split(":")[1]) for x in str(user_row.get("reads", "")).split() if ":" in x)
            strength = "" if not user_row.get("reads") else (
                T(" - strong evidence", " – ראיה חזקה") if reads >= 10 else T(" - fair evidence", " – ראיה סבירה") if reads >= 3
                else T(f" - only {reads} read(s), weak evidence", f" – רק {reads} קריאות, ראיה חלשה"))
            lines.append({"Yes": T(f"In your file: ✓ you have it{strength}", f"בקובץ שלך: ✓ יש לך את המוטציה הזו{strength}"),
                          "No": T(f"In your file: ✗ you do not have it (the original letter was found){strength}",
                                  f"בקובץ שלך: ✗ אין לך את המוטציה הזו (נמצאה האות המקורית){strength}")}.get(
                user_row.get("is_positive"), T("In your file: not clear (not enough reads)", "בקובץ שלך: לא ברור (אין מספיק קריאות)")))
        else:
            lines.append(T("In your file: this position was not tested", "בקובץ שלך: המיקום הזה לא נבדק"))
        if mine_path:
            c = clades[0]
            rel = (T(f"{c} is on the path to your branch ({mine}) - you are expected to have it.",
                     f"{c} נמצא במסלול לענף שלך ({mine}) – צפוי שיהיה לך.") if c in mine_path else
                   T(f"{c} is a younger sub-branch under your branch ({mine}).", f"{c} הוא תת־ענף צעיר יותר מתחת לענף שלך ({mine}).")
                   if mine in y_path_of(t, c) else
                   T(f"{c} is on another branch of the tree, not on the line of your branch ({mine}).",
                     f"{c} נמצא בענף אחר של העץ, לא בקו של הענף שלך ({mine})."))
            lines.append(T("Link to your branch: ", "הקשר לענף שלך: ") + rel)
    if approx:
        lines.append("")
        lines.append(T("This location is approximate: the mutation itself is not on the YFull tree, and what is shown "
                       "is the nearest branch above it. A Jewish group is reported only when that branch is already "
                       "inside it.",
                       "המיקום הזה משוער: המוטציה עצמה אינה בעץ של YFull, ומה שמוצג הוא הענף הקרוב מעליה. "
                       "קבוצה יהודית מדווחת רק כאשר הענף הזה כבר נמצא בתוכה."))
    if approx or used_openy:
        lines.append(openy_credit())
    return "\n".join(lines), links, state


def _kl_by_snp(kl_rows, snp):
    """אשכולות כוהנים / לוויים שמוגדרים בעץ של FTDNA לפי המוטציה הזו"""
    snp = (snp or "").strip().upper()
    return [r for r in (kl_rows or []) if snp and (r.get("ftdna") or "").split("-")[-1].upper() == snp]


def y_search_groups(t, state, ab_data, ab_ok, kl_rows):
    """
    החלק "שושלות יהודיות" בתשובת החיפוש: קבוצת אבותינו (רק כשיש את הרשימה) וענפי כוהנים ולוויים.
    state: מה ש-y_search_lookup החזיר. מחזיר (שורות, קישורים)
    """
    clades = (state or {}).get("clades") or []
    lines, links = [], []
    snp = (state or {}).get("snp")
    if snp:  # מוטציה שאינה בעץ של YFull: אשכול כוהנים שמוגדר ב-FTDNA לפיה
        rows = _kl_by_snp(kl_rows, snp)
        if rows:
            lines += kl_search_lines("defines", rows)
            links.append((T("Open Leveitavotam", "פתח את 'לבית אבותם'"), KL_SITE))
        return lines, links
    if t is None or not clades:
        return [], []
    approx, own_ids = (state or {}).get("approx"), set()
    if approx:
        # המוטציה עצמה אינה בעץ של YFull. קודם כל: אולי היא עצמה מגדירה אשכול כוהנים בעץ של FTDNA
        own = _kl_by_snp(kl_rows, approx["snp"])
        own_ids = {r.get("id") for r in own}
        if own:
            lines += kl_search_lines("defines", own)
            links.append((T("Open Leveitavotam", "פתח את 'לבית אבותם'"), KL_SITE))
    start = len(lines)
    for i, clade in enumerate(clades[:3]):
        if len(clades) > 1:
            lines.append(clade + ":")
        if ab_ok:
            try:
                _s, ab_link, category, rows_ab = get_ab_from_clade(clade, ab_data, t)
                groups = ", ".join(r["AB-Group"] for r in rows_ab)
                lines.append({
                    "in": T(f"✓ Jewish group on the direct paternal line: {groups}\n   (a group of Jewish families with a common paternal ancestor)",
                            f"✓ קבוצה יהודית בקו האבהי הישיר:\n   {groups}\n   (קבוצה של משפחות יהודיות עם אב קדמון משותף)"),
                    "maybe": T(f"? Probably the Jewish group: {groups}\n   (not verified yet - not enough tests confirm it)",
                               f"? כנראה בקבוצה היהודית:\n   {groups}\n   (עדיין לא מאומת – אין מספיק בדיקות שמאשרות את זה)"),
                }.get(category, T("Jewish groups: ", "קבוצות יהודיות: ") + ab_verdict(clade, ab_data, t)[0]))
                if ab_link and i == 0:
                    links.append((T("Open the group on JewishDNA", "פתח את הקבוצה באתר JewishDNA"), ab_link))
            except Exception:
                pass
        kl = kl_match(clade, kl_rows or [], t)
        if kl:
            kstate = kl[0][0]
            rows = [r for s, r in kl if s == kstate and r.get("id") not in own_ids]  # בלי אשכול שכבר נאמר למעלה
        if kl and rows:
            if kstate == "maybe" and all(r["clade"] == clade and not r.get("approx") and not r.get("below") for r in rows):
                kstate = "is"
            lines += kl_search_lines(kstate, rows)
            if i == 0:
                links.append((T("Open Leveitavotam", "פתח את 'לבית אבותם'"), KL_SITE))
    if approx and len(lines) > start:
        # ענף שנמצא בתוך קבוצה - גם מה שמתחתיו בתוכה. אבל כשהקבוצה מתחת לענף אי אפשר לדעת, ולכן זה רק "מתחת"
        lines.insert(start, T(f"According to the nearest branch above {approx['snp']} on the YFull tree ({approx['clade']}):",
                              f"לפי הענף הקרוב מעל {approx['snp']} בעץ של YFull ‏({approx['clade']}):"))
    return lines, links
