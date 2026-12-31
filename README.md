# Baby Pac-Man DX

> **Want to play it?** Baby Pac-Man DX 1.3 is released, in a Menu version and a Stealth version
> (with a settings menu: FRUIT, VIDEO ONLY MODE, SPEED, FLICKER). Go to the [Releases](Releases/)
> folder and download `BabyPacManDX-v1.3.zip`. It has the patches, simple instructions and checksums.
> What changed in each release: [Releases/RELEASE_NOTES.md](Releases/RELEASE_NOTES.md).
>
> **New: Baby Pac-Man DX Sound 1.1**, a new sound ROM (U29) with Pac-Man's sounds, or a Pac-Man
> and Ms. Pac-Man hybrid, for DX or the original game. Download `BabyPacManDX-Sound-v1.1.zip`
> from [Releases](Releases/); see [Releases/SOUND_README.md](Releases/SOUND_README.md).

Baby Pac-Man DX is a native ROM enhancement project for Bally Midway's 1982
Baby Pac-Man video/pinball hybrid. The production target is the original Bally
MPU, Vidiot board, MC6809, TMS9928A, MC6803 sound system, CRT, controls, and
physical playfield. Replacement computers, emulation-based production hardware,
and speculative MPU modifications are out of scope.

The repository currently contains foundation research and reproducible tooling.
It does **not** contain original ROMs, modified ROM images, extracted proprietary
graphics, or an implemented gameplay enhancement.

Start with [CURRENT_STATE.md](CURRENT_STATE.md), then read
[BUILD_INSTRUCTIONS.md](BUILD_INSTRUCTIONS.md) and [ARCHITECTURE.md](ARCHITECTURE.md).
Long-term feature intent is recorded separately in [GAME_DESIGN.md](GAME_DESIGN.md).

## Quick verification

```sh
./tools/verify-env.sh
python3 tools/roms/identify.py roms/original
./tools/mame/verify-roms.sh
```

MAME can run only after the owner supplies a legally obtained `babypac` or
`babypac2` set. See [roms/README.md](roms/README.md).

## Copyright boundary

Only independently authored source, research, scripts, metadata, and patch files
belong in Git. Never commit original or complete modified ROM images. Patches
must require the owner's verified original ROM as input.
