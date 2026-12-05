"""Run the distributed decoder on synthetic alignments with checked references."""
import gzip
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cram_import import (REFERENCES, MissingReference, WindowsInputPathError, extract, fetch_reference, inspect_bam,
                         save_bam, stage_windows_input, store_reference)
from mtda_core import bam_detect_info as mt_info, bam_pileup
from yda_core import bam_detect_info as y_info, bam_count_alleles

ASSETS = ROOT / "cram_assets"
ENGINE = ASSETS / "bin" / ("samtools.exe" if sys.platform == "win32" else "samtools")


def samtools(*args):
    return subprocess.check_output([str(ENGINE), *map(str, args)], text=True)


def run_case(root, profile, scenario, expected, padded=0, multi=False):
    root.mkdir()
    fasta, sam = root / "source.fa", root / "source.sam"
    sequences, digests = {}, {}
    for target, (name, variant) in profile.items():
        if scenario == "missing-y" and target == "Y":
            continue
        digest = REFERENCES[target][1][variant][2]
        sequences[name] = gzip.decompress((ASSETS / "ref" / (digest + ".gz")).read_bytes())
        digests[name] = digest
    if multi:
        sequences["chrOther"] = b"A" * 500
    for i in range(max(0, padded - len(sequences))):
        sequences[f"decoy{i}"] = b"A" * 30
    with fasta.open("wb") as stream:
        for name, sequence in sequences.items():
            stream.write(b">" + name.encode() + b"\n")
            for i in range(0, len(sequence), 80):
                stream.write(sequence[i:i + 80] + b"\n")
    samtools("faidx", fasta)
    wanted = []
    with sam.open("w", encoding="ascii") as stream:
        stream.write("@HD\tVN:1.6\tSO:coordinate\n")
        for name, sequence in sequences.items():
            stream.write(f"@SQ\tSN:{name}\tLN:{len(sequence)}\n")
        for target, (name, _) in profile.items():
            if expected[target]:
                start = 3000000 if target == "Y" else 100
                seq = sequences[name][start:start + 30].decode()
                record = f"{target}read\t0\t{name}\t{start + 1}\t60\t30M\t*\t0\t0\t{seq}\t" + "I" * 30
                wanted.append(record)
                stream.write(record + "\n")
        if multi:
            stream.write("other\t0\tchrOther\t1\t60\t30M\t*\t0\t0\t" + "A" * 30 + "\t" + "I" * 30 + "\n")
    original = root / "original.bam"
    samtools("view", "-b", "-o", original, sam)
    assert inspect_bam(original, ENGINE) == expected
    samtools("index", original)
    assert inspect_bam(original, ENGINE) == expected
    cram = root / "source.cram"
    options = ("--output-fmt-option", "multi_seq_per_slice=1") if multi else ()
    samtools("view", "-C", "-T", fasta, *options, "-o", cram, sam)
    if scenario in ("paired", "hg38-195"):
        samtools("index", cram)
    if scenario == "bad-index":
        Path(str(cram) + ".crai").write_bytes(b"not an index")
    if scenario == "בדיקה":
        named_cram = root / "דגימה.cram"
        named_bam = root / "דגימה.bam"
        cram.rename(named_cram)
        original.rename(named_bam)
        Path(str(original) + ".bai").rename(Path(str(named_bam) + ".bai"))
        cram, original = named_cram, named_bam
        assert inspect_bam(original, ENGINE) == expected
    work = root / ("עבודה" if scenario == "בדיקה" else "work")
    work.mkdir()
    hidden = fasta.with_suffix(".hidden")
    fasta.rename(hidden)
    try:
        if multi:
            try:
                extract(cram, work, ASSETS / "ref", ENGINE)
            except MissingReference as error:
                missing = error.missing
            else:
                raise AssertionError("Fixture should require its additional reference")
            assert [m["SN"] for m in missing] == ["chrOther"], missing
            # the same sequence as if downloaded from EBI (checked by MD5), then the CRAM opens without a local FASTA
            cache = root / "ebi-cache"
            try:
                store_reference(io.BytesIO(b"C" * 500), missing[0]["M5"], cache)
            except ValueError:
                pass
            else:
                raise AssertionError("A sequence with a wrong MD5 was stored")
            store_reference(io.BytesIO(b"AAAA\n" * 125), missing[0]["M5"], cache)
            ebi_work = root / "ebi-work"
            ebi_work.mkdir()
            ebi = extract(cram, ebi_work, ASSETS / "ref", ENGINE, downloaded=cache)
            assert {k: ebi["status"][k].get("count", 0) for k in REFERENCES} == expected, ebi
            wrong = root / "wrong.fa"
            original_ref = hidden.read_bytes()
            i = original_ref.index(b"\n") + 1
            wrong.write_bytes(original_ref[:i] + b"X" + original_ref[i + 1:])
            wrong_work = root / "wrong-work"
            wrong_work.mkdir()
            try:
                extract(cram, wrong_work, ASSETS / "ref", ENGINE, local_reference=wrong)
            except ValueError as error:
                assert "does not match" in str(error), error
            else:
                raise AssertionError("Wrong local FASTA was accepted")
            work = root / "fallback"
            work.mkdir()
            hidden.rename(fasta)
            result = extract(cram, work, ASSETS / "ref", ENGINE, local_reference=fasta)
        else:
            result = extract(cram, work, ASSETS / "ref", ENGINE)
            if scenario == "paired" and sys.platform.startswith("linux"):
                # Android reads the picked files as /proc/self/fd/N, without copying them
                fds = [os.open(cram, os.O_RDONLY), os.open(str(cram) + ".crai", os.O_RDONLY)]
                try:
                    fd_work = root / "fd-work"
                    fd_work.mkdir()
                    by_fd = extract(f"/proc/self/fd/{fds[0]}", fd_work, ASSETS / "ref", ENGINE,
                                    index=f"/proc/self/fd/{fds[1]}", pass_fds=fds)
                finally:
                    for fd in fds:
                        os.close(fd)
                assert not (fd_work / "source.crai").exists(), "The picked CRAI was not used"
                assert {k: by_fd["status"][k].get("count", 0) for k in REFERENCES} == expected, by_fd
                print("read-by-fd passed", flush=True)
    finally:
        if hidden.exists():
            hidden.rename(fasta)
    assert {k: result["status"][k].get("count", 0) for k in REFERENCES} == expected, result
    assert bool(result["bam"]) == bool(sum(expected.values())), result
    if scenario == "missing-y":
        assert result["status"]["Y"]["state"] == "missing"
    if result["bam"]:
        output = root / "saved.bam"
        save_bam(result["bam"], output)
        assert inspect_bam(output, ENGINE) == expected
        assert [line.split("\t")[:11] for line in samtools("view", output).splitlines()] == [
            line.split("\t") for line in wanted]
        assert output.with_suffix(".bam.bai").is_file()
        if expected["Y"]:
            def y_alleles(path):
                return bam_count_alleles(str(path), y_info(path)["y_index"], [3000001])
            assert y_alleles(original) == y_alleles(output)
        if expected["MT"]:
            def mt_counts(path):
                info = mt_info(path)
                return bam_pileup(str(path), info["mt_index"], info["mt_length"])
            assert mt_counts(original) == mt_counts(output)
        try:
            save_bam(result["bam"], output)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Existing BAM was overwritten")
    print("hebrew-path" if scenario == "בדיקה" else scenario, "passed", flush=True)


