* FLICKER LESS: white dots on maze 1's levels (Tighe, 2026-12-31; settings_menu2.asm). The maze
* drawer takes the level's four color bytes from $9664 + 4 * (level - 1) and pushes them
* ($92E5 LDD ,X++ / PSHS D: slots 2, 3; $92E9 LDD ,X++ / PSHS D: slots 0, 1; disassembly
* conclusion). Slot 0 is the dots' color (and maze 1's doors). It is $B1 (light yellow) on
* exactly the maze 1 levels 1, 4, 7, 10, 13, 16 and $F1 on all others (DX ROM data). With
* SFLICK = 0 (LESS), $B1 becomes $F1 (white). Y is free here: $92F2 loads it next.
;; hook $92E9
        jsr     PALX            was LDD ,X++ / PSHS D
        nop
;; hook $BFED
* $BFED-$BFFF: $FF fill at the end of U10, never read (0034 build's reserve list).
PALX    ldd     ,x++
        tst     SFLICK
        bne     PAL1            MORE: the level's own color
        cmpa    #$B1
        bne     PAL1
        lda     #$F1            LESS: white dots on maze 1's levels
PAL1    puls    y               the return address
        pshs    d               slots 0 and 1, on the drawer's stack
        jmp     ,y
