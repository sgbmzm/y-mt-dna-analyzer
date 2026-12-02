The code is for personal use only - not for profit

**The program is run from `y-mt-dna-analyzer.py`** (the combined window)

The code is in two files, and both must be in the same folder:
- `yda_gui.py` - the window (tkinter) only
- `yda_core.py` - all the logic: reading DNA files (VCF, BAM, raw files of the testing companies), the reference, the YFull tree calculation, the Avotaynu groups and the result texts. No tkinter.

This code is still a work in progress, and I expect to update it from time to time.

**files is now available here: https://github.com/sgbmzm/y-mt-dna-analyzer/releases/tag/auto-build**
The file is not signed, because signing costs money, but there really are no viruses in it.
The built files already include both code files.

or run the python code (It is recommended through the software https://thonny.org/) - download the repository and run `y-mt-dna-analyzer.py`.

Command line (no window):
```
python yda_core.py my_file.bam
python yda_core.py my_file.vcf --out results.txt
python yda_core.py my_file.vcf --sample NAME        (a VCF with several samples)
python yda_core.py my_file.txt --ref hg19           (if the reference is not detected)
python yda_core.py --snps "M172+, L24+"
```

update_tree_version:
https://github.com/YFullTeam/YTree/

Use the latest Reference file from here
https://ybrowse.org/gbrowse2/gff/snps_hg38.vcf.gz
This file is updated every day with new variants

You also need the Reference file "Msnps_hg19.vcf.gz" that I made from the file https://ybrowse.org/gbrowse2/gff/snps_hg19.csv (because there is a problem of mixing genomic locations between the two references in the file https://ybrowse.org/gbrowse2/gff/snps_hg38.vcf.gz)

Both files should be in the folder where the code is saved.

This code analyzes which branch of the Y chromosome tree the sample is on.
It extracts Y chromosome data from raw files from FTDNA, MyHeritage, Ancestry, 23&Me, and from whole genome (or only-y) VCF files (including ftdna-big-y-vcf).
**There is no need to extract the raw files. The current software can process them both when compressed and when extracted.**

BAM files (aligned to hg19 or hg38) are also supported, including low-coverage WGS (for example a Y/MT BAM extracted with WGS Extract). The BAM reader is pure Python, so it works on Windows too.
For a large whole-genome BAM, put its `.bai` index next to it, so only the Y chromosome is read.
A BAM aligned to hg19 is analyzed with the full hg38 reference, converted to hg19 positions with the chrY part of UCSC's `hg38ToHg19.over.chain` (embedded in the code).


Some files contain only a small amount of Y chromosome information, so the result is a high branch that is not up-to-date.
Usually, VCF files will yield a up-to-date branch

This code was born only because of https://pypi.org/project/yclade/
Thank them for that.

This code was created in collaboration with GPT-Chat. It stopped a lot for me.

<img width="802" height="608" alt="image" src="https://github.com/user-attachments/assets/3c646631-ac8e-4c47-9c9a-af65f5ab7cbd" />



## Android
The folder `android/` has an Android app (Kotlin + [Chaquopy](https://chaquo.com/chaquopy/)) that uses the same `yda_core.py`.
Everything is calculated on the phone; the app has no internet permission.
The APK is built manually with the workflow "Build Android APK" and uploaded to the `auto-build` release.
The first analysis with each reference takes longer on the phone (the reference index is built once and saved).
