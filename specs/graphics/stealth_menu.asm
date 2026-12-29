* Stealth mode menu (Tighe, 2026-12-29, no prompt ID): "I would like to have 'stealth' menu
* version of the game ... when in attract mode ... it will bring up the mode menu which has the
* option of 'Easy', 'Normal' (Was called Pro) and Video Only. It should be the same screen we saw
* on start-up but also says 'Press Player 1 Start to Save' this screen would then set how each
* game would start up and menu would not be displayed when starting a game in this mode. We still
* want to keep the menu version as well."
* Used instead of difficulty_menu5.asm in the stealth build; the menu version is unchanged.
*
* Hardware limits, and Tighe's choices (2026-12-29):
* - Start and Coin do not reach the Vidiot's inputs (runtime observation, DX_BUILDS.md), so the
*   menu opens with a joystick code in attract: Up, Up, Down, Down, Left, Right, Left, Right.
*   It saves with Right: "PUSH RIGHT TO SAVE".
* - The Vidiot has no battery-backed RAM; its power-on RAM test clears SMODE, so the mode is
*   NORMAL after power-on and the saved mode lasts until the power is switched off.
*
* The code: the interrupt reads the stick and stores it at $A0F1 (STB $3F,U; runtime
* observation, MAME: $603F follows the stick during attract). The hook stores it as before and
* then, outside games ($602B bit 7 clear), follows the code: a press is a bit going from clear
* to set; the right press moves on, a wrong one starts again (an Up after Up, Up keeps the place,
* so Up, Up, Up, Down ... works), and 2 seconds without a press start again. The whole code
* sets SOPEN. It runs in the interrupt because the attract loop can miss up to 17 frames while a
* screen draws (runtime observation, dx-build-14), and a short tap would be lost there.
*
* The menu: the main loop's attract path ($829E, LDA $2B,U, reached only when no MPU command is
* waiting) runs it when SOPEN is set. It is the start-up menu's screen with NORMAL and a line
* PUSH RIGHT TO SAVE; the marker starts at the saved mode. Up and Down move it; Right saves it
* (SMODE) and shows it for 30 frames; 10 seconds without a move leave without saving. The
* picture is cleared again (the attract screens do not repaint every line), and attract starts
* again from its first screen ($6039 and $6034 cleared; the next pass draws it).
* MPU commands that arrive meanwhile wait in the incoming ring, as during the start-up menu.
*
* A game: $8690/$8692 (commands $F1/$F2) set DIFF from SMODE, mark the first life (VFRESH) and go
* to the game's own start, with no menu.
*
* Placement (difficulty_menu5.asm; VRAM address = row block / 8 * $800 + row block % 8 * $100
* + column * 8, with portrait x = (23 - row block) * 8 and cell y = column * 8):
*   heading            x 24-159, cell y 72     $1448   color 6
*   EASY               x 56-87,  cell y 104    $1068   color 15
*   NORMAL             x 56-103, cell y 136    $1088   color 15
*   VIDEO ONLY         x 56-135, cell y 168    $10A8   color 15
*   PUSH RIGHT TO SAVE x 24-167, cell y 200    $14C8   color 6
*   marker             x 40-47                 $1268 / $1288 / $12A8, color $0A

MTEXT    EQU   $8CEF
* WRITE ($BC66) is defined by eyes_returning.asm; DIFF by fruit_fright.asm; VFRESH by
* video_only5.asm.
LIVESPIC EQU   $8ECE   the lives indicator's 8 bytes (after its header 01 01 at $8ECC)
JOY      EQU   $603F
FRAMES   EQU   $6002   counted once per video interrupt
MLAST    EQU   $62D9   the menu's last frame count
MWAIT    EQU   $62DA   frames left (2 bytes)
MPREV    EQU   $62DC   the stick bits seen last frame
MSTART   EQU   $62E8   the game start to go on to ($87F6 or $880E; 2 bytes)
SIDX     EQU   $62EB   presses of the code matched so far
SPREV    EQU   $62EC   the stick as the code last saw it
SIDLE    EQU   $62ED   frames since the last press (held at SLIMIT)
SOPEN    EQU   $62EE   nonzero: the code was entered; the attract loop opens the menu
SMODE    EQU   $62EF   0: never saved (NORMAL); else the saved DIFF + 1
MTIME    EQU   600     about 10 seconds without a move
MSHOW    EQU   30      the marker shows the choice this long
SLIMIT   EQU   120     2 seconds between presses
SLEN     EQU   8       presses in the code

