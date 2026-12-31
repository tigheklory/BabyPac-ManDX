#!/usr/bin/env python3
"""Seeds for the Ghidra analysis of a TI-99/4A cartridge (research; TI99_PACMAN_GHOST_EYES.md).

Reads the two 8 KB banks of a paged .rpk (both mapped at >6000), disassembles them with MAME's
unidasm (-arch tms9900) and writes, per bank, a TSV of:

  entry    <addr>  <name>            function starts (the cartridge entry, the jump tables)
  inline   <addr>  <bytes>           a BL whose routine reads <bytes> of data placed after it
                                     (its *R11+ operands before the routine's first branch);
                                     the BL falls through to addr + 4 + bytes
  farcall  <addr>  <target>          BL @>6020 with its data word: a call to <target> in the
                                     other bank (the stub at >6020 swaps banks, then B *R12)
  return   <addr>  -                 B @>6036: the stub that pops R11 from the R14 stack and
                                     returns (to the other bank if R11 was negated)

Disassembly conclusion for this cartridge, from both banks' identical stubs at >6020-->6044.
Deterministic: no AI or heuristics beyond the stated *R11+ count.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import zipfile
from pathlib import Path

BASE = 0x6000
LINE = re.compile(r"^([0-9a-f]{4}): ((?:[0-9a-f]{4} ?)+)\s+(\S+)\s*(.*)$")


def disassemble(data: bytes, work: Path, name: str) -> dict[int, tuple[int, str, str]]:
    path = work / f"{name}.bin"
    path.write_bytes(data)
    text = subprocess.run(["unidasm", str(path), "-arch", "tms9900", "-basepc", f"{BASE:x}"],
                          capture_output=True, text=True, check=True).stdout
    out = {}
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if m:
            words = m.group(2).split()
            out[int(m.group(1), 16)] = (2 * len(words), m.group(3).lower(), m.group(4).lower())
    return out


def word(data: bytes, address: int) -> int:
    i = address - BASE
    return data[i] << 8 | data[i + 1] if 0 <= i < len(data) - 1 else -1


def inline_bytes(listing: dict, target: int) -> int:
    """Bytes of inline data a routine at target reads through *R11+ before its first branch."""
    used, at = 0, target
    for _ in range(64):
        if at not in listing:
            return used
        size, mnem, ops = listing[at]
        if "*r11+" in ops:
            used += 1 if mnem.endswith("b") else 2
        if mnem in ("b", "bl", "blwp", "rtwp", "jmp") or (mnem.startswith("j") and mnem != "jmp"):
            break
        at += size
    return used + (used & 1)


def seeds(data: bytes, listing: dict) -> list[tuple[str, int, str]]:
    out = [("entry", 0x6020, "far_call_stub"), ("entry", 0x6036, "far_return_stub")]
    header = word(data, 0x6006)
    while 0x6000 <= header < 0x8000:  # program list: next, entry, name
        entry = word(data, header + 2)
        if 0x6000 <= entry < 0x8000:
            out.append(("entry", entry, f"program_{entry:04x}"))
        header = word(data, header)
    for at in range(0x6046, 0x6080, 4):  # the jump table after the stubs
        if word(data, at) == 0x0460:
            out.append(("entry", word(data, at + 2), f"jt_{at:04x}"))
    for at, (size, mnem, ops) in sorted(listing.items()):
        if mnem == "bl" and ops.startswith("@>") and size == 4:
            target = int(ops[2:6], 16)
            if target == 0x6020:
                out.append(("farcall", at, f"{word(data, at + 4):04x}"))
            else:
                n = inline_bytes(listing, target)
                if n:
                    out.append(("inline", at, str(n)))
        if mnem == "b" and ops == "@>6036":
            out.append(("return", at, "-"))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rpk", type=Path)
    parser.add_argument("out", type=Path, help="folder for bank0.bin, bank1.bin and the seed TSVs")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.rpk) as z:
        layout = z.read("layout.xml").decode()
        files = re.findall(r'<rom id="(\w+)" file="([^"]+)"', layout)
        banks = [z.read(name) for _, name in files]
    if len(banks) != 2 or 'pcb type="paged"' not in layout:
        raise SystemExit("expected a paged cartridge with two ROM images")
    listings = []
    for n, data in enumerate(banks):
        (args.out / f"bank{n}.bin").write_bytes(data)
        listings.append(disassemble(data, args.out, f"bank{n}"))
    far = {0: set(), 1: set()}
    rows = {0: [], 1: []}
    for n in (0, 1):
        for kind, at, value in seeds(banks[n], listings[n]):
            rows[n].append((kind, at, value))
            if kind == "farcall":
                far[1 - n].add(int(value, 16))
    for n in (0, 1):
        for target in sorted(far[n]):
            rows[n].append(("entry", target, f"far_{target:04x}"))
        with open(args.out / f"bank{n}_seeds.tsv", "w") as f:
            f.write(f"# bank {n} sha256 {hashlib.sha256(banks[n]).hexdigest()}\n")
            for kind, at, value in rows[n]:
                f.write(f"{kind}\t{at:04X}\t{value}\n")
        counts = {k: sum(1 for r in rows[n] if r[0] == k) for k in ("entry", "inline", "farcall", "return")}
        print(f"bank {n}: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
