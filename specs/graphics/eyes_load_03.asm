; Directional ghost eyes, step 3 loader: step 1's eyes_load.asm (kept unchanged for builds 01
; and 02) plus one change: at each in-game screen change it also clears the look-ahead plans
; (PKEY, eyes_lookahead.asm), whose RAM is not initialized by the game.
; Step 1: load Tighe's eye patterns into borrowed sprite slots.
; Native MC6809, assembled with LWASM by tools/graphics/build_eyes.py.
; See docs/design/DIRECTIONAL_GHOST_EYES.md.
;
; $9037 copies the whole sprite pattern table from ROM to VRAM at every screen change, with
; IRQ masked, and ends at $9051 with ANDCC #$EF / PULS D,X,Y,PC. That end now jumps here.
; Interrupts are turned back on at once, as before. Then, only while a game is in
; progress ($602B bit 7; attract and initials always have it clear), each borrowed slot is
; overwritten with one of Tighe's patterns. IRQ is masked per slot while its VRAM address
; is set and its 32 bytes are written, as the original routines do. Nothing in this step
; changes which patterns are displayed. When the game ends, the next screen change copies
; the original table back.
; ETAB (placed by the tool): for each slot its pattern name and 32 bytes; 0 ends.

        setdp $40

;; hook
        jmp   EYES

;; code
EYES    andcc #$EF         ; the table copy is done: interrupts on, as before
        tst   $602B        ; bit 7: a game is in progress
        bpl   EDONE
        clr   $6238        ; PKEY: no plans until the planner makes them
        clr   $6239
        clr   $623A
        clr   $623B
        ldx   #ETAB
ENEXT   lda   ,x+          ; slot pattern name; 0 ends the table
        beq   EDONE
        ldb   #8
        mul                ; name * 8
        adda  #$78         ; + VRAM $3800, write flag $4000
        orcc  #$10
        stb   <$01
        sta   <$01
        ldb   #32
ECOPY   lda   ,x+
        sta   <$00
        decb
        bne   ECOPY
        andcc #$EF
        bra   ENEXT
EDONE   puls  d,x,y,pc
