# Changelog

Version numbers: MAJOR.MINOR.PATCH (the number is kept only in `app_version.py`).
- MAJOR - the calculation method changed: earlier results may change widely.
- MINOR - a new feature, or a fix that may change results in some cases (written below).
- PATCH - nothing in the results changes (text, display, technical problems).

The YFull tree versions (YTree, MTree) are separate and are shown next to the program version.
A result can be reproduced with: program version + YTree version + MTree version.

## Planned / open
The current state of the project and the open items: `docs/STATUS.md`.

## 1.3.0 (2026-12-22)
- **Mutations that are not on the YFull tree** (mostly ones that are only on the FTDNA tree) no longer give "not found"
  in the Y "Search the tree": the answer shows the nearest branch above the mutation that is on the YFull tree, how many
  branches up it is, and its branch on the merged tree. Based on a table built in GitHub from the downloadable files of
  [Open Y](https://ysnp.info) - a merge of the public trees of FTDNA, YFull and TheYTree (`openy_bridge.tsv.gz`,
  `additions/build_openy_bridge.py`); the program does not access any company's site. The table is rebuilt with every
  update of the YFull tree, because it depends on the tree version.
- The age shown is marked as the age of the branch above, not of the mutation; for a Kohen cluster defined by the mutation,
  the age from Leveitavotam is shown too.
- The answer says plainly that such a location is approximate. A Jewish group or a Kohen / Levite branch is reported
  only when the branch above is already inside it; when the group is below that branch, nothing is claimed.
  A mutation that itself defines a Kohen cluster on the FTDNA tree is recognized as before.
- When a branch that was found on the YFull tree is split deeper on the merged tree, an information line says how many
  sub-branches are below it that YFull does not have (mostly from FTDNA). The result itself does not change.
- A mutation that is on neither tree, and whose name was given by FTDNA (FT.../BY...), gets a line saying that it may
  already be on FTDNA's own tree, with a link that opens the FTDNA Discover site in the browser.
- The Y search also accepts a branch name as FTDNA writes it (J-FTF8525, J1-ZS222): it is searched by its mutation.
  Before, only the mutation name alone (FTF8525, ZS222) was found. When the haplogroup letter does not fit the mutation
  (R-FTF8525), the answer says it is probably a typing mistake and asks, with a button that searches the right name.
- Kohen / Levite information in the answer says that it is according to the Leveitavotam site, with the age and places
  from that site. "Provisional Kohen cluster" is now "a branch with Kohanim, not yet defined as a Kohen branch" (orange, not green).
- The table is optional: without it the Y search answers exactly as before.
- Results did not change (`tests/results_check.py`): the change is only in the "Search the tree" tab.
- **Copy, paste, cut and select-all (Ctrl+C / V / X / A) also work when the keyboard is in Hebrew** (computer;
  needs tk-hebrew-fix 0.8 or newer).
- **Pasting a huge text by mistake no longer freezes the program** (computer and Android): a text that is too long for the
  field is refused, with a message. It is never cut, because a cut list or sequence would give a wrong result. Limits:
  search 2,000 characters, Y-DNA SNPs 100,000, mtDNA mutations or a sequence 20,000 (a full sequence fits), ranges 500.
- A pasted mtDNA sequence is aligned in the background, so the window keeps responding (a full sequence takes about a
  minute). The result is the same.
- Ordinary text pasted as mtDNA mutations: up to 20 "not understood" notes and one line with the number of the rest.

## 1.2.3 (2026-12-08)
- Android: on first open, the device language (like the computer). Menus and line tabs fit the screen width.
- Android: the YFull / FTDNA buttons say what they open ("Open in YFull", "Open in FTDNA Discover").
- Android: typed mtDNA mutations - a range you type, with buttons for HVR1 / HVR2 / control region (like the computer).
- Android: a "Cancel" button while a CRAM is imported or references are downloaded from EBI.
- A check on every push that the computer program and the Android app have the same menus and buttons (`docs/PARITY.md`).
- Fix (computer, Search the tree, Y): with no DNA file open, every branch found was marked "this is the one on your line"
  (the root of the YFull tree has no name, and an empty "your branch" matched it). Results did not change.
