# Baby Pac-Man DX game-design direction

Everything in this document is **proposed**, not implemented. Hardware/protocol evidence
may constrain details. Classic behavior should remain available for reference and player
choice wherever ROM capacity and architecture permit.

## Design goals

- Make maze play responsive, readable, fair, and recognizably Pac-Man-like while keeping
  the physical pinball/video loop central.
- Add modern pinball-style qualification, bonus challenges, progression, and wizard modes
  without altering the original playfield or asking the MPU to do unverified work.
- Fit the MC6809/TMS9928A/MC6803 platform natively. No Z80 interpreter, replacement
  computer, or production emulator layer.

## Normal ghost system

Translate the original Namco Pac-Man behavioral algorithms to native MC6809 code and
Baby Pac-Man maze geometry. The original Namco Z80 program—not recollection or a modern
clone—is the behavioral authority for scatter/chase scheduling, target tiles, direction
tie-breaking and reversals, frightened movement, speeds, tunnels, house/eyes behavior,
and collisions.

Personalities remain Blinky direct pursuit, Pinky ambush, Inky vector targeting using
Blinky, and Clyde distance-dependent pursuit/retreat. How Inky behaves when Blinky is
inactive must be deliberately resolved and tested.

Normal play generally has two active ghosts. Two wait in the house and substitute after
being eaten, voluntary return, timed intervals, or difficulty progression. Substitutions
must visibly return/emerge rather than transform in the maze, and must not unfairly
introduce danger during an energizer. Waiting ghosts may use precomputed background-tile
animation to conserve sprite bandwidth.

The original Bally ghost graphics and aggressive Bally AI must be preserved independently
for Fever Dream, not approximated by merely raising Namco difficulty.

## Ghost and maze presentation

Ghosts should be cute, younger versions of the recognizable arcade silhouettes: rounded
forms, baby-like proportions, larger eyes, accurate directional gaze, restrained TI
palette, and no modern glossy illustration. Black versus blue pupils and layered sprite
compositions are experiments. References must be pixel-exact extractions from verified
Pac-Man, Ms. Pac-Man, and Baby Pac-Man data; generated or visually guessed reference art
is prohibited.

Maze studies include thinner double-line walls, rounded corners, improved pellets, ghost
house, fruit, animation, and authentic arcade typography. Preserve original collision
geometry initially. Future mazes must retain valid physical-pinball transitions.

## TMS9928A renderer

Compare legitimate technical descriptions and program behavior from Pac-Man Collection
and later Pac-Man Collection DX/Pac-Man DX on the related ColecoVision VDP; do not assume
both releases use one renderer. Experiments may cover layered sprites, priority scheduling,
selective flicker, player-selectable color/flicker tradeoffs, background composition,
Graphics I versus II, precomputed patterns, efficient VRAM updates, and virtual tiles.

Essential gameplay objects take priority over cosmetic overlays. Transparent pupil holes
must be checked against walls/pellets. Portrait mounting means the native four-sprites-per-
scanline limit becomes contention across displayed vertical strips.

Raster/beam-chasing work is experimental: vblank/cycle timing, overflow/collision flags,
mid-frame registers, table switching, and sprite color changes must be measured in MAME
and on physical hardware. The TMS9928A is not a Genesis VDP, and these techniques are not
assumed to remove its sprite limit.

## Audio

After MC6803/U29 analysis and CPU-budget measurement, investigate alternating pellet
tones, siren, frightened/eaten/eyes/death sounds, intermissions, microgames, and mode
qualification/completion cues. Software wavetable synthesis is a hypothesis to measure,
not a guaranteed Namco-sound replacement. Existing pinball-related sound behavior remains
functional and simultaneous-channel limits must be established empirically.

## Fever Dream wizard mode

Fever Dream is Baby Pac-Man's nightmare. All four original Bally ghosts, original graphics,
and authentic Bally AI return; normal baby-ghost styling is suspended. It ends on objective
completion, Baby Pac-Man's death, or—if still active after pinball return—the physical ball
drain. Qualification, objective, scoring, graphics, and audio remain open design work.

## Arcade microgames

Short WarioWare-like tributes—not full ports—may include a Galaxian/Galaga shooting goal
such as five ships and a Dig Dug task such as inflating one Pooka. Controls must use only
verified cabinet inputs; Baby Pac-Man has no assumed fire button.

After success or failure, every microgame returns to the Pac-Man maze with maze state,
pellets, upgrades, and relevant progress preserved. The player must then reach an available
tunnel to resume physical pinball. Ball retention/release timing must be verified through
the original protocol before implementation.

## Stork and transitions

The authentic stork, wing animation, and baby bundle from Ms. Pac-Man Act III: Junior may
appear in an opening, attract mode, deliveries, microgame transitions, maze return, extra
life, intermissions, or Fever Dream. Source pixels must be extracted from verified original
graphics data. The Pacscalator name/presentation is retired; dreams, playtime, nap time, and
special delivery are candidate themes, but no replacement name is final without Tighe.

## Physical qualification

Investigate using the four earned energizer states plus left/right saucer identity to select
challenges or wizard modes. Four bits and two saucers suggest up to 32 combinations, but no
matrix may be designed until ROM traces prove which independent states and identities reach
the Vidiot. Final rules must be learnable and displayed clearly while the ball is in pinball.

## Deferred design decisions

- Classic-mode capacity and selection mechanism.
- Exact tag-team timing and progression.
- Inky dependency when Blinky waits.
- Qualification matrix, mode names, scoring, objectives, and persistence.
- New maze count/layouts and rendering tradeoff defaults.
- Audio synthesis architecture and simultaneous sound budget.
