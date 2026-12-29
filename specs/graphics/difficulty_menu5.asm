* Version 5 (difficulty_menu5.asm, from dx-build-15; difficulty_menu4.asm kept for 13-14): PRO
* is renamed NORMAL (Tighe, 2026-12-29: '"Normal" (Was called Pro)', in both the menu version
* and the stealth version). Only the text changes: NORMAL starts at the same place as PRO
* (x 56, cell y 136) and ends at x 103, inside VIDEO ONLY's width. DIFF 1 is still the original
* game.
* Difficulty menu, three options (Tighe, 2026-12-20, no prompt ID): "add a third mode to the
* game called 'VIDEO ONLY' ... The Eazy and Pro modes should not me changed. The selection
* should be EASY / PRO / VIDEO ONLY with Pro the default setting pressing up or down selects
* with the same count down and pressing right locks in the choice."
* Replaces difficulty_menu.asm (kept for dx-builds 03-07) from dx-build-08 on.
* Version 4 (difficulty_menu4.asm, from dx-build-13; difficulty_menu3.asm kept for 09-12): the
* menu also runs for two-player games (Tighe, 2026-12-20: "Let's go selectable", one setting
* for the session). Runtime observation (MAME, original ROMs and dx-build-12): two coins and
* 2 Players Start make the MPU send one $F2, which the dispatch table entry $8692 sends to
* $880E (the two-player start, which calls $87F6 itself). The menu now takes both entries and
* goes on to the start it was called for (MSTART).
*
* - The Baby marker starts at PRO. Each new Up or Down press moves it one option (it stops at
*   EASY and at VIDEO ONLY). Right starts the game with the option shown; so does the end of
*   the countdown (600 frames, about 10 s, from when the menu appears; a move does not restart
*   it). The choice shows for 30 frames before the game starts, as before.
* - DIFF: 0 Easy, 1 Pro, 2 Video only. Only Easy frightens the ghosts with the fruit
*   (fruit_fright.asm tests DIFF for 0); video_only.asm acts on 2.
* - The joystick reaches the Vidiot in $603F: Up $80, Down $40, Right $10 (runtime observation,
*   MAME). A press counts when its bit goes from clear to set, so a stick held from before the
*   menu does nothing until it is let go.
* Placement (as difficulty_menu.asm: VRAM address = row block / 8 * $800 + row block % 8 * $100
* + column * 8), the options in one column, centred on the longest:
*   heading     portrait x 24-159, cell y 72        $1448   color 6
*   EASY        x 56-87,  cell y 104                $1068   color 15
*   NORMAL      x 56-103, cell y 136                $1088   color 15
*   VIDEO ONLY  x 56-135, cell y 168                $10A8   color 15
*   marker      x 40-47 on the option's letters     $1268 / $1288 / $12A8, color $0A

MTEXT    EQU   $8CEF
* WRITE ($BC66) is defined by eyes_returning.asm; DIFF by fruit_fright.asm.
LIVESPIC EQU   $8ECE   the lives indicator's 8 bytes (after its header 01 01 at $8ECC)
JOY      EQU   $603F
FRAMES   EQU   $6002   counted once per video interrupt
MLAST    EQU   $62D9   the menu's last frame count
MWAIT    EQU   $62DA   frames left (2 bytes)
MPREV    EQU   $62DC   the stick bits seen last frame
MSTART   EQU   $62E8   the game start to go on to ($87F6 or $880E; 2 bytes)
MTIME    EQU   600     about 10 seconds
MSHOW    EQU   30      the marker shows the choice this long before the game starts

;; hook $8690
        fdb     MENU1           was $87F6 (command $F1: a one-player game begins)
;; hook $8692
        fdb     MENU2           was $880E (command $F2: a two-player game begins)
;; code

MENU1   pshs    x
        ldx     #$87F6
        bra     MENU0
MENU2   pshs    x
        ldx     #$880E
MENU0   stx     MSTART
        puls    x

MENU    pshs    cc,a,b,x,y
        andcc   #$EF            the frame count needs the interrupt (restored at the end)
        lda     #$D0            no sprites: the table ends at sprite 0
        clrb
        jsr     WRITE
        jsr     MCLEAR
        lda     #6
        ldx     #$1448
        ldy     #SHEAD
        jsr     MTEXT
        lda     #15
        ldx     #$1068
        ldy     #SEASY
        jsr     MTEXT
        lda     #15
        ldx     #$1088
        ldy     #SPRO
        jsr     MTEXT
        lda     #15
        ldx     #$10A8
        ldy     #SVIDEO
        jsr     MTEXT
        lda     #1              Pro until another option is chosen
        sta     DIFF
        lda     #$A1
        bsr     MSHOWM
        ldd     #MTIME
        std     MWAIT
        lda     FRAMES
        sta     MLAST
        lda     JOY
        anda    #$D0
        sta     MPREV