- The Y "Search the tree" code moved to `yda_core.py` (`y_search_lookup`, `y_search_groups`, `y_mrca_text`), shared by
  the computer and Android. Checked: the same answers as before for 106 searches (with and without a file), except the fix above.
- Android: About (data sources, licenses); menus like the computer; one Open button also for CRAM; a "My results" tab;
  one "Search the tree" screen for Y and mtDNA, the same as the computer.
- Android: "Add a data file" (Data & settings): the Jewish groups lists of JewishDNA or a private mtDNA database, recognized
  by their content; "Added data files" shows and removes them.
- Android: Help (the same text as the computer), saving the reports (Y branches, full mtDNA report, FASTA, HSD) like the
  File menu of the computer, "Clear the sample", and an error log that can be sent to the developer.
- Android: the result screens like the computer: the age line, the data quality, "probably also a younger branch"
  (low-coverage BAM), the expert tabs (Y: candidate branches; mtDNA: sample mutations). A notice when a new version
  is available (checked once a day; only the version number is read).
- Computer: "Type Y-DNA SNPs" (File menu) - a new input, like typed mtDNA mutations (the previous file is cleared).
  Checked in the Windows GUI test (English and Hebrew); the test found and fixed an error (no reference with typed SNPs).
- Android: the Y-DNA candidate branches list (Tools) instead of "Next result"; the experts items of the computer's Tools menu.

## 1.2.2
- "My results" shows only the two results and "All details"; Jewish lineage information is in its own tab.

## 1.2.1 - Android
- **Android** at the level of the computer version: a "Jewish lineages" tab (paternal and maternal groups with
  "More details (experts)" opening in place, Kohen and Levite branches from Leveitavotam), mtDNA tree search,
  a woman's BAM recognized (no Y chromosome), typed mtDNA mutations clear the previous Y result.
  The Y-DNA tab shows no group information (as on the computer).

## 1.2.0 - first public version
- **My results**: the first tab shows both lines side by side (branch, short note, groups, all details), and a
  welcome screen before a file is opened. The Y-DNA and mtDNA tabs keep all the details.
- One design for the whole program (fonts, colors, buttons), an icon, and one menu bar (File / Tools /
  Data & settings / Help) instead of buttons and menus scattered in the tabs. About window with privacy and licenses.
- Fixed: "Hide" of the mtDNA candidate table; a false "different sources" warning after CRAM; the reference panel
  after switching the language; colors of the top line (a warning gets its own line).
- The slowdown log ignores the time a system dialog (open file, message) waits for the user.
- **Search the tree** tab: a mutation name, a position (hg38 or hg19) or a branch name; recurrent mutations show
  all their branches; several branches separated by commas show their common branch. With an open file, your own
  state is shown too.
- Jewish groups with the communities written in words (Ashkenazi, Sephardic...). The answer names the narrowest
  group you are in and a verified group just below your branch (with the position to test); "More details (experts)"
  opens in place, in sections: inside / possible / not / notes.
- An age line under the branch name (when the branch formed, when the last common ancestor lived); sub-branch lines
  tell "tested negative" apart from "not tested"; data quality in plain words; heteroplasmy warning with read counts.
- **Kohen and Levite branches** from the "Leveitavotam" site (sections 11, 11b and 14): a line under the Y-DNA
  result, on My results and in the tree search, with a link to the site. The data are in `kohanim_leviim.csv` and
  update by themselves. Genetic information only - not a determination of lineage status.
- **Kohen clusters defined only on FTDNA** are tested by their defining SNP (position from `Msnps_hg38`, offline).
- **Woman's BAM / CRAM:** "no Y chromosome in this file" instead of a fake branch (male-specific regions, hg38;
  measured on 1000 Genomes).
