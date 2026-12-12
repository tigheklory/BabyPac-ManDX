# Original ROM manifest notes

The machine-readable manifest is [manifest.json](manifest.json). It records both MAME
sets, filenames, sockets, sizes, CRC32, SHA-1, region offsets, and modeled CPU ranges.

## Revision difference established from MAME metadata

`babypac` and `babypac2` differ only in Vidiot socket U9:

| Set | U9 file | CRC32 | SHA-1 |
|---|---|---|---|
| `babypac` | `891-16-u09.764` | `781e90e9` | `940047cc875ae531a825af069bb650d59c9495a6` |
| `babypac2` | `891-13-u09.764` | `7fa570f3` | `423ad9266b1ded00fa52ce4180d518874142a203` |

The MPU U2/U6, Vidiot U10/U11/U12, and sound U29 entries are identical in MAME's
manifests. The functional code differences inside U9 cannot be described until both
owner-authorized files are available and disassembled.

SHA-256 values for the set-1 archive members were measured from the owner-supplied,
MAME-verified `roms/babypac.zip`. The set-2-only U9 SHA-256 remains unknown.
