"""בדיקת התאמה בין התוכנה למחשב לאפליקציית האנדרואיד.

קורא את פריטי התפריטים ואת הכפתורים של התוכנה למחשב, ומשווה ל-docs/PARITY.md:
  - כל פריט / כפתור של המחשב חייב להופיע בטבלה (אחרת: נוסף משהו למחשב ולא הוחלט מה הוא באנדרואיד)
  - כל שם אנדרואיד שבטבלה (בתוך `...`) חייב להופיע כמחרוזת ב-MainActivity.kt
  - שורה בטבלה שהשם שלה כבר לא קיים במחשב - נכשלת (הטבלה לא מעודכנת)
שורה שבעמודת האנדרואיד שלה "missing" - פער ידוע: מותר, ומודפס ברשימה.
הרצה: python tests/parity_check.py   (בלי תלות בשום ספרייה - רק קריאת טקסט)
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KOTLIN = os.path.join(ROOT, "android", "app", "src", "main", "java", "com", "sgbmzm", "ymtdna", "MainActivity.kt")
TABLE = os.path.join(ROOT, "docs", "PARITY.md")
BUTTON_FILES = ["y-mt-dna-analyzer.py", "tab_y.py", "tab_mt.py", "tab_jewish.py"]
STRING = r'"((?:[^"\\]|\\.)*)"'


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def desktop_labels():
    """שם (באנגלית, כמו שכתוב בקוד) -> מאיפה: תפריט או קובץ הכפתור"""
    labels = {}
    main = read("y-mt-dna-analyzer.py")
    block = main[main.index("        items = {"):main.index("def tools_labels")]
    for menu, body in re.findall(r'"(file|tools|data|help)":\s*\[(.*?)\](?=,\s*\n\s*"|\s*,?\s*\n\s*\})', block, re.S):
        for label in re.findall(r'\(L\(' + STRING, body):
            labels[label] = "menu " + menu
    button = re.compile(r'(?:tk|ttk)\.(?:Button|Checkbutton|Radiobutton)\((?:[^()]|\([^()]*\))*?text=L\(\s*f?' + STRING)
    for name in BUTTON_FILES:
        for label in button.findall(read(name)):
            labels.setdefault(label, "button in " + name)
    return labels


def table_rows():
    rows = []
    for line in read(os.path.relpath(TABLE, ROOT)).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) < 2 or not cells[0].startswith("`"):
            continue
        rows.append((cells[0].strip("`"), cells[1]))
    return rows


def main():
    desktop = desktop_labels()
    rows = table_rows()
    kotlin = read(os.path.relpath(KOTLIN, ROOT))
    problems, missing = [], []
    in_table = {d for d, _ in rows}
    for label, where in sorted(desktop.items()):
        if label not in in_table:
            problems.append(f"Not in docs/PARITY.md ({where}): `{label}` - add a row: what is it on Android?")
    for d, android in rows:
        if d not in desktop:
            problems.append(f"In docs/PARITY.md but no longer in the computer program: `{d}` - update or remove the row")
        for name in re.findall(r"`([^`]+)`", android):
            if '"' + name + '"' not in kotlin:
                problems.append(f"Android name `{name}` (row `{d}`) is not in MainActivity.kt")
        if android.lower().startswith("missing"):
            missing.append(d)
    print(f"Computer: {len(desktop)} menu items and buttons, table: {len(rows)} rows")
    if missing:
        print(f"Known gaps (not yet on Android): {len(missing)}")
        for d in missing:
            print("   -", d)
    if problems:
        print("\nPARITY CHECK FAILED:")
        for p in problems:
            print("   *", p)
        return 1
    print("Parity check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
