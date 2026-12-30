* eyes_returning2.asm (2026-12-30): eyes_returning.asm with one change, for the DX 1.2 SPEED
* setting: the hook at $AA81 calls SFRAME (speed_fast.asm), which in FAST runs Baby's step once
* more and then goes on to EFRAME. Everything else is unchanged.
*
* Directional ghost eyes step 4 (docs/design/DIRECTIONAL_GHOST_EYES.md): step 3's eyes_lookahead.asm
* (kept for build 06) plus the returning eyes: a ghost going home as eyes looks the way it moves,
* with Tighe's eyes: left $5C (loaded by the copy during games), right $E8, down $EC, up $F0.
* The eyes are steered by Bally's code and have no plan, so GDIR gives their current direction.
* Step 3: Pac-Man's look-ahead.
* Assembled after eyes_load.asm by build_eyes.py; it replaces step 2's eyes_display.asm, whose
* selector and color routine it repeats with one change (the direction shown is the plan).
*
* Pac-Man decides a ghost's direction one tile before the tile where it is used, and its eyes
* show that planned direction ($1BD8-$1C4A, $2748-$2768). Here, once per frame, a ghost within
* one tile (8 pixels) of its corridor end gets the choice the AI would make on arrival, for that
* end's position, with the targets of this moment. The plan is kept until the ghost leaves that
* corridor end and is used on arrival. The eyes show it.
*
* Base-build addresses (namco-ai-build-04 placement; build_eyes.py checks the bytes there):
NAMCO    EQU   $AC38   decision entry; begins PSHS X / LEAS -10,S
TARGET   EQU   $B8EA   B = ghost; returns A = target col, B = row
TILEOF   EQU   $AD8A   A = native Y, B = native X; returns A = col, B = row
DIST     EQU   $B104   A, B = one point; X -> other; returns D = squared distance
REVDIR   EQU   $B4B1   A = direction; returns the opposite
DIRTAB   EQU   $B50C   direction, route offset, column step, row step (right, down, left, up)
GTAB     EQU   $B189   frightened ($6008) and eyes ($6012) masks per ghost
COMMITS  EQU   $B56E   each ghost's original commit code
AIFRAME  EQU   $B995   the AI's once-per-frame routine, called at $AA81
* Display, as in step 2:
READ     EQU   $BC5B   SAT offset in A, returns byte in A, keeps B
WRITE    EQU   $BC66   byte in A, SAT offset in B, destroys B
SELEND   EQU   $BB5F   where the 0030 selector ends
* RAM. Runtime observation: $6230-$63D7 was never read or written by the game after the
* power-on RAM test (60,000 frames of play, 600 s of attract). Disassembly conclusion: the
* two 128-byte rings at $6130 and $61B0 mask their index with $7F, so they end at $622F; the
* lowest stack pointer seen was $63D8.
PDIR     EQU   $6230   planned direction per ghost
PNODE    EQU   $6234   planned next node per ghost
PKEY     EQU   $6238   0: no plan; else its corridor (node) or $80 for the high end

;; hook $AA81
        jsr     SFRAME          was JSR AIFRAME; the two NOPs after it stay (SFRAME goes on to EFRAME)
;; hook $AC38
        jmp     NCHECK          was PSHS X / LEAS -10,S
        nop
;; hook $BB25
        jmp     ESEL            0030 selector: same ticks, same skips, art by the shown direction
;; hook $FC22
        jmp     ECOL            0030 color and art routine, keeping the shown direction
;; code

* ---------------------------------------------------------------- planning
* Once per frame: the AI's frame routine first (schedule and reversals), then the plans.
* A comes back from AIFRAME (the VDP read the hook replaced); B, X and Y are kept.
EFRAME  jsr     AIFRAME
        pshs    d,x,y
        ldb     #3
EFLOOP  pshs    b
        bsr     PLAN1
        puls    b
        decb
        bpl     EFLOOP
        puls    d,x,y,pc

* B = ghost. Keep, make or drop its plan.
PLAN1   pshs    b               0,S ghost
        ldy     #GTAB
        aslb
        leay    b,y
        lda     $08,u
        anda    ,y
        lbne    PDROP           frightened: Bally's choice, no plan
        lda     $12,u
        anda    1,y
        lbne    PDROP           eyes
        ldb     ,s
        aslb
        aslb
        ldx     #$6015
        abx                     X = the ghost's record: direction, node, native Y, native X
        lda     1,x
        lbeq    PDROP           in the house
        cmpa    #$2B
        lbeq    PDROP           side tunnels
        cmpa    #$2C
        lbeq    PDROP
        ldb     #10
        mul
        ldy     [$3C,u]
        leay    d,y             Y = the corridor record: low end, high end, routes
        lda     1,x
        cmpa    #$2A
        bhi     PYAX
        ldb     3,x             nodes up to $2A run along native X ($AB88)
        lda     ,x
        cmpa    #$40
        beq     PHIGH
        cmpa    #$80
        beq     PLOW
        lbra    PDROP
