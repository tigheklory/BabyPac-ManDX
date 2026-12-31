#!/usr/bin/env python3
"""Compare Ghidra's TMS9900 listing (ExportTI99.java) with MAME's unidasm, address by address.

Both disassemble the same bytes; after normalizing notation (case, >hex vs 0x, the generated
description's byte-register names R4h) every instruction Ghidra decoded must have the same
length and text as unidasm's at that address. Reports agreements, disagreements and examples.
"""
import re
import subprocess
import sys
from pathlib import Path

def norm(text: str) -> str:
    t = text.lower().replace("0x", ">")
    t = re.sub(r"^(sra|srl|sla|src) (r\d+),r0$", r"\1 \2,0", t)      # count 0: from R0
    t = re.sub(r"^xop (.*),r(\d+)$", r"xop \1,\2", t)                # XOP's second field is a number
    t = re.sub(r"\br(\d+)h\b", r"r\1", t)
    t = re.sub(r">0*([0-9a-f]+)", lambda m: ">" + m.group(1), t)
    t = re.sub(r"\s+", " ", t).strip()
    # shift and CRU counts: unidasm prints decimal, the generated description hex
    t = re.sub(r"^(sra|srl|sla|src|ldcr|stcr|sbo|sbz|tb|xop)( .*?)?,?>?([0-9a-f]+)$",
               lambda m: f"{m.group(1)}{m.group(2) or ' '}{',' if m.group(2) else ''}{int(m.group(3), 16 if '>' in m.group(0)[len(m.group(1)):] else 10)}", t)
    t = t.replace(" ,", ",").replace(", ", ",")
    return re.sub(r"^(sra|srl|sla|src) (r\d+),r,?0$", r"\1 \2,0", t)

def main() -> int:
    out = Path(sys.argv[1])
    total = bad = unaligned = 0
    for n in (0, 1):
        ref = {}
        text = subprocess.run(["unidasm", str(out / "input" / f"bank{n}.bin"), "-arch", "tms9900", "-basepc", "6000"],
                              capture_output=True, text=True, check=True).stdout
        for line in text.splitlines():
            m = re.match(r"^([0-9a-f]{4}): ((?:[0-9a-f]{4} ?)+)\s+(.*)$", line.strip())
            if m:
                ref[int(m.group(1), 16)] = (m.group(2).replace(" ", ""), norm(m.group(3)))
        examples = []
        for line in (out / f"bank{n}" / "listing.tsv").read_text().splitlines():
            a, b, t = line.split("\t")
            a = int(a, 16)
            total += 1
            if a not in ref:
                unaligned += 1  # unidasm's linear sweep has no instruction here (it decoded inline data)
                continue
            if ref[a][0] != b or ref[a][1] != norm(t):
                bad += 1
                if len(examples) < 8:
                    examples.append(f"  {a:04x} ghidra {b} {norm(t)!r} unidasm {ref.get(a)}")
        print(f"bank {n}: checked so far {total}, disagreements so far {bad}")
        print("\n".join(examples))
    print(f"total {total} instructions; {total - unaligned} compared, {bad} disagree; "
          f"{unaligned} not comparable (no unidasm instruction at that address)")
    return 1 if bad else 0

if __name__ == "__main__":
    raise SystemExit(main())
