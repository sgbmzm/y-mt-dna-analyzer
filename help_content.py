# טקסט העזרה של התוכנה (עברית ואנגלית). כל פריט: (כותרת, טקסט). מוצג בחלון העזרה, כל פריט בלשונית
HE = [
("איך מתחילים", """התוכנה מוצאת את הענף שלך בעץ של YFull: בקו האבהי הישיר (כרומוזום Y) ובקו האימהי הישיר (mtDNA).

1. לוחצים על "פתח קובץ דנ״א" ובוחרים את הקובץ הגולמי, כמו שהוא הגיע מחברת הבדיקה. אפשר גם קובץ ZIP בלי לחלץ אותו.
2. התוכנה מנתחת את הקו האבהי ואת הקו האימהי. כשיש בקובץ כמה דגימות, היא שואלת איזו מהן לנתח.
3. התוצאה מופיעה בלשונית "התוצאות שלי", ועם פרטים מלאים בלשוניות Y-DNA ו-mtDNA.

הקבצים שנתמכים:
- קובצי שבב של חברות הבדיקה (23andMe, Ancestry, MyHeritage, FTDNA ועוד).
- קובצי VCF (למשל Big Y או גנום מלא).
- קובצי BAM ו-CRAM של גנום מלא. מתוכם נקראים רק כרומוזום Y וה-mtDNA.
- ל-mtDNA גם קובצי FASTA. אפשר גם להקליד ביד מוטציות mtDNA, או ווריאנטים של Y-DNA (בתפריט "קובץ").

הקובץ לא נשלח לשום מקום. כל הניתוח נעשה במחשב שלך.

חשוב לדעת: התוצאות הן לפי העצים של YFull (YTree לקו האבהי, MTree לקו האימהי), בגרסה שפורסמה עד עכשיו. YFull מוסיפים ענפים כל הזמן. לכן אחרי עדכון של העץ, ניתוח חוזר של אותו קובץ עשוי לתת ענף צעיר יותר, בעיקר בקובצי VCF, BAM ו-CRAM. גרסת העץ כתובה בתחתית כל לשונית ובכל דוח שנשמר."""),
("הלשוניות", """התוצאות שלי: התקציר של שני הקווים, הענף, הגיל שלו ואיכות הנתונים.

Y-DNA (הקו האבהי) ו-mtDNA (הקו האימהי): לכל קו יש את אותו סידור:
- שם הענף בגדול.
- מתחתיו שורת הגיל: מתי הענף נוצר, ומתי חי האב המשותף האחרון (או האם המשותפת האחרונה) של כל מי שנבדק בו.
- שורת האמינות: ירוק כשהנתונים מתאימים לענף בלי סתירות. כתום כשכדאי לשים לב. אדום רק כשיש בעיה ממשית.
- כפתורים: כל הפרטים, פתיחת הענף באתרי YFull ו-FTDNA, ושמירה לקובץ.
- הגרסה של העץ שבשימוש מופיעה בתחתית הלשונית.

כפתורים נוספים בלשונית Y-DNA, כשנפתח קובץ:
- בקובצי BAM ו-CRAM בכיסוי נמוך ייתכן שתופיע גם השורה "כנראה גם ענף צעיר יותר: ... (סבירות כ-...%)". התוצאה הראשית לא משתנה.
- קובץ BAM או CRAM של אישה מקבל "אין בקובץ כרומוזום Y", ולא ענף.

חיפוש בעץ: מקלידים שם של מוטציה (למשל M253), מיקום גנומי או שם של ענף, ומקבלים איפה הוא נמצא בעץ. כשנפתח קובץ, מופיע גם מה מצבו אצלך. כשמקלידים כמה ענפים מופרדים בפסיק, מוצג הענף המשותף שלהם.
מוטציה שאינה בעץ של YFull (למשל כזו שנמצאת רק בעץ של FTDNA) מקבלת מיקום משוער: הענף הקרוב מעליה שכן נמצא בעץ של YFull, לפי העץ המאוחד של Open Y. התשובה אומרת שהמיקום משוער, וקבוצה יהודית מדווחת רק כשהענף הזה כבר נמצא בתוכה. כשהעץ המאוחד מפצל ענף עמוק יותר מהעץ של YFull, מופיעה על כך שורת מידע."""),
("שושלות יהודיות", """כל המידע על שושלות יהודיות נמצא בלשונית "שושלות יהודיות". בה נבדק אם הענף שלך שייך לאחת הקבוצות שבאתר jewishdna.net:
- בקו האבהי: הקבוצות של פרויקט "אבותינו" (AB).
- בקו האימהי: הקבוצות של JewishDNA.

התשובה היא אחת מאלה: שייך, אולי שייך, לא שייך, או שהענף שלך ישן מדי כדי לדעת (כשהקבוצות נמצאות בענפים צעירים יותר, והקובץ לא מגיע עד אליהם).
ליד כל קבוצה כתובות העדות של חבריה (אשכנזים, ספרדים, מזרחים ועוד), כמו באתר.
בכפתור "פרטים נוספים (למומחים)" שבלשונית מופיע ההסבר המלא: איזה ענף נבדק, ולמה התשובה ודאית או לא ודאית.

ענפי כוהנים ולוויים: באותה לשונית מופיע גם אם הענף שלך נמצא בתוך ענף שמשויך לכוהנים או ללוויים לפי האתר "לבית אבותם", עם התפוצה והגיל.
בלשונית "חיפוש בעץ" מופיע המידע הזה במסגרת נפרדת, "שושלות יהודיות", בתחתית התשובה.

זה מידע גנטי על הקו הישיר בלבד (אבא של אבא..., או אמא של אמא...). הוא לא קובע שום דבר מעבר לזה."""),
("עדכונים ונתונים", """פעם ביום, כשיש אינטרנט, התוכנה בודקת אם יש גרסה חדשה של התוכנה, של העצים או של רשימת ענפי הכוהנים והלוויים. כשיש, מופיע פס עדכון בראש החלון.
אפשר לבדוק גם ידנית: בתפריט "נתונים והגדרות" > "בדיקת עדכונים".

שם אפשר גם לעדכן את העצים ואת הקבצים של כל קו, ולפתוח את תיקיית הנתונים.

ל-CRAM צריך את קובץ הרפרנס המדויק שאיתו הוא נוצר. כשהוא חסר, התוכנה שואלת אם להוריד אותו מ-EBI או לבחור קובץ שכבר יש לך. היא לא מורידה כלום בלי אישור."""),
("דיווח על בעיה", """כשמשהו לא עובד:
1. בתפריט "נתונים והגדרות" פותחים את "יומן שגיאות" (ואם התוכנה נתקעה או הייתה איטית, גם את "יומן האטות").
2. פותחים דיווח חדש בדף הבעיות של התוכנה ב-GitHub:
   https://github.com/sgbmzm/y-mt-dna-analyzer/issues
3. כותבים מה עשית, מה ציפית שיקרה ומה קרה בפועל, ומצרפים את היומן ותמונת מסך.

לא לצרף את קובץ הדנ״א עצמו. אם צריך אותו, המפתח יבקש."""),
]

