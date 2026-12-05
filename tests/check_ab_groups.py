# בדיקה: כל קבוצות אבותינו (required_files/ab_groups_snp.csv) עדיין נמצאות בעץ של YFull.
# כשהעץ מתעדכן, מוטציה שמגדירה קבוצה יכולה לקבל שם אחר או לזוז - ואז הקבוצה "נעלמת" בשקט מהתוצאות.
# python tests/check_ab_groups.py   (נכשל ומציג רשימה אם יש קבוצה שהמוטציה שלה לא נמצאה)
import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from yclade import tree  # noqa: E402

rf = ROOT / "required_files"
version = (rf / "yda_yfull_tree_version.txt").read_text(encoding="utf-8").strip()
t = tree.yfull_tree_to_tree_data(rf / "yda_yfull_tree.json")
known = set(t.snp_aliases) | {s for snps in t.clade_snps.values() for name in snps for s in name.split("/")}
missing = []
for row in csv.DictReader(open(rf / "ab_groups_snp.csv", encoding="utf-8-sig")):
    snp = (row.get("Final SNP") or "").strip()
    if row.get("AB-Group") and snp and snp not in known and snp.upper() not in known:
        missing.append(f"{row['AB-Group']}: {snp} (Group: {row.get('Group', '')})")
print(f"YFull tree {version}: {len(missing)} groups whose Final SNP is not in the tree")
for line in missing:
    print("  " + line)
if os.environ.get("GITHUB_STEP_SUMMARY") and missing:
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write(f"### Avotaynu groups not found in YFull tree {version}\n" + "\n".join(f"- {m}" for m in missing) + "\n")
sys.exit(1 if missing else 0)
