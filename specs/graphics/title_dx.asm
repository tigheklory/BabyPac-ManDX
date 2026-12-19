* Title "PAC-MAN DX" (Tighe's tighes-title.png, 2026-12-19): "DX" cut out of the N in black,
* 21 pixels at portrait columns 141-150, rows 127-131. No colors change.
* The title logo is drawn by $E30C-$E330 (LDA ,Y+ / STA <$00 at $E31F-$E323), which reads its
* bitmap from ROM; the 14 changed bitmap bytes come from $FE76-$FE9D (runtime observation,
* MAME: VRAM writes at frame 1198 with Y - 1 as the source; disassembly conclusion for the
* loop). None of the new bytes is 0, which the loop skips. Other readers of these ROM bytes in
* 40,000 frames of attract and play: only $E040 (40 reads; the power-on ROM check, whose
* check bytes the build rewrites).
* VRAM -> ROM: $2678-$267A <- $FE76-$FE78, $2680-$2682 <- $FE7E-$FE80, $2579 <- $FE8F,
* $257D <- $FE93, $2581-$2585 <- $FE97-$FE9B, $2587 <- $FE9D.

;; hook $FE76
        fcb     $FE,$FE,$FE,$FF,$FF,$FF,$00,$00
        fcb     $E8,$E8,$08,$F8,$F8,$F8,$00,$08
        fcb     $1F,$1F,$1F,$1F,$1F,$1F,$00,$00
        fcb     $FF,$FE,$FF,$FF,$FF,$FE,$3F,$7F
        fcb     $F8,$E8,$58,$B8,$58,$E8,$F8,$18
