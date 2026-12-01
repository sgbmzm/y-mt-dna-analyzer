# Changelog

Version numbers: MAJOR.MINOR.PATCH (the number is kept only in `app_version.py`).
- MAJOR - the calculation method changed: earlier results may change widely.
- MINOR - a new feature, or a fix that may change results in some cases (written below).
- PATCH - nothing in the results changes (text, display, technical problems).

The YFull tree versions (YTree, MTree) are separate and are shown next to the program version.
A result can be reproduced with: program version + YTree version + MTree version.

## Unreleased
Display only (no result changes):
- Hebrew display through [tk_hebrew_fix](https://github.com/sgbmzm/tk_hebrew_fix) on all systems: labels, buttons, menus,
  tabs, tables, messages and reports. Mixed Hebrew / English / numbers lines are shown in the right order,
  also on Linux (before, Hebrew was right only on Windows). In the reports, lines are selected and copied whole.
- tk_hebrew_fix is now a pip package (`pip install tk-hebrew-fix`, version 0.5.1 or newer), not a copied file.
- Builds: the unofficial build (release `auto-build`) is Windows + Linux only; Mac is built only in official releases.

## 1.0.0 - 2026-11-24
First version of the combined program (Y-DNA + mtDNA), replacing the two separate programs.
- One window with two tabs; one "Open DNA file" for both lines. Separate files per line: "Separate files..." menu.
- The trees and Msnps_hg38 are kept in the release `required_large_files`, with the previous version as a backup.
- Hebrew display for both parts (default English). One "עברית / English" button switches both tabs together.
- Terms of use (English + Hebrew) must be accepted when the program opens (once per version), on all systems and Android.

Fixes that may change results compared with the separate programs:
- mtDNA, hg19 BAM files: a deletion near the C-stretch at 16193 no longer moves a nearby mutation
  (C16186T was lost, so for example T1a1j came out as T1a1).
- mtDNA, Jewish maternal groups: a marker such as T58C is also found when the file writes the same sequence as 57.1C.
- mtDNA, population data: 6 full Chueta sequences were counted as Spain; they are now counted as Chueta.
