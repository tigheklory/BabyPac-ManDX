# Authored artwork

Tighe's own artwork for Baby Pac-Man DX. The builders read these files by default.
`provenance.json` records where each file was copied from and its hash.

| Folder | Contents |
|---|---|
| `ghosts/normal/original/` | Tighe's two ghost body frames, exactly as drawn |
| `ghosts/normal/corrected/` | Approved corrections: faint pixels cleared, frame 2 moved right one pixel |
| `ghosts/frightened/original/` | Tighe's two frightened frames, exactly as drawn |
| `ghosts/frightened/corrected/` | The approved copies used by `frightened-ghosts-build-02` and later |
| `mazes/maze-1/maze-1_tighe.ora` | Maze 1, layered: Tighe's walls, his trimmed side-tunnel bars, black background |
| `mazes/maze-1/maze-1_walls.png` | Tighe's walls layer as a flat PNG |
| `ghosts/directional-eyes/` | Tighe's directional ghost bodies (whole frames) and his returning-eye changes from the original `$5C` pattern (`returning-eyes_changes.json`); `make import-eye-artwork` |
| `palette/tms9928a_palette.gpl` | The 15 TMS9928A colors as MAME shows them, for GIMP |

The color slots, door and dot colors and hidden-wall rules are in
`specs/graphics/maze_artwork.json`.

## What is not here

The tracked maze document keeps only authored layers. The original Bally maze layer and the
guide layers drawn from ROM data stay in the local working file, as does the GIMP `.xcf`.
Color values hidden under transparent pixels and GIMP's embedded thumbnail are also left out.

## Editing

Keep working in the local folders under `artifacts/graphics/`, then copy the result in:

```sh
make import-artwork
```

The tool only reads working files. Git keeps the history of these copies.
