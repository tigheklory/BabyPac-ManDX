; Packed maze walls: draw routine (see docs/design/MAZE_PACKING.md).
; Native MC6809, assembled with LWASM by tools/graphics/pack_mazes.py.
;
; Each maze's wall bitmap was 12 bands x 28 cells x 8 bytes (2,688 bytes), drawn by
; $9368-$93C7: pass 1 copies it to VRAM $2020 + band*$100; pass 2 draws the mirror at
; $2C20 + band*$100, taking bands in reverse order and each cell's 8 bytes backwards.
; A packed maze is a map of 336 cell addresses (2 bytes each, band by band) followed by
; its dictionary of unique 8-byte cells. The maze table entry at offset 6 ($802E, $8030,
; $8032) points to the packed maze instead of the bitmap.
;
; Cycle-for-cycle copy of the original's timing: the same stack layout, the same
; instructions around every band, IRQ masked and unmasked on the same cycles, every
; cell padded to the original's 120 cycles (pass 1) and 137 cycles (pass 2), and the same
; total of 87,489 cycles. So the same VRAM bytes are written in the same order and
; interrupts are taken exactly when the original took them. The cycle counts are in the
; comments; LWASM's listing (opt c) shows them too.
; U and DP ($40) are kept. X and Y end with other values than the original's PULS X,Y
; left; every path after $93C8 reloads them before use.

        setdp $40

;; stub
; Replaces $9368-$93C7; the rest is $FF.
        lbra  DRAWPK       ; 5

;; code
; Original prologue: LDX $3C,U 6 / LDX 6,X 6 / LDB #$0C 2 / STD ,--S 8 / LDD #$6020 3 /
; STD ,--S 8 = 33. Here 5 (LBRA) + 6 + 6 + 3 + 4 + 9 = 33, with the same four bytes stacked:
; 0,S-1,S VRAM address $6020, 2,S = $00, 3,S = band count 12.
DRAWPK  ldx   $3C,u        ; 6
        ldx   6,x          ; 6  packed maze: cell address map
        ldd   #$6020       ; 3
        ldy   #$000C       ; 4
        pshs  d,y          ; 9
; Pass 1, per band (original $9376-$938D): LDD ,S 5 / ORCC 3 / STB 4 / STA 4 / LDB 2 /
; 224 x 15 = 3,360 / ANDCC 3 / INC ,S 6 / DEC 3,S 7 / BNE 3 = 3,397.
P1BAND  ldd   ,s           ; 5
        orcc  #$10         ; 3
        stb   <$01         ; 4
        sta   <$01         ; 4
        ldb   #28          ; 2
P1CELL  ldy   ,x++         ; 9  cell address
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
        exg   x,x          ; 8   padding to 120 cycles per cell
        exg   x,x          ; 8
        exg   x,x          ; 8
        nop                ; 2
        nop                ; 2
        decb               ; 2
        bne   P1CELL       ; 3   9 + 78 + 28 + 5 = 120
        andcc #$EF         ; 3
        inc   ,s           ; 6
        dec   3,s          ; 7
        bne   P1BAND       ; 3
; Between the passes (original $938F-$939A): LDX $3C,U 6 / LDX 6,X 6 / LEAX $09A8,X 8 /
; LDB #$0C 2 / STB 3,S 5 = 27.
        ldx   $3C,u        ; 6
        ldx   6,x          ; 6
        leax  616,x        ; 8  band 11 of the map (16-bit offset)
        ldb   #$0C         ; 2
        stb   3,s          ; 5
; Pass 2, per band (original $939C-$93C4): LDD ,S 5 / ORCC 3 / STB 4 / ORA 2 / STA 4 /
; LDB 2 / STB 2,S 5 / 28 x 137 = 3,836 / ANDCC 3 / LEAX -$1C0,X 8 / INC ,S 6 /
; DEC 3,S 7 / BNE 3 = 3,888.
P2BAND  ldd   ,s           ; 5
        orcc  #$10         ; 3
        stb   <$01         ; 4
        ora   #$40         ; 2
        sta   <$01         ; 4
        ldb   #28          ; 2
        stb   2,s          ; 5   as the original (that byte is not read here)
P2CELL  ldy   ,x++         ; 9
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
        exg   x,x          ; 8
        exg   x,x          ; 8
        exg   x,x          ; 8
        nop                ; 2
        nop                ; 2
        decb               ; 2
        bne   P2CELL       ; 3   9 + 71 + 52 + 5 = 137
        andcc #$EF         ; 3
        fcb   $30,$89,$FF,$90 ; LEAX -112,X with a 16-bit offset: 8, as the original LEAX
        inc   ,s           ; 6
        dec   3,s          ; 7
        bne   P2BAND       ; 3
; Original epilogue: PULS X,Y 9. Here LEAS 4,S 5 / JMP 4 = 9.
        leas  4,s          ; 5
        jmp   AFTER        ; 4
