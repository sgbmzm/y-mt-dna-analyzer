The code is for personal use only - not for profit

# y-mt-dna-analyzer

One program for both genetic lines, on the YFull trees:
- **Y-DNA** - the paternal line (YFull YTree, Avotaynu groups)
- **mtDNA** - the maternal line (YFull MTree, Jewish maternal groups of jewishdna.net, branch population data)

One DNA file (BAM, VCF, or a raw file of 23andMe / FTDNA / MyHeritage / Ancestry) usually holds both lines.
The button **Open DNA file (Y-DNA + mtDNA together)** reads it for both. Files of mtDNA only (Sanger AB1, FASTA)
go to the mtDNA part only. Each part also has its own buttons, as in the separate programs.

## Download

These links always download the newest official version (the trees and data files are already included):

| System | File |
|---|---|
| Windows (single file, no installation) | [win_x64_onefile.exe](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_win_x64_onefile.exe) |
| Windows (installer) | [win_x64_installer.exe](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_win_x64_installer.exe) |
| Windows (folder, zip) | [win_x64_onedir.zip](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_win_x64_onedir.zip) |
| Linux x64 (single file) | [linux_x64_onefile](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_linux_x64_onefile) |
| Linux x64 (folder, zip) | [linux_x64_onedir.zip](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_linux_x64_onedir.zip) |
| Mac (Apple Silicon) | [mac_arm64_app.zip](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_mac_arm64_app.zip) |
| Android | [android.apk](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_android.apk) |

