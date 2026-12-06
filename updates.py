# בדיקת עדכונים אחת לכל התוכנה: העצים, רשימות הקבוצות היהודיות, והתוכנה עצמה.
# פעם ביום, ברקע. נקראים רק מספרי גרסה וקבצים ציבוריים מהמאגר - שום מידע מהמשתמש לא נשלח.
import hashlib
import json
import os
import time
from urllib.request import Request, urlopen

REPO = "sgbmzm/y-mt-dna-analyzer"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/required_files/"
LARGE = f"https://github.com/{REPO}/releases/download/required_large_files/"
LATEST_RELEASE = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOAD_PAGE = f"https://github.com/{REPO}/releases/latest"
LISTS = ("kohanim_leviim.csv",)  # רשימות הקבוצות היהודיות לא מופצות דרך המאגר
STATE_FILE = "update_check.json"


def _get(url, timeout=20):
    import ssl
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        context = ssl.create_default_context()
    with urlopen(Request(url, headers={"User-Agent": "y-mt-dna-analyzer"}), timeout=timeout, context=context) as r:
        return r.read()


def _version_tuple(text):
    return tuple(int(x) for x in "".join(c if c.isdigit() or c == "." else " " for c in text).split()[0].split(".") if x)


def due(data_dir, hours=24):
    try:
        with open(os.path.join(data_dir, STATE_FILE), encoding="utf-8") as f:
            return time.time() - json.load(f).get("checked", 0) > hours * 3600
    except Exception:
        return True


def check(data_dir, app_version, y_version, mt_version, local_lists):
    """local_lists: {שם קובץ: נתיב הקובץ שבשימוש}. מחזיר מה חדש: {"app", "y", "mt", "lists"} (ריק = אין עדכון)"""
    found = {}
    try:
        tag = json.loads(_get(LATEST_RELEASE)).get("tag_name", "")
        if tag and _version_tuple(tag) > _version_tuple(app_version):
            found["app"] = tag.lstrip("v")
    except Exception:
        pass
    for key, name, local in (("y", "yda_yfull_tree_version.txt", y_version), ("mt", "mtda_mtree_version.txt", mt_version)):
        try:
            remote = _get(LARGE + name).decode("utf-8").strip()
            if local and remote and remote != str(local).replace("( !!!)", "").strip():
                found[key] = remote
        except Exception:
            pass
    changed = []
    for name in LISTS:
        try:
            remote = _get(RAW + name)
            path = local_lists.get(name)
            local = open(path, "rb").read() if path and os.path.exists(path) else b""
            if remote and hashlib.sha1(remote).digest() != hashlib.sha1(local).digest():
                changed.append(name)
        except Exception:
            pass
    if changed:
        found["lists"] = changed
    try:
        with open(os.path.join(data_dir, STATE_FILE), "w", encoding="utf-8") as f:
            json.dump({"checked": time.time(), "found": found}, f)
    except OSError:
        pass
    return found


def download_lists(names, targets):
    """targets: {שם קובץ: תיקייה}. שומר את הרשימות העדכניות מהמאגר"""
    for name in names:
        data = _get(RAW + name)
        os.makedirs(targets[name], exist_ok=True)
        with open(os.path.join(targets[name], name), "wb") as f:
            f.write(data)
