; Packed maze walls, version 2: one-byte cell indices (see docs/design/MAZE_PACKING.md).
; Native MC6809, assembled with LWASM by tools/graphics/pack_mazes.py (spec maze_pack_02.json).
; maze_pack.asm (two-byte cell addresses) is kept for maze-pack-build-01 to -03.
;
; A packed maze is now a map of 336 one-byte cell numbers (band by band) followed by its
; dictionary of unique 8-byte cells; cell n is at map + 336 + 8n. This frees 336 bytes per
; maze. The three mazes together have 257 different cells, so one shared dictionary of at
; most 256 would not do; each maze keeps its own.
;
; Timing: the same as maze_pack.asm, and so the original, except
; - the prologue stores the dictionary's address in DICT: +15 cycles, once;
; - pass 1 counts cells in 2,S (the byte the original leaves $00 there and pass 2 also uses
;   for its count), so each pass-1 band sets it: +5 cycles per band, IRQ masked, +60 in all.
; Each cell still takes exactly 120 cycles (pass 1) and 137 (pass 2). 2,S is back to $00 at the
; end of every pass-1 band, as in the original. Total +75 cycles per maze draw.
; U and DP ($40) are kept. B no longer holds the cell count (MUL uses it).

        setdp $40
DICT    equ   $623C        ; 2 bytes, in the RAM area found unused

;; stub
; Replaces $9368-$93C7; the rest is $FF.
        lbra  DRAWPK       ; 5

;; code
DRAWPK  ldx   $3C,u        ; 6
        ldx   6,x          ; 6  packed maze: cell number map
        leay  336,x        ; 8  its dictionary
        sty   DICT         ; 7
        ldd   #$6020       ; 3
        ldy   #$000C       ; 4
        pshs  d,y          ; 9  0,S-1,S VRAM address, 2,S = $00, 3,S = band count 12
; Pass 1, per band: as before, plus STB 2,S.
P1BAND  ldd   ,s           ; 5
        orcc  #$10         ; 3
        stb   <$01         ; 4
        sta   <$01         ; 4
        ldb   #28          ; 2
        stb   2,s          ; 5  cell count
P1CELL  lda   ,x+          ; 6  cell number
        ldb   #8           ; 2
        mul                ; 11
        addd  DICT         ; 7
        tfr   d,y          ; 6  32 cycles (was LDY ,X++ 9 + padding 28 - DECB 2 = 35, see below)
        lda   ,y+          ; 6+4 per byte, 7 times
        sta   <$00
        lda   ,y+
        sta   <$00
        lda   ,y+
        sta   <$00
        lda   ,y+
        sta   <$00
        lda   ,y+
        sta   <$00
        lda   ,y+
        sta   <$00
        lda   ,y+
        sta   <$00
        lda   ,y           ; 4+4
        sta   <$00
        dec   2,s          ; 7
        bne   P1CELL       ; 3   32 + 78 + 10 = 120
        andcc #$EF         ; 3
        inc   ,s           ; 6
        dec   3,s          ; 7
        bne   P1BAND       ; 3
; Between the passes: as before, with band 11 of the map at 308.
        ldx   $3C,u        ; 6
        ldx   6,x          ; 6
        leax  308,x        ; 8  (16-bit offset)
        ldb   #$0C         ; 2
        stb   3,s          ; 5
; Pass 2, per band: as before.
P2BAND  ldd   ,s           ; 5
        orcc  #$10         ; 3
        stb   <$01         ; 4
        ora   #$40         ; 2
        sta   <$01         ; 4
        ldb   #28          ; 2
        stb   2,s          ; 5   cell count (the original stores 28 here too)
P2CELL  lda   ,x+          ; 6
        ldb   #8           ; 2
        mul                ; 11
        addd  DICT         ; 7
        tfr   d,y          ; 6   32
        lda   7,y          ; 5+4 per byte, 7 times
        sta   <$00
        lda   6,y
        sta   <$00
        lda   5,y
        sta   <$00
        lda   4,y
        sta   <$00
        lda   3,y
        sta   <$00
        lda   2,y
        sta   <$00
        lda   1,y
        sta   <$00
        lda   ,y           ; 4+4
        sta   <$00
        exg   x,x          ; 8   padding to 137 cycles per cell
        exg   x,x          ; 8
        exg   x,x          ; 8
        dec   2,s          ; 7
        bne   P2CELL       ; 3   32 + 71 + 24 + 10 = 137
        andcc #$EF         ; 3
        fcb   $30,$89,$FF,$C8 ; LEAX -56,X with a 16-bit offset: 8, as the original LEAX
        inc   ,s           ; 6
        dec   3,s          ; 7
        bne   P2BAND       ; 3
; Original epilogue: PULS X,Y 9. Here LEAS 4,S 5 / JMP 4 = 9.
        leas  4,s          ; 5
        jmp   AFTER        ; 4
