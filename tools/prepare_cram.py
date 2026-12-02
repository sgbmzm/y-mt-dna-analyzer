"""Prepare checked public references and the Windows samtools distribution."""
import gzip
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlretrieve
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cram_import import REFERENCES


def download(url, destination):
    for attempt in range(4):
        try:
            urlretrieve(url, destination)
            return
        except URLError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)

root = Path(__file__).resolve().parents[1] / "cram_assets"
ref = root / "ref"
ref.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as directory:
    temp = Path(directory)
    for name, (_, length, md5) in REFERENCES.items():
        out = ref / (md5 + ".gz")
        if out.exists():
            continue
        path = temp / name
        if name == "Y":
            download("https://hgdownload.soe.ucsc.edu/goldenPath/hg19/chromosomes/chrY.fa.gz", path)
            with gzip.open(path, "rb") as fasta:
                next(fasta)
                seq = bytearray(b"".join(fasta.read().split()).upper())
            for start, end in ((10000, 2649520), (59034049, 59363566)):
                seq[start:end] = b"N" * (end - start)
        else:
            download(f"https://www.ebi.ac.uk/ena/cram/md5/{md5}", path)
            seq = b"".join(path.read_bytes().split()).upper()
        if len(seq) != length or hashlib.md5(seq).hexdigest() != md5:
            raise ValueError(f"Reference checksum mismatch: {name}")
        out.write_bytes(gzip.compress(seq, mtime=0))
    if sys.platform == "win32":
        version = "1.23.1"
        name = f"samtools-{version}-windows-ucrt64"
        path = temp / "vendor.zip"
        download(f"https://github.com/win-ngs/samtools-windows-bundle/releases/download/v{version}-windows-ucrt64/{name}.zip", path)
        checksum = "b2ce7e17843f2d610b41c093e9322011180fc787e0ca83e3e0b427257fc728df"
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError("samtools archive checksum mismatch")
        with ZipFile(path) as archive:
            archive.extractall(temp)
        shutil.copytree(temp / name, root / "bin", dirs_exist_ok=True)
