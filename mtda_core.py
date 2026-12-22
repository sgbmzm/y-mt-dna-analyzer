# mtda_core.py - הלוגיקה של mt-dna-analyzer (בלי ממשק גרפי)
# תוכנה לניתוח דנ"א מיטוכונדריאלי (mtDNA) ומציאת ההפלוגרופ המתאים בעץ MTree של YFull
# הקובץ הזה הוא פייתון טהור בלי ספריות חיצוניות, כדי שאפשר יהיה להשתמש בו מכל ממשק:
# tkinter במחשב (y-mt-dna-analyzer.py), אנדרואיד (Chaquopy), או דפדפן (Pyodide).
# אפשר גם להריץ אותו לבד משורת הפקודה: python mtda_core.py sample.bam
# הפרויקט מאוחסן כאן: https://github.com/sgbmzm/y-mt-dna-analyzer (יחד עם חלק ה-Y)

# יבוא הספריות הדרושות לתוכנה
import os
import re
import io
import sys
import gzip
import json
import math
import base64 # עבור הרפרנס המוטמע
import zlib # עבור קריאת קבצי BAM
import struct # עבור קריאת קבצי BAM
from collections import defaultdict

# שפת הטקסטים למשתמש: "en" או "he". התוכנה הגרפית משנה את זה לפי הבחירה של המשתמש
LANG = "en"


def T(en, he):
    """הטקסט בשפה הנוכחית"""
    return he if LANG == "he" else en
import zipfile
import platform
import traceback # ללכוד את כל השגיאות באופן מפורט
from array import array # עבור ספירת הבסיסים בקבצי BAM
from pathlib import Path
from urllib.request import urlopen

try:
    from platformdirs import user_data_dir
except ImportError:  # אם הספרייה לא מותקנת משתמשים בתיקייה בבית של המשתמש
    def user_data_dir(appname, appauthor=False, roaming=False):
        return os.path.join(os.path.expanduser("~"), "." + appname)

# משתנה ששומר את תאריך הגרסה של התוכנה עבור הדפסה בשורת הכותרת של התוכנה
try:
    from app_version import APP_NAME, APP_VERSION  # גרסת התוכנה (קובץ אחד לכל התוכנה)
except ImportError:
    APP_NAME, APP_VERSION = "y-mt-dna-analyzer", "unknown"

# משתנה מאוד חשוב שקובע האם מערכת ההפעלה הנוכחית היא ווינדוס
is_windows = platform.system() == "Windows"

##########################################################################
# תוכן המידע על התוכנה
INFORMATION = '''
This project is hosted here:
https://github.com/sgbmzm/y-mt-dna-analyzer

This software finds the mitochondrial (mtDNA) haplogroup of a sample on the YFull MTree.

Supported input files:
1. BAM files - whole genome (WGS), or a Y/MT BAM extracted with WGS Extract.
   Aligned to hg38 / GRCh37 / hs37d5 (chrM = rCRS, 16569 bp) or to UCSC hg19 (chrM = Yoruba, 16571 bp).
   A hg19 (Yoruba) BAM is converted to rCRS positions automatically.
   For a large whole-genome BAM, put its .bai index next to it, so only the mitochondrial reads are read.
   The BAM reader is pure Python, so it works on Windows too.
2. VCF / VCF.GZ files that contain chrM / MT (rCRS positions).
3. Raw DNA files from 23andMe, Ancestry, MyHeritage, FTDNA (the MT lines only). Compressed (zip / gz) files are fine.
   These files contain only a small number of mitochondrial positions, so the result is usually a high branch.
4. FASTA file of a full mitochondrial sequence.
5. Manual list of mutations relative to rCRS, for example: 73G 263G 750G 1438G 4769G 8860G 15326G 16519C
   (also accepted: A73G, 315.1C, 523d)
   IMPORTANT: a list does not say what was tested. You choose: only the listed positions (the safe default),
   the full sequence, or tested ranges (for example HVR1 16024-16383). "73G" from a full sequence and "73G"
   from a test of position 73 alone give completely different results. For VCF files the software asks the same.
6. Sanger sequencing: AB1 files (one, or several files of the same test chosen together, e.g. HVR1 + HVR2,
   forward + reverse). The bases and their quality are read from the AB1 file, the low-quality ends are cut,
   the place and direction on rCRS are found automatically (forward / reverse, and circular 16569 -> 1),
   and the read is aligned with gaps, so an insertion or deletion does not spoil the rest of the read.
   Only bases with quality >= 20 are used (insertions / deletions: >= 30). Positions outside the read are unknown.
   A partial sequence (FASTA, text file, or pasted) is handled the same way, but without quality data.
   A zip file with AB1 / FASTA / BAM files inside: all the AB1 files are read together as one Sanger test; if the
   zip has several kinds of files (for example AB1 and FASTA), the program shows a list and you choose what to read.
   Secondary peaks (AB1): for every base the height of the second peak is compared with the main peak.
   - a position where the second peak is >= 40% of the main one and clearly higher than its surroundings:
     reported as a possible heteroplasmy
   - a position where the second peak is >= 60% of the main one: not used (the base is unknown)
   - a stretch of 15+ bases with high secondary peaks: warning (length heteroplasmy after a C stretch,
     a mixed sample, or the end of the read)
   - if one of these positions is a defining mutation of the chosen path, a special warning is shown.
   Read quality: for every AB1 read a summary is shown (GOOD / FAIR / POOR, mean quality, % of good bases),
   and in the details the quality of every checked base is shown next to it, for example +A16524G[q45]
   (q20 = 1% chance of error, q30 = 0.1%, q40 = 0.01%).

How the haplogroup is chosen:
For every branch of the tree, the expected mutations (relative to rCRS) are compared to the mutations of the sample,
only in positions that are covered in the sample. The score is like Haplogrep (Kulczynski):
(found/expected + found/sample) / 2, where mutations that repeat many times in the tree (hotspots) get a lower weight.
Insertions and deletions are shown, but are not used for the score.

Confirmed branch (safe): the common ancestor of the best branch and all the competing branches.
A competing branch is a branch in another line of the tree that is supported by at least one mutation of the
sample, has at most ONE found mutation less than the best branch, and not more missing mutations.
In mtDNA one mutation alone is not enough to decide between branches (the same mutation appears many times
in the tree), so a branch that is supported by only one mutation more than its competitors is not confirmed.
The scores are calculated relative to the root of the tree (about RSRS), so every branch has expected mutations.

Three levels for the deeper branch:
 - confirmed: no other branch fits the data
 - very likely (90% or more): other branches fit only if a mutation arose again in them by chance (a private
   mutation). This happens mainly in partial tests (Sanger / chip), where the positions that would rule them out
   were not tested.
 - possible (under 90%)
The % is a rough estimate: the size of each part of the tree, times the chance that the deciding mutations arose
again (by how many times each of them appears in the tree).
When the file has only a few mitochondrial positions (raw files of 23andMe / Ancestry ...), many branches fit
equally well, and the confirmed branch is higher in the tree than the best branch.

Columns in the details:
 +  the sample has the derived (mutated) allele
 -  the sample has a different allele (usually the ancestral one)
 ?  no coverage in this position
 r  this position mutates again later on the same path (back mutation), so it is not checked here
 ~  insertion / deletion - shown only, not checked

The tree: YFull MTree (https://github.com/YFullTeam/MTree), license CC BY 4.0.
The reference: rCRS (NC_012920) - built into the code.
The sample mutations are shown relative to rCRS and also relative to RSRS (the reconstructed root of the tree, Behar 2012).
'''

INFORMATION_HE = '''
המאגר של התוכנה:
https://github.com/sgbmzm/y-mt-dna-analyzer

התוכנה מוצאת את ההפלוגרופ המיטוכונדרי (mtDNA, הקו האימהי) של דגימה, על העץ MTree של YFull.

קבצים שאפשר לטעון:
1. קובצי BAM - גנום מלא (WGS), או קובץ Y/MT שחולץ עם WGS Extract.
   מיושר ל-hg38 / GRCh37 / hs37d5 (chrM = rCRS, באורך 16569) או ל-hg19 של UCSC (chrM = Yoruba, באורך 16571).
   קובץ hg19 (Yoruba) מומר אוטומטית למיקומים של rCRS.
   בקובץ גנום מלא גדול, כדאי לשים את קובץ האינדקס .bai לידו, ואז נקראות רק הקריאות המיטוכונדריות.
   הקורא של BAM כתוב בפייתון בלבד, ולכן הוא עובד גם בווינדוס.
2. קובצי VCF / VCF.GZ שיש בהם chrM / MT (מיקומים של rCRS).
3. קובצי DNA גולמיים של 23andMe, Ancestry, MyHeritage, FTDNA (רק שורות ה-MT). קבצים דחוסים (zip / gz) מתקבלים.
   בקבצים האלה יש רק מעט מיקומים מיטוכונדריים, ולכן התוצאה היא בדרך כלל ענף גבוה בעץ.
4. קובץ FASTA של רצף מיטוכונדרי מלא.
5. רשימת מוטציות ביחס ל-rCRS, שמקלידים או מדביקים, למשל: 73G 263G 750G 1438G 4769G 8860G 15326G 16519C
   (מתקבל גם: A73G, 315.1C, 523d)
   חשוב: רשימה לא אומרת מה נבדק. בוחרים: רק המיקומים שברשימה (ברירת המחדל הבטוחה), רצף מלא,
   או טווחים שנבדקו (למשל HVR1 16024-16383). "73G" מרצף מלא ו-"73G" מבדיקה של מיקום 73 בלבד
   נותנים תוצאות שונות לגמרי. גם בקובצי VCF התוכנה שואלת את זה.
6. ריצוף סנגר: קובצי AB1 (אחד, או כמה קבצים של אותה בדיקה שנבחרים יחד, למשל HVR1 + HVR2,
   קריאה ישרה + הפוכה). הבסיסים והאיכות שלהם נקראים מקובץ ה-AB1, הקצוות באיכות נמוכה נחתכים,
   המקום והכיוון על rCRS נמצאים אוטומטית (ישר / הפוך, וגם מעבר מעגלי 16569 אל 1),
   והקריאה מיושרת עם רווחים, כך שהכנסה או השמטה לא מקלקלות את המשך הקריאה.
   משתמשים רק בבסיסים באיכות 20 ומעלה (הכנסות / השמטות: 30 ומעלה). מיקומים מחוץ לקריאה לא ידועים.
   רצף חלקי (FASTA, קובץ טקסט, או רצף מודבק) מטופל באותה דרך, אבל בלי נתוני איכות.
   קובץ zip שיש בו קובצי AB1 / FASTA / BAM: כל קובצי ה-AB1 נקראים יחד כבדיקת סנגר אחת. אם יש ב-zip כמה סוגים
   של קבצים (למשל AB1 ו-FASTA), התוכנה מציגה רשימה ובוחרים מה לקרוא.
   פסגות משניות (AB1): בכל בסיס גובה הפסגה השנייה מושווה לפסגה הראשית.
   - מיקום שבו הפסגה השנייה היא 40% ומעלה מהראשית, וגבוהה בבירור מהסביבה:
     מדווח כהטרופלסמיה אפשרית
   - מיקום שבו הפסגה השנייה היא 60% ומעלה מהראשית: לא בשימוש (הבסיס לא ידוע)
   - קטע של 15 בסיסים ומעלה עם פסגות משניות גבוהות: אזהרה (הטרופלסמיית אורך אחרי רצף של C,
     דגימה מעורבת, או סוף הקריאה)
   - אם אחד המיקומים האלה הוא מוטציה מגדירה של המסלול שנבחר, מוצגת אזהרה מיוחדת.
   איכות הקריאה: לכל קריאת AB1 מוצג סיכום (טובה / בינונית / חלשה, איכות ממוצעת, אחוז הבסיסים הטובים),
   ובפירוט מוצגת האיכות של כל בסיס שנבדק לידו, למשל +A16524G[q45]
   (q20 = סיכוי של 1% לטעות, q30 = 0.1%, q40 = 0.01%).

מה נבדק בפועל:
מתחת לשורת הקובץ מופיע בבירור אילו מיקומים ברצף המיטוכונדרי נבדקו: טווח (למשל 16024-16383 בבדיקת סנגר),
כמה טווחים, כל הרצף (1-16569), או "מיקומים מפוזרים" (שבב / קובץ גולמי).

איך נבחר ההפלוגרופ:
לכל ענף בעץ, המוטציות הצפויות (ביחס ל-rCRS) מושוות למוטציות של הדגימה,
רק במיקומים שנבדקו בדגימה. הציון דומה ל-Haplogrep (Kulczynski):
(נמצאו/צפויות + נמצאו/בדגימה) / 2, כאשר מוטציות שחוזרות פעמים רבות בעץ (hotspots) מקבלות משקל נמוך יותר.
הכנסות והשמטות מוצגות, אבל לא נספרות בציון.

ענף ודאי: האב המשותף של הענף הטוב ביותר ושל כל הענפים המתחרים.
ענף מתחרה הוא ענף בקו אחר של העץ שנתמך לפחות במוטציה אחת של הדגימה,
שיש לו לכל היותר מוטציה אחת שנמצאה פחות מהענף הטוב ביותר, ולא יותר מוטציות חסרות.
ב-mtDNA מוטציה אחת לבדה לא מספיקה כדי להכריע בין ענפים (אותה מוטציה מופיעה פעמים רבות בעץ),
ולכן ענף שנתמך רק במוטציה אחת יותר מהמתחרים שלו אינו ודאי.
הציונים מחושבים ביחס לשורש העץ (בערך RSRS), כך שלכל ענף יש מוטציות צפויות.

שלוש רמות לענף העמוק יותר:
 - ודאי: אין ענף אחר שמתאים לנתונים
 - סביר מאוד (90% ומעלה): ענפים אחרים מתאימים רק אם מוטציה הופיעה בהם שוב במקרה (מוטציה פרטית).
   זה קורה בעיקר בבדיקות חלקיות (סנגר / שבב), שבהן לא נבדקו המיקומים שהיו פוסלים אותם.
 - אפשרי (פחות מ-90%)
האחוז הוא הערכה גסה: הגודל של כל חלק בעץ, כפול הסיכוי שהמוטציות המכריעות הופיעו
שוב (לפי כמה פעמים כל אחת מהן מופיעה בעץ).
כשבקובץ יש רק מעט מיקומים מיטוכונדריים (קבצים גולמיים של 23andMe / Ancestry ...), ענפים רבים מתאימים
באותה מידה, והענף הוודאי גבוה בעץ מהענף הטוב ביותר.

הסימנים בפירוט:
 +  בדגימה יש את הבסיס המוטנטי (הנגזר)
 -  בדגימה יש בסיס אחר (בדרך כלל הקדום)
 ?  המיקום לא נבדק
 r  המיקום משתנה שוב בהמשך אותו מסלול (מוטציה חוזרת), ולכן הוא לא נבדק כאן
 ~  הכנסה / השמטה - מוצגת בלבד, לא נבדקת

העץ: YFull MTree (https://github.com/YFullTeam/MTree), ברישיון CC BY 4.0.
הרפרנס: rCRS (NC_012920) - מובנה בקוד.
המוטציות של הדגימה מוצגות ביחס ל-rCRS וגם ביחס ל-RSRS (השורש המשוחזר של העץ, Behar 2012).
'''

#####################################################################################
                    # איזור הטיפול בקבצים הדרושים לתוכנה
#####################################################################################

# נתיב לתיקיית הנתונים של קבצים הדרושים לתוכנה
mtda_dir_path = user_data_dir(appname="y_mt_dna_analyzer", appauthor=False, roaming=False)  # תיקייה אחת לשני החלקים (Y ו-mtDNA)
os.makedirs(mtda_dir_path, exist_ok=True)

# הרפרנס rCRS מוטמע בקוד (דחוס ב zlib ומקודד ב base64), ולכן לא צריך להוריד אותו
RCRS_EMBEDDED = (
    "eNpdm0uaJEcIg8/Gx4KdV9z/LO6UfhFlezw91VVZmfEAIQQxtV1dM9url/39u/X3ovr7fWZq/l7t3xs7f393/y7+/tn+vjT6b/VZ"
    "T09t6arv5XzvrG7Q+snt/7739/r7Un+vv1v+fePvo7/r/p65jGG/v61v7d+d/q6o0gffeP9u//fv3+vv97/x/t3u+/P36v7+Pfvv"
    "nb9rdSH/f/f4e5wGoTF/g/vu8k1Qv35XN5d+//HR91v7v9XP7/bf7No30UhKt/hW65sL39Bdvp9TXoDS7cYvvyeu5qZFLa3Hd9tb"
    "Vb39PcP7oztyF5ZpM6ryTy3Jd8l6Pb+ZN8MfXaAlbY87f7RZHpPv8V2tEdbvXKZuGN+YVhv62cj3jdUO1ndfPbO/tdZq/308MieZ"
    "FbamddbafPtk2/qG9q3Nrs1A1refuWilPO3v/qN5tCzjG8mUbERL8d1Wr+szSW3ByGL8Lf0jI2wZih6ibdI8hjFkpnaD8j6PrPVb"
    "Ds1JE/2+KBvUB99Iv7HXLebnIpqbzWlkHXpAa6P1pNz2G533bMqu0yMLl417IWMK603Rx5q0vba9GPqa39NWaevKqy0T8aC/PbGJ"
    "2SULi5Ava9m98/L28vM9L3kzK6bHe/v1MO+AnyfDak1aN9ej4zl749YmdWP9cjANyTs6ZSj5FqE1txXeFJaqpzW7LqPRrmoztRsa"
    "wOqug0F/e/mt8jdPPV97J+uyg2TpPysr7+A3NM/4++5o/eTctcON1tbrvffsCmz8zEbPNGB8ltHjmwoIbGKFGX0vte92Ae/N9xQN"
    "XUOdPff9fAEH0HKOjfBWts4+vWYrH5ALV9a3bH5jexgtyDdfAbleC5K+2w3wNQcA2JeR3jM0MOrOhjlfJ2Ns+fZgujhdsMZW2wB8"
    "G5n9e7BVQ/cXHAIEI17oAuhjTziULrEtaPG1uQYpgamxbogY9u+Z82Tb0Tp2KMg42DRP1MyWLw0DfU4kQGUunnb7MztC2cvBHcfk"
    "8Rg0evmfF9KAqT1rLYyjZOMhAqlS9P1gQHPyqgCm7MQ67AxoXr/oKVMdrpAP65sEgcmgNeGxV88AOIRe/9kLpA597T0YR0Ct9hBi"
    "16vxGfYapo0hgA1f8OgKxCpHGYwe0/OYWvN9xEaIag9gNrV2+sYIPpvyndo7rOWUXxmfK1GtBadFbAaG1ziyxEygfE1bPL4df+p5"
    "fatQBqp1jFIg9CxZuvHsBDPePwK5w+oxjAX3iHFtjoWRFN9oYqXDqPfk2wkTDviJIpSHEl+w14umLfHaWG00UxBxuFWwk2nMOnaH"
    "wvjJdkzGojdsxTPQLsOzXQTH+R4ihzG72zA8B2UM44CjoBEFchgEmv1zCFZAtvNobWWF2RdtP0js7dE4Nqtqr7YlEekhlks4BuC0"
    "uNgBq6sYapsRKJntOr6JZSdsrldSkUNj1H6NAp3R3GFPoVJEAe4uC2rRKfs5lutF0ZJvhy4Jhu2kYgnjtbHb/F39T7ipyYZCwSSe"
    "yL/Llqt7a4W8OIJJ8zOFRk9sOzHAtkmU9U/DVMGXTOc1wTaWykSdE8AZ8s/Cj8dzz3h3iUoFoS0TdphqMENgpU+38wA/dm1HC70d"
    "iF6xYxNqQYS3z0DRh/QjkdbcIEz82yFByPTNJgZWTPcitamSKUU9jsvrcWAhNC4UaB1dFxOdpC/76D1vwUzhbg0y2y5jm/2wxT9s"
    "mYsFi0h53yYUG0rnhTHVakfidnoo95ogOcmK+VgQ24ytbhbeSZKbcNeGvpKmQrG6QFg4J4Nk03Njo4utwiGf8NokhCZkhTN3lvHb"
    "Poe5Nn0bu68xQcAn82DE3/teh+mYxHpZNDnN3LdaSFTCxpJgJH50JcbYOMEXls7L600mKnJDXSCvso2Bq7aQOu/e8FPN0Fi84S67"
    "RplmOTTsjjdtov+SX5KMEJGcrC9QMGgK+F0MwM9bLBVaA8g4Z6/QJAKLeY1BxqCZnIKNqsVZ8YNx4lAkwp23On7dJGgNdSBTbXSG"
    "ch5gvpZcr03KX9pcoHUwTnMaLHfDr/wl2J4d/LzcRHJMB53HO2j4mTiS9tS59zxWBSoneI0jMIkyGw7HYKWWPLqddcZBDNNQK7Ju"
    "s+fFYxoLWhYCGHMEW4zR0cIgFJIdXh+BYnH1gm+8e16WHY5JoiCRwBZs70sAIJQ4D7Hja8BjCmSPsw4x6DxJPhKijEVepsWj9DAl"
    "+xDDDen0FbCzBVuK7VPelgSvnpriBAB2b/Cui0kwRrntOEVhQdhBW9OTlJaMqEORKgBeHtOGrnj7CIB1ATk6QWSTvgu0AIOugIoS"
    "zhw9i8faUS4HXShPTcinAUSkQ0a5BADlzsa8NksPl6iwoY6JWHu4Re7fqNgXCoA20lzksMsqvcXNCjTEC7JAyrJ2Y3SuKI4Vmglj"
    "4OtxUlJ8rWEoBlBCTrXRhjYGQ7q64f5rIbIhAmTwtkBn5IvCxmZbDwGUhHSTcdo6icmOCSQSJ32SdxlYknGTPonmB04JTKSQ74Gg"
    "fB5B3Ls9MIORlEWIMN9H4JItoP+BPfbQITm1LVQiDHmOgX7Yq0k+aVzdRigLNWxYnLfJpoZkGZFvzbA1ULmXzVszWLKLigQqJm77"
    "YXt1pQnOMjQo9yA0Lyu8hCVn61wbSXAGmaOd4hNsO7mllKi10hMVyrr8s6gQCr3T8ZTymo0zdqyhrQawf74mjqoVVypuofXkWjJj"
    "Ay85Hgi5P8yaKLXWlS1gaJtIt+D6kbWQzLZhstZn4qCW64b1GxsooBckhoz4u1AMMhllUwlqihthiMYcR6tjDZM4ZTdra8NNdIOI"
    "KGpj92jD/Wx+L27EDLQOQ3a+T6YnC3scHAlzQzNxnppodJesLDpDiCR8AFEZlTBRoBMIOuR0JjYDAhpHNpGh47A1EdyUvjb6k1IH"
    "FLykeHKNI6dDGWfJDAzW5qLO3QnoxZ5aCh/oKuRyIEWOyw3TsIBudSZMpQabnGByOwefhyAkwEJFaaueAqHKtiFQZQAa5DqEFTu4"
    "aCtJdLyl5hlDnidlLr+RDhppNuI5dvKIq2cxF90maYShyyrq5Q0d6dqDP7HDaaWFMpZxoTReQGoKjnieK/hONWxNlgob2CSZpt1t"
    "Ng1KTNKAyGgp4tn3nSh7Bguaxl8o6ZXDmDMyxYEJwxoiwZhVx+OsjJ9kCTQBusZtaUZgGStEkW/DMczJbc8sRwih7HJ+koWOmGt9"
    "pGqSQVtVcInUYperSXYRR/e4T59IjNFulOeZCK8WFWByDh6WeChMuFyLRgbgdBbcqzLJgftWtcnDz40WNW+JuE5ckfRgKqlXHlhS"
    "e9xKfct82SMxpsNnGpgs0oLpVGDqPesY02VjRXJhfAg6DsUX1XkuRgDnD3U6pGWhOpSabJ4UvQbrrWQqxsS6hST1JpFq6s0Wgn31"
    "2hOc1fgBQ5yagsYEpCc5/EaxoaAk9cDggetDJNfGsHBfe5iz4uGbL42oDkod5nSK8sx3IT+m73JJR2AYzWAj3oPJxMPoo7pTqkeZ"
    "xHUiay4sEOrdr2gHt7oaZTKd1FA3XjDI/yk6U8VzmDBuv+p30kcHoSQESZv6MqmFo8XY6t0h2BPBZQm7x2XQ4lKnJiG4QtGVECfp"
    "9J5AuA2V3AO+SdG89kS2CjUuLDZi154GstGVyVtc7brKPqpUWEjmV8nNosFBLai2T9LFOsxH07XTTCHdOxWwAz/YWE+n+t06MeHa"
    "OIz4xIU3MGdZP/U+JNntK41SC7hSO96AoFlXiAGlXkwl7aqIJomM8J50RgzCWopxKRInRqFOTASauQQyyavFLKS8uu/Sq0JuMKYg"
    "8NHo+s/wT8QFqjfqOXqK06cJfDpHbOPEZDschkwvloR2m3aJ+KKbc6KHumzZwUqiy/EDik7WJzoSKSGb0jMpVEcdh6TN21KIylEd"
    "6PREca/nAXvuntehtWvxf1z6KJghBWauCej3sWZKlNQk3CPQVF1+VG07BPR4oUDOSviV3HsjZfaJ3x2Ic/YgkmY5btKgU+H5UTyw"
    "cD8x9e3XMmQwrWRM5ZpMZAo4NiA3Edzw5ysrE2bob3HVAm3Vcr3aDcCXJFtmEqzGOAiOJexORUJwpP4d8tBJZdZrN+mXgfmXwUCc"
    "IwXQfOXkxMc8NP/g8p7lOF72FTc3mQWNMZQ0a4+UU3ZWgNvL3xdOg+QcSHWp0smO99mh+loE6FRIYdrQQdQHKqJFo6Puc819Smad"
    "NmWLuvasSmm4NqMNqrp0CC+ZFL2DZu2mkKwGEXivw0s5EU1UiV6betggq6aVId12A/8tgtWe9UOdL0uiYgP2W0bysnmZ07MDt//h"
    "fEaSoXPOcM/EQ7rdKWb2NgZTGlR20y6mOAXGDMBNYJ6Tj684vmTudZyyUnyEikRyP/iceqGPUhqEpBC5O4W1OHUU2t7ANJZf6IAb"
    "SeG3pyELNTQQ7ADGSBBUk1xogoK6Y0Ip6bxVvboThRTAflMRcJSIUpwI3CeNhdubAT5ppK4DBx190i8JP4V3SaJOzY14nzbHTbL8"
    "bAPXTGfAdYtRg0wqv7S4XTrSKCLRalPUfBkJxZAor7SFuNw3l7chflaaB6msCbLq+uaWsuJJttl5ygL4em0QoQOEWUzKbiR0oBcR"
    "a5+MYWir46jgk5cynXPTJ+BOYuC+DoKwDRLuvrwweRbVp/3N6JA9XnHjqq1X2Sj6RirJHLWCpcMpBYSFdA60mwIO7UpQ/Mfq4YsF"
    "7WNlQ7gnMN8pZs+kL1LT/uHN1whgYdntIqRdPekLglu/sjdQUpQRMJalewmNabMRPxtdk0gC+QIRJx1KIMZuSjoI4hgHLttOGyt6"
    "NN3PT4REZEXlapqJLoWf9KZ2QuWmOr4Z2/yvEl8pEVtxnacNXxEroTsOAFt5u+ngCVKGPEwyAUJcX4foBmmQ/P2gcWWSXvNBM6Vb"
    "1354WrJ7viuUA6hD/6bKeC0RgfNAkft89qrRlRz7lOyA8qYRF2LFuwbyiKyX12/K3kF0C2QUMZWEB7LSR3dBrPtatsaY75TRQ0Lz"
    "owhHCdvNfUVPXJyRjLqjc5nlZGrkTaFd5HhXuLE4CAdK3wqN6O4qqks4KX1D0OdKZ7yTxrHGMED97qudby6DV13LVqC2LnN32+Op"
    "lzFT1Cz0eprL+mTLiJuTkAxiXbpnIc+9b5v+47r+EyqygaE5HyB2Pi4VFdVaGWqw5+We2VNvaSiQ/uHmU+qsr6k6FGko21wbYVLC"
    "jqrxQtDSTjYXBCnuV2iHUFDdl5Z6ZxLM4XyDgDB4M1069MHtXH/igRMSOg5XaC9Nw23axgwkkxLOtdOQ6V7bCGWMqIppjaa+3r/J"
    "bV+z+U9vUso8nSp74DUp2TUDhQv0Ff5M1/qKuPMS2kSkpFD22NnUq8KhO0nL5inpFLrJ1E2iInm/fvmhhlGpz5J8ejBzVeTqq0Hv"
    "dWz07Gs/AKutjm5g8ui4BcqUfzvMI8QXcQCd3vEklSeH4tprJHCtRMB2Ou41ZV+Dh6M8PCeFjblWg+hOfXS7/iO4uTY5r2soK4+W"
    "3TmxtFfOdzMT0Au9musP7tdSNf0qPRwvgZdTYdrjBe5gRNakf6te48gJIhn+HBYlw0uQwSTqpwqR7iTkR7dsN+ekOLHwI0a8sJ7M"
    "M5ke4Wj3QKxqf1TYdyQkjMP9x6xkQv31MFNV7bpua/hdei0Dy3f4g9y1kmoSn9uFtH3tX++U0Q3SmzAxuBwKSb9uvxbN/in3wjEL"
    "PXnfPCnspocliRClmWuQDubXD61LF+mGByVbJktLA80NKcrZA9+gZxqINi1Qp4EyxonIOK8lJ0JBxOZNq0l6ZiJKTrLPZFteEFQ5"
    "Cv8kXD5dE+hNE/BjR9GLiVZM+xI39ME4Rh3HA9uuMEQ3YUgQ40FWtBG/tiZ6Ol3qJL1OU0Vdu2eqDswlJKGuEwXisanLebrvmB9J"
    "VN/RtqqfVrNQ7Mg9Q0jYFBUzzR9H7dcEk1NOOdjnzYrQRbPUzHX7pmGS1scrB1IUzsGYn2bVaLRNCnOFt9ep8Y469iU3RVvqi23x"
    "yZxomDt81MeKnXzSobWxsHeELr2T+/TdvgSR2h+7j2JKmwUZCmR+KPKj04ig1MXRQmwcKni5J40Lm2zrWTRdl+n8MRQMNZRN7lI5"
    "BAThtlDIHH1IlLqEexvTcJX27om/OQ287ASFeHICNAW+a5/YlDups6x7qQAy2tTD+6nzFx1eQ9PSdf26ib9pWYqyXmZyDNiiUXCc"
    "sk6/9twUHLUSM6Ralw7DbyrF2G2O16WO/BvcoqhQg3b5h7Me2aM0A20IzHGgfZbTKYaZDs6pTtf/nRyoUszpMyofCohfnRIyfSO0"
    "3adV506JpLFitrOCdbuWRPpVblI9SqfB1m/AfcfFNha/qEzRsff0KFSLOyt77ddz/Vn1osMQQU+h5GCT2wBSN+g753cMYO9nvbJb"
    "srLUDdJ2m+7LnWgfk0SlEr3mslh3IuW8FO0OnRMhTmmH40t05nOCeveOBuZQXGpdG3gPGaYkPbTuuCvER5RyRjarmg43khJOzfmg"
    "7avV3SEzt9Ja4uGGqSf7zE4nNKXs2wTCI+G/BykQXyqHRqEAT+hNE3m6I19WPUlQ7oCbQ2W4Aoe0O/yaId3I5o5A5hOUjZxRQgNE"
    "0W0aYk4z9ZlA0/k3ecyckjuVy/A2DqNGm+kkBMRSzobOUGMopNV1CXnINGavUc41mExnf7Ini0J9B85yNF/S6L+Edfsw"
)

