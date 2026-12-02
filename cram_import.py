"""Extract mapped Y/MT records using the bundled native samtools."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

REFERENCES = {
    "Y": (("Y", "chrY"), 59373566, "1fa3474750af0948bdf97d5a0ee52e51"),
    "MT": (("MT", "chrM", "M", "chrMT"), 16569, "c68f52674c9fb33aef52dcf399755519"),
}


def extract(source, work, assets, executable, progress=lambda message: None):
    source, work, assets = map(lambda p: Path(p).resolve(), (source, work, assets))
    executable = Path(executable).resolve()
    with source.open("rb") as stream:
        if stream.read(4) != b"CRAM":
            raise ValueError("The selected file is not a CRAM file.")
    ref_dir = work / "ref"
    ref_dir.mkdir()
    env = dict(os.environ, REF_PATH=str(ref_dir / "%s"),
               REF_CACHE=str(work / "ref-cache" / "%s"))
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)

    def run(*args):
        result = subprocess.run([str(executable), *map(str, args)], cwd=work, env=env,
                                capture_output=True, text=True, encoding="utf-8",
                                errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            raise RuntimeError(f"samtools {args[0]}: {result.stderr.strip()}")
        return result.stdout

    progress("header")
    header = run("view", "-H", source)
    sequences = []
    for line in header.splitlines():
        if line.startswith("@SQ\t"):
            sequences.append(dict(field.split(":", 1) for field in line.split("\t")[1:] if ":" in field))
    names, status = {}, {}
    for label, (aliases, length, md5) in REFERENCES.items():
        matches = [tags for tags in sequences if tags.get("SN") in aliases]
        if not matches:
            status[label] = {"state": "missing"}
            continue
        if len(matches) != 1:
            status[label] = {"state": "ambiguous"}
            continue
        tags = matches[0]
        if tags.get("LN") != str(length) or tags.get("M5", "").lower() != md5:
            status[label] = {"state": "reference", "md5": tags.get("M5", "—")}
            continue
        with gzip.open(assets / (md5 + ".gz"), "rb") as compressed:
            reference = compressed.read(length + 1)
        if len(reference) != length or hashlib.md5(reference).hexdigest() != md5:
            raise ValueError("The bundled reference is damaged: " + label)
        (ref_dir / md5).write_bytes(reference)
        names[label] = tags["SN"]

    if not names:
        return {"status": status, "bam": None}

    index = next((p for p in (Path(str(source) + ".crai"), source.with_suffix(".crai"))
                  if p.is_file()), None)
    if index is None:
        progress("index")
        index = work / "source.crai"
        run("index", "-o", index, source)
    progress("extract")
    bam = work / "Y_MT.bam"
    run("view", "-M", "-b", "-F", "4", "-o", bam, "-X", source, index, *names.values())
    run("index", bam)
    counts = {row[0]: int(row[2]) for line in run("idxstats", bam).splitlines()
              if len(row := line.split("\t")) == 4}
    for label, name in names.items():
        status[label] = {"state": "count", "count": counts[name]}
    return {"status": status, "bam": str(bam) if any(counts[name] for name in names.values()) else None}


def extract_android(source, work, assets, executable):
    return json.dumps(extract(source, work, assets, executable))


def save_bam(source, destination):
    """Copy the two files without replacing an existing file."""
    created = []
    try:
        for suffix in ("", ".bai"):
            target = str(destination) + suffix
            with open(str(source) + suffix, "rb") as inp, open(target, "xb") as out:
                created.append(target)
                shutil.copyfileobj(inp, out)
    except BaseException:
        for target in created:
            Path(target).unlink(missing_ok=True)
        raise
