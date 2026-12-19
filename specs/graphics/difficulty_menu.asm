* Difficulty menu (Tighe, 2026-12-19): after Start, "SELECT DIFFICULTY" with EASY above PRO, a
* blank text line between them, the lives indicator's little Baby as the marker, default Easy.
* Tighe chose the controls: joystick Up picks Easy and Down picks Pro, each starting the game at
* once; with neither, Easy starts after a timeout. Only the Vidiot ROMs change.
* Then (dx-build-04): "have baby in-between the two options before selecting, when you press up
* he moves up to the easy option and down he moves down to the pro option." The timeout moves
* him up to Easy too, so the choice shows.
*
* Evidence (docs/design/DX_BUILDS.md):
* - The MPU starts a game with command $F1, once per game, while no game is in progress
*   (runtime observation). The main program's dispatcher at $86AC sends commands $D6 and up
*   through the table at $865A; $F1's entry, $8690, holds $87F6, which begins the game
*   (disassembly conclusion). The menu runs in its place and then jumps to $87F6. Commands
*   the MPU sends meanwhile wait in the incoming ring, as during any long main-program step.
* - The joystick reaches the Vidiot's own inputs, $603F, in every interrupt: Up $80, Down $40
*   (runtime observation, MAME). Start does not, so it cannot confirm.
* - Text: $8CEF (A = color, X = color-table address of the first character, Y = length byte
*   then ASCII). Characters are 8 by 16 portrait pixels; letters use rows 3-12 of the cell.
* - The lives indicator draws an 8 by 8 Baby from $8ECE (after a 2-byte header at $8ECC) in
*   color $0A through $E010 ($8929-$8950). The menu draws those 8 bytes itself, 4 pixels lower
*   across two cells, so the Baby is centred on the letters; the picture is the same.
* Placement (VRAM address = row block / 8 * $800 + row block % 8 * $100 + column * 8; a row
* block is 8 portrait pixels across, counted from the right; a column is 8 pixels down):
*   heading  portrait x 24-159, letters on y 91-100   $1458   color 6 (as HIGH SCORE)
*   EASY     x 80-111, y 123-132                       $0D78   color 15
*   PRO      x 80-103, y 155-164                       $0D98   color 15
*   marker   x 64-71, y 140-147 (between, at first) $0F88; 124-131 (Easy) $0F78;
*            156-163 (Pro) $0F98; color $0A

MTEXT    EQU   $8CEF
* WRITE ($BC66) is defined by eyes_returning.asm.
LIVESPIC EQU   $8ECE   the lives indicator's 8 bytes (after its header 01 01 at $8ECC)
JOY      EQU   $603F
FRAMES   EQU   $6002   counted once per video interrupt
MLAST    EQU   $62D9   the menu's last frame count
MWAIT    EQU   $62DA   frames left (2 bytes)
MTIME    EQU   600     about 10 seconds, then Easy
MSHOW    EQU   30      the marker shows the choice this long before the game starts

;; hook $8690
        fdb     MENU            was $87F6 (command $F1: a game begins)
;; code

MENU    pshs    cc,a,b,x,y
        andcc   #$EF            the frame count needs the interrupt (restored at the end)
        lda     #$D0            no sprites: the table ends at sprite 0
        clrb
        jsr     WRITE
        jsr     MCLEAR
        lda     #6
        ldx     #$1458
        ldy     #SHEAD
        jsr     MTEXT
        lda     #15
        ldx     #$0D78
        ldy     #SEASY
        jsr     MTEXT
        lda     #15
        ldx     #$0D98
        ldy     #SPRO
        jsr     MTEXT
        clr     DIFF            Easy until Pro is chosen
        ldx     #$0F88          the marker between the two
        lda     #$A1
        jsr     MARK
        ldd     #MTIME
        std     MWAIT
        lda     FRAMES
        sta     MLAST
MN1     bsr     MFRAME          first the stick must be let go (it may be held from before)
        beq     MUP
        lda     JOY
        anda    #$C0
        bne     MN1
MN2     bsr     MFRAME          then Up or Down
        beq     MUP             time up: Easy
        lda     JOY
        bita    #$80
        bne     MUP
        bita    #$40
        beq     MN2
        lda     #1              Pro: the marker moves down to PRO
        sta     DIFF
        ldy     #$0F98
        bra     MMOVE
MUP     ldy     #$0F78          Easy: the marker moves up to EASY
MMOVE   pshs    y               (MARK uses Y)
        ldx     #$0F88
        clra
        jsr     MARK
        puls    x
        lda     #$A1
        jsr     MARK
        ldd     #MSHOW
        std     MWAIT
MN3     bsr     MFRAME
        bne     MN3
MDONE   puls    cc,a,b,x,y
        jmp     $87F6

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
SPRO    fcb     3
        fcc     "PRO"
