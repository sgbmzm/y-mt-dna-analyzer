# מצב הפרויקט - y-mt-dna-analyzer

עודכן: 2026-12-22. קובץ זה מתאר איפה הפרויקט עומד ומה עוד פתוח, כדי שמי שממשיך (אדם או בינה מלאכותית) לא יתחיל מאפס.
רשימת השינויים לפי גרסה: `CHANGELOG.md`.

## המאגר
- **המאגר היחיד:** `sgbmzm/y-mt-dna-analyzer` (ציבורי). עד 2026-12-02 היו שני מאגרים:
  `y-dna-analyzer` (החלק של Y, ישן) ו-`y-mt-dna-analyzer` (התוכנה המשולבת). התוכן של המשולבת הועבר למאגר של
  `y-dna-analyzer`, בלי שום שארית מהתוכן הישן (גם לא בהיסטוריה, בתגיות או בקבצי ה-Release), ואחר כך הוא קיבל את
  השם `y-mt-dna-analyzer`. המאגר המשולב הקודם נמחק. כל הכתובות בקוד (`sgbmzm/y-mt-dna-analyzer`) נכונות.
- **הענף main** - הענף היחיד (בקשת המשתמש, 2026-12-08: בלי ענפים מיותרים). עובדים ישר על main.
  **תוצאות הבדיקות** (צילומי מסך, יומנים) נשמרות כקבצים של ההרצה עצמה (Actions -> ההרצה -> Artifacts, 30 יום):
  `gui-test-results`, `mac-test-results`, `android-test-results`, `lowcov-results`. הורדה מהשורה:
  `gh api repos/sgbmzm/y-mt-dna-analyzer/actions/runs/<run>/artifacts` ואז `.../actions/artifacts/<id>/zip`.
- **Releases:**
  - `required_large_files` - קבצי הנתונים הגדולים (עץ YFull ל-Y ול-mtDNA, Msnps_hg38 והגרסה הקודמת שלו).
    מתעדכנים אוטומטית (`update_yfull_tree.yml`, `update_yfull_mtree.yml`, `update_Msnps_hg38.yml`).
  - `vX.Y.Z` - גרסאות רשמיות (Windows, Linux, Mac, Android). גרסה רשמית לא נדרסת: לבנייה רשמית הבאה מעלים קודם את
    `APP_VERSION` ב-`app_version.py`. הגרסה האחרונה: `releases/latest`.
  - `auto-build` - בנייה לא רשמית (Windows, Linux), כל בנייה מחליפה את הקודמת.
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
- `hebrew_ui.py` - עברית בכל החלונות, דרך החבילה `tk-hebrew-fix` (PyPI, `>=0.8`, בלי גבול עליון).
  הכללים של החבילה (לא לשבור שום דבר שעבד; גופנים בווינדוס) נמצאים במאגר `sgbmzm/tk_hebrew_fix`.
- `input_limits.py` - גבולות האורך של שדות ההקלדה וההדבקה (משותף למחשב ולאנדרואיד).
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

- **שושלות יהודיות (קבוצות אבותינו / אמותינו, ענפי כוהנים ולוויים) - בלשונית נפרדת בלבד**, לא במסך "התוצאות שלי"
  ולא בלשוניות של Y / mtDNA. הסיבה: לחלק מהמשתמשים זה לא מעניין, והתוצאה הראשית צריכה להישאר נקייה.
  רשימות הקבוצות של JewishDNA לא מופצות עם התוכנה; בלעדיהן - קישורים לאתר.
- **מבנה הלשוניות:** התוצאה למעלה, מתחתיה שורת כפתורים אחידה בשתי הלשוניות (הקבוצות ראשון), פרטים טכניים בצד / בקטן.
  מה שלמומחים (טבלת הענפים המועמדים) - נפתח בכפתור. משתמש פשוט רואה תוצאה; מי שמבין - מוצא הכל בלחיצה.
- **שפה:** בפתיחה הראשונה - שפת מערכת ההפעלה; אחר כך מה שהמשתמש בחר.

- **אנדרואיד (מ־1.2.1):** מתקדם יחד עם התוכנה למחשב, ומטרתו להיות ברמה שלה (ראה "Now" למטה).
  מנועי החישוב משותפים; המסכים כתובים בנפרד (Kotlin).

