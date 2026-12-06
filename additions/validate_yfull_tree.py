# בדיקת תקינות לעץ וויפול חדש לפני שמכניסים אותו למאגר (רץ ב-workflow של עדכון העץ).
# אם משהו נראה לא תקין הסקריפט נכשל, וה-workflow לא מעדכן את העץ - כך לא מגיע למשתמשים קובץ שבור.
#
# שימוש:
#   python additions/validate_yfull_tree.py NEW_TREE.json NEW_VERSION.txt OLD_TREE.json AB_GROUPS.csv

import csv
import json
import re
import sys
from pathlib import Path

from yclade import tree


def load(path):
    with open(path, encoding="utf-8") as f:
        json.load(f)  # קודם בודקים שזה JSON תקין (ולא לדוגמא דף שגיאה)
    return tree.yfull_tree_to_tree_data(Path(path))


def known_snps(tree_data):
    return set(tree_data.snp_aliases) | {s for snps in tree_data.clade_snps.values() for s in snps}


def main(new_tree, new_version, old_tree, ab_csv=None):
    version = Path(new_version).read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit(f"ERROR: strange version text: {version[:100]!r}")

    new = load(new_tree)
    n_new = new.graph.number_of_nodes()
    print(f"new tree {version}: {n_new:,} clades")

    # העץ גדל עם הזמן. אם יש בו הרבה פחות ענפים מבעץ הקודם - משהו השתבש
    if Path(old_tree).exists():
        n_old = load(old_tree).graph.number_of_nodes()
        print(f"old tree: {n_old:,} clades")
        if n_new < 0.9 * n_old:
            sys.exit("ERROR: the new tree has much fewer clades than the old one")

    # קבוצות אבותינו (רק כשיש את הקובץ): כמה מה-SNP המגדירים שלהן נמצאים בעץ החדש
    if not ab_csv or not Path(ab_csv).exists():
        print("OK")
        return
    with open(ab_csv, newline="", encoding="utf-8") as f:
        final_snps = [r["Final SNP"] for r in csv.DictReader(f) if r["Final SNP"] not in (None, "", "None")]
    snps = known_snps(new)
    found = sum(1 for s in final_snps if s in snps)
    print(f"Avotaynu groups: {found} of {len(final_snps)} defining SNPs are in the new tree")
    missing = [s for s in final_snps if s not in snps]
    if missing:
        print("not in the new tree:", ", ".join(missing[:30]))
    if found < 0.9 * len(final_snps):
        sys.exit("ERROR: too many Avotaynu defining SNPs are missing from the new tree")
    print("OK")


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5):
        sys.exit("usage: python validate_yfull_tree.py NEW_TREE.json NEW_VERSION.txt OLD_TREE.json [AB_GROUPS.csv]")
    main(*sys.argv[1:])
