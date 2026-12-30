* The font's extra characters < > / - (Tighe, 2026-12-30: "I want you to add the following
* characters if space is availiable < > / -"), for the DX 1.2 settings menu.
*
* The text routine $8CEF (disassembly conclusion) turns a character code into a font cell:
* codes below $20 as they are, $20 the blank ($24), $21-$40 minus $30 (the digits), $41-$5D
* minus $37 (A-Z, then $5B blank, $5C &, $5D period); codes above $5D are clamped to $5D at
* $8D56-$8D5A (CMPB #$5D / BLS / LDB #$5D). The game's own strings use $5C for & and $5D for the
* period ("ENERGIZERS ..." is stored as $5D $5D $5D) and no code above $5D was found among them.
* Then the cell (B * 16 by MUL) is read from LDX #$F252 / LEAX D,X at $8D65.
*
* Change: the clamp compares with $61 instead of $5D, so $5E-$61 become cells 39-42
* (< > / -), and codes above $61 are still drawn as the period. The font table has no room
* after cell 38 (Baby's sprite shapes start at $F4C2), so FXSEL points cells 39-42 at FXTAB,
* the 64 bytes generated from Tighe's font sheet (font_extra_glyphs.asm).

;; hook $8D57
        fcb     $61             was $5D: CMPB #$61 (codes $5E-$61 are the new cells)
;; hook $8D65
        jsr     FXSEL           was LDX #$F252 (the font table; LEAX D,X follows)
;; code

* D = cell * 16. X = the table base so that LEAX D,X reaches the cell.
FXSEL   cmpd    #39*16
        bhs     FXS1
        ldx     #$F252
        rts
FXS1    ldx     #FXTAB-39*16
        rts
