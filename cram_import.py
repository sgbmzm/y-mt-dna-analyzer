"""Extract mapped Y/MT records using the bundled native samtools."""
import gzip
import hashlib
import json
import threading
import os
from pathlib import Path
import re
import shutil
import subprocess
from concurrent.futures import CancelledError
import sys
import tempfile

# Per target: recognized header names, then named builds and exact sequence digests.
REFERENCES = {
    "Y": (("Y", "chrY", "24", "chr24", "NC_000024.9", "NC_000024.10"),
          (("GRCh37", 59373566, "1fa3474750af0948bdf97d5a0ee52e51"),
           ("GRCh37", 59373566, "1e86411d73e6f00a10590f976be01623"),
           ("GRCh38", 57227415, "ce3e31103314a704255f3cd90369ecce"),
           ("GRCh38", 57227415, "b2b7e6369564d89059e763cd6e736837"))),
    "MT": (("MT", "chrM", "M", "chrMT", "NC_012920.1", "NC_012920", "chrM_rCRS"),
           (("rCRS", 16569, "c68f52674c9fb33aef52dcf399755519"),
            ("UCSC hg19 Yoruba", 16571, "d2ed829b8a1628d16cbeee88e88e39eb"))),
    "Y-alt": (("chrY_KI270740v1_random", "KI270740.1", "KI270740", "HSCHRYPAR_Y_1"),
              (("GRCh38", 37240, "69e42252aead509bf56f1ea6fda91405"),)),
}


def sequence_dictionary(header):
    return [dict(field.split(":", 1) for field in line.split("\t")[1:] if ":" in field)
            for line in header.splitlines() if line.startswith("@SQ\t")]


def genome_build(sequences):
    signatures = {
        "1": {"249250621": "GRCh37", "248956422": "GRCh38"},
        "2": {"243199373": "GRCh37", "242193529": "GRCh38"},
        "Y": {"59373566": "GRCh37", "57227415": "GRCh38"},
    }
    builds = {build for tags in sequences
              if (build := signatures.get(tags.get("SN", "").removeprefix("chr"), {}).get(tags.get("LN")))}
    return next(iter(builds)) if len(builds) == 1 else None


EBI_URL = "https://www.ebi.ac.uk/ena/cram/md5/"


class MissingReference(RuntimeError):
    """The CRAM needs reference sequences that are not here. missing: [{"SN", "LN", "M5"}]"""
    def __init__(self, message, missing):
        super().__init__(message)
        self.missing = missing


def is_fd_path(path):
    """/proc/self/fd/N (Android: a file opened by the system picker, read without copying)"""
    return str(path).startswith("/proc/self/fd/")


def absolute(path):
    path = Path(path)
    return path if is_fd_path(path) else path.resolve()