EN = [
("Getting started", """The program finds your branch on the YFull tree, for the direct paternal line (Y chromosome) and the direct maternal line (mtDNA).

1. Click "Open DNA file" and choose the raw file as you received it from the testing company. A ZIP file works without extracting it.
2. The program analyzes both lines. If the file holds several samples, it asks which one to analyze.
3. The result appears in the "My results" tab, with full details in the Y-DNA and mtDNA tabs.

Supported files:
- Chip files from testing companies (23andMe, Ancestry, MyHeritage, FTDNA and others).
- VCF files (for example Big Y or whole genome).
- Whole-genome BAM and CRAM files. Only the Y chromosome and the mtDNA are read.
- For mtDNA also FASTA files. You can also type by hand mtDNA mutations, or Y-DNA SNPs (File menu).

Your file is not sent anywhere. All the analysis runs on your computer.

Good to know: the results follow the YFull trees (YTree for the paternal line, MTree for the maternal line), in the version published so far. YFull keep adding branches, so after a tree update the same file analyzed again may get a younger branch - mostly VCF, BAM and CRAM files. The tree version is shown at the bottom of each tab and in every saved report."""),
("The tabs", """My results: a summary of both lines - the branch, its age and the data quality.

Y-DNA (paternal line) and mtDNA (maternal line) have the same layout:
- The branch name in large letters.
- Below it the age line: when the branch formed, and when the last common ancestor of everyone tested in it lived.
- The reliability line: green when the data fit the branch without contradictions, orange when something deserves attention, red only for a real problem.
- Buttons: all details, open the branch on YFull and FTDNA, and save to a file.
- The tree version in use is shown at the bottom of the tab.

More in the Y-DNA tab, when a file is open:
- In low-coverage BAM and CRAM files a line "Probably also a younger branch: ... (likelihood about ...%)" may appear. The main result does not change.
- A woman's BAM or CRAM file gets "no Y chromosome in this file", not a branch.

Search the tree: type a mutation name (for example M253), a genomic position or a branch name, and see where it sits on the tree. When a file is open, you also see its state in your sample. Type several branches separated by commas to see their common branch.
A mutation that is not on the YFull tree (for example one that is only on the FTDNA tree) gets an approximate location: the nearest branch above it that is on the YFull tree, according to the merged tree of Open Y. The answer says that the location is approximate, and a Jewish group is reported only when that branch is already inside it. When the merged tree splits a branch deeper than the YFull tree does, an information line says so."""),
("Jewish lineages", """All the information on Jewish lineages is in the "Jewish lineages" tab. It checks whether your branch belongs to one of the groups listed on jewishdna.net:
- Paternal line: the "Avotaynu" (AB) project groups.
- Maternal line: the JewishDNA groups.

The answer is one of: belongs, may belong, does not belong, or your branch is too old to tell (the groups sit on younger branches that your file does not reach).
Each group lists the communities of its members (Ashkenazi, Sephardic, Mizrahi and others), as on the site.
"More details (experts)" in that tab shows the full explanation: which branch was checked, and why the answer is or is not certain.

Kohen and Levite branches: the same tab shows whether your branch is inside a branch linked to Kohanim or Levites on the "Leveitavotam" site, with its distribution and age.
In the "Search the tree" tab this information appears in a separate "Jewish lineages" frame at the bottom of the answer.

This is genetic information about the direct line only (father's father..., or mother's mother...). It does not determine anything beyond that."""),
("Updates and data", """Once a day, when online, the program checks for a new version of the program, the trees or the Kohen and Levite branch list. If there is one, an update bar appears at the top of the window.
You can also check by hand: "Data & settings" menu > "Check for updates".

That menu also updates the trees and files of each line, and opens the data folder.

A CRAM file needs the exact reference it was made with. If it is missing, the program asks whether to download it from EBI or to choose a file you already have. Nothing is downloaded without your approval."""),
("Reporting a problem", """When something does not work:
1. In the "Data & settings" menu open the "Error log" (and if the program froze or was slow, also the "Slowdown log").
2. Open a new report on the program's GitHub issues page:
   https://github.com/sgbmzm/y-mt-dna-analyzer/issues
3. Write what you did, what you expected and what happened, and attach the log and a screenshot.

Do not attach the DNA file itself. If it is needed, the developer will ask."""),
]