# קבצי העץ. מנסים להוריד מהמאגר של התוכנה, ואם לא מצליחים (למשל אם המאגר פרטי) - ישירות מהמאגר של YFull
REQUIRED_FILES = ["mtda_mtree.json", "mtda_mtree_version.txt"]
REQUIRED_FILES_SOURCES = [
    {"mtda_mtree.json": "https://github.com/sgbmzm/y-mt-dna-analyzer/releases/download/required_large_files/mtda_mtree.json",
     "mtda_mtree_version.txt": "https://github.com/sgbmzm/y-mt-dna-analyzer/releases/download/required_large_files/mtda_mtree_version.txt"},
    {"mtda_mtree.json": "https://raw.githubusercontent.com/YFullTeam/MTree/master/mtree/current_mtree.json",
     "mtda_mtree_version.txt": "https://raw.githubusercontent.com/YFullTeam/MTree/master/current_version.txt"},
]
YFULL_MTREE_VERSION_URL = "https://raw.githubusercontent.com/YFullTeam/MTree/master/current_version.txt"


# פונקצייה לקבל מיקום מוחלט של קובץ שאמור להיות כלול בתוכנה (עובד גם בתוך pyinstaller)
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


# מחזיר את התיקייה שבה נמצאים כל הקבצים הדרושים, או None אם הם לא נמצאים
def find_required_files_dir():
    candidates = [mtda_dir_path, resource_path(""), resource_path("required_files"),
                  os.path.join(os.path.abspath("."), "required_files"), os.path.abspath(".")]
    for d in candidates:
        if all(os.path.exists(os.path.join(d, f)) for f in REQUIRED_FILES):
            return d
    return None


# הורדת הקבצים הדרושים לתיקיית הנתונים של התוכנה. מחזיר רשימה של שגיאות (ריקה אם הצליח)
# מנסים כל מקור לפי הסדר. הקבצים נשמרים רק אם כל הקבצים מאותו מקור הורדו בהצלחה
def download_required_files(progress=None):
    errors = []
    for n_source, source in enumerate(REQUIRED_FILES_SOURCES, start=1):
        downloaded = {}
        try:
            for i, name in enumerate(REQUIRED_FILES, start=1):
                with urlopen(source[name], timeout=60) as resp:
                    data = resp.read()
                if not data:
                    raise ValueError("Downloaded file is empty")
                downloaded[name] = data
                if progress:
                    progress(i, len(REQUIRED_FILES))
            json.loads(downloaded["mtda_mtree.json"].decode("utf-8"))  # בדיקה שקובץ העץ תקין
        except Exception as e:
            errors.append(f"source {n_source}: {name}: {e}")
            continue
        for name, data in downloaded.items():
            if name == "mtda_mtree_version.txt":
                data = data.strip() + b"\n"
            with open(os.path.join(mtda_dir_path, name), "wb") as f:
                f.write(data)
        return []
    return errors


# מחזיר את הגרסה העדכנית ביותר של עץ MTree באתר, או None אם אין חיבור
def get_latest_mtree_version():
    try:
        with urlopen(YFULL_MTREE_VERSION_URL, timeout=10) as resp:
            return resp.read().decode("utf-8").strip()
    except Exception:
        return None


# קריאת הרפרנס rCRS. מחזיר מחרוזת באורך 16569 (מיקום 3107 הוא N)
# הרצף מוטמע בקוד (RCRS_EMBEDDED) - אין צורך בקובץ נפרד
def load_rcrs():
    seq = zlib.decompress(base64.b64decode("".join(RCRS_EMBEDDED))).decode()
    if len(seq) != 16569:
        raise ValueError(f"rCRS file length is {len(seq)}, expected 16569")
    return seq


######################################################################################################
                    # איזור העץ: טעינת עץ MTree של YFull
######################################################################################################
# בעץ של YFull כל מוטציה כתובה כך: A12720G = הבסיס הקדום A במיקום 12720 הפך ל G
# סימן קריאה בסוף (C152T!) = מוטציה חוזרת (חזרה לאחור). סימן קריאה בהתחלה מופיע רק בשורש העץ
# הוספה: A955AC = אחרי מיקום 955 נוסף C. מחיקה: A248d / GGAGCA106d = נמחקו הבסיסים החל ממיקום זה

RE_SUB = re.compile(r"^!*([ACGT])(\d+)([ACGT])(!*)$")
RE_INS = re.compile(r"^([ACGT])(\d+)\1([ACGT]+)(!*)$")
RE_DEL = re.compile(r"^([ACGT]+)(\d+)d(!*)$")


class Mutation:
    __slots__ = ("raw", "kind", "pos", "anc", "der", "back")

    def __init__(self, raw):
        self.raw = raw
        self.kind, self.pos, self.anc, self.der, self.back = "other", None, None, None, False
        m = RE_SUB.match(raw)
        if m:
            self.kind, self.anc, self.pos, self.der, self.back = "sub", m.group(1), int(m.group(2)), m.group(3), bool(m.group(4))
            return
        m = RE_INS.match(raw)
        if m:
            self.kind, self.pos, self.der, self.back = "ins", int(m.group(2)), m.group(3), bool(m.group(4))
            return
        m = RE_DEL.match(raw)
        if m:
            self.kind, self.anc, self.pos, self.back = "del", m.group(1), int(m.group(2)), bool(m.group(3))
            return
        m = re.match(r"^\D*(\d+)", raw)
        if m:
            self.pos = int(m.group(1))


class MTree:
    """העץ שמור כרשימות שטוחות: לכל צומת יש שם, אב, ילדים ורשימת מוטציות"""

    def __init__(self, json_path, version=""):
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.version = version
        self.names, self.parent, self.children, self.muts, self.depth = [], [], [], [], []
        self.extra = []  # מידע נוסף על הצומת (גיל וכו')
        stack = [(data, -1, 0)]
        while stack:
            node, parent, depth = stack.pop()
            idx = len(self.names)
            self.names.append(node.get("id", "?"))
            self.parent.append(parent)
            self.children.append([])
            self.depth.append(depth)
            snps = [s.strip() for s in node.get("snps", "").split(",") if s.strip()]
            self.muts.append([Mutation(s) for s in snps])
            self.extra.append({k: node.get(k) for k in ("formed", "tmrca", "tmrcalowage", "tmrcahighage") if node.get(k) not in (None, "n/a")})
            if parent >= 0:
                self.children[parent].append(idx)
            for child in reversed(node.get("children", [])):
                stack.append((child, idx, depth + 1))
        self.index = {name: i for i, name in enumerate(self.names)}
        self.index_lower = {name.lower(): i for i, name in enumerate(self.names)}

        # כמה פעמים כל מיקום עובר מוטציה בעץ (בלי השורש). מיקומים שחוזרים הרבה מקבלים משקל נמוך
        self.occurrences = {}
        for i in range(1, len(self.names)):
            for m in self.muts[i]:
                if m.kind == "sub":
                    self.occurrences[m.pos] = self.occurrences.get(m.pos, 0) + 1

    def compute_root_state(self, rcrs, rcrs_haplogroup="H2a2a1"):
        """
        מחשב את המצב בשורש העץ (L, בערך RSRS) ביחס ל rCRS.
        rCRS עצמו נמצא בענף H2a2a1, לכן מתחילים מ rCRS והולכים אחורה במסלול עד השורש ומבטלים כל מוטציה.
        מחזיר מילון: מיקום -> בסיס, רק במקומות שבהם השורש שונה מ rCRS
        """
        idx = self.find(rcrs_haplogroup)
        state = {}
        if idx is not None:
            for n in reversed(self.path(idx)[1:]):
                for m in reversed(self.muts[n]):
                    if m.kind == "sub":
                        if m.anc == rcrs[m.pos - 1]:
                            state.pop(m.pos, None)
                        else:
                            state[m.pos] = m.anc
        self.root_state = state
        return state

    def subtree_sizes(self):
        """מספר הענפים בכל תת-עץ (כולל הענף עצמו). מחושב פעם אחת"""
        if getattr(self, "_sizes", None) is None:
            size = [1] * len(self.names)
            for i in sorted(range(len(self.names)), key=lambda x: -self.depth[x]):
                if self.parent[i] >= 0:
                    size[self.parent[i]] += size[i]
            self._sizes = size
        return self._sizes

    def weight(self, pos):
        return 1.0 / (1.0 + math.log(1 + self.occurrences.get(pos, 0)))

    def path(self, idx):
        out = []
        while idx >= 0:
            out.append(idx)
            idx = self.parent[idx]
        return out[::-1]

    def find(self, name):
        name = name.strip()
        if name in self.index:
            return self.index[name]
        return self.index_lower.get(name.lower())

    def expected_state(self, idx, rcrs):
        """מחזיר מילון של ההבדלים הצפויים מ rCRS בצומת מסויים: מיקום -> בסיס"""
        diff = dict(self.root_state)
        for n in self.path(idx)[1:]:  # בלי השורש - המצב שלו כבר נמצא ב root_state
            for m in self.muts[n]:
                if m.kind == "sub":
                    if m.der == rcrs[m.pos - 1]:
                        diff.pop(m.pos, None)
                    else:
                        diff[m.pos] = m.der
        return diff

    def nodes_with_position(self, pos):
        return [(self.names[i], m.raw) for i in range(len(self.names)) for m in self.muts[i] if m.pos == pos]


######################################################################################################
                    # הדגימה: מבנה אחיד לכל סוגי הקבצים
######################################################################################################

# מיקומים שלא משתמשים בהם לחישוב (אזורים בעייתיים של רצף C ומיקום 3107 שהוא N ב rCRS)
IGNORED_POSITIONS = {3107, 16182, 16183}

BASES = "ACGT"
IUPAC = {frozenset("AG"): "R", frozenset("CT"): "Y", frozenset("GC"): "S", frozenset("AT"): "W",
         frozenset("GT"): "K", frozenset("AC"): "M"}


class Sample:
    """
    calls: מיקום -> בסיס (רק במיקומים מכוסים שיש בהם קריאה ודאית). '-' = מחיקה
    full: אם True כל מיקום שלא ב calls נחשב שווה ל rCRS (למשל רשימת מוטציות ידנית או VCF)
    insertions: רשימה של (מיקום, רצף) - הוספה אחרי המיקום
    """

    def __init__(self, name, source, rcrs):
        self.name = name
        self.source = source
        self.rcrs = rcrs
        self.calls = {}
        self.full = False
        self.insertions = []
        self.heteroplasmies = []  # (מיקום, ספירות)
        self.depth = None  # מערך עומק לכל מיקום (רק ב BAM)
        self.counts = None  # ספירות לכל מיקום (רק ב BAM): מיקום -> מילון
        self.mixed_positions = {}  # פסגות כפולות בסנגר: מיקום -> (בסיס ראשי, בסיס משני, יחס)
        self.base_quality = {}  # איכות הבסיס בכל מיקום (רק בסנגר)
        self.uncertain = {}  # סנגר: מיקום -> [(בסיס, איכות, סיבה, קריאה)] - לא משמש לחישוב, מוצג בנפרד
        self.uncertain_ins = []  # סנגר: הוספות לא ודאיות (מיקום, רצף, איכות, סיבה, קריאה)
        self.rescued = {}  # סנגר: מיקומים חלשים שהתקבלו כי שתי קריאות הסכימו
        self.notes = []

    def allele(self, pos):
        if pos in self.calls:
            return self.calls[pos]
        if self.full:
            return self.rcrs[pos - 1]
        return None

    def covered(self, pos):
        return self.full or pos in self.calls

    def n_covered(self):
        return 16569 if self.full else len(self.calls)

    def substitutions(self):
        """ההבדלים של הדגימה מ rCRS (רק החלפות בסיסים)"""
        return {p: b for p, b in self.calls.items() if b in BASES and b != self.rcrs[p - 1] and p != 3107}

    def deletions(self):
        """רשימה של מחיקות רצופות: (מיקום התחלה, אורך)"""
        # מיקום 3107 ב rCRS הוא רק מקום שמור (N) ואין בו בסיס אמיתי, ולכן "מחיקה" בו אינה מוטציה
        dels = sorted(p for p, b in self.calls.items() if b == "-" and p != 3107)
        runs = []
        for p in dels:
            if runs and runs[-1][0] + runs[-1][1] == p:
                runs[-1][1] += 1
            else:
                runs.append([p, 1])
        return [tuple(r) for r in runs]

    def mutation_list(self):
        """רשימת המוטציות בכתיב המקובל (כמו Haplogrep): 73G 315.1C 523d"""
        items = [(p, 0, f"{p}{b}") for p, b in self.substitutions().items()]
        for p, length in self.deletions():
            for k in range(length):
                items.append((p + k, 0, f"{p + k}d"))
        for p, seq in self.insertions:
            for k, b in enumerate(seq, start=1):
                items.append((p, k, f"{p}.{k}{b}"))
        return [x[2] for x in sorted(items)]

    def consensus_fasta(self):
        """רצף מלא בקואורדינטות rCRS: מיקום לא מכוסה = N, כולל הוספות ומחיקות"""
        ins = {}
        for p, seq in self.insertions:
            ins[p] = ins.get(p, "") + seq
        out = []
        for p in range(1, 16570):
            a = self.allele(p)
            if a is None:
                a = "N"
            if a != "-":
                out.append(a)
            if p in ins:
                out.append(ins[p])
        seq = "".join(out)
        return f">{self.name}\n" + "\n".join(seq[i:i + 60] for i in range(0, len(seq), 60)) + "\n"


# RSRS (Reconstructed Sapiens Reference Sequence, Behar 2012) - רצף משוחזר של שורש העץ המיטוכונדריאלי.
# שמור כאן כרשימת 52 ההבדלים שלו מ rCRS (באותה מערכת מיקומים). ב 523-524 יש ב RSRS את התו N
RSRS_DIFF_FROM_RCRS = {
    73: "G", 146: "C", 152: "C", 195: "C", 247: "A", 263: "G", 523: "N", 524: "N", 750: "G", 769: "A",
    825: "A", 1018: "A", 1438: "G", 2706: "G", 2758: "A", 2885: "C", 3594: "T", 4104: "G", 4312: "T",
    4769: "G", 7028: "T", 7146: "G", 7256: "T", 7521: "A", 8468: "T", 8655: "T", 8701: "G", 8860: "G",
    9540: "C", 10398: "G", 10664: "T", 10688: "A", 10810: "C", 10873: "C", 10915: "C", 11719: "A",
    11914: "A", 12705: "T", 13105: "G", 13276: "G", 13506: "T", 13650: "T", 14766: "T", 15326: "G",
    16129: "A", 16187: "T", 16189: "C", 16223: "T", 16230: "G", 16278: "T", 16311: "C", 16519: "C",
}


def rsrs_differences(sample):
    """
    ההבדלים של הדגימה מ RSRS, בכתיב: בסיס ב RSRS, מיקום, בסיס בדגימה (למשל C146T).
    רק במיקומים מכוסים. כולל מחיקות (C8281d) והוספות (310.1C)
    """
    rcrs = sample.rcrs
    positions = set(p for p, b in sample.calls.items() if b != "N") | set(RSRS_DIFF_FROM_RCRS)
    items = []
    for p in sorted(positions):
        if p == 3107:
            continue
        a = sample.allele(p)
        if a is None:
            continue
        ref = RSRS_DIFF_FROM_RCRS.get(p, rcrs[p - 1])
        if a == ref or (a == "-" and ref == "N"):
            continue
        items.append((p, 0, f"{ref}{p}d" if a == "-" else f"{ref}{p}{a}"))
    for p, seq in sample.insertions:
        for k, b in enumerate(seq, start=1):
            items.append((p, k, f"{p}.{k}{b}"))
    return [x[2] for x in sorted(items)]


# קריאת רשימת מוטציות בכתיב חופשי: 73G A263G 315.1C 523d 8281-8289d
# מה נבדק ברשימת מוטציות (או בקובץ VCF) - הרשימה עצמה לא אומרת את זה:
# full = כל הרצף ידוע (מה שלא ברשימה זהה ל rCRS). listed = רק המיקומים שברשימה ידועים.
# טווחים (למשל "16024-16569,1-576") = בתוך הטווחים מה שלא ברשימה זהה ל rCRS, ומחוץ להם לא ידוע
COVERAGE_PRESETS = {"HVR1": "16024-16383", "HVR2": "57-372", "HVR1+HVR2": "16024-16383,57-372",
                    "control region": "16024-16569,1-576"}


def parse_ranges(text):
    """'16024-16569, 1-576' -> [(16024, 16569), (1, 576)]"""
    out = []
    for part in re.split(r"[,;\s]+", text.strip()):
        mm = re.fullmatch(r"(\d+)-(\d+)", part)
        if mm:
            a, b = int(mm.group(1)), int(mm.group(2))
            if 1 <= a <= 16569 and 1 <= b <= 16569:
                out.append((a, b))
        elif part.isdigit() and 1 <= int(part) <= 16569:
            out.append((int(part), int(part)))
    return out


def apply_coverage(sample, coverage):
    """קובע מה נבדק בדגימה שנבנתה מרשימה: 'full' / 'listed' / טווחים בטקסט"""
    coverage = (coverage or "listed").strip()
    if coverage.lower() == "full":
        sample.full = True
        sample.notes.append(T("You said this is a FULL sequence: every position that is not in the list is like rCRS",
                              "נבחר: רצף מלא - כל מיקום שאינו ברשימה זהה ל-rCRS"))
        return sample
    sample.full = False
    if coverage.lower() == "listed":
        sample.notes.append(T("You said ONLY the listed positions were tested: all other positions are unknown",
                              "נבחר: נבדקו רק המיקומים שברשימה - כל שאר המיקומים לא ידועים"))
        return sample
    ranges = parse_ranges(COVERAGE_PRESETS.get(coverage, coverage))
    if not ranges:
        raise ValueError(f"The tested ranges were not understood: {coverage}")
    for a, b in ranges:
        span = range(a, b + 1) if a <= b else list(range(a, 16570)) + list(range(1, b + 1))
        for p in span:
            if p not in sample.calls and p != 3107:
                sample.calls[p] = sample.rcrs[p - 1]
    sample.notes.append(T("You said these ranges were tested: ", "נבחרו הטווחים שנבדקו: ") + ", ".join(f"{a}-{b}" for a, b in ranges) +
                        T(" (inside them, positions not in the list are like rCRS; outside them - unknown)",
                          " (בתוכם, מיקום שאינו ברשימה זהה ל-rCRS; מחוצה להם - לא ידוע)"))
    return sample


def parse_mutation_list(text, rcrs, name="manual", coverage="listed"):
    s = Sample(name, "manual mutation list", rcrs)
    s.full = False
    ins = {}
    unknown = 0
    for tok in re.split(r"[\s,;]+", text.strip()):
        tok = tok.strip().upper()
        if not tok:
            continue
        m = re.fullmatch(r"([ACGT]?)(\d+)\.(\d+)([ACGTN])", tok)
        if m:
            ins.setdefault(int(m.group(2)), {})[int(m.group(3))] = m.group(4)
            continue
        m = re.fullmatch(r"(\d+)-(\d+)(D|DEL)", tok)
        if m:
            for p in range(int(m.group(1)), int(m.group(2)) + 1):
                s.calls[p] = "-"
            continue
        m = re.fullmatch(r"([ACGT]*)(\d+)(D|DEL)", tok)
        if m:
            p = int(m.group(2))
            for k in range(max(1, len(m.group(1)))):
                s.calls[p + k] = "-"
            continue
        m = re.fullmatch(r"([ACGT]?)(\d+)([ACGTRYSWKM])", tok)
        if m:
            p = int(m.group(2))
            if 1 <= p <= 16569:
                b = m.group(3)
                if b in BASES:
                    s.calls[p] = b
                else:  # הטרופלסמיה בקוד IUPAC - לא בטוח, לכן לא משתמשים במיקום
                    s.notes.append(T(f"{tok}: heteroplasmy (IUPAC) - ignored", f"{tok}: הטרופלסמיה (IUPAC) - לא בשימוש"))
            continue
        unknown += 1
        if unknown <= 20:  # הודבק טקסט רגיל: לא אלפי שורות של הערות (הן גם מאטות את החלון)
            s.notes.append(T(f"'{tok}' not understood - ignored", f"'{tok}' לא מובן - לא בשימוש"))
    if unknown > 20:
        s.notes.append(T(f"... and {unknown - 20:,} more items that were not understood - ignored",
                         f"... ועוד {unknown - 20:,} פריטים לא מובנים - לא בשימוש"))
    for p, d in ins.items():
        s.insertions.append((p, "".join(d[k] for k in sorted(d))))
    return apply_coverage(s, coverage)


######################################################################################################
                    # יישור קצר (Needleman-Wunsch בפס) להמרת קואורדינטות לרפרנס rCRS
######################################################################################################

