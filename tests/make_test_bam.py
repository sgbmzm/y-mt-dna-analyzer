# יוצר קבצי BAM סינתטיים לבדיקת התוכנה (בלי samtools / pysam)
# python tests/make_test_bam.py HAPLOGROUP OUT_DIR
# נוצרים שני קבצים: מיושר ל rCRS (16569) ומיושר לרפרנס דמוי hg19 Yoruba (16571)
import importlib.util
import os
import random
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mtda_core", os.path.join(HERE, "..", "mtda_core.py"))
mtda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mtda)


def bgzf_compress(data):
    out = bytearray()
    for i in range(0, len(data), 60000):
        chunk = data[i:i + 60000]
        c = zlib.compressobj(6, zlib.DEFLATED, -15)
        comp = c.compress(chunk) + c.flush()
        bsize = len(comp) + 25
        out += b"\x1f\x8b\x08\x04" + b"\x00" * 4 + b"\x00\xff" + struct.pack("<H", 6)
        out += b"BC" + struct.pack("<HH", 2, bsize)
        out += comp + struct.pack("<II", zlib.crc32(chunk) & 0xFFFFFFFF, len(chunk))
    out += bytes.fromhex("1f8b08040000000000ff0600424302001b0003000000000000000000")
    return bytes(out)


def encode_read(ref_id, pos, name, cigar, seq, mapq=60, flag=0):
    codes = {"=": 0, "A": 1, "C": 2, "G": 4, "T": 8, "N": 15}
    name_b = name.encode() + b"\x00"
    packed = bytearray()
    for i in range(0, len(seq), 2):
        a = codes[seq[i]] << 4
        b = codes[seq[i + 1]] if i + 1 < len(seq) else 0
        packed.append(a | b)
    ops = {"M": 0, "I": 1, "D": 2, "S": 4}
    cig = b"".join(struct.pack("<I", n << 4 | ops[o]) for n, o in cigar)
    qual = bytes([35] * len(seq))
    body = struct.pack("<iiBBHHHiiii", ref_id, pos, len(name_b), mapq, 4680, len(cigar), flag, len(seq), -1, -1, 0)
    body += name_b + cig + bytes(packed) + qual
    return struct.pack("<i", len(body)) + body


def build_bam(path, refs, mt_index, ref_seq, sample_bases, depth=60, read_len=100, seed=1):
    """sample_bases: רשימה של (בסיס, מיקום ברפרנס או None להוספה)"""
    rnd = random.Random(seed)
    text = "@HD\tVN:1.6\tSO:coordinate\n" + "".join(f"@SQ\tSN:{n}\tLN:{l}\n" for n, l in refs) + "@RG\tID:1\tSM:TEST_SAMPLE\n"
    header = b"BAM\x01" + struct.pack("<i", len(text)) + text.encode() + struct.pack("<i", len(refs))
    for n, l in refs:
        header += struct.pack("<i", len(n) + 1) + n.encode() + b"\x00" + struct.pack("<i", l)
    reads = []
    n_reads = len(sample_bases) * depth // read_len
    for k in range(n_reads):
        a = rnd.randrange(0, len(sample_bases) - read_len)
        window = sample_bases[a:a + read_len]
        while window and window[0][1] is None:
            window = window[1:]
        seq, cigar, prev = [], [], None
        for b, rp in window:
            if rp is None:
                op = "I"
            else:
                if prev is not None and rp > prev + 1:
                    cigar.append([rp - prev - 1, "D"])
                op = "M"
                prev = rp
            if rnd.random() < 0.003 and b != "N":  # טעויות ריצוף
                b = rnd.choice("ACGT")
            seq.append(b)
            if cigar and cigar[-1][1] == op:
                cigar[-1][0] += 1
            else:
                cigar.append([1, op])
        reads.append((window[0][1], f"r{k}", cigar, "".join(seq)))
    reads.sort()
    data = bytearray(header)
    # קריאה אחת על כרומוזום אחר (לפני או אחרי chrM) כדי לבדוק דילוג
    other = encode_read(0 if mt_index else 1, 100, "other", [(10, "M")], "ACGTACGTAC")
    if mt_index:
        data += other
    for pos, name, cigar, seq in reads:
        data += encode_read(mt_index, pos, name, [tuple(c) for c in cigar], seq)
    if not mt_index:
        data += other
    with open(path, "wb") as f:
        f.write(bgzf_compress(bytes(data)))


def main():
    hg = sys.argv[1] if len(sys.argv) > 1 else "K1a1b1a"
    out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/mtda_test"
    os.makedirs(out, exist_ok=True)
    files = os.path.join(HERE, "..", "required_files")
    rcrs, tree = mtda.load_base_data(files)
    idx = tree.find(hg)
    exp = tree.expected_state(idx, rcrs)
    exp[16519] = "C" if rcrs[16518] == "T" else "T"  # מוטציה פרטית נוספת
    print(hg, "expected mutations:", " ".join(f"{p}{b}" for p, b in sorted(exp.items())))

    # 1) רפרנס rCRS: הדגימה = rCRS + מוטציות + הוספה 315.1C + מחיקה 523-524
    sample = []
    for i, base in enumerate(rcrs):
        p = i + 1
        if p in (523, 524):
            continue
        b = exp.get(p, base)
        sample.append(("N" if b == "N" else b, i))
        if p == 315:
            sample.append(("C", None))
    refs = [("chr1", 248956422), ("chrM", 16569), ("chrY", 57227415)]
    build_bam(os.path.join(out, "test_rcrs.bam"), refs, 1, rcrs, sample)

    # 2) רפרנס דמוי Yoruba: rCRS עם C נוסף אחרי 310 ואחרי 16192 (אורך 16571). הדגימה לא כוללת אותם (מחיקה ביחס לרפרנס)
    yor, ymap = [], []
    for i, base in enumerate(rcrs):
        yor.append(base); ymap.append(i)
        if i + 1 in (310, 16192):
            yor.append("C"); ymap.append(None)
    yor = "".join(yor)
    assert len(yor) == 16571
    rc_to_y = {r: y for y, r in enumerate(ymap) if r is not None}
    sample_y = [(b, rc_to_y[ri] if ri is not None else None) for b, ri in sample]
    refs = [("chrM", 16571), ("chr1", 249250621), ("chrY", 59373566)]
    build_bam(os.path.join(out, "test_hg19.bam"), refs, 0, yor, sample_y, seed=2)
    print("written to", out)


if __name__ == "__main__":
    main()
