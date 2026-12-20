* Maze-start energizer hide with the interrupt masked (Tighe, 2026-12-20, no prompt ID): "a
* portion of the enegizer slot graphics might end up on the maze ... upper right and lower right
* enegizer locations", seen in MAME and on the cabinet.
*
* Evidence (docs/design/DX_BUILDS.md):
* - Each energizer cell holds Bally's inverted energizer bits ($C3, $81 ...) from the maze
*   bitmap; the energizer shows in color $1F (clear bits white) and hides in $11. The maze
*   draw first gives those lines the maze color ($B1 in maze 1; $F1 in Bally's), so the set bits
*   show as small corner marks until the color is changed (runtime observation, VRAM writes).
* - $935C-$9367 then hides all four energizers through $A01C ($BEE8) with the interrupt enabled.
*   $BEEA sets the VDP address with two control-port writes, then writes the colors. Every
*   other caller (the blink, an energizer eaten) runs with the interrupt masked (runtime
*   observation, 12,000 frames).
* - The video interrupt reads the VDP status and writes VDP registers. A test-only status read
*   between the two address writes of the first hide left exactly Tighe's marks at the upper
*   right energizer (runtime observation). The race is Bally's; the original ROMs have it too.
* Fix: the same four calls with the interrupt masked. The interrupt waits at most about 600
* cycles; the maze draw itself masks it for 3,376 cycles per band.

;; hook $935C
        jmp     NHIDE           was LDA #$10 / PSHS A / JSR $A01C / PULS A / ASLA / BNE
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
;; code

NHIDE   pshs    cc
        orcc    #$10
        lda     #$10            energizers $10, $20, $40, $80
NH1     pshs    a
        jsr     $A01C           hide ($BEE8)
        puls    a
        asla
        bne     NH1
        puls    cc
        jmp     $9368           the walls (LBRA to the packed maze draw)
