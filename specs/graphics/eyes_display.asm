* Directional ghost eyes step 2 (docs/design/DIRECTIONAL_GHOST_EYES.md): ghost bodies
* look the way each ghost is moving. Assembled after eyes_load.asm by build_eyes.py.
* Ghost records: $6015 + 4 * ghost, byte 0 = direction in native VDP axes. Runtime
* observation (MAME screenshot against the sprite table): $20 = left on the installed
* screen, $10 = right, $40 = down, $80 = up. A ghost waiting in the pen has $00.
* Body patterns (frame 1, frame 2 = +4): left $54/$58 (original), right $D0/$D4,
* down $D8/$DC, up $E0/$E4; the eye loader fills $D0-$E4 while a game is in progress.
READ    EQU     $BC5B           SAT offset in A, returns byte in A, keeps B
WRITE   EQU     $BC66           byte in A, SAT offset in B, destroys B
SELEND  EQU     $BB5F           where the 0030 selector ends
;; hook $BB25
        jmp     ESEL            0030 selector: same ticks, same skips, art by direction
;; hook $FC22
        jmp     ECOL            0030 color and art routine, now keeping the direction
;; code
* Direction byte in A -> frame-1 body pattern in A. Anything but $10/$40/$80 is left.
EDIR    cmpa    #$10
        bne     EDIR1
        lda     #$D0
        rts
EDIR1   cmpa    #$40
        bne     EDIR2
        lda     #$D8
        rts
EDIR2   cmpa    #$80
        bne     EDIR3
        lda     #$E0
        rts
EDIR3   lda     #$54
        rts

* Replaces the 0030 selector at $BB25 (U = $6000). It runs on the same ticks and skips
* the same ghosts; frightened ghosts still get $F4/$F8. The only change is that a
* body ghost gets the pattern for its direction instead of always $54/$58.
ESEL    lda     $02,u
        bita    #$03
        bne     ESDONE
        anda    #$04
        pshs    a               2,S: 0 = frame 1, 4 = frame 2
        lda     $12,u
        ldb     #$10
        mul                     low nibble moves to the high nibble of B
        orb     $12,u
        lda     $08,u
        pshs    d               0,S frightened bits; 1,S bits 7-4 = ghosts 3-0 to skip
        ldb     #$0E            ghost 3 pattern byte
ESLOOP  lsr     ,s
        bcc     ESBODY
        lda     #$F4
        bra     ESADD
ESBODY  tfr     b,a
        adda    #$13            pattern offset 2 + 4 * ghost -> $15 + 4 * ghost
        lda     a,u             direction
        bsr     EDIR
ESADD   adda    2,s
        asl     1,s
        bcs     ESNEXT
        pshs    b
        jsr     WRITE
        puls    b
ESNEXT  subb    #$04
        bpl     ESLOOP
        leas    3,s
ESDONE  jmp     SELEND

* Replaces the 0030 color and art routine at $FC22. A = color, B = SAT color offset
* ($03, $07, $0B, $0F); A, B, X and Y are preserved, as before. It writes the color,
* then makes the art agree: color $04 gives frightened art, any other color the body
* for the ghost's direction, each keeping the frame shown. A pattern that is not a
* body or frightened frame gets exactly the 0030 treatment.
ECOL    pshs    d
        jsr     WRITE
        lda     1,s
        deca                    the pattern byte is just before the color byte
        jsr     READ
        pshs    x               2,S color, 3,S color offset
        ldx     #EBODY
ECFIND  cmpa    ,x++
        beq     ECBODY
        tst     ,x
        bne     ECFIND
        anda    #$5F            0030 behavior for anything else
        ldb     2,s
        cmpb    #$04
        bne     ECWRITE
        ora     #$A0
        bra     ECWRITE
ECBODY  ldb     -1,x            0 = frame 1, 4 = frame 2
        pshs    b               3,S color, 4,S color offset
        lda     3,s
        cmpa    #$04
        bne     ECDIR
        lda     #$F4
        bra     ECFRAME
ECDIR   lda     4,s
        adda    #$12            color offset 3 + 4 * ghost -> $15 + 4 * ghost
        ldx     #$6000
        lda     a,x             direction
        jsr     EDIR
ECFRAME adda    ,s+
ECWRITE ldb     3,s
        decb
        jsr     WRITE
        puls    x
        puls    d,pc
* Body and frightened patterns with their frame offset, ended by 0.
EBODY   fcb     $54,0,$58,4,$F4,0,$F8,4,$D0,0,$D4,4,$D8,0,$DC,4,$E0,0,$E4,4,0
