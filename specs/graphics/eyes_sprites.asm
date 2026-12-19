* Directional ghost eyes step 6, an experiment (Tighe, 2026-12-19; docs/design/DIRECTIONAL_GHOST_EYES.md):
* each ghost showing a body gets a second sprite for its eyes, so body and eyes are on screen
* in every frame. Sprite order, which is also the TMS9928A's priority and the order in which
* sprites drop out past four on a line (vertical strips on the installed monitor):
*   0-3 ghost bodies (Tighe's bodies without eyes, own colors), 4 Baby, 5-8 fruit,
*   9-12 eyes (white, for ghosts 0-3), 13 the end of the table.
* Frightened ghosts, returning eyes and scores show as in step 4, with no eyes sprite. Assembled
* after eyes_copy_05.asm (LOADED) and eyes_returning.asm (step 4, unchanged), which still choose
* each ghost's logical pattern and color; it replaces step 5's eyes_flicker.asm (kept for
* build 10).
*
* Runtime observations (build 07 in MAME, 30,000 frames with the automatic player): in a game
* the program writes only sprites 0-9, through WRITE ($BC66) and, directly, the 40-byte block
* copy at $9491 (sprites 0-9; sprite 9 is always the end of the table, Y = $D0) and the fruit's
* colors at $81ED, $824E, $8259; it reads back sprites 0-5, through READ; it ends the table at
* sprite 4 or 5 at times (Y = $D0) to hide Baby or the fruit. Out of a game it uses up to
* sprite 31.
* So, as step 5 did for the ghosts' patterns, during a game sprites 0-13 (table offsets $00-$37)
* live in SHAD: the game reads and writes them there. At the start of each interrupt, in the
* vertical blank, the display step adopts bytes written directly (sprites 0-9: the table no
* longer holds what it last wrote), builds the table from SHAD and writes all 56 bytes. Every
* sprite reaches the screen one frame later than in step 4, all together. An end of the table
* the game puts at sprite 0-8 becomes Y = $C0 (below the screen) for that sprite and the rest
* up to 8, so the eyes after them stay visible; so does any of sprites 4-8 with color 0
* (invisible), which the chip would still count toward four on a line.
*
* RAM, in the area found unused (eyes_returning.asm); the power-on RAM test clears it.
FLAG     EQU   $6260   nonzero: in a game, SHAD is in use (step 5's address)
LOADED   EQU   $6261   nonzero: Tighe's patterns are in the borrowed slots (eyes_copy_05.asm)
SHAD     EQU   $6262   the game's sprites 0-13, by table offset (56 bytes)
LAST     EQU   $629A   what the display step last wrote (56 bytes); equals the table
MODE     EQU   $62D2   $80: eyes sprites; $40: slots not loaded yet; 0: as they are
REGION   EQU   $38     sprites 0-13
ADOPTED  EQU   $28     sprites 0-9: the ones the game writes
DELTA    EQU   SHAD-LAST
L        EQU   LAST-SHAD
* Register U is not used: the FIRQ handler ($A01F-$A03C) stores through ,U and assumes U = $6000
* (disassembly conclusion; runtime observation, build 12: it wrote into LAST when the display
* step had U pointing there).

;; hook $A03D
        jmp     FENTRY          was LDA <$01 / LDA #$C2 (interrupt handler's first instructions)
        nop
;; hook $BC5B
        jmp     FREAD           was STA <$01 / LDA #$1B (READ)
        nop
;; hook $BC66
        jmp     FWRITE          was STB <$01 / LDB #$5B (WRITE)
        nop
;; code

* READ: A = table offset; returns the byte in A, keeps B, X, Y, U; N and Z follow A as after
* the original LDA <$00. While SHAD is in use, sprites 0-13 come from it.
FREAD   tst     FLAG
        beq     FRD1
        cmpa    #REGION
        bhs     FRD1
        pshs    x
        ldx     #SHAD
        lda     a,x
        puls    x,pc
FRD1    sta     <$01            the replaced instructions; the rest of READ at $BC5F
        lda     #$1B
        jmp     $BC5F

* WRITE: A = byte, B = table offset; B is destroyed, as before. While SHAD is in use, sprites
* 0-13 go only to it (the display step shows them).
* The VDP write address is still left at the next table byte, as the original leaves it: the
* fruit code stores the color that follows a pattern straight to the port (STA <$00 at $81ED,
* $824E and $8259, after WRITE with B = $16 or $1A; disassembly conclusion). That store then
* lands in the table, where ADOPT takes it. Build 13 skipped this, so the store went to
* whatever address the VDP held: the fruit kept color 0 (never shown) and a bitmap byte
* changed (Tighe saw a bar near the lower right energizer; runtime observation).
FWRITE  tst     FLAG
        beq     FWR1
        cmpb    #REGION
        bhs     FWR1
        pshs    x
        ldx     #SHAD
        sta     b,x
        puls    x
        incb                    the address after this byte, write mode (B = $5B on return,
        stb     <$01            as before)
        ldb     #$5B
        stb     <$01
        tsta                    N and Z as after the original STA <$00
        rts
FWR1    stb     <$01            the replaced instructions; the rest of WRITE at $BC6A
        ldb     #$5B
        jmp     $BC6A

* Interrupt entry: the replaced status read, the display step, then the handler at $A041.
* Registers other than A (which the handler loads next) are kept.
FENTRY  lda     <$01            the replaced VDP status read
        tst     $602B           bit 7: a game is in progress
        bmi     FEGAME
        tst     FLAG
        beq     FEOUT
        clr     FLAG            after a game: the game's sprites once, as they are
        clra
        bra     FESTEP
FEGAME  pshs    b,x
        tst     FLAG
        bne     FEG1
        jsr     CAPTURE         a game's first interrupt: SHAD and LAST from the table
        lda     #1
        sta     FLAG
FEG1    puls    b,x
        lda     #$40
        tst     LOADED
        beq     FESTEP
        lda     #$80
FESTEP  sta     MODE
        pshs    b,x,y
        jsr     ADOPT
        jsr     COMPOSE
        jsr     PUTALL
        puls    b,x,y
FEOUT   lda     #$C2            the replaced instruction; the handler goes on at $A041
        jmp     $A041

* The table's sprites 0-13 -> SHAD and LAST.
CAPTURE clra
        sta     <$01            READ's own steps, then the table in order
        lda     #$1B
        sta     <$01
        nop
        nop
        ldx     #LAST
        ldb     #REGION
CAP1    lda     <$00
        sta     ,x+
        sta     DELTA-1,x
        decb
        bne     CAP1
        rts

* Sprites 0-9: a byte the table holds that the step did not write was written directly; SHAD
* and LAST take it.
ADOPT   clra
        sta     <$01
        lda     #$1B
        sta     <$01
        nop
        nop
        ldx     #LAST
        ldb     #ADOPTED
ADP1    lda     <$00
        cmpa    ,x+
        bne     ADP3
ADP2    decb
        bne     ADP1
        rts
ADP3    sta     -1,x
        sta     DELTA-1,x
        bra     ADP2

* LAST <- what the screen shows, from SHAD and MODE.
COMPOSE ldx     #LAST
        ldy     #REGION/2
CMP1    ldd     DELTA,x         first the game's sprites as they are
        std     ,x++
        leay    -1,y
        bne     CMP1
        tst     MODE
        lbeq    CMRTS
        ldx     #SHAD           an end of the table at sprite 0-8: that sprite and the rest
        clrb                    up to 8 go below the screen instead
CMS1    lda     b,x
        cmpa    #$D0
        beq     CMH0
        addb    #4
        cmpb    #$24
        bne     CMS1
        bra     CMGH
CMH0    ldx     #LAST
        lda     #$C0
CMH1    sta     b,x
        addb    #4
        cmpb    #$24
        bne     CMH1
CMGH    ldx     #SHAD+$13       sprites 4-8 with color 0 (invisible) go below the screen too:
        ldb     #5              the chip counts them toward four on a line, so the fruit
CMC1    lda     ,x              waiting invisible would hide the eyes in its strip
        anda    #$0F
        bne     CMC2
        lda     #$C0
        sta     L-3,x           that sprite's Y in LAST
CMC2    leax    4,x
        decb
        bne     CMC1
        clrb                    B = ghost's table offset 0, 4, 8, C
CMG1    ldx     #SHAD
        abx                     X = the ghost in SHAD; L,X the same in LAST
        lda     2,x             the logical pattern
        tst     MODE
        bmi     CMEYES
        ldy     #STAB           slots not loaded yet: original patterns, no eyes sprite
CMST    tst     ,y
        beq     CMHIDE
        cmpa    ,y++
        bne     CMST
        lda     -1,y
        sta     L+2,x
        bra     CMHIDE
CMEYES  ldy     #FTAB
CME2    tst     ,y
        beq     CMHIDE          not a body: no eyes sprite
        cmpa    ,y
        beq     CME3
        leay    3,y
        bra     CME2
CME3    ldb     3,x             an invisible body (color 0) gets no eyes
        andb    #$0F
        beq     CMHIDE
        lda     2,y             the body without eyes, same wiggle frame
        sta     L+2,x
        ldd     L,x             the eyes sprite: where the body is shown
        std     L+$24,x
        lda     1,y             the eyes for the body's direction
        ldb     #$0F            white
        std     L+$26,x
        tfr     x,d
        subd    #SHAD
        bra     CMNEXT
CMHIDE  lda     #$C0
        sta     L+$24,x
        tfr     x,d
        subd    #SHAD
CMNEXT  addb    #4
        cmpb    #$10
        bne     CMG1
        lda     #$D0            the end of the table after the eyes
        sta     LAST+$34
CMRTS   rts

* LAST -> the table's sprites 0-13, in one run.
PUTALL  clra
        sta     <$01            WRITE's own steps
        lda     #$5B
        sta     <$01
        ldx     #LAST
        ldb     #REGION
PUT1    lda     ,x+
        sta     <$00
        decb
        bne     PUT1
        rts

* Step 4's body patterns (logical), the eyes for their direction and Tighe's body without eyes
* of the same wiggle frame: left $54/$58, right $D0/$D4, down $D8/$DC, up $E0/$E4. Ended by 0.
FTAB    fcb     $54,$5C,$D0,$58,$5C,$D4,$D0,$E8,$D0,$D4,$E8,$D4
        fcb     $D8,$EC,$D0,$DC,$EC,$D4,$E0,$F0,$D0,$E4,$F0,$D4,0
* Before the game's first table copy the borrowed slots hold title art: bodies show the original
* left bodies of the same wiggle frame, eyes the original eyes $5C (step 5). Ended by 0.
STAB    fcb     $D0,$54,$D8,$54,$E0,$54,$D4,$58,$DC,$58,$E4,$58,$E8,$5C,$EC,$5C,$F0,$5C,0
