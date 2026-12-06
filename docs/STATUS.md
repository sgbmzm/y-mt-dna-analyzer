# מצב הפרויקט - y-mt-dna-analyzer

עודכן: 2026-12-02. קובץ זה מתאר איפה הפרויקט עומד ומה עוד פתוח, כדי שמי שממשיך (אדם או בינה מלאכותית) לא יתחיל מאפס.
רשימת השינויים לפי גרסה: `CHANGELOG.md`.

## המאגר
- **המאגר היחיד:** `sgbmzm/y-mt-dna-analyzer` (ציבורי). עד 2026-12-02 היו שני מאגרים:
  `y-dna-analyzer` (החלק של Y, ישן) ו-`y-mt-dna-analyzer` (התוכנה המשולבת). התוכן של המשולבת הועבר למאגר של
  `y-dna-analyzer`, בלי שום שארית מהתוכן הישן (גם לא בהיסטוריה, בתגיות או בקבצי ה-Release), ואחר כך הוא קיבל את
  השם `y-mt-dna-analyzer`. המאגר המשולב הקודם נמחק. כל הכתובות בקוד (`sgbmzm/y-mt-dna-analyzer`) נכונות.
- **הענף main** - הקוד. **ענפי תוצאות בדיקה** (נכתבים מחדש בכל בדיקה): `gui-test-results`, `mac-test-results`,
  `android-test-results`.
- **Releases:**
  - `required_large_files` - קבצי הנתונים הגדולים (עץ YFull ל-Y ול-mtDNA, Msnps_hg38 והגרסה הקודמת שלו).
    מתעדכנים אוטומטית (`update_yfull_tree.yml`, `update_yfull_mtree.yml`, `update_Msnps_hg38.yml`).
  - `v1.0.0` - הגרסה הרשמית הראשונה (Windows, Linux, Mac). גרסה רשמית לא נדרסת: לבנייה רשמית הבאה מעלים קודם את
    `APP_VERSION` ב-`app_version.py`.
  - `auto-build` - בנייה לא רשמית (Windows, Linux), כל בנייה מחליפה את הקודמת. ייווצר בבנייה הלא רשמית הראשונה.
- **בנייה:** `build_all_systems.yml` (official = true / false), `build_android.yml` (APK). לא מריצים בנייה בלי
  שהמשתמש ביקש.

## התוכנה
- `y-mt-dna-analyzer.py` - החלון הראשי (התוכנה היחידה; התוכנות הנפרדות לכל קו נמחקו).
- `tab_y.py` + `yda_core.py` - Y-DNA. `tab_mt.py` + `mtda_core.py` - mtDNA.
- `progress_bar.py` - הפס שבראש החלון: הקובץ, השלבים, מה קורה עכשיו, והתוצאה הנוכחית של כל קו ומאיפה היא
  (אזהרה כתומה כשהקווים ממקורות שונים).
- `ui_wait.py` - חישוב ארוך בתהליך צדדי, כשהחלון ממשיך להתעדכן.
- `freeze_log.py` - יומן האטות: כשהחלון לא מגיב יותר מ-2 שניות נרשם לקובץ `freeze_log.txt` (בתיקיית הנתונים)
  כמה זמן ובאיזה חלק של התוכנה. נפתח מ"קבצים נפרדים..." -> "יומן האטות". **כך מאתרים קפיאות אצל המשתמש** -
  לא לנחש, לבקש ממנו את היומן.
- `hebrew_ui.py` - עברית בכל החלונות, דרך החבילה `tk-hebrew-fix` (PyPI, `>=0.5.2`, בלי גבול עליון).
  הכללים של החבילה (לא לשבור שום דבר שעבד; גופנים בווינדוס) נמצאים במאגר `sgbmzm/tk_hebrew_fix`.
- `android/` - אפליקציית אנדרואיד (Kotlin + Chaquopy) שמשתמשת באותם `yda_core.py` / `mtda_core.py`.

## החלטות חשובות (שלא יבוטלו בטעות)
- **ענף Y:** yclade מחשב לפי החיוביים בלבד. השליליים משמשים רק לבדיקה שנייה (`negatives_check`), עם רעיונות של
  Clade Finder של YSEQ: כל ענף במסלול נשפט לבד (חלק החיוביים, מ-1- עד 1+), **בלי** משקל לפי מספר הווריאנטים של
  הענף (נבדק: זה העדיף ענפים ישנים עם אלפי ווריאנטים על סמך חיובי אחד). שליליים בענף האחרון עצמו לא נספרים;
  כשבענף האחרון יותר שליליים מחיוביים - עולים לענף שמעליו. כוכבית (פרגרופ) כשכל תתי-הענפים שנבדקו שליליים.
