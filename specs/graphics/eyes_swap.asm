* Directional ghost eyes step 7, an experiment (Tighe, 2026-12-19; docs/design/DIRECTIONAL_GHOST_EYES.md):
* step 6 (eyes_sprites.asm, kept for build 14) with the eyes trading priority when a strip is
* crowded. Tighe: "when there are more than 4 sprites vertically (scanline) the eyes swap
* priority so they flicker."
* Two orders of the table (lower number: drawn on top, and kept when more than four share a
* line; TMS9928A data sheet):
*   even  0-3 ghost bodies, 4 Baby, 5-8 fruit, 9-12 eyes, 13 end  (step 6's order)
*   swap  0-3 eyes, 4 Baby, 5-8 fruit, 9-12 ghost bodies, 13 end
* After each table write the step checks the even order: if any eyes sprite shares its lines
* with four or more sprites before it, the next frame is crowded. A crowded frame uses the swap
* order when the frame counter ($6002) is odd, so on a crowded strip the eyes and the bodies
* take turns being dropped instead of the eyes always losing. Uncrowded frames use the even
* order, as step 6.
* The check counts the sprites before each eyes sprite whose 16 lines overlap its lines at
* all; that can call a frame crowded when no line actually holds five. Then the swap order
* drops nothing either, and only where different sprites overlap does the drawing order
* alternate. An eyes sprite over its own body changes nothing: in Tighe's art the eye whites
* lie only in the body's holes (0 overlapping pixels for every body frame and eyes pattern;
* build 14's patterns).
* Baby (4) and the fruit (5-8) keep their places in both orders. Baby is dropped in the swap
* order only with four eyes sprites, so four ghosts, on its line: as in the even order.
*
* The table no longer always matches SHAD's order, so direct writes are handled where they
* happen instead of by comparing the table with what the step wrote:
* - the 40-byte copy ($948A-$949E, from $6108) and the 4-byte write of sprite 0 ($981C-$982C,
*   from $98F9: Baby at the center) go to SHAD while it is in use (hooks below);
* - the fruit's direct color stores ($81ED, $824E, $8259) follow WRITE and land in sprites 5-8,
*   which are the fruit in both orders; ADOPT takes them from sprites 4-8 only.
* Disassembly conclusion: only $948A and $981C load a sprite-table write address
* ($5Bxx) themselves; addresses computed at run time are not excluded by that search, so the
* MAME checker also counts direct writes to sprites 0-13 from any other code (runtime
* observation, build 14, 40,000 frames: $949B 10 copies, $9829 once, the fruit stores, nothing
* else).
*
* Step 6 (below, unchanged where not noted):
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
CROWD    EQU   $62D3   nonzero: the last table written had an eyes sprite crowded (even order)
ORDER    EQU   $62D4   nonzero: the table was last written in the swap order
TMPV     EQU   $62D5   the crowding check's eyes position
TMPC     EQU   $62D6   and its count
TMPX     EQU   $62D7   and the eyes sprite's place in LAST (2 bytes)
REGION   EQU   $38     sprites 0-13
ADOPTED  EQU   $14     sprites 4-8 (from offset $10): where direct stores can still land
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
;; hook $948F
        jmp     BCOPY           was STB <$01 / STA <$01 / LEAX $0108,U (the 40-byte table copy)
        nop
        nop
        nop
        nop
        nop
;; hook $9821
        jmp     B4COPY          was STB <$01 / STA <$01 (the 4-byte write of sprite 0)
        nop
;; code

* The 40-byte copy: IRQ is masked, A:B = $5B00. While SHAD is in use, $6108-$612F go to SHAD's
* sprites 0-9; X, A and B end as the original loop leaves them ($6130, the last byte, 0).
BCOPY   tst     FLAG
        bne     BCP1
        stb     <$01            the replaced instructions; the loop goes on at $9497
        sta     <$01
        leax    $0108,u
        jmp     $9497
BCP1    ldx     #$6108
        ldb     #$28
BCP2    lda     ,x+
        sta     SHAD-$6108-1,x
        decb
        bne     BCP2
        jmp     $94A0

* The 4-byte write of sprite 0: IRQ is masked, X = the 4 bytes, A:B = $5B00. While SHAD is in
* use they go to SHAD's sprite 0; X, A and B end as the original loop leaves them.
B4COPY  tst     FLAG
        bne     B4C1
        stb     <$01            the replaced instructions; the loop goes on at $9825
        sta     <$01
        jmp     $9825
B4C1    pshs    y
        ldy     #SHAD
        ldb     #4
B4C2    lda     ,x+
        sta     ,y+
        decb
        bne     B4C2
        puls    y
        jmp     $982E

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
        clr     ORDER           the swap order: eyes sprites, crowded last time, odd frame
        tst     MODE
        bpl     FES1
        tst     CROWD
        beq     FES1
        lda     $6002
        anda    #1
        sta     ORDER
FES1    jsr     PUTALL
        jsr     CROWDCK         after the write, outside the time that matters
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

* Sprites 4-8 (Baby and the fruit, the same places in both orders): a byte the table holds
* that the step did not write was written directly; SHAD and LAST take it.
ADOPT   lda     #$10
        sta     <$01
        lda     #$1B
        sta     <$01
        nop
        nop
        ldx     #LAST+$10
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

* LAST -> the table's sprites 0-13: in one run, or in the swap order (eyes sprites first,
* bodies after the fruit).
PUTALL  clra
        sta     <$01            WRITE's own steps
        lda     #$5B
        sta     <$01
        tst     ORDER
        bne     PUTSW
        ldx     #LAST
        ldb     #REGION
        bra     PUT1
