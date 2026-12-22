# בניית טבלת הגישור של Open Y (openy_bridge.tsv.gz): מוטציה שאינה בעץ של YFull -> הענף הקרוב מעליה שכן נמצא בעץ.
#
# למה זה דרוש: מוטציות רבות קיימות בעץ של FTDNA ולא בעץ של YFull, ולכן חיפוש שלהן בתוכנה לא החזיר שום תוצאה.
# Open Y (https://ysnp.info, מייקל קולי) ממזג את העצים הציבוריים של FTDNA, YFull ו-TheYTree לעץ אחד.
# מהקבצים שלו אפשר למצוא לכל מוטציה כזו את הענף שלה בעץ המאוחד, ולעלות ממנו עד הענף הראשון שקיים ב-YFull.
#
# הקובץ נבנה ב-GitHub (ב-workflow של עדכון עץ YFull) ונשמר ב-Release בשם required_large_files, כמו העצים.
# הוא תלוי בגרסת העץ של YFull, ולכן נבנה מחדש עם כל עדכון של העץ.
#
# שימוש:
#   python additions/build_openy_bridge.py TREE.json VERSION.txt OUT.tsv.gz [--oy-dir DIR]
#   --oy-dir: תיקייה שבה כבר שמורים הקבצים של Open Y (אחרת הם מורדים מהאתר)
#
# מבנה הקובץ שנוצר (טקסט, דחוס ב-gzip; שתי מחרוזות ממוינות, כדי שאפשר יהיה לחפש בהן חיפוש בינארי):
#   שורות # - מידע על הקובץ (תאריך, גרסת העץ, מספר השורות)
#   אזור א: שם מוטציה <טאב> הענף ב-YFull <טאב> כמה רמות עלינו <טאב> הענף בעץ המאוחד
#   השורה ##clades
#   אזור ב: ענף ב-YFull <טאב> תתי-הענפים שבעץ המאוחד נמצאים מתחתיו ואינם בעץ של YFull

import collections
import datetime
import gzip
import io
import os
import re
import sys
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

from yclade import tree

OY_SITE = "https://ysnp.info/downloads/"
OY_PARENTS = "OYchpar.txt"      # ענף, ההורה שלו
OY_HAPS = "OYhaps.db.zip"       # ענף, והמוטציות שבו
USER_AGENT = "y-mt-dna-analyzer (https://github.com/sgbmzm/y-mt-dna-analyzer)"

# מוטציה שמסומנת בכוכבית או בסולמית חוזרת בכמה ענפים בעץ (אותו שינוי קרה יותר מפעם אחת, באופן בלתי תלוי),
# ולכן אי אפשר לקבוע לפיה ענף אחד - והיא לא נכנסת לטבלה
RECURRENT_MARKS = "*#"

# מספרים מינימליים: אם יצא הרבה פחות מזה משהו השתבש בהורדה או במבנה הקבצים, ועדיף לא לעדכן כלום
MIN_SNPS = 300_000
MIN_CLADES = 8_000


def download(name, oy_dir=None):
    """הקובץ של Open Y: מתיקייה מקומית אם יש, אחרת הורדה מהאתר. מחזיר (bytes, תאריך השינוי באתר)"""
    if oy_dir:
        path = Path(oy_dir) / name
        if path.exists():
            return path.read_bytes(), ""
    with urlopen(Request(OY_SITE + name, headers={"User-Agent": USER_AGENT}), timeout=120) as r:
        return r.read(), r.headers.get("Last-Modified", "")


def read_members(raw):
    """OYhaps.db.zip -> {ענף: קבוצת המוטציות שלו}. בתוך ה-zip יש כמה עותקים; לוקחים את החדש ביותר"""
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = max((i for i in z.infolist() if not i.is_dir()), key=lambda i: (i.date_time, i.file_size))
        print(f"{OY_HAPS}: {info.filename} ({info.date_time[:3]})")
        text = z.read(info).decode("utf-8", "replace")
    members = {}
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        branch = parts[0]
        names = set()
        for name in re.split(r"[,\s]+", " ".join(parts[1:])):
            if name and name[-1] not in RECURRENT_MARKS:
                names.add(name.upper())
        names.add(branch.split("-", 1)[-1].upper())  # השם שהענף קרוי עליו
        members[branch] = names
    return members


def read_parents(raw):
    """OYchpar.txt -> {ענף: ההורה שלו}"""
    parents = {}
    for line in raw.decode("utf-8", "replace").splitlines():
        parts = line.strip().split(",")
        if len(parts) == 2 and parts[0] and parts[1]:
            parents[parts[0]] = parts[1]
    return parents


def snp_to_clades(tree_data):
    """{שם מוטציה: קבוצת הענפים שלה בעץ של YFull}"""
    out = collections.defaultdict(set)
    for clade, snps in tree_data.clade_snps.items():
        for snp in snps:
            for name in snp.split("/"):
                if name:
                    out[name.upper()].add(clade)
    return out


