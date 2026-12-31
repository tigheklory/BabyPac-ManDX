* Version 7 (eyes_copy_07.asm, for the bitmap eyes experiment, version 2; eyes_copy_06.asm kept
* for dx-build-23 and -24): the bitmap eyes are put back (BEALL, eyes_bitmap2.asm) at every table
* copy. Version 6 forgot them, assuming the screen would be redrawn; some copies come without a
* redraw (runtime observation, dx-build-24: eyes drawn again over their own pixels, which were
* then saved as the background). The copy comes before the screen is cleared, so putting back
* is right in both cases.
; Directional ghost eyes, step 5: as step 4's eyes_copy_04.asm (kept for build 07), and it keeps
; LOADED ($6261): set when the game copy has written Tighe's patterns, cleared by the attract
; copy. The step 5 display step (eyes_flicker.asm) uses the borrowed slots only while it is
; set: a game is flagged in progress ($602B bit 7) before its first table copy, while the slots
; still hold title art (runtime observation, build 08 validation).
; Step 4: during a game pattern $5C (the returning eyes) also gets Tighe's left-looking eyes, ELEFT.
; Step 3: the sprite-table copy writes Tighe's patterns itself.
; Native MC6809, assembled with LWASM by tools/graphics/build_eyes.py; replaces step 1's
; loader (eyes_load.asm, kept for builds 01 and 02). See docs/design/DIRECTIONAL_GHOST_EYES.md.
;
; $9037 copies the 2,048-byte table $F4C2 to VRAM $3800 with IRQ masked for the whole loop,
; about 2.5 frames, while the display keeps drawing sprites. Step 1 wrote the eye patterns
; after it, so for about a frame at each in-game screen change a ghost showing one of them
; could show the title pattern being copied back (runtime observation, step 3 validation).
; Here the copy is hooked where it masks IRQ ($9043: SEI / STB <$01 / STA <$01):
; - no game in progress ($602B bit 7 clear): the same three instructions, then the original
;   loop at $9049 and the original end at $9051, which is no longer hooked;
; - game in progress: ROM patterns $00-$CF, then Tighe's patterns for $D0-$F3 straight from
;   ETAB, then ROM $F4-$FF. The borrowed slots never hold title art during a game. The
;   look-ahead plans (PKEY, eyes_lookahead.asm), whose RAM the game does not initialize, are
;   cleared too.
; ETAB (placed by the tool): for each slot its pattern name and 32 bytes; 0 ends. The tool
; checks that the slots are $D0, $D4, ... $F0 in that order, so the 288 bytes are contiguous.

        setdp $40

;; hook $9043
        jmp   NCOPY        ; was SEI / STB <$01 / STA <$01
        nop
        nop
        nop

;; code
NCOPY   jsr   BEALL        ; put the bitmap eyes back (keeps the registers)
        tst   $602B        ; bit 7: a game is in progress
        bmi   NGAME
        clr   $6261        ; LOADED: the borrowed slots get the title art again
        orcc  #$10         ; the three replaced instructions, then the original loop
        stb   <$01
        sta   <$01
        jmp   $9049
NGAME   orcc  #$10
        stb   <$01
        sta   <$01
        ldy   #$02E0       ; patterns $00-$5B from ROM (X = $F4C2)
NG0     lda   ,x+
        sta   <$00
        leay  -1,y
        bne   NG0
        ldx   #ELEFT       ; pattern $5C: Tighe's left-looking returning eyes
        ldb   #32
NGL     lda   ,x+
        sta   <$00
        decb
        bne   NGL
        ldx   #$F4C2+$0300 ; patterns $60-$CF from ROM
        ldy   #$0380
NG1     lda   ,x+
        sta   <$00
        leay  -1,y
        bne   NG1
        ldx   #ETAB        ; patterns $D0-$F3: Tighe's art
NG2     lda   ,x+          ; slot name; 0 ends
        beq   NG4
        ldb   #32
NG3     lda   ,x+
        sta   <$00
        decb
        bne   NG3
        bra   NG2
NG4     ldx   #$F4C2+$07A0 ; patterns $F4-$FF from ROM
        ldy   #$0060
NG5     lda   ,x+
        sta   <$00
        leay  -1,y
        bne   NG5
        clr   $6238        ; PKEY: no plans until the planner makes them
        clr   $6239
        clr   $623A
        clr   $623B
        lda   #1           ; LOADED: Tighe's patterns are in the slots
        sta   $6261
        andcc #$EF         ; the original end ($9051)
        puls  d,x,y,pc
