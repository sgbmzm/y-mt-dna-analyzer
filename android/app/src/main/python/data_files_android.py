# "הוסף קובץ נתונים" באנדרואיד: קבצים שלא מופצים עם האפליקציה, והמשתמש מוסיף בעצמו (במחשב - שמים אותם בתיקיית הנתונים).
# הסוג מזוהה לפי התוכן, והקובץ מועתק לתיקיית הנתונים של האפליקציה בשם שהמנועים מחפשים:
#   ab_groups_snp.csv - קבוצות אבותינו (JewishDNA), mb_groups.csv - קבוצות אמותינו, private_db.html - מאגר mtDNA פרטי
import csv
import json
import os
import shutil
import traceback

KINDS = {
    "ab": ("ab_groups_snp.csv", "Paternal Jewish groups list (Avotaynu, JewishDNA)", "רשימת הקבוצות היהודיות בקו האבהי (אבותינו, JewishDNA)"),
    "mb": ("mb_groups.csv", "Maternal Jewish groups list (JewishDNA)", "רשימת הקבוצות היהודיות בקו האימהי (אמותינו, JewishDNA)"),
    "db": ("private_db.html", "Private mtDNA database (for 'Your sequence')", "מאגר mtDNA פרטי (ללשונית 'הרצף שלך')"),
}


def _he(lang, en, he):
    return he if lang == "he" else en


def _kind(path):
    """הסוג לפי התוכן, או None"""
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        head = f.read(3_000_000)
    first = head.split("\n", 1)[0].strip()
    # רק קובץ עם כל העמודות שהמנועים קוראים (קובץ חלקי היה מפיל את הניתוח)
    if {"AB-Group", "Final SNP", "Communities"} <= {c.strip() for c in next(csv.reader([first]), [])}:
        return "ab"
    if {"group", "yfull", "haplogroup"} <= {c.strip() for c in first.split(";")}:
        return "mb"
    if "const PACKED_DATA" in head and os.path.getsize(path) > 1_000_000:
        return "db"
    return None


def _reload(files_dir, kind):
    """המנועים טוענים את הקובץ החדש (בלי להפעיל מחדש)"""
    if kind == "ab":
        import yda_android
        s = yda_android._s
        if s.get("dir") == files_dir and s.get("m") is not None:
            s["ab"] = s["m"].load_ab_data(os.path.join(files_dir, KINDS["ab"][0]), s["tree"])
            s["paths"]["ab_groups_snp_path"] = os.path.join(files_dir, KINDS["ab"][0])


def present(files_dir, lang):
    """אילו קבצים נוספו: [[סוג, תיאור]]"""
    return json.dumps([[k, _he(lang, en, he)] for k, (name, en, he) in KINDS.items()
                       if os.path.exists(os.path.join(files_dir, name))], ensure_ascii=False)


def add(files_dir, lang, path):
    try:
        kind = _kind(path)
        if kind is None:
            return json.dumps({"ok": False, "error": _he(
                lang, "This file was not recognized. Data files that can be added: the Jewish groups lists of JewishDNA "
                      "(paternal: ab_groups_snp.csv, maternal: mb_groups.csv), and a private mtDNA database (HTML).",
                "הקובץ לא זוהה. קבצי נתונים שאפשר להוסיף: רשימות הקבוצות היהודיות של JewishDNA "
                "(קו אבהי: ab_groups_snp.csv, קו אימהי: mb_groups.csv), ומאגר mtDNA פרטי (HTML).")}, ensure_ascii=False)
        name, en, he = KINDS[kind]
        if kind == "db":  # מאגר פרטי אחד בלבד: מוחקים קובץ HTML גדול אחר שנוסף קודם
            for other in os.listdir(files_dir):
                if other.lower().endswith((".html", ".htm")) and other != name:
                    os.remove(os.path.join(files_dir, other))
        shutil.copyfile(path, os.path.join(files_dir, name))
        _reload(files_dir, kind)
        return json.dumps({"ok": True, "kind": kind, "text": _he(lang, "Added: ", "נוסף: ") + _he(lang, en, he)}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)


def remove(files_dir, kind):
    try:
        os.remove(os.path.join(files_dir, KINDS[kind][0]))
    except OSError:
        pass
    if kind == "ab":
        import yda_android
        s = yda_android._s
        if s.get("dir") == files_dir:
            s["ab"] = []
            s["paths"]["ab_groups_snp_path"] = None
    return "ok"
