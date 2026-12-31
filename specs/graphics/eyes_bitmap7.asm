* Version 7 (eyes_bitmap7.asm; version 6 kept for dx-build-28 and -29): BEALL masks IRQ itself.
* eyes_copy_07.asm calls it before the copy masks IRQ, so the display step could interrupt a
* put-back halfway and work on the same slots; some bytes were then flipped once instead of twice
* (runtime observation, dx-build-29: stray eye pixels from frame 20,133). Probably also version 4's
* one unexplained fault.
* Version 6: Bitmap ghost eyes, version 6: flipped (XOR), as TI-99/4A Pac-Man does (eyes_bitmap6.asm; version
* 4 kept for dx-build-26; docs/design/TI99_PACMAN_GHOST_EYES.md). Tighe, 2026-12-31: "yes try the
* XOR method for the eyes".
* TI-99/4A Pac-Man (disassembly conclusion, its >7028 and >7096) flips a 4-row eyes pattern into
* the bitmap and flips it again at the same place to erase it: no saved background, no color
* change. Here the same:
* - each slot keeps its list of bytes (VRAM address and mask); drawing and putting back are the
*   same flip of the same list;
* - colors are not changed: the eyes show in the bitmap's ink there (light yellow on maze 1, the
*   dot color), and a dot or wall pixel under an eye white shows inverted while the eye is there;
* - flips commute, so two bitmap ghosts may share pixels (version 4's overlap rule is gone);
* - Baby's pellet test ($BF80) reads a pixel under an eye inverted back; clearing a pellet there
*   ($BFB0) sets the flipped pixel, so the eye stays and putting back leaves no pellet;
* - the selection (exact per-line count) and the plan are version 4's; BMOVES slots may move per
*   frame.
* Register U is never changed (the FIRQ handler needs $6000).
WY      EQU   $623E        wanted eyes per ghost: Y ($C0 or more: none; $C1: done), then
WX      EQU   $6242        X and
WP      EQU   $6246        the eyes pattern, 4 bytes each
TS      EQU   $624A        bitmap ghosts chosen (BSEL); X & 7 (DRAW)
BUD     EQU   $624B        moves left this frame (BPLAN)
TL      EQU   $624C        first eyes line
TC      EQU   $624D        first byte column
COL     EQU   $624E        the column being drawn
MCUR    EQU   $624F        the mask being drawn
MSKS    EQU   $6250        8 masks: column 0 rows 3-6, column 1 rows 3-6
SLOTS   EQU   $62FB        BMAX slots of SLSZ bytes (2 x 53: to $6364)
SLSZ    EQU   53
SG      EQU   0            0: empty; else ghost + 1
SY      EQU   1            Y, X and pattern as drawn (SY, SX adjacent)
SX      EQU   2
SP      EQU   3
SN      EQU   4            bytes in the list
SE      EQU   5            the list, 3 bytes each: VRAM high byte, low byte, mask
COL8    EQU   $6259        DENT: the column being drawn, times 8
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
BSEL    clr     TS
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
        cmpa    #4
        beq     BSLX            crowded: no need to count further
BSL3    leay    4,y
        dec     ,s
        bne     BSL2
BSLX    leas    1,s
        puls    b
        cmpa    #3
        lbls    BSNONE          room on every line: the eyes sprite stays
BSOK    lda     TS
        cmpa    #BMAX
        lbhs    BSNONE          no bitmap slot left: the eyes sprite stays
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

* B = line, COL8, MCUR; X = slot, Y = the next list entry: record that byte and flip it.
DENT    tfr     b,a
        lsra
        lsra
        lsra                    high byte
        andb    #7
        orb     COL8            low byte
        std     ,y
        lda     MCUR
        sta     2,y
        bsr     FLIP
        leay    3,y
        inc     SN,x
        rts

* Y = a list entry: flip its mask into its VRAM byte. Keeps X and Y.
FLIP    ldd     ,y
        stb     <$01            read
        adda    #$20
        sta     <$01
        lda     2,y
        eora    <$00
        stb     <$01            write
        ldb     ,y
        addb    #$60
        stb     <$01
        sta     <$00
        rts

* X = slot: flip its list again (the eyes go, the bitmap is as before); the list is emptied.
ERASE   ldb     SN,x
        beq     ERS9
        leay    SE,x
ERS1    pshs    b
        bsr     FLIP
        leay    3,y
        puls    b
        decb
        bne     ERS1
ERS9    clr     SN,x
        rts

* Put back and empty every slot, with IRQ masked (it is also called from outside the interrupt).
* Keeps all registers.
BEALL   pshs    cc,d,x,y
        orcc    #$10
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
        puls    cc,d,x,y,pc

* $9609 saves the pellets by reading them from the bitmap: the eyes go first. IRQ is masked
* meanwhile in case this runs outside the interrupt.
PSAVE   pshs    cc
        orcc    #$10
        jsr     BEALL
        puls    cc
        jmp     $9609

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

* A = line, B = x: C set if the pixel is under a bitmap eye white (flipped); then X = slot,
* Y = its list entry, A = the pixel's bit.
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
EXP3    leay    3,y
        decb
        bne     EXP2
EXPN    leax    SLSZ,x
        dec     ,s
        bne     EXP1
        leas    5,s
        andcc   #$FE
        rts

* $BFB0: clear the pellet pixel at A = line, B = x; keeps A and B. Under a bitmap eye white the
* pixel is flipped, so clearing the pellet means setting the visible pixel: the eye stays drawn,
* and putting it back leaves no pellet.
GCLR    pshs    d
        jsr     EYEPIX
        bcc     GCL8
        pshs    a               the pixel's bit
        ldd     ,y
        stb     <$01            read
        adda    #$20
        sta     <$01
        ldb     ,s+
        orb     <$00
        lda     1,y             write
        sta     <$01
        lda     ,y
        adda    #$60
        sta     <$01
        stb     <$00
        puls    d,pc
GCL8    puls    d
        ldy     #$2000          the replaced instruction; the original clear goes on
        jmp     $BFB4

;; hook $BB28
* The pellet test guard lives in $BB28-$BB5E: the rest of the original ghost pattern selector,
* which DX's selector (hook $BB25) replaced. Nothing jumps or reads into it (disassembly
* conclusion, dx-build-25: no reference to $BB28-$BB5E outside it).
* $BF80: Z set if no pixel at A = line, B = x; keeps A and B (as the original). Under a bitmap
* eye white the pixel is flipped: it is read inverted back.
GPIX    pshs    d
        jsr     GORIG
        tfr     cc,a
        anda    #$04            Z of the visible pixel
        pshs    a
        ldd     1,s
        jsr     EYEPIX
        puls    a
        bcc     GPX3
        eora    #$04            under an eye: inverted
GPX3    eora    #$04            A = 0 if no pellet pixel
        tsta
        puls    d,pc
GORIG   ldy     #$2000          the original test, returning here
        jmp     $BF84