- **מסך התוצאה של Y:** בלי מספרי חיוביים / שליליים (הם גרמו לחשוב שהתוצאה לא נכונה). שורה ירוקה כשהווריאנטים
  תומכים בענף; אזהרה אדומה רק בסתירה ממשית (ענף במסלול שכולו שלילי). שליליים מפוזרים (כנראה טעויות קריאה) -
  רק בחלון "כל הפרטים", עם הסבר "מה המשמעות של הווריאנטים השליליים".
- **ניסוח הקבוצות היהודיות:** בלי "מעל / מתחת" (לא היה ברור לאיזה כיוון). "הענף ישן מדי: בתתי-הענפים שלו יש N
  קבוצות יהודיות, והקובץ לא מגיע עד אף אחת מהן"; "בקו של AB-X, אבל החלק היהודי שלה הוא תת-ענף צעיר יותר".
- **השפה** מוחלפת רק בכפתור "עברית / English" של החלון הראשי, בלי הודעת אזהרה.
- **גופנים בווינדוס:** Arial (לא David ולא Courier) בכל טקסט שיכול להיות בו עברית מעורבת.

- **CRAM (גרסה 1.1.0):** samtools מצורף לחבילה; מה־CRAM מחלצים רק Y ו־MT ל־BAM זמני, ומשם המנועים הקיימים של BAM.
  הייחוס נבדק לפי MD5. אין אפליקציה או ענף נפרדים ("Plus" מוזג ל־main). קבוצות היהודיות בחלון נפרד; תנאי השימוש - פס בראש החלון.
  רצף ייחוס חסר: הורדה מ־EBI רק אחרי הודעה ואישור (נשלח רק ה־MD5); לכן לאנדרואיד יש הרשאת אינטרנט.

- **קבוצות אבותינו / אמותינו - בחלון נפרד, בכפתור צמוד לתוצאה (לא במסך הראשי).** הסיבה: לחלק מהמשתמשים הקבוצות
  לא מעניינות, והתוצאה הראשית צריכה להישאר נקייה. לא להחזיר אותן למסך הראשי.
- **מבנה הלשוניות:** התוצאה למעלה, מתחתיה שורת כפתורים אחידה בשתי הלשוניות (הקבוצות ראשון), פרטים טכניים בצד / בקטן.
  מה שלמומחים (טבלת הענפים המועמדים) - נפתח בכפתור. משתמש פשוט רואה תוצאה; מי שמבין - מוצא הכל בלחיצה.
- **שפה:** בפתיחה הראשונה - שפת מערכת ההפעלה; אחר כך מה שהמשתמש בחר.

- **אנדרואיד מוקפא (החלטה מ־5.12.2026):** לא מקדמים את אפליקציית האנדרואיד עד שהתוכנה למחשב תסתיים ותהיה יציבה.
  עד אז לא מפרסמים גרסה חדשה של האנדרואיד. מנועי החישוב משותפים, אבל המסכים והניסוחים של אנדרואיד עדיין ישנים.

## מה נבדק ואיך
- `tests/freeze_timing.py` - מדידה איזה שלב עוצר את החלון (קובץ 23andMe מלאכותי, ונתונים בגודל BAM גדול). רץ גם
  בווינדוס בתוך `test_gui_windows.yml`.
- `test_gui_windows.yml`, `test_mac.yml`, `test_android.yml` - צילומי מסך לענפי תוצאות הבדיקה.
- 2026-12-02: אפליקציית האנדרואיד נבדקה באמולטור (`test_android.yml`) עם תוצאת ה-Y החדשה - עובדת.

## פתוח
- **CRAM:** לבדוק עם קובץ CRAM אמיתי (MyHeritage ואחרים). אנדרואיד: הקריאה הישירה (`/proc/self/fd`, בלי העתקה) נבדקה
  רק בלינוקס (אותו מנגנון) - לבדוק בטלפון אמיתי, עם קובץ מהזיכרון הפנימי ומ־Google Drive (שם צפויה העתקה).
