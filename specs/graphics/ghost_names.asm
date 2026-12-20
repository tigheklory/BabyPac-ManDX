* Ghost names attract screen (Tighe, 2026-12-19/20, no prompt ID): "an additional attract mode
* screen with the ghost names modeled after how it is in Pac-Man but with the names I've given
* the baby Pac-Man ghosts ... just the ghost names and the high score at the top ... a 2x2 grid
* to avoid the sprite limit ... added into the existing attract mode screen cycle." After the
* mockup: "add baby centered below the ghosts and above the credit and game over lines with
* 'BABY' under baby." It comes after the yo-yo screen, before the pinball pages.
*
* Evidence (disassembly conclusions, docs/design/DX_BUILDS.md):
* - $82DD-$82F4 picks the attract screen: $6039 (0-4; above 4 means 0) indexes the routine
*   table $835F (top eight $83EB, title $8369, yo-yo $847A, pinball $844B twice). The routine
*   increments $6039 and returns the screen's time in A ($6034); then $90AC copies the sprite
*   patterns and resets the name table.
* - $844B shows the first pinball page unless A (index * 2) is 8.
* - A credit while no game runs ($8908-$8911) jumps to the first pinball page: $6039 = 3, unless
*   it is 4 (that page is up).
* - $8426 draws every screen's frame (HIGH SCORE, score, CREDIT, copyright) and parks sprites
*   0-8 at Y $CF. $82F7 (the yo-yo animation) runs while $6039 & 3 is 3 and $82B4 while it is 1;
*   the new values keep both on the same screens as before (title animation state is 0 then).
* - The table copy (eyes_copy_05.asm) gives slots $D0-$F0 the title art outside a game, so this
*   screen writes the in-game ghost patterns (ETAB) after the copy that follows it.
* New order: 0 top eight, 1 title, 2 yo-yo, 3 names, 4 pinball page 1, 5 page 2.
*
* Placement (portrait pixels, as difficulty_menu.asm): names 8 x 16 cells, letters on rows 3-12.
*   BINKY x 32-71, cell y 72   $1348  color 8      ghost x 44, y 56
*   PIPPY x 120-159, y 72      $0848  color 13     ghost x 132, y 56
*   DINKY x 32-71, y 128       $1380  color 7      ghost x 44, y 112
*   SLY   x 128-151, y 128     $0780  color 10     ghost x 132, y 112
*   BABY  x 80-111, y 184      $0DB8  color 10     Baby x 88, y 168
* Sprite table (native): Y = 175 - portrait x, X = portrait y. Eyes 0-3 (white, $E8 looking
* right) over bodies 4-7 ($D0); Baby 8. Two ghosts per column: 4 sprites on each display line.

NTEXT    EQU   $8CEF
NFRAME   EQU   $8426   every attract screen's frame
NPIN     EQU   $844B   the pinball pages

;; hook $82DE
        fdb     NTABLE          was $835F
;; hook $82E4
        fcb     5               was 4: six screens
;; hook $82F1
        jsr     NPOST           was JSR $90AC
;; hook $890C
        fcb     5               was 4: the first pinball page is now index 4 ($6039 = 5 shown)
;; hook $8910
        fcb     4               was 3
;; code

NTABLE  fdb     $83EB,$8369,$847A,NAMES,NPIN1,NPIN2

NPIN1   lda     #6              the first page, as index 3 was
        jmp     NPIN
NPIN2   lda     #8              the second page, as index 4 was
        jmp     NPIN

NAMES   jsr     NFRAME
        ldx     #NLIST          (not U: the fast interrupt needs U = $6000)
        pshs    x
NM1     ldx     ,s
        lda     ,x
        beq     NM2
        ldy     3,x
        ldx     1,x
        jsr     NTEXT
        ldx     ,s
        leax    5,x
        stx     ,s
        bra     NM1
NM2     leas    2,s
        inc     $6039
        lda     #$4B            the time the other screens use
        rts

* After the pattern copy that follows each screen routine: on the names screen ($6039 = 4),
* the in-game patterns into $D0-$F0 and the nine sprites.
NPOST   jsr     $90AC
        lda     $6039
        cmpa    #4
        bne     NPRTS
        pshs    cc,a,b,x
        orcc    #$10
        ldd     #$7E80          write VRAM $3E80: pattern $D0
        stb     <$01
        sta     <$01
        ldx     #ETAB
NP1     lda     ,x+             slot name; 0 ends (contiguous $D0, $D4, ... $F0)
        beq     NP3
        ldb     #32
NP2     lda     ,x+
        sta     <$00
        decb
        bne     NP2
        bra     NP1
NP3     ldd     #$5B00          write VRAM $1B00: sprites 0-8
        stb     <$01
        sta     <$01
        ldx     #NSAT
        ldb     #36
NP4     lda     ,x+
        sta     <$00
        decb
        bne     NP4
        puls    cc,a,b,x
NPRTS   rts

NSAT    fcb     $83,$38,$E8,$0F   eyes: Binky, Pippy, Dinky, Sly
        fcb     $2B,$38,$E8,$0F
        fcb     $83,$70,$E8,$0F
        fcb     $2B,$70,$E8,$0F
        fcb     $83,$38,$D0,$08   bodies
        fcb     $2B,$38,$D0,$0D
        fcb     $83,$70,$D0,$07
        fcb     $2B,$70,$D0,$0A
        fcb     $57,$A8,$0C,$0A   Baby

NLIST   fcb     8
        fdb     $1348,NBINKY
        fcb     13
        fdb     $0848,NPIPPY
        fcb     7
        fdb     $1380,NDINKY
        fcb     10
        fdb     $0780,NSLY
        fcb     10
        fdb     $0DB8,NBABY
        fcb     0
NBINKY  fcb     5
        fcc     "BINKY"
NPIPPY  fcb     5
        fcc     "PIPPY"
NDINKY  fcb     5
        fcc     "DINKY"
NSLY    fcb     3
        fcc     "SLY"
NBABY   fcb     4
        fcc     "BABY"
