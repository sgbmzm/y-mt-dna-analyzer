# build_population_summary.py
# בונה קובץ סיכום (ספירות בלבד) מתוך אוסף נתונים פרטי של רצפי mtDNA (קובץ HTML שהנתונים מוטמעים בו).
# הנתונים עצמם לא נשמרים - רק כמה דגימות מכל קבוצה (קהילה יהודית / מדינה) נמצאות בכל ענף של עץ YFull.
#
# שימוש:  python tools/build_population_summary.py mtDNA_search.html [--out required_files/mtda_population_summary.csv]
# הסקריפט משתמש בכל הליבות של המחשב, מציג התקדמות, ואם נעצר באמצע - ממשיך מאיפה שהפסיק (קובץ checkpoint).
#
# כל ענף נשמר לפי המוטציות שמגדירות אותו (ולא רק לפי השם), כדי שהסיכום ימשיך להתאים גם אחרי שעץ YFull מתעדכן.
import argparse
import base64
import gzip
import json
import os
import re
import sys
import time
from collections import defaultdict
from multiprocessing import Pool, cpu_count

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import mtda_core as core  # noqa: E402

JEWISH = {
    'Ashkenazi Jewish', 'Mountain Jews (Azerbaijan)', 'Georgian Jews', 'Beta Israel (Ethiopian Jews)', 'Cochin Jews',
    'Bene Israel Jews', 'Iranian Jews', 'Iraqi Jews', 'Kurdish Jews', 'Bukharan Jews', 'Afghan Jews', 'Syrian Jews',
    'Yemenite Jews', 'Algerian Jews', 'Libyan Jews', 'Moroccan Jews', 'Tunisian Jews', 'Belmonte Jews', 'Bulgarian Jews',
    'Italian Jews', 'Turkish Jews', 'Greek Jews', 'Rhodes Jews', 'Spanish Jews', 'Surinamese Jews',
    'Sephardi Jews (Netherlands)', 'Sephardi Jews (former Yugoslavia)', 'Sephardi Jews (unstated country)',
    'Chueta (Mallorca)', 'Sephardi Jews (Litke)', 'Mountain Jews (Caucasus)', 'Lakhlukh Jews'}
SELF_REPORTED = 'Jewish (self-reported)'
# אותה קהילה בשם אחר במאגר (למשל רצפים מלאים מ-GenBank)
POP_ALIASES = {'Chueta': 'Chueta (Mallorca)'}
# מדינות עם הרבה יהודים: דגימה בלי תיוג אוכלוסייה משם לא נספרת כ"לא יהודית"
UNLABELLED_EXCLUDED_COUNTRIES = {'Israel'}

_G = {}


def _init():
    rcrs, tree = core.load_base_data(os.path.join(ROOT, "required_files"))
    _G["rcrs"], _G["tree"] = rcrs, tree


def _classify(item):
    """item = (variants, coverage_text). מחזיר (best, safe, level)"""
    variants, coverage = item
    rcrs, tree = _G["rcrs"], _G["tree"]
    try:
        s = core.parse_mutation_list(variants, rcrs, coverage=coverage)
        res = core.score_tree(tree, s, 1)
        sf = res.safe or {}
        return (res[0]["idx"], sf.get("idx", res[0]["idx"]), sf.get("level", "confirmed"))
    except Exception:
        return None