- **Fast Y BAM reading** through samtools (same counts as before; falls back to the old reader).
- **Low coverage:** an extra line "probably also a younger branch (likelihood)", every read weighted by its quality.
- Everywhere: the result is according to the YFull tree published so far.
- **"Jewish lineages" tab:** everything about Jewish groups in one place - the Avotaynu groups (paternal), the
  maternal groups, and the Kohen and Levite branches. The Y-DNA, mtDNA and My results tabs show no group
  information; the tree search shows it in a separate frame at the bottom. Without the group list files the tab
  links to the JewishDNA site instead. The JewishDNA group lists are not distributed with the program.
- The mtDNA tree search answers like Y (branch, ages, path, your file, relation to your branch, Jewish groups,
  links); the examples and the hg19/hg38 choice follow the chosen line.
- Typed or pasted mtDNA mutations are a new input: the Y result of the previous file is cleared.
- Opening a file while the tree is still loading waits for it; the first search no longer freezes.
- One daily update check (program, both trees, Kohen and Levite list) with a bar at the top of the window.
- The tree version appears in both tabs, in About and in every saved report, with a clear note when a newer tree exists.
  Saved reports start with the program version, the date, the tree version and the data quality.
- New Help (getting started, the tabs, Jewish groups, updates, how to report a problem).
- Error messages in the language of the program, with the technical details in the error log.
- No more freezes: data quality computed once; the mtDNA population summary and file reading run in the background.
- Y-DNA "all details" is now in tabs under the result (Details / Candidate branches), like mtDNA, instead of a
  separate window. The Tools menu opens the details of each line.
- One menu item "Update all trees and files" (both lines and the Kohen branches) instead of two.
- Internal: one language setting for the whole program (`app_lang.use` / `app_lang.L`), and one way to show an
  error (`ui_parts.report_failure`: a clear message, the details in the error log) in both parts.
- Internal: one way to report progress from every part (`progress_bar.work`), and one read-only text box
  (`help_window.text_panel`) for Help and for the details tabs.
- Internal: the window files are now `tab_y.py` and `tab_mt.py`; the Y and mtDNA parts no longer run on their own.
- Results check (`tests/results_check.py`) runs on every push and confirms that results did not change.

