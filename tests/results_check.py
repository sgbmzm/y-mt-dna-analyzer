# בדיקת "התוצאות לא השתנו": מריץ את שני המנועים (שורת הפקודה) על קבצי דוגמה, ומשווה את הענפים לתוצאות השמורות.
#   python tests/results_check.py           - בדיקה (נכשל אם ענף השתנה)
#   python tests/results_check.py --update  - שמירת התוצאות הנוכחיות (רק אחרי שינוי מכוון בתוצאות)
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
EXPECTED = os.path.join(HERE, "expected_results.json")


def make_samples(folder):
    """קבצי הדוגמה: 23andMe מלאכותי (Y ו-MT) ושני קובצי BAM של mtDNA (rCRS ו-hg19 Yoruba)"""
    src = open(os.path.join(HERE, "freeze_timing.py"), encoding="utf-8").read()
    src = src[:src.index("make_23andme(file)") + len("make_23andme(file)")]
    old_argv = sys.argv
    sys.argv = ["freeze_timing.py", "23andme", os.path.join(folder, "out.txt")]
    try:
        exec(compile(src, "freeze_timing", "exec"), {"__file__": os.path.join(HERE, "freeze_timing.py"), "__name__": "samples"})
    finally:
        sys.argv = old_argv
    subprocess.run([sys.executable, os.path.join(HERE, "make_test_bam.py"), "K1a1b1a", folder], check=True,
                   stdout=subprocess.DEVNULL)
    return {"23andme": os.path.join(folder, "synthetic_23andme.txt"),
            "bam_rcrs": os.path.join(folder, "test_rcrs.bam"), "bam_hg19": os.path.join(folder, "test_hg19.bam")}


def run(engine, path):
    out = subprocess.run([sys.executable, os.path.join(ROOT, engine), path], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", cwd=ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8"}).stdout
    if engine == "mtda_core.py":
        found = re.search(r"YOUR HAPLOGROUP:\s+(\S+)", out)
        deeper = re.search(r"(?:Very likely|Possibly):\s+(\S+)", out)
        return {"mt": found.group(1) if found else None, "mt_deeper": deeper.group(1) if deeper else None}
    found = re.search(r"SUMMARY:\s+(\S+)", out)
    return {"y": found.group(1) if found else None}


def main():
    with tempfile.TemporaryDirectory() as folder:
        results = {}
        for name, path in make_samples(folder).items():
            results[name] = {**run("mtda_core.py", path), **(run("yda_core.py", path) if name == "23andme" else {})}
    print(json.dumps(results, indent=2))
    if "--update" in sys.argv:
        with open(EXPECTED, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print("saved", EXPECTED)
        return 0
    expected = json.load(open(EXPECTED, encoding="utf-8"))
    changed = [f"{s}.{k}: {expected.get(s, {}).get(k)} -> {v}" for s, r in results.items() for k, v in r.items()
               if expected.get(s, {}).get(k) != v]
    if changed:
        print("RESULTS CHANGED:\n" + "\n".join(changed))
        return 1
    print("results unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
