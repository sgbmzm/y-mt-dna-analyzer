<p align="center"><img src="assets/app_icon.png" width="96" alt=""></p>

# Y-mt DNA Analyzer

Find your branch on the **direct paternal line (Y-DNA)** and the **direct maternal line (mtDNA)** from the DNA file
of a testing company - on the YFull trees, with the Jewish groups of Avotaynu and JewishDNA.

- Open one file (BAM, CRAM, VCF, or a raw file of 23andMe / FTDNA / MyHeritage / Ancestry) - both lines are read
  and shown together on **My results**. Sanger AB1, FASTA or typed mutations are read for mtDNA.
- Everything is calculated on your computer. Nothing from your DNA file is sent anywhere.
- Hebrew and English. Windows, Linux, Mac and Android.

<p align="center"><img src="docs/images/results_en.png" width="720" alt="My results"></p>

**Windows shows "Windows protected your PC"?** The program is not digitally signed. Click **More info** and then
**Run anyway**. The results are estimates only - use at your own risk.

<div dir="rtl">

# Y-mt DNA Analyzer

מציאת הענף שלך ב**קו האבהי הישיר (Y-DNA)** וב**קו האימהי הישיר (mtDNA)** מתוך קובץ הדנ״א של חברת הבדיקה -
על העצים של YFull, עם הקבוצות היהודיות של אבותינו ו־JewishDNA.

- פותחים קובץ אחד (BAM, CRAM, VCF, או קובץ גולמי של 23andMe / FTDNA / MyHeritage / Ancestry), ושני הקווים מוצגים
  יחד במסך **התוצאות שלי**. סנגר AB1, FASTA או מוטציות מוקלדות - ל־mtDNA.
- הכל מחושב במחשב שלך. שום מידע מקובץ הדנ״א שלך לא נשלח לשום מקום.
- עברית ואנגלית. ווינדוס, לינוקס, מק ואנדרואיד.

<p align="center"><img src="docs/images/results_he.png" width="720" alt="התוצאות שלי"></p>

**ווינדוס מציג "Windows protected your PC"?** התוכנה לא חתומה דיגיטלית. לוחצים **More info** (מידע נוסף) ואז
**Run anyway** (הפעל בכל זאת). התוצאות הן הערכה בלבד - השימוש באחריות המשתמש.

</div>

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
| `tab_y.py` + `yda_core.py` | Y-DNA: window + logic |
| `tab_mt.py` + `mtda_core.py` | mtDNA: window + logic |
| `app_lang.py` | the display language (English / Hebrew) |
| `hebrew_ui.py` | Hebrew display: every text shown on screen goes through [tk_hebrew_fix](https://github.com/sgbmzm/tk_hebrew_fix) (`pip install tk-hebrew-fix`, version 0.8 or newer) |
| `input_limits.py` | the longest text that each typing field accepts (shared with Android) |
| `app_version.py` | the program version |
| `android/` | the Android app (the same two cores, through Chaquopy) |
| `required_files/` | the small data files |

To run the python code (recommended through https://thonny.org/): download all the files above, keep them in one folder,
and install the libraries: `pip install --upgrade tk-hebrew-fix yclade networkx platformdirs`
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

The Jewish group lists of JewishDNA are not distributed with the program; the "Jewish lineages" tab links to the JewishDNA site.

## CRAM files

**Open DNA file** opens BAM and CRAM. Keep the CRAI index next to the CRAM (without it a temporary index is built,
which takes longer). Only the Y and MT reads are extracted, checked against the reference named in the CRAM header
(by MD5), and analyzed by the same engines as BAM. The analysis continues by itself; **File > Save the Y and MT extracted from CRAM as BAM** saves the extracted reads with their BAI.
If the bundled reference is not enough, choose an exact local reference FASTA (plain or gzip).
On Android the CRAM is first copied to the phone, so enough free storage is needed.

Bundled reference sequences:

| Sequence | Bases | MD5 |
|---|---:|---|
| GRCh37 Y, PAR masked | 59,373,566 | `1fa3474750af0948bdf97d5a0ee52e51` |
| UCSC hg19 Y | 59,373,566 | `1e86411d73e6f00a10590f976be01623` |
| GRCh38 Y, PAR masked | 57,227,415 | `ce3e31103314a704255f3cd90369ecce` |
| UCSC hg38 Y | 57,227,415 | `b2b7e6369564d89059e763cd6e736837` |
| rCRS | 16,569 | `c68f52674c9fb33aef52dcf399755519` |
| UCSC hg19 Yoruba MT | 16,571 | `d2ed829b8a1628d16cbeee88e88e39eb` |
| KI270740.1 | 37,240 | `69e42252aead509bf56f1ea6fda91405` |

Plan for better results with low-coverage BAM / CRAM: [docs/plus-low-coverage-handoff.md](docs/plus-low-coverage-handoff.md).


## Data sources and licenses / מקורות הנתונים ורישיונות

- **YTree and MTree** © [YFull](https://github.com/YFullTeam) - licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The trees are used as published by YFull and converted
  to the program's format (no change in content). They are updated monthly from YFull's GitHub repositories.
- **SNP names and positions** (`Msnps_hg38`, `Msnps_hg19`): [ISOGG YBrowse](https://ybrowse.org), by Thomas Krahn.
- **Jewish groups:** [JewishDNA](https://jewishdna.net) with Avotaynu Online.
- **Kohen and Levite branches:** [Leveitavotam](https://sgbmzm.github.io/leveitavotam/).
- **Mutations that are not on the YFull tree** (`openy_bridge.tsv.gz`): [Open Y](https://ysnp.info), by Michael Cooley -
  a merge of the public trees of FTDNA, YFull and TheYTree. The table (mutation -> the nearest branch above it that is on
  the YFull tree) is built in GitHub from the files Open Y publishes for download, with every update of the YFull tree
  (`additions/build_openy_bridge.py`). The program itself never accesses any company's site automatically.
- **Reference sequences** of chrY and mtDNA (for CRAM and for the tree search): UCSC, GRCh37 / GRCh38.
- **samtools / HTSlib** (MIT/Expat), yclade, networkx, tk-hebrew-fix.
