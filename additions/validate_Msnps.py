# בדיקת תקינות לקובץ רפרנס חדש (Msnps_hg38.vcf.gz) לפני שמעלים אותו (רץ ב-workflow של עדכון הרפרנס).
# אם משהו נראה לא תקין הסקריפט נכשל, וה-workflow לא מעלה את הקובץ - כך לא מגיע למשתמשים קובץ שבור.
# לדוגמא: אם ההורדה מ-YBrowse נכשלה, או אם YBrowse שינו את סדר העמודות בקובץ ה-CSV.
#
# שימוש:
#   python additions/validate_Msnps.py NEW.vcf.gz [OLD.vcf.gz]

import gzip
import os
import sys

BASES = ("A", "C", "G", "T")


def stats(path):
    rows = pos_ok = alleles_ok = names_ok = 0
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("#"):
                continue
            fields = line.rstrip("\n").split("\t")
            rows += 1
            if len(fields) < 5:
                continue
            pos_ok += fields[1].isdigit()
            alleles_ok += fields[3] in BASES and fields[4] in BASES
            names_ok += bool(fields[2].strip()) and fields[2] != "."
    return rows, pos_ok, alleles_ok, names_ok


def main(new_path, old_path=None):
    rows, pos_ok, alleles_ok, names_ok = stats(new_path)
    print(f"new file: {rows:,} rows | genomic position OK {pos_ok / max(rows, 1):.2%} | "
          f"single-base REF+ALT {alleles_ok / max(rows, 1):.2%} | has a name {names_ok / max(rows, 1):.2%}")

    # הערכים בקובץ התקין הנוכחי: מעל 3 מיליון שורות, 100% מיקומים תקינים, כ-99.7% בסיס בודד, 100% שמות
    errors = []
    if rows < 1_000_000:
        errors.append("too few rows")
    if pos_ok < 0.999 * rows:
        errors.append("genomic positions are not numbers (columns moved?)")
    if alleles_ok < 0.98 * rows:
        errors.append("REF/ALT are not single bases (columns moved?)")
    if names_ok < 0.99 * rows:
        errors.append("SNP names are missing (columns moved?)")

    # הקובץ רק גדל עם הזמן. אם יש בו הרבה פחות שורות מבקובץ הקודם - משהו השתבש
    if old_path and os.path.exists(old_path):
        old_rows = stats(old_path)[0]
        print(f"old file: {old_rows:,} rows")
        if rows < 0.9 * old_rows:
            errors.append("much fewer rows than the previous file")

    if errors:
        sys.exit("ERROR: " + "; ".join(errors))
    print("OK")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("usage: python validate_Msnps.py NEW.vcf.gz [OLD.vcf.gz]")
    main(*sys.argv[1:])