hg19 = {"Y": ("Y", 0), "MT": ("MT", 0)}
hg38 = {"Y": ("chrY", 2), "MT": ("chrM", 0), "Y-alt": ("chrY_KI270740v1_random", 0)}
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    for case, profile, counts, padded, multi in (
        ("paired", hg19, (1, 1, 0), 0, False),
        ("mt-only", hg19, (0, 1, 0), 0, False),
        ("empty", hg19, (0, 0, 0), 0, False),
        ("missing-y", hg19, (0, 1, 0), 0, False),
        ("bad-index", hg19, (1, 1, 0), 0, False),
        ("hg38-195", hg38, (1, 1, 1), 195, False),
        ("hg38-455", hg38, (1, 0, 0), 455, False),
        ("בדיקה", {"Y": ("Y", 3), "MT": ("chrM", 1)}, (1, 1, 0), 0, False),
        ("multi-reference", hg38, (1, 1, 1), 0, True),
    ):
        run_case(root / ("hebrew" if case == "בדיקה" else case), profile, case, dict(zip(REFERENCES, counts)), padded, multi)


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    source = root / "דגימה.cram"
    source.write_bytes(b"CRAM")
    index = Path(str(source) + ".crai")
    index.write_bytes(b"test index")
    work = root / "work"
    work.mkdir()
    with patch("cram_import.sys.platform", "win32"):
        staged, staged_index = stage_windows_input(source, work, ".cram", ".crai")
        assert staged.samefile(source)
        assert staged_index.read_bytes() == b"test index"
        staged.unlink()
        staged_index.unlink()
        with patch("cram_import.os.link", side_effect=OSError("cross-device link")), \
             patch("cram_import.windows_short_path", return_value=None), \
             patch("cram_import.shutil.copyfile", side_effect=AssertionError("genome was copied")):
            try:
                stage_windows_input(source, work, ".cram", ".crai")
            except WindowsInputPathError:
                pass
            else:
                raise AssertionError("Expected immediate error without a hard link or short path")
    assert not list(work.iterdir())
    print("windows-input-no-copy passed", flush=True)


if os.environ.get("CRAM_NETWORK_TEST"):  # in GitHub Actions: a real download from EBI (rCRS, 16,569 bases)
    rcrs = "c68f52674c9fb33aef52dcf399755519"
    with tempfile.TemporaryDirectory() as temporary:
        stored = fetch_reference(rcrs, temporary)
        assert stored.read_bytes() == gzip.decompress((ASSETS / "ref" / (rcrs + ".gz")).read_bytes())
    print("ebi-download passed", flush=True)
