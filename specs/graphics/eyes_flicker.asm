* Directional ghost eyes step 5, an experiment (Tighe, 2026-12-19; docs/design/DIRECTIONAL_GHOST_EYES.md):
* during a game (once its table copy has loaded the slots), a ghost showing a body alternates
* every frame between Tighe's body without eyes, in its own color (even frames), and the eyes
* for its direction, in white (odd frames).
* Frames 0-3 of each 8-frame cycle use body frame 1, frames 4-7 body frame 2. Frightened ghosts,
* returning eyes and scores are shown as in step 4. Assembled after eyes_copy_05.asm and
* eyes_returning.asm (step 4, unchanged; kept for build 07), which keep choosing each ghost's
* pattern and color as before: here those choices are the "logical" values, and this file
* decides what the screen shows.
*
* Why a shadow (runtime observation, build 07 in MAME, 20,000 frames with the automatic
* player): the ghosts' pattern and color bytes (sprite table offsets 2,3 6,7 A,B E,F) are read
* back only inside the video interrupt, by step 4's selector and color routine and by $A5B2-
* $A610 (the colors), and written inside it through WRITE ($BC66); the main program writes them
* only in the 40-byte block copy at $9491 (screen setup). So:
* - READ and WRITE keep those 8 bytes in SHAD during a game: the game reads and writes the
*   logical values there and never sees what is displayed;
* - at the start of each interrupt (vertical blank, before any of the game's sprite writes)
*   the display step writes what the screen shows from SHAD. A byte found changed since the
*   display step last wrote it was written directly (the block copy): it is adopted into SHAD.
* Writing in the blank, not at the interrupt's end (the frame is already being drawn then),
* keeps a ghost from showing half body and half eyes. The game's pattern and color changes
* reach the screen at the next interrupt, one frame later than in step 4.
* Out of a game READ and WRITE behave as before, plus SHAD and LAST follow every write; after
* a game the display step puts the logical values back once (FLAG).
*
* RAM, in the area found unused (eyes_returning.asm); the power-on RAM test clears $6000-$63FF
* (disassembly conclusion, $E06F-$E0A7: CLR ,X+ at $E0A1), so FLAG starts at 0.
SHAD     EQU   $6240   logical ghost pattern and color, by sprite table offset ($6242 ...)
LAST     EQU   $6250   what the display step last wrote, by offset; equals the table
FLAG     EQU   $6260   nonzero: displayed values may differ from the logical ones
LOADED   EQU   $6261   nonzero: Tighe's patterns are in the borrowed slots (eyes_copy_05.asm)
CNT      EQU   $6002   interrupt counter; the handler adds 1 at $A074, after the display step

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

* READ: A = sprite table offset; returns the byte in A, keeps B, X, Y, U. N and Z follow A
* as after the original LDA <$00. In a game a ghost pattern or color comes from SHAD.
FREAD   cmpa    #$10
        bhs     FRD1
        bita    #$02
        beq     FRD1
        tst     $602B           bit 7: a game is in progress
        bpl     FRD1
        pshs    x
        ldx     #SHAD
        lda     a,x
        puls    x,pc
FRD1    sta     <$01            the replaced instructions; the rest of READ at $BC5F
        lda     #$1B
        jmp     $BC5F

* WRITE: A = byte, B = sprite table offset; B is destroyed, as before. A ghost pattern or
* color always goes to SHAD; in a game it goes nowhere else (the display step shows it).
FWRITE  cmpb    #$10
        bhs     FWR1
        bitb    #$02
        beq     FWR1
        pshs    x
        ldx     #SHAD
        sta     b,x
        tst     $602B
        bmi     FWR2
        ldx     #LAST           out of a game it is written as before, so it is displayed
        sta     b,x
        puls    x
FWR1    stb     <$01            the replaced instructions; the rest of WRITE at $BC6A
        ldb     #$5B
        jmp     $BC6A
FWR2    puls    x
        tsta                    N and Z as after the original STA <$00
        rts

* Interrupt entry: the replaced status read, the display step, then the handler at $A041.
* Registers other than A (which the handler loads next) are kept.
FENTRY  lda     <$01            the replaced VDP status read
        tst     $602B
        bpl     FENOT
        lda     #1
        sta     FLAG
        tst     LOADED          the game's first table copy has loaded the slots
        bne     FEGAME
        lda     #$40            not yet: original patterns in place of the borrowed slots
        bra     FESTEP
FENOT   tst     FLAG
        beq     FEOUT
        clr     FLAG            after a game: show the logical values once
        clra                    0: as they are
        bra     FESTEP
FEGAME  lda     CNT
        inca                    the frame number this interrupt shows ($A074 adds 1 later)
        ora     #$80            bit 7: in a game, slots loaded
FESTEP  pshs    b,x,y
        pshs    a               1,S: frame number with bit 7 set (flicker), $40 (original
*                               patterns for borrowed slots) or 0 (as they are)
        ldb     #$0E            ghost 3's pattern offset; ghost 0's is 2
FELOOP  pshs    b               0,S pattern offset
        bsr     ADOPT
        incb
        bsr     ADOPT
        decb
        ldx     #SHAD
        lda     b,x             the logical pattern
        tst     1,s
        bmi     FEFLICK
        beq     FEPLAIN
        ldy     #STAB           a game whose slots are not loaded yet (runtime observation,
FESAFE  tst     ,y              build 09 validation: up to 40 frames at a game start)
        beq     FEPLAIN
        cmpa    ,y++
        bne     FESAFE
        lda     -1,y
        bra     FEPLAIN