- **Y בכיסוי נמוך (אחרי הפרסום, גרסה 1.3) - הוחלט על גישה של סבירות לכל ענף, במקום רמות ספים:**
  1. כל קריאה נספרת לפי האיכות שלה (BaseQ / MAPQ = הסיכוי לטעות), בלי ספים קשיחים. רצפה אחת בלבד: איכות מיפוי
     נמוכה מאוד ואזורים חוזרניים לא נספרים (שם הטעות לא אקראית).
  2. הראיות מצטברות ברמת הענף (כל ה-SNP השקולים שלו), ויורדים בעץ רק כשסבירות תת-הענף גבוהה (למשל 95%).
     כמו pathPhynder (דנ״א עתיק).
  3. קודם מדידה: BAM איכותי עם ענף ידוע, מוחלש לכמה עומקים - האם הענף נכון והאם האחוזים אמינים (95% צודק ~95 פעמים מ-100).
  4. בהתחלה רק שורה נוספת ("כנראה גם ענף צעיר יותר: ..., סבירות כ־X%") - התוצאה הראשית ובדיקת התוצאות לא משתנות.
  Y בלבד (ב-mt הכיסוי גבוה; שם הבעיה היא הטרופלזמיה). התכנית הקודמת (רמות ספים 30/20, 20/15, 10/10)
  ב־`docs/plus-low-coverage-handoff.md` - לרקע בלבד.
- **לבדוק עם הקבצים האמיתיים של המשתמש** (נבדק רק עם נתונים מלאכותיים): BAM גדול (30x), וההשוואה המהירה
  בלשונית "הרצף שלך" (המאגר שלה רק אצל המשתמש - לא הושוותה התוצאה לפני / אחרי על נתונים אמיתיים).
  אם משהו איטי - יומן ההאטות יראה איפה.
- **בנייה ל-Raspberry Pi** (32 או 64 ביט) - לא הוחלט.
- **הרצות ישנות ברשימת ה-Actions** ממה שהיה במאגר לפני המעבר - לא מזיקות, אפשר למחוק אם רוצים.
- **tk_hebrew_fix** (מאגר נפרד): רעיון לא מפורסם - לזרז את `line_fits` בבדיקת גבולות בבתים לפני החישוב המלא.
  לא נחוץ כרגע (התוכנה כבר לא קוראת לו על כל מילה); אם עושים - גרסה 0.5.3 לפי הכללים של המאגר ההוא.

## Planned (decided 2026-12-06)
- **30 - Kohen clusters defined only by FTDNA (before release):** test the defining SNP itself (e.g. FTF36387 =
  chrY:16567397 A>G, from `Msnps_hg38`, offline) instead of "nearest YFull branch". Positive -> inside; negative ->
  not; not tested in the file -> "your file does not reach deep enough".
- **31 - Button "Check the branch on the FTDNA Discover tree (internet)" under the Y result (after release):**
  only on click. Downloads `discover.familytreedna.com/resources/classictree-y/<branch>.json` of the branch already
  found on YFull (small file; big haplogroups are truncated there), maps the SNP names to positions with
  `Msnps_hg38`, and goes down while the sample is positive. One extra line: "FTDNA tree: J-FT22684 (2 testers,
  Ukraine)". Only the branch name is sent, never the file. Not an official API - if it fails: "not available".
  Check FTDNA's terms of use first.
- **32 - Private mutations (after release):** VCF and high-coverage BAM: derived positions in reliable Y regions
  that are not on the YFull tree; mark those that already have a name in `Msnps_hg38` (probably on the FTDNA tree);
  keep the list and after a tree update say which ones entered the tree.
- **33 - Reminder to analyze again after a tree update** (VCF / BAM / CRAM, which cover all of Y).

## Pre-release checklist (1.2.0)
- [ ] **29 - BAM/CRAM of a woman gets a fake Y branch.** In the 1000 Genomes measurement (`lowcov_measure.yml`)
      NA18939 and NA20502 (~1M reads mis-mapped to chrY, vs ~6M in men) got J-Z8344 / C-F2613, and a different
      branch in every downsampling. Fix: count reads in the male-specific (X-degenerate) regions of Y; almost none ->
      "no Y in the file (probably a woman's file)". Then re-run a short measurement: the 2 women at full coverage,
      3 men at full and 1% (~15-20 minutes).
- [ ] Windows at 125% and 150% display scaling: nothing cut off (tabs, buttons, groups window, Help).
- [ ] Mac build opens and analyzes a file (test_mac.yml).
- [ ] The owner's real files: 23andMe / MyHeritage chip, Big Y VCF, WGS BAM and CRAM - same results as before.
- [ ] `tests/results_check.py` prints "results unchanged".
- [ ] English UI pass: no Hebrew-only or English-only messages.
- [ ] README screenshots match the current window.
- [ ] Official build only after the owner says to publish (desktop only; Android stays frozen).