MN1     bsr     MFRAME
        beq     MGO             time up: the option shown
        lda     JOY
        anda    #$D0
        ldb     MPREV
        sta     MPREV
        comb
        andb    MPREV           B: bits newly set this frame
        bitb    #$10
        bne     MGO             Right: this option
        bitb    #$80
        bne     MUP
        bitb    #$40
        beq     MN1
        lda     DIFF            Down
        cmpa    #2
        beq     MN1
        inca
        bra     MMOVE
MUP     lda     DIFF            Up
        beq     MN1
        deca
MMOVE   pshs    a
        clra                    erase the marker where it is
        bsr     MSHOWM
        puls    a
        sta     DIFF
        lda     #$A1
        bsr     MSHOWM
        bra     MN1
MGO     ldd     #MSHOW
        std     MWAIT
MN3     bsr     MFRAME
        bne     MN3
        lda     #1              video_only.asm: the game's first life is still to start
        sta     VFRESH
        puls    cc,a,b,x,y
        jmp     [MSTART]

* The marker at option DIFF: A nonzero draws it, 0 erases it.
MSHOWM  ldx     #MPOS
        ldb     DIFF
        aslb
        ldx     b,x
        jmp     MARK
MPOS    fdb     $1268,$1288,$12A8

* Waits for the next video interrupt; returns Z set when the time is up.
MFRAME  lda     FRAMES
        cmpa    MLAST
        beq     MFRAME
        sta     MLAST
        ldd     MWAIT
        subd    #1
        std     MWAIT
        rts

* Colors $0000-$17FF -> $11 (black), patterns $2000-$37FF -> 0, 256 bytes at a time with the
* interrupt masked, as the game's own VRAM loops do. The name table, sprite table and sprite
* patterns ($1800-$1FFF, $3800-$3FFF) are not touched.
MCLEAR  ldx     #$0000
        ldy     #$1800
        lda     #$11
        bsr     MFILL
        ldx     #$2000
        ldy     #$3800
        clra
MFILL   pshs    a
MF1     orcc    #$10
        tfr     x,d
        stb     <$01
        ora     #$40
        sta     <$01
        lda     ,s
        clrb
MF2     sta     <$00
        nop                     the game's loops also leave at least 11 cycles per byte
        decb
        bne     MF2
        andcc   #$EF
        leax    $0100,x
        pshs    y
        cmpx    ,s++
        blo     MF1
        puls    a,pc

* The marker at X (color-table address of its upper cell): A nonzero draws it, 0 erases it.
* 16 color bytes ($A1: yellow on black), then 16 pattern bytes: the lives Baby's 8 bytes
* shifted 4 pixels down (upper cell: byte >> 4; lower cell: byte << 4), or zeros.
MARK    pshs    a
        orcc    #$10
        tfr     x,d
        stb     <$01
        ora     #$40
        sta     <$01
        lda     #$A1
        ldb     #16
MK1     sta     <$00
        nop
        decb
        bne     MK1
        leax    $2000,x
        tfr     x,d
        stb     <$01
        ora     #$40
        sta     <$01
        ldy     #LIVESPIC
        ldb     #8
MK2     lda     ,y+
        tst     ,s
        beq     MK3
        lsra
        lsra
        lsra
        lsra
        bra     MK4
MK3     clra
MK4     sta     <$00
        decb
        bne     MK2
        ldy     #LIVESPIC
        ldb     #8
MK5     lda     ,y+
        tst     ,s
        beq     MK6
        lsla
        lsla
        lsla
        lsla
        bra     MK7
MK6     clra
MK7     sta     <$00
        decb
        bne     MK5
        andcc   #$EF
        leax    -$2000,x
        puls    a,pc

SHEAD   fcb     17
        fcc     "SELECT DIFFICULTY"
SEASY   fcb     4
        fcc     "EASY"
SPRO    fcb     6
        fcc     "NORMAL"
SVIDEO  fcb     10
        fcc     "VIDEO ONLY"
