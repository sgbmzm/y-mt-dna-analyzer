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
    from mtda_core import load_rcrs

    def fasta(build, chromosome):
        path = temp / f"{build}-{chromosome}.gz"
        if not path.exists():
            download(f"https://hgdownload.soe.ucsc.edu/goldenPath/{build}/chromosomes/{chromosome}.fa.gz", path)
        with gzip.open(path, "rb") as stream:
            next(stream)
            return bytearray(b"".join(stream.read().split()).upper())

    masks = {
        "1fa3474750af0948bdf97d5a0ee52e51": ((10000, 2649520), (59034049, 59363566)),
        "ce3e31103314a704255f3cd90369ecce": ((10000, 2781479), (56887902, 57217415)),
    }
    for name, (_, variants) in REFERENCES.items():
        for build, length, md5 in variants:
            out = ref / (md5 + ".gz")
            if out.exists():
                seq = gzip.decompress(out.read_bytes())
            elif name == "Y":
                seq = fasta("hg19" if build == "GRCh37" else "hg38", "chrY")
                for start, end in masks.get(md5, ()):
                    seq[start:end] = b"N" * (end - start)
            elif build == "rCRS":
                seq = load_rcrs().upper().encode("ascii")
            elif name == "MT":
                seq = fasta("hg19", "chrM")
            else:
                seq = fasta("hg38", "chrY_KI270740v1_random")
            if len(seq) != length or hashlib.md5(seq).hexdigest() != md5:
                raise ValueError(f"Reference checksum mismatch: {name} ({build}, {md5})")
            if not out.exists():
                out.write_bytes(gzip.compress(seq, mtime=0))
            print(f"{name} {build}: {length} {md5}", flush=True)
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
