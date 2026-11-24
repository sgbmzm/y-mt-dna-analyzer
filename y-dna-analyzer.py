# y-dna-analyzer - חלק ה-Y לבד (חלון עצמאי).
# התוכנה המשולבת (Y + mtDNA): y-mt-dna-analyzer.py
# קבצים דרושים באותה תיקייה: yda_gui.py (החלון), yda_core.py (הלוגיקה), ותיקיית required_files
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yda_gui  # noqa: E402

if __name__ == "__main__":
    yda_gui.build()
