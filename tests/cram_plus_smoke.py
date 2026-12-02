"""Exercise the actual packaged decoder against synthetic alignments."""
import gzip
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cram_import import REFERENCES, extract, save_bam

ASSETS = ROOT / "cram_assets"
ENGINE = ASSETS / "bin" / ("samtools.exe" if sys.platform == "win32" else "samtools")


def samtools(*args):
    return subprocess.check_output([str(ENGINE), *map(str, args)], text=True)


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    fasta = root / "source.fa"
    seqs = {k: gzip.decompress((ASSETS / "ref" / (v[2] + ".gz")).read_bytes())
            for k, v in REFERENCES.items()}
    with fasta.open("wb") as stream:
        for name, sequence in seqs.items():
            stream.write(b">" + name.encode() + b"\n")
            for i in range(0, len(sequence), 80):
                stream.write(sequence[i:i + 80] + b"\n")
    samtools("faidx", fasta)
    for label, expected in (("paired", (1, 1)), ("mt-only", (0, 1)), ("empty", (0, 0)), ("missing-y", (0, 1))):
        sam = root / f"{label}.sam"
        with sam.open("w", encoding="ascii") as stream:
            stream.write("@HD\tVN:1.6\tSO:coordinate\n")
            for key, (_, length, md5) in REFERENCES.items():
                if label != "missing-y" or key != "Y":
                    stream.write(f"@SQ\tSN:{key}\tLN:{length}\tM5:{md5}\n")
            for key, n in zip(REFERENCES, expected):
                if n:
                    start = 3000000 if key == "Y" else 100
                    seq = seqs[key][start:start + 30].decode()
                    stream.write(f"{key}read\t0\t{key}\t{start + 1}\t60\t30M\t*\t0\t0\t{seq}\t" + "I"*30 + "\n")
        cram = root / f"{label}.cram"
        samtools("view", "-C", "-T", fasta, "-o", cram, sam)
        if label == "paired":
            samtools("index", cram)
        work = root / label
        work.mkdir()
        # Hide the complete fixture reference while decoding.
        hidden = fasta.with_suffix(".hidden")
        fasta.rename(hidden)
        try:
            result = extract(cram, work, ASSETS / "ref", ENGINE)
        finally:
            hidden.rename(fasta)
        assert tuple(result["status"][k].get("count", 0) for k in REFERENCES) == expected, result
        assert (result["status"]["Y"]["state"] == "missing") == (label == "missing-y"), result
        assert bool(result["bam"]) == bool(sum(expected)), result
        if result["bam"]:
            output = root / f"{label}.bam"
            save_bam(result["bam"], output)
            assert samtools("view", "-c", output).strip() == str(sum(expected))
            assert output.with_suffix(".bam.bai").is_file()
            try:
                save_bam(result["bam"], output)
            except FileExistsError:
                pass
            else:
                raise AssertionError("Existing BAM was overwritten")
        print(label, "passed", flush=True)