## Earlier changes (1.1.x)
- First start: the program opens in the language of the operating system (Hebrew Windows -> Hebrew).
- Fixed: after switching the language the Y-DNA tab was not built ("Loading the Y-DNA tree ..." stayed).
- mtDNA: the result is shown as soon as it is known; the comparison with the sequence database runs afterwards.
- A file without Y and/or MT: a clear explanation in the tab and in the top line (a woman's file / the test has no Y or MT).
- CRAM: no window to click after the extraction - the analysis continues by itself; "Save Y + MT as BAM" is a button
  in the top row. The read counts and the original file name are shown (not the temporary Y_MT.bam).
- Unexpected errors are shown and written to error_log.txt (in the single-file build they disappeared silently).
- The window title shows the build: installed / folder / single file / Mac app.
- Layout: Y-DNA - the result in the main area, one row of buttons under it (groups first), file / reference / SNP check
  in a narrow side column. mtDNA - the same button row; the result is shown once; the candidate-branch table (experts)
  opens with a button. Both tabs scroll when the window is too small.
- Y-DNA: loading the tree and the reference no longer freezes the window.
- Version 1.1.0 (new feature): CRAM files open with the main "Open DNA file" button (desktop) and with "Open CRAM file"
  (Android). Only Y and MT are extracted (GRCh37 / GRCh38, rCRS or Yoruba MT, reference checked by MD5), then the
  existing BAM engines run. The extracted Y+MT can be saved as BAM + BAI. If the bundled reference is not enough,
  an exact local FASTA can be chosen. samtools is bundled (Windows: checked SHA256 bundle; Linux / Mac / Android: built
  from the checked source). Cancel, elapsed time and the current stage are shown; Hebrew paths on Windows are not copied.
- A BAM with an index is checked first for Y / MT reads (fast); a BAM without an index is not scanned twice.
- mtDNA: coverage line with depth at 1x / 5x / 10x / 30x. Y-DNA (BAM): number of target positions with reads / calls.
- Jewish groups (Avotaynu / maternal) moved to their own window, opened by a button under the result.
- The terms-of-use window at startup was replaced by a short notice at the top of the main window.
- Android: the CRAM (and its CRAI, which can be chosen together with it) is read directly, without copying it to the
  phone. Only when that is not possible (for example a file in the cloud) is it copied, after a free-space check.
- Missing reference sequences for a CRAM: after a message and the user's approval, they are downloaded from the public
  EBI reference server (only the MD5 of each sequence is sent), checked by MD5 and kept for next time. Android now has
  the internet permission for this only.
- Android, Y-DNA result like the desktop: the Jewish-group headline with the new wording (branch too old / younger
  sub-branches, no more "Above N Jewish groups"), a green line when the SNPs support the branch, a red warning only for
  a real contradiction, the two possibilities when the negatives disagree (the links open the common branch and ask
  about the two possibilities), the paragroup star, and the details in sections (as "All details" on the desktop).
  Checked in the emulator (test_android.yml).

## 1.0.0 - 2026-12-02
The first official release (`v1.0.0`): Windows, Linux, Mac and Android. The code was numbered 1.0.0 on 2026-11-24;
the official build includes everything below, also the changes made after that day.

First version of the combined program (Y-DNA + mtDNA), replacing the two separate programs.
- One window with two tabs; one "Open DNA file" for both lines. Separate files per line: "Separate files..." menu.
- The trees and Msnps_hg38 are kept in the release `required_large_files`, with the previous version as a backup.
- Hebrew display for both parts (default English). One "עברית / English" button switches both tabs together.
- Terms of use (English + Hebrew) must be accepted when the program opens (once per version), on all systems and Android.
- Android app `y-mt-dna-analyzer_android.apk` (Kotlin + Chaquopy, the same `yda_core.py` / `mtda_core.py`), in the same release.

Fixes that may change results compared with the separate programs:
- mtDNA, hg19 BAM files: a deletion near the C-stretch at 16193 no longer moves a nearby mutation
  (C16186T was lost, so for example T1a1j came out as T1a1).
- mtDNA, Jewish maternal groups: a marker such as T58C is also found when the file writes the same sequence as 57.1C.
- mtDNA, population data: 6 full Chueta sequences were counted as Spain; they are now counted as Chueta.

Changes after 2026-11-24, also in the official build:
- Removed the separate programs mt-dna-analyzer.py and y-dna-analyzer.py: the program is y-mt-dna-analyzer.py only.
- The language is switched only by the "עברית / English" button of the main window (no more in the menus of the two
  tabs), and without the warning message before switching to Hebrew.
- Y-DNA wording: no more "above / below" (it was not clear which way). The Jewish-group lines say "the branch is too
  old - its sub-branches (younger) have N Jewish groups, and the file does not reach any of them", and "in the line of
  AB-X, but its Jewish part is a younger sub-branch". In "All details", "What do the negative SNPs mean?" comes after
  "SNPs of the file" and before the list of the negatives.
- The top bar always shows the result now shown in each tab and where it came from: clearing a file or the reference,
  a Y-SNP check, or a separate file for one line update it at once; when the two lines come from different sources it
  says so in orange (check that it is the same person). The bar does not stay "stuck" after a Y-SNP check.
- Y-DNA: "All details of the result" button right under the result; a section "What do the negative SNPs mean?"
  (how many, what share, and whether they really contradict the result). Scattered negatives (probably reading errors)
  are no longer shown on the main screen - only a real contradiction is.
- One progress bar at the top of the window (progress_bar.py) instead of messages in several places: the file name,
  the steps (maternal line -> paternal line) in color (gray = not yet, blue = now, green = done, red = problem), what is
  happening now with a bar, and at the end one summary line with the result of each line.
- More from the slowdown log: the YFull tree version check runs while the tree is built (with a time limit); the
  "your sequence" comparison and the names of the BAM SNPs are calculated in the background while the window keeps
  updating (ui_wait.py); progress while the BAM counts are collected.
- Freezes found with the slowdown log, fixed: the check for a newer MTree on the internet runs in the background (4 s at
  start); the "your sequence" comparison checks each shape of database ranges once (13 s with chip files); raw chip files
  look at the chromosome column first; a big BAM shows progress while its millions of positions are checked (24 s
  without redrawing before).
- Y-DNA main screen: no counts of positive / negative SNPs (they made people think the result is wrong). One plain line
  when the SNPs support the branch; a warning only when there are many negatives. The counts are in "All details".
- Slowdown log: when the window does not respond for more than 2 seconds, the time and the part of the program are
  written to freeze_log.txt in the data folder ("Separate files..." menu -> Slowdown log).
- BAM files no longer freeze the program after reading: the negative SNPs (hundreds of thousands in a BAM) are
  converted to tree names without duplicates, and the order of tied branches counts only the negatives on the path
  (it went over all the sub-branches of high branches before).
- Y-DNA result screen is short: the branch name, a short Jewish-group headline (with the explanation in a second line),
  positives vs negatives, the age and only important notes. Everything else is in a new "All details of the result"
  window, sorted in sections (the branch, Avotaynu groups, SNPs of the file, negative SNPs by branch).
- Faster after reading a file (the window turned black for a few seconds, mostly in Windows): the Hebrew text in the
  mtDNA tabs is wrapped with stored character widths instead of measuring the line after every word, the tree depths
  are calculated once, the Avotaynu groups are prepared when the program opens, and the window is redrawn between steps.
- Y-DNA: ideas of YSEQ Clade Finder (hprovyn/clade-finder) in the second ranking: each branch on the path is judged by
  itself (share of positive SNPs, -1 to +1); negatives on the last branch itself are not counted as a contradiction,
  but a last branch with more negatives than positives goes up to the branch above; a star after the name (J-L243*)
  when all the tested sub-branches are negative (paragroup).
- Y-DNA: a branch above Jewish groups no longer reads like a Jewish result ("cannot tell if Jewish: the result does
  not reach any Jewish group"), in gray. A bold line shows positives vs negatives on the path, and the negative SNPs
  are listed with their branches. Scattered negatives (maybe chip / reading errors) give an orange note; a whole
  negative branch or a change of the result stays a red warning.
- Y-DNA: a second ranking of the top 50 branches by positives minus negatives on the path. When it puts another
  branch first, the branch common to both is shown big, the two possibilities under it (positives, negatives,
  Jewish group of each), and the links open the common branch first and ask about the two possibilities.
- Y-DNA: a strong red warning when the branch found contradicts many negative SNPs on its path (a whole branch on the
  path negative, or many negatives); Help explains why this happens. The branch calculation is unchanged.
- Y-DNA: the result is shown big and clear - the branch name large, the Jewish group sentence in color under it,
  and the details below. The Y-SNP check shows readable lines (name, position, ref > alt; positive / negative in the file)
  instead of raw data.
- zip files with Sanger AB1 / FASTA / BAM inside: the AB1 files are read together as one test; a zip with
  several kinds of files shows a list to choose from; a zip with nothing readable says what is inside.
  A zip with only text files (company raw downloads, FTDNA VCF) is opened as before.
- Help: a prominent Help button on the main screen opens a help window (Hebrew or English), instead of
  "Information" inside the menu. The help text is now also in Hebrew.
- The expert tabs (Details, Sample mutations) and the file notes are now in Hebrew too.
- mtDNA: a clear line under the file shows exactly what was tested - a range (e.g. 16024-16383), several
  ranges, the whole sequence (1-16569), or scattered positions (chip / raw file).
Display only (no result changes):
- Hebrew display through [tk_hebrew_fix](https://github.com/sgbmzm/tk_hebrew_fix) on all systems: labels, buttons, menus,
  tabs, tables, messages and reports. Mixed Hebrew / English / numbers lines are shown in the right order,
  also on Linux (before, Hebrew was right only on Windows). In the reports, lines are selected and copied whole.
- tk_hebrew_fix is now a pip package (`pip install tk-hebrew-fix`, version 0.5.2 or newer), not a copied file.
- Builds: the unofficial build (release `auto-build`) is Windows + Linux only; Mac is built only in official releases.