def build(tree_data, members, parents):
    """
    מחזיר (שורות של מוטציות, שורות של פיצולים עמוקים).
    לכל ענף בעץ המאוחד מחפשים את הענף המקביל ב-YFull: קודם לפי שם הענף עצמו, ואחרת לפי המוטציות שבו
    (רק מוטציה שיש לה ענף אחד בלבד ב-YFull, ובאותה אות ראשית - כדי שטעות אחת לא תזרוק לענף אחר לגמרי).
    """
    yfull_snps = snp_to_clades(tree_data)
    graph = tree_data.graph

    same = {}
    for branch in set(members) | set(parents) | set(parents.values()):
        if branch in graph:
            same[branch] = branch
            continue
        votes = collections.Counter()
        for snp in members.get(branch, ()):
            for name in snp.split("/"):
                clades = yfull_snps.get(name)
                if clades and len(clades) == 1:
                    clade = next(iter(clades))
                    if clade[:1] == branch[:1]:  # אותה אות ראשית (A-..., J-...)
                        votes[clade] += 1
        if votes:
            same[branch] = votes.most_common(1)[0][0]

    def nearest(branch):
        """הענף הראשון שקיים ב-YFull: הענף עצמו, או ההורה שלו, וכן הלאה למעלה"""
        levels, seen = 0, set()
        while branch and branch not in seen:
            seen.add(branch)
            if branch in same:
                return same[branch], levels
            branch, levels = parents.get(branch), levels + 1
        return None, levels

    # אזור א: כל מוטציה שאינה בעץ של YFull, ושיש לה ענף אחד בלבד בעץ המאוחד
    where = collections.defaultdict(list)
    for branch, snps in members.items():
        for snp in snps:
            if snp not in yfull_snps:
                where[snp].append(branch)
    snp_rows = []
    for snp, branches in where.items():
        if len(branches) != 1:
            continue  # אותה מוטציה בכמה ענפים של העץ המאוחד - אין מיקום אחד
        clade, levels = nearest(branches[0])
        if clade:
            snp_rows.append(f"{snp}\t{clade}\t{levels}\t{branches[0]}")

    # אזור ב: לכל ענף של YFull - תתי-הענפים שבעץ המאוחד מתחתיו ואינם בעץ של YFull
    # (כך רואים שהעץ של FTDNA מפצל את הענף עמוק יותר). נשמרים רק הענפים הישירים מתחתיו.
    children = collections.defaultdict(list)
    for branch, parent in parents.items():
        children[parent].append(branch)
    clade_rows = []
    for clade in graph:
        below = sorted(b for b in children.get(clade, ()) if b not in graph)
        if below:
            clade_rows.append(f"{clade}\t{' '.join(below)}")

    return sorted(snp_rows), sorted(clade_rows)


def main(tree_path, version_path, out_path, oy_dir=None):
    version = Path(version_path).read_text(encoding="utf-8").strip()
    tree_data = tree.yfull_tree_to_tree_data(Path(tree_path), version=version)
    print(f"YFull tree {version}: {tree_data.graph.number_of_nodes():,} clades")

    haps_raw, haps_date = download(OY_HAPS, oy_dir)
    parents_raw, parents_date = download(OY_PARENTS, oy_dir)
    members = read_members(haps_raw)
    parents = read_parents(parents_raw)
    print(f"Open Y: {len(members):,} branches, {len(parents):,} parent links")

    snp_rows, clade_rows = build(tree_data, members, parents)
    print(f"bridge: {len(snp_rows):,} mutations, {len(clade_rows):,} branches with deeper sub-branches")
    if len(snp_rows) < MIN_SNPS or len(clade_rows) < MIN_CLADES:
        sys.exit(f"ERROR: too few rows ({len(snp_rows):,} / {len(clade_rows):,}) - not updating")

    header = [
        "#openy-bridge 1",
        "#built " + datetime.date.today().isoformat(),
        "#yfull-version " + version,
        "#oy-date " + (haps_date or parents_date or "?"),
        f"#mutations {len(snp_rows)}",
        f"#clades {len(clade_rows)}",
        "#source Open Y (https://ysnp.info) - a merge of the public trees of FTDNA, YFull and TheYTree",
    ]
    text = "\n".join(header + snp_rows + ["##clades"] + clade_rows) + "\n"
    tmp = str(out_path) + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8", newline="\n", compresslevel=9) as f:
        f.write(text)
    os.replace(tmp, out_path)
    print(f"{out_path}: {os.path.getsize(out_path) / 1e6:.2f} MB (uncompressed {len(text) / 1e6:.1f} MB)")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    oy = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--oy-dir=")), None)
    if len(args) != 3:
        sys.exit("usage: python additions/build_openy_bridge.py TREE.json VERSION.txt OUT.tsv.gz [--oy-dir=DIR]")
    main(*args, oy_dir=oy)
