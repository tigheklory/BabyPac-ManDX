; Prompt 0032: Namco Pac-Man ghost targeting and direction choice for Baby Pac-Man.
; Native MC6809, assembled with LWASM. Behavior source: the original Pac-Man Z80 program
; (see docs/design/0032_NATIVE_NAMCO_GHOST_AI.md and tools/ai/namco_reference.py).
;
; Coordinates are Baby Pac-Man portrait tiles: col = (184 - native Y) >> 3,
; row = (native X - 24) >> 3, both signed. Directions in Namco order right, down,
; left, up are native $10, $40, $20, $80.
;
; Each routine starts with a "block" comment; tools/ai/build_namco_ai.py places blocks
; into reclaimed ROM areas and fills each area's remainder with $FF.

U_BASE   equ   $6000
CNT      equ   $600D       ; frames counted in the current scatter/chase schedule (16 bits)
PHASE    equ   $6027       ; 0..7: even scatter, odd chase, 7 chase for good
REV      equ   $6028       ; pending reversals, bit g for ghost g
LASTF    equ   $6029       ; video IRQ counter seen by the previous frame hook
VDP_READ equ   $BC5B
; Which actor slot plays which Namco personality comes from the build spec ("defines"):
; G_SLY (Clyde), G_PIP (Pinky) and G_DIN (Inky); Binky (Blinky) is always slot 0. SC<n>C and
; SC<n>R are slot n's scatter corner. Prompt 0032: Sly 1, Pippy 2, Dinky 3.
SLYPOS   equ   $17+4*G_SLY ; Sly's native Y, X