## מה נבדק ואיך
- `tests/freeze_timing.py` - מדידה איזה שלב עוצר את החלון (קובץ 23andMe מלאכותי, ונתונים בגודל BAM גדול). רץ גם
  בווינדוס בתוך `test_gui_windows.yml`.
- `test_gui_windows.yml`, `test_mac.yml`, `test_android.yml` - צילומי מסך לענפי תוצאות הבדיקה.
- 2026-12-02: אפליקציית האנדרואיד נבדקה באמולטור (`test_android.yml`) עם תוצאת ה-Y החדשה - עובדת.

## פתוח
- **קטן, נראה בצילומים של 1.3.0 (ראה קלוד, לא חדש בגרסה זו):** במק הכיתוב הלבן על הכפתור "פתח קובץ דנ״א" כמעט לא נראה (מק
  מתעלם מצבע הרקע של הכפתור); באנדרואיד במסך צר הכיתוב `hg19` בחיפוש נשבר לשתי שורות.
- **אחרי 1.2.3 (2026-12-08):** לנסות בטלפון אמיתי: הקלדת טווחים במוטציות mtDNA, וכפתור "ביטול" בטעינת CRAM / הורדה מ-EBI (לא צולמו באמולטור).
  פתוח מ-`to_do.txt`: "בעיה ברפרנס לאבותינו 5 Y14891" - לא נבדק עדיין.
  מחשב, ווריאנטים של Y שהוקלדו: בלשונית "שושלות יהודיות" ענפי הכוהנים והלוויים כותבים "עוד אין תוצאה בקו האבהי"
  למרות שיש תוצאה (J-Z435 בבדיקת החלונות). לבדוק גם באנדרואיד.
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

## Open Y bridge (mutations that are not on the YFull tree) - released in 1.3.0
- Measured on the data: of the 46,234 mutations whose FTDNA branch is named after them and that are missing from YFull,
  the merged tree of Open Y covers 45,138 (97.6%); YBrowse's own branch column covers only about 11%, so it was not used.
  Hiding a known branch and asking for its parent gave the right answer in about 98% of 38,630 checks (about 1.7% wrong),
  which is why the answer is marked as approximate and is used only when the mutation is not on the YFull tree itself
  (there, Open Y agreed with YFull in 98.5% of checks and added nothing).
- The table is built in `update_yfull_tree.yml` with every tree update (and manually with `rebuild_bridge`), and is kept
  in the `required_large_files` release like the trees. It is NOT in git (`.gitignore`).
- Open Y's own terms: non-commercial use, with credit to the project and the site, and the author asks to be told.
  Open Y also writes that FTDNA, YFull, TheYTree and YBrowse keep all rights to their data, and that FTDNA's JSON link
  is not published until it is clear how FTDNA wants it circulated. Credit is given in About and README, and the program
  does not access FTDNA's site automatically. The user decided not to write to anyone about it (2026-12-22).
- Still open: the information line about deeper FTDNA sub-branches is only in "Search the tree"; it could also be added
  to the main result of a DNA file.

## מקלדת עברית והדבקה של טקסט ענק (22/12/2026) - יצא בגרסה 1.3.0
**בקשת המשתמש:** שאי אפשר יהיה להדביק בטעות טקסט של מאות עמודים ולתקוע את התוכנה; ושהקיצורים יעבדו גם במקלדת עברית.

- **מקלדת עברית:** `htk.fix_shortcuts(root)` מיד אחרי יצירת החלון ב-`main()` (לא ב-`hebrew_ui.install()`, שרץ לפני שיש
  חלון; החלפת שפה פותחת חלון חדש, וגם הוא צריך את הקריאה). דורש `tk-hebrew-fix>=0.8`.
- **גבולות ההדבקה** כתובים רק ב-`input_limits.py`, משותף למחשב ולאנדרואיד: חיפוש 2,000 תווים, ווריאנטים של Y 100,000,
  מוטציות / רצף mtDNA ‏20,000, טווחים 500. במחשב: `hebrew_ui.limit_paste`. באנדרואיד: `limitInput` ב-`MainActivity.kt`.
  **כל שדה הקלדה חדש צריך לקבל גבול.**
