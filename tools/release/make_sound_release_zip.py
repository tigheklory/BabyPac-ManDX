#!/usr/bin/env python3
"""Make the downloadable sound release zip in Releases/.

    python3 tools/release/make_sound_release_zip.py BABYPAC_ZIP PUCKMAN_ZIP MSPACMAN_ZIP

The zip holds make_sound_rom.py, README.txt (Releases/SOUND_README.md without its download
section) and CHECKSUMS.txt. No ROM data goes into it. The owner's ROMs are read only to build
both versions with the script, check them against the accepted builds, and compute checksums.
The zip is written reproducibly: fixed dates and file order.

Sound 1.0 was made at tag sound-v1.0, Sound 1.1 at sound-v1.1. Later scripts make later builds, so ACCEPTED must be
updated (and VERSION raised) before it is run for a new release.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import re
import sys
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/sound"))
import make_sound_rom as sound  # noqa: E402

VERSION = "1.1"
NAME = f"BabyPacManDX-Sound-v{VERSION}"
DATE = (2026, 12, 22, 0, 0, 0)
RELEASES = ROOT / "Releases"
ACCEPTED = {  # accepted by Tighe on 2026-12-22
    "Pac-Man": ("sound-build-27_2026-12-22_2057", "025ab2ad2e6178806611969e5162c73737dd76eba40b69ad3d9687d40f85dda5"),
    "Hybrid": ("sound-build-26_2026-12-22_2047", "5568481bb5b3d9f1fd2f8c99c1a49d1693c64875cbbb2d6e04945d1e74f6c6a5"),
}


def sums(data: bytes) -> list[str]:
    return [f"  CRC32   {zlib.crc32(data):08x}", f"  MD5     {hashlib.md5(data).hexdigest()}",
            f"  SHA-1   {hashlib.sha1(data).hexdigest()}", f"  SHA-256 {hashlib.sha256(data).hexdigest()}"]


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__)
        return 1
    baby, pac, ms = (sound.read_files(Path(p)) for p in sys.argv[1:])
    u29 = sound.find(baby, sound.U29_SHA256, (sound.U29,))
    prom = sound.find(pac, sound.PROM_SHA256, sound.PROM_NAMES)
    fx, ms_fx = sound.find_fx(pac), sound.find_ms_fx(ms)
    if None in (u29, prom, fx, ms_fx):
        raise SystemExit("an input ROM was not found")
    built = {"Pac-Man": sound.build(u29, prom, fx), "Hybrid": sound.build(u29, prom, fx, ms_fx)}
    for version, data in built.items():
        if sound.sha(data) != ACCEPTED[version][1]:
            raise SystemExit(f"{version}: the script no longer makes {ACCEPTED[version][0]}")

    out = [f"Baby Pac-Man DX Sound {VERSION} checksums", "",
           "1. FILES THE PROGRAM READS. It checks them itself, by SHA-256.", "",
           f"{sound.U29}  (Baby Pac-Man set 1, sound ROM U29, 8192 bytes)"] + sums(u29) + [""]
    out += ["Pac-Man sound PROM: pm1-3.1m (puckman) or 82s126.1m (pacman, mspacman), 256 bytes"]
    out += sums(prom) + [""]
    out += ["Pac-Man effect table: 144 bytes at $3B30, inside pm1_prg8.6p (puckman, offset $330)",
            "or pacman.6j (pacman, mspacman, offset $B30)", f"  SHA-256 {sound.FX_SHA256}", ""]
    for name, offset in sound.FX_NAMES:
        for source in (pac, ms):
            if name in source and sound.sha(source[name][offset:offset + 0x90]) == sound.FX_SHA256:
                out += [f"{name}  (4096 bytes)"] + sums(source[name]) + [""]
                break
    u7 = ms.get("u7")
    if u7 is not None:
        out += ["u7  (Ms. Pac-Man, 4096 bytes; hybrid only)"] + sums(u7) + [""]
    out += ["Ms. Pac-Man effect table (u7, decrypted, 144 bytes at $3B30)",
            f"  SHA-256 {sound.MS_FX_SHA256}", "",
            "2. THE NEW U29 (891-12-u29.764, 8192 bytes). Yours must match.", ""]
    for version, data in built.items():
        out += [f"{version}  ({ACCEPTED[version][0]})"] + sums(data)
        out += [f"  GQ-4x4 buffer checksum {sum(data) & 0xFFFF:04X}", ""]
    checksums = "\n".join(out).rstrip() + "\n"

    readme_md = (RELEASES / "SOUND_README.md").read_text()
    for version, data in built.items():
        if f"| {version} | `{zlib.crc32(data):08x}` | `{sum(data) & 0xFFFF:04X}` |" not in readme_md:
            raise SystemExit(f"SOUND_README.md does not show the checksums of the {version} version")
    readme = re.sub(r"\n## Download\n.*?(?=\n## )", "\n", readme_md, flags=re.S)
    readme = readme.replace(f"Unzip `{NAME}.zip`, and put", "Put")

    entries = [("README.txt", readme.replace("\n", "\r\n").encode()),
               ("CHECKSUMS.txt", checksums.replace("\n", "\r\n").encode()),
               ("make_sound_rom.py", (ROOT / "tools/sound/make_sound_rom.py").read_bytes())]
    target = RELEASES / f"{NAME}.zip"
    with zipfile.ZipFile(target, "w") as package:
        for name, data in entries:
            info = zipfile.ZipInfo(f"{NAME}/{name}", DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            package.writestr(info, data)
    (RELEASES / "SOUND_CHECKSUMS.txt").write_text(checksums)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (RELEASES / f"{NAME}.zip.sha256").write_text(f"{digest}  {NAME}.zip\n")
    print(f"Wrote {target.relative_to(ROOT)} ({target.stat().st_size} bytes), SHA-256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
