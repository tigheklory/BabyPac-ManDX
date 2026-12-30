* fruit_fright2.asm (2026-12-30): fruit_fright.asm for the DX 1.2 settings menu, where FRUIT
* is its own setting (SFRUIT, settings_menu.asm) instead of DIFF 0 (Easy). Tighe: "It also
* allows fruit behavior to be changes on the video only mode." Only the test changes.
*
* Easy mode: eating the fruit also frightens the ghosts, as an energizer does (Tighe, 2026-12-19:
* "the same effects as an energizer (making the ghosts frightened)"; "I don't want to change the
* fruit score amount, just add the ghost frightened effect"). The fruit's score is unchanged.
* Assembled after the eyes sources (step 8); it does not change them.
*
* The energizer (disassembly conclusion): $A9C6-$AA02 compares Baby's position ($6006) with each
* energizer's and branches to $BBCC/$BBD0/$BBD4/$BBD8. $BBDA-$BBF2 then marks that energizer
* used ($6042), adds 4 to $6047 and erases it ($BEE8). $BBF5-$BC55 frightens: clears $6013, sets
* $6008 |= $8F, sets the time $600C (STA $0C,U at $BC1F) by level $6039 ($C8, $96, $78, $64, $50), turns each ghost
* not returning as eyes ($6012 masks $11, $22, $44, $88) blue through $FC22 (A = 4, B = $03,
* $07, $0B, $0F), and sends sound $16 through $8025. It ends JMP $AA81 inside the interrupt.
* FSCARE below repeats $BBF5-$BC55, with absolute addresses for U = $6000 and RTS for the
* jump; the energizer's own part (used, $6047, the erase) is not repeated. One difference: the
* time is one more, since FSCARE runs at the start of the interrupt, before that frame's
* countdown, and the energizer after it; both then last the same number of frames.
*
* The fruit (disassembly conclusion): $81CA in the main program tests $602A bit 2 and, when it
* is set, clears bits 2-3 ($81CE-$81D0), sends sound $1A and shows the fruit's score.
* The hook there sets FFLAG when the game is in Easy mode; the next video interrupt, at $A041
* (after the eyes display step), frightens the ghosts. MAME checks (fruit_fright_check.lua)
* confirm that each pass coincides with Baby eating a fruit.
*
* RAM, in the area found unused (eyes_returning.asm); the power-on RAM test clears it.
FFLAG    EQU   $62D7   nonzero: a fruit was eaten in Easy mode, not yet acted on
DIFF     EQU   $62D8   0: Easy (fruit frightens), nonzero: Pro (as the original)

;; hook $81CE
        jmp     FEATEN          was ANDB #$F3 / STB $2A,U (fruit eaten)
        nop
        nop
;; hook $A041
        jmp     FCHECK          was STA <$01 / LDA #$81 (interrupt handler, after the display step)
        nop
;; code

FEATEN  andb    #$F3            the replaced instructions (U = $6000 in the main program)
        stb     $602A
        tst     SFRUIT          settings_menu.asm: 1 ENERGIZER (fruit frightens), 0 NORMAL
        beq     FEA1
        lda     #1
        sta     FFLAG
FEA1    jmp     $81D3

FCHECK  tst     FFLAG
        beq     FCK2
        clr     FFLAG
        tst     $602B           only while a game is in progress
        bpl     FCK2
        pshs    a,b,x,y
        jsr     FSCARE
        puls    a,b,x,y
FCK2    sta     <$01            the replaced instructions; the handler goes on at $A045
        lda     #$81
        jmp     $A045

* $BBF5-$BC55, as a subroutine.
FSCARE  clr     $6013
        lda     $6008
        ora     #$8F
        sta     $6008
        lda     $6039
        cmpa    #4
        bhi     FS50
        beq     FS64
        cmpa    #2
        bhi     FS78
        beq     FS96
        lda     #$C8
        bra     FSTIME
FS96    lda     #$96
        bra     FSTIME
FS78    lda     #$78
        bra     FSTIME
FS64    lda     #$64
        bra     FSTIME
FS50    lda     #$50
FSTIME  inca                    one more: this runs before the interrupt's countdown of $600C
        sta     $600C           (once per frame; runtime observation), the energizer after it
        lda     #4
        ldb     $6012
        bitb    #$11
        bne     FSG1
        ldb     #$03
        jsr     $FC22
FSG1    ldb     $6012
        bitb    #$22
        bne     FSG2
        ldb     #$07
        jsr     $FC22
FSG2    ldb     $6012
        bitb    #$44
        bne     FSG3
        ldb     #$0B
        jsr     $FC22
FSG3    ldb     $6012
        bitb    #$88
        bne     FSG4
        ldb     #$0F
        jsr     $FC22
FSG4    lda     #$16
        jsr     $8025
        rts