;; hook $8690
        fdb     SGAME1          was $87F6 (command $F1: a one-player game begins)
;; hook $8692
        fdb     SGAME2          was $880E (command $F2: a two-player game begins)
;; hook $A0F1
        jsr     SJOY            was STB $3F,U (the stick, in the interrupt)
;; hook $829E
        jsr     SCHECK          was LDA $2B,U (the attract path of the main loop)
;; code

SGAME1  pshs    x
        ldx     #$87F6
        bra     SGAME0
SGAME2  pshs    x
        ldx     #$880E
SGAME0  stx     MSTART
        puls    x
        pshs    cc,a            CC and A as the dispatcher left them, as the menu restores them
        bsr     SSAVED
        sta     DIFF
        lda     #1              video_only5.asm: the game's first life is still to start
        sta     VFRESH
        puls    cc,a
        jmp     [MSTART]

* A = the saved mode as DIFF: NORMAL (1) when nothing was saved.
SSAVED  lda     SMODE
        beq     SSV1
        deca
        rts
SSV1    lda     #1
        rts

* The interrupt's stick store, then the code (outside games). A and B are kept: the handler
* goes on with B (ANDB ,S+ at $A0F4).
SJOY    stb     $603F
        tst     $602B
        bmi     SJ0
        pshs    a,b,x
        lda     SIDLE
        cmpa    #SLIMIT
        bhs     SJ1
        inca
        sta     SIDLE
        bra     SJ2
SJ1     clr     SIDX            2 seconds without a press: start again
SJ2     lda     SPREV
        stb     SPREV
        coma
        anda    SPREV
        anda    #$F0            A: the directions newly pressed
        beq     SJ9
        clr     SIDLE
        ldx     #SCODE
        ldb     SIDX
        cmpa    b,x
        beq     SJ6
        cmpb    #2              Up after Up, Up: keep the place
        bne     SJ4
        cmpa    #$80
        beq     SJ9
SJ4     clrb                    a wrong press: start again, counting it if it is the first
        cmpa    ,x
        bne     SJ5
        incb
SJ5     stb     SIDX
        bra     SJ9
SJ6     incb
        cmpb    #SLEN
        bne     SJ5
        clr     SIDX
        lda     #1
        sta     SOPEN
SJ9     puls    a,b,x
SJ0     rts
SCODE   fcb     $80,$80,$40,$40,$20,$10,$20,$10    Up Up Down Down Left Right Left Right

* The attract path: the menu when the code was entered, then the replaced instruction.
SCHECK  tst     SOPEN
        beq     SC9
        clr     SOPEN
        tst     $602B
        bmi     SC9
        jsr     SMENU
        clr     SOPEN           (in case the code was entered again during the menu)
        clr     SIDX
        clr     $6039           attract again from its first screen
        clr     $6034
SC9     lda     $602B           as LDA $2B,U (U = $6000); BITA #$80 follows
        rts

SMENU   pshs    cc,a,b,x,y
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
        ldy     #SNORM
        jsr     MTEXT
        lda     #15
        ldx     #$10A8
        ldy     #SVIDEO
        jsr     MTEXT
        lda     #6
        ldx     #$14C8
        ldy     #SSAVE
        jsr     MTEXT
        jsr     SSAVED          the marker starts at the saved mode
        sta     DIFF
        lda     #$A1
        bsr     MSHOWM
        lda     FRAMES
        sta     MLAST
        lda     JOY
        anda    #$D0
        sta     MPREV
MN0     ldd     #MTIME          10 seconds from the last move
        std     MWAIT
MN1     bsr     MFRAME
        beq     MN9             time up: leave without saving
        lda     JOY
        anda    #$D0
        ldb     MPREV
        sta     MPREV
        comb
        andb    MPREV           B: bits newly set this frame
        bitb    #$10
        bne     MGO             Right: save this option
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
        bra     MN0
MGO     lda     DIFF
        inca
        sta     SMODE
        ldd     #MSHOW
        std     MWAIT
MN3     bsr     MFRAME
        bne     MN3
MN9     jsr     MCLEAR          the attract screens do not repaint every line (runtime
        puls    cc,a,b,x,y,pc   observation: PUSH RIGHT TO SAVE stayed under them)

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
SNORM   fcb     6
        fcc     "NORMAL"
SVIDEO  fcb     10
        fcc     "VIDEO ONLY"
SSAVE   fcb     18
        fcc     "PUSH RIGHT TO SAVE"