def store_reference(stream, md5, cache, cancelled=None):
    """Store one reference sequence (from EBI or another stream) only if its MD5 matches. Returns the file."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / md5
    if target.is_file():
        return target
    partial = cache / (md5 + ".part")
    digest = hashlib.md5()
    try:
        with partial.open("wb") as out:
            while chunk := stream.read(1 << 20):
                if cancelled is not None and cancelled.is_set():
                    raise CancelledError()
                chunk = chunk.translate(None, b" \t\r\n").upper()
                digest.update(chunk)
                out.write(chunk)
        if digest.hexdigest() != md5:
            raise ValueError("The downloaded reference does not match its MD5: " + md5)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def store_reference_file(path, md5, cache):
    with open(path, "rb") as stream:
        return str(store_reference(stream, md5, cache))


def fetch_reference(md5, cache, cancelled=None):
    """Download one sequence from the public EBI reference server. Only the MD5 of the reference is sent."""
    import ssl
    from urllib.request import urlopen
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        context = ssl.create_default_context()
    last = None
    for attempt in range(3):
        try:
            with urlopen(EBI_URL + md5, timeout=60, context=context) as response:
                return store_reference(response, md5, cache, cancelled)
        except (OSError, ValueError) as error:  # URLError is an OSError
            last = error
    raise last


def run_samtools(executable, *args, cwd=None, env=None, cancelled=None, pass_fds=()):
    env = dict(os.environ if env is None else env)
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    command = [str(executable), *map(str, args)]
    with subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding="utf-8",
                          errors="replace", pass_fds=tuple(pass_fds),
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
        while True:
            if cancelled is not None and cancelled.is_set():
                process.kill()
                process.communicate()
                raise CancelledError()
            try:
                stdout, stderr = process.communicate(timeout=0.2 if cancelled is not None else None)
                break
            except subprocess.TimeoutExpired:
                continue
    if process.returncode:
        raise RuntimeError(f"samtools {args[0]}: {stderr.strip()}")
    return stdout


def idxstats(text):
    return {row[0]: int(row[2]) for line in text.splitlines()
            if len(row := line.split("\t")) == 4}


def link_or_copy(source, destination):
    try:
        os.link(source, destination)
    except OSError:
        shutil.copyfile(source, destination)


class WindowsInputPathError(OSError):
    """A native decoder path cannot be staged without copying the input."""


def import_workspace(source, prefix):
    """Keep Windows hard links on the input volume."""
    source = Path(source).absolute()
    if sys.platform == "win32" and not str(source).isascii():
        system_temp = Path(tempfile.gettempdir()).absolute()
        if source.drive.casefold() != system_temp.drive.casefold():
            try:
                return tempfile.TemporaryDirectory(prefix=prefix, dir=source.parent)
            except OSError:
                # Short paths may still let the native decoder read the original.
                pass
    return tempfile.TemporaryDirectory(prefix=prefix)


def windows_short_path(source):
    import ctypes
    from ctypes import wintypes

    short_path = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
    short_path.argtypes = (wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD)
    short_path.restype = wintypes.DWORD
    length = short_path(str(source), None, 0)
    if length:
        buffer = ctypes.create_unicode_buffer(length)
        written = short_path(str(source), buffer, length)
        if 0 < written < length and buffer.value.isascii():
            return Path(buffer.value)
    return None


def stage_windows_input(source, work, suffix, index_extension):
    index = next((p for p in (Path(str(source) + index_extension), source.with_suffix(index_extension))
                  if p.is_file()), None)
    if sys.platform != "win32" or str(source).isascii():
        return source, index
    destination = work / ("input" + suffix)
    try:
        os.link(source, destination)
    except OSError as error:
        destination = windows_short_path(source)
        if destination is None:
            raise WindowsInputPathError(
                "Use a path with only English characters for the file and its parent folders. "
                "Windows could not create a hard link or supply an ASCII short path."
            ) from error
        if index:
            staged_index = work / ("input" + suffix + index_extension)
            link_or_copy(index, staged_index)
            index = staged_index
    else:
        if index:
            staged_index = Path(str(destination) + index_extension)
            link_or_copy(index, staged_index)
            index = staged_index
    return destination, index


def has_bam_index(path):
    path = Path(path)
    return any(candidate.is_file() for candidate in
               (Path(str(path) + ".bai"), path.with_suffix(".bai"),
                Path(str(path) + ".csi"), path.with_suffix(".csi")))


def inspect_bam(path, executable, progress=lambda message: None):
    path = Path(path).resolve()
    indexed = has_bam_index(path)
    progress("bam-index" if indexed else "bam-scan")
    if sys.platform == "win32" and not str(path).isascii():
        with import_workspace(path, prefix="ymt-bam-") as directory:
            work = Path(directory)
            staged, index = stage_windows_input(path, work, ".bam", ".bai")
            args = ["idxstats"]
            if staged.parent == work:
                args.append(staged.name)
            elif index:
                args.extend(("-X", staged, index.name))
            else:
                args.append(staged)
            counts = idxstats(run_samtools(executable, *args, cwd=work))
    else:
        counts = idxstats(run_samtools(executable, "idxstats", path))
    return {key: sum(counts.get(name, 0) for name in aliases)
            for key, (aliases, _) in REFERENCES.items()}


_android_stage = ""


def set_android_stage(stage):
    global _android_stage
    _android_stage = stage


def android_stage():
    return _android_stage


def inspect_bam_android(path, executable):
    return json.dumps(inspect_bam(path, executable, set_android_stage))

def samples_in(header):
    """{שם דגימה: [מזהי read group]} לפי שורות @RG בכותרת. יותר מדגימה אחת = כמה אנשים באותו קובץ"""
    samples = {}
    for line in header.splitlines():
        if line.startswith("@RG\t"):
            tags = dict(f.split(":", 1) for f in line.split("\t")[1:] if ":" in f)
            if "ID" in tags:
                samples.setdefault(tags.get("SM", tags["ID"]), []).append(tags["ID"])
    return samples


def bam_samples(path, executable):
    try:
        return samples_in(run_samtools(executable, "view", "-H", path))
    except Exception:
        return {}


def extract_bam_sample(source, work, executable, read_groups, progress=lambda message: None, cancelled=None):
    """רק הקריאות של דגימה אחת מתוך BAM של כמה דגימות (Y ו-MT בלבד כשיש אינדקס) -> BAM זמני עם אינדקס"""
    source, work = Path(source).resolve(), Path(work).resolve()
    groups = work / "read_groups.txt"
    groups.write_text("\n".join(read_groups) + "\n", encoding="utf-8")
    regions = []
    if has_bam_index(source):
        counts = idxstats(run_samtools(executable, "idxstats", source))
        regions = [name for key, (aliases, _) in REFERENCES.items() for name in aliases if counts.get(name)]
    progress("extract")
    bam = work / "Y_MT.bam"
    run_samtools(executable, "view", "-b", "-F", "4", "-R", groups, "-o", bam, source, *regions, cancelled=cancelled)
    progress("output-index")
    run_samtools(executable, "index", bam)
    return str(bam)


def extract(source, work, assets, executable, progress=lambda message: None, local_reference=None, cancelled=None,
            index=None, downloaded=None, pass_fds=(), read_groups=None):
    """index: the CRAI when it is not next to the CRAM (Android). downloaded: folder of references saved from EBI."""
    source = absolute(source)
    work, assets = map(lambda p: Path(p).resolve(), (work, assets))
    executable = Path(executable).resolve()
    with source.open("rb") as stream:
        if stream.read(4) != b"CRAM":
            raise ValueError("The selected file is not a CRAM file.")
    if is_fd_path(source):
        index = absolute(index) if index else None
    else:
        source, found = stage_windows_input(source, work, ".cram", ".crai")
        index = absolute(index) if index else found
    ref_dir = work / "ref"
    ref_dir.mkdir()
    env = dict(os.environ, REF_PATH=str(Path("ref") / "%s"),
               REF_CACHE=str(Path("ref-cache") / "%s"))
    def run(*args):
        relative = [arg.relative_to(work) if isinstance(arg, Path) and arg.is_relative_to(work) else arg
                    for arg in args]
        return run_samtools(executable, *relative, cwd=work, env=env, cancelled=cancelled, pass_fds=pass_fds)

    progress("header")
    header = run("view", "-H", source)
    sequences = sequence_dictionary(header)
    # references downloaded earlier (EBI): every sequence of the header that is in the folder, checked by its name = MD5
    available = set()
    if downloaded and Path(downloaded).is_dir():
        for tags in sequences:
            md5 = tags.get("M5", "").lower()
            if md5 and (Path(downloaded) / md5).is_file():
                link_or_copy(Path(downloaded) / md5, ref_dir / md5)
                available.add(md5)
    names, status = {}, {}
    build = genome_build(sequences)
    fallback = None
    if local_reference:
        original = Path(local_reference).resolve()
        fallback = work / "reference.fa"
        if original == fallback:
            fallback = work / "verified-reference.fa"
        with original.open("rb") as source_ref:
            compressed = source_ref.read(2) == b"\x1f\x8b"
        if compressed:
            with gzip.open(original, "rb") as inp, fallback.open("wb") as out:
                shutil.copyfileobj(inp, out)
        else:
            link_or_copy(original, fallback)
        reference_sequences = {tags["SN"]: tags for tags in sequence_dictionary(run("dict", fallback))}
        for tags in sequences:
            local = reference_sequences.get(tags["SN"])
            if local and (local["LN"] != tags["LN"] or
                          (tags.get("M5") and local["M5"].lower() != tags["M5"].lower())):
                raise ValueError(f"Local FASTA sequence does not match the CRAM header: {tags['SN']}")
        run("faidx", fallback)
    generated = work / "selected.fa"
    for label, (aliases, variants) in REFERENCES.items():
        known_digests = {variant[2] for variant in variants}
        matches = [tags for tags in sequences if tags.get("SN") in aliases
                   or tags.get("M5", "").lower() in known_digests]
        if not matches:
            status[label] = {"state": "missing"}
            continue
        if len(matches) != 1:
            status[label] = {"state": "ambiguous"}
            continue
        tags = matches[0]
        md5 = tags.get("M5", "").lower()
        if md5 in available:
            names[label] = tags["SN"]
            status[label] = {"verification": "EBI · MD5 " + md5}
            continue
        candidates = [variant for variant in variants if str(variant[1]) == tags.get("LN")
                      and (not md5 or variant[2] == md5)]
        if fallback and tags["SN"] not in reference_sequences and len(candidates) != 1:
            status[label] = {"state": "reference", "md5": md5 or "—"}
            continue
        if len(candidates) != 1 and fallback is None:
            status[label] = {"state": "reference", "md5": md5 or "—"}
            continue
        verification = "local reference (HTSlib)"
        if len(candidates) == 1 and (md5 or fallback is None):
            reference_build, length, expected = candidates[0]
            with gzip.open(assets / (expected + ".gz"), "rb") as compressed:
                reference = compressed.read(length + 1)
            if len(reference) != length or hashlib.md5(reference).hexdigest() != expected:
                raise ValueError("The bundled reference is damaged: " + label)
            if md5:
                (ref_dir / expected).write_bytes(reference)
                verification = reference_build + " · MD5 " + expected
            else:
                with generated.open("ab") as fasta:
                    fasta.write(b">" + tags["SN"].encode("utf-8") + b"\n" + reference + b"\n")
                verification = reference_build + " · HTSlib slice check"
        names[label] = tags["SN"]
        status[label] = {"verification": verification}

    def missing_entry(tags):
        return {"SN": tags["SN"], "LN": int(tags.get("LN", 0)), "M5": tags["M5"].lower()}

    missing = [missing_entry(tags) for label, tags in
               ((label, next((t for t in sequences if t.get("M5", "").lower() == item.get("md5")), None))
                for label, item in status.items() if item.get("state") == "reference" and item.get("md5", "—") != "—")
               if tags]
    if not names:
        return {"status": status, "bam": None, "build": build, "missing": missing}

    temporary_index = work / "source.crai"
    def make_index():
        progress("index")
        run("index", "-o", temporary_index, source)
        return temporary_index

    if index is None:
        index = make_index()
    reference_path = fallback or (generated if generated.exists() else None)
    if reference_path == generated:
        run("faidx", generated)
    reference_args = ("-T", reference_path) if reference_path else ()
    progress("extract")
    bam = work / "Y_MT.bam"

    def decode(cram_index):
        group_args = ()
        if read_groups:  # קובץ של כמה דגימות: רק הקריאות של הדגימה שנבחרה
            groups = work / "read_groups.txt"
            groups.write_text("\n".join(read_groups) + "\n", encoding="utf-8")
            group_args = ("-R", groups)
        run("view", "-M", "-b", "-F", "4", *reference_args, *group_args, "-o", bam, "-X",
            source, cram_index, *names.values())

    try:
        decode(index)
    except RuntimeError as error:
        if index != temporary_index and "index" in str(error).lower():
            decode(make_index())
        else:
            # which sequences the decoder could not find (CRAM slices with several chromosomes)
            ids = {int(i) for i in re.findall(r"reference (?:found )?for id (\d+)", str(error))}
            names_needed = set(re.findall(r'Unable to fetch reference (\S+?):\d+-\d+|populate reference "([^"]+)"', str(error)))
            names_needed = {name for pair in names_needed for name in pair if name}
            needed = [tags for i, tags in enumerate(sequences) if i in ids or tags.get("SN") in names_needed]
            needed = [missing_entry(tags) for tags in needed
                      if tags.get("M5") and tags["M5"].lower() not in available]
            if needed and fallback is None:
                raise MissingReference(str(error), needed) from error
            raise RuntimeError(f"{error}\nAn exact local reference FASTA may be required, "
                               "including for CRAM slices containing other chromosomes.") from error
    progress("output-index")
    run("index", bam)
    counts = idxstats(run("idxstats", bam))
    for label, name in names.items():
        status[label].update(state="count", count=counts[name])
    return {"status": status, "bam": str(bam) if any(counts[name] for name in names.values()) else None, "build": build,
            "missing": missing}


# ביטול באנדרואיד (הכפתור "ביטול" בזמן טעינת CRAM / הורדה מ-EBI): כמו cancelled של המחשב
_android_cancel = threading.Event()


def android_cancel():
    _android_cancel.set()
    return "ok"


def android_reset_cancel():
    _android_cancel.clear()
    return "ok"


def extract_android(source, work, assets, executable, local_reference=None, index=None, downloaded=None, fds=""):
    pass_fds = tuple(int(fd) for fd in fds.split(",") if fd)
    try:
        return json.dumps(extract(source, work, assets, executable, set_android_stage, local_reference,
                                  index=index, downloaded=downloaded, pass_fds=pass_fds, cancelled=_android_cancel))
    except MissingReference as error:
        return json.dumps({"status": {}, "bam": None, "build": None, "missing": error.missing, "error": str(error)})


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
