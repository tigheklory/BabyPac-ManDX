* Bitmap ghost eyes, an experiment (docs/design/TI99_PACMAN_GHOST_EYES.md), used with
* eyes_hybrid.asm. As TI-99/4A Pac-Man does: the eyes white is drawn into the bitmap, under the
* holes of the ghost body, and the bitmap under it is saved and put back when the eyes move on.
* Tighe's color rule (2026-12-30): a byte whose only set pixels are the eyes gets white ink;
* a byte that also holds a dot, wall or energizer pixel keeps its color (the eyes then show in
* that color, light yellow on maze 1).
*
* Eye art: Tighe's eyes patterns ($5C left from ELEFT, $E8 right, $EC down, $F0 up from ETAB).
* In native rows both eyes have the same four rows: rows 3-6 and 8-11; row 7 and the rest are
* empty (verified from the patterns of dx-build-21 and by a unit test). The bitmap copy keeps
* rows 3-6 as four masks per byte column, shifted by X & 7 with MUL. All eyes pixels lie in
* columns 4-8 of the pattern, so they fit two byte columns (one when X & 7 >= 4).
*
* An eyes "entry" e (0-15) is one byte: column j = e >> 3, eye row rr = e & 7 (rows 3-6, then
* 8-11), line = TL + rr + (rr >> 2).
*
* Guards (runtime observation and disassembly conclusion, docs/design/TI99_PACMAN_GHOST_EYES.md):
* - $BF80 (Baby's pellet test, the pixel at A = line, B = x) and $BFB0 (its clear): a pixel
*   under a bitmap eye answers for what is under the eye, not the eye white;
* - $9609 (reads every pellet to save them) is called with all bitmap eyes put back first;
* - a screen change (the game copy, eyes_copy_06.asm) forgets them: the screen is redrawn.
*
* RAM, in the area found unused. Register U is never changed (the FIRQ handler needs $6000).
WY      EQU   $623E        wanted eyes per ghost: Y ($C0 or more: none; $C1: done), then
WX      EQU   $6242        X and
WP      EQU   $6246        the eyes pattern, 4 bytes each
TS      EQU   $624A        X & 7 (SETUP); bitmap count (BSEL)
SLOTS   EQU   $62FB        BMAX slots of SLSZ bytes
SLSZ    EQU   48
SG      EQU   0            0: empty; else ghost + 1
SY      EQU   1            Y, X and pattern as drawn
SX      EQU   2
SP      EQU   3
STL     EQU   4            first eyes line (Y + 4)
STC     EQU   5            first byte column
SF      EQU   6            2 bytes: bit e set when the entry's color was changed
SM      EQU   8            8 masks: column 0 rows 3-6, column 1 rows 3-6
SU      EQU   16           16 bytes: the pixels under the eyes
SC      EQU   32           16 bytes: the color byte before it was changed
BITS    EQU   $BFA8        $80, $40 ... $01 (original table)

* Pellet test and clear: hooks.
;; hook $BF80
        jmp     GPIX            was LDY #$2000
        nop
;; hook $BFB0
        jmp     GCLR            was LDY #$2000
        nop
;; hook $907D
        jsr     PSAVE           was JSR $9609 (pellets saved, ghosts hidden)
;; hook $9104
        jsr     PSAVE           was JSR $9609
;; code

* COMPOSE ends here (eyes_hybrid.asm). For each ghost whose eyes sprite is shown: count the
* shown sprites in front of it that meet its eyes lines (sprites 0-8 and the eyes sprites of
* the ghosts before it; its own body counts). Three or fewer: the eyes stay a sprite. More: the
* eyes go into the bitmap while there is room (BMAX), and the eyes sprite is hidden. BALL = 1
* sends every ghost's eyes to the bitmap (up to BMAX).
* A sprite at Y covers lines Y+1 to Y+16; the eyes lines are Y'+4 to Y'+12: they meet when
* Y - Y' is -12 to 11.
BSEL    clr     TS
        clrb                    B = ghost * 4
BSL1    ldx     #LAST+$24
        abx
        lda     ,x
        cmpa    #$C0
        bhs     BSNONE
        IFNE    BALL
        bra     BSOK
        ENDC
        pshs    b
        lsrb
        lsrb
        addb    #9              sprites 0-8 and the eyes sprites of the ghosts before it
        pshs    b
        clra                    A = sprites met
        ldy     #LAST
BSL2    ldb     ,y
        cmpb    #$C0
        bhs     BSL3
        subb    ,x
        addb    #12
        cmpb    #23
        bhi     BSL3
        inca
BSL3    leay    4,y
        dec     ,s
        bne     BSL2
        leas    1,s
        puls    b
        cmpa    #3
        bls     BSNONE          room on every line: the eyes sprite stays
BSOK    lda     TS
        cmpa    #BMAX
        bhs     BSNONE          no bitmap slot left: the eyes sprite stays
        inc     TS
        pshs    b
        lsrb
        lsrb
        ldy     #WY
        leay    b,y
        lda     ,x
        sta     ,y
        lda     1,x
        sta     4,y
        lda     2,x
        sta     8,y
        lda     #$C0
        sta     ,x              the eyes sprite is hidden
        puls    b
        bra     BSNXT
BSNONE  pshs    b
        lsrb
        lsrb
        ldy     #WY
        lda     #$C0
        sta     b,y
        puls    b
BSNXT   addb    #4
        cmpb    #16
        bne     BSL1
        rts

* After the table is written, in the vertical blank: move the bitmap eyes. A slot whose ghost
* no longer wants them is put back; one whose ghost moved or turned is put back and drawn at the
* new place; then wanted eyes without a slot get an empty one.
BEYES   lda     MODE
        cmpa    #$80
        lbne    BEALL           no eyes shown: put every bitmap eye back
        ldx     #SLOTS
        lda     #BMAX
        pshs    a
BEY1    lda     SG,x
        beq     BEY4
        deca
        ldy     #WY
        leay    a,y
        lda     ,y
        cmpa    #$C0
        bhs     BEY3
        cmpa    SY,x
        bne     BEY2
        lda     4,y
        cmpa    SX,x
        bne     BEY2
        lda     8,y
        cmpa    SP,x
        bne     BEY2
        lda     #$C1            unchanged
        sta     ,y
        bra     BEY4
BEY2    pshs    y
        jsr     ERASE
        puls    y
        jsr     TAKE
        bra     BEY4
BEY3    jsr     ERASE
        clr     SG,x
BEY4    leax    SLSZ,x
        dec     ,s
        bne     BEY1
        leas    1,s
        clrb                    B = ghost
BEY5    ldy     #WY
        lda     b,y
        cmpa    #$C0
        bhs     BEY8
        ldx     #SLOTS
        lda     #BMAX
BEY6    tst     SG,x
        beq     BEY7
        leax    SLSZ,x
        deca
        bne     BEY6
        bra     BEY8            no empty slot (BSEL wants at most BMAX)
BEY7    pshs    b
        incb
        stb     SG,x
        leay    -1,y
        leay    b,y             Y = this ghost's want
        jsr     TAKE
        puls    b
BEY8    incb
        cmpb    #4
        bne     BEY5
        rts

* X = slot, Y = its ghost's want: take Y, X and pattern, mark done, draw.
TAKE    lda     ,y
        sta     SY,x
        lda     4,y
        sta     SX,x
        lda     8,y
        sta     SP,x
        lda     #$C1
        sta     ,y
*       falls into DRAW

* X = slot: draw its eyes at SY, SX, SP; save what is under them.
DRAW    jsr     SETUP
        clr     SF,x
        clr     SF+1,x
        clrb                    B = entry
DRW1    pshs    b
        jsr     EMASK
        beq     DRWN
        sta     ,-s             1,s = e, 0,s = m
        jsr     EADDR
        bcs     DRWS
        pshs    d               0 hi, 1 lo, 2 m, 3 e
        stb     <$01            read the pattern byte
        adda    #$20
        sta     <$01
        nop
        nop
        lda     <$00            P
        pshs    a               0 P, 1 hi, 2 lo, 3 m, 4 e
        ldb     4,s
        leay    SU,x
        anda    3,s
        sta     b,y             under = P & m
        lda     3,s
        coma
        anda    ,s
        bne     DRNC            other pixels in the byte: its color stays
        ldd     1,s             read the color byte
        stb     <$01
        sta     <$01
        nop
        nop
        lda     <$00
        ldb     4,s
        leay    SC,x
        sta     b,y             saved
        anda    #$0F
        ora     #$F0            white ink
        pshs    a
        ldd     2,s
        stb     <$01
        ora     #$40
        sta     <$01
        puls    a
        sta     <$00
        ldb     4,s
        jsr     FLAGAT
        ora     ,y
        sta     ,y              flag: the color was changed
DRNC    lda     ,s
        ora     3,s
        sta     ,s              P | m
        ldd     1,s
        stb     <$01
        adda    #$60
        sta     <$01
        lda     ,s
        sta     <$00
        leas    3,s
DRWS    leas    1,s
DRWN    puls    b
        incb
        cmpb    #16
        bne     DRW1
        rts

* X = slot: put back what was under its eyes.
ERASE   clrb
ERS1    pshs    b
        jsr     EMASK
        beq     ERSN
        sta     ,-s             1,s = e, 0,s = m
        jsr     EADDR
        bcs     ERSS
        pshs    d               0 hi, 1 lo, 2 m, 3 e
        stb     <$01
        adda    #$20
        sta     <$01
        nop
        nop
        lda     <$00            P
        ldb     2,s
        comb
        pshs    b
        anda    ,s+             P & ~m
        ldb     3,s
        leay    SU,x
        ora     b,y             | under
        pshs    a
        ldd     1,s
        stb     <$01
        adda    #$60
        sta     <$01
        puls    a
        sta     <$00
        ldb     3,s
        jsr     FLAGAT
        anda    ,y
        beq     ERNC
        ldb     3,s
        leay    SC,x
        lda     b,y             the saved color
        pshs    a
        ldd     1,s
        stb     <$01
        ora     #$40
        sta     <$01
        puls    a
        sta     <$00
ERNC    leas    2,s
ERSS    leas    1,s
ERSN    puls    b
        incb
        cmpb    #16
        bne     ERS1
        rts

* Put back and empty every slot. Keeps all registers but CC.
BEALL   pshs    d,x,y
        ldx     #SLOTS
        lda     #BMAX
        pshs    a
BEA1    tst     SG,x
        beq     BEA2
        jsr     ERASE
        clr     SG,x
BEA2    leax    SLSZ,x
        dec     ,s
        bne     BEA1
        leas    1,s
        puls    d,x,y,pc

* Empty every slot without touching the screen (it is being redrawn).
BFORGET pshs    a,x
        ldx     #SLOTS
        lda     #BMAX
BFG1    clr     SG,x
        leax    SLSZ,x
        deca
        bne     BFG1
        puls    a,x,pc

* $9609 saves the pellets by reading them from the bitmap: the eyes go first. IRQ is masked
* meanwhile in case this runs outside the interrupt.
PSAVE   pshs    cc
        orcc    #$10
        jsr     BEALL
        puls    cc
        jmp     $9609

* B = entry: A = its mask (Z if none). Keeps B and X.
EMASK   tfr     b,a
        anda    #8
        lsra
        pshs    a
        tfr     b,a
        anda    #3
        ora     ,s+
        leay    SM,x
        lda     a,y
        rts

* B = entry: Y = its flag byte, A = its bit. Keeps B and X.
FLAGAT  pshs    b
        lsrb
        lsrb
        lsrb
        leay    SF,x
        leay    b,y
        ldb     ,s
        andb    #7
        pshs    y
        ldy     #BITS
        lda     b,y
        puls    y
        puls    b,pc

* B = entry: A = VRAM high byte (no access bits), B = low byte; C set if the byte is off the
* screen or past column 31. Keeps X.
EADDR   pshs    b
        lsrb
        lsrb
        lsrb
        addb    STC,x           column
        cmpb    #32
        bhs     EOUT
        lda     ,s
        anda    #7              rr
        pshs    b               0 column, 1 e
        tfr     a,b
        lsrb
        lsrb
        pshs    b
        adda    ,s+             rr + rr >> 2
        adda    STL,x           line
        bcs     EOUT2
        cmpa    #192
        bhs     EOUT2
        tfr     a,b
        andb    #7
        pshs    b               0 line & 7, 1 column, 2 e
        ldb     1,s
        aslb
        aslb
        aslb
        addb    ,s+             low byte
        lsra
        lsra
        lsra                    high byte
        leas    2,s
        andcc   #$FE
        rts
EOUT2   leas    1,s
EOUT    leas    1,s
        orcc    #$01
        rts

* X = slot: its first line, first column and the 8 masks, from SY, SX and SP.
SETUP   lda     SY,x
        adda    #4
        sta     STL,x
        lda     SX,x
        anda    #7
        sta     TS
        lda     SX,x
        lsra
        lsra
        lsra
        ldb     TS
        cmpb    #4
        blo     SET1
        inca                    X & 7 >= 4: the eyes start in the second window byte
SET1    sta     STC,x
        lda     SP,x
        ldy     #PATART
SET2    cmpa    ,y
        beq     SET3
        leay    3,y
        tst     ,y
        bne     SET2
        ldy     #PATART         not an eyes pattern: left
SET3    ldy     1,y
        leay    3,y             row 3
        pshs    x
        leax    SM,x
        lda     #4
        pshs    a
SET4    ldb     TS
        beq     SET0
        pshs    y
        ldy     #POW
        lda     b,y             2^(8 - s)
        puls    y
        pshs    a               0 pow, 1 count, 2 slot
        ldb     ,y              left half of the row
        mul                     A = window byte 0, B = its spill into byte 1
        pshs    d               0 W0, 1 spill, 2 pow
        lda     2,s
        ldb     16,y            right half of the row
        mul                     A = into byte 1, B = window byte 2
        ora     1,s             window byte 1
        ldb     TS
        cmpb    #4
        bhs     SETK1
        sta     4,x             column 1 = window byte 1
        lda     ,s
        sta     ,x              column 0 = window byte 0
        bra     SETN
SETK1   sta     ,x              column 0 = window byte 1
        lda     2,s
        ldb     16,y
        mul
        stb     4,x             column 1 = window byte 2
SETN    leas    3,s
        bra     SET5
SET0    lda     ,y              no shift
        sta     ,x
        lda     16,y
        sta     4,x
SET5    leax    1,x
        leay    1,y
        dec     ,s
        bne     SET4
        leas    1,s
        puls    x,pc
POW     fcb     0,$80,$40,$20,$10,$08,$04,$02

* The eyes patterns and their art (32 bytes: left column rows 0-15, then right column).
PATART  fcb     $5C
        fdb     ELEFT
        fcb     $E8
        fdb     ETAB+1+6*33
        fcb     $EC
        fdb     ETAB+1+7*33
        fcb     $F0
        fdb     ETAB+1+8*33
        fcb     0

* A = line, B = x: C set if the pixel is under a bitmap eye white; then X = slot, B = entry,
* A = the pixel's bit.
EYEPIX  pshs    d               0 line, 1 x
        ldx     #SLOTS
        lda     #BMAX
        pshs    a               0 count, 1 line, 2 x
EXP1    tst     SG,x
        beq     EXPN
        lda     1,s
        suba    STL,x           line offset 0-8
        cmpa    #8
        bhi     EXPN
        cmpa    #4
        beq     EXPN            the empty row between the eyes
        blo     EXP2
        deca                    rows 8-11: entries 4-7
EXP2    pshs    a               0 rr, 1 count, 2 line, 3 x
        ldb     3,s
        lsrb
        lsrb
        lsrb
        subb    STC,x           column 0 or 1
        cmpb    #1
        bhi     EXPN1
        aslb
        aslb
        aslb
        orb     ,s+             entry
        pshs    b
        jsr     EMASK
        puls    b
        pshs    a               0 m, 1 count, 2 line, 3 x
        lda     3,s
        anda    #7
        ldy     #BITS
        lda     a,y
        anda    ,s+
        beq     EXPN
        leas    3,s
        orcc    #$01
        rts
EXPN1   leas    1,s
EXPN    leax    SLSZ,x
        dec     ,s
        bne     EXP1
        leas    3,s
        andcc   #$FE
        rts

* $BF80: Z set if no pixel at A = line, B = x; keeps A and B (as the original).
GPIX    jsr     GORIG
        beq     GPX9
        pshs    d
        jsr     EYEPIX
        bcc     GPX8
        leay    SU,x
        anda    b,y             what is under the eye at that pixel
        puls    d,pc
GPX8    andcc   #$FB            a pixel is set
        puls    d,pc
GPX9    rts
GORIG   ldy     #$2000          the original test, returning here
        jmp     $BF84

* $BFB0: clear the pixel at A = line, B = x; keeps A and B. Under a bitmap eye the pixel is
* cleared in the saved copy; the eye stays drawn.
GCLR    pshs    d
        jsr     EYEPIX
        bcc     GCL8
        leay    SU,x
        coma
        anda    b,y
        sta     b,y
        puls    d,pc
GCL8    puls    d
        ldy     #$2000          the replaced instruction; the original clear goes on
        jmp     $BFB4
