# בדיקה: קריאת BAM של Y דרך samtools mpileup נותנת בדיוק אותן ספירות כמו הקריאה בפייתון, ובכמה זמן כל אחת.
#   python tests/bam_samtools_check.py SAMPLE.bam [...]   (samtools צריך להיות ב-PATH)
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
import yda_core as c  # noqa: E402

paths = c.find_required_files()
ref_path = next(p for p in paths.values() if "Msnps_hg38" in str(p))
ref = c.load_reference_data(ref_path)
positions = list(ref.positions.keys()) if hasattr(ref.positions, "keys") else list(ref.positions)
bad = 0
for bam in sys.argv[1:]:
    info = c.bam_detect_info(bam)
    t = time.time(); a = c.bam_count_alleles(bam, info["y_index"], positions); t1 = time.time() - t
    t = time.time(); b = c.bam_count_alleles_samtools(bam, info["y_name"], positions, "samtools"); t2 = time.time() - t
    diff = [p for p in set(a) | set(b) if a.get(p) != b.get(p)]
    bad += len(diff)
    print(f"{os.path.basename(bam)}: positions with reads {len(a):,} / {len(b):,}  differences {len(diff)}  "
          f"python {t1:.0f}s  samtools {t2:.0f}s  {diff[:3]}", flush=True)
print("IDENTICAL" if not bad else f"DIFFERENT ({bad})")
sys.exit(1 if bad else 0)
