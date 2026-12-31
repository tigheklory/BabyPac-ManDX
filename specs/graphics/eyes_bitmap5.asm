* Version 5 (eyes_bitmap5.asm; version 4 kept for dx-build-26). Tighe, 2026-12-31: "if you take the
* maze and slice it into columns you just need to look in those columns to see if there are
* multiple ghosts as your check. the fruit and column being a special case because then if the
* fruit is lit and baby is in the same column as a ghost you would need background eyes."
* On the portrait screen the VDP's lines are columns. BSEL now counts the shown sprites per strip
* of 8 lines (BINS: 26 strips; a 16-line sprite at Y covers lines Y+1 to Y+16, so strips
* (Y+1)/8 to (Y+16)/8). A ghost's eyes lines Y+4 to Y+12 lie in strips (Y+4)/8 and (Y+12)/8.
* Its eyes sprite stays if neither strip already holds four sprites (its own body counts; the
* fruit's layers count one each), and is then counted too. A strip is coarser than a line, so
* the test can send eyes to the bitmap that would have fit; it never keeps an eyes sprite that
* would be fifth on a line. DENT is shorter (column * 8 kept in COL8, the pattern byte in TMPP).
* Version 4 (eyes_bitmap4.asm; version 3 kept for dx-build-25), from runtime observations on
* dx-build-25:
* - energizers blink by color only (the game rewrites the color byte, $1F and $11); putting back
*   a whole saved color byte undid a blink. Only the ink (high) nibble is changed and put back;
*   the game's background nibble is kept.
* - two bitmap ghosts whose eyes share pixels left stale pixels when one was put back under the
*   other. BSEL now keeps a ghost's eyes a sprite if they could share pixels with the eyes of a
*   ghost already chosen (Y within 10 and X within 6; eye pixels lie in pattern rows 3-11 and
*   columns 4-8).
* Version 3 (eyes_bitmap3.asm; version 2 kept for dx-build-24): DRAW handles both eyes of a
* row in one pass (8 loop steps instead of 16), and BSEL stops counting at four sprites.
* Version 2: Bitmap ghost eyes, version 2 (faster), an experiment (docs/design/TI99_PACMAN_GHOST_EYES.md),
* used with eyes_hybrid.asm. eyes_bitmap.asm (version 1, dx-build-23) is kept: it took about
* 9,000 cycles per moving ghost and overran the video interrupt (runtime observation).
* Tighe, 2026-12-30: "yes go ahead with the faster version".
*
* As before: the eyes white is drawn into the bitmap under the holes of the ghost body; what is
* under it is saved and put back; Tighe's color rule (a byte whose only set pixels are the eyes
* gets white ink; a byte that also holds a dot, wall or energizer pixel keeps its color).
* Changes:
* - each slot keeps the list of bytes it changed (VRAM address, mask, the pixels under the
*   eyes, the color before), so putting back is one short loop, and drawing works out each
*   byte once;
* - at most BMOVES bitmap ghosts move per frame (BPLAN, at the end of BSEL). A ghost that has to
*   wait keeps its eyes, and its body is shown at the same place for that frame, so the body and
*   its eyes always match when the frame starts;
* - the pellet test guard first checks whether the pixel is near a bitmap eye at all.
*
* Eye art: Tighe's eyes patterns ($5C left from ELEFT, $E8 right, $EC down, $F0 up from ETAB).
* Both eyes have the same four native rows (rows 3-6 and 8-11; unit test), in pattern columns
* 4-8: one or two byte columns.
*
* Guards (as version 1): $BF80/$BFB0 (Baby's pellet test and clear) answer for what is under
* an eye; $9609 (pellet save) runs with the eyes put back; screen changes forget them
* (eyes_copy_06.asm). Register U is never changed (the FIRQ handler needs $6000).
WY      EQU   $623E        wanted eyes per ghost: Y ($C0 or more: none; $C1: done), then
WX      EQU   $6242        X and
WP      EQU   $6246        the eyes pattern, 4 bytes each
TS      EQU   $624A        bitmap ghosts chosen (BSEL); X & 7 (DRAW)
BUD     EQU   $624B        moves left this frame (BPLAN)
TL      EQU   $624C        first eyes line
TC      EQU   $624D        first byte column
MCUR    EQU   $624F        the mask being drawn
MSKS    EQU   $6250        8 masks: column 0 rows 3-6, column 1 rows 3-6
TMPP    EQU   $6258        DENT: the pattern byte read
COL8    EQU   $6259        DENT: the column being drawn, times 8
BINS    EQU   $63A5        26 strip counts (BSEL), after the slots
NBINS   EQU   26
SLOTS   EQU   $62FB        BMAX slots of SLSZ bytes (2 x 85: to $63A4)
SLSZ    EQU   85
SG      EQU   0            0: empty; else ghost + 1
SY      EQU   1            Y, X and pattern as drawn (SY, SX adjacent)
SX      EQU   2
SP      EQU   3
SN      EQU   4            bytes in the list
SE      EQU   5            the list, 5 bytes each: high byte (bit 7: color changed), low byte,
*                          mask, pixels under the eyes, color before
BITS    EQU   $BFA8        $80, $40 ... $01 (original table)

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

* COMPOSE ends here (eyes_hybrid.asm). As version 1: for each ghost whose eyes sprite is shown,
* count the shown sprites in front of it (sprites 0-8 and the eyes sprites of the ghosts before
* it; its own body counts) that meet its eyes lines (a sprite at Y covers lines Y+1 to Y+16; the
* eyes lines are Y'+4 to Y'+12: they meet when Y - Y' is -12 to 11). Three or fewer: the eyes
* stay a sprite. More: into the bitmap while there is room (BMAX); the eyes sprite is hidden.
BSEL    ldx     #BINS           empty the strip counts
        ldb     #NBINS
BSC     clr     ,x+
        decb
        bne     BSC
        ldx     #LAST           sprites 0-8 (bodies, Baby, fruit) into their strips
        ldb     #9
BSA     lda     ,x
        jsr     BADD
        leax    4,x
        decb
        bne     BSA
        clr     TS
        clrb                    B = ghost * 4
BSL1    ldx     #LAST+$24
        abx
        lda     ,x
        cmpa    #$C0
        lbhs    BSNONE
        IFNE    BALL
        bra     BSOK
        ENDC
        pshs    b
        ldy     #BINS
        adda    #4              the strips of the eyes lines
        lsra
        lsra
        lsra
        ldb     a,y
        cmpb    #3
        bhi     BSCR
        lda     ,x
        adda    #12
        lsra
        lsra
        lsra
        ldb     a,y
        cmpb    #3
        bhi     BSCR
        lda     ,x              room: the eyes sprite stays, and counts
        puls    b
        jsr     BADD
        lbra    BSNONE
BSCR    puls    b
BSOK    lda     TS
        cmpa    #BMAX
        lbhs    BSNONE          no bitmap slot left: the eyes sprite stays
        pshs    b               a ghost chosen before: could the eyes share pixels?
        ldy     #WY
BSO1    cmpy    #WY+4
        bhs     BSO3
        lda     ,y
        cmpa    #$C0
        bhs     BSO2
        suba    ,x
        adda    #10
        cmpa    #20
        bhi     BSO2
        lda     4,y
        suba    1,x
        adda    #6
        cmpa    #12
        bhi     BSO2
        puls    b
        lbra    BSNONE          they could: this ghost's eyes stay a sprite
BSO2    leay    1,y
        bra     BSO1
BSO3    puls    b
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
        lbne    BSL1
        bra     BPLAN
*       falls into BPLAN

* At most BMOVES slots are drawn this frame (a new place, a new direction or new eyes); slots
* are taken in turn, starting with slot ($6002 & 1). A slot that has to wait keeps its eyes,
* and its ghost's body in LAST goes to the same place. New eyes that have to wait stay a
* sprite this frame. Putting eyes back costs little and is always done.
BPLAN   lda     #BMOVES
        sta     BUD
        ldx     #SLOTS
        lda     $6002
        anda    #1
        beq     BPL0
        leax    SLSZ,x
BPL0    lda     #BMAX
        pshs    a
BPL1    lda     SG,x
        beq     BPL5
        deca                    A = ghost
        ldy     #WY
        leay    a,y
        ldb     ,y
        cmpb    #$C0
        bhs     BPL5            no longer wanted: put back
        cmpb    SY,x
        bne     BPL2
        ldb     4,y
        cmpb    SX,x
        bne     BPL2
        ldb     8,y
        cmpb    SP,x
        beq     BPL5            unchanged
BPL2    tst     BUD
        beq     BPL3
        dec     BUD             this slot is drawn now
        bra     BPL5
BPL3    pshs    a               wait: the eyes stay, the body goes there too
        ldd     SY,x
        sta     ,y
        stb     4,y
        lda     SP,x
        sta     8,y
        lda     ,s
        asla
        asla
        ldy     #LAST
        leay    a,y
        ldd     SY,x
        std     ,y              the body's Y and X in LAST
        leas    1,s
BPL5    leax    SLSZ,x
        cmpx    #SLOTS+BMAX*SLSZ
        blo     BPL6
        ldx     #SLOTS
BPL6    dec     ,s
        bne     BPL1
        leas    1,s
        clrb                    new eyes: B = ghost
BPL7    ldy     #WY
        lda     b,y
        cmpa    #$C0
        bhs     BPL9
        ldx     #SLOTS
        lda     #BMAX
BPL8    pshs    a
        tfr     b,a
        inca
        cmpa    SG,x
        puls    a
        beq     BPL9            it has a slot
        leax    SLSZ,x
        deca
        bne     BPL8
        tst     BUD
        beq     BPLS
        dec     BUD             new eyes are drawn this frame
        bra     BPL9
BPLS    pshs    b               no move left: its eyes sprite is shown this frame
        leay    b,y
        lda     ,y
        ldx     #LAST+$24
        aslb
        aslb
        abx
        sta     ,x
        lda     #$C0
        sta     ,y
        puls    b
BPL9    incb
        cmpb    #4
        bne     BPL7
        rts

* After the table is written, in the vertical blank: carry out the plan. A slot whose ghost no
* longer wants eyes is put back; one whose want changed is put back and drawn again; wanted eyes
* without a slot get an empty one.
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

* X = slot: draw its eyes at SY, SX, SP and build its list.
DRAW    lda     SY,x
        adda    #4
        sta     TL
        lda     SX,x
        anda    #7
        sta     TS
        lda     SX,x
        lsra
        lsra
        lsra
        ldb     TS
        cmpb    #4
        blo     DRA1
        inca                    X & 7 >= 4: the eyes start in the second window byte
DRA1    sta     TC
        jsr     MASKS
        clr     SN,x
        leay    SE,x            Y = the list
        clr     ,-s             0,s = j
DRJ     lda     TC
        adda    ,s
        cmpa    #32
        bhs     DRJN
        asla
        asla
        asla
        sta     COL8
        clr     ,-s             0,s = k (row), 1,s = j
DRK     ldb     1,s
        aslb
        aslb
        addb    ,s              j * 4 + k
        pshs    x
        ldx     #MSKS
        lda     b,x
        puls    x
        beq     DRKN
        sta     MCUR
        ldb     TL              first eye: line TL + k
        addb    ,s
        bcs     DRKN
        cmpb    #192
        bhs     DRKN
        pshs    b
        jsr     DENT
        puls    b
        addb    #5              second eye: five lines further
        bcs     DRKN
        cmpb    #192
        bhs     DRKN
        jsr     DENT
DRKN    inc     ,s
        lda     ,s
        cmpa    #4
        blo     DRK
        leas    1,s
DRJN    inc     ,s
        lda     ,s
        cmpa    #2
        blo     DRJ
        leas    1,s
        rts

* B = line, COL, MCUR; X = slot, Y = the next list entry: draw that byte and record it.
DENT    tfr     b,a
        lsra
        lsra
        lsra                    high byte
        andb    #7
        orb     COL8            low byte
        std     ,y
        stb     <$01            read the pattern byte
        adda    #$20
        sta     <$01
        lda     MCUR
        sta     2,y
        ldb     <$00            P
        stb     TMPP
        andb    MCUR
        stb     3,y             under = P & m
        coma
        anda    TMPP            P & ~m
        bne     DEN2            other pixels in the byte: its color stays
        ldd     ,y              read the color byte
        stb     <$01
        sta     <$01
        nop
        nop
        lda     <$00
        sta     4,y             saved
        anda    #$0F
        ora     #$F0            white ink
        stb     <$01
        ldb     ,y
        orb     #$40
        stb     <$01
        sta     <$00
        lda     ,y
        ora     #$80
        sta     ,y              the color was changed
DEN2    lda     TMPP
        ora     MCUR            P | m
        ldb     1,y
        stb     <$01
        ldb     ,y
        andb    #$7F
        addb    #$60
        stb     <$01
        sta     <$00
        leay    5,y
        inc     SN,x
        rts

* X = slot: put back every byte in its list; the list is emptied.
ERASE   ldb     SN,x
        beq     ERS9
        leay    SE,x
ERS1    pshs    b
        ldd     ,y              A = high byte and flag, B = low byte
        stb     <$01
        anda    #$7F
        adda    #$20
        sta     <$01
        lda     2,y
        coma
        anda    <$00            P & ~m
        ora     3,y             | under
        stb     <$01
        ldb     ,y
        andb    #$7F
        addb    #$60
        stb     <$01
        sta     <$00
        tst     ,y
        bpl     ERS2
        ldd     ,y              the ink before; the game's background nibble stays
        stb     <$01
        anda    #$7F
        sta     <$01
        lda     4,y
        anda    #$F0
        pshs    a
        lda     <$00
        anda    #$0F
        ora     ,s+
        ldb     1,y
        stb     <$01
        ldb     ,y
        andb    #$7F
        orb     #$40
        stb     <$01
        sta     <$00
ERS2    leay    5,y
        puls    b
        decb
        bne     ERS1
ERS9    clr     SN,x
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

* MSKS from slot X's pattern and TS (X & 7): rows 3-6 of the art, shifted by MUL. Keeps X.
MASKS   lda     SP,x
        ldy     #PATART
MSK2    cmpa    ,y
        beq     MSK3
        leay    3,y
        tst     ,y
        bne     MSK2
        ldy     #PATART         not an eyes pattern: left
MSK3    ldy     1,y
        leay    3,y             row 3
        pshs    x
        ldx     #MSKS
        lda     #4
        pshs    a
MSK4    ldb     TS
        beq     MSK0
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
        pshs    b               0 W2, 1 W0, 2 spill, 3 pow
        ldb     TS
        cmpb    #4
        bhs     MSKK1
        sta     4,x             column 1 = window byte 1
        lda     1,s
        sta     ,x              column 0 = window byte 0
        bra     MSKN
MSKK1   sta     ,x              column 0 = window byte 1
        lda     ,s
        sta     4,x             column 1 = window byte 2
MSKN    leas    4,s
        bra     MSK5
MSK0    lda     ,y              no shift
        sta     ,x
        lda     16,y
        sta     4,x
MSK5    leax    1,x
        leay    1,y
        dec     ,s
        bne     MSK4
        leas    1,s
        puls    x,pc
* A = line, B = x: C set if the pixel is under a bitmap eye white; then X = slot, Y = its list
* entry, A = the pixel's bit.
EYEPIX  pshs    d               0 line, 1 x
        tfr     a,b
        andb    #7
        pshs    b
        ldb     2,s
        andb    #$F8
        addb    ,s+             low byte
        lsra
        lsra
        lsra                    high byte
        pshs    d               0 high, 1 low, 2 line, 3 x
        ldx     #SLOTS
        lda     #BMAX
        pshs    a               0 count, 1 high, 2 low, 3 line, 4 x
EXP1    ldb     SN,x
        beq     EXPN
        lda     3,s
        suba    SY,x
        suba    #4
        cmpa    #8
        bhi     EXPN            not on this slot's eyes lines
        leay    SE,x
EXP2    lda     ,y
        anda    #$7F
        cmpa    1,s
        bne     EXP3
        lda     1,y
        cmpa    2,s
        bne     EXP3
        lda     4,s             the same byte: is the pixel an eye pixel?
        anda    #7
        pshs    y
        ldy     #BITS
        lda     a,y
        puls    y
        anda    2,y
        beq     EXPN
        leas    5,s
        orcc    #$01
        rts
EXP3    leay    5,y
        decb
        bne     EXP2
EXPN    leax    SLSZ,x
        dec     ,s
        bne     EXP1
        leas    5,s
        andcc   #$FE
        rts

;; hook $BB28
* The pellet test guards live in $BB28-$BB5E: the rest of the original ghost pattern selector,
* which DX's selector (hook $BB25) replaced. Nothing jumps or reads into it (disassembly
* conclusion, dx-build-25: no reference to $BB28-$BB5E outside it). 51 of its 55 bytes.
* $BF80: Z set if no pixel at A = line, B = x; keeps A and B (as the original).
GPIX    jsr     GORIG
        beq     GPX9
        pshs    d
        jsr     EYEPIX
        bcc     GPX8
        anda    3,y             what is under the eye at that pixel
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
        coma
        anda    3,y
        sta     3,y
        puls    d,pc
GCL8    puls    d
        ldy     #$2000          the replaced instruction; the original clear goes on
        jmp     $BFB4
;; hook $9FEA
* $9FEA-$9FFF, $BFED-$BFFF and $E346-$E372 are $FF fill at the ends of U9 and U10 and before
* maze 3's color slots, never read (0034 build's reserve list; no reference to them in
* dx-build-22: disassembly conclusion). The free area is full, so these hold small pieces.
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

;; hook $BFED
* $9609 saves the pellets by reading them from the bitmap: the eyes go first. IRQ is masked
* meanwhile in case this runs outside the interrupt.
PSAVE   pshs    cc
        orcc    #$10
        jsr     BEALL
        puls    cc
        jmp     $9609

;; hook $E346
* A = a sprite's Y: count it in the strips of its lines (none if Y >= $C0). Keeps B and X.
BADD    cmpa    #$C0
        bhs     BAD9
        pshs    b,y
        tfr     a,b
        addb    #16
        lsrb
        lsrb
        lsrb                    last strip
        inca
        lsra
        lsra
        lsra                    first strip
        ldy     #BINS
BAD1    inc     a,y
        inca
        pshs    b
        cmpa    ,s+
        bls     BAD1
        puls    b,y
BAD9    rts