PUTSW   ldx     #LAST+$24       eyes sprites -> 0-3
        ldb     #$10
        bsr     PUT1
        ldx     #LAST+$10       Baby and the fruit -> 4-8
        ldb     #$14
        bsr     PUT1
        ldx     #LAST           bodies -> 9-12
        ldb     #$10
        bsr     PUT1
        ldx     #LAST+$34       the end of the table -> 13
        ldb     #4
PUT1    lda     ,x+
        sta     <$00
        decb
        bne     PUT1
        rts

* CROWD <- whether, in the even order of LAST, an eyes sprite on screen has four or more
* sprites before it whose 16 lines overlap its own (the chip counts invisible sprites too).
* Positions: V = Y + $20, so Y $E1-$FF (above the top) -> $01-$1F and Y $00-$BE -> $20-$DE;
* V = 0 or V >= $DF (Y $BF-$E0, which includes the hidden $C0) is off the screen. Two sprites
* overlap when their V differ by less than 16.
CROWDCK clr     CROWD
        tst     MODE
        bpl     CKRTS
        ldx     #LAST+$24
CK1     lda     ,x
        adda    #$20
        beq     CKNEXT
        cmpa    #$DF
        bhs     CKNEXT
        sta     TMPV
        clr     TMPC
        stx     TMPX
        ldy     #LAST
CK2     lda     ,y
        adda    #$20
        beq     CK4
        cmpa    #$DF
        bhs     CK4
        suba    TMPV
        bcc     CK3
        nega
CK3     cmpa    #16
        bhs     CK4
        inc     TMPC
CK4     leay    4,y
        cmpy    TMPX
        blo     CK2
        lda     TMPC
        cmpa    #4
        bhs     CKSET
CKNEXT  leax    4,x
        cmpx    #LAST+$34
        blo     CK1
CKRTS   rts
CKSET   inc     CROWD
        rts

* Step 4's body patterns (logical), the eyes for their direction and Tighe's body without eyes
* of the same wiggle frame: left $54/$58, right $D0/$D4, down $D8/$DC, up $E0/$E4. Ended by 0.
FTAB    fcb     $54,$5C,$D0,$58,$5C,$D4,$D0,$E8,$D0,$D4,$E8,$D4
        fcb     $D8,$EC,$D0,$DC,$EC,$D4,$E0,$F0,$D0,$E4,$F0,$D4,0
* Before the game's first table copy the borrowed slots hold title art: bodies show the original
* left bodies of the same wiggle frame, eyes the original eyes $5C (step 5). Ended by 0.
STAB    fcb     $D0,$54,$D8,$54,$E0,$54,$D4,$58,$DC,$58,$E4,$58,$E8,$5C,$EC,$5C,$F0,$5C,0