- **הטקסט נדחה כולו ולא נחתך** (לא לשנות): רשימת מוטציות או רצף שנחתכו באמצע היו נותנים תוצאה שגויה בלי שיודעים.
- חלון המוטציות של mtDNA מכניס לבד רשימה שנמצאת בלוח; גם שם טקסט ארוך מדי לא נכנס.
- טקסט רגיל שהודבק כמוטציות: עד 20 הערות "לא מובן" ועוד שורת סיכום, ולא אלפי שורות.
- **רצף מודבק מיושר ברקע** (`ui_wait`), ובינתיים אי אפשר לפתוח קובץ או להחליף שפה (`progress_bar.busy`).

**מדידות של קלוד (לינוקס, Tk 8.6):** חלון טקסט עם מיליון תווים קפא 42 שניות אחרי הקלדת תו אחד; עם 100,000 - 0.4 שנייה.
רצף mtDNA מלא: כ-60 שניות של חישוב, שקודם רצו בחלון עצמו; עכשיו הקפיאה הארוכה ביותר בדרך הייתה 2 שניות.
**בדיקה:** `tests/paste_limit_test.py` (רץ גם בבנייה של ווינדוס). באנדרואיד: `test_android.yml` מדביק הדבקה
אמיתית בכל ארבעת השדות (קצרה מתקבלת, ארוכה מדי נדחית) ונכשל אם אחד מהם לא עבר.

**פתוח:** לזרז את היישור של רצף מודבק מלא (`align_semiglobal` - זמן וזיכרון לפי ריבוע האורך, כ-280MB לרצף מלא). קובץ FASTA מלא
הולך בדרך אחרת ומהירה (`process_fasta`). לא שונה עכשיו, כי שינוי בשיטה עלול לשנות תוצאות וצריך השוואה.

## Done
- 1.2.0 (2026-12-06): first public version - Windows, Linux, Mac. 1.2.1: Android (Jewish lineages tab, mtDNA search).
  1.2.2: "My results" without the Jewish lineages button.
- **1.3.0 (2026-12-22):** mutations that are not on the YFull tree, shortcuts with a Hebrew keyboard, huge pastes refused.
  Released for all systems at the user's request, from commit `45f1cda`. Checks by Claude before the release: Android
  emulator (run 51014911481: file, SNPs, mutations, Jewish lineages, search incl. J-FTF8525, pasting into the 4 fields),
  Windows screenshots (51014920082), Mac (51014915634), results unchanged, parity. Not checked on a real phone.
  The Mac part of the official build failed twice only because GitHub had no free Mac runner, and passed the third time; it was re-run alone
  with "Re-run failed jobs" (the same commit; the other files are not touched).
- 1.2.3 (2026-12-08): Android at the level of the computer version (tasks 1-9 below, fixes list 1-8), "Type Y-DNA SNPs"
  on the computer, the Y search in the shared code, the computer / Android parity check (`docs/PARITY.md`).
  Released for all systems; merged to `main` (2026-12-08), the working branch deleted.
- Kohen clusters defined only by FTDNA: checked by the defining SNP itself.
- Woman's BAM/CRAM recognized (no Y). BAM reading through samtools (same counts, faster).

## Fixes list (from the user, 2026-12-08)
- [x] 1. Android opened in English even on a Hebrew phone. Now, like the computer: on first open - the device language; after that - what the user chose.
- [x] 2. The "YFull" / "FTDNA" buttons did not say what they do. Now, like the computer: "Open in YFull" / "Open in YFull MTree" / "Open in FTDNA Discover", across the screen width.
- [x] 3. Keep Android and the computer the same from now on:
  - a. `CLAUDE.md` - rules read at the start of every work session: a change to the computer is made in Android in the same change (or written here).
  - b. `docs/PARITY.md` - every menu item and button of the computer, and what it is on Android.
  - c. `tests/parity_check.py` + `parity_check.yml` - runs with every push (a few seconds, no download, no build) and fails when the computer has something not in the table.
  - d. Shared code - a standing rule in `CLAUDE.md`, done step by step.
