* Pacscalator fix (Tighe, 2026-12-29, no prompt ID): "when I take the Pacscalator ... the game
* shows a ghost go down the pacslator instead of Baby and the eyes travel horizontally".
*
* Disassembly conclusion: the escape sequence $90F3 (main loop, $602C bit 4) parks the sprites
* ($85F6: sprites 0-8 at Y = $CF through WRITE) and calls the Pacscalator at $911A (JSR $96A4).
* $96A4 draws the slope and moves Baby in sprite 0: Y through WRITE ($A016 -> $BC66), then the
* following bytes (X, pattern, color) straight to the VDP port. During a game the eyes display
* step keeps sprites 0-13 in its shadow, takes direct writes only for sprites 4-8, and rebuilds
* the table every frame, so sprite 0 showed ghost 0 (and its eyes) instead of Baby.
*
* Fix: the call at $911A runs the Pacscalator with the display step standing aside (SPAUSE,
* eyes_rotate2.asm), as out of a game: the step hands the table back once (FLAG cleared), the
* Pacscalator runs as in the original game, the sprites are parked again ($85F6, which the
* sequence calls next anyway), and the step resumes, capturing the table as at a game's start.
* The interrupt is enabled here (CLI at the end of the $85F6 just before; disassembly
* conclusion), so the wait for FLAG ends at the next video interrupt.

;; hook $911A
        jsr     SCALW           was JSR $96A4 (the Pacscalator)
;; code

SCALW   lda     #1
        sta     SPAUSE
SCW1    tst     FLAG            the display step hands the table back at the next interrupt
        bne     SCW1
        jsr     $96A4
        jsr     $85F6           park the sprites while the step still stands aside
        clr     SPAUSE
        rts
