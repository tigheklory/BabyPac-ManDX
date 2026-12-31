* Version 3 (settings_menu3.asm; settings_menu2.asm is kept for dx-build-31): the title reads
* BABY PAC-MAN DX 1.3 (Tighe, 2026-12-31: "The version needs to be updated in the menu to 1.3
* once I approve the changes. I approve the changes, package this up as version 1.3").
* Version 2 (settings_menu2.asm; settings_menu.asm is kept for DX 1.2): a fourth setting,
* FLICKER LESS / MORE (Tighe, 2026-12-31: "Would it be possible to have option in the menu called
* flicker and have the options of less and more? Less would ... allow the dots in level 1 an
* every level based on level 1 to be white and use the background eyes. More would equal the
* dots on level 1 and every level based on it to have yellow dots and the game would use the
* changing ghost eyes priority to flicker the eyes."). SFLICK 0 LESS (after power-on), 1 MORE;
* used by eyes_hybrid2.asm and flicker_dots.asm. The settings sit in four bytes in a row
* ($62F1-$62F4, indexed by the row), so the marker's line SROW moves to $62EF (unused). The rows
* are 40 lines apart instead of 48 to make room:
*   FRUIT y 48, VIDEO ONLY MODE y 88, SPEED y 128, FLICKER y 168, EXIT MENU y 208; values y + 16.
* DX 1.2 settings menu, stealth version (Tighe, 2026-12-30, no prompt ID). Replaces
* stealth_menu.asm in the stealth build; the menu version is unchanged.
*
* Tighe: "In this version the menu looks like this: Baby Pac-Man DX 1.2 Settings ... Fruits
* Normal / Energizer, Video Only Mode On / Off, Speed Normal / Fast, Exit Menu. I think that this
* is more clear what everything does. It also allows fruit behavior to be changes on the video
* only mode." Mock-up 02 (artifacts/mockups/dx12_settings_mockup_02.png) with, as Tighe chose:
* setting names in cyan ("I like the cyan"), the chosen value yellow inside < >, the other gray;
* "The menu should only exit using the 'Exit Menu' option."
*
* Opening it is as in stealth_menu.asm: the joystick code Up, Up, Down, Down, Left, Right, Left,
* Right in attract (SJOY, in the interrupt), then the attract path ($829E) runs the menu.
*
* In the menu: Up and Down move the marker over FRUIT, VIDEO ONLY MODE, SPEED and EXIT MENU. On a
* setting, Left sets the left value and Right the right one, at once; on EXIT MENU, Left or Right
* leaves. There is no timeout. The picture is then cleared and attract starts again from its
* first screen. MPU commands that arrive meanwhile wait in the incoming ring.
*
* Settings (RAM, cleared by the power-on RAM test, so all three are NORMAL / OFF / NORMAL after
* power-on; the Vidiot has no battery-backed RAM):
*   SFRUIT  0 NORMAL, 1 ENERGIZER  (fruit_fright2.asm: eating the fruit frightens the ghosts)
*   SVO     0 OFF, 1 ON            (a game starts with DIFF 2, video_only5.asm, or DIFF 1)
*   SSPEED  0 NORMAL, 1 FAST       (speed_fast.asm)
*
* A game: $8690/$8692 (commands $F1/$F2) set DIFF from SVO, mark the first life (VFRESH) and go
* to the game's own start, with no menu.
*
* Text uses the font's extra characters (font_extra.asm): $5E <, $5F >, $60 /, $61 -; $5D is
* the period. Placement (VRAM color address = (23 - x / 8) * $100 + y / 8 * 8, as in
* stealth_menu.asm):
*   BABY PAC-MAN DX 1.2  x 16, y 8    $1508   color 6
*   SETTINGS             x 64, y 24   $0F18   color 6
*   FRUIT                x 16, y 56   $1538   color 7 (cyan)
*   VIDEO ONLY MODE      x 16, y 104  $1568   color 7
*   SPEED                x 16, y 152  $1598   color 7
*   EXIT MENU            x 16, y 200  $15C8   color 7
*   values, y + 16: left  < x 24, value x 32, > after it; right < x 96, value x 104, > after it;
*                   chosen color 10 (yellow, as the marker), other color 14 (gray)
*   UP/DOWN  CHOOSE      x 32, y 224  $13E0   color 6
*   LEFT/RIGHT  SET      x 32, y 240  $13F0   color 6
*   marker               x 8, at the setting's line   $1638 / $1668 / $1698 / $16C8

MTEXT    EQU   $8CEF
* WRITE ($BC66) is defined by eyes_returning2.asm; DIFF by fruit_fright2.asm; VFRESH by
* video_only5.asm.
LIVESPIC EQU   $8ECE   the lives indicator's 8 bytes (after its header 01 01 at $8ECC)
JOY      EQU   $603F
FRAMES   EQU   $6002   counted once per video interrupt
MLAST    EQU   $62D9   the menu's last frame count
MPREV    EQU   $62DC   the stick bits seen last frame
MSTART   EQU   $62E8   the game start to go on to ($87F6 or $880E; 2 bytes)
SIDX     EQU   $62EB   presses of the code matched so far
SPREV    EQU   $62EC   the stick as the code last saw it
SIDLE    EQU   $62ED   frames since the last press (held at SLIMIT)
SOPEN    EQU   $62EE   nonzero: the code was entered; the attract loop opens the menu
* $62EF (stealth_menu.asm's SMODE, unused in 1.2) is SROW here. $62F0 is SPAUSE (eyes_rotate2.asm).
SFRUIT   EQU   $62F1   0 NORMAL, 1 ENERGIZER
SVO      EQU   $62F2   0 OFF, 1 ON
SSPEED   EQU   $62F3   0 NORMAL, 1 FAST
SFLICK   EQU   $62F4   0 LESS, 1 MORE (settings_menu2.asm)
SROW     EQU   $62EF   the marker's line: 0-3 the settings, 4 EXIT MENU
STMP     EQU   $62F6   the setting being drawn
SCL      EQU   $62F7   its left value's color
SCR      EQU   $62F8   its right value's color
SPTR     EQU   $62F9   a pointer into STEXTS or SROWS (2 bytes)
SLIMIT   EQU   120     2 seconds between presses
SLEN     EQU   8       presses in the code
SELC     EQU   10      chosen value: yellow
UNSC     EQU   14      other value: gray
NAMEC    EQU   7       setting names: cyan
HEADC    EQU   6       heading and instructions: red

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
        pshs    cc,a            CC and A as the dispatcher left them
        lda     #1              VIDEO ONLY MODE OFF: DIFF 1, as NORMAL in 1.1
        tst     SVO
        beq     SGA1
        lda     #2              ON: DIFF 2 (video_only5.asm)
SGA1    sta     DIFF
        lda     #1              video_only5.asm: the game's first life is still to start
        sta     VFRESH
        puls    cc,a
        jmp     [MSTART]

* The interrupt's stick store, then the code (outside games), as in stealth_menu.asm. A and B
* are kept: the handler goes on with B (ANDB ,S+ at $A0F4).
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

* U stays $6000 throughout: the video interrupt uses it (STB $3F,U at $A0F1 and others;
* runtime observation, dx-build-20: with U moved, the frame count stopped and the menu hung).
SMENU   pshs    cc,a,b,x,y
        andcc   #$EF            the frame count needs the interrupt (restored at the end)
        lda     #$D0            no sprites: the table ends at sprite 0
        clrb
        jsr     WRITE
        jsr     MCLEAR
        ldy     #STEXTS         the fixed text: color, address, string
SM1     lda     ,y
        beq     SM2
        sty     SPTR
        ldx     1,y
        ldy     3,y
        jsr     MTEXT
        ldy     SPTR
        leay    5,y
        bra     SM1
SM2     clrb                    the four settings' values
SM3     jsr     SDRAW
        incb
        cmpb    #4
        bne     SM3
        clr     SROW
        lda     #1
        jsr     MSHOWM
        lda     FRAMES
        sta     MLAST
        lda     JOY
        anda    #$F0
        sta     MPREV
MN1     jsr     MFRAME
        lda     JOY
        anda    #$F0
        ldb     MPREV
        sta     MPREV
        comb
        andb    MPREV           B: directions newly pressed this frame
        bitb    #$80
        bne     MUP
        bitb    #$40
        bne     MDN
        bitb    #$30
        beq     MN1
        lda     SROW            Left or Right
        cmpa    #4
        beq     MN9             on EXIT MENU: leave
        clra                    Left: the left value (0)
        bitb    #$10
        beq     MS1
        inca                    Right: the right value (1)
MS1     ldx     #SFRUIT
        ldb     SROW
        sta     b,x
        jsr     SDRAW
        bra     MN1
MUP     lda     SROW
        beq     MN1
        deca
        bra     MMOVE
MDN     lda     SROW
        cmpa    #4
        beq     MN1
        inca
MMOVE   pshs    a
        clra                    erase the marker where it is
        jsr     MSHOWM
        puls    a
        sta     SROW
        lda     #1
        jsr     MSHOWM
        bra     MN1
MN9     jsr     MCLEAR          the attract screens do not repaint every line
        puls    cc,a,b,x,y,pc

* Setting B's two values: the chosen one yellow inside < >, the other gray. A, B, X, Y kept.
SDRAW   pshs    a,b,x,y
        lda     #16
        mul
        addd    #SROWS
        std     SPTR            the setting's line in SROWS
        ldb     1,s             (B as pushed)
        ldx     #SFRUIT
        lda     b,x
        sta     STMP
        bne     SD1
        lda     #SELC           left chosen
        sta     SCL
        lda     #UNSC
        sta     SCR
        bra     SD2
SD1     lda     #UNSC           right chosen
        sta     SCL
        lda     #SELC
        sta     SCR
SD2     ldx     [SPTR]          left <
        ldy     #SLT
        tst     STMP
        beq     SD3
        ldy     #SSP
SD3     lda     SCL
        jsr     MTEXT
        ldy     SPTR            left value
        ldx     2,y
        ldy     12,y
        lda     SCL
        jsr     MTEXT
        ldy     SPTR            left >
        ldx     4,y
        ldy     #SGT
        tst     STMP
        beq     SD4
        ldy     #SSP
SD4     lda     SCL
        jsr     MTEXT
        ldy     SPTR            right <
        ldx     6,y
        ldy     #SSP
        tst     STMP
        beq     SD5
        ldy     #SLT
SD5     lda     SCR
        jsr     MTEXT
        ldy     SPTR            right value
        ldx     8,y
        ldy     14,y
        lda     SCR
        jsr     MTEXT
        ldy     SPTR            right >
        ldx     10,y
        ldy     #SSP
        tst     STMP
        beq     SD6
        ldy     #SGT
SD6     lda     SCR
        jsr     MTEXT
        puls    a,b,x,y,pc

* Per setting, 16 bytes: addresses of left <, left value, left >, right <, right value, right >;
* then the left and right strings.
SROWS   fdb     $1440,$1340,$0D40,$0B40,$0A40,$0140,SNORM,SENERG    FRUIT, y 64
        fdb     $1468,$1368,$1068,$0B68,$0A68,$0868,SOFF,SON        VIDEO ONLY MODE, y 104
        fdb     $1490,$1390,$0D90,$0B90,$0A90,$0690,SNORM,SFAST     SPEED, y 144
        fdb     $14B8,$13B8,$0FB8,$0BB8,$0AB8,$06B8,SLESS,SMORE     FLICKER, y 184

* The marker at line SROW: A nonzero draws it, 0 erases it.
MSHOWM  ldx     #MPOS
        ldb     SROW
        aslb
        ldx     b,x
        jmp     MARK
MPOS    fdb     $1630,$1658,$1680,$16A8,$16D0

* Waits for the next video interrupt.
MFRAME  lda     FRAMES
        cmpa    MLAST
        beq     MFRAME
        sta     MLAST
        rts

* Colors $0000-$17FF -> $11 (black), patterns $2000-$37FF -> 0, as in stealth_menu.asm.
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

* The marker at X (color-table address of its upper cell), as in stealth_menu.asm.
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

* The fixed text: color, VRAM address, string; color 0 ends it.
STEXTS  fcb     HEADC
        fdb     $1508,STITLE
        fcb     HEADC
        fdb     $0F18,SSET
        fcb     NAMEC
        fdb     $1530,SFRT
        fcb     NAMEC
        fdb     $1558,SVID
        fcb     NAMEC
        fdb     $1580,SSPD
        fcb     NAMEC
        fdb     $15A8,SFLK
        fcb     NAMEC
        fdb     $15D0,SEXIT
        fcb     HEADC
        fdb     $13E0,SINST1
        fcb     HEADC
        fdb     $13F0,SINST2
        fcb     0

STITLE  fcb     19
        fcc     "BABY PAC"
        fcb     $61             -
        fcc     "MAN DX 1"
        fcb     $5D             .
        fcc     "3"
SSET    fcb     8
        fcc     "SETTINGS"
SFRT    fcb     5
        fcc     "FRUIT"
SVID    fcb     15
        fcc     "VIDEO ONLY MODE"
SSPD    fcb     5
        fcc     "SPEED"
SFLK    fcb     7
        fcc     "FLICKER"
SEXIT   fcb     9
        fcc     "EXIT MENU"
SINST1  fcb     15
        fcc     "UP"
        fcb     $60             /
        fcc     "DOWN  CHOOSE"
SINST2  fcb     15
        fcc     "LEFT"
        fcb     $60             /
        fcc     "RIGHT  SET"
SNORM   fcb     6
        fcc     "NORMAL"
SENERG  fcb     9
        fcc     "ENERGIZER"
SOFF    fcb     3
        fcc     "OFF"
SON     fcb     2
        fcc     "ON"
SFAST   fcb     4
        fcc     "FAST"
SLESS   fcb     4
        fcc     "LESS"
SMORE   fcb     4
        fcc     "MORE"
SLT     fcb     1,$5E           <
SGT     fcb     1,$5F           >
SSP     fcb     1
        fcc     " "
