# Speed mode research: the Pac-Man and Ms. Pac-Man speed-up (2026-12-30)

**Request (Tighe, 2026-12-30):** a SPEED setting (NORMAL / FAST) in the DX 1.2 stealth settings
menu. "The Speed should match the speed mod that pac-man and ms pac-man have. I think that
pac-man gets more of a boost than the ghosts get." Tighe added `pacmanf.zip` and `mspacmnf.zip`
to `roms/`.

**Verified fact (ROM comparison):** both speed-up sets replace only chip 6f with the same
`pacfast.6f` (SHA-256 `33384e639533…`). It differs from `pacman.6f` in 2 bytes:
- `$180B`: `$BE` → `$01`;
- `$1FFD`: `$00` → `$BD` (presumably the chip's checksum byte; not disassembled).

**Disassembly conclusion (Z80, decoded by hand):**

```
1806 21 9D 4D   LD HL,$4D9D     ; Pac-Man's delay counter (the pause after eating a dot)
1809 3E FF      LD A,$FF
180B BE         CP (HL)          ; speed-up: 01 = LD BC,$11CA, which swallows CA 11
180C CA 11 18   JP Z,$1811       ; -> $1811: the speed-pattern check ($4DA6, $4D4C/$4D4A)
```

With `$01`, the bytes after it, `18 35`, become `JR $1845`. The code skips the dot-eating
delay and the level's speed pattern for Pac-Man. Nothing in the ghosts' code changes.

**Runtime observation (MAME 0.276, level 1, no input, from the first frame Pac-Man moves until
he stops; 7 dots eaten in Pac-Man, 12 in Ms. Pac-Man):**

| Set | Pac-Man | Red ghost |
|---|---|---|
| `pacman` | 0.896 px/frame | 0.940 px/frame |
| `pacmanf` | **2.000 px/frame** (every frame) | 0.933 px/frame |
| `mspacman` | 0.893 px/frame | 0.938 px/frame |
| `mspacmnf` | **2.000 px/frame** (every frame) | 0.920 px/frame |

Pac-Man's positions are `$4D08`/`$4D09` and the red ghost's are `$4D00`/`$4D01`. The `pacman`
and `pacmanf` sets were assembled in the scratchpad from `pacman.zip`/`pacmanf.zip` plus the
puckman graphics and mspacman PROMs, because `pacman.zip` has no graphics ROMs.

**Conclusion:** the speed-up gives the ghosts no boost. Pac-Man moves at a fixed 2 pixels every
frame at every level, with no slowdown while eating dots. That is about 2.2 times his level-1
speed when he's eating dots.

**Open:** how Baby Pac-Man's own movement timing works (its speed pattern and dot delay), so
that FAST can do the same for Baby: fixed 2 px per frame, ghosts unchanged.