# בלי קובצי הקבוצות (אבותינו / אמותינו) - העזרה מתארת רק מה שמופיע בפועל
NO_GROUPS_HE = """בלשונית "שושלות יהודיות" מופיעים הענף שלך בכל אחד מהקווים, וכפתורים לאתרים שבהם אפשר לבדוק:
- הקבוצות היהודיות בקו האבהי ובקו האימהי: באתר JewishDNA ‏(jewishdna.net). מחפשים שם את הענף שלך.
- ענפי כוהנים ולוויים: התוכנה בודקת אם הענף שלך נמצא בתוך ענף שמשויך לכוהנים או ללוויים לפי האתר "לבית אבותם", ומציגה את התפוצה והגיל.
בלשונית "חיפוש בעץ" מופיע המידע על ענפי הכוהנים והלוויים במסגרת נפרדת, "שושלות יהודיות", בתחתית התשובה.

זה מידע גנטי על הקו הישיר בלבד (אבא של אבא..., או אמא של אמא...). הוא לא קובע שום דבר מעבר לזה."""
NO_GROUPS_EN = """The "Jewish lineages" tab shows your branch on each line, and buttons to the sites where you can check:
- The Jewish groups on the paternal and maternal lines: on the JewishDNA site (jewishdna.net). Look for your branch there.
- Kohen and Levite branches: the program checks whether your branch is inside a branch linked to Kohanim or Levites on the "Leveitavotam" site, with its distribution and age.
In the "Search the tree" tab the Kohen and Levite information appears in a separate "Jewish lineages" frame at the bottom of the answer.

This is genetic information about the direct line only (father's father..., or mother's mother...). It does not determine anything beyond that."""


def sections(he, groups_present):
    """פרקי העזרה. groups_present: יש במחשב לפחות אחד מקובצי הקבוצות"""
    out = list(HE if he else EN)
    if not groups_present:
        title = "שושלות יהודיות" if he else "Jewish lineages"
        out = [(t, (NO_GROUPS_HE if he else NO_GROUPS_EN) if t == title else body) for t, body in out]
    return out
