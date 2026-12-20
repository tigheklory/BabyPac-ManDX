* VIDEO ONLY mode, second version (Tighe, 2026-12-20, no prompt ID). Replaces video_only.asm
* (kept for dx-build-09) from dx-build-10 on.
* - As video_only.asm: the escape routes stay closed; all four energizers at the game's first
*   life and at each new maze; a lost life keeps the energizers not yet eaten.
* - New: "in video only mode the enegrizers flash on the Player 1 USE JOYSTICK TO PLAY MAZE"
*   screen, which Easy and Pro do not do. Every life starts at $8836 before that screen, and the
*   blink ($BB5F-$BB6E, every 16 frames on any screen) shows whatever $6042 holds (runtime
*   observation). So $6042 now stays 0, as in the other modes, until the maze walls are drawn:
*   VSAVE holds the energizers and $93C8 (right after the walls, before the doors) puts them in.
* - New: "in the Video only mode that the fruit level advance with each level ... Level 1 is
*   Cherry, and 2nd maze is Strawberry". The fruit index $603A (0: no fruit; 1-8 the fruits,
*   1 the cherry; capped at 8 by $86D3) is loaded from the player's record at each life start
*   ($94E9-$9504) and advanced by the MPU's $C5 command ($86CF-$86D9), which the MPU sends at
*   each maze start and for the pinball side lanes (disassembly conclusion; runtime: 0 -> 1 at
*   the first maze start). In Video only both stores give the level instead, capped at 8.
*   Easy and Pro run the original instructions.
*
* Hooks: $8715, $92B8 (escapes), $8836, $9075, $92D1 (energizers, as video_only.asm but
* deferred), $93C8 (energizers in), $9501, $86D9 (fruit).

VFRESH   EQU   $62DD   nonzero: the game's first life has not started yet (set by the menu)
VSAVE    EQU   $62DE   Video only: the energizers waiting for the maze
VPEND    EQU   $62DF   nonzero: VSAVE goes into $6042 at the next maze draw

;; hook $8715
        jsr     VESC            was STA $2C,U
;; hook $92B8
        jsr     VESC            was STA $2C,U (after ORA #$23)
;; hook $8836
        jsr     VGAME           was CLR $42,U
;; hook $92D1
        jsr     VNEXT           was STA $42,U
;; hook $9075
        jsr     VDEATH          was CLR $42,U
;; hook $93C8
        jsr     VAPPLY          was LDA $2C,U
;; hook $9501
        jsr     VLOAD           was STA $3B,U
;; hook $86D9
        jsr     VFRC            was STA $3A,U
;; code

VESC    pshs    b               (B, as the original leaves it, goes on to $92D4)
        ldb     DIFF
        cmpb    #2
        bne     VES1
        anda    #$FC            Video only: both escape routes stay closed
VES1    puls    b
        sta     $602C           flags from A, as STA $2C,U
        rts

* A life starts: $6042 is cleared in every mode. In Video only the game's first life gets all
* four energizers at its maze draw; after a lost life VDEATH has already saved the rest.
VGAME   clr     $6042
        pshs    b
        ldb     DIFF
        cmpb    #2
        bne     VGA1
        tst     VFRESH
        beq     VGA1
        clr     VFRESH
        ldb     #$FF
        stb     VSAVE
        stb     VPEND
VGA1    puls    b,pc

* A life is lost: in Video only the energizers not yet eaten wait for the next maze draw.
VDEATH  pshs    b
        ldb     DIFF
        cmpb    #2
        bne     VDE1
        ldb     $6042
        stb     VSAVE
        ldb     #1
        stb     VPEND
VDE1    clr     $6042
        puls    b,pc

* A new maze: in Video only all four energizers, at its maze draw.
VNEXT   sta     $6042
        pshs    b
        ldb     DIFF
        cmpb    #2
        bne     VNX1
        clr     $6042
        ldb     #$FF
        stb     VSAVE
        stb     VPEND
VNX1    puls    b,pc

* The maze draw, after the walls: the waiting energizers go in (Video only), then the replaced
* instruction.
VAPPLY  pshs    b
        tst     VPEND
        beq     VAP1
        clr     VPEND
        ldb     DIFF
        cmpb    #2
        bne     VAP1
        ldb     VSAVE
        stb     $6042
VAP1    puls    b
        lda     $602C           flags from A, as LDA $2C,U
        rts

* The player's record is loaded (the last store, then $9504 RTS): in Video only the fruit
* follows the level.
VLOAD   sta     $603B
        pshs    a,b
        ldb     DIFF
        cmpb    #2
        bne     VLD1
        bsr     VLEVEL
        sta     $603A
VLD1    puls    a,b
        tsta                    flags from A, as STA $3B,U
        rts

* The MPU's fruit advance ($C5): in Video only the level instead.
VFRC    pshs    b
        ldb     DIFF
        cmpb    #2
        bne     VFR1
        bsr     VLEVEL
VFR1    sta     $603A
        puls    b,pc

* A = the level, at most 8.
VLEVEL  lda     $6039
        cmpa    #8
        bls     VLV1
        lda     #8
VLV1    rts