All versions: [Releases](https://github.com/sgbmzm/y-mt-dna-analyzer/releases). Linux: after downloading, run `chmod +x` on the file. Android: allow installing apps from this source when asked.

<div dir="rtl">

### הורדה

הקישורים האלה מורידים תמיד את הגרסה הרשמית החדשה ביותר (העצים וקובצי הנתונים כבר כלולים):

| מערכת | קובץ |
|---|---|
| ווינדוס (קובץ אחד, בלי התקנה) | [win_x64_onefile.exe](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_win_x64_onefile.exe) |
| ווינדוס (מתקין) | [win_x64_installer.exe](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_win_x64_installer.exe) |
| ווינדוס (תיקייה, zip) | [win_x64_onedir.zip](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_win_x64_onedir.zip) |
| לינוקס x64 (קובץ אחד) | [linux_x64_onefile](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_linux_x64_onefile) |
| לינוקס x64 (תיקייה, zip) | [linux_x64_onedir.zip](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_linux_x64_onedir.zip) |
| מק (Apple Silicon) | [mac_arm64_app.zip](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_mac_arm64_app.zip) |
| אנדרואיד | [android.apk](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest/download/y-mt-dna-analyzer_android.apk) |

כל הגרסאות: [Releases](https://github.com/sgbmzm/y-mt-dna-analyzer/releases). בלינוקס: אחרי ההורדה יש להריץ `chmod +x` על הקובץ. באנדרואיד: לאשר התקנה ממקור זה כשהטלפון שואל.

</div>

**MAIN-CODE_FILE = y-mt-dna-analyzer.py**

| File | What it is |
|---|---|
| `y-mt-dna-analyzer.py` | the combined window (two tabs) |
| `yda_gui.py` + `yda_core.py` | Y-DNA: window + logic |
| `mtda_gui.py` + `mtda_core.py` | mtDNA: window + logic |
| `app_lang.py` | the display language (English / Hebrew) |
| `hebrew_ui.py` | Hebrew display: every text shown on screen goes through [tk_hebrew_fix](https://github.com/sgbmzm/tk_hebrew_fix) (`pip install tk-hebrew-fix`, version 0.5.2 or newer) |
| `app_version.py` | the program version |
| `android/` | the Android app (the same two cores, through Chaquopy) |
| `required_files/` | the small data files |

To run the python code (recommended through https://thonny.org/): download all the files above, keep them in one folder,
and install the libraries: `pip install tk-hebrew-fix yclade networkx platformdirs`
(in Thonny: Tools -> Manage packages). `tk-hebrew-fix` (Hebrew display) is needed for the whole program; the other three for the Y part.

The large data files are not kept in the code. They are in the release
[required_large_files](https://github.com/sgbmzm/y-mt-dna-analyzer/releases/tag/required_large_files):
the YFull YTree and MTree (updated monthly) and the SNP reference `Msnps_hg38.vcf.gz` (updated weekly).
Each update first checks the new file; the file that was used until then is kept there as `..._previous` (a known-good backup).
When running from the code, the program downloads them from its menu (Download/Update required files).
The built programs already include them.

## Data sources
- Avotaynu groups (Y-DNA branches) and Jewish maternal groups (mtDNA): [JewishDNA](https://jewishdna.net),
  in collaboration with [Avotaynu Online](https://avotaynuonline.com/avotaynu-foundation-dna-project/).
  All rights to these data belong to them; they are included here only as facts needed for the calculation, with credit.
- Trees: [YFull](https://www.yfull.com) YTree and MTree.

## Versions

The program version is kept in one place, `app_version.py` (MAJOR.MINOR.PATCH), and is shown in the window title and in
the saved reports, next to the YFull tree versions. What changed in each version: [CHANGELOG.md](CHANGELOG.md). Where the project stands and what is still open: [docs/STATUS.md](docs/STATUS.md).

Two separate releases (workflow "Build y-mt-dna-analyzer for all systems"):
- Official versions (the option `official`): the releases named `vX.Y.Z` - Windows x64, Linux x64 and Mac .app. Never overwritten.
- Unofficial (test) builds: https://github.com/sgbmzm/y-mt-dna-analyzer/releases/tag/auto-build - Windows x64 and Linux x64 only.
  Each unofficial build replaces the previous one, and never touches the official releases.
  The Android app `y-mt-dna-analyzer_android.apk` is built separately (workflow "build_android").

The builds are not signed, because signing costs money.

Details of each part: [docs/README_Y-DNA.md](docs/README_Y-DNA.md), [docs/README_mtDNA.md](docs/README_mtDNA.md).

Everything - the code, the trees, the data files and the builds - is kept and updated in this repository.

The Avotaynu groups list (required_files/ab_groups_snp.csv) is updated by hand.

## CRAM Plus

בגרסת Plus למחשב, **פתח קובץ דנ״א** פותח גם BAM וגם CRAM. רצוי להשאיר
את אינדקס ה־CRAI לצד ה־CRAM. התוכנה בודקת את הייחוס לפי כותרת הקובץ,
ובונה אינדקס זמני לפי הצורך. בחלון החילוץ אפשר לבטל את הפעולה. בחלון
סיום החילוץ אפשר לשמור את קריאות Y ו־MT כ־BAM עם BAI ולהמשיך לניתוח הענפים.
פתיחת דגימה חדשה בכפתור הראשי מנקה את התוצאה ואת קובץ החילוץ הזמני של הדגימה הקודמת.

[תיעוד מצב המימוש ותכנית הניסוי בכיסוי נמוך](docs/plus-low-coverage-handoff.md).

| רצף | בסיסים | MD5 |
|---|---:|---|
| GRCh37 Y, PAR ממוסך | 59,373,566 | `1fa3474750af0948bdf97d5a0ee52e51` |
| UCSC hg19 Y | 59,373,566 | `1e86411d73e6f00a10590f976be01623` |
| GRCh38 Y, PAR ממוסך | 57,227,415 | `ce3e31103314a704255f3cd90369ecce` |
| UCSC hg38 Y | 57,227,415 | `b2b7e6369564d89059e763cd6e736837` |
| rCRS | 16,569 | `c68f52674c9fb33aef52dcf399755519` |
| UCSC hg19 Yoruba MT | 16,571 | `d2ed829b8a1628d16cbeee88e88e39eb` |
| KI270740.1 | 37,240 | `69e42252aead509bf56f1ea6fda91405` |

רצפי UCSC נבדקים בזמן הבנייה. ה־rCRS נארז מתוך הרצף המוטמע הקיים באנלייזר.
כשחתימת הכותרת אינה תואמת לייחוס המובנה או שנדרש רצף נוסף עבור slice מרובה
רפרנסים, אפשר לספק FASTA מקומי מדויק (רגיל או gzip) ולנסות שוב. התאמת
ה־FASTA נבדקת מול הכותרת כשמידע האימות זמין, ובדיקות HTSlib נשארות פעילות.
ייתכן שיידרש שטח זמני לקובץ הייחוס המלא. באנדרואיד קלט מהבורר מועתק מקומית
ונוצר עבורו אינדקס זמני. אין תלות בשם החברה או בשם הקובץ.

חבילות Plus נבנות ל־Windows x64, Linux x64, macOS Apple Silicon ו־Android
(arm64-v8a, armeabi-v7a ו־x86_64), ומפורסמות כ־prerelease נפרד.
מזהה החבילה של Android מאפשר התקנה לצד הגרסה הרגילה.
