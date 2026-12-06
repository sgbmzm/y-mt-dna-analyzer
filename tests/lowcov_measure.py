# מדידה (לפני כל שינוי): כמה עמוק ונכון מגיע ניתוח ה-Y הנוכחי ב-BAM, כשהכיסוי יורד.
# לכל דגימה: הענף בכיסוי המלא הוא "האמת". אחר כך מחלישים את ה-BAM (samtools view -s) לכמה אחוזים,
# ומריצים שוב את שורת הפקודה של yda_core. לכל הרצה:
#   correct  - הענף שנמצא הוא הענף המלא או ענף מעליו במסלול (תוצאה נכונה, אולי רדודה)
#   lost     - כמה ענפים הוא רדוד יותר מהענף המלא
#   WRONG    - ענף שלא במסלול של הענף המלא (טעות)
#   python tests/lowcov_measure.py OUT.md SAMPLE1.bam SAMPLE2.bam ...
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
FRACTIONS = [1.0, 0.3, 0.1, 0.05, 0.02, 0.01]
SEEDS = [11, 22]


def clade_of(bam):
    out = subprocess.run([sys.executable, os.path.join(ROOT, "yda_core.py"), bam, "--ref", "hg38"], capture_output=True,
                         text=True, encoding="utf-8", errors="replace", cwd=ROOT,
                         env={**os.environ, "PYTHONIOENCODING": "utf-8"}).stdout
    found = re.search(r"SUMMARY:\s+(\S+)", out)
    deeper = re.search(r"LIKELY DEEPER:\s+(\S+)\s+\((\d+)%\)", out)
    clade_of.deeper = (deeper.group(1), int(deeper.group(2))) if deeper else None
    return found.group(1) if found else None


def reads(bam):
    out = subprocess.run(["samtools", "view", "-c", "-F", "0x904", bam], capture_output=True, text=True).stdout
    return int(out.strip() or 0)


def main():
    out_path, bams = sys.argv[1], sys.argv[2:]
    import networkx as nx
    import yda_core
    tree = yda_core.load_yfull_tree(yda_core.find_required_files())
    graph = tree.graph
    lines = ["| sample | fraction | seed | Y reads | approx. Y depth | branch | result | branches lost | likely deeper | deeper result |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    summary = {}
    for bam in bams:
        name = os.path.basename(bam).split(".")[0]
        full = clade_of(bam)
        full_clean = (full or "").replace("*", "")
        total = reads(bam)
        print(name, "full:", full, total, flush=True)
        for frac in FRACTIONS:
            for seed in (SEEDS if frac < 1 else [0]):
                if frac < 1:
                    sub = f"/tmp/{name}_{frac}_{seed}.bam"
                    subprocess.run(["samtools", "view", "-b", "-s", f"{seed}{str(frac)[1:]}", "-o", sub, bam], check=True)
                    subprocess.run(["samtools", "index", sub], check=True)
                    clade, n = clade_of(sub), reads(sub)
                    deeper = clade_of.deeper
                else:
                    clade, n, deeper = full, total, None
                depth = n * 150 / 23_000_000  # כ-23 מיליון בסיסים ניתנים למיפוי ב-Y
                c = (clade or "").replace("*", "")
                if not clade:
                    verdict, lost = "no result", ""
                elif c == full_clean:
                    verdict, lost = "correct (same)", 0
                elif c in graph and full_clean in graph and c in nx.ancestors(graph, full_clean):
                    lost = nx.shortest_path_length(graph, c, full_clean)
                    verdict = "correct (shallower)"
                else:
                    verdict, lost = "WRONG", ""
                dv = ""
                if deeper:
                    d = deeper[0]
                    if d == full_clean or (d in graph and full_clean in graph and d in nx.ancestors(graph, full_clean)):
                        dv = f"correct (+{nx.shortest_path_length(graph, c, d) if c in graph and d in graph and nx.has_path(graph, c, d) else '?'})"
                    else:
                        dv = "WRONG"
                lines.append(f"| {name} | {frac} | {seed or '-'} | {n:,} | {depth:.2f}x | {clade} | {verdict} | {lost} | "
                             f"{(deeper[0] + ' ' + str(deeper[1]) + '%') if deeper else ''} | {dv} |")
                summary.setdefault(frac, []).append((verdict, lost, dv))
                print(lines[-1], flush=True)
    lines += ["", "| fraction | runs | wrong | no result | average branches lost (correct runs) | likely deeper: shown | correct | WRONG |",
              "|---|---|---|---|---|---|---|---|"]
    for frac, rows in summary.items():
        ok = [l for v, l, _ in rows if v.startswith("correct")]
        shown = [d for _, _, d in rows if d]
        lines.append(f"| {frac} | {len(rows)} | {sum(v == 'WRONG' for v, _, _ in rows)} | {sum(v == 'no result' for v, _, _ in rows)} | "
                     f"{(sum(ok) / len(ok)):.1f} | {len(shown)} | {sum(d.startswith('correct') for d in shown)} | "
                     f"{sum(d == 'WRONG' for d in shown)} |" if ok else f"| {frac} | {len(rows)} | - | - | - | - | - | - |")
    text = "\n".join(lines)
    open(out_path, "w", encoding="utf-8").write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
