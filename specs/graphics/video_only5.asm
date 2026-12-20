* Version 5 (video_only5.asm, from dx-build-14; video_only4.asm kept for 13): the top lines are
* not cleared by the PLAYER 1 screen, the pinball screens or attract, and $9180 (at each life
* start, $886F, and at game over, $87B3) writes 2UP in black at $0400, over LEV (runtime
* observation: "EL 2" on the PLAYER 1 screen after a death and on attract after game over).
* So LEVEL is redrawn after it on the life-start screen ($889D hook), and at game over, if
* LEVEL was shown (LSHOWN), its place is blanked after $9180 ($87B3 hook). LEVEL stays on the
* pinball and initials screens of a one-player game.
*
* Version 4 (video_only4.asm, from dx-build-13; video_only3.asm kept for 11-12): two-player
* games can choose Video only too (the menu now runs for $F2), so the energizers carried over a
* lost life are kept per player (VSAV0/VSAV1, indexed by $602B bit 0, player 2's turn).
* Runtime observation (MAME, a two-player game): bit 0 is the dying player's at $9075 and the
* playing player's at the maze draw $93C8, but at $8836 it is still the previous player's (it
* changes at $8848, after). So: a new game fills both slots; a lost life saves into the dying
* player's slot ($9075); a new maze fills the playing player's slot ($92D1); the maze draw puts
* the playing player's slot into $6042.
*
* VIDEO ONLY mode, third version, and the level number (Tighe, 2026-12-20, no prompt ID).
* Replaces video_only2.asm (kept for dx-build-10) from dx-build-11 on. Everything in
* video_only2.asm is unchanged; added:
* - "on the video only mode we should not have 'USE ESCAPES TO PLAY PIN' it should instead say
*   'VIDEO ONLY MODE'": the life-start screen draws that line at $889A-$88A3 (X = $17E0, Y =
*   $8E1D, color 7). In Video only, $889D gives VIDEO ONLY MODE at $13E0 (portrait x 32-151,
*   the same centre, 92, as the original line at x 0-183) in the same color.
* - "the upper right when playing a maze said the level number where there is black space make
*   sure it can handle up to Level 255": the game's own level $6039 runs 1-16, then 13-16 again
*   ($92A0-$92AA), so LEVELN counts instead: 1 when a game starts (VFRESH, set by the menu, in
*   every mode), +1 at each new maze ($92D1), held at 255. The maze draw ($93C8) shows LEVEL
*   (color 6, as HIGH SCORE) at portrait x 152-191 on the top line ($0400, where 2UP goes in
*   two-player games) and the number below, right-aligned to x 191 (white, $0210), in every mode.
*   (At x 144 it read as one phrase with HIGH SCORE: Andy's screenshot check.)
*   Only in one-player games: in two-player games the game draws 2UP and its score there
*   ($9189: 2UP at $0400, x 152-175); $602B bit 1 marks a two-player game ($880E).

VFRESH   EQU   $62DD   nonzero: the game's first life has not started yet (set by the menu)
VSAV0    EQU   $62E6   Video only: player 1's energizers, waiting for player 1's maze
VSAV1    EQU   $62E7   the same for player 2
VPEND    EQU   $62DF   nonzero: the playing player's slot goes into $6042 at the next maze draw
LEVELN   EQU   $62E0   the level shown: 1-255
LSHOWN   EQU   $62EA   nonzero: LEVEL is on the screen (one-player game)
LBUF     EQU   $62E1   the number as text: length 3, then 3 characters ($62E1-$62E4)

;; hook $8715
        jsr     VESC            was STA $2C,U
;; hook $92B8
        jsr     VESC            was STA $2C,U (after ORA #$23)
;; hook $8836
        jsr     VGAME           was CLR $42,U
;; hook $92D1
        jsr     VNEXT           was STA $42,U
;; hook $9075
        jsr     VDEATH          was CLR $42,U
;; hook $93C8
        jsr     VAPPLY          was LDA $2C,U
;; hook $9501
        jsr     VLOAD           was STA $3B,U
;; hook $86D9
        jsr     VFRC            was STA $3A,U
;; hook $87B3
        jmp     VGOVER          was JMP $9180 (game over: 1UP and 2UP drawn in black)
;; hook $889D
        jsr     VTEXT           was LDY #$8E1D (the USE ESCAPES TO PLAY PIN line)
        nop
;; code

VESC    pshs    b               (B, as the original leaves it, goes on to $92D4)
        ldb     DIFF
        cmpb    #2
        bne     VES1
        anda    #$FC            Video only: both escape routes stay closed
VES1    puls    b
        sta     $602C           flags from A, as STA $2C,U
        rts

* A life starts: $6042 is cleared in every mode. A new game (VFRESH): level 1 in every mode,
* and in Video only all four energizers for each player's first life.
VGAME   clr     $6042
        pshs    b
        tst     VFRESH
        beq     VGA1
        clr     VFRESH
        ldb     #1
        stb     LEVELN
        ldb     #$FF
        stb     VSAV0
        stb     VSAV1
VGA1    ldb     DIFF
        cmpb    #2
        bne     VGA2
        stb     VPEND           Video only: the playing player's energizers at the maze draw
VGA2    puls    b,pc

* X = the playing player's slot.
VSLOT   ldx     #VSAV0
        lda     $602B
        anda    #1
        leax    a,x
        rts

* A life is lost: in Video only the energizers not yet eaten are kept for that player.
VDEATH  pshs    a,b,x
        ldb     DIFF
        cmpb    #2
        bne     VDE1
        bsr     VSLOT
        ldb     $6042
        stb     ,x
VDE1    clr     $6042
        puls    a,b,x,pc

* A new maze: every mode, the level count; in Video only all four energizers for this player.
VNEXT   sta     $6042
        pshs    a,b,x
        ldb     LEVELN
        incb
        beq     VNX0
        stb     LEVELN
VNX0    ldb     DIFF
        cmpb    #2
        bne     VNX1
        clr     $6042
        bsr     VSLOT
        ldb     #$FF
        stb     ,x
        stb     VPEND
VNX1    puls    a,b,x,pc

* The maze draw, after the walls: the waiting energizers go in (Video only), then the replaced
* instruction.
VAPPLY  pshs    a,b,x
        tst     VPEND
        beq     VAP1
        clr     VPEND
        ldb     DIFF
        cmpb    #2
        bne     VAP1
        bsr     VSLOT
        ldb     ,x
        stb     $6042
VAP1    puls    a,b,x
        bsr     VLEVSH
        lda     $602C           flags from A, as LDA $2C,U
        rts

* The level at the top right, one-player games only.
VLEVSH  pshs    a,b,x,y
        lda     $602B
        bita    #$02
        bne     VLS9            two players: 2UP is there
        sta     LSHOWN          (A: $602B, nonzero in a game)
        lda     #6
        ldx     #$0400
        ldy     #SLEVEL
        jsr     $8CEF
        ldy     #LBUF
        lda     #3
        sta     ,y+
        lda     LEVELN
        ldb     #'0'-1          hundreds
VLS1    incb
        suba    #100
        bcc     VLS1
        adda    #100
        cmpb    #'0'
        bne     VLS2
        ldb     #' '            no leading zero
VLS2    stb     ,y+
        pshs    b
        ldb     #'0'-1          tens
VLS3    incb
        suba    #10
        bcc     VLS3
        adda    #10+'0'         A: the ones digit as text
        cmpb    #'0'
        bne     VLS4
        ldb     ,s              a tens 0 is blank when the hundreds are blank
        cmpb    #' '
        beq     VLS4
        ldb     #'0'
VLS4    leas    1,s
        stb     ,y+
        sta     ,y
        lda     #15
        ldx     #$0210
        ldy     #LBUF
        jsr     $8CEF
VLS9    puls    a,b,x,y,pc

* The player's record is loaded (the last store, then $9504 RTS): in Video only the fruit
* follows the level.
VLOAD   sta     $603B
        pshs    a,b
        ldb     DIFF
        cmpb    #2
        bne     VLD1
        bsr     VLEVEL
        sta     $603A
VLD1    puls    a,b
        tsta                    flags from A, as STA $3B,U
        rts

* The MPU's fruit advance ($C5): in Video only the level instead.
VFRC    pshs    b
        ldb     DIFF
        cmpb    #2
        bne     VFR1
        bsr     VLEVEL
VFR1    sta     $603A
        puls    b,pc

* The life-start screen's bottom line: VIDEO ONLY MODE in Video only.
VTEXT   jsr     VLEVSH          LEVEL again: $9180 has just written 2UP in black over it
        ldy     #$8E1D          USE ESCAPES TO PLAY PIN
        pshs    b
        ldb     DIFF
        cmpb    #2
        bne     VTX1
        ldx     #$13E0
        ldy     #SVONLY
VTX1    puls    b,pc

* Game over: as $87B3 did, then LEVEL's place blanked if it was shown.
VGOVER  jsr     $9180
        tst     LSHOWN
        beq     VGO1
        clr     LSHOWN
        lda     #6
        ldx     #$0400
        ldy     #SBLANK
        jsr     $8CEF
        lda     #6
        ldx     #$0210
        ldy     #SBLANK3
        jsr     $8CEF
VGO1    rts

SBLANK  fcb     5
        fcc     "     "
SBLANK3 fcb     3
        fcc     "   "
SLEVEL  fcb     5
        fcc     "LEVEL"
SVONLY  fcb     15
        fcc     "VIDEO ONLY MODE"

* A = the level, at most 8.
VLEVEL  lda     $6039
        cmpa    #8
        bls     VLV1
        lda     #8
VLV1    rts
