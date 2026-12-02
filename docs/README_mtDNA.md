The code is for personal use only - not for profit

**The program is run from `y-mt-dna-analyzer.py`** (the combined window). The mtDNA part: `mtda_gui.py` (the window) **+ mtda_core.py** (all the logic).

`mtda_core.py` is pure Python with no outside libraries and no user interface, so the same logic can be used from any interface:
the tkinter window on the computer, an Android app (Chaquopy), or a web page (Pyodide). It also runs alone from the command line.

This code is still a work in progress, and I expect to update it from time to time.

Part of https://github.com/sgbmzm/y-mt-dna-analyzer (together with the Y-DNA part)

This code finds the **mitochondrial (mtDNA) haplogroup** of a sample on the [YFull MTree](https://github.com/YFullTeam/MTree).

Run the python code (it is recommended through the software https://thonny.org/), or the built files (when available) here:
https://github.com/sgbmzm/y-mt-dna-analyzer/releases/tag/auto-build

**Which file to download:**
| System | Usual choice | Without installing | Single file (handy, but if it fails - try another) |
|---|---|---|---|
| Windows | `..._win_x64_installer.exe` | `..._win_x64_onedir.zip` (unzip, run `mt-dna-analyzer.exe` inside) | `..._win_x64_onefile.exe` |
| Linux | `..._linux_x64_onedir.zip` | same | `..._linux_x64_onefile` |
| Mac (Apple Silicon, M1 and later) | `..._mac_arm64_app.zip` (double click to unzip, then open the app; the first time: right click → Open) | | |

The single file unpacks itself to a temporary folder each time it runs, so it opens a few seconds slower and antivirus software may block it more often.

Only the standard Python library is needed (tkinter for the window). `platformdirs` is optional.

## Supported input files
* **BAM** – whole genome (WGS), or a Y/MT BAM extracted with WGS Extract.
  * chrM aligned to rCRS (hg38, GRCh37 / hs37d5 "MT", 16569 bp) – used directly.
  * chrM of UCSC hg19 (Yoruba, 16571 bp) – the positions are converted to rCRS automatically (by alignment).
  * For a large whole-genome BAM, put its `.bai` index next to it, so only the mitochondrial reads are read.
  * The BAM reader is pure Python (no pysam / samtools), so it works on Windows too.
* **VCF / VCF.GZ** with chrM / MT (rCRS positions).
* **Raw DNA files** from 23andMe, Ancestry, MyHeritage, FTDNA (only the MT lines; zip / gz are fine). These contain only a few hundred MT positions, so the result is usually a high branch.
* **FASTA** of a full mitochondrial sequence.
* **Sanger sequencing – AB1 files** (one file, or several files of the same test together, e.g. HVR1 + HVR2, forward + reverse).
  The bases and the quality of every base are read from the AB1 file, the low-quality ends are cut,
  the place and direction on rCRS are found automatically (forward / reverse primer, circular 16569 → 1),
  and the read is aligned with gaps, so an insertion or deletion does not spoil the rest of the read.
  Only bases with quality ≥ 20 are used (insertions / deletions ≥ 30). Positions outside the read are unknown.
  A partial sequence (FASTA / text / pasted) is handled the same way, without quality data.
* **Manual list of mutations** relative to rCRS, e.g. `73G 263G 750G 1438G 4769G 8860G 15326G 16519C`.
  A list does not say what was tested, so you choose: **only the listed positions** (the safe default – everything else is unknown), the **full sequence** (every position not in the list is like rCRS), or **tested ranges** (e.g. HVR1 `16024-16383`, or the control region). "73G" from a full sequence and "73G" from a test of position 73 alone give completely different results. VCF files get the same question (default: full sequence). Command line: `--coverage full|listed|"16024-16569,1-576"|HVR1|HVR2`.

## How the haplogroup is chosen
For every branch of the tree the expected mutations (relative to rCRS) are compared with the sample, only in the positions that are covered in the sample.
The score is like Haplogrep (Kulczynski): `(found/expected + found/sample) / 2`, calculated relative to the root of the tree (about RSRS), and mutations that repeat many times in the tree (hotspots) get a lower weight.
Insertions / deletions are shown but not scored. Positions 3107, 16182, 16183 are ignored.

The details show every branch on the path: `+` derived, `-` not derived, `?` no coverage, `r` mutates again later on the path, `~` indel.

## Population data (independent database)
The tab **"Population data (independent)"** shows, for your branch, how many samples of each Jewish community and of each
region (Europe, Middle East, North Africa, rest of the world) are in that branch, and how many times the branch is more
common among a Jewish community than in its region. It is based on a **private data collection of mtDNA sequences**
(142,113 samples without duplicates). Only a summary is kept (`required_files/mtda_population_summary.csv` – counts only,
no samples). Every branch in the summary is stored by its defining mutations, so it keeps matching after YFull tree updates.
The summary is rebuilt only when the data collection changes: `python tools/build_population_summary.py <data file>`.

## Outputs
* Three levels: **confirmed**, **very likely** (≥90%, with a rough % estimate and the reason – usually a partial test where a close branch could carry the same mutation privately), **possible**.
* Best branch and **confirmed (safe) branch** – the common ancestor of the best branch and all competing branches (branches in another line of the tree, supported by the sample, with at most one found mutation less). In mtDNA one mutation alone is not enough to decide between branches.
* **Jewish maternal groups ("Imoteinu", MB groups of [jewishdna.net](https://jewishdna.net/Mtdna.html))** – for every group related to your branch: you are in it, you are above it (and which mutations must still be tested), or you are not in it (and why). A group is a **verified Jewish branch** only if at least 80% of the testers in its FTDNA branch are in the Jewish group (and at least 10 testers); otherwise it is a branch that includes Jews and non-Jews. The groups are based mainly on Ashkenazi Jews. The list is built in, and can be edited in the file `mtda_mb_groups.csv` in the data folder (menu → Edit the Jewish groups list). In the `markers` column, `T58C` = a mutation the group has, `no:T16519C` = a mutation the group does not have.
* Full report (TXT), with the sample mutations relative to rCRS and relative to RSRS
* Consensus sequence of the sample in rCRS coordinates (FASTA) – can be uploaded to YFull / Haplogrep / mitoverse
* Haplogrep `.hsd` line
* Links to the branch in the YFull MTree and in FTDNA mtDNA Discover (for YFull-only names like K1-a4b1b, the nearest branch with a classic name)

## Command line
```
python mtda_core.py sample.bam
python mtda_core.py sample.bam --out report.txt --fasta sample_mt.fasta --hsd sample.hsd
python mtda_core.py --mutations "73G 263G 16519C" --coverage full
python mtda_core.py read_F.ab1 read_R.ab1
```
`python y-mt-dna-analyzer.py` opens the window. From the command line: `python mtda_core.py FILE`.

## Required files (folder `required_files`)
* The revised Cambridge Reference Sequence (rCRS, NC_012920) and the RSRS differences are built into the code.
* `mtda_mtree.json`, `mtda_mtree_version.txt` – YFull MTree, updated every month automatically by a GitHub workflow.
  The files can also be downloaded / updated from the menu of the software (from this repository, or directly from the YFull MTree repository if that fails).

The YFull MTree is published by YFull under the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license.

## Test
`python tests/make_test_bam.py K1a1b1a /tmp/mtda_test` creates two synthetic BAM files (rCRS and hg19 Yoruba) of a known haplogroup.

This code was created in collaboration with Claude (Anthropic).