FEFLICK ldy     #FTAB
FEFIND  tst     ,y
        beq     FEPLAIN         not a body: shown as it is
        cmpa    ,y++
        bne     FEFIND
        lda     1,s
        bita    #$01
        bne     FEEYES
        anda    #$04            even frame: the body without eyes, frame 1 or 2
        adda    #$D0
FEPLAIN bsr     FPUT            pattern
        incb
        ldx     #SHAD
        lda     b,x             its own color
        bra     FECOL
FEEYES  lda     -1,y            odd frame: the eyes for the body's direction, in white
        bsr     FPUT
        incb
        lda     #$0F
FECOL   bsr     FPUT
        puls    b
        subb    #$04
        bpl     FELOOP
        leas    1,s
        puls    b,x,y
FEOUT   lda     #$C2            the replaced instruction; the handler goes on at $A041
        jmp     $A041

* B = offset. If the table byte is not what the display step last wrote, something wrote it
* directly: SHAD and LAST take it. B is kept.
ADOPT   tfr     b,a
        sta     <$01            READ's own steps (READ itself is hooked)
        lda     #$1B
        sta     <$01
        nop
        nop
        lda     <$00
        ldx     #LAST
        cmpa    b,x
        beq     ADP1
        sta     b,x
        ldx     #SHAD
        sta     b,x
ADP1    rts

* A = byte, B = offset: written to the table unless it is there already. B is kept.
FPUT    ldx     #LAST
        cmpa    b,x
        beq     FPT1
        sta     b,x
        pshs    b
        stb     <$01            WRITE's own steps (WRITE itself is hooked)
        ldb     #$5B
        stb     <$01
        sta     <$00
        puls    b
FPT1    rts

* Step 4's body patterns (logical) and the eyes for their direction: left $54/$58 -> $5C,
* right $D0/$D4 -> $E8, down $D8/$DC -> $EC, up $E0/$E4 -> $F0. Ended by 0.
FTAB    fcb     $54,$5C,$58,$5C,$D0,$E8,$D4,$E8,$D8,$EC,$DC,$EC,$E0,$F0,$E4,$F0,0
* Before the game's first table copy the borrowed slots hold title art: bodies show the original
* left bodies of the same wiggle frame, eyes the original eyes $5C. Ended by 0.
STAB    fcb     $D0,$54,$D8,$54,$E0,$54,$D4,$58,$DC,$58,$E4,$58,$E8,$5C,$EC,$5C,$F0,$5C,0