def banded_align_map(seq, ref, band=60):
    """
    מיישר רצף (באורך דומה) לרפרנס, ומחזיר רשימה: לכל מיקום ברצף (0-based) את המיקום ברפרנס (0-based) או None.
    N ברצף מתאים לכל בסיס. משמש להמרת קובץ hg19 (Yoruba, 16571) או FASTA לקואורדינטות rCRS
    """
    n, m = len(seq), len(ref)
    GAP, MIS = -4, -1
    # D = מחיקה בדגימה ביחס לרפרנס של הקובץ. עדיף שהיא תיפול על בסיס שקיים רק ברפרנס של הקובץ (למשל ה-C הנוסף
    # של Yoruba ליד 16193) ולא תזיז מוטציה אמיתית שלידה. לכן היא "יקרה" יותר מ-N אבל זולה יותר מזוג רווחים
    DEL = -2
    NEG = -10 ** 9
    shift = m - n
    lo = lambda i: max(0, min(i, i + shift) - band)
    hi = lambda i: min(m, max(i, i + shift) + band)
    score = [dict() for _ in range(n + 1)]
    trace = [dict() for _ in range(n + 1)]
    for j in range(0, hi(0) + 1):
        score[0][j] = GAP * j
        trace[0][j] = 2
    for i in range(1, n + 1):
        si = seq[i - 1]
        prev, cur, tr = score[i - 1], score[i], trace[i]
        for j in range(lo(i), hi(i) + 1):
            best, t = NEG, 0
            if j > 0 and (j - 1) in prev:
                r = ref[j - 1]
                s = prev[j - 1] + (DEL if si == "D" else 0 if si == "N" or r == "N" else (1 if si == r else MIS))
                best, t = s, 0
            if j in prev and prev[j] + GAP > best:
                best, t = prev[j] + GAP, 1  # בסיס ברצף שאין ברפרנס
            if j > 0 and (j - 1) in cur and cur[j - 1] + GAP > best:
                best, t = cur[j - 1] + GAP, 2  # בסיס ברפרנס שאין ברצף
            cur[j], tr[j] = best, t
    mapping = [None] * n
    i, j = n, m
    if j not in score[i]:
        raise ValueError("Alignment failed (sequence too different from rCRS)")
    while i > 0 or j > 0:
        t = trace[i].get(j, 2 if i == 0 else 1)
        if t == 0:
            mapping[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif t == 1:
            i -= 1
        else:
            j -= 1
    return mapping


######################################################################################################
                    # איזור תמיכה בקבצי BAM (פייתון טהור - בלי pysam, כדי שיעבוד גם בווינדוס)
######################################################################################################
# קובץ BAM הוא קובץ דחוס בבלוקים של BGZF (סוג של gzip) שמכיל קריאות מיושרות לגנום.
# כאן קוראים רק את הקריאות של הכרומוזום המיטוכונדריאלי, ובכל מיקום סופרים איזה בסיס מופיע בקריאות.
# אם יש לצד הקובץ אינדקס bai קופצים ישר ל chrM, ואם אין סורקים את כל הקובץ

BAM_MIN_MAPQ = 20          # איכות מיפוי מינימלית של הקריאה
BAM_MIN_BASEQ = 20         # איכות מינימלית של הבסיס הבודד
BAM_MIN_READS = 2          # מספר קריאות מינימלי במיקום כדי לקבוע אלל
BAM_MIN_ALLELE_FRACTION = 0.7  # האלל המוביל חייב להופיע לפחות ב 70% מהקריאות במיקום
BAM_MAX_DEPTH = 400        # מעל עומק זה מדלגים על קריאות נוספות (חוסך זמן רב בקבצים בכיסוי גבוה)
HETERO_MIN_FRACTION = 0.10  # אלל שני מעל 10% נחשב הטרופלסמיה
HETERO_MIN_DEPTH = 10

# דגלים של קריאות שמדלגים עליהן: לא ממופה, משני, נכשל בבקרת איכות, כפילות, משלים
BAM_SKIP_FLAGS = 0x4 | 0x100 | 0x200 | 0x400 | 0x800

BAM_MT_NAMES = ("chrM", "MT", "chrMT", "M", "NC_012920.1", "NC_012920", "chrM_rCRS")
MT_LENGTHS = {16569: "rCRS", 16571: "hg19 Yoruba"}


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
    """מחזיר מידע על קובץ BAM: שם ומספר הכרומוזום המיטוכונדריאלי, אורכו, סוג הרפרנס ושם הדגימה"""
    bgzf = BgzfReader(file_path)
    try:
        text, refs = bam_read_header(bgzf)
    finally:
        bgzf.close()
    mt_index, mt_name, mt_length = None, None, None
    for i, (name, length) in enumerate(refs):
        if name in BAM_MT_NAMES or (name.lower() in ("chrm", "mt", "m")):
            mt_index, mt_name, mt_length = i, name, length
            break
    if mt_index is None:  # ניסיון נוסף לפי אורך בלבד
        for i, (name, length) in enumerate(refs):
            if length in MT_LENGTHS:
                mt_index, mt_name, mt_length = i, name, length
                break
    sample = "unknown"
    for line in text.splitlines():
        if line.startswith("@RG"):
            for field in line.split("\t"):
                if field.startswith("SM:"):
                    sample = field[3:]
                    break
            break
    y_length = next((l for n, l in refs if n in ("chrY", "Y")), None)
    genome = {59373566: "hg19/GRCh37", 57227415: "hg38"}.get(y_length, "unknown")
    return {"mt_index": mt_index, "mt_name": mt_name, "mt_length": mt_length,
            "mt_ref": MT_LENGTHS.get(mt_length, "unknown"), "sample": sample, "genome": genome,
            "n_refs": len(refs)}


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


# טבלת פענוח של בייט בקובץ BAM לשני בסיסים
_BAM_NT = "=ACMGRSVTWYHKDBN"
_BAM_DECODE = [_BAM_NT[b >> 4] + _BAM_NT[b & 0xF] for b in range(256)]


def bam_pileup(file_path, mt_index, mt_length, progress=None):
    """
    סופר לכל מיקום בכרומוזום המיטוכונדריאלי כמה קריאות יש לכל בסיס ולמחיקה.
    מחזיר (counts, insertions, n_reads):
    counts: 5 מערכים (A C G T מחיקה) באורך הכרומוזום. insertions: מילון (מיקום 0-based אחרי ההוספה, רצף) -> ספירה
    """
    L = mt_length
    counts = [array("I", bytes(4 * L)) for _ in range(5)]
    cA, cC, cG, cT, cD = counts
    idx_of = {"A": cA, "C": cC, "G": cG, "T": cT}
    insertions = {}
    decode = _BAM_DECODE
    min_bq, min_mq, skip_flags, max_depth = BAM_MIN_BASEQ, BAM_MIN_MAPQ, BAM_SKIP_FLAGS, BAM_MAX_DEPTH

    bgzf = BgzfReader(file_path)
    n_reads = 0
    try:
        bam_read_header(bgzf)
        bai = bam_find_index(file_path)
        offset = bai_first_offset(bai, mt_index) if bai else None
        if offset is not None:
            bgzf.seek_virtual(offset)
        seen = False
        n_scanned = 0
        while True:
            size_bytes = bgzf.read(4)
            if len(size_bytes) < 4:
                break
            block = bgzf.read(struct.unpack("<i", size_bytes)[0])
            ref_id, pos, l_read_name, mapq, _bin, n_cigar, flag, l_seq = struct.unpack_from("<iiBBHHHi", block, 0)
            if ref_id != mt_index:
                if seen:  # הקובץ ממוין, אז אחרי chrM כבר אין עוד קריאות שלו
                    break
                n_scanned += 1
                if progress and n_scanned % 500000 == 0:
                    progress(f"Scanning BAM (no index): {n_scanned:,} reads skipped ...")
                continue
            seen = True
            n_reads += 1
            if progress and n_reads % 20000 == 0:
                progress(f"Reading BAM: {n_reads:,} MT-reads ...")
            if flag & skip_flags or mapq < min_mq or n_cigar == 0 or l_seq == 0 or pos < 0 or pos >= L:
                continue
            if cA[pos] + cC[pos] + cG[pos] + cT[pos] + cD[pos] >= max_depth:
                continue
            p = 32 + l_read_name
            cigar = struct.unpack_from(f"<{n_cigar}I", block, p); p += 4 * n_cigar
            nbytes = (l_seq + 1) // 2
            seq = "".join([decode[x] for x in block[p:p + nbytes]])
            qual = block[p + nbytes:p + nbytes + l_seq]
            r, q = pos, 0
            for c in cigar:
                op, length = c & 0xF, c >> 4
                if op == 0 or op == 7 or op == 8:  # M = X
                    end = min(r + length, L)
                    for k in range(end - r):
                        if qual[q + k] >= min_bq:
                            arr = idx_of.get(seq[q + k])
                            if arr is not None:
                                arr[r + k] += 1
                    r, q = r + length, q + length
                elif op == 2:  # D - מחיקה בקריאה
                    for k in range(r, min(r + length, L)):
                        cD[k] += 1
                    r += length
                elif op == 3:  # N
                    r += length
                elif op == 1:  # I - הוספה בקריאה
                    if 0 < r <= L and min(qual[q:q + length] or b"\x00") >= min_bq:
                        key = (r, seq[q:q + length])  # r = המיקום 1-based של הבסיס שלפני ההוספה
                        insertions[key] = insertions.get(key, 0) + 1
                    q += length
                elif op == 4:  # S
                    q += length
                if r >= L:
                    break
    finally:
        bgzf.close()
    return counts, insertions, n_reads


def process_bam_file(file_path, rcrs, progress=None):
    """קורא קובץ BAM ומחזיר אובייקט Sample בקואורדינטות rCRS"""
    info = bam_detect_info(file_path)
    if info["mt_index"] is None:
        raise ValueError("No mitochondrial chromosome (chrM / MT) found in this BAM file.")
    L = info["mt_length"]
    counts, insertions, n_reads = bam_pileup(file_path, info["mt_index"], L, progress)
    if n_reads == 0:
        raise ValueError(f"No reads found on {info['mt_name']} in this BAM file.")

    sample = Sample(info["sample"] if info["sample"] != "unknown" else Path(file_path).stem, "bam", rcrs)
    sample.notes.append(T(f"BAM: {info['mt_name']} length {L} ({info['mt_ref']}), genome {info['genome']}, {n_reads:,} MT reads",
                          f"BAM: {info['mt_name']} באורך {L} ({info['mt_ref']}), גנום {info['genome']}, {n_reads:,} קריאות מיטוכונדריות"))

    # קריאת האלל בכל מיקום בקואורדינטות של הקובץ
    labels = "ACGT-"
    raw_calls = ["N"] * L
    raw_counts = [None] * L
    for i in range(L):
        c = (counts[0][i], counts[1][i], counts[2][i], counts[3][i], counts[4][i])
        total = sum(c)
        if total == 0:
            continue
        raw_counts[i] = c
        top = max(range(5), key=lambda k: c[k])
        if c[top] >= BAM_MIN_READS and c[top] >= BAM_MIN_ALLELE_FRACTION * total:
            raw_calls[i] = labels[top]

    # המרת הקואורדינטות ל rCRS
    if L == 16569:
        mapping = list(range(L))
    else:
        if progress:
            progress("Converting positions to rCRS (alignment) ...")
        consensus = "".join("D" if b == "-" else b for b in raw_calls)
        mapping = banded_align_map(consensus, rcrs)
        sample.notes.append(T(f"Positions were converted from {info['mt_ref']} ({L} bp) to rCRS by alignment",
                              f"המיקומים הומרו מ-{info['mt_ref']} ({L} בסיסים) ל-rCRS בעזרת יישור"))

    sample.depth = array("I", bytes(4 * 16570))
    sample.counts = {}
    for i in range(L):
        j = mapping[i]
        if j is None or raw_counts[i] is None:
            continue
        p = j + 1
        c = raw_counts[i]
        sample.depth[p] = sum(c)
        sample.counts[p] = c
        if raw_calls[i] != "N":
            sample.calls[p] = raw_calls[i]
        # הטרופלסמיה: שני אללים בכמות משמעותית
        total = sum(c)
        if total >= HETERO_MIN_DEPTH:
            order = sorted(range(5), key=lambda k: -c[k])
            if c[order[1]] >= HETERO_MIN_FRACTION * total and c[order[1]] >= 3:
                sample.heteroplasmies.append((p, {labels[k]: c[k] for k in range(5) if c[k]}))

    # הוספות: רק אם רוב הקריאות במיקום מראות את אותה הוספה
    for (r, seq), n in insertions.items():
        i = r - 1
        if i < 0 or i >= L or mapping[i] is None:
            continue
        p = mapping[i] + 1
        total = sample.depth[p]
        if n >= BAM_MIN_READS and n >= 0.5 * max(total, 1):
            sample.insertions.append((p, seq))
    sample.insertions.sort()

    length = 16569
    mean_depth = sum(sample.depth) / length
    aligned = sum(depth > 0 for depth in sample.depth)
    calls = len(sample.calls)
    distribution = ", ".join(
        f"≥{threshold}×: {sum(depth >= threshold for depth in sample.depth) / length:.2%}"
        for threshold in (1, 5, 10, 30)
    )
    sample.notes.append(T(
        f"Filtered mtDNA (rCRS, capped pileup): {aligned:,}/{length:,} positions with reads, "
        f"{calls:,} with an allele call, mean depth {mean_depth:.2f}×. Depth coverage: {distribution}",
        f"מיטוכונדרי לאחר סינון (rCRS, עומק מוגבל): {aligned:,} מתוך {length:,} עמדות עם קריאות, "
        f"{calls:,} עם אלל שנקבע, עומק ממוצע {mean_depth:.2f}×. כיסוי לפי עומק: {distribution}"))
    return sample


######################################################################################################
                    # קבצי טקסט: VCF, קבצי גלם של חברות הבדיקה, FASTA
######################################################################################################

def universal_opener(file_path):
    """פותח קובץ רגיל / gz / zip ומחזיר אובייקט טקסט"""
    if zipfile.is_zipfile(file_path):
        z = zipfile.ZipFile(file_path)
        names = [n for n in z.namelist() if not n.endswith("/")]
        name = max(names, key=lambda n: z.getinfo(n).file_size)
        data = z.read(name)
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        return io.StringIO(data.decode("utf-8", errors="replace"))
    with open(file_path, "rb") as f:
        magic = f.read(2)
    if magic == b"\x1f\x8b":
        return io.TextIOWrapper(gzip.open(file_path, "rb"), encoding="utf-8", errors="replace")
    return open(file_path, "r", encoding="utf-8", errors="replace")


MT_CHROM_NAMES = {"chrm", "mt", "m", "chrmt", "26", "nc_012920.1", "nc_012920"}


def process_text_file(file_path, rcrs, progress=None, coverage="full"):
    """מזהה את סוג הקובץ (VCF / קובץ גלם / FASTA) ומחזיר Sample"""
    with universal_opener(file_path) as f:
        first = ""
        lines = []
        for line in f:
            lines.append(line)
            if line.strip():
                first = first or line
            if len(lines) > 50:
                break
        rest = f.read()
    text = "".join(lines) + rest
    name = Path(file_path).name.split(".")[0]
    if first.startswith(">"):
        return process_fasta(text, rcrs, name)
    if looks_like_sequence(text):  # רצף בלי כותרת
        return process_fasta(">" + name + "\n" + text, rcrs, name)
    if first.startswith("##fileformat=VCF") or "\n#CHROM" in text[:200000]:
        return process_vcf(text, rcrs, name, coverage)
    return process_raw_file(text, rcrs, name)


def process_fasta(text, rcrs, name):
    seqs = re.split(r"^>", text, flags=re.M)
    seqs = [s for s in seqs if s.strip()]
    header, *body = seqs[0].splitlines()
    seq = "".join(l.strip() for l in body).upper().replace("-", "")
    if len(seq) < 15000:  # רצף חלקי (למשל ריצוף סנגר של אזור הבקרה)
        sname = header.split()[0] if header.strip() else name
        return process_sanger([(sname, seq, [40] * len(seq))], rcrs, sname, source="partial sequence")
    s = Sample(header.split()[0] if header.strip() else name, "fasta", rcrs)
    if len(seq) == 16569:
        mapping = list(range(16569))
    else:
        mapping = banded_align_map(seq, rcrs, band=max(60, abs(len(seq) - 16569) + 40))
        s.notes.append(T(f"FASTA length {len(seq)} - aligned to rCRS", f"FASTA באורך {len(seq)} - יושר מול rCRS"))
    mapped = set()
    last_ref = 0
    for i, j in enumerate(mapping):
        b = seq[i]
        if j is None:  # הוספה
            if b in BASES and last_ref:
                if s.insertions and s.insertions[-1][0] == last_ref:
                    s.insertions[-1] = (last_ref, s.insertions[-1][1] + b)
                else:
                    s.insertions.append((last_ref, b))
            continue
        last_ref = j + 1
        mapped.add(j + 1)
        if b in BASES:
            s.calls[j + 1] = b
    for p in range(1, 16570):  # מיקומים ברפרנס שאין ברצף = מחיקה
        if p not in mapped and p != 3107:
            s.calls[p] = "-"
    s.notes.append(T(f"FASTA: {len(s.calls):,} positions with a clear base", f"FASTA: {len(s.calls):,} מיקומים עם בסיס ברור"))
    return s


VCF_SAMPLE = None  # VCF של כמה דגימות: שם הדגימה שנבחרה (אותה דגימה לשני הקווים). None = הראשונה


def process_vcf(text, rcrs, name, coverage="full"):
    s = Sample(name, "vcf", rcrs)
    s.full = False  # נקבע בסוף לפי coverage (בדרך כלל VCF הוא מרצף מלא, ואז כל מיקום אחר זהה לרפרנס)
    sample_name = None
    sample_col = 9
    mt_len = None
    n = 0
    for line in text.splitlines():
        if line.startswith("##contig"):
            m = re.search(r"ID=([^,>]+).*length=(\d+)", line)
            if m and m.group(1).lower() in MT_CHROM_NAMES:
                mt_len = int(m.group(2))
            continue
        if line.startswith("#CHROM"):
            cols = line.rstrip("\n").split("\t")
            sample_col = cols.index(VCF_SAMPLE) if VCF_SAMPLE in cols[9:] else 9
            if len(cols) > sample_col:
                sample_name = cols[sample_col]
            continue
        if not line or line.startswith("#"):
            continue
        cols = line.rstrip("\n").split("\t")
        if len(cols) < 5 or cols[0].lower() not in MT_CHROM_NAMES:
            continue
        pos, ref, alts = int(cols[1]), cols[3].upper(), cols[4].upper().split(",")
        if len(cols) > 6 and cols[6] not in ("PASS", ".", ""):
            continue
        gt_idx = 1
        if len(cols) > sample_col:
            fmt = cols[8].split(":")
            vals = cols[sample_col].split(":")
            if "GT" in fmt:
                gt = re.split(r"[/|]", vals[fmt.index("GT")])
                gts = [int(g) for g in gt if g.isdigit()]
                if not gts:
                    continue
                gt_idx = max(set(gts), key=gts.count)
                if len(set(gts)) > 1:
                    s.heteroplasmies.append((pos, {ref: 1, alts[gt_idx - 1] if gt_idx else ref: 1}))
                if gt_idx == 0:
                    continue
        alt = alts[gt_idx - 1] if 0 < gt_idx <= len(alts) else alts[0]
        if alt in (".", "*", "<NON_REF>") or alt.startswith("<"):
            continue
        n += 1
        if len(ref) == 1 and len(alt) == 1:
            s.calls[pos] = alt
        elif len(ref) > len(alt) and ref.startswith(alt):  # מחיקה
            for k in range(len(alt), len(ref)):
                s.calls[pos + k] = "-"
        elif len(alt) > len(ref) and alt.startswith(ref):  # הוספה
            s.insertions.append((pos + len(ref) - 1, alt[len(ref):]))
        elif len(ref) == len(alt):
            for k in range(len(ref)):
                if ref[k] != alt[k]:
                    s.calls[pos + k] = alt[k]
    if sample_name:
        s.name = sample_name
    if mt_len and mt_len != 16569:
        raise ValueError(f"This VCF chrM length is {mt_len} (not rCRS 16569). Only rCRS-based VCF files are supported.")
    if n == 0:
        raise ValueError("No mitochondrial (chrM / MT) variants found in this VCF file.")
    s.notes.append(T(f"VCF: {n} mitochondrial variants", f"VCF: {n} וריאנטים מיטוכונדריים"))
    return apply_coverage(s, coverage)


def process_raw_file(text, rcrs, name):
    """קבצי גלם של 23andMe / Ancestry / MyHeritage / FTDNA: עמודות rsid, כרומוזום, מיקום, גנוטיפ"""
    s = Sample(name, "raw", rcrs)
    company = "unknown"
    head = text[:3000].lower()
    for key, val in (("23andme", "23andMe"), ("ancestry", "Ancestry"), ("myheritage", "MyHeritage"), ("family tree dna", "FTDNA")):
        if key in head:
            company = val
            break
    n = 0
    split = re.compile(r"[\t,]").split
    for line in text.splitlines():
        if not line or line.startswith("#") or line.lower().startswith(("rsid", '"rsid')):
            continue
        # קודם רק עמודת הכרומוזום (מהיר): רוב מאות אלפי השורות בקובץ אינן מיטוכונדריאליות
        first = split(line, 2)
        if len(first) < 3 or first[1].strip().strip('"').lower() not in MT_CHROM_NAMES:
            continue
        cols = [c.strip().strip('"') for c in split(line)]
        if len(cols) < 4 or cols[1].lower() not in MT_CHROM_NAMES:
            continue
        try:
            pos = int(cols[2])
        except ValueError:
            continue
        gt = "".join(cols[3:5]).upper().replace(" ", "")
        letters = set(gt)
        if not (1 <= pos <= 16569) or len(letters) != 1 or not letters <= set(BASES):
            continue  # לא נקרא, או שני אללים שונים
        s.calls[pos] = gt[0]
        n += 1
    if n == 0:
        raise ValueError("No mitochondrial (MT) positions found in this file.")
    s.notes.append(T(f"Raw DNA file ({company}): {n} mitochondrial positions", f"קובץ DNA גולמי ({company}): {n} מיקומים מיטוכונדריים"))
    return s


COMPLEMENT = {"A": "T", "T": "A", "C": "G", "G": "C"}


def fix_raw_strand(sample, mtree):
    """
    בקבצי גלם של שבבים (בעיקר Ancestry) חלק מהמיקומים המיטוכונדריאליים מדווחים על הגדיל ההפוך,
    ואז הבסיס שמופיע הוא המשלים של הבסיס האמיתי (A<->T, C<->G).
    שינויים כאלה (טרנסוורסיות A<->T, C<->G) נדירים מאוד ב mtDNA, לכן:
    אם הבסיס בקובץ הוא המשלים של rCRS, והוא לא מופיע באף מוטציה בעץ במיקום הזה - הופכים אותו לגדיל הנכון.
    """
    alleles = {}  # מיקום -> כל הבסיסים שמופיעים בעץ במיקום
    for muts in mtree.muts:
        for m in muts:
            if m.kind == "sub":
                alleles.setdefault(m.pos, set()).update((m.anc, m.der))
    for p, b in RSRS_DIFF_FROM_RCRS.items():
        alleles.setdefault(p, set()).add(b)
    flipped = []
    for p, b in list(sample.calls.items()):
        r = sample.rcrs[p - 1]
        if COMPLEMENT.get(r) == b and b not in alleles.get(p, set()):
            sample.calls[p] = r
            flipped.append(p)
    if flipped:
        sample.notes.append(T(f"{len(flipped)} positions were reported on the opposite DNA strand and were corrected: ",
                              f"{len(flipped)} מיקומים דווחו על הגדיל ההפוך ותוקנו: ")
                            + " ".join(str(p) for p in flipped))
    return flipped


######################################################################################################
                    # ריצוף סנגר: קבצי AB1 (וגם רצף חלקי בטקסט)
######################################################################################################
# קובץ AB1 (פורמט ABIF) הוא קובץ בינארי של מכשיר הריצוף. מתוכו לוקחים את הבסיסים (PBAS) ואת האיכות של כל בסיס (PCON).
# אחרי זה: חיתוך הקצוות באיכות נמוכה, מציאת המיקום והכיוון ב rCRS (כולל קריאה הפוכה - reverse - ומעבר מעגלי 16569->1),
# יישור עם רווחים (כך שהוספות ומחיקות לא מקלקלות את ההמשך), ורק בסיסים באיכות טובה נכנסים לדגימה

SANGER_MIN_QUALITY = 20    # איכות מינימלית של בסיס (Phred 20 = סיכוי של 1% לטעות)
SANGER_INDEL_MIN_QUALITY = 30  # הוספות ומחיקות הן טעות נפוצה בריצוף סנגר, לכן דורשים להן איכות גבוהה יותר
SANGER_TRIM_ERROR = 0.05   # סף לחיתוך הקצוות (אלגוריתם Mott)
# פסגות כפולות (יחס בין גובה הפסגה המשנית לראשית)
MIXED_WARN_RATIO = 0.40     # מעל זה, ואם המיקום בולט ביחס לסביבה שלו - אזהרה (אולי הטרופלסמיה)
MIXED_LOCAL_FACTOR = 2.5    # "בולט": היחס גדול פי 2.5 לפחות מהחציון של 10 הבסיסים מכל צד, והסביבה נקייה (חציון עד 15%)
MIXED_EXCLUDE_RATIO = 0.60  # מעל זה אי אפשר לדעת מה הבסיס - המיקום יוצא מהחישוב
MIXED_REGION_RATIO = 0.25   # קטע שבו החציון של היחס מעל זה = קטע כפול / רועש


def read_ab1(file_path):
    """קורא קובץ AB1 ומחזיר (שם הדגימה, רצף, רשימת איכויות)"""
    with open(file_path, "rb") as f:
        d = f.read()
    if d[:4] != b"ABIF":
        raise ValueError("Not an AB1 (ABIF) file")
    n, doff = struct.unpack(">i", d[18:22])[0], struct.unpack(">i", d[26:30])[0]
    tags = {}
    for k in range(n):
        o = doff + k * 28
        name, num, _et, _es, _ne, size, off = struct.unpack(">4sihhiii", d[o:o + 24])
        tags[(name.decode("latin1"), num)] = d[o + 20:o + 20 + size] if size <= 4 else d[off:off + size]
    seq = tags.get(("PBAS", 2)) or tags.get(("PBAS", 1))
    if not seq:
        raise ValueError("No base calls (PBAS) in this AB1 file")
    seq = seq.decode("latin1").upper()
    qual = tags.get(("PCON", 2)) or tags.get(("PCON", 1))
    quals = list(qual) if qual and len(qual) == len(seq) else [SANGER_MIN_QUALITY] * len(seq)
    smpl = tags.get(("SMPL", 1), b"")
    sample_name = smpl[1:1 + smpl[0]].decode("latin1", errors="replace") if smpl else ""
    # הפסגות: גובה הפסגה הראשית (P1AM), גובה הפסגה המשנית (P2AM) והבסיס של הפסגה המשנית (P2BA)
    peaks = None
    p1, p2, sec = tags.get(("P1AM", 1)), tags.get(("P2AM", 1)), tags.get(("P2BA", 1))
    n_seq = len(seq)
    if p1 and p2 and sec and len(p1) == 2 * n_seq and len(p2) == 2 * n_seq and len(sec) == n_seq:
        peaks = (list(struct.unpack(f">{n_seq}h", p1)), list(struct.unpack(f">{n_seq}h", p2)), sec.decode("latin1").upper())
    return sample_name or Path(file_path).stem, seq, quals, peaks


def mott_trim(quals, limit=SANGER_TRIM_ERROR):
    """חיתוך ראשון של הקצוות באיכות נמוכה (אלגוריתם Mott): מחזיר (התחלה, סוף)"""
    best, best_range, cur, start = 0.0, (0, 0), 0.0, 0
    for i, q in enumerate(quals):
        cur += limit - 10 ** (-q / 10)
        if cur <= 0:
            cur, start = 0.0, i + 1
        elif cur > best:
            best, best_range = cur, (start, i + 1)
    return best_range


def end_trim(quals, a, b, window=20, min_good=18):
    """
    חיתוך שני: מכל קצה ממשיכים עד שב 20 הבסיסים הבאים יש לפחות 18 באיכות 20 ומעלה.
    בקצוות של קריאת סנגר האיכות "קופצת", ושם נוצרות הרבה טעויות. הבסיסים שנחתכים כאן לא נזרקים -
    הם נשמרים כ"לא ודאיים" ומוצגים בנפרד
    """
    good = lambda x, y: sum(1 for q in quals[x:y] if q >= SANGER_MIN_QUALITY)
    while b - a > window and good(a, a + window) < min_good:
        a += 1
    while b - a > window and good(b - window, b) < min_good:
        b -= 1
    return a, b


_COMP = str.maketrans("ACGTNRYKMSWBDHV", "TGCANYRMKSWVHDB")


def revcomp(seq):
    return seq.translate(_COMP)[::-1]


def locate_on_rcrs(seq, rcrs, k=12):
    """מוצא את הכיוון וההסטה של הרצף על rCRS (מעגלי) לפי מילים קצרות משותפות. מחזיר (reverse?, הסטה, מספר התאמות)"""
    L = len(rcrs)
    ref2 = rcrs + rcrs[:3000]
    index = {}
    for i in range(L):
        index.setdefault(ref2[i:i + k], []).append(i)
    best = (False, None, 0)
    for rev in (False, True):
        s = revcomp(seq) if rev else seq
        votes = {}
        for j in range(len(s) - k + 1):
            word = s[j:j + k]
            if "N" in word:
                continue
            for i in index.get(word, ()):
                diag = (i - j) % L
                votes[diag] = votes.get(diag, 0) + 1
        if votes:
            diag, n = max(votes.items(), key=lambda x: x[1])
            # מוסיפים קולות של אלכסונים קרובים (הוספות/מחיקות מזיזות את האלכסון מעט)
            n = sum(votes.get((diag + dd) % L, 0) for dd in range(-15, 16))
            if n > best[2]:
                best = (rev, diag, n)
    return best


def align_semiglobal(read, ref):
    """
    יישור של כל הקריאה מול קטע של הרפרנס (רווחים בקצוות הרפרנס בחינם).
    מחזיר רשימה של זוגות (אינדקס בקריאה או None, אינדקס ברפרנס או None)
    """
    MATCH, MIS, GAP = 2, -3, -5
    n, m = len(read), len(ref)
    prev = [0] * (m + 1)
    trace = [bytearray(m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        cur = [0] * (m + 1)
        cur[0] = prev[0] + GAP
        trace[i][0] = 1
        ri = read[i - 1]
        tr = trace[i]
        for j in range(1, m + 1):
            rj = ref[j - 1]
            best = prev[j - 1] + (0 if ri == "N" or rj == "N" else (MATCH if ri == rj else MIS))
            t = 0
            v = prev[j] + GAP  # בסיס בקריאה שאין ברפרנס (הוספה)
            if v > best:
                best, t = v, 1
            v = cur[j - 1] + GAP  # בסיס ברפרנס שאין בקריאה (מחיקה)
            if v > best:
                best, t = v, 2
            cur[j], tr[j] = best, t
        prev = cur
    j = max(range(m + 1), key=lambda x: prev[x])  # סוף חופשי ברפרנס
    i = n
    pairs = []
    while i > 0:
        t = trace[i][j] if j > 0 else 1
        if t == 0:
            pairs.append((i - 1, j - 1)); i -= 1; j -= 1
        elif t == 1:
            pairs.append((i - 1, None)); i -= 1
        else:
            pairs.append((None, j - 1)); j -= 1
    return pairs[::-1]


def sanger_to_calls(seq, quals, rcrs, label="", peaks=None):
    """
    מעבד קריאת סנגר אחת. מחזיר (calls, quality_of_call, insertions, note, mixed)
    calls: מיקום ב rCRS -> בסיס או '-' (רק בסיסים באיכות טובה)
    mixed: מידע על פסגות כפולות (מיקומים בודדים, מיקומים שהוצאו, קטעים רועשים)
    """
    L = len(rcrs)
    a, b = mott_trim(quals)
    if b - a < 50:
        raise ValueError(f"{label}: the read quality is too low (less than 50 good bases)")
    rev, diag, votes = locate_on_rcrs(seq[a:b], rcrs)
    if diag is None or votes < 5:
        raise ValueError(f"{label}: the sequence was not found in the mitochondrial genome")
    if rev:  # קריאה הפוכה: הופכים את הרצף ואת האיכויות (ואת הפסגות)
        seq, quals = revcomp(seq), quals[::-1]
        a, b = len(seq) - b, len(seq) - a
        if peaks:
            peaks = (peaks[0][::-1], peaks[1][::-1], revcomp(peaks[2]))
    a2, b2 = end_trim(quals, a, b)
    good_lo, good_hi = a2 - a + 10, b2 - a - 10  # הקטע האמין בתוך הקריאה (בלי 10 הבסיסים הקיצוניים שלו)
    read, rq = seq[a:b], quals[a:b]
    # יחס הפסגות לכל בסיס בקטע, והחציון המקומי (10 בסיסים מכל צד)
    ratio = sec_base = local = None
    if peaks:
        p1, p2, sb = peaks[0][a:b], peaks[1][a:b], peaks[2][a:b]
        ratio = [(p2[i] / p1[i]) if p1[i] > 0 else 0.0 for i in range(len(read))]
        sec_base = sb
        local = []
        for i in range(len(read)):
            win = sorted(ratio[max(0, i - 10):i] + ratio[i + 1:i + 11])
            local.append(win[len(win) // 2] if win else 0.0)
    start = diag + 0  # מיקום (0-based) ב rCRS של תחילת הקטע החתוך
    pad = 60
    ref_start = start - pad
    ref = "".join(rcrs[(ref_start + i) % L] for i in range(len(read) + 2 * pad))
    pairs = align_semiglobal(read, ref)

    calls, cq, insertions = {}, {}, []
    low, low_ins = {}, []  # בסיסים לא ודאיים: מיקום -> (בסיס, איכות, סיבה). הוספות: (מיקום, רצף, איכות, סיבה)
    mixed = {"positions": [], "excluded": [], "regions": []}
    last_ref = None
    covered = []
    pos_of_read = {}  # אינדקס בקריאה -> מיקום ב rCRS
    in_good = lambda i: good_lo - 10 <= i < good_hi + 10   # בתוך הקטע שאחרי החיתוך השני
    in_core = lambda i: good_lo <= i < good_hi            # בלי 10 הבסיסים הקיצוניים (להוספות ומחיקות)
    for k, (ri, fj) in enumerate(pairs):
        if fj is not None:
            pos = (ref_start + fj) % L + 1
            if ri is not None:
                pos_of_read[ri] = pos
                q, base = rq[ri], read[ri]
                if base not in BASES:
                    continue
                if not in_good(ri):
                    low[pos] = (base, q, "read end")
                    continue
                if q < SANGER_MIN_QUALITY:
                    low[pos] = (base, q, "low quality")
                    continue
                r_ = ratio[ri] if ratio else 0.0
                if r_ >= MIXED_EXCLUDE_RATIO:  # שתי פסגות כמעט שוות - לא יודעים מה הבסיס
                    mixed["excluded"].append((pos, base, sec_base[ri], r_))
                    low[pos] = (base, q, f"two peaks {base}/{sec_base[ri]} {round(100 * r_)}%")
                    continue
                if q >= 30 and r_ >= MIXED_WARN_RATIO and r_ >= MIXED_LOCAL_FACTOR * local[ri] and local[ri] <= 0.15:
                    mixed["positions"].append((pos, base, sec_base[ri], r_))
                calls[pos], cq[pos] = base, q
                covered.append(pos)
            else:  # מחיקה: האיכות נקבעת לפי הבסיסים שמשני הצדדים
                left_i = next((x for x, _ in reversed(pairs[:k]) if x is not None), None)
                right_i = next((x for x, _ in pairs[k + 1:] if x is not None), None)
                qd = min(rq[left_i] if left_i is not None else 0, rq[right_i] if right_i is not None else 0)
                core = left_i is not None and right_i is not None and in_core(left_i) and in_core(right_i)
                if qd >= SANGER_INDEL_MIN_QUALITY and core:
                    calls[pos], cq[pos] = "-", qd
                elif left_i is not None and right_i is not None:
                    low[pos] = ("-", qd, "read end" if not core else "low quality")
            last_ref = pos
        elif ri is not None and last_ref is not None and read[ri] in BASES:  # הוספה אחרי last_ref
            # הוספה נכנסת רק באיכות גבוהה, ולא בקצוות הקריאה (שם יש הרבה הוספות מדומות)
            ok = rq[ri] >= SANGER_INDEL_MIN_QUALITY and in_core(ri)
            target = insertions if ok else low_ins
            if target and target[-1][0] == last_ref:
                prev = target[-1]
                target[-1] = (last_ref, prev[1] + read[ri]) if ok else (last_ref, prev[1] + read[ri], min(prev[2], rq[ri]), prev[3])
            else:
                target.append((last_ref, read[ri]) if ok else (last_ref, read[ri], rq[ri], "read end" if not in_core(ri) else "low quality"))
    # קטעים רועשים: רצף של לפחות 15 בסיסים שבהם החציון המקומי של היחס גבוה (קריאה כפולה)
    if ratio:
        runs, run = [], []
        for i in range(len(read) + 1):
            if i < len(read) and local[i] >= MIXED_REGION_RATIO and i in pos_of_read:
                run.append(i)
                continue
            if len(run) >= 15:
                if runs and run[0] - runs[-1][-1] <= 30:  # איחוד קטעים קרובים
                    runs[-1] = runs[-1] + run
                else:
                    runs.append(run)
            run = []
        for run in runs:
            at_end = run[0] < 100 or run[-1] > len(read) - 100
            mixed["regions"].append((pos_of_read[run[0]], pos_of_read[run[-1]], sum(local[x] for x in run) / len(run), at_end))
    # סיכום איכות הקריאה
    qv = quals[a2:b2]
    n20 = sum(1 for x in qv if x >= 20)
    n30 = sum(1 for x in qv if x >= 30)
    mean_q = sum(qv) / len(qv)
    mid_noise = any(not reg[3] for reg in mixed["regions"])
    frac20 = n20 / len(qv)
    if frac20 >= 0.85 and mean_q >= 35 and not mid_noise:
        verdict = "GOOD"
    elif frac20 >= 0.65 and mean_q >= 25:
        verdict = "FAIR"
    else:
        verdict = "POOR"
    if mid_noise and verdict == "GOOD":
        verdict = "FAIR"
    mixed["quality"] = T(f"{label}: READ QUALITY {verdict} - mean quality {mean_q:.0f}, "
                         f"bases with quality >= 20: {100 * frac20:.0f}%, >= 30: {100 * n30 / len(qv):.0f}% "
                         f"(of {len(qv)} bases after trimming; {len(seq)} bases in the file)",
                         f"{label}: איכות הקריאה {dict(GOOD='טובה', FAIR='בינונית', POOR='חלשה')[verdict]} - איכות ממוצעת {mean_q:.0f}, "
                         f"בסיסים באיכות 20 ומעלה: {100 * frac20:.0f}%, 30 ומעלה: {100 * n30 / len(qv):.0f}% "
                         f"(מתוך {len(qv)} בסיסים אחרי חיתוך הקצוות; {len(seq)} בסיסים בקובץ)")
    mixed["verdict"] = verdict  # GOOD / FAIR / POOR - לתקציר (בלי לחפש מילים בהערות, שהן בשפת הממשק)
    first, last = (covered[0], covered[-1]) if covered else (0, 0)
    note = T(f"{label}: {'reverse' if rev else 'forward'} read, {len(seq)} bases, {b2 - a2} after trimming, "
             f"rCRS {first}-{last}" + (" (circular, passes 16569->1)" if first > last else "") +
             f", {len(covered)} good bases (quality >= {SANGER_MIN_QUALITY})" +
             ("" if ratio else ", no peak data (secondary peaks not checked)"),
             f"{label}: קריאה {'הפוכה' if rev else 'ישרה'}, {len(seq)} בסיסים, {b2 - a2} אחרי חיתוך הקצוות, "
             f"rCRS {first}-{last}" + (" (מעגלי, עובר 16569 אל 1)" if first > last else "") +
             f", {len(covered)} בסיסים טובים (איכות {SANGER_MIN_QUALITY} ומעלה)" +
             ("" if ratio else ", אין נתוני פסגות (פסגות משניות לא נבדקו)"))
    return {"calls": calls, "quality": cq, "insertions": insertions, "note": note, "mixed": mixed,
            "low": low, "low_ins": low_ins}


def process_sanger(reads, rcrs, name, source="ab1"):
    """reads: רשימה של (תווית, רצף, איכויות). כמה קריאות של אותה בדיקה (למשל HVR1 + HVR2, קדימה ואחורה) מתאחדות"""
    s = Sample(name, source, rcrs)
    best_q = {}
    s.mixed_positions = {}  # מיקום -> (בסיס ראשי, בסיס משני, יחס) - כולל מיקומים שהוצאו מהחישוב
    all_low, all_low_ins, all_ins = {}, [], []
    s.read_quality = []      # (תווית הקריאה, GOOD / FAIR / POOR)
    s.read_labels = [item[0] for item in reads]  # שמות הקריאות (קבצים) - כדי להציג את ההערות של כל קריאה תחת כותרת אחת
    s.mid_read_noise = False  # קטע כפול באמצע קריאה
    for item in reads:
        label, seq, quals = item[:3]
        peaks = item[3] if len(item) > 3 else None
        res = sanger_to_calls(seq, quals, rcrs, label, peaks)
        calls, cq, ins, note, mixed = res["calls"], res["quality"], res["insertions"], res["note"], res["mixed"]
        for p, (base, q, why) in res["low"].items():
            all_low.setdefault(p, []).append((base, q, why, label))
        all_low_ins += [(p, sq, q, why, label) for p, sq, q, why in res["low_ins"]]
        all_ins += [(p, sq, label) for p, sq in ins]
        if source == "ab1":
            s.read_quality.append((label, mixed["verdict"]))
        s.notes.append(mixed["quality"] if source == "ab1" else T(f"{label}: no quality data (every base is used) - the certainty is unknown",
                                                                   f"{label}: אין נתוני איכות (כל בסיס בשימוש) - הוודאות לא ידועה"))
        s.notes.append(note)
        for p, b1, b2, r_ in mixed["positions"]:
            s.mixed_positions[p] = (b1, b2, r_)
            s.heteroplasmies.append((p, {b1: 100, b2: round(100 * r_)}))
        if mixed["excluded"]:
            for p, b1, b2, r_ in mixed["excluded"]:
                s.mixed_positions[p] = (b1, b2, r_)
            s.notes.append(T(f"{label}: positions with two almost equal peaks - not used (unknown base): ",
                             f"{label}: מיקומים עם שתי פסגות כמעט שוות - לא בשימוש (בסיס לא ידוע): ") +
                           ", ".join(f"{p}({b1}/{b2} {round(100 * r_)}%)" for p, b1, b2, r_ in mixed["excluded"]))
        for a_, b_, avg, at_end in mixed["regions"]:
            if at_end:
                why = T("near the end of the read - usually normal Sanger noise, but these bases are less reliable",
                        "קרוב לסוף הקריאה - בדרך כלל רעש רגיל של סנגר, אבל הבסיסים האלה פחות אמינים")
            else:
                s.mid_read_noise = True
                why = T("in the middle of the read - possible length heteroplasmy (after a C stretch) or a mixed sample",
                        "באמצע הקריאה - אולי הטרופלסמיית אורך (אחרי רצף של C) או דגימה מעורבת")
            s.notes.append(T(f"{label}: WARNING - noisy / double read in rCRS {a_}-{b_} (secondary peaks ~{round(100 * avg)}%), {why}",
                             f"{label}: אזהרה - קריאה רועשת / כפולה ב-rCRS {a_}-{b_} (פסגות משניות ~{round(100 * avg)}%), {why}"))
        for p, base in calls.items():
            if p in best_q and s.calls[p] != base:
                s.notes.append(T(f"position {p}: reads disagree ({s.calls[p]} q{best_q[p]} / {base} q{cq[p]}) - the better one was used",
                                 f"מיקום {p}: הקריאות לא מסכימות ({s.calls[p]} q{best_q[p]} / {base} q{cq[p]}) - נבחרה הטובה יותר"))
            if cq[p] > best_q.get(p, -1):
                s.calls[p], best_q[p] = base, cq[p]
        for item in ins:
            if item not in s.insertions:
                s.insertions.append(item)
    # "הצלה": מיקום שלא נקרא היטב באף קריאה, אבל שתי קריאות (או יותר) מראות בו את אותו בסיס -
    # שתי טעויות זהות בשתי קריאות נפרדות הן נדירות מאוד, ולכן הבסיס מתקבל
    for p, items in all_low.items():
        if p in s.calls:
            continue
        by_base = {}
        for base, q, why, label in items:
            by_base.setdefault(base, []).append((q, label))
        agree = [(base, v) for base, v in by_base.items() if len({lb for _q, lb in v}) >= 2]
        if len(by_base) == 1 and agree and sum(q for q, _lb in agree[0][1]) >= SANGER_MIN_QUALITY:
            base, v = agree[0]
            s.calls[p] = base
            best_q[p] = min(60, sum(q for q, _lb in v))
            s.rescued[p] = (base, [q for q, _lb in v])
        else:
            s.uncertain[p] = items
    # הוספות לא ודאיות: מתקבלות אם הופיעו גם בקריאה אחרת
    for p, sq, q, why, label in all_low_ins:
        others = [x for x in all_ins + [(a_, b_, c_) for a_, b_, _q, _w, c_ in all_low_ins] if x[0] == p and x[1] == sq and x[2] != label]
        if others and (p, sq) not in s.insertions:
            s.insertions.append((p, sq))
            s.rescued[f"{p}.1"] = (sq, [q])
        elif not others and (p, sq) not in s.insertions:
            s.uncertain_ins.append((p, sq, q, why, label))
    if source == "ab1":
        s.base_quality = best_q  # איכות הבסיס בכל מיקום (מוצגת ליד המוטציות המגדירות)
    s.insertions.sort()
    s.notes.append(T(f"Sanger: {len(s.calls)} positions with a good base. Positions outside the read are unknown (not assumed to be like rCRS)",
                     f"סנגר: {len(s.calls)} מיקומים עם בסיס טוב. מיקומים מחוץ לקריאה לא ידועים (לא מניחים שהם כמו rCRS)"))
    return s


def process_ab1_files(paths, rcrs):
    reads, names = [], []
    for path in paths:
        sample_name, seq, quals, peaks = read_ab1(path)
        reads.append((Path(path).name, seq, quals, peaks))
        names.append(sample_name)
    return process_sanger(reads, rcrs, names[0] if len(set(names)) == 1 else Path(paths[0]).stem)


def looks_like_sequence(text):
    t = re.sub(r"\s+", "", text).upper()
    return len(t) >= 50 and re.fullmatch(r"[ACGTNRYKMSWBDHV-]+", t) is not None


def load_sample(file_path, rcrs, progress=None, mtree=None, vcf_coverage="full"):
    if isinstance(file_path, (list, tuple)):  # כמה קבצים - רק קבצי AB1 של אותה בדיקה
        if len(file_path) == 1:
            file_path = file_path[0]
        else:
            return process_ab1_files(file_path, rcrs)
    with open(file_path, "rb") as f:
        head = f.read(4)
    if head == b"ABIF":
        return process_ab1_files([file_path], rcrs)
    if head == b"\x1f\x8b\x08\x04":  # BGZF - כנראה BAM
        try:
            return process_bam_file(file_path, rcrs, progress)
        except ValueError as e:
            if "Not a BAM" not in str(e):
                raise
    sample = process_text_file(file_path, rcrs, progress, vcf_coverage)
    if sample.source == "raw" and mtree is not None:
        fix_raw_strand(sample, mtree)
    return sample


######################################################################################################
                    # חישוב ההפלוגרופ
######################################################################################################

# בכמה מוטציות שנמצאו מותר למועמד להיות פחות טוב מהענף הטוב ביותר ועדיין להיחשב מתחרה
SAFE_MARGIN_MUTATIONS = 1


class Results(list):
    """רשימת התוצאות, ובנוסף safe = הענף הוודאי"""
    safe = None


def lowest_common_ancestor(mtree, nodes):
    """האב המשותף הקרוב ביותר של כמה צמתים בעץ"""
    nodes = list(nodes)
    if not nodes:
        return None
    a = nodes[0]
    for b in nodes[1:]:
        while mtree.depth[a] > mtree.depth[b]:
            a = mtree.parent[a]
        while mtree.depth[b] > mtree.depth[a]:
            b = mtree.parent[b]
        while a != b:
            a, b = mtree.parent[a], mtree.parent[b]
    return a


# דרגות הוודאות של הענף העמוק: confirmed = אין ענף מתחרה. very likely = סיכוי של 90% ומעלה. possible = פחות מזה
VERY_LIKELY_PROBABILITY = 0.90


PRIVATE_PATH_EDGES = 6  # כמה ענפים בממוצע יש במסלול של נבדק מתחת לנקודת הפיצול (להערכת הסיכוי למוטציה פרטית חוזרת)


def estimate_best_probability(mtree, sample, best, competitors, safe):
    """
    הערכה גסה של הסיכוי שהענף העמוק (best) נכון, ולא מקום אחר בתוך הענף הוודאי (safe).
    האפשרויות: הנבדק בתוך best, או בכל אחד מהענפים שבמסלול מ safe עד best - אבל לא בהמשך המסלול.
    - הסיכוי המוקדם של כל אפשרות: לפי גודל החלק בעץ (מספר הענפים בו) - ענף גדול מכיל יותר אנשים.
    - אפשרות שאינה best מחייבת שהמוטציות שתומכות ב best (מתחתיה במסלול) נוצרו אצל הנבדק שוב, כמוטציה פרטית.
      הסיכוי לכך לכל מוטציה: (מספר הפעמים שהיא מופיעה בעץ + 1) * 6 / (מספר הענפים בעץ).
    מחזיר מילון: p_best, level, deciding (המוטציות שמכריעות ומספר הפעמים שהן מופיעות בעץ)
    """
    if not competitors:
        return {"p_best": 1.0, "level": "confirmed", "deciding": []}
    n_nodes = len(mtree.names)
    size = mtree.subtree_sizes()
    path = mtree.path(best)
    path = path[path.index(safe):] if safe in path else [safe, best]
    q_of = lambda pos: min(0.5, (mtree.occurrences.get(pos, 0) + 1) * PRIVATE_PATH_EDGES / n_nodes)
    plus = {}  # ענף במסלול -> רשימת (מוטציה, מיקום) שנמצאו אצל הנבדק
    for n, m, mark in path_marks(mtree, sample, best):
        if mark == "+" and n in path[1:]:
            plus.setdefault(n, []).append(m)
    weights = [size[best]]
    for k, a in enumerate(path[:-1]):
        lik = 1.0
        for n in path[k + 1:]:
            for m in plus.get(n, []):
                lik *= q_of(m.pos)
        weights.append(max(0, size[a] - size[path[k + 1]]) * lik)
    total = sum(weights)
    p_best = weights[0] / total if total > 0 else 0.0
    deciding = [(m.raw, mtree.occurrences.get(m.pos, 0)) for n in path[1:] for m in plus.get(n, [])]
    level = "very likely" if p_best >= VERY_LIKELY_PROBABILITY else "possible"
    return {"p_best": p_best, "level": level, "deciding": deciding}


def percent_text(p):
    if p >= 0.995:
        return T("over 99%", "מעל 99%")
    if p < 0.01:
        return T("under 1%", "פחות מ-1%")
    return T(f"about {round(100 * p)}%", f"כ-{round(100 * p)}%")


def score_tree(mtree, sample, top_n=15):
    """
    עובר על כל העץ, ולכל צומת מחשב ציון בסגנון Haplogrep (Kulczynski) עם משקלים.
    ההשוואה נעשית ביחס לשורש העץ (בערך RSRS) ולא ביחס ל rCRS: כך לכל ענף יש מוטציות צפויות,
    גם לענפים שקרובים מאוד ל rCRS (כמו H2a2a1, שהוא rCRS עצמו).
    E = ההבדלים הצפויים מהשורש בצומת (רק במיקומים מכוסים בדגימה). S = ההבדלים של הדגימה מהשורש.
    ציון = (found/E + found/S) / 2
    """
    rcrs = sample.rcrs
    root = mtree.root_state
    ref = lambda p: root.get(p, rcrs[p - 1])  # הבסיס בשורש העץ
    sample_diff = {p: b for p, b in sample.calls.items()
                   if b in BASES and p not in IGNORED_POSITIONS and b != ref(p)}
    if sample.full:  # מיקומים שלא ברשימה זהים ל rCRS, ולכן שונים מהשורש במקומות שבהם השורש שונה מ rCRS
        for p in root:
            if p not in sample.calls and p not in IGNORED_POSITIONS and rcrs[p - 1] != ref(p):
                sample_diff[p] = rcrs[p - 1]
    w = mtree.weight
    wS = sum(w(p) for p in sample_diff)

    state = {}  # המצב הצפוי בצומת הנוכחי: מיקום -> בסיס, רק מה ששונה מהשורש
    sums = [0.0, 0.0, 0, 0]  # wE, wFound, nE, nFound

    def contrib(p, base):
        """תרומה של מיקום למשקלים כשהבסיס הצפוי בו הוא base"""
        if base is None or p in IGNORED_POSITIONS or not sample.covered(p):
            return 0.0, 0.0, 0, 0
        wp = w(p)
        found = sample.allele(p) == base
        return wp, (wp if found else 0.0), 1, (1 if found else 0)

    def apply(p, new):
        old = state.get(p)
        a = contrib(p, old)
        if new == ref(p):
            state.pop(p, None)
            new = None
        else:
            state[p] = new
        b = contrib(p, new)
        for k in range(4):
            sums[k] += b[k] - a[k]
        return old

    results = []
    # מעבר עומק על העץ בלי רקורסיה, עם שמירת השינויים כדי לבטל אותם ביציאה מהצומת
    stack = [(0, False, None)]
    while stack:
        idx, leaving, undo = stack.pop()
        if leaving:
            for p, old in reversed(undo):
                apply(p, old if old is not None else ref(p))
            continue
        undo = []
        for m in (mtree.muts[idx] if idx else []):  # המוטציות של השורש כבר כלולות ב root_state
            if m.kind == "sub" and 1 <= m.pos <= 16569:
                undo.append((m.pos, apply(m.pos, m.der)))
        stack.append((idx, True, undo))
        if mtree.muts[idx] or idx == 0:  # צמתים בלי מוטציות (כמו L0*) לא מדורגים
            wE, wF, nE, nF = sums
            if nF == 0:  # מונע שאריות של חישובי נקודה צפה
                wF = 0.0
            h = min(1.0, wF / wE) if nE > 0 else 0.0
            s = min(1.0, wF / wS) if wS > 0 else (1.0 if nE == nF else 0.0)
            score = (h + s) / 2
            results.append((score, -mtree.depth[idx], idx, nF, nE))
        for c in reversed(mtree.children[idx]):
            stack.append((c, False, None))

    # מיון: ציון גבוה קודם. בשוויון - הצומת הגבוה יותר בעץ (כי לירידה אין תמיכה)
    results.sort(key=lambda x: (-round(x[0], 9), -x[1]))
    out = Results()
    for score, _neg_depth, idx, nF, nE in results[:top_n]:
        out.append({"idx": idx, "name": mtree.names[idx], "score": score, "found": nF, "expected": nE})

    # הענף הוודאי: האב המשותף של כל הענפים שהנתונים תומכים בהם לא פחות מאשר בענף הטוב ביותר:
    # לפחות אותו מספר מוטציות שנמצאו, ולא יותר מוטציות חסרות (צפויות ולא נמצאו).
    # אם הנתונים לא מספיקים כדי להכריע בין כמה ענפים, הענף הוודאי יהיה גבוה יותר בעץ
    if results:
        _s, _d, best_idx, best_found, best_expected = results[0]
        best_missing = best_expected - best_found
        best_path = set(mtree.path(best_idx))
        # מועמדים מתחרים: ענפים שאינם מעל הענף הטוב ביותר, שחסרה להם לכל היותר מוטציה אחת שנמצאה
        # ואין להם יותר מוטציות חסרות. ב mtDNA מוטציה אחת לבדה לא מספיקה כדי להכריע בין ענפים
        # (אותה מוטציה מופיעה הרבה פעמים בעץ), ולכן ענף שנתמך במוטציה אחת בלבד לא נחשב ודאי
        close = [x[2] for x in results if x[2] not in best_path
                 and x[3] >= best_found - SAFE_MARGIN_MUTATIONS and x[4] - x[3] <= best_missing]
        # מתחרה אמיתי חייב להיות נתמך במוטציה שנמצאה אצל הנבדק, מתחת לנקודת הפיצול שלו מהענף הטוב ביותר
        # (ענף שמוגדר רק בהוספה/מחיקה או במיקום שלא נבדק לא מתחרה בשום דבר)
        # וגם: אסור שתהיה לו סתירה (סימן -) מתחת לנקודת הפיצול. סתירה נבדקת לפי כל המוטציות במסלול,
        # כולל מוטציה שחוזרת לבסיס של שורש העץ (למשל T146C! בענף K1b2) - כזו לא נספרת ב"חסרות" של הציון
        best_minus = sum(1 for n, m, mark in path_marks(mtree, sample, best_idx) if mark == "-")
        competitors = []
        for c in close:
            split = lowest_common_ancestor(mtree, [best_idx, c])
            marks = [(n, mark) for n, m, mark in path_marks(mtree, sample, c)]
            plus_below = any(mark == "+" and mtree.depth[n] > mtree.depth[split] for n, mark in marks)
            minus_all = sum(1 for n, mark in marks if mark == "-")
            if plus_below and minus_all <= best_minus:
                competitors.append(c)
        close = [best_idx] + competitors
        safe = lowest_common_ancestor(mtree, close)
        # המתחרים העיקריים להצגה: הגבוהים ביותר בכל קו (בלי תתי-ענפים שלהם)
        comp_set = set(competitors)
        top_comp = [c for c in competitors if not (set(mtree.path(c)[:-1]) & comp_set)]
        out.safe = {"idx": safe, "name": mtree.names[safe], "n_candidates": len(close),
                    "competitors": [mtree.names[c] for c in top_comp]}
        out.safe.update(estimate_best_probability(mtree, sample, best_idx, top_comp, safe))
    return out


def safe_text(results):
    if not results or not results.safe:
        return ""
    sf = results.safe
    if sf["n_candidates"] <= 1:
        return T(f"Confirmed branch (safe): {sf['name']}   - no other branch fits the data as well",
                 f"ענף ודאי: {sf['name']}   - אין ענף אחר שמתאים לנתונים באותה מידה")
    return T(f"Confirmed branch (safe): {sf['name']}   - the common ancestor of all {sf['n_candidates']} branches "
             f"that fit the data as well as the best branch",
             f"ענף ודאי: {sf['name']}   - האב המשותף של כל {sf['n_candidates']} הענפים "
             f"שמתאימים לנתונים כמו הענף הטוב ביותר")


def node_details(mtree, sample, idx):
    """פירוט המוטציות במסלול מהשורש עד הצומת, וכן מוטציות חסרות ומוטציות נוספות (פרטיות)"""
    rcrs = sample.rcrs
    lines = []
    sample_ins = set(sample.insertions)
    sample_dels = set(sample.deletions())
    n_plus = n_minus = n_q = 0
    path = mtree.path(idx)
    # המיקום האחרון במסלול שבו כל מיקום עובר מוטציה. מוטציה שמתבטלת בהמשך המסלול מסומנת r ולא נבדקת
    last_change = {}
    for k, n in enumerate(path):
        for m in mtree.muts[n]:
            if m.kind == "sub":
                last_change[m.pos] = k
    for k, n in enumerate(path):
        if n == 0:
            continue  # השורש - כל העץ שייך אליו
        items = []
        for m in mtree.muts[n]:
            if m.kind == "sub":
                a = sample.allele(m.pos)
                if last_change.get(m.pos, k) > k:
                    mark = "r"
                elif a is None or m.pos in IGNORED_POSITIONS:
                    mark = "?"; n_q += 1
                    if m.pos in sample.uncertain:
                        ub, uq, _w, _l = max(sample.uncertain[m.pos], key=lambda x: x[1])
                        mark = f"?{{{T('weak', 'חלש')}: {ub} q{uq}}}"
                elif a == m.der:
                    mark = "+"; n_plus += 1
                else:
                    mark = "-"; n_minus += 1
                    if a != "-":
                        mark += f"({a})"
                qtxt = ""
                if m.pos in sample.base_quality and mark[0] in "+-":
                    qq = sample.base_quality[m.pos]
                    qtxt = f"[q{qq}]" if qq >= 30 else f"[q{qq} {T('weak', 'חלש')}]"  # הסבר על q בשורת המקרא
                items.append(f"{mark}{m.raw}{qtxt}")
            elif m.kind == "ins":
                items.append(("+" if (m.pos, m.der) in sample_ins else "~") + m.raw)
            elif m.kind == "del":
                items.append(("+" if (m.pos, len(m.anc)) in sample_dels else "~") + m.raw)
            else:
                items.append("~" + m.raw)
        lines.append(f"{mtree.names[n]:<16} " + ", ".join(items))

    # מוטציות מגדירות במסלול שנמצאות במיקום עם פסגה כפולה (סנגר) או הטרופלסמיה (BAM) - חשוב להבליט
    mixed_here = dict(sample.mixed_positions)
    for p, c in sample.heteroplasmies:
        mixed_here.setdefault(p, None)
    mixed_def = []
    for n in path[1:]:
        for m in mtree.muts[n]:
            if m.kind == "sub" and m.pos in mixed_here and last_change.get(m.pos) is not None:
                info = mixed_here[m.pos]
                extra_txt = f" ({info[0]}/{info[1]} {round(100 * info[2])}%)" if info else ""
                mixed_def.append(f"{mtree.names[n]}:{m.raw}{extra_txt}")

    expected = mtree.expected_state(idx, rcrs)
    sample_diff = sample.substitutions()
    missing = sorted(p for p, b in expected.items()
                     if p not in IGNORED_POSITIONS and sample.covered(p) and sample.allele(p) != b)
    extra = sorted(p for p, b in sample_diff.items() if expected.get(p) != b)
    report = [HEAD + T("Branch: ", "הענף: ") + mtree.names[idx],
              T("Path from the root of the tree: ", "המסלול משורש העץ: ") + " > ".join(mtree.names[n] for n in mtree.path(idx)),
              "",
              HEAD + T("Mutations along the path (from the root to the branch)", "המוטציות לאורך המסלול (משורש העץ עד הענף)"),
              T(f"Found {n_plus}, not found {n_minus}, not tested {n_q}",
                f"נמצאו {n_plus}, לא נמצאו {n_minus}, לא נבדקו {n_q}"),
              T("Legend: + found   - not found   ? not tested   r = changes again later on the path   ~ = insertion / deletion (not scored)",
                "מקרא: + נמצאה   - לא נמצאה   ? לא נבדקה   r = משתנה שוב בהמשך המסלול   ~ = הכנסה / השמטה (לא נספרת)"),
              T("[q..] = quality of the base: 20 = 1% chance of error, 30 = 0.1%, 40 = 0.01%. Under 30 it is marked weak.",
                "[q..] = איכות הבסיס: 20 = סיכוי של 1% לטעות, 30 = 0.1%, 40 = 0.01%. מתחת ל-30 מסומן חלש."), ""]
    report += lines
    report.append("")
    report.append(HEAD + T("Compared with this branch", "בהשוואה לענף הזה"))
    report.append(T("Expected but not found (in covered positions): ", "צפויות ולא נמצאו (במיקומים שנבדקו): ") +
                  (", ".join(f"{rcrs[p - 1]}{p}{expected[p]}({T('sample', 'בדגימה')}:{sample.allele(p)})" for p in missing)
                   or T("none", "אין")))
    extra_txt = []
    for p in extra:
        occ = mtree.occurrences.get(p, 0)
        tag = "" if occ == 0 else T(f"[x{occ} in tree]", f"[x{occ} בעץ]")
        extra_txt.append(f"{rcrs[p - 1]}{p}{sample_diff[p]}{tag}")
    report.append(T("Extra mutations in the sample (private / not on this path): ",
                    "מוטציות נוספות בדגימה (פרטיות / לא במסלול הזה): ") + (", ".join(extra_txt) or T("none", "אין")))
    if sample.base_quality:
        support = [(sample.base_quality[m.pos], m.raw, mtree.names[n]) for k, n in enumerate(path) if n
                   for m in mtree.muts[n] if m.kind == "sub" and m.pos in sample.base_quality
                   and last_change.get(m.pos, k) <= k and sample.allele(m.pos) == m.der]
        if support:
            low = sorted(support)[:3]
            report.append(T("Quality of the supporting bases: lowest ", "איכות הבסיסים התומכים - הנמוכים ביותר: ")
                          + ", ".join(f"{raw} ({nm}) q{q}" for q, raw, nm in low) +
                          T("   (q20 = 1% error, q30 = 0.1%, q40 = 0.01%)", "   (q20 = 1% טעות, q30 = 0.1%, q40 = 0.01%)"))
    if mixed_def:
        report.append(T("!!! ATTENTION - defining mutations of this path in positions with two peaks / heteroplasmy: ",
                        "!!! שים לב - מוטציות מגדירות של המסלול הזה במיקומים עם שתי פסגות / הטרופלסמיה: ") +
                      ", ".join(mixed_def) + T("  - check these positions in the chromatogram / reads",
                                               "  - כדאי לבדוק את המיקומים האלה בכרומטוגרמה / בקריאות"))
    if sample.insertions or sample.deletions():
        report.append(T("Sample indels: ", "הכנסות / השמטות בדגימה: ") + " ".join(x for x in sample.mutation_list() if "." in x or x.endswith("d")))
    return "\n".join(report)


def position_details(mtree, sample, pos):
    """מידע על מיקום גנומי: הבסיס ב rCRS, אצל הדגימה, ובאילו ענפים בעץ יש בו מוטציה"""
    rcrs = sample.rcrs if sample else None
    out = [T(f"Position {pos}", f"מיקום {pos}") + (f": rCRS = {rcrs[pos - 1]}" if rcrs else "")]
    if sample:
        a = sample.allele(pos)
        out.append(T("Sample: ", "בדגימה: ") + (a if a else T("no coverage", "לא נבדק")))
        if sample.counts and pos in sample.counts:
            c = sample.counts[pos]
            out.append(T("Reads: ", "קריאות: ") + "  ".join(f"{l}={n}" for l, n in zip("ACGT-", c) if n))
    nodes = mtree.nodes_with_position(pos)
    out.append(T(f"Branches with a mutation in this position ({len(nodes)}):", f"ענפים עם מוטציה במיקום הזה ({len(nodes)}):"))
    out += [f"  {name}: {raw}" for name, raw in nodes[:300]]
    if len(nodes) > 300:
        out.append(T(f"  ... and {len(nodes) - 300} more", f"  ... ועוד {len(nodes) - 300}"))
    return "\n".join(out)


def path_marks(mtree, sample, idx):
    """לכל מוטציה במסלול: (צומת, מוטציה, סימן) כאשר הסימן הוא + - ? או r"""
    path = mtree.path(idx)
    last_change = {}
    for k, n in enumerate(path):
        for m in mtree.muts[n]:
            if m.kind == "sub":
                last_change[m.pos] = k
    out = []
    for k, n in enumerate(path):
        if n == 0:
            continue
        for m in mtree.muts[n]:
            if m.kind != "sub":
                continue
            a = sample.allele(m.pos)
            if last_change.get(m.pos, k) > k:
                mark = "r"
            elif a is None or m.pos in IGNORED_POSITIONS:
                mark = "?"
            elif a == m.der:
                mark = "+"
            else:
                mark = "-"
            out.append((n, m, mark))
    return out


# אזורי ה mtDNA (במספור rCRS)
MT_REGIONS = [("HVR1", 16024, 16383), ("HVR2", 57, 372), ("HVR3", 438, 574)]
CONTROL_REGION = (16024, 576)  # אזור הבקרה (הלא מקודד) - עובר את נקודת החיבור 16569->1


def covered_ranges(sample, max_gap=10):
    """
    הטווחים שנקראו בדגימה (מעגלי). חורים קטנים (עד 10 מיקומים, למשל בסיס באיכות נמוכה) לא מפרקים טווח.
    מחזיר רשימה של (התחלה, סוף, מספר מיקומים שלא נקראו בתוך הטווח)
    """
    pos = sorted(p for p in sample.calls)
    if not pos:
        return []
    runs = [[pos[0], pos[0], 0]]
    for p in pos[1:]:
        if p - runs[-1][1] - 1 <= max_gap:
            runs[-1][2] += p - runs[-1][1] - 1
            runs[-1][1] = p
        else:
            runs.append([p, p, 0])
    # טווח שנגמר ב 16569 וטווח שמתחיל ב 1 הם טווח אחד (DNA מעגלי)
    if len(runs) > 1 and runs[0][0] - 1 + 16569 - runs[-1][1] <= max_gap:
        last = runs.pop()
        runs[0] = [last[0], runs[0][1], last[2] + runs[0][2] + runs[0][0] - 1 + 16569 - last[1]]
    return [tuple(r) for r in runs]


def _in_range(p, a, b):
    return a <= p <= b if a <= b else (p >= a or p <= b)


def tested_range_text(sample):
    """שורה אחת ברורה (למסך הראשי): אילו מיקומים ברצף המיטוכונדרי נבדקו בפועל.
    בדיקה של רצף (סנגר, FASTA, טווחים) - הטווחים עצמם, למשל 16024-16383. שבב / קובץ גולמי - מיקומים מפוזרים"""
    n = sample.n_covered()
    if sample.full:
        return T("Tested: the whole mitochondrial sequence (1-16569)", "נבדק: כל הרצף המיטוכונדרי (1-16569)")
    runs = covered_ranges(sample)
    if not runs:
        return T("Tested: no position was read", "נבדק: אף מיקום לא נקרא")
    if len(runs) > 8:
        return T(f"Tested: {n:,} scattered positions - not a continuous stretch (a chip / raw DNA file)",
                 f"נבדקו: {n:,} מיקומים מפוזרים - לא רצף (שבב / קובץ גולמי)")
    if len(runs) == 1 and runs[0][0] == 1 and runs[0][1] == 16569:
        return T("Tested: the whole mitochondrial sequence (1-16569)", "נבדק: כל הרצף המיטוכונדרי (1-16569)")
    parts = []
    for a, b, gap in runs:
        t = str(a) if a == b else f"{a}-{b}"
        if a > b:
            t += T(" (through 16569 to 1)", " (דרך 16569 אל 1)")
        if gap:
            t += T(f" ({gap} not read inside)", f" ({gap} לא נקראו בתוכו)")
        parts.append(t)
    return (T("Tested range: " if len(runs) == 1 else "Tested ranges: ", "טווח שנבדק: " if len(runs) == 1 else "טווחים שנבדקו: ")
            + ",  ".join(parts) + T(f"   ({n:,} positions)", f"   ({n:,} מיקומים)"))


def coverage_text(sample):
    """תיאור ברור של מה שנקרא: טווחים, ואילו אזורים (HVR1/2/3, אזור הבקרה, האזור המקודד) נקראו במלואם או בחלקם"""
    if sample.full:
        return T("The whole mitochondrial DNA (1-16569) is assumed to be known.", "כל הדנ\"א המיטוכונדרי (1-16569) נחשב ידוע.")
    runs = covered_ranges(sample)
    if len(runs) > 8:
        return T(f"{sample.n_covered()} scattered positions were read (not continuous stretches).",
                 f"נקראו {sample.n_covered()} מיקומים מפוזרים (לא רצפים).")
    lines = [T("Positions read (rCRS numbering): ", "מיקומים שנקראו (מספור rCRS): ") + ",  ".join(
        f"{a}-{b}" + (T(" (crosses 16569->1)", " (עובר 16569 אל 1)") if a > b else "")
        + (T(f" [{gap} unread inside]", f" [{gap} לא נקראו בתוכו]") if gap else "") for a, b, gap in runs)]
    covered = set(sample.calls)
    parts = []
    for name, a, b in MT_REGIONS + [("control region (non-coding)", *CONTROL_REGION)]:
        size = (b - a + 1) if a <= b else (16569 - a + 1 + b)
        n = sum(1 for p in covered if _in_range(p, a, b))
        if n == 0:
            state = T("not read", "לא נקרא")
        elif n >= 0.95 * size:
            state = T("read", "נקרא")
        else:
            state = T(f"partly read ({100 * n // size}%)", f"נקרא בחלקו ({100 * n // size}%)")
        name = T(name, {"control region (non-coding)": "אזור הבקרה (לא מקודד)"}.get(name, name))
        parts.append(f"{name} {a}-{b}: {state}")
    coding = sorted(p for p in covered if 577 <= p <= 16023)
    if not coding:
        parts.append(T("coding region 577-16023: not read", "האזור המקודד 577-16023: לא נקרא"))
    else:
        sub = Sample("", "", sample.rcrs)
        sub.calls = {p: "A" for p in coding}
        rr = covered_ranges(sub)
        parts.append(T(f"coding region 577-16023: only {len(coding)} of 15447 positions read",
                       f"האזור המקודד 577-16023: נקראו רק {len(coding)} מתוך 15447 מיקומים") +
                     (" (" + ", ".join(f"{a}-{b}" for a, b, _g in rr) + ")" if len(rr) <= 5 else ""))
    lines += ["  " + x for x in parts]
    return "\n".join(lines)


def uncertain_text(sample):
    """רשימת ההבדלים מ rCRS שנקראו באיכות נמוכה (לא משמשים לחישוב)"""
    items = []
    for p in sorted(sample.uncertain):
        for base, q, why, label in sample.uncertain[p]:
            if base != sample.rcrs[p - 1] and p != 3107:
                items.append(f"{p}{'d' if base == '-' else base} (q{q} = {T('weak', 'חלש')}, {why}, {label})")
    for p, sq, q, why, label in sample.uncertain_ins:
        items.append(f"{p}.1{sq} (q{q}, {why}, {label})")
    return items


def uncertain_relevance(mtree, sample, results):
    """
    בסיסים לא ודאיים שיכולים לשנות את התוצאה: במיקום של מוטציה מגדירה במסלול, או בתת-ענף של התוצאה.
    מחזיר רשימת משפטים
    """
    if not sample.uncertain or not results:
        return []
    best = results[0]["idx"]
    safe = results.safe["idx"] if results.safe else best
    on_path = (set(mtree.path(best)) | set(mtree.path(safe))) - {0}  # בלי שורש העץ
    nodes = list(on_path) + mtree.children[best] + mtree.children[safe]
    supported = {n for n, m, mark in path_marks(mtree, sample, best) if mark == "+"}
    out = []
    seen = set()
    for n in nodes:
        for m in mtree.muts[n]:
            if m.kind != "sub" or m.pos not in sample.uncertain or sample.covered(m.pos):
                continue
            base, q, why, label = max(sample.uncertain[m.pos], key=lambda x: x[1])
            key = (n, m.pos)
            if key in seen:
                continue
            seen.add(key)
            info = T(f"position {m.pos} was read as {base} with weak quality (q{q}, {why})",
                     f"מיקום {m.pos} נקרא {base} באיכות חלשה (q{q}, {why})")
            if n in on_path:
                if base == m.der:
                    if n not in supported:  # רק אם לענף הזה אין תמיכה אחרת
                        out.append(T(f"{info}. If it is right, it supports {mtree.names[n]} ({m.raw}).",
                                     f"{info}. אם הוא נכון, הוא תומך ב-{mtree.names[n]} ({m.raw})."))
                else:
                    out.append(T(f"{info}. If it is right, it does NOT fit {mtree.names[n]}, which needs {m.raw}.",
                                 f"{info}. אם הוא נכון, הוא לא מתאים ל-{mtree.names[n]}, שצריך {m.raw}."))
    # ענפים בתוך הענף הוודאי (בכל עומק) שמוגדרים בבסיס הלא ודאי - "אם הבסיס נכון, אולי אתה שם"
    sub_nodes, stack = [], list(mtree.children[safe])
    while stack and len(sub_nodes) < 20000:
        n = stack.pop()
        sub_nodes.append(n)
        stack += mtree.children[n]
    for p_ in sorted(sample.uncertain):
        if sample.covered(p_):
            continue
        base, q, why, label = max(sample.uncertain[p_], key=lambda x: x[1])
        hits = [f"{mtree.names[n]} ({m.raw})" for n in sub_nodes if n not in on_path for m in mtree.muts[n]
                if m.kind == "sub" and m.pos == p_ and m.der == base]
        if hits:
            more = T(f" and {len(hits) - 4} more", f" ועוד {len(hits) - 4}") if len(hits) > 4 else ""
            out.append(T(f"position {p_} was read as {base} with weak quality (q{q}, {why}). "
                         f"If it is right, you may belong to: {', '.join(hits[:4])}{more}.",
                         f"מיקום {p_} נקרא {base} באיכות חלשה (q{q}, {why}). "
                         f"אם הוא נכון, ייתכן שאתה שייך ל: {', '.join(hits[:4])}{more}."))
    return out


######################################################################################################
                    # קבוצות "אמותינו": קבוצות יהודיות של דנ"א מיטוכונדריאלי (MB) מאתר jewishdna.net
######################################################################################################
# לכל קבוצה: שם הקבוצה, ההפלוגרופ כפי שכתוב באתר, הענף המתאים בעץ של YFull, ומוטציות שהאתר מציין לקבוצה.
# את הקובץ אפשר לערוך: אם יש בתיקיית הנתונים של התוכנה קובץ mtda_mb_groups.csv משתמשים בו במקום ברשימה המובנית
# בעמודת markers: מוטציה שיש לחברי הקבוצה (T58C), או מוטציה שאין להם (no:T16519C)
# persons = מספר האנשים בקבוצה היהודית. ftdna = מספר האנשים בענף ב FTDNA (סכום 15 המדינות הראשונות). age = הערכת גיל מהאתר
# ענף שבו רוב מוחלט (80% לפחות, ולפחות 10 אנשים בענף) שייכים לקבוצה היהודית נחשב "ענף יהודי מאומת"
MB_VERIFIED_RATIO = 0.8
MB_MIN_FTDNA = 10
MB_GROUPS_FILE = "mb_groups.csv"
REPORT_GROUPS = True  # הדוח המלא כולל את הקבוצות היהודיות (בממשק - False)
MB_GROUPS_URL = "https://jewishdna.net/Mtdna.html"
# רשימת קבוצות אמותינו נמצאת בקובץ required_files/mb_groups.csv (מקור אחד; מתעדכן גם דרך "בדיקת עדכונים").
# המשתמש לא עורך אותה: קובץ ישן mtda_mb_groups.csv בתיקיית הנתונים כבר לא נקרא


def mb_groups_path():
    """הקובץ של קבוצות אמותינו שבשימוש: קודם עדכון שהורד (בתיקיית הנתונים), אחר כך הקובץ שמצורף לתוכנה"""
    for d in (mtda_dir_path, resource_path(""), resource_path("required_files"), find_required_files_dir() or "",
              os.path.join(os.path.dirname(os.path.abspath(__file__)), "required_files")):
        if d and os.path.exists(os.path.join(d, MB_GROUPS_FILE)):
            return os.path.join(d, MB_GROUPS_FILE)
    return None


def load_mb_groups():
    """טוען את קבוצות אמותינו. מחזיר רשימה של מילונים"""
    text = ""
    path = mb_groups_path()
    if path:
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                text = f.read()
        except Exception:
            pass
    import csv
    rows = []
    for row in csv.DictReader(io.StringIO(text), delimiter=";"):
        if row.get("group") and row.get("yfull"):
            rows.append({k: (v or "").strip() for k, v in row.items() if k})
    return rows


def _marker_status(sample, token):
    """מצב של מוטציה בכתיב A123G בדגימה: + / - / ? (או None אם הכתיב לא מובן)"""
    mm = re.fullmatch(r"!*([ACGT])(\d+)([ACGT])!*", token)
    if not mm:
        return None
    pos, der = int(mm.group(2)), mm.group(3)
    if not 1 <= pos <= 16569:
        return None
    a = sample.allele(pos)
    if a is None:
        return "?"
    if a == der:
        return "+"
    return "+" if _shifted_in_run(sample, pos, der) else "-"


def _shifted_in_run(sample, pos, der):
    """
    אותו רצף בכתיב אחר: הוספה של הבסיס der בתוך רצף של בסיסים זהים (למשל 57.1C בתוך TTTT של 57-60)
    שווה להחלפה של אחד מהם (T58C) + הוספה של הבסיס המקורי בסוף הרצף (60.1T). האתרים כותבים לפעמים רק את T58C
    """
    rc = sample.rcrs
    x = rc[pos - 1]
    a0 = pos
    while a0 > 1 and rc[a0 - 2] == x:
        a0 -= 1
    b0 = pos
    while b0 < 16569 and rc[b0] == x:
        b0 += 1
    if any(sample.allele(q) != x for q in range(a0, b0 + 1)):
        return False  # ברצף עצמו יש שינוי אחר - לא אותו מקרה
    return any(a0 - 1 <= q <= b0 and der in bases for q, bases in sample.insertions)


def mb_group_community(g):
    """איזו קהילה: אשכנזים (MB-001 עד MB-196) או קהילה אחרת (לפי ההערה באתר)"""
    num = int(re.sub(r"\D", "", g["group"]) or 0)
    notes = g.get("notes", "")
    if num < 300:
        if "non-Ashkenazi" in notes:
            return "Ashkenazi (non-Ashkenazi Jews were also found with these mutations)"
        return "Ashkenazi"
    m = re.match(r"(.*?Jews)", notes)
    return f"non-Ashkenazi: {m.group(1)}" if m else "non-Ashkenazi"


def mb_group_kind(g):
    """
    סוג הקבוצה: verified = ענף יהודי מאומת (רוב מוחלט בענף שייכים לקבוצה היהודית),
    mixed = ענף שידוע שיש בו יהודים אשכנזים אבל גם לא יהודים, few = מעט מדי נתונים,
    community = קבוצה של קהילה לא אשכנזית (אין נתונים על החלק שלה בענף).
    מחזיר (סוג, טקסט של החלק)
    """
    try:
        persons, ftdna = int(g.get("persons") or 0), int(g.get("ftdna") or 0)
    except ValueError:
        persons, ftdna = 0, 0
    num = int(re.sub(r"\D", "", g["group"]) or 0)
    if num >= 300:
        return "community", ""
    if ftdna < MB_MIN_FTDNA:
        return "few", f"{persons} Jewish testers, {ftdna} in the FTDNA branch"
    share = f"{min(persons, ftdna)} of the {ftdna} testers in this FTDNA branch ({min(100, round(100 * persons / ftdna))}%) are in the Jewish group"
    return ("verified" if persons / ftdna >= MB_VERIFIED_RATIO else "mixed"), share


def evaluate_mb_groups(mtree, sample, results):
    """
    לכל קבוצת אמותינו שקשורה לענף הוודאי של הנבדק: האם הנבדק בתוכה, מעליה (אפשרי) או שהוא בוודאות לא בה.
    - בתוך: הענף של הקבוצה בעץ YFull הוא הענף הוודאי של הנבדק או ענף שמעליו
    - מעל (אפשרי): הענף של הקבוצה נמצא מתחת לענף הוודאי, ואין אף מוטציה סותרת בדרך אליו
    - לא: יש מוטציה מגדירה בדרך לענף של הקבוצה שנקראה אצל הנבדק והיא לא קיימת אצלו
    המוטציות שהאתר מציין לקבוצה מוצגות בנפרד (הן לא תמיד מדויקות), ואם חסרה כזו - זה מצוין
    """
    if not results:
        return {"inside": [], "possible": [], "excluded": []}
    safe = results.safe["idx"] if results.safe else results[0]["idx"]
    safe_path = set(mtree.path(safe))
    out = {"inside": [], "possible": [], "excluded": []}
    for g in load_mb_groups():
        gi = mtree.find(g["yfull"])
        if gi is None:
            continue
        gpath = mtree.path(gi)
        site = []
        for tok in g.get("markers", "").replace("+", " ").replace(",", " ").split():
            if tok.lower().startswith("no:"):  # מוטציה שאין לחברי הקבוצה (למשל no:T16519C)
                st = _marker_status(sample, tok[3:])
                if st:
                    site.append((tok, {"+": "-", "-": "+", "?": "?"}[st]))
                continue
            st = _marker_status(sample, tok)
            if st:
                site.append((tok, st))
        item = {"group": g["group"], "haplogroup": g["haplogroup"], "node": mtree.names[gi], "idx": gi,
                "notes": g.get("notes", ""), "site": site, "plus": [], "minus": [], "untested": []}
        item["kind"], item["share"] = mb_group_kind(g)
        item["persons"], item["ftdna"] = g.get("persons", ""), g.get("ftdna", "")
        item["community"] = mb_group_community(g)
        if gi in safe_path:
            rel = "inside"
        elif safe in gpath:
            rel = "below"
            below = set(gpath[gpath.index(safe) + 1:])
            for n, m, mark in path_marks(mtree, sample, gi):
                if n not in below:
                    continue
                label = f"{m.raw} ({mtree.names[n]})"
                if mark == "+":
                    item["plus"].append(label)
                elif mark == "-":
                    # גם מיקום "חם" (שחוזר הרבה בעץ) נחשב סותר, אבל מסומן בכוכבית - כי שם חזרה לאחור אפשרית
                    item["minus"].append(label + ("*" if mtree.occurrences.get(m.pos, 0) >= 20 else ""))
                elif mark == "?":
                    item["untested"].append(label)
        else:
            continue
        site_minus = [t for t, st in site if st == "-"]
        if rel == "inside":
            if site_minus:
                # הנבדק בתוך הענף של הקבוצה בעץ, אבל חסרות לו המוטציות שהאתר מציין לקבוצה עצמה
                item["reason"] = "missing the markers that jewishdna.net lists for this group: " + ", ".join(site_minus)
                out["excluded"].append(item)
            else:
                out["inside"].append(item)
        elif item["minus"]:
            item["reason"] = "you do not have " + ", ".join(item["minus"][:3])
            out["excluded"].append(item)
        else:
            out["possible"].append(item)
    return out


def _age_text(mtree, idx):
    ex = mtree.extra[idx] if idx < len(mtree.extra) else {}
    if ex.get("tmrca"):
        return f"YFull: common ancestor of this branch ~{ex['tmrca']} years ago"
    if ex.get("formed"):
        return f"YFull: branch formed ~{ex['formed']} years ago"
    return ""


def community_hints(mtree, sample, results):
    """
    כשהענף העמוק אינו ודאי ויש ענפים מתחרים: אם רק אחד מהם הוא קבוצה יהודית ידועה של קהילה מסויימת,
    אז אצל נבדק שמוצאו האימהי מאותה קהילה ידוע בוודאות - כמעט בטוח שהוא בענף הזה.
    מחזיר רשימה של משפטים
    """
    if not results or not results.safe or results[0]["idx"] == results.safe["idx"]:
        return []
    safe = results.safe["idx"]
    cands = [results[0]["name"]] + list(results.safe.get("competitors", []))
    cand_idx = [mtree.find(c) for c in cands if mtree.find(c) is not None]
    groups = []
    for g in load_mb_groups():
        gi = mtree.find(g["yfull"])
        if gi is None or mtree.depth[gi] <= mtree.depth[safe]:
            continue  # קבוצה שמעל הענף הוודאי שייכת לכל המועמדים באותה מידה
        if any(_marker_status(sample, tok) == "-" for tok in g.get("markers", "").split() if not tok.lower().startswith("no:")):
            continue
        kind, share = mb_group_kind(g)
        comm = mb_group_community(g)
        comm = "Ashkenazi" if comm.startswith("Ashkenazi") else comm.replace("non-Ashkenazi: ", "")
        groups.append((gi, g, kind, share, comm))
    rank = {"verified": 3, "community": 2, "mixed": 1, "few": 0}
    # לכל קהילה ולכל מועמד: הקבוצה החזקה ביותר שמכילה רק אותו (קבוצה שמכילה כמה מועמדים לא מבדילה ביניהם)
    by_comm = {}
    for gi, g, kind, share, comm in groups:
        inside = [c for c in cand_idx if gi in set(mtree.path(c))]
        if len(inside) != 1:
            continue
        c = inside[0]
        cur = by_comm.setdefault(comm, {}).get(c)
        if cur is None or rank[kind] > rank[cur[1]]:
            by_comm[comm][c] = (g, kind, share)
    out = []
    for comm, hits in by_comm.items():
        strong = [c for c, (g, kind, share) in hits.items() if kind in ("verified", "community")]
        if len(strong) > 1:
            out.append(T(f"Even if the maternal line is known to be {comm} Jewish, this does not decide between "
                         f"{', '.join(mtree.names[c] for c in strong)}.",
                         f"גם אם ידוע שהקו האימהי הוא יהודי {_comm_he(comm)}, זה לא מכריע בין "
                         f"{', '.join(mtree.names[c] for c in strong)}."))
            continue
        if len(strong) != 1:
            continue  # רק קבוצות מעורבות - זה לא מכריע
        c = strong[0]
        g, kind, share = hits[c]
        strength = T("almost certainly", "כמעט בוודאות") if kind == "verified" else T("very probably", "כנראה מאוד")
        # האחוז שייך לקבוצה כולה (הענף של הקבוצה ב FTDNA), לא לתת-הענף המסויים - ולכן כותבים את שם הקבוצה
        weak = [T(f"{mtree.names[o]} is inside {hits[o][0]['group']} ({hits[o][0]['haplogroup']}), "
                  f"{hits[o][2].split('(')[1].split(')')[0]} Jewish",
                  f"{mtree.names[o]} נמצא בתוך {hits[o][0]['group']} ({hits[o][0]['haplogroup']}), "
                  f"{hits[o][2].split('(')[1].split(')')[0]} יהודים") if "(" in hits[o][2] else mtree.names[o]
                for o in hits if o != c]
        others = [n for n in cands if mtree.find(n) != c]
        pct = share.split("(")[1].split(")")[0] if "(" in share else ""
        txt = T(f"If the maternal line is known to be {comm} Jewish: {mtree.names[c]} is {strength} right "
                f"({g['group']}{', ' + pct + ' Jewish' if pct else ''})",
                f"אם ידוע שהקו האימהי הוא יהודי {_comm_he(comm)}: {mtree.names[c]} {strength} נכון "
                f"({g['group']}{', ' + pct + ' יהודים' if pct else ''})")
        txt += (T("; the alternatives are mostly non-Jewish (", ". האפשרויות האחרות הן בעיקר לא יהודיות (") + "; ".join(weak) + ")." if weak
                else T("; the alternatives are not known Jewish groups.", ". האפשרויות האחרות אינן קבוצות יהודיות ידועות."))
        out.append(txt)
    return out


def _comm_he(comm):
    if LANG != "he":
        return comm
    return {"Ashkenazi": "אשכנזי", "Sephardi": "ספרדי"}.get(comm, comm)


def _mb_kind_text(kind):
    return {"verified": T("verified", "מאומתת"), "mixed": T("mixed", "מעורבת"), "few": T("little data", "מעט נתונים"),
            "community": T("Jewish group", "קבוצה יהודית")}[kind]


def mb_groups_segments(mtree, sample, results, full=False):
    """קטע קבוצות אמותינו - קצר. full = כולל כל הפרטים (ללשונית הפירוט ולדוח)"""
    seg = []
    add = lambda text="", tag="": seg.append((text + "\n", tag))
    ev = evaluate_mb_groups(mtree, sample, results)
    add(T("Jewish maternal groups (jewishdna.net):", "קבוצות אמותינו (jewishdna.net):"), "head")
    if not (ev["inside"] or ev["possible"] or ev["excluded"]):
        add(T("  Not in or above any listed group (the list is mainly Ashkenazi - this does not rule out Jewish ancestry).",
              "  לא בתוך ולא מעל אף קבוצה ברשימה (הרשימה בעיקר אשכנזית - זה לא שולל מוצא יהודי)."))
        return seg
    pct = lambda it: it["share"].split("(")[1].split(")")[0] if "(" in it.get("share", "") else ""
    comm = lambda it: _comm_he("Ashkenazi" if it["community"].startswith("Ashkenazi") else it["community"].replace("non-Ashkenazi: ", ""))
    order = {"verified": 0, "community": 1, "mixed": 2, "few": 3}
    inside = sorted(ev["inside"], key=lambda x: (order[x["kind"]], -mtree.depth[x["idx"]]))
    if inside and not full:
        deepest_other = max((x for x in inside if x["kind"] != "verified"), key=lambda x: mtree.depth[x["idx"]], default=None)
        has_verified = any(x["kind"] == "verified" for x in inside)
        inside = [x for x in inside if x["kind"] == "verified" or (x is deepest_other and not has_verified)]
    for it in inside:
        name = f"{it['group']} ({it['haplogroup']})"
        site_q = [t for t, st in it["site"] if st == "?"]
        extra = T(f" Group markers not tested: {', '.join(site_q)}.", f" סמני קבוצה שלא נבדקו: {', '.join(site_q)}.") if site_q else ""
        ex_ = mtree.extra[it["idx"]] if it["idx"] < len(mtree.extra) else {}
        age = (T(f"common ancestor ~{ex_['tmrca']} years ago", f"אם משותפת לפני כ-{ex_['tmrca']} שנה") if ex_.get("tmrca") else
               T(f"branch formed ~{ex_['formed']} years ago", f"הענף נוצר לפני כ-{ex_['formed']} שנה") if ex_.get("formed") else "")
        age = f" ({age})" if age else ""
        if it["kind"] == "verified":
            add(T(f"  IN A VERIFIED JEWISH BRANCH: {name} - {comm(it)}, {pct(it)} Jewish{age}.{extra}",
                  f"  בענף יהודי מאומת: {name} - {comm(it)}, {pct(it)} יהודים{age}.{extra}"), "good_b")
        elif it["kind"] == "community":
            add(T(f"  In {name} - {comm(it)} (no data on non-Jews in this branch){age}.{extra}",
                  f"  בתוך {name} - {comm(it)} (אין נתונים על לא-יהודים בענף){age}.{extra}"), "caution_b")
        elif it["kind"] == "mixed":
            add(T(f"  In {name} - {comm(it)}, but a mixed branch ({pct(it)} Jewish): not proof of Jewish maternal ancestry{age}.{extra}",
                  f"  בתוך {name} - {comm(it)}, אבל ענף מעורב ({pct(it)} יהודים): לא הוכחה למוצא אימהי יהודי{age}.{extra}"),
                "caution_b")
        else:
            add(T(f"  In {name} - too little data about this group.{extra}", f"  בתוך {name} - מעט מדי נתונים על הקבוצה.{extra}"), "caution_b")
        if full:
            add(f"      {it['share'] or ''}  Group page: {MB_GROUPS_URL} (look for {it['group']})")
    if ev["possible"]:
        verified = [it for it in ev["possible"] if it["kind"] == "verified"]
        best_path = set(mtree.path(results[0]["idx"])) if results else set()
        sf = results.safe or {}
        if len(ev["possible"]) <= 6 or full:
            # קודם הקבוצות שהענף העמוק (הסביר) נמצא בתוכן
            likely_in = [it for it in ev["possible"] if it["idx"] in best_path and sf.get("level") == "very likely"]
            for it in likely_in:
                kind = _mb_kind_text(it["kind"])
                add(T(f"  Very likely IN: {it['group']} ({it['haplogroup']}) - {kind}, {comm(it)}"
                      f"{', ' + pct(it) + ' Jewish' if pct(it) else ''} ({percent_text(sf.get('p_best', 0))}).",
                      f"  סביר מאוד שבתוך: {it['group']} ({it['haplogroup']}) - {kind}, {comm(it)}"
                      f"{', ' + pct(it) + ' יהודים' if pct(it) else ''} ({percent_text(sf.get('p_best', 0))})."), "hint")
            rest = [it for it in ev["possible"] if it not in likely_in]
            if likely_in and rest and not full:  # כשיש קבוצה סבירה מאוד - שאר האפשרויות בשורה אחת קצרה
                add(T("  Less likely: ", "  פחות סביר: ") + ", ".join(f"{it['group']} ({it['haplogroup']})" for it in rest) + ".", "caution")
                rest = []
            for it in rest:
                kind = _mb_kind_text(it["kind"])
                need = ", ".join(m.split(" ")[0] for m in it["untested"][:5])
                add(T(f"  Possible (you are above it): {it['group']} ({it['haplogroup']}) - {kind}, {comm(it)}.",
                      f"  אפשרי (אתה מעליה): {it['group']} ({it['haplogroup']}) - {kind}, {comm(it)}.")
                    + (T(f" To confirm, test: {need}", f" כדי לאשר, צריך לבדוק: {need}") if need else ""), "maybe")
                site_minus = [t for t, st in it["site"] if st == "-"]
                if site_minus:
                    add(T(f"      The site lists {', '.join(site_minus)} for it - you lack it (site data is not always accurate).",
                          f"      האתר מציין לה {', '.join(site_minus)} - אין לך את זה (הנתונים באתר לא תמיד מדויקים)."), "caution")
        else:
            add(T(f"  Possible: {len(ev['possible'])} groups below your branch ({len(verified)} verified) - the test cannot tell "
                  f"(list in 'Details').",
                  f"  אפשרי: {len(ev['possible'])} קבוצות מתחת לענף שלך ({len(verified)} מאומתות) - הבדיקה לא יכולה להכריע "
                  f"(רשימה ב'פירוט')."), "maybe")
    if ev["excluded"]:
        if full or len(ev["excluded"]) <= 6:
            for it in ev["excluded"]:
                reason = it["reason"].replace("you do not have ", "no ").replace(
                    "missing the markers that jewishdna.net lists for this group: ", "no group marker ")
                if LANG == "he":
                    reason = reason.replace("no group marker ", "אין סמן קבוצה ").replace("no ", "אין ")
                add(T(f"  Not: {it['group']} ({it['haplogroup']}) - {reason}", f"  לא: {it['group']} ({it['haplogroup']}) - {reason}"))
            if any("*" in it.get("reason", "") for it in ev["excluded"]):
                add(T("      * a recurrent mutation - a small chance of a back-mutation.",
                      "      * מוטציה שחוזרת בעץ - יש סיכוי קטן שהיא חזרה לאחור."))
        else:
            add(T(f"  Not: {len(ev['excluded'])} other groups under your branch (reasons in 'Details').",
                  f"  לא: {len(ev['excluded'])} קבוצות אחרות מתחת לענף שלך (הסיבות ב'פירוט')."))
    add(T("  Mainly Ashkenazi groups. Only a branch where almost all are Jewish indicates Jewish maternal ancestry. "
          "Source: jewishdna.net.",
          "  בעיקר קבוצות אשכנזיות. רק ענף שכמעט כולו יהודים מעיד על מוצא אימהי יהודי. "
          "מקור: jewishdna.net."))
    return seg


def _mb_numbers(it):
    """"9 מתוך 259 שנבדקו (3%)" - או ריק"""
    try:
        persons, ftdna = int(it.get("persons") or 0), int(it.get("ftdna") or 0)
    except ValueError:
        return ""
    if not ftdna:
        return ""
    persons = min(persons, ftdna)
    pct = min(100, round(100 * persons / ftdna))
    return T(f"{persons} of {ftdna} testers in the branch ({pct}%)", f"{persons} מתוך {ftdna} שנבדקו בענף ({pct}%)")


def _mb_group_line(mtree, it):
    """שורה אחת לקבוצה: שם · ענף - סוג, עדה, מספרים, גיל"""
    parts = [_mb_kind_text(it["kind"])]
    if it.get("community") and it["kind"] != "few":
        parts.append(_comm_he("Ashkenazi" if it["community"].startswith("Ashkenazi") else it["community"].replace("non-Ashkenazi: ", "")))
    nums = _mb_numbers(it)
    if nums and it["kind"] != "community":
        parts.append(nums)
    ex_ = mtree.extra[it["idx"]] if it["idx"] < len(mtree.extra) else {}
    if ex_.get("tmrca"):
        parts.append(T(f"common ancestor ~{ex_['tmrca']} years ago", f"אם משותפת לפני כ-{ex_['tmrca']} שנה"))
    return f"• {it['group']} · {it['haplogroup']} – " + ", ".join(parts)


def mb_groups_details(mtree, sample, results):
    """הפרטים למומחים, מסודרים: אתה בתוך / אפשרי (מתחתיך) / לא / הערות"""
    ev = evaluate_mb_groups(mtree, sample, results)
    depth = lambda it: mtree.depth[it["idx"]]
    out = []
    if ev["inside"]:
        out.append(T("You are inside (from the broadest to the narrowest):", "אתה בתוך (מהרחבה לצרה):"))
        for it in sorted(ev["inside"], key=depth):
            line = _mb_group_line(mtree, it)
            site_q = [t for t, st in it["site"] if st == "?"]
            if site_q:
                line += T(f". Group marker(s) not tested in your file: {', '.join(site_q)}",
                          f". סמן הקבוצה {site_q[0]} לא נבדק בקובץ שלך" if len(site_q) == 1 else
                          f". סמני הקבוצה {', '.join(site_q)} לא נבדקו בקובץ שלך")
            out.append(line)
    if ev["possible"]:
        safe = results.safe["idx"] if results.safe else results[0]["idx"]
        out += ["", T("Possible (below your branch - your file does not reach):", "אפשרי (מתחתיך – הקובץ לא מגיע):")]
        for it in sorted(ev["possible"], key=depth):
            steps = depth(it) - mtree.depth[safe]
            line = _mb_group_line(mtree, it)
            line += T(f". {steps} step(s) below your branch", f". {'צעד אחד' if steps == 1 else f'{steps} צעדים'} מתחת לענף שלך")
            need = ", ".join(m.split(" ")[0] for m in it["untested"][:5])
            if need:
                line += T(f". To know, test: {need}", f". כדי לדעת צריך: {need}")
            out.append(line)
    if ev["excluded"]:
        # הקרובות לענף שלך קודם (נפרדות ממנו הכי נמוך בעץ); הרחוקות - רק מספר
        my_path = mtree.path(results.safe["idx"] if results.safe else results[0]["idx"])
        mine = set(my_path)
        near = lambda it: max((mtree.depth[n] for n in mtree.path(it["idx"]) if n in mine), default=0)
        excluded = sorted(ev["excluded"], key=near, reverse=True)
        shown, rest = excluded[:5], excluded[5:]
        out += ["", T("Not (the closest to your branch):", "לא (הקרובות לענף שלך):")]
        for it in shown:
            reason = it["reason"].replace("you do not have ", T("you do not have ", "אין לך את ")).replace(
                "missing the markers that jewishdna.net lists for this group: ", T("no group marker ", "אין לך את סמן הקבוצה "))
            out.append(f"• {it['group']} · {it['haplogroup']} – {reason}")
        if rest:
            out.append(T(f"• and {len(rest)} more groups in other branches of the tree", f"• ועוד {len(rest)} קבוצות בענפים אחרים של העץ"))
    notes = []
    if any(st == "-" for it in ev["possible"] for _, st in it["site"]):
        notes.append(T("The site lists markers you lack for some possible groups (site data is not always accurate).",
                       "האתר מציין לחלק מהקבוצות האפשריות סמנים שאין לך (הנתונים באתר לא תמיד מדויקים)."))
    if any("*" in it.get("reason", "") for it in ev["excluded"]):
        notes.append(T("* a position that recurs often in the tree - a back-mutation there is possible.",
                       "* מיקום שחוזר הרבה בעץ – ייתכן שם שינוי חוזר, ולכן השלילה פחות ודאית."))
    notes.append(T("The list is mainly Ashkenazi. Source: jewishdna.net.", "הרשימה בעיקר אשכנזית. מקור: jewishdna.net."))
    out += ["", T("Notes:", "הערות:")] + ["• " + n for n in notes]
    return "\n".join(out).strip("\n")


MB_TOO_PARTIAL = ("This test is too partial to tell", "הבדיקה הזו חלקית מדי כדי לדעת")


def mb_groups_window(mtree, sample, results):
    """התשובה של הקו האימהי: (מצב, כותרת, מה זה אומר, פרטים למומחים) - באותו מבנה כמו בקו האבהי"""
    safe = (results.safe or results[0])
    technical = mb_groups_details(mtree, sample, results)
    if too_broad(mtree, safe["idx"]) and not (sample.full or sample.source == "bam"):
        return ("unknown", T(*MB_TOO_PARTIAL),
                T("The test covers too little of the mitochondrial DNA to reach the branches of the Jewish groups. "
                  "A full mtDNA test can answer this.",
                  "הבדיקה מכסה מעט מדי מהדנ״א המיטוכונדריאלי, ולכן לא מגיעה לענפים של הקבוצות היהודיות. "
                  "בדיקת mtDNA מלאה יכולה לענות על השאלה."), technical)
    ev = evaluate_mb_groups(mtree, sample, results)
    depth = lambda it: mtree.depth[it["idx"]]
    verified_in = sorted((x for x in ev["inside"] if x["kind"] == "verified"), key=depth)
    verified_below = sorted((x for x in ev["possible"] if x["kind"] == "verified"), key=depth)

    def below_text(it):
        steps = depth(it) - mtree.depth[safe["idx"]]
        need = ", ".join(m.split(" ")[0] for m in it["untested"][:3])
        where = T("one step below your branch" if steps == 1 else f"{steps} steps below your branch",
                  "צעד אחד מתחת לענף שלך" if steps == 1 else f"{steps} צעדים מתחת לענף שלך")
        return (T(f"There is a verified Jewish group {where}: {it['group']} ({it['haplogroup']}), {_mb_numbers(it)}. ",
                  f"{where} יש קבוצה יהודית מאומתת: {it['group']} ({it['haplogroup']}), {_mb_numbers(it)}. ")
                + (T(f"A test that includes {need} can tell if you are in it.", f"בדיקה שכוללת את {need} יכולה לומר אם אתה בתוכה.")
                   if need else T("A more detailed test can tell if you are in it.", "בדיקה מפורטת יותר יכולה לומר אם אתה בתוכה.")))

    if verified_in:
        it = verified_in[-1]
        return ("in", T(f"In a verified Jewish group: {it['group']} ({it['haplogroup']})",
                        f"נמצא בקבוצה יהודית מאומתת: {it['group']} ({it['haplogroup']})"),
                T(f"Almost everyone known in this branch is Jewish: {_mb_numbers(it)}. So your direct maternal line is probably Jewish too.",
                  f"כמעט כל מי שידוע בענף הזה יהודי: {_mb_numbers(it)}. לכן כנראה גם הקו האימהי הישיר שלך יהודי."), technical)
    if ev["inside"]:
        it = sorted(ev["inside"], key=depth)[-1]  # הקבוצה הצרה ביותר שאתה בתוכה
        if verified_below:
            v = verified_below[0]
            return ("maybe", T(f"In {it['group']} ({it['haplogroup']}), and maybe in the verified {v['group']}",
                               f"נמצא ב־{it['group']} ({it['haplogroup']}), וייתכן שב־{v['group']} המאומתת"),
                    T(f"{it['group']} is a mixed group: {_mb_numbers(it)}. Not proof of Jewish maternal ancestry. ",
                      f"{it['group']} היא קבוצה מעורבת: {_mb_numbers(it)}. לא הוכחה למוצא אימהי יהודי. ") + below_text(v), technical)
        return ("maybe", T(f"In {it['group']} ({it['haplogroup']})", f"נמצא ב־{it['group']} ({it['haplogroup']})"),
                T("There are Jews in this group, but it does not show Jewish maternal ancestry for certain "
                  "(not enough data, or also non-Jews). Details below.",
                  "יש יהודים בקבוצה הזו, אבל היא לא מעידה בוודאות על מוצא אימהי יהודי (אין מספיק נתונים, או שיש בה גם "
                  "לא־יהודים). הפרטים למטה."), technical)
    if ev["possible"]:
        return ("unknown", T("Maybe in a Jewish group - the file does not reach deep enough to tell",
                             "אולי בקבוצה יהודית – הקובץ לא מגיע עמוק מספיק כדי לדעת"),
                below_text(verified_below[0]) if verified_below else
                T("Jewish groups are found in the sub-branches of your branch. A more detailed test can tell if you are in one.",
                  "בתתי־הענפים של הענף שלך יש קבוצות יהודיות. בדיקה מפורטת יותר יכולה לומר אם אתה באחת מהן."), technical)
    return ("none", T("No Jewish maternal group was found", "לא נמצאה קבוצה אימהית יהודית"),
            T("The list is mainly Ashkenazi, so this does not rule out Jewish ancestry - only that there is no known group "
              "for this branch.",
              "הרשימה בעיקר אשכנזית, ולכן זה לא שולל מוצא יהודי – רק שאין קבוצה מוכרת לענף הזה."), technical)


def mt_search_groups(mtree, idx):
    """קבוצות אמותינו שקשורות לענף: (בתוך - הענף בתוך הקבוצה, מתחת - קבוצות בתתי-הענפים)"""
    path = set(mtree.path(idx))
    inside, below = [], []
    for g in load_mb_groups():
        gi = mtree.find(g["yfull"])
        if gi is None:
            continue
        kind, share = mb_group_kind(g)
        it = {"group": g["group"], "haplogroup": g["haplogroup"], "idx": gi, "kind": kind, "share": share,
              "community": mb_group_community(g), "persons": g.get("persons", ""), "ftdna": g.get("ftdna", "")}
        if gi in path:
            inside.append(it)
        elif idx in mtree.path(gi):
            below.append(it)
    depth = lambda it: mtree.depth[it["idx"]]
    return sorted(inside, key=depth), sorted(below, key=depth)


def mt_search_lookup(mtree, sample, q, result_idx=None, with_groups=True):
    """
    "חיפוש בעץ" לקו האימהי - באותו מבנה כמו בקו האבהי. מחזיר (טקסט, קישורים, שורות של שושלות יהודיות).
    q: שם ענף, מוטציה (למשל A12720G) או מיקום (1-16569)
    """
    q = q.strip()
    if q.isdigit() and 1 <= int(q) <= 16569:
        return position_details(mtree, sample, int(q)), [], []
    idx = mtree.find(q)
    head = []
    if idx is None:
        hits = [i for i in range(len(mtree.names)) for m in mtree.muts[i] if m.raw.upper().rstrip("!") == q.upper().rstrip("!")]
        if not hits:
            return (T(f"'{q}' was not found (type a haplogroup name, a position, or a mutation like A12720G)",
                      f"'{q}' לא נמצא (אפשר להקליד שם של ענף, מיקום, או מוטציה כמו A12720G)"), [], [])
        if len(hits) > 1:  # מוטציה שחוזרת בכמה ענפים
            return (T(f"Mutation {q} appears on {len(hits)} branches (it recurs in the tree):",
                      f"המוטציה {q} מופיעה ב-{len(hits)} ענפים (היא חוזרת בעץ):") + "\n" +
                    "\n".join(f"  {mtree.names[i]}" for i in hits[:30]) +
                    (T(f"\n  ... and {len(hits) - 30} more", f"\n  ... ועוד {len(hits) - 30}") if len(hits) > 30 else "") +
                    T("\nType a branch name to see its details.", "\nהקלד שם של ענף כדי לראות את הפרטים שלו."), [], [])
        idx = hits[0]
        head.append(T(f"{q} defines the branch {mtree.names[idx]}", f"{q} מגדירה את הענף {mtree.names[idx]}"))
    name = mtree.names[idx]
    if not head:
        head.append("■ " + T(f"The branch {name}", f"הענף {name}"))
    ex_ = mtree.extra[idx] if idx < len(mtree.extra) else {}
    ages = []
    if ex_.get("formed"):
        ages.append(T(f"formed ~{ex_['formed']} years ago", f"נוצר לפני כ-{ex_['formed']} שנה"))
    if ex_.get("tmrca"):
        ages.append(T(f"common ancestor ~{ex_['tmrca']} years ago", f"אם משותפת לפני כ-{ex_['tmrca']} שנה"))
    lines = head + (["; ".join(ages)] if ages else [])
    path = mtree.path(idx)
    names = [mtree.names[n] for n in path]
    shown = names if len(names) <= 6 else names[:2] + ["…"] + names[-3:]
    lines.append(T("Path in the tree: ", "המסלול בעץ: ") + " > ".join(shown) + T(f"  ({len(names)} branches)", f"  ({len(names)} ענפים)"))
    muts = ", ".join(m.raw for m in mtree.muts[idx])
    if muts:
        lines.append(T("Defining mutations: ", "המוטציות שמגדירות אותו: ") + muts)
    if sample is not None:
        marks = [mk for n, _m, mk in path_marks(mtree, sample, idx) if n != 0]
        lines += ["", T(f"In your file: {marks.count('+')} positive, {marks.count('-')} negative, {marks.count('?')} not tested on its path",
                        f"בקובץ שלך: {marks.count('+')} חיוביות, {marks.count('-')} שליליות, {marks.count('?')} לא נבדקו במסלול שלו")]
        own = ", ".join(f"{mk}{m.raw}" for n, m, mk in path_marks(mtree, sample, idx) if n == idx and mk in "+-?")
        if own:
            lines.append(T("Its defining mutations in your file: ", "המוטציות המגדירות שלו בקובץ שלך: ") + own)
        if result_idx is not None:
            mine = mtree.names[result_idx]
            if idx in mtree.path(result_idx):
                rel = T(f"Your branch ({mine}) is inside this branch.", f"הענף שלך ({mine}) נמצא בתוך הענף הזה.")
            elif result_idx in path:
                rel = T(f"This branch is below your branch ({mine}).", f"הענף הזה נמצא מתחת לענף שלך ({mine}).")
            else:
                rel = T(f"This branch is on another line of the tree, not on the line of your branch ({mine}).",
                        f"הענף הזה נמצא בקו אחר של העץ, לא בקו של הענף שלך ({mine}).")
            lines.append(T("Relation to your branch: ", "הקשר לענף שלך: ") + rel)
    links = [(T("Open in YFull", "פתח ב-YFull"), yfull_mtree_link(name))]
    fname, flink = ftdna_branch(mtree, idx)
    if flink:
        links.append((T("Open in FTDNA Mitotree", "פתח ב-FTDNA Mitotree"), flink))
    jewish = []
    if with_groups:
        inside, below = mt_search_groups(mtree, idx)
        if inside:
            jewish.append(T("This branch is inside (from the broadest to the narrowest):", "הענף הזה נמצא בתוך (מהרחבה לצרה):"))
            jewish += [_mb_group_line(mtree, it) for it in inside]
        if below:
            jewish.append(T("In its sub-branches:", "בתתי-הענפים שלו:"))
            jewish += [_mb_group_line(mtree, it) for it in below[:5]]
            if len(below) > 5:
                jewish.append(T(f"• and {len(below) - 5} more", f"• ועוד {len(below) - 5}"))
        if jewish:
            links.append((T("The groups on JewishDNA", "הקבוצות באתר JewishDNA"), MB_GROUPS_URL))
    return "\n".join(lines), links, jewish


def sample_quality(sample):
    """איכות הנתונים במילים פשוטות: (רמה, טקסט) או None. רמה: low / medium / good / chip"""
    if sample is None:
        return None
    if sample.source == "bam" and getattr(sample, "depth", None) is not None:
        mean = sum(sample.depth) / 16569
        level = "low" if mean < 3 else "medium" if mean < 15 else "good"
        text = {"low": T(f"Data quality: low - about {mean:.1f} reads per position on average. The main branch is reliable; "
                         "younger branches are less certain.",
                         f"איכות הנתונים: נמוכה – בממוצע כ־{mean:.1f} קריאות לכל מיקום. הענף הראשי אמין, ענפים צעירים פחות ודאיים."),
                "medium": T(f"Data quality: medium - about {mean:.0f} reads per position on average.",
                            f"איכות הנתונים: בינונית – בממוצע כ־{mean:.0f} קריאות לכל מיקום."),
                "good": T(f"Data quality: good - about {mean:.0f} reads per position on average.",
                          f"איכות הנתונים: טובה – בממוצע כ־{mean:.0f} קריאות לכל מיקום.")}[level]
        return level, text
    if sample.source == "raw":
        return "chip", T(f"Test type: chip - {sample.n_covered():,} scattered positions were tested. Good for the main branch; "
                         "younger branches are usually not tested.",
                         f"סוג הבדיקה: שבב – נבדקו {sample.n_covered():,} מיקומים מפוזרים. מתאים לענף הראשי; "
                         "ענפים צעירים לרוב לא נבדקים.")
    return None


def maternal_group_result_segments(mtree, sample, results, full=True):
    safebranch = results.safe or results[0]
    if too_broad(mtree, safebranch["idx"]) and not (sample.full or sample.source == "bam"):
        return [(T("Jewish maternal groups (jewishdna.net): cannot be checked with this test.\n",
                   "קבוצות אמותינו (jewishdna.net): אי אפשר לבדוק בבדיקה הזו.\n"), "head")]
    return mb_groups_segments(mtree, sample, results, full=full)


def mb_groups_text(mtree, sample, results, full=True):
    return "".join(t for t, _ in mb_groups_segments(mtree, sample, results, full)).rstrip("\n")


def coverage_short(sample):
    """שורה קצרה: מה הבדיקה כיסתה"""
    n = sample.n_covered()
    if sample.full:
        return T("Full mitochondrial sequence", "רצף מיטוכונדריאלי מלא") + (T(" (as you said)", " (לפי מה שציינת)") if sample.source in ("vcf", "manual mutation list") else "")
    if sample.source == "bam":
        return T(f"Whole mitochondrial DNA ({100 * n / 16569:.0f}% read)", f"כל ה-DNA המיטוכונדריאלי (נקראו {100 * n / 16569:.0f}%)")
    runs = covered_ranges(sample)
    if sample.source == "raw" or len(runs) > 8:
        return T(f"Only {n} scattered positions (out of 16,569) - a detailed result is not possible",
                 f"רק {n} מיקומים מפוזרים (מתוך 16,569) - אי אפשר לקבל תוצאה מפורטת")
    covered = set(sample.calls)
    parts = []
    for name, a, b in MT_REGIONS:
        nn = sum(1 for p in covered if _in_range(p, a, b))
        parts.append(f"{name} " + (T("full", "מלא") if nn >= 0.95 * (b - a + 1) else (T("none", "לא") if nn == 0 else f"{100 * nn // (b - a + 1)}%")))
    coding = sum(1 for p in covered if 577 <= p <= 16023)
    parts.append(T("coding region ", "אזור הקידוד ") + (T("none", "לא") if coding == 0 else T(f"{coding} of 15447 positions", f"{coding} מתוך 15447 מיקומים")))
    rng = ", ".join(str(a) if a == b else T(f"{a}-{b}", f"{a} עד {b}") for a, b, _g in runs)
    return f"{rng}  ({', '.join(parts)})"


######################################################################################################
                    # נתוני אוכלוסיות: סיכום (ספירות בלבד) מאוסף נתונים פרטי עצמאי
######################################################################################################
# הקובץ mtda_population_summary.csv נבנה בסקריפט tools/build_population_summary.py.
# יש בו רק ספירות: כמה דגימות מכל קבוצה (קהילה יהודית / מדינה) נמצאות בכל ענף. הדגימות עצמן לא נמצאות בו.
# כל ענף שמור לפי המוטציות שמגדירות אותו, ולכן הסיכום ממשיך להתאים גם אחרי עדכון של עץ YFull.

POPULATION_FILE = "mtda_population_summary.csv"
JEWISH_GROUPS = {
    "Ashkenazi Jews": {"Ashkenazi Jewish"},
    "Sephardi & North African Jews": {"Moroccan Jews", "Tunisian Jews", "Algerian Jews", "Libyan Jews", "Turkish Jews",
                                      "Bulgarian Jews", "Greek Jews", "Rhodes Jews", "Spanish Jews", "Italian Jews",
                                      "Belmonte Jews", "Chueta (Mallorca)", "Surinamese Jews", "Sephardi Jews (Litke)",
                                      "Sephardi Jews (Netherlands)", "Sephardi Jews (former Yugoslavia)",
                                      "Sephardi Jews (unstated country)"},
    "Middle Eastern & Caucasus Jews": {"Iraqi Jews", "Iranian Jews", "Kurdish Jews", "Syrian Jews", "Bukharan Jews",
                                       "Afghan Jews", "Mountain Jews (Azerbaijan)", "Mountain Jews (Caucasus)",
                                       "Georgian Jews", "Lakhlukh Jews", "Yemenite Jews"},
    "Other Jewish communities": {"Cochin Jews", "Bene Israel Jews", "Beta Israel (Ethiopian Jews)"},
}
MIDDLE_EAST = {"Iraq", "Iran", "Syria", "Lebanon", "Jordan", "Turkey", "Saudi Arabia", "Yemen", "Kuwait", "Bahrain",
               "Qatar", "United Arab Emirates", "Oman", "Palestine", "Armenia", "Georgia", "Azerbaijan", "Cyprus"}
NORTH_AFRICA = {"Morocco", "Algeria", "Tunisia", "Libya", "Egypt", "Western Sahara"}
# לכל קבוצה יהודית - מול איזה אזור משווים (האזור שבו הקהילה חיה)
COMPARE_REGION = {"Ashkenazi Jews": "Europe", "Sephardi & North African Jews": "Europe + North Africa",
                  "Middle Eastern & Caucasus Jews": "Middle East", "Other Jewish communities": None}


def _region_of(country, continent):
    if country in MIDDLE_EAST:
        return "Middle East"
    if country in NORTH_AFRICA:
        return "North Africa"
    if continent == "Europe":
        return "Europe"
    return "Rest of the world"


class PopulationSummary:
    """הסיכום, מותאם לעץ הנוכחי"""

    def __init__(self, path, mtree):
        self.header = []
        self.rows = []  # (node_idx, kind, level, group, region, count)
        self.countries = []  # (node_idx, kind, level, country, count) - רק לא-יהודים, לתיאור איפה הענף נמצא
        self.communities = []  # (node_idx, kind, level, community, count) - כל קהילה יהודית בנפרד
        self.unmatched = 0
        sigs = {}
        for i in range(len(mtree.names)):
            own = "+".join(sorted(m.raw for m in mtree.muts[i])) or mtree.names[i]
            sigs.setdefault(own, []).append(i)
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
        for line in lines:
            if line.startswith("#"):
                self.header.append(line[1:].strip())
                continue
            parts = line.split(";")
            if len(parts) != 6 or parts[0] == "signature":
                continue
            signature, name, kind, level, group, count = parts
            idx = self._match(mtree, sigs, signature, name)
            if idx is None:
                self.unmatched += 1
                continue
            if group.startswith("J:"):
                grp = next((k for k, v in JEWISH_GROUPS.items() if group[2:] in v), "Other Jewish communities")
                region = None
                self.communities.append((idx, kind, level, group[2:], int(count)))
            elif group.startswith("X:"):  # מידע נוסף בלבד: לא נכנס להשוואות
                grp, region = "(ref) " + group[2:], None
            else:
                country, _, continent = group[2:].partition("|")
                grp, region = None, _region_of(country, continent)
                self.countries.append((idx, kind, level, country, int(count)))
            self.rows.append((idx, kind, level, grp, region, int(count)))
        # סכומים לכל קבוצה (המכנה), לפי סוג הדגימה
        self.totals = {}
        for idx, kind, level, grp, region, n in self.rows:
            if level == "c":
                key = (kind, grp or region)
                self.totals[key] = self.totals.get(key, 0) + n
        self.community_totals = {}
        for idx, kind, level, com, n in self.communities:
            if level == "c":
                self.community_totals[(kind, com)] = self.community_totals.get((kind, com), 0) + n

    @staticmethod
    def _match(mtree, sigs, signature, name):
        """מוצא את הענף בעץ הנוכחי לפי המוטציות שלו (ושל הענפים שמעליו), ואם אין - לפי השם"""
        chain = [x.strip() for x in signature.split("<")]
        cands = sigs.get(chain[0], [])
        if len(cands) == 1:
            return cands[0]
        for c in cands:  # כמה ענפים עם אותן מוטציות - בודקים את הענף שמעל
            parent = mtree.parent[c]
            if len(chain) > 1 and parent >= 0:
                own = "+".join(sorted(m.raw for m in mtree.muts[parent])) or mtree.names[parent]
                if own == chain[1]:
                    return c
        return mtree.find(name)

    def countries_in(self, mtree, node):
        """באילו מדינות נמצאות הדגימות הלא יהודיות של הענף (רצפים מלאים וחלקיים, עד הענף הוודאי)"""
        out = {}
        for idx, kind, level, country, n in self.countries:
            if level == "c" and node in mtree.path(idx):
                out[country] = out.get(country, 0) + n
        return sorted(out.items(), key=lambda x: -x[1])

    def communities_in(self, mtree, node, kind):
        """כמה דגימות מכל קהילה יהודית (בנפרד) נמצאות בתוך ענף. מחזיר (ודאי, ודאי+סביר מאוד)"""
        conf, likely = {}, {}
        for idx, k, level, com, n in self.communities:
            if k != kind or node not in mtree.path(idx):
                continue
            if level == "c":
                conf[com] = conf.get(com, 0) + n
            likely[com] = likely.get(com, 0) + n
        return conf, likely

    def counts_in(self, mtree, node, kind):
        """כמה דגימות מכל קבוצה נמצאות בתוך ענף (כולל תתי-ענפים). מחזיר (ודאי, ודאי+סביר מאוד)"""
        conf, likely = {}, {}
        for idx, k, level, grp, region, n in self.rows:
            if k != kind or node not in mtree.path(idx):
                continue
            key = grp or region
            if level == "c":
                conf[key] = conf.get(key, 0) + n
            likely[key] = likely.get(key, 0) + n
        return conf, likely


def find_population_file(files_dir=None):
    """
    מחפש את קובץ הסיכום בכל המקומות האפשריים. הקבצים הדרושים יכולים להימצא בתיקיית הנתונים של התוכנה,
    וקובץ הסיכום - בתיקייה required_files שליד התוכנה (או להפך), ולכן בודקים את כולם
    """
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [os.path.join(here, "required_files"), here, resource_path("required_files"), resource_path(""),
                  os.path.join(os.path.abspath("."), "required_files"), os.path.abspath(".")]
    if files_dir:
        candidates.insert(0, files_dir)
    candidates.append(mtda_dir_path)
    for d in candidates:
        path = os.path.join(d, POPULATION_FILE)
        if os.path.exists(path):
            return path
    return None


POPULATION_LOAD_ERROR = ""


def load_population_summary(files_dir, mtree):
    global POPULATION_LOAD_ERROR
    path = find_population_file(files_dir)
    if not path:
        POPULATION_LOAD_ERROR = f"The file {POPULATION_FILE} was not found (looked next to the program, in required_files, and in {mtda_dir_path})."
        return None
    try:
        return PopulationSummary(path, mtree)
    except Exception as e:
        POPULATION_LOAD_ERROR = f"The file {path} could not be read: {e}"
        return None


def _rate_text(n, total):
    if not total:
        return "-"
    if not n:
        return f"0 / {total:,}"
    pct = 100 * n / total
    if n < total and pct >= 99.5:
        return f"{n} / {total:,}  (over 99%)"
    return f"{n} / {total:,}  ({pct:.0f}%)" if pct >= 10 else f"{n} / {total:,}  ({pct:.2g}%)"


def _group_label(g):
    """השם שמוצג לקבוצה. דגימות מישראל בלי קהילה הן כנראה בעיקר ערבים: יהודים בישראל מתויגים לפי מוצא האם"""
    if g == "(ref) Israel (unlabelled)":
        return "* Israel, no community (probably mostly Arabs)"
    return g.replace("(ref) ", "* ")


GROUP_HE = {"Ashkenazi Jews": "אשכנזים", "Sephardi & North African Jews": "ספרדים וצפון אפריקה",
            "Middle Eastern & Caucasus Jews": "המזרח התיכון והקווקז", "Other Jewish communities": "קהילות אחרות",
            "Europe": "אירופה", "Middle East": "המזרח התיכון", "North Africa": "צפון אפריקה", "Rest of the world": "שאר העולם",
            "Europe + North Africa": "אירופה וצפון אפריקה"}
COMMUNITY_HE = {"Ashkenazi Jewish": "אשכנזים", "Moroccan Jews": "מרוקו", "Tunisian Jews": "תוניסיה", "Algerian Jews": "אלג'יריה",
                "Libyan Jews": "לוב", "Turkish Jews": "טורקיה", "Bulgarian Jews": "בולגריה", "Greek Jews": "יוון",
                "Rhodes Jews": "רודוס", "Spanish Jews": "ספרד", "Italian Jews": "איטליה", "Belmonte Jews": "בלמונטה (פורטוגל)",
                "Chueta (Mallorca)": "צ'ואטה (מיורקה)", "Surinamese Jews": "סורינאם", "Sephardi Jews (Litke)": "ספרדים (Litke)",
                "Sephardi Jews (Netherlands)": "ספרדים (הולנד)", "Sephardi Jews (former Yugoslavia)": "ספרדים (יוגוסלביה)",
                "Sephardi Jews (unstated country)": "ספרדים (ארץ לא ידועה)", "Iraqi Jews": "עיראק", "Iranian Jews": "פרס",
                "Kurdish Jews": "כורדיסטן", "Syrian Jews": "סוריה", "Bukharan Jews": "בוכרה", "Afghan Jews": "אפגניסטן",
                "Mountain Jews (Azerbaijan)": "יהודי ההרים (אזרבייג'ן)", "Mountain Jews (Caucasus)": "יהודי ההרים (קווקז)",
                "Georgian Jews": "גאורגיה", "Lakhlukh Jews": "לכלוכים", "Yemenite Jews": "תימן", "Cochin Jews": "קוצ'ין",
                "Bene Israel Jews": "בני ישראל (הודו)", "Beta Israel (Ethiopian Jews)": "אתיופיה"}


# ---------------------------------------------------------------------------------------------------------
# השוואה לפי הרצף של הנבדק (לשונית "הרצף שלך"): רק כשיש במחשב קובץ HTML של מאגר הרצפים המלא.
# הקובץ לא נכלל בתוכנה ולא במאגר. בלעדיו הלשונית כותבת רק "תכונה שאיננה נתמכת".
# ---------------------------------------------------------------------------------------------------------
PRIVATE_MASK = [(303, 315), (523, 524), (568, 573), (16182, 16193)]  # רצפי C / AC שנכתבים אחרת בכל מחקר
PRIVATE_MIN_POSITIONS = 200  # פחות מזה באזור הבקרה - ההשוואה לא משמעותית
_PRIVATE_CACHE = {}
_TOKEN_RE = re.compile(r"^(\d+)(?:\.(\d+))?([A-Za-z]*)$")


def find_private_db(files_dir=None):
    """קובץ HTML שמוטמע בו מאגר הרצפים (PACKED_DATA), בתיקיית הנתונים / ליד התוכנה. אחרת None"""
    here = os.path.dirname(os.path.abspath(__file__))
    dirs = [files_dir, mtda_dir_path, os.path.join(mtda_dir_path, "required_files"), here,
            os.path.join(here, "required_files"), os.path.abspath(".")]
    if getattr(sys, "frozen", False):
        dirs.append(os.path.dirname(sys.executable))
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        try:
            names = sorted(os.listdir(d))
        except OSError:  # תיקייה בלי הרשאת קריאה (למשל "/" באנדרואיד)
            continue
        for name in names:
            path = os.path.join(d, name)
            if name.lower().endswith((".html", ".htm")) and os.path.getsize(path) > 1_000_000:
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        if "const PACKED_DATA" in f.read(3_000_000):
                            return path
                except OSError:
                    pass
    return None


def load_private_db(path):
    """קריאת המאגר מתוך ה-HTML (פעם אחת לכל הפעלה)"""
    key = (path, os.path.getmtime(path))
    if _PRIVATE_CACHE.get("key") == key:
        return _PRIVATE_CACHE["db"]
    import base64
    import gzip
    import json
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    m = re.search(r'const PACKED_DATA = "([^"]+)"', text)
    if not m:
        raise ValueError("no PACKED_DATA in the file")
    d = json.loads(gzip.decompress(base64.b64decode(m.group(1))))
    jewish = {c for v in JEWISH_GROUPS.values() for c in v}
    samples = []
    for x in d["samples"]:
        if x.get("x") == 1 or d["ages"][x["g"]] == "Likely ancient":
            continue  # כפילויות ודגימות עתיקות
        pop, country = d["populations"][x["p"]] or "", d["countries"][x["c"]] or ""
        pop = {"Chueta": "Chueta (Mallorca)"}.get(pop, pop)
        if pop in jewish:
            grp = ("J", pop)
        elif pop == "Jewish (self-reported)":
            grp = ("R", "self")
        elif not pop and country == "Israel":
            grp = ("R", "israel")
        elif "Jew" in pop or (not pop and not country):
            continue
        else:
            grp = ("C", country or "", _region_of(country, d["continents"][x["n"]] or ""))
        r = x["r"]
        samples.append((grp, [(r[i], r[i + 1]) for i in range(0, len(r), 2)], x["v"]))
    db = {"samples": samples, "built": d.get("built", ""), "path": path}
    _PRIVATE_CACHE.update(key=key, db=db)
    return db


def _masked(p):
    return any(a <= p <= b for a, b in PRIVATE_MASK)


def _runs(positions):
    """רשימת מיקומים ממוינת -> קטעים רצופים"""
    out = []
    for p in positions:
        if out and p == out[-1][1] + 1:
            out[-1][1] = p
        else:
            out.append([p, p])
    return out


def _covers(ranges, runs):
    for a, b in runs:
        if not any((s <= a and b <= e) if s <= e else (a >= s or b <= e) for s, e in ranges):
            return False
    return True


_PARSED_TOKENS = {}  # מחרוזת המוטציות של דגימה -> רשימה מפוענחת (פעם אחת לכל המאגר, לא בכל קובץ)


def _parse_tokens(tokens):
    parsed = _PARSED_TOKENS.get(tokens)
    if parsed is None:
        parsed = []
        for t in tokens.split():
            m = _TOKEN_RE.match(t)
            if m:
                parsed.append((int(m.group(1)), m.group(2), m.group(3).upper()))
        parsed = tuple(parsed)
        _PARSED_TOKENS[tokens] = parsed
    return parsed


def _window_tokens(tokens, wset):
    """המוטציות של דגימה בתוך החלון. None אם יש בחלון אות לא ודאית (Y, R, N...)"""
    out = []
    for p, ins_i, base in _parse_tokens(tokens):
        if p not in wset:
            continue
        if base not in ("A", "C", "G", "T", "D", "DEL", ""):
            return None
        out.append((p, ins_i, base))
    return out


def _window_string(items, window, rcrs):
    """הרצף עצמו (אותיות) בחלון - כך שתי צורות כתיבה של אותו רצף (57.1C / 58C 60.1T) נחשבות זהות"""
    seq = {p: rcrs[p - 1] for p in window}
    ins = {}
    for p, ins_i, base in items:
        if ins_i:
            ins.setdefault(p, []).append((int(ins_i), "" if base in ("D", "DEL", "") else base))
        elif base in ("D", "DEL"):
            seq[p] = ""
        else:
            seq[p] = base
    return "".join(seq[p] + "".join(b for _i, b in sorted(ins.get(p, []))) for p in window)


def _one_edit(a, b):
    """האם שני רצפים שונים בהחלפה / הוספה / מחיקה אחת בלבד"""
    la, lb = len(a), len(b)
    if abs(la - lb) > 1 or a == b:
        return False
    if la == lb:
        diff = 0
        for x, y in zip(a, b):
            if x != y:
                diff += 1
                if diff > 1:
                    return False
        return diff == 1
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def private_segments(sample, files_dir=None):
    """הלשונית "הרצף שלך": מי במאגר נושא בדיוק את הרצף שלך באזור הבקרה (רשימה של (טקסט, סגנון))"""
    seg = []
    add = lambda text="", tag="": seg.append((text + "\n", tag))
    add(T("YOUR SEQUENCE - who in the database carries the same control-region sequence as you",
          "הרצף שלך - מי במאגר נושא את אותו רצף כמוך באזור הבקרה"), "head")
    add(T("This compares YOUR OWN mutations (not your branch) with each sample in the database.",
          "כאן מושוות המוטציות שלך עצמך (לא הענף שלך) לכל דגימה במאגר."), "hint")
    add()
    path = find_private_db(files_dir)
    if not path:
        return [(T("This feature is not supported.", "תכונה שאיננה נתמכת.") + "\n", "")]
    if sample is None:
        return seg
    try:
        db = load_private_db(path)
    except Exception as e:
        return seg + [(T("The database file could not be read: ", "לא ניתן לקרוא את קובץ המאגר: ") + str(e) + "\n", "warn")]
    rcrs = sample.rcrs
    window = [p for p in list(range(16024, 16570)) + list(range(1, 577)) if sample.covered(p) and not _masked(p)]
    if len(window) < PRIVATE_MIN_POSITIONS:
        add(T(f"Only {len(window)} positions of the control region were read in your test - too few for this comparison.",
              f"בבדיקה שלך נקראו רק {len(window)} מיקומים באזור הבקרה - מעט מדי להשוואה הזו."), "caution_b")
        return seg
    wset = set(window)
    runs = _runs(sorted(wset, key=lambda p: (p < 16024, p)))
    # הרצף של הנבדק
    mine_items = [(p, None, ("D" if b == "-" else b)) for p in window for b in [sample.allele(p)] if b and b != rcrs[p - 1]]
    for p, bases in sample.insertions:
        if p in wset:
            mine_items += [(p, str(i + 1), b) for i, b in enumerate(bases)]
    mine = _window_string(mine_items, window, rcrs)
    mine_keys = {(p, i, b) for p, i, b in mine_items}
    same, near = defaultdict(int), defaultdict(int)
    eligible = defaultdict(int)
    countries_same, countries_near = defaultdict(int), defaultdict(int)
    n_elig = 0
    # הרבה דגימות במאגר נבדקו באותם קטעים בדיוק: הבדיקה אם הקטעים מכסים את המיקומים שלך נעשית פעם אחת לכל צורה של קטעים
    # (בשבב יש מאות קטעים קצרים, והבדיקה לכל דגימה בנפרד "הקפיאה" את התוכנה לכמה שניות)
    covers_memo = {}
    for grp, ranges, tokens in db["samples"]:
        rkey = tuple(ranges)
        ok = covers_memo.get(rkey)
        if ok is None:
            ok = covers_memo[rkey] = _covers(ranges, runs)
        if not ok:
            continue
        items = _window_tokens(tokens, wset)
        if items is None:
            continue
        key = grp[:2] if grp[0] != "C" else ("C", grp[2])
        eligible[key] += 1
        n_elig += 1
        diff = len(mine_keys.symmetric_difference({(p, i, b) for p, i, b in items}))
        if diff > 4:
            continue
        other = _window_string(items, window, rcrs)
        if other == mine:
            same[key] += 1
            if grp[0] == "C":
                countries_same[(grp[2], grp[1] or T("unknown", "לא ידוע"))] += 1
        elif _one_edit(other, mine):
            near[key] += 1
            if grp[0] == "C":
                countries_near[(grp[2], grp[1] or T("unknown", "לא ידוע"))] += 1

    def block(title, counts, countries):
        total = sum(counts.values())
        add(f"{title}: {total}", "title_s")
        if not total:
            add(T("  None.", "  אין."))
            return
        jews = sorted(((k, n) for k, n in counts.items() if k[0] == "J"), key=lambda x: -x[1])
        j = sum(n for _k, n in jews)
        if jews:
            add(T(f"  Jews ({j}): ", f"  יהודים ({j}): ") + "; ".join(f"{_cname(k[1])} {_frac(n, eligible[k])}" for k, n in jews), "good")
        regions = sorted(((k, n) for k, n in counts.items() if k[0] == "C"), key=lambda x: -x[1])
        o = sum(n for _k, n in regions)
        if regions:
            add(T(f"  Non-Jews ({o}):", f"  לא יהודים ({o}):"))
            for k, n in regions:
                cs = sorted(((c, m) for (r, c), m in countries.items() if r == k[1]), key=lambda x: -x[1])
                ctxt = ", ".join(f"{c} {m}" for c, m in cs[:6]) + (T(" ...", " ...") if len(cs) > 6 else "")
                add(f"    {_gname(k[1])} {_frac(n, eligible[k])}: {ctxt}")
        refs = [(T("Jews by own statement (GenBank)", "יהודים ב-GenBank לפי הצהרה עצמית") if k[1] == "self"
                 else T("Israel, no community (probably mostly Arabs)", "ישראל בלי קהילה (כנראה בעיקר ערבים)"), n, k)
                for k, n in counts.items() if k[0] == "R"]
        if refs:
            add(T("  For reference only (not counted): ", "  להשוואה בלבד (לא נספרים): ") +
                "; ".join(f"{lab} {_frac(n, eligible[k])}" for lab, n, k in refs), "caution")

    ranges_txt = ", ".join(str(a) if a == b else T(f"{a}-{b}", f"{a} עד {b}") for a, b in runs)
    add(T(f"Compared positions (yours, in the control region): {ranges_txt} - {len(window)} positions; the noisy C-stretches are left out.",
          f"המיקומים שהושוו (שלך, באזור הבקרה): {ranges_txt} - {len(window)} מיקומים, בלי רצפי ה-C הרועשים."))
    add(T(f"Database samples read across all these positions: {n_elig:,}.",
          f"דגימות במאגר שנקראו בכל המיקומים האלה: {n_elig:,}."))
    add()
    block(T("IDENTICAL to you", "זהים לך בדיוק"), same, countries_same)
    js = [(k, n) for k, n in same.items() if k[0] == "J" and eligible[k]]
    cs = [(k, n) for k, n in same.items() if k[0] == "C" and eligible[k]]
    if js:
        jr = max(n / eligible[k] for k, n in js)
        cr = max([n / eligible[k] for k, n in cs] or [0])
        if cr == 0 or jr / cr >= 10:
            add(T("  -> Your exact sequence is much more common among Jews than among non-Jews.",
                  "  ← הרצף המדויק שלך נפוץ הרבה יותר אצל יהודים מאשר אצל לא-יהודים."), "hint")
        elif jr / cr >= 2:
            add(T("  -> Your exact sequence is more common among Jews than among non-Jews.",
                  "  ← הרצף המדויק שלך נפוץ יותר אצל יהודים מאשר אצל לא-יהודים."), "hint")
        else:
            add(T("  -> Your exact sequence is about as common among non-Jews as among Jews.",
                  "  ← הרצף המדויק שלך נפוץ אצל לא-יהודים בערך כמו אצל יהודים."), "caution")
        add(T("     (This compares the percentages in each group, not the numbers of people: the database has far more "
              "Jews than their share in the world.)",
              "     (ההשוואה היא בין האחוזים בכל קבוצה, לא בין מספרי האנשים: במאגר יש הרבה יותר יהודים "
              "מחלקם בעולם.)"))
    add()
    block(T("Differ from you by ONE mutation", "שונים ממך במוטציה אחת"), near, countries_near)
    add()
    add(T("Notes:", "הערות:"), "head")
    add(T("  An identical control region does not prove a close relation: the same mutations sometimes arise "
          "independently in other branches. A full sequence decides.",
          "  אזור בקרה זהה לא מוכיח קרבה: אותן מוטציות מופיעות לפעמים במקביל בענפים אחרים. רצף מלא מכריע."))
    add(T("  The samples come from studies and GenBank - not a random sample of the world. Evidence, not proof.",
          "  הדגימות ממחקרים ומ-GenBank, ולא מדגם אקראי של העולם. זו ראיה, לא הוכחה."))
    add(T("  The list shows WHICH communities carry your sequence, not which one you come from. A small community that was "
          "studied a lot (like the Chueta of Mallorca, about 20,000 people) can lead the list, while a large community "
          "(like the Ashkenazim, about 10 million) with a lower share has far more carriers in reality.",
          "  הרשימה מראה באילו קהילות הרצף שלך נמצא, ולא מאיזו קהילה אתה. קהילה קטנה שנחקרה הרבה "
          "(כמו הצ'ואטה במיורקה, כ-20,000 איש) יכולה להופיע ראשונה, בעוד שבקהילה גדולה "
          "(כמו האשכנזים, כ-10 מיליון) עם אחוז נמוך יותר יש במציאות הרבה יותר נשאים."), "caution")
    return seg


def _gname(g):
    return GROUP_HE.get(g, g) if LANG == "he" else g


def _cname(c):
    if LANG == "he":
        return COMMUNITY_HE.get(c, c)
    return c.replace(" Jews", "").replace(" Jewish", "")


def _frac(n, total):
    """6/104 (5.8%)"""
    if not total:
        return "-"
    pct = 100 * n / total
    if not n:
        pt = "0%"
    elif n < total and pct >= 99.5:
        pt = ">99%"
    else:
        pt = f"{pct:.0f}%" if pct >= 10 else f"{pct:.2g}%"
    return T(f"{n:,} of {total:,} ({pt})", f"{n:,} מתוך {total:,} ({pt})")


def _ratio_phrase(pop, conf, kind, jg, region):
    """פי כמה הענף נפוץ יותר בקבוצה היהודית לעומת האזור שלה, או None"""
    jt, jn = pop.totals.get((kind, jg), 0), conf.get(jg, 0)
    regions = region.split(" + ")
    rt = sum(pop.totals.get((kind, r), 0) for r in regions)
    rn = sum(conf.get(r, 0) for r in regions)
    if jt < 20 or rt < 100 or jn == 0:
        return None
    ratio = (jn / jt) / (rn / rt if rn else 3 / rt)  # 0 מתוך N - השכיחות היא לכל היותר בערך 3/N
    rough = jn + rn < 10
    reg = _gname(region)
    if LANG == "he":
        reg = "ב" + (reg[1:] if reg.startswith("ה") else reg)
    if rough:  # מעט דגימות: רק הכיוון, בלי מספר שנראה מדויק
        if ratio >= 2:
            return T(f"more common than in {reg} (few samples - no exact number)",
                     f"נפוץ יותר מאשר {reg} (מעט דגימות - בלי מספר מדויק)"), ""
        if ratio <= 0.5:
            return T(f"less common than in {reg} (few samples)", f"נפוץ פחות מאשר {reg} (מעט דגימות)"), "caution"
        return T(f"about as in {reg} (few samples)", f"בערך כמו {reg} (מעט דגימות)"), ""
    if ratio >= 2:
        at_least = (T("at least ", "לפחות ") if not rn else "")
        txt = T(f"{at_least}{ratio:,.0f}x more than in {reg}", f"{at_least}פי {ratio:,.0f} יותר מאשר {reg}")
        tag = "hint" if ratio >= 10 else ""
    elif ratio > 0.5:
        txt, tag = T(f"about as in {reg}", f"בערך כמו {reg}"), ""
    else:
        txt, tag = T(f"{1 / ratio:,.0f}x LESS than in {reg}", f"פי {1 / ratio:,.0f} פחות מאשר {reg}"), "caution"
    return txt, tag


def population_segments(mtree, sample, results, pop):
    """הלשונית של נתוני האוכלוסיות - קצר: רק קבוצות שהענף נמצא בהן (רשימה של (טקסט, סגנון))"""
    seg = []
    add = lambda text="", tag="": seg.append((text + "\n", tag))
    n_samples = next((h.split("(")[1].split(" ")[0] for h in pop.header if "samples" in h and "(" in h), "")
    add(T("THE POPULATION OF YOUR BRANCH - a description of the whole branch, NOT of you",
          "האוכלוסייה של הענף שלך - תיאור של הענף כולו, לא שלך"), "head")
    add(T("Everyone in the branch shares a mother with you only at the branch's age - in an old branch, thousands of years ago. "
          "Being in a branch with Jews does not mean you are Jewish, and the reverse.",
          "כל מי שבענף חולק איתך אם משותפת רק בגיל של הענף - בענף עתיק, לפני אלפי שנים. "
          "להיות בענף שיש בו יהודים לא אומר שאתה יהודי, וגם ההפך."), "hint")
    add(T(f"{n_samples} samples. Not YFull and not jewishdna.net. 'Full' = full sequences, 'partial' = mostly the control region.",
          f"{n_samples} דגימות. לא YFull ולא jewishdna.net. 'מלא' = רצפים מלאים, 'חלקי' = בעיקר אזור הבקרה."))
    add(T("Source: an independent private collection of mtDNA sequences (counts only).",
          "מקור: אוסף פרטי עצמאי של רצפי mtDNA (ספירות בלבד)."))
    add()
    if not results:
        return seg
    best, safe = results[0], results.safe or {"idx": results[0]["idx"], "name": results[0]["name"]}
    nodes = [(safe["idx"], T(f"Branch {safe['name']} (your confirmed branch)", f"ענף {safe['name']} (הענף הוודאי שלך)"))]
    if best["idx"] != safe["idx"]:
        lvl = safe.get("level", "possible")
        lvl = T(lvl, "סביר מאוד" if lvl == "very likely" else "אפשרי")
        nodes.append((best["idx"], T(f"Branch {best['name']} ({lvl}, {percent_text(safe.get('p_best', 0))})",
                                     f"ענף {best['name']} ({lvl}, {percent_text(safe.get('p_best', 0))})")))
    kinds = ("full", "partial")
    kname = {"full": T("full", "מלא"), "partial": T("partial", "חלקי")}
    for node, title in nodes:
        add(title, "title_s")
        ex = mtree.extra[node] if node < len(mtree.extra) else {}
        if ex.get("tmrca"):
            rng = (T(f" (between {ex['tmrcalowage']:,} and {ex['tmrcahighage']:,})", f" (בין {ex['tmrcalowage']:,} ל-{ex['tmrcahighage']:,})")
                   if ex.get("tmrcalowage") and ex.get("tmrcahighage") else "")
            add(T(f"Common mother of the whole branch: about {ex['tmrca']:,} years ago{rng}. Anyone below is related to you at most that long ago.",
                  f"האם המשותפת של כל הענף: לפני כ-{ex['tmrca']:,} שנה{rng}. הקשר שלך לכל מי שמופיע כאן - לכל היותר מאז."), "hint")
        conf = {k: pop.counts_in(mtree, node, k)[0] for k in kinds}
        com_conf = {k: pop.communities_in(mtree, node, k)[0] for k in kinds}
        # ענף רחב מדי: רוב המאגר נמצא בו, ולכן המספרים לא אומרים כלום על מוצא
        all_n = sum(n for g, n in conf["full"].items() if g and not g.startswith("(ref) "))
        all_t = sum(t for (k, g), t in pop.totals.items() if k == "full" and g and not g.startswith("(ref) "))
        if (all_t and all_n > 0.2 * all_t) or too_broad(mtree, node):
            add(T(f"  This branch is very old and broad (tens of thousands of years): {100 * all_n / max(all_t, 1):.0f}% of all "
                  f"the full sequences in the database belong to it.",
                  f"  זה ענף עתיק ורחב מאוד (עשרות אלפי שנים): {100 * all_n / max(all_t, 1):.0f}% מכל הרצפים המלאים במאגר שייכים אליו."),
                "caution_b")
            add(T("  So the population data says nothing about origin. A deeper result is needed (a fuller test).",
                  "  לכן נתוני האוכלוסיות לא אומרים כלום על מוצא. צריך תוצאה עמוקה יותר (בדיקה מלאה יותר)."))
            add()
            continue
        # ענף אפשרי בלבד (לא סביר מאוד): הנתונים שלו עלולים להטעות
        if node != safe["idx"] and safe.get("level") != "very likely":
            add(T("  Only a possible branch - its population data is not shown, so it will not be taken as your result.",
                  "  ענף אפשרי בלבד - נתוני האוכלוסיות שלו לא מוצגים, כדי שלא ייחשבו לתוצאה שלך."))
            add()
            continue
        if not any(v for k in kinds for v in conf[k].values()):
            add(T("  No sample in the database is confirmed in this branch (partial sequences cannot reach deep branches).",
                  "  אין במאגר דגימה שנמצאה בוודאות בענף הזה (רצפים חלקיים לא מגיעים לענפים עמוקים)."))
            add()
            continue
        # יהודים
        add(T("Jews:", "יהודים:"), "head")
        any_j = False
        for jg in JEWISH_GROUPS:
            parts, ratios = [], []
            for k in kinds:
                n = conf[k].get(jg, 0)
                if n:
                    parts.append(f"{_frac(n, pop.totals.get((k, jg), 0))} {kname[k]}")
                    if COMPARE_REGION.get(jg) and not ratios:
                        r = _ratio_phrase(pop, conf[k], k, jg, COMPARE_REGION[jg])
                        if r:
                            ratios.append(r)
            if not parts:
                continue
            any_j = True
            line = f"  {_gname(jg)}: " + ", ".join(parts)
            tag = "good"
            if ratios:
                line += "  -  " + ratios[0][0]
                tag = "good" if ratios[0][1] != "caution" else "caution"
            add(line, tag)
            # הקהילות שבתוך הקבוצה (אם יש יותר מקהילה אחת בקבוצה)
            subs = []
            for com in sorted({c for k in kinds for c in com_conf[k]}, key=lambda c: -sum(com_conf[k].get(c, 0) for k in kinds)):
                in_group = com in JEWISH_GROUPS[jg] or (jg == "Other Jewish communities" and not any(com in v for v in JEWISH_GROUPS.values()))
                if not in_group:
                    continue
                cp = [f"{_frac(com_conf[k][com], pop.community_totals.get((k, com), 0))}" + (f" {kname[k]}" if len(parts) > 1 else "")
                      for k in kinds if com_conf[k].get(com)]
                if all(pop.community_totals.get((k, com), 0) == pop.totals.get((k, jg), 0) for k in kinds if com_conf[k].get(com)):
                    continue  # הקהילה היא כל הקבוצה
                subs.append(f"{_cname(com)} " + ", ".join(cp))
            if subs:
                add(T("      of them: ", "      מתוכם: ") + "; ".join(subs))
        if not any_j:
            add(T("  None found.", "  לא נמצאו."))
        # רצפים חלקיים שלא מגיעים בכלל לענף הזה (ענף שמוגדר באזור הקידוד) - לא נספרים במכנה של האזהרה
        reach = [k for k in kinds if any(n for g, n in conf[k].items() if g and not g.startswith("(ref) "))]
        for jg in JEWISH_GROUPS:
            tot = sum(pop.totals.get((k, jg), 0) for k in reach)
            if tot >= 300 and not any(conf[k].get(jg) for k in kinds):
                add(T(f"  ! Not found among {jg} (0 of {tot:,}): unusual for someone from this community - possible, but worth checking.",
                      f"  ! לא נמצא אצל {_gname(jg)} (0 מתוך {tot:,}): לא רגיל למי שמוצאו מהקהילה הזו - אפשרי, אבל כדאי לבדוק."),
                    "caution_b")
        # לא יהודים
        where = pop.countries_in(mtree, node)
        total_where = sum(n for _c, n in where)
        if total_where:
            regions = {}
            for idx, k, level, grp, region, n in pop.rows:
                if level == "c" and region and node in mtree.path(idx):
                    regions[region] = regions.get(region, 0) + n
            # מעט דגימות: מספרים ולא אחוזים (50% מתוך 2 דגימות מטעה)
            reg_txt = ", ".join(f"{_gname(r)} " + (f"{100 * n / total_where:.0f}%" if total_where >= 20 else f"{n}")
                                for r, n in sorted(regions.items(), key=lambda x: -x[1]))
            top = ", ".join(f"{c or T('unknown', 'לא ידוע')} {n}" for c, n in where[:6])
            add(T(f"Non-Jews ({total_where:,}):", f"לא יהודים ({total_where:,}):"), "head")
            add(f"  {reg_txt}")
            add(T(f"  Mainly: {top}", f"  בעיקר: {top}"))
        # להשוואה בלבד
        refs = []
        for k in kinds:
            for g, n in conf[k].items():
                if g and g.startswith("(ref) ") and n:
                    label = (T("Israel, no community (probably mostly Arabs)", "ישראל בלי קהילה (כנראה בעיקר ערבים)")
                             if "Israel" in g else T("Jews by own statement (GenBank)", "יהודים ב-GenBank לפי הצהרה עצמית"))
                    refs.append(f"{label} {_frac(n, pop.totals.get((k, g), 0))} {kname[k]}")
        if refs:
            add(T("For reference only: ", "להשוואה בלבד: ") + "; ".join(refs), "caution")
        add()
    add(T("Notes:", "הערות:"), "head")
    add(T("  Samples from studies and GenBank - not a random sample of the world. Evidence, not proof.",
          "  הדגימות ממחקרים ומ-GenBank, ולא מדגם אקראי של העולם. זו ראיה, לא הוכחה."))
    add(T("  'x more' compares the share of the branch in the Jewish group with its share in the region where it lived.",
          "  'פי X יותר' משווה את שכיחות הענף בקהילה היהודית לשכיחות שלו באזור שבו הקהילה חיה."))
    add(T("  Israel with no community: Jews in Israel are usually labelled by community, so these are probably mostly Arabs.",
          "  ישראל בלי קהילה: יהודים בישראל מתויגים בדרך כלל לפי הקהילה, ולכן אלה כנראה בעיקר ערבים."))
    if pop.unmatched:
        add(T(f"  {pop.unmatched} summary rows do not match the current YFull tree and are not used.",
              f"  {pop.unmatched} שורות בסיכום לא מתאימות לעץ הנוכחי של YFull ולא נספרו."))
    return seg


UNINFORMATIVE_AGE = 20000  # ענף שהאם המשותפת שלו עתיקה מזה - כמעט לא אומר כלום על מוצא
MIN_POSSIBLE_SHOWN = 0.25  # ענף "אפשרי" עם סיכוי נמוך מזה לא מוצג כתוצאה (הוא כמעט ניחוש)


def too_broad(mtree, idx):
    """
    האם הענף עתיק ורחב מדי כדי ללמוד ממנו משהו על מוצא (למשל L3, N, R, U, K, J, T).
    לענפים העליונים בעץ של YFull אין גיל - והם בדיוק הענפים העתיקים ביותר
    """
    # לענף בלי גיל (למשל ענף קטן או X*) - הגיל של הענף הקרוב שמעליו שיש לו גיל (הוא לא יכול להיות עתיק ממנו)
    for n in reversed(mtree.path(idx)):
        ex = mtree.extra[n] if n < len(mtree.extra) else {}
        age = ex.get("tmrca") or ex.get("formed")
        if age:
            return age > UNINFORMATIVE_AGE
    return True


def broad_note(mtree, sample, results):
    """הערה קצרה ליד התוצאה, כשהענף הוודאי עתיק ורחב מדי והבדיקה חלקית (אחרת מחרוזת ריקה)"""
    if not results:
        return ""
    safe = results.safe or results[0]
    if too_broad(mtree, safe["idx"]) and not (sample.full or sample.source == "bam"):
        return T("a very old, broad branch - not informative (too little data)", "ענף עתיק ורחב מאוד - לא אינפורמטיבי (מעט מדי נתונים)")
    return ""


def deeper_shown(results):
    """האם להציג את הענף העמוק (שאינו ודאי) כתוצאה: רק אם הוא סביר מאוד, או שהסיכוי שלו לפחות 25%"""
    if not results or not results.safe or results[0]["idx"] == results.safe["idx"]:
        return False
    sf = results.safe
    return sf.get("level") == "very likely" or sf.get("p_best", 0) >= MIN_POSSIBLE_SHOWN


def plain_summary_segments(mtree, sample, results, include_groups=True, include_title=True):
    """
    תקציר קצר וברור למשתמש רגיל. מחזיר רשימה של (טקסט, סגנון):
    title / maybe / hint / warn / caution / head / good / good_b / ""
    """
    seg = []
    add = lambda text="", tag="": seg.append((text + "\n", tag))
    if not results:
        add(T("No result.", "אין תוצאה."), "warn")
        return seg
    best = results[0]
    safe = results.safe or {"idx": best["idx"], "name": best["name"], "n_candidates": 1, "level": "confirmed"}
    # רק לבדיקה חלקית: ברצף מלא ענף עתיק הוא תוצאה אמיתית (ענף נדיר), לא מחסור במידע
    broad = too_broad(mtree, safe["idx"]) and not (sample.full or sample.source == "bam")
    if include_title:  # בחלון התוצאה כבר מוצגת בגדול למעלה
        add(T(f"YOUR HAPLOGROUP:  {safe['name']}", f"ההפלוגרופ שלך:  {safe['name']}"), "title")
    if broad:
        add(T("(a very old, broad branch - says almost nothing about origin)",
              "(ענף עתיק ורחב מאוד - כמעט לא אומר כלום על מוצא)"), "warn")
        n = sample.n_covered()
        runs = covered_ranges(sample)
        pct = f"{100 * n / 16569:.1f}".rstrip("0").rstrip(".") if n >= 17 else T("under 0.1", "פחות מ-0.1")
        add(T("TOO LITTLE INFORMATION", "מעט מדי מידע"), "warn")
        add(T(f"This test can only place you in {safe['name']}, a branch shared by a huge part of humanity.",
              f"הבדיקה הזו יכולה לשייך אותך רק ל-{safe['name']}, ענף שחלק עצום מהאנושות שייך אליו."), "warn")
        if len(runs) > 3:
            add(T(f"The file contains only {n:,} of the 16,569 positions of the mitochondrial DNA ({pct}%), scattered in "
                  f"{len(runs):,} separate places. That is too little for a meaningful result.",
                  f"בקובץ יש רק {n:,} מתוך 16,569 המיקומים של הדנ\"א המיטוכונדריאלי ({pct}%), מפוזרים ב-{len(runs):,} "
                  f"מקומות נפרדים. זה מעט מדי לתוצאה משמעותית."))
        elif runs:
            where_en = ", ".join(f"{a_:,}" if a_ == b_ else f"{a_:,} to {b_:,}" for a_, b_, _g in runs)
            where_he = ", ".join(f"{a_:,}" if a_ == b_ else f"{a_:,} עד {b_:,}" for a_, b_, _g in runs)
            add(T(f"Only positions {where_en} of the mitochondrial DNA were read: {n:,} of 16,569 ({pct}%). "
                  f"The mutations there appear in many branches of the tree, so they cannot tell them apart.",
                  f"נקראו רק המיקומים {where_he} מתוך הדנ\"א המיטוכונדריאלי: {n:,} מתוך 16,569 ({pct}%). "
                  f"המוטציות שם מופיעות בענפים רבים בעץ, ולכן אי אפשר להבדיל ביניהם."))
        add(T("Recommended: a test that includes HVR1 (positions 16,024 to 16,569), or better a full sequence.",
              "מומלץ: בדיקה שכוללת את HVR1 (מיקומים 16,024 עד 16,569), ועדיף רצף מלא."), "hint")

    # ענף עמוק יותר: סביר מאוד / אפשרי
    if best["idx"] != safe["idx"] and not deeper_shown(results):
        add(T("Many sub-branches are possible - the test cannot decide between them.",
              "תתי-ענפים רבים אפשריים - הבדיקה לא יכולה להכריע ביניהם."), "maybe")
    elif best["idx"] != safe["idx"]:
        pct = percent_text(safe.get("p_best", 0))
        comps = safe.get("competitors", [])
        comp_txt = ", ".join(comps[:4]) + (T(f" +{len(comps) - 4} more", f" ועוד {len(comps) - 4}") if len(comps) > 4 else "")
        dec = safe.get("deciding", [])
        dec_txt = ", ".join(T(f"{m} (arose {occ}x in the tree)", f"{m} (הופיעה {occ} פעמים בעץ)") for m, occ in dec[:4]) or "-"
        if safe.get("level") == "very likely":
            add(T(f"Very likely: {best['name']}  ({pct})", f"סביר מאוד: {best['name']}  ({pct})"), "hint")
            add(T(f"Why not certain: the test is partial. {best['name']} rests on {dec_txt}; rarely, "
                  f"someone from a close branch ({comp_txt}) has the same mutation as a private one.",
                  f"למה לא ודאי: הבדיקה חלקית. {best['name']} נשען על {dec_txt}. לעתים רחוקות, למישהו מענף קרוב "
                  f"({comp_txt}) יש את אותה מוטציה כמוטציה פרטית."))
        else:
            add(T(f"Possible: {best['name']}  ({pct})", f"אפשרי: {best['name']}  ({pct})"), "maybe")
            add(T(f"Why not certain: it rests on {dec_txt}, which also fit other branches ({comp_txt}).",
                  f"למה לא ודאי: הוא נשען על {dec_txt}, שמתאימות גם לענפים אחרים ({comp_txt})."))
        for hint in (community_hints(mtree, sample, results) if include_groups else []):  # בממשק: בלשונית "שושלות יהודיות"
            add(hint, "hint")
    add()

    # בעיות
    problems, cautions = [], []
    quality = []
    if sample.source == "ab1":
        for rn, verdict in getattr(sample, "read_quality", []):
            quality.append((rn, verdict))
            if verdict == "POOR":
                problems.append(T(f"Sanger read {rn} is of poor quality: some mutations may be read wrongly, so the branch is "
                                  "less certain. If possible, ask the lab for a new reading.",
                                  f"קריאת הסנגר {rn} באיכות ירודה: ייתכן שחלק מהמוטציות נקראו לא נכון, ולכן הענף פחות ודאי. "
                                  "אם אפשר – כדאי לבקש מהמעבדה קריאה חוזרת."))
        if getattr(sample, "mid_read_noise", False):
            problems.append(T("Part of the Sanger read is doubled (noise in the test). The mutations in that part are less "
                              "reliable; the rest of the result is not affected.",
                              "חלק מקריאת הסנגר כפול (רעש בבדיקה). המוטציות באזור הזה פחות אמינות; שאר התוצאה לא מושפעת."))
    marks = path_marks(mtree, sample, best["idx"])
    minus = [m.raw for n, m, mark in marks if mark == "-" and mtree.occurrences.get(m.pos, 0) < 20]
    if minus:
        problems.append(T(f"{len(minus)} mutation(s) that this branch should have were not found in the file. With one or two "
                          "this happens (reading errors, or a mutation that reversed); with many, the branch is less certain.",
                          f"{len(minus)} מוטציות שהענף הזה אמור לכלול לא נמצאו בקובץ. כשיש אחת או שתיים זה קורה (טעות קריאה, "
                          "או מוטציה שחזרה לאחור); כשיש הרבה – הענף פחות ודאי."))
    reliable_nodes = {n for n, m, mark in marks if mark == "+" and sample.base_quality.get(m.pos, 99) >= 30}
    weak = [m.raw for n, m, mark in marks if mark == "+" and sample.base_quality.get(m.pos, 99) < 30 and n not in reliable_nodes]
    if weak:
        cautions.append(T("A mutation that decides the branch was read with weak quality. The result is probably right, "
                          "but less certain.",
                          "מוטציה שקובעת את הענף נקראה באיכות חלשה. התוצאה כנראה נכונה, אבל פחות ודאית."))
    mixed = [m.raw for n, m, mark in marks if mark in "+-" and (m.pos in sample.mixed_positions
             or any(p == m.pos for p, _c in sample.heteroplasmies))]
    if mixed:
        safe = results.safe or best
        safe_nodes = {n for n, _m, _mark in path_marks(mtree, sample, safe["idx"])}
        for n, m, mark in marks:
            if m.raw not in mixed:
                continue
            counts = dict(next((c for p, c in sample.heteroplasmies if p == m.pos), {}) or {})
            total = sum(counts.values())
            reads = (T(" (", " (") + ", ".join(f"{b}: {100 * c / total:.0f}%" for b, c in sorted(counts.items(), key=lambda x: -x[1]))
                     + T(f", of {total:,} reads)", f", מתוך {total:,} קריאות)")) if total >= 10 else ""
            cause = (T("With so many reads this is probably natural - a person sometimes has two versions of mtDNA (heteroplasmy).",
                       "עם כל כך הרבה קריאות זה כנראה טבעי – לפעמים יש באדם שתי גרסאות של mtDNA (הטרופלזמיה).") if total >= 30 else
                     T("With few reads this may be a reading error.", "עם מעט קריאות ייתכן שזו טעות קריאה."))
            other = mtree.names[mtree.parent[n]] if mtree.parent[n] >= 0 else ""
            branch = mtree.names[n]
            if n in safe_nodes:  # משפיע על הענף שמוצג
                cautions.append(T(f"Small doubt about the exact branch: at position {m.pos} the file shows two versions{reads}. {cause} "
                                  f"So your branch is {branch}, or the branch above it, {other}. Your main line does not change.",
                                  f"ספק קטן בענף המדויק: במיקום {m.pos} יש בקובץ שתי גרסאות{reads}. {cause} "
                                  f"לכן הענף שלך הוא {branch}, או הענף שמעליו, {other}. הקו הכללי שלך לא משתנה."))
            else:  # משפיע רק על ענף צעיר יותר שלא מוצג כוודאי
                cautions.append(T(f"At position {m.pos} the file shows two versions{reads}. {cause} It only affects whether you are "
                                  f"also in the younger branch {branch}; your branch ({safe['name']}) does not change.",
                                  f"במיקום {m.pos} יש בקובץ שתי גרסאות{reads}. {cause} זה משפיע רק על השאלה אם אתה גם "
                                  f"בענף הצעיר {branch}; הענף שלך ({safe['name']}) לא משתנה."))
    cautions += uncertain_relevance(mtree, sample, results)
    if problems or cautions:
        add(T("PLEASE NOTE:", "שים לב:"), "head")
        for x in problems:
            add("• " + x, "warn")
        for x in cautions:
            add("• " + x, "caution")
    elif not broad:
        add(T("No problems found.", "לא נמצאו בעיות."), "good")
    if problems or cautions or not broad:
        add()

    if include_groups:
        seg += maternal_group_result_segments(mtree, sample, results, full=False)
        add()

    # מה נבדק
    if LANG == "he":  # בעברית - שורה אחת (חלקים בסגנונות שונים באותה שורה מוצגים בסדר הפוך ב-Windows)
        add("מה נבדק: " + coverage_short(sample))
    else:
        seg.append(("Test coverage: ", "head"))
        add(coverage_short(sample))
    kids = mtree.children[safe["idx"]]
    unknown = negative = 0
    for c in kids:
        cm = [mark for _n, _m, mark in path_marks(mtree, sample, c) if _n == c]
        if not cm or "+" in cm:
            continue
        if "-" in cm:
            negative += 1
        else:
            unknown += 1
    if kids and best["idx"] == safe["idx"]:
        if unknown:
            add(T(f"Sub-branches of {safe['name']}: cannot be told (not tested).",
                  f"תתי-ענפים של {safe['name']}: אי אפשר לדעת (לא נבדקו)."))
        elif negative == len(kids):
            add(T(f"Not in any known sub-branch of {safe['name']}.", f"לא באף תת-ענף ידוע של {safe['name']}."))
    if quality:
        qv = {"GOOD": "טובה", "FAIR": "בינונית", "POOR": "ירודה"}
        add(T("Sanger read quality: ", "איכות קריאת הסנגר: ") + ", ".join(f"{rn} {T(v.lower(), qv.get(v, v))}" for rn, v in quality),
            "good" if all(v == "GOOD" for _rn, v in quality) else "caution")
    if sample.rescued:
        add(T("Accepted because 2 reads agree: ", "התקבלו כי 2 קריאות מסכימות: ") + ", ".join(str(k) for k in sorted(sample.rescued, key=lambda x: float(str(x)))), "good")
    unc = uncertain_text(sample)
    if unc:
        add(T("Not used (weak reading): ", "לא בשימוש (קריאה חלשה): ") + ", ".join(x.split(" ")[0] for x in unc), "caution")
    add()
    add(T("(Details in the other tabs.)", "(פירוט בלשוניות האחרות.)"))
    return seg


def plain_summary(mtree, sample, results):
    return "".join(text for text, _tag in plain_summary_segments(mtree, sample, results)).rstrip("\n")


def mutations_text(sample):
    """רשימות ההבדלים של הדגימה - במסגרת נפרדת"""
    out = [T("Sample: ", "דגימה: ") + sample.name, ""]
    rc = sample.mutation_list()
    out.append(T(f"Differences from rCRS ({len(rc)}):", f"{len(rc)} הבדלים מ-rCRS:"))
    out.append(" ".join(rc))
    out.append("")
    rs = rsrs_differences(sample)
    out.append(T(f"Differences from RSRS ({len(rs)}):", f"{len(rs)} הבדלים מ-RSRS:"))
    out.append(" ".join(rs))
    if sample.heteroplasmies:
        out.append("")
        out.append(T("Possible heteroplasmies (second peak, % of the main peak - check in the chromatogram):",
                     "הטרופלסמיות אפשריות (פסגה שנייה, באחוזים מהפסגה הראשית - לבדוק בכרומטוגרמה):") if sample.source == "ab1"
                   else T("Possible heteroplasmies (read counts):", "הטרופלסמיות אפשריות (מספר קריאות):"))
        out.append(", ".join(f"{p}(" + " ".join(f"{k}={v}" for k, v in c.items()) + ")" for p, c in sample.heteroplasmies))
    if sample.rescued:
        out.append("")
        out.append(T("Weak positions accepted because two reads agree (used for the result):",
                     "מיקומים חלשים שהתקבלו כי שתי קריאות מסכימות (משמשים לתוצאה):"))
        out.append(", ".join(f"{k}{v[0]} (q{'+q'.join(str(x) for x in v[1])})" for k, v in
                             sorted(sample.rescued.items(), key=lambda x: float(str(x[0])))))
    unc = uncertain_text(sample)
    if unc:
        out.append("")
        out.append(T(f"!! Differences read with WEAK quality - NOT used for the result ({len(unc)}):",
                     f"!! הבדלים שנקראו באיכות חלשה - לא משמשים לתוצאה ({len(unc)}):"))
        out.append(T("   They may be real or may be reading errors. Check them in the chromatogram, or with a second read.",
                     "   הם יכולים להיות אמיתיים או טעויות קריאה. כדאי לבדוק בכרומטוגרמה, או בקריאה נוספת."))
        out += ["   " + x for x in unc]
    if not sample.full:
        out.append("")
        out.append(T(f"Only {sample.n_covered()} positions were read well; the lists above include only them.",
                     f"רק {sample.n_covered()} מיקומים נקראו היטב, והרשימות למעלה כוללות רק אותם."))
        out.append(coverage_text(sample))
    return "\n".join(out)


HEAD = "■ "  # תחילת שורת כותרת בפירוט (מודגשת במסך)


def notes_lines(sample):
    """ההערות על הקובץ. הערות של קריאת סנגר מתחילות בשם הקריאה ("MITO.ab1: ...") - כאן השם מופיע פעם אחת
    ככותרת, וההערות שלה מתחתיו. כמה קריאות (למשל HVR1 + HVR2) - כל אחת בנפרד"""
    labels = getattr(sample, "read_labels", []) or []
    out, used = [], set()
    for label in labels:
        mine = [i for i, n in enumerate(sample.notes) if i not in used and n.startswith(label + ": ")]
        if not mine:
            continue
        out.append("  " + T("Read: ", "קריאה: ") + label)
        for i in mine:
            used.add(i)
            out.append("     - " + sample.notes[i][len(label) + 2:])
    out += ["  " + n for i, n in enumerate(sample.notes) if i not in used]
    return out


def full_report(mtree, sample, results):
    out = [f"{APP_NAME} {APP_VERSION} | YFull MTree {mtree.version}", "",
           "=" * 30 + " SUMMARY " + "=" * 30, plain_summary(mtree, sample, results), "",
           "=" * 30 + " TECHNICAL DETAILS " + "=" * 30,
           f"Sample: {sample.name}  (source: {sample.source})"]
    out += notes_lines(sample)
    out.append("")
    out.append("Top haplogroups:")
    for i, r in enumerate(results, start=1):
        out.append(f"{i:>3}. {r['name']:<18} score {r['score']:.4f}   found {r['found']}/{r['expected']}")
    out.append("")
    if results:
        out.append(f"Best branch: {results[0]['name']}")
        out.append(f"YFull: {yfull_mtree_link(results[0]['name'])}")
        ft_name, ft_link = ftdna_branch(mtree, results[0]["idx"])
        if ft_link:
            out.append(f"FTDNA: {ft_link}" + ("" if ft_name == results[0]["name"] else f"   (nearest branch with a classic name: {ft_name})"))
        out.append(safe_text(results))
        out.append("")
    if results:
        out.append(node_details(mtree, sample, results[0]["idx"]))
    out.append("")
    if REPORT_GROUPS:  # בממשק כבוי: הקבוצות היהודיות רק בלשונית "שושלות יהודיות"
        out.append(mb_groups_text(mtree, sample, results, full=True))
        out.append("")
    out.append("=" * 30 + " SAMPLE MUTATIONS " + "=" * 30)
    out.append(mutations_text(sample))
    return "\n".join(out)


def hsd_line(sample, haplogroup="?"):
    """שורה בפורמט hsd של Haplogrep"""
    return "\t".join([sample.name, "1-16569", haplogroup] + sample.mutation_list()) + "\n"


def yfull_mtree_link(name):
    return f"https://www.yfull.com/mtree/{name.replace('*', '')}/"


def ftdna_branch(mtree, idx):
    """
    השם של הענף בעץ של FTDNA (Mitotree). שמות של YFull שכוללים מקף (K1-a4b1b) או גרש (L3'4) או כוכבית
    הם שמות פנימיים של YFull שלא קיימים ב FTDNA, ולכן עולים בעץ עד הענף הקרוב שיש לו שם "קלאסי".
    מחזיר (שם, קישור)
    """
    while idx is not None and idx >= 0:
        name = mtree.names[idx]
        if not re.search(r"[-'*]", name):
            return name, f"https://discover.familytreedna.com/mtdna/{name}/classic"
        idx = mtree.parent[idx]
    return None, None


######################################################################################################
                    # טעינת הנתונים הבסיסיים
######################################################################################################

def load_base_data(files_dir):
    rcrs = load_rcrs()
    with open(os.path.join(files_dir, "mtda_mtree_version.txt"), "r", encoding="utf-8") as f:
        version = f.readline().strip()
    mtree = MTree(os.path.join(files_dir, "mtda_mtree.json"), version)
    mtree.compute_root_state(rcrs)
    return rcrs, mtree


######################################################################################################
                    # הרצה משורת הפקודה (בלי ממשק גרפי)
######################################################################################################
# python mtda_core.py file.bam [--out report.txt] [--fasta out.fasta]
# python mtda_core.py --mutations "73G 263G 16519C"

def run_cli(argv):
    import argparse
    ap = argparse.ArgumentParser(description="mt-dna-analyzer: find the mtDNA haplogroup on the YFull MTree")
    ap.add_argument("file", nargs="*", help="BAM / VCF / raw DNA / FASTA / AB1 file (several AB1 files of the same test are allowed)")
    ap.add_argument("--mutations", help='manual mutation list, e.g. "73G 263G 16519C"')
    ap.add_argument("--out", help="save the report to this file")
    ap.add_argument("--fasta", help="save the sample consensus sequence (rCRS coordinates) to this FASTA file")
    ap.add_argument("--hsd", help="save the mutations in Haplogrep hsd format")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--coverage", default=None,
                    help='what was tested (for --mutations and VCF): full / listed / ranges like "16024-16569,1-576" '
                         '/ HVR1 / HVR2 / "control region". Default: listed for --mutations, full for VCF')
    args = ap.parse_args(argv)
    files_dir = find_required_files_dir()
    if not files_dir:
        print("Required files are missing - downloading ...")
        failed = download_required_files()
        if failed:
            print("Download failed:\n" + "\n".join(failed))
            return 1
        files_dir = mtda_dir_path
    rcrs, mtree = load_base_data(files_dir)
    if args.mutations:
        sample = parse_mutation_list(args.mutations, rcrs, coverage=args.coverage or "listed")
    elif args.file:
        sample = load_sample(args.file if len(args.file) > 1 else args.file[0], rcrs,
                             progress=lambda t: print(t, file=sys.stderr), mtree=mtree, vcf_coverage=args.coverage or "full")
    else:
        ap.print_help()
        return 1
    results = score_tree(mtree, sample, top_n=args.top)
    report = full_report(mtree, sample, results)
    pop = load_population_summary(files_dir, mtree)
    if pop:
        report += "\n\n" + "".join(t for t, _ in population_segments(mtree, sample, results, pop)).rstrip()
    print(report)
    if args.out:
        Path(args.out).write_text(report + "\n", encoding="utf-8")
    if args.fasta:
        Path(args.fasta).write_text(sample.consensus_fasta(), encoding="utf-8")
    if args.hsd:
        Path(args.hsd).write_text(hsd_line(sample, results[0]["name"] if results else "?"), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(run_cli(sys.argv[1:]) or 0)