- Gaps found by the check:
  - [x] 4. "Check the branch on the FTDNA Discover tree": switched off on the computer too (FTDNA terms forbid automatic access) - "off in both"; if it is switched on, add it to Android too.
  - [x] 5. Typed mtDNA mutations: a range the user types, with buttons for HVR1 / HVR2 / control region (like the computer).
  - [x] 6. "Check: haplogroup / position / mutation" in the mtDNA candidates: on Android it is "Search the tree" with a file open (the same shared code, `mt_search_lookup`).
  - [x] 7. Cancel: a "Cancel" button while a CRAM is imported and while references are downloaded from EBI (like the computer). Stops samtools, the file copy and the download.
  - [x] 8. Tree updates from inside the app: not now - on the phone the trees come with the app and are updated with a new version of it. Back to this if needed.

## Version 1.2.3 (Android at the level of the computer version) - released 2026-12-08
- [x] 1. Android: About, with the data sources (YFull CC BY 4.0, YBrowse, JewishDNA, Leveitavotam); samtools / HTSlib license texts bundled (not compiled yet).
- [x] 2. Android: a menu like the computer (File / Tools / Data & settings / Help). One "Open DNA file" button that
      also takes CRAM (+ a note: choosing the CRAI too is faster); "Save extracted BAM" moves to the File menu.
      (Done, not compiled yet: PopupMenus; language in Data & settings; private database = long press on Data & settings.)
- [x] 3. Android: a "My results" tab (both lines side by side, the file source). (Done, not compiled yet: first tab; shown after each file; data quality; orange note when the lines are from different sources.)
- [x] 4. Android: one "Search the tree" screen for Y and mtDNA, like the computer (Y search moves to the shared code). (Done, Kotlin not compiled yet. Found and fixed on the way: with no file, the computer marked every Y branch "on your line". Android: the reference letter of an unnamed position is "?" - the bundled Y references are not kept on the phone.)
- [x] 5. Android: "Add a data file" (group lists, private mtDNA database). (Done, Kotlin not compiled yet: Data & settings -> Add a data file / Added data files (remove). The kind is recognized by the content - only a file with all the columns the engines read; copied as ab_groups_snp.csv / mb_groups.csv / private_db.html; the results are recalculated at once. The hidden long press is gone.)
- [x] 6. Android: Help, saving reports (Y branches, mtDNA report, FASTA, HSD), "Clear the sample", error log (share). (Done, Kotlin not compiled yet: Help = help_content.py (bundled), "computer" -> "phone"; the report header moved to app_version.report_header (shared); errors with a traceback and crashes go to error_log.txt, shared as text.)
- [x] 7. Android: the expert details the same as the computer; a "new version" notice. (Done, Kotlin not compiled yet: Y - age line, data quality, "probably also a younger branch" (likely_deeper with the app's samtools, BAM only), inner tabs Details / Candidate branches; mtDNA - age, quality, the computer's tabs incl. Sample mutations. New version: once a day from GitHub releases/latest, only a release with an Android APK; a bar at the top; Data & settings -> Check for a new version.)
- [x] 8. Computer: "Type Y-DNA SNPs" (File menu), a new input like typed mtDNA. Android: the candidate branches list
      instead of "Next result". (Done. Computer: tab_y.typed_snps - clears the previous file, the maternal line gets
      "no maternal line", the result is shown in My results; NOT run in a window here (no tkinter) - check by hand.
      yda_core.typed_snp_string shared with Android. Android (not compiled yet): Tools -> Y-DNA candidate branches
      (choose one to show it), and the experts items of the computer's Tools menu.)
- [x] 9. Emulator check with screenshots, `tests/results_check.py`, official build 1.2.3.
  - 2026-12-08: emulator check passed (run 48020470375): My results, Search the tree for Y and mtDNA, file, SNPs, Jewish lineages; no errors in logcat. `results_check` - results unchanged. Left: official build 1.2.3.
  - 2026-12-08: after the fixes list - emulator check again (no errors), Windows GUI test incl. "Type Y-DNA SNPs", official build v1.2.3 for all systems (`build_all_systems.yml` + `build_android.yml`, official=true). Released: https://github.com/sgbmzm/y-mt-dna-analyzer/releases/tag/v1.2.3 (Windows x3, Linux x2, Mac, Android). The first Android run stopped on a bug in `build_android.yml` (a release that did not exist yet = "already released") - fixed, and run again. Not tried by hand: typed mtDNA ranges and the Cancel button on a real phone.

## Later
- Windows at 125% and 150% display scaling; the owner's real files (chip, Big Y VCF, WGS BAM / CRAM).
- Sanger (.ab1) files: a note that they cover only a small part of the mtDNA.
