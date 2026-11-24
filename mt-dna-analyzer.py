# mt-dna-analyzer - חלק ה-mtDNA לבד (חלון עצמאי).
# התוכנה המשולבת (Y + mtDNA): y-mt-dna-analyzer.py
# קבצים דרושים באותה תיקייה: mtda_gui.py (החלון), mtda_core.py (הלוגיקה), ותיקיית required_files
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mtda_gui  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(mtda_gui.run_cli(sys.argv[1:]))
    mtda_gui.run_gui()
