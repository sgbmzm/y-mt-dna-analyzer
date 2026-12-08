# התאמה בין התוכנה למחשב לאפליקציית האנדרואיד

כל פריט תפריט וכל כפתור של התוכנה למחשב, ומה הוא באנדרואיד.
`tests/parity_check.py` בודק את הטבלה הזו בכל דחיפה (`parity_check.yml`), ונכשל כש:
- נוסף למחשב פריט או כפתור שאין לו שורה כאן;
- שם אנדרואיד שבטבלה (בתוך `...`) לא נמצא ב-`MainActivity.kt`;
- בטבלה יש שורה של פריט שכבר לא קיים במחשב.

עמודת האנדרואיד: השם באפליקציה (בתוך `...`), או **computer only** (עם הסיבה), או **off in both** (כבוי בשתיהן), או **missing** (פער ידוע - לתקן).
השמות כתובים באנגלית, בדיוק כמו בקוד (גם `\n`).

## התפריטים

| המחשב | אנדרואיד | הערה |
|---|---|---|
| `Open DNA file...` | `Open DNA file...` | |
| `Open a file for Y-DNA only...` | `Open a file for Y-DNA only...` | |
| `Open a file for mtDNA only...` | `Open a file for mtDNA only...` | |
| `Type Y-DNA SNPs...` | `Type Y-DNA SNPs...` | |
| `Type mtDNA mutations / paste a sequence...` | `Type mtDNA mutations / paste a sequence...` | |
| `Save the Y and MT extracted from CRAM as BAM...` | `Save the Y and MT extracted from CRAM as BAM...` | |
| `Save the Y-DNA branches to TXT...` | `Save the Y-DNA branches to TXT...` | |
| `Save the full mtDNA report to TXT...` | `Save the full mtDNA report to TXT...` | |
| `Export the mtDNA sequence (FASTA)...` | `Export the mtDNA sequence (FASTA)...` | |
| `Export mtDNA for Haplogrep (HSD)...` | `Export mtDNA for Haplogrep (HSD)...` | |
| `Clear the sample` | `Clear the sample` | |
| `Exit` | computer only | בטלפון יוצאים בכפתור "חזרה" של המכשיר |
| `Search the tree (mutation / position / branch)` | `Search the tree (mutation / position / branch)` | |
| `mtDNA candidate branches table (experts)` | `mtDNA candidate branches table (experts)` | |
| `Y-DNA details (experts)` | `Y-DNA details (experts)` | |
| `mtDNA details (experts)` | `mtDNA details (experts)` | |
| `Check for updates` | `Check for a new version` | באנדרואיד רק גרסה חדשה של האפליקציה: העצים באים בתוכה (החלטה מ-8.12.2026) |
| `Update all trees and files` | computer only | באנדרואיד העצים באים בתוך האפליקציה ומתעדכנים עם גרסה חדשה שלה (החלטה מ-8.12.2026; לחזור לזה אם יידרש) |
| `Open the data folder` | computer only | אין בטלפון תיקייה שהמשתמש פותח; במקומה `Added data files...` |
| `Slowdown log (to send to the developer)` | computer only | מודד האטות של חלון המחשב (tkinter) |
| `Error log` | `Error log (to send to the developer)` | |
| `Help` | `Help` | |
| `About` | `About` | |

## כפתורים וחלונות

| המחשב | אנדרואיד | הערה |
|---|---|---|
| `Open DNA file` | `Open DNA file (Y + mtDNA)` | בראש המסך, וגם `Open DNA file` במסך הפתיחה |
| `Search` | `Search` | בחלון "חיפוש בעץ" |
| `All details` | `All details` | בכרטיסים של "התוצאות שלי" |
| `Analyze` | `Several samples in the file - choose one` | קובץ VCF עם כמה אנשים: באנדרואיד הבחירה ברשימה |
| `Cancel` | `Cancel` | ביטול טעינת CRAM והורדה מ-EBI באמצע (כמו במחשב: רק בשתי הפעולות האלה) |
| `Save Y + MT\nas BAM` | `Save the Y and MT extracted from CRAM as BAM...` | באנדרואיד בתפריט "קובץ" |
| `Find branch` | `Find branch` | |
| `Details (for experts)` | `Details (for experts)` | |
| `Open in YFull` | `Open in YFull` | |
| `Open in FTDNA Discover` | `Open in FTDNA Discover` | |
| `Check the branch on the FTDNA Discover tree\n(needs internet)` | off in both | כבוי גם במחשב (`FTDNA_DESCEND_ENABLED = False`): תנאי השימוש של FTDNA אוסרים גישה אוטומטית. אם יופעל - להוסיף גם לאנדרואיד |
| `Save branches to TXT` | `Save the Y-DNA branches to TXT...` | באנדרואיד בתפריט "קובץ" |
| `Only the positions in my list (everything else is unknown)  - the safe choice` | `Only the positions in my list (everything else is unknown)  - the safe choice` | |
| `The FULL mitochondrial sequence (every position not in the list is like rCRS)` | `The FULL mitochondrial sequence (every position not in the list is like rCRS)` | |
| `These ranges (inside them, positions not in the list are like rCRS):` | `These ranges (inside them, positions not in the list are like rCRS):` | עם כפתורים ל-HVR1 / HVR2 / אזור הבקרה, כמו במחשב |
| `Find haplogroup` | `Find haplogroup` | |
| `Open in YFull MTree` | `Open in YFull MTree` | |
| `Candidate branches table (experts)` | `Candidate branches (experts)` | לשונית במסך mtDNA |
| `Paste` | computer only | בטלפון הדבקה מובנית בכל שדה טקסט |
| `Check` | `Search the tree (mutation / position / branch)` | בדיקת הפלוגרופ / מיקום / מוטציה מול הדגימה: באנדרואיד ב"חיפוש בעץ" כשקובץ פתוח (אותו קוד משותף: `mt_search_lookup`) |

## רק באנדרואיד (לא נבדק אוטומטית)
- `Y-DNA candidate branches (experts)...` - רשימה שבוחרים ממנה ענף (במחשב: טבלה בחלון הפירוט).
- `Add a data file (...)` / `Added data files...` - במחשב שמים את הקובץ בתיקיית הנתונים.
- `Check for a new version` - במחשב חלק מ"בדיקת עדכונים".