PYAX    ldb     2,x             the others along native Y ($AB38)
        lda     ,x
        cmpa    #$20
        beq     PHIGH
        cmpa    #$10
        beq     PLOW
        lbra    PDROP
PHIGH   pshs    b
        lda     1,y
        suba    ,s+             A = high end - position
        lbcs    PDROP
        ldb     #$80
        pshs    b
        ldb     1,y
        bra     PNEAR
PLOW    tfr     b,a
        suba    ,y              A = position - low end
        lbcs    PDROP
        clrb
        pshs    b
        ldb     ,y
PNEAR   pshs    d               0,S distance, 1,S end position, 2,S end flag, 3,S ghost
        lda     1,x
        ora     2,s
        sta     2,s             2,S key
        pshs    x
        ldx     #PKEY
        ldb     5,s
        cmpa    b,x
        puls    x               (PULS keeps the flags)
        lbeq    PKEEP           already planned for this end
        lda     ,s
        cmpa    #8
        lbhi    PFAR            more than a tile away
        leas    -14,s           frame as NAMCO's: 0,S best distance; 2 node; 3 direction;
        ldb     17,s            4/5 target; 6/7 end tile; 8 reverse; 9 ghost; 10 record;
        stb     9,s             12 route group. 14 distance, 15 end, 16 key, 17 ghost.
        sty     10,s
        clr     12,s
        tst     16,s
        bpl     PM1
        lda     #4              the high end uses the second route group ($AC22)
        sta     12,s
PM1     lda     ,x
PTIME   jsr     REVDIR          (first stack write of a plan: decision timing starts here)
        sta     8,s
        lda     1,x
        cmpa    #$2A
        bhi     PM2
        lda     2,x
        ldb     15,s            the end along native X
        bra     PM3
PM2     lda     15,s            the end along native Y
        ldb     3,x
PM3     jsr     TILEOF
        std     6,s
        ldb     9,s
        jsr     TARGET
        std     4,s
* The AI's CHOOSE ($2966 order and ties), with the route group from the frame.
PCH     ldd     #$FFFF
        std     ,s
        clr     2,s
        clr     3,s
        ldy     #DIRTAB
PDL     lda     ,y
        cmpa    8,s
        beq     PDN
        ldx     10,s
        ldb     1,y
        addb    12,s
        ldb     b,x             next node that way; zero means no corridor
        beq     PDN
        pshs    b
        lda     7,s             end col (6,S before the push)
        adda    2,y
        ldb     8,s             end row
        addb    3,y
        leax    5,s             target (4,S before the push)
        jsr     DIST
        cmpd    1,s
        bhi     PDS             equal distance replaces the earlier choice
        std     1,s
        puls    a
        sta     2,s
        lda     ,y
        sta     3,s
        bra     PDN
PDS     leas    1,s
PDN     leay    4,y
        cmpy    #DIRTAB+16
        bne     PDL
        lda     3,s             the AI's CHEND
        bne     PDONE
        tst     8,s             dead end: allow the reversal on a second pass
        beq     PDONE
        clr     8,s
        bra     PCH
PDONE   ldb     9,s
        ldx     #PDIR
        lda     3,s
        sta     b,x
        ldx     #PNODE
        lda     2,s
        sta     b,x
        ldx     #PKEY
        lda     16,s
        sta     b,x             written last: the plan is complete
        leas    17,s
        puls    b,pc
PKEEP   leas    3,s
        puls    b,pc
PFAR    leas    3,s
PDROP   ldx     #PKEY
        ldb     ,s
        tst     b,x
        beq     PDRP1
        clr     b,x             only a held plan is written
PDRP1   puls    b,pc

* ---------------------------------------------------------------- arrival
* NAMCO's entry. B = ghost, X = corridor record, $600F = route group. A plan for this
* corridor end is committed as NAMCO would commit its own choice (A = node, B = direction,
* X = the commit address, the stack as on entry); otherwise NAMCO runs as before.
NCHECK  pshs    b,x             0,S ghost, 1,S record pointer
        aslb
        aslb
        addb    #$16
        ldb     b,u             the ghost's node
        tst     $0F,u
        beq     NC1
        orb     #$80
NC1     lda     ,s
        ldx     #PKEY
        tst     a,x             no plan: node 0 at a low end would otherwise give key 0
        beq     NCMISS
        cmpb    a,x
        bne     NCMISS
NHIT    ldx     #PNODE          (A = ghost; checked in MAME: its key is never 0 here)
        ldb     a,x
        pshs    b
        ldx     #PDIR
        ldb     a,x
        ldx     #COMMITS
        asla
        ldx     a,x
        puls    a
        leas    3,s
        jmp     ,x