;; block FRAME
; Replaces "LDA #$01 / JSR $BC5B" at $AA81, run once per frame while the maze is played.
FRAME   pshs  b,x,y        ; the code after $AA81 may still use them
        lda   $02,u        ; video IRQ counter
        tfr   a,b
        suba  LASTF
        stb   LASTF
        deca
        beq   FRUN         ; consecutive frame
        ldb   $08,u
        andb  #$0F
        bne   FRUN         ; a ghost-eaten pause: ghosts are frightened, keep the schedule
        tst   $16,u
        bne   FRUN         ; ghosts not put back at the start: a pause, keep the schedule
        clra               ; a new life or level (Binky's node reset to 0): start again
        clrb
        std   $0D,u        ; CNT
        std   PHASE        ; PHASE and REV
FRUN    ldb   $08,u
        andb  #$0F
        bne   FREV         ; Namco pauses the schedule while ghosts are frightened
        ldx   $0D,u        ; CNT
        leax  1,x
        stx   $0D,u
        ldy   #LIMITS
        lda   $39,u        ; level number
        cmpa  #1
        bls   FLEV
        leay  8,y
        cmpa  #4
        bls   FLEV
        leay  6,y
FLEV    ldb   PHASE
        lda   b,y          ; seconds at which this phase ends; zero: never
        beq   FREV
        ldb   #60
        mul
        cmpd  $0D,u
        bne   FREV
        inc   PHASE
        lda   #$0F         ; every phase change reverses all four ghosts
        sta   REV
FREV    lda   REV
        beq   FDONE
        jsr   REVERSE
FDONE   puls  b,x,y
        lda   #$01
        jmp   VDP_READ     ; the two instructions this hook replaced

;; block REVERSE
; Namco reverses a flagged ghost at its next tile center: here, the next frame on which its
; moving coordinate is at a tile center (low three bits 4). Frightened, eyes, in-house and
; tunnel ghosts keep the flag until they qualify.
REVERSE ldx   #$6015
        ldy   #GTAB
        ldb   #$01
RLOOP   bitb  REV
        beq   RNEXT
        lda   $08,u
        anda  ,y
        bne   RNEXT
        lda   $12,u
        anda  1,y
        bne   RNEXT
        lda   1,x          ; node: 0 in the house, $2B/$2C the side tunnels
        beq   RNEXT
        suba  #$2B
        cmpa  #1
        bls   RNEXT        ; $2B or $2C
        lda   ,x
        bita  #$30
        bne   RY
        lda   3,x
        bra   RC
RY      lda   2,x
RC      anda  #$07
        cmpa  #$04
        bne   RNEXT
        lda   ,x
        jsr   REVDIR
        sta   ,x
        pshs  b
        comb
        andb  REV
        stb   REV
        puls  b
RNEXT   leax  4,x
        leay  2,y
        aslb
        cmpb  #$10
        bne   RLOOP
        rts

;; block REVDIR
; A = direction. Returns A = the opposite direction.
REVDIR  bita  #$30
        beq   RV1
        eora  #$30
        rts
RV1     eora  #$C0
        rts

;; block SYNTH
; Bally's eyes-return steering, shared. The four original copies at $ACDC, $B056, $B45E and
; $B83E are identical except for the ghost's direction operand and the final jump, so each
; becomes "LDA dir,U / JSR SYNTH / JMP commit". A = the ghost's direction on entry; SYCHK reads
; it from the stack where the copies read dir,U. Y = [$603C] + $18, as in the copies.
SYNTH   pshs  a
        lda   $01,y
        suba  #$15
        sta   $07,u
        lda   #$58
        sta   $06,u
        lda   #$80
        sta   $10,u
        jsr   $BCBB
        beq   SY1
        bsr   SYCHK
        bne   SY4
SY1     jsr   $BD15
        bsr   SYCHK
        bne   SY4
        lda   #$20
        sta   $10,u
        jsr   $BCBB
        beq   SY3
        bsr   SYCHK
        bne   SY4
SY3     jsr   $BD15
SY4     pshs  d
        lda   #$11
        jsr   $BC5B
        sta   $07,u
        lda   #$10
        jsr   $BC5B
        sta   $06,u
        puls  d
        leas  1,s
        rts
; D = candidate. Returns $BC6F's flags for the ghost's direction, with D unchanged.
SYCHK   pshs  d
        lda   4,s
        jsr   $BC6F
        puls  d,pc

;; block NAMCO
; Entry by JMP from the per-ghost stubs: B = ghost 0-3, X = current corridor record,
; $600F = route group. Leaves by JMP to that ghost's original commit code with
; A = next node, B = direction, as $BCBB returns them.
; Frame: 0,S best distance; 2 node; 3 direction; 4/5 target col/row; 6/7 ghost col/row;
; 8 reverse direction; 9 ghost; 10 saved record pointer.
NAMCO   pshs  x
        leas  -10,s
        stb   9,s
        jsr   TARGET
        std   4,s
        ldb   9,s
        leax  $15,u
        aslb
        aslb
        abx
        lda   ,x           ; current direction
        jsr   REVDIR
        sta   8,s
        ldd   2,x          ; native Y, X
        jsr   TILEOF
        std   6,s
        jmp   CHOOSE

;; block CHOOSE
; Namco $2966: right, down, left, up; skip the reversal and closed ways; the smallest
; squared distance from the next tile to the target wins, and a later direction wins ties.
CHOOSE  ldd   #$FFFF
        std   ,s
        clr   2,s
        clr   3,s
        ldy   #DIRTAB
DLOOP   lda   ,y
        cmpa  8,s
        beq   DNEXT
        ldx   10,s
        ldb   1,y
        addb  $0F,u
        ldb   b,x          ; next node that way; zero means no corridor
        beq   DNEXT
        pshs  b
        lda   7,s          ; ghost col (6,S before the push)
        adda  2,y
        ldb   8,s          ; ghost row
        addb  3,y
        leax  5,s          ; target (4,S before the push)
        jsr   DIST
        cmpd  1,s
        bhi   DSKIP        ; equal distance replaces the earlier choice
        std   1,s
        puls  a
        sta   2,s
        lda   ,y
        sta   3,s
        bra   DNEXT
DSKIP   leas  1,s
DNEXT   leay  4,y
        cmpy  #DIRTAB+16
        bne   DLOOP
        jmp   CHEND

;; block CHEND
CHEND   lda   3,s
        bne   NDONE
        tst   8,s          ; dead end: allow the reversal on a second pass
        beq   NDONE
        clr   8,s
        jmp   CHOOSE
NDONE   ldx   #COMMITS
        ldb   9,s
        aslb
        ldx   b,x
        ldd   2,s
        leas  12,s         ; frame and saved record pointer
        jmp   ,x

;; block TARGET
; B = ghost. Returns A = target col, B = target row (signed bytes).
TARGET  lda   PHASE
        bita  #$01
        beq   TSCAT
        cmpb  #G_SLY
        beq   TSLY
        cmpb  #G_PIP
        beq   TPIP
        cmpb  #G_DIN
        beq   TDIN
        clra               ; Binky: the player's tile
        jmp   AHEAD
TPIP    lda   #4           ; Pippy: four tiles ahead
        jmp   AHEAD
TDIN    lda   #2           ; Dinky: two ahead, doubled, minus Binky
        jsr   AHEAD
        pshs  d
        ldd   $17,u
        jsr   TILEOF       ; Binky's tile
        pshs  d
        lda   2,s
        asla
        suba  ,s
        ldb   3,s
        aslb
        subb  1,s
        leas  4,s
        rts
TSLY    ldd   SLYPOS,u     ; Sly: the player, unless nearer than 8 tiles
        jsr   TILEOF
        pshs  d
        clra
        jsr   AHEAD
        leax  ,s
        pshs  d
        jsr   DIST
        cmpd  #64
        puls  d
        leas  2,s
        bhs   TRET
        ldb   #G_SLY
TSCAT   ldx   #SCATTER
        aslb
        ldd   b,x
TRET    rts

;; block AHEAD
; A = n. Returns A = col, B = row: the player's tile plus n tiles in its direction.
; Facing up, Namco's 16-bit addition also moves the point n tiles left; kept.
AHEAD   pshs  a
        ldd   $06,u        ; player native Y, X
        jsr   TILEOF
        pshs  d            ; 0,S col, 1,S row, 2,S n
        ldx   #DIRTAB
AH1     lda   ,x
        cmpa  $04,u        ; player direction
        beq   AH2
        leax  4,x
        cmpx  #DIRTAB+16
        bne   AH1
        bra   AEND
AH2     lda   2,x
        ldb   2,s
        mul                ; low byte is the signed step times n
        addb  ,s
        stb   ,s
        lda   3,x
        ldb   2,s
        mul
        addb  1,s
        stb   1,s
        lda   ,x
        cmpa  #$80
        bne   AEND
        lda   ,s
        suba  2,s
        sta   ,s
AEND    puls  d
        leas  1,s
        rts

;; block TILEOF
; A = native Y, B = native X. Returns A = portrait column (184 - Y) >> 3 and
; B = portrait row (X - 24) >> 3, each worked out in 16 bits.
TILEOF  pshs  a
        clra
        subd  #24
        bsr   SHR3
        pshs  b
        ldb   1,s
        clra
        pshs  d
        ldd   #184
        subd  ,s++
        bsr   SHR3
        tfr   b,a
        puls  b
        leas  1,s
        rts
SHR3    asra
        rorb
        asra
        rorb
        asra
        rorb
        rts

;; block DIST
; A, B = col, row of one point; X points to the other (col, row).
; Returns D = squared distance, as Namco $29EA: the square of each difference, added.
DIST    pshs  b
        ldb   ,x
        bsr   SQDIFF
        pshs  d
        lda   2,s
        ldb   1,x
        bsr   SQDIFF
        addd  ,s++
        leas  1,s
        rts
; A, B signed bytes. Returns D = (B - A)^2. The subtraction's sign comes from N and V,
; so the difference is exact over the whole signed-byte range.
SQDIFF  pshs  a
        subb  ,s+
        bge   SQ1
        negb
SQ1     tfr   b,a
        mul
        rts

;; block DIRTAB
; Direction bit, route offset, column step, row step; Namco order right, down, left, up.
DIRTAB  fcb   $10,4,1,0
        fcb   $40,3,0,1
        fcb   $20,5,-1,0
        fcb   $80,2,0,-1

;; block GTAB
; Frightened ($6008) and eyes ($6012) masks per ghost.
GTAB    fcb   $08,$10,$04,$20,$02,$40,$01,$80

;; block SCATTER
; Scatter targets (col, row) by slot: Binky top right, Sly bottom left, Pippy top left,
; Dinky bottom right.
SCATTER fcb   SC0C,SC0R,SC1C,SC1R,SC2C,SC2R,SC3C,SC3R

;; block LIMITS
; Seconds at which each phase ends (x60 frames), from Pac-Man's level tables: level 1,
; levels 2-4, 5 on. Zero: the current phase lasts. Namco's 1-frame scatter at frame 65,534
; on level 2 on is not kept.
LIMITS  fcb   7,27,34,54,59,79,84,0
        fcb   7,27,34,54,59,0
        fcb   5,25,30,50,55,0

;; block COMMITS
; Each ghost's original commit code ($ABD8, $AFCE, $B3D6, $B7B6).
COMMITS fdb   $ABD8,$AFCE,$B3D6,$B7B6