def load_payload(html_path):
    with open(html_path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    m = re.search(r'const PACKED_DATA = "([^"]+)"', text)
    if not m:
        raise SystemExit("PACKED_DATA was not found in this file")
    return json.loads(gzip.decompress(base64.b64decode(m.group(1))))


def group_of(sample, d):
    pop = d["populations"][sample["p"]]
    country = d["countries"][sample["c"]]
    pop = POP_ALIASES.get(pop, pop)
    if pop in JEWISH:
        return "J:" + pop
    if pop == SELF_REPORTED:
        return "X:Jewish (self-reported, GenBank)"  # נשמר כמידע נוסף בלבד - לא נכנס להשוואות
    if not pop and not country:
        return None
    if not pop and country in UNLABELLED_EXCLUDED_COUNTRIES:
        return "X:" + country + " (unlabelled)"  # מידע נוסף בלבד - לא ידוע מי האנשים
    if "Jew" in pop:
        return None
    return "C:" + (country or "unknown") + "|" + (d["continents"][sample["n"]] or "")


def node_signature(tree, idx):
    """חתימה של ענף: המוטציות שלו + של שני הענפים שמעליו"""
    sig = []
    for n in tree.path(idx)[::-1][:3]:
        sig.append("+".join(sorted(m.raw for m in tree.muts[n])) or tree.names[n])
    return " < ".join(sig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--out", default=os.path.join(ROOT, "required_files", "mtda_population_summary.csv"))
    ap.add_argument("--checkpoint", default="population_checkpoint.json")
    ap.add_argument("--workers", type=int, default=cpu_count())
    ap.add_argument("--max-minutes", type=float, default=0, help="stop after N minutes (the next run continues)")
    args = ap.parse_args()

    d = load_payload(args.html)
    samples = [x for x in d["samples"] if x.get("x") != 1 and d["ages"][x["g"]] != "Likely ancient"]
    items = {}
    for x in samples:
        r = x["r"]
        full = r == [1, 16569]
        cov = "full" if full else ",".join(f"{r[i]}-{r[i + 1]}" for i in range(0, len(r), 2))
        items[(x["v"], cov)] = None
    keys = list(items)

    done = {}
    if os.path.exists(args.checkpoint):
        with open(args.checkpoint, "r") as f:
            done = {tuple(json.loads(k)): v for k, v in json.load(f).items()}
    todo = [k for k in keys if k not in done]
    print(f"{len(samples):,} samples, {len(keys):,} different sequences, {len(done):,} done, {len(todo):,} to do", flush=True)

    t0 = time.time()
    last_save = t0
    with Pool(args.workers, initializer=_init) as pool:
        for i, (k, res) in enumerate(zip(todo, pool.imap(_classify, todo, chunksize=20)), start=1):
            done[k] = res
            now = time.time()
            if i % 500 == 0:
                rate = i / (now - t0)
                print(f"{len(done):,} / {len(keys):,} - about {int((len(todo) - i) / rate / 60)} minutes left", flush=True)
            if now - last_save > 60:
                with open(args.checkpoint, "w") as f:
                    json.dump({json.dumps(list(kk)): vv for kk, vv in done.items()}, f)
                last_save = now
            if args.max_minutes and now - t0 > args.max_minutes * 60:
                break
    with open(args.checkpoint, "w") as f:
        json.dump({json.dumps(list(kk)): vv for kk, vv in done.items()}, f)
    if len(done) < len(keys):
        print(f"Stopped: {len(done):,} / {len(keys):,}. Run again to continue.")
        return

    # ספירה: לכל ענף (במקום שבו הדגימה יושבת) ולכל קבוצה
    _init()
    tree = _G["tree"]
    counts = defaultdict(int)  # (node, kind, level, group) -> count
    for x in samples:
        g = group_of(x, d)
        if g is None:
            continue
        r = x["r"]
        full = r == [1, 16569]
        cov = "full" if full else ",".join(f"{r[i]}-{r[i + 1]}" for i in range(0, len(r), 2))
        res = done.get((x["v"], cov))
        if not res:
            continue
        best, safe, level = res
        kind = "full" if full else "partial"
        counts[(safe, kind, "c", g)] += 1  # עד הענף הוודאי
        if best != safe and level == "very likely":
            counts[(best, kind, "l", g)] += 1  # ענף סביר מאוד
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(f"# Population summary - counts only, based on a private data collection of mtDNA sequences "
                f"({len(samples):,} samples without duplicates, data built {d.get('built', '?')}).\n")
        f.write(f"# YFull MTree used for the classification: {tree.version}. Created {time.strftime('%Y-%m-%d')}.\n")
        f.write("# kind: full = full sequence, partial = part of the sequence. level: c = confirmed branch, l = very likely branch.\n")
        f.write("# group: J:<Jewish community>, C:<country>|<continent>, X:<reference only, not used in comparisons>\n")
        f.write("signature;branch;kind;level;group;count\n")
        for (node, kind, level, g), n in sorted(counts.items(), key=lambda kv: (tree.names[kv[0][0]], kv[0][1:])):
            f.write(f"{node_signature(tree, node)};{tree.names[node]};{kind};{level};{g};{n}\n")
    print(f"Written {args.out}: {len(counts):,} rows")


if __name__ == "__main__":
    main()