NCMISS  puls    b,x
        pshs    x               NAMCO's first two instructions
        leas    -10,s
        jmp     NAMCO+4

* ---------------------------------------------------------------- display
* B = ghost. Returns A = the direction to show: the plan if there is one for the ghost's
* current corridor, else the current direction. B and X are kept.
GDIR    pshs    b,x
        ldx     #PKEY
        lda     b,x
        beq     GD1
        anda    #$7F
        pshs    a
        aslb
        aslb
        ldx     #$6016
        lda     b,x             the ghost's node
        cmpa    ,s+
        bne     GD2
        ldb     ,s
        ldx     #PDIR
        lda     b,x
        puls    b,x,pc
GD2     ldb     ,s
GD1     aslb
        aslb
        ldx     #$6015
        lda     b,x
        puls    b,x,pc

* Direction in A -> frame-1 body pattern in A. Anything but $10/$40/$80 is left.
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

* Direction in A -> returning-eyes pattern in A. Anything but $10/$40/$80 is left ($5C).
EYEPAT  cmpa    #$10
        bne     EYP1
        lda     #$E8
        rts
EYP1    cmpa    #$40
        bne     EYP2
        lda     #$EC
        rts
EYP2    cmpa    #$80
        bne     EYP3
        lda     #$F0
        rts
EYP3    lda     #$5C
        rts

* Z set if A is a returning-eyes pattern ($5C, $E8, $EC, $F0). A and B are kept.
ISEYE   cmpa    #$5C
        beq     ISE1
        cmpa    #$E8
        beq     ISE1
        cmpa    #$EC
        beq     ISE1
        cmpa    #$F0
ISE1    rts

* Step 3's selector (U = $6000; same ticks and skips as 0030) with one addition: a ghost
* whose $6012 eyes bit is set and which shows a returning-eyes pattern gets the eyes for its
* direction. A ghost showing a caught score ($6012 low bits) is still skipped, and so is an
* eyes-flagged ghost showing anything else (waiting in the pen: the pen code sets its art).
ESEL    lda     $02,u
        bita    #$03
        bne     ESDONE
        anda    #$04
        pshs    a               3,S: 0 = frame 1, 4 = frame 2
        lda     $12,u
        anda    #$F0
        pshs    a               2,S bits 7-4 = ghosts 3-0 eyes (or in the pen)
        lda     $12,u
        ldb     #$10
        mul                     B bits 7-4 = ghosts 3-0 showing a caught score
        lda     $08,u
        pshs    d               0,S frightened bits; 1,S score bits
        ldb     #$0E            ghost 3 pattern byte
ESLOOP  asl     2,s
        bcs     ESEYE
        lsr     ,s
        bcc     ESBODY
        lda     #$F4
        bra     ESADD
ESBODY  pshs    b
        lsrb
        lsrb                    pattern offset 2 + 4 * ghost -> ghost
        jsr     GDIR
        puls    b
        bsr     EDIR
ESADD   adda    3,s
        asl     1,s
        bcs     ESNEXT
        pshs    b
        jsr     WRITE
        puls    b
        bra     ESNEXT
ESEYE   lsr     ,s              this ghost's frightened bit is not used
        asl     1,s
        bcs     ESNEXT          a caught score is shown: leave it
        pshs    b
        tfr     b,a
        jsr     READ            the pattern shown (READ keeps B)
        jsr     ISEYE
        bne     ESEYX           not eyes (waiting in the pen): leave it
        lsrb
        lsrb
        jsr     GDIR            no plan for eyes: the current direction
        jsr     EYEPAT
        ldb     ,s
        jsr     WRITE
ESEYX   puls    b
ESNEXT  subb    #$04
        bpl     ESLOOP
        leas    4,s
ESDONE  jmp     SELEND

* Step 2's color and art routine with GDIR for the direction. A = color, B = SAT color
* offset ($03, $07, $0B, $0F); A, B, X and Y are preserved.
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
        jsr     ISEYE
        bne     ECOTHER
        ldb     2,s             returning eyes keep their direction; with color $04 they
        cmpb    #$04            become $FC, as 0030 made of $5C
        bne     ECWRITE
        lda     #$FC
        bra     ECWRITE
ECOTHER anda    #$5F            0030 behavior for anything else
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
ECDIR   ldb     4,s
        lsrb
        lsrb                    color offset 3 + 4 * ghost -> ghost
        jsr     GDIR
        jsr     EDIR
ECFRAME adda    ,s+
ECWRITE ldb     3,s
        decb
        jsr     WRITE
        puls    x
        puls    d,pc
* Body and frightened patterns with their frame offset, ended by 0.
EBODY   fcb     $54,0,$58,4,$F4,0,$F8,4,$D0,0,$D4,4,$D8,0,$DC,4,$E0,0,$E4,4,0
