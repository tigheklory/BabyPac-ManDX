* VIDEO ONLY mode (Tighe, 2026-12-20, no prompt ID): "keeps the gates to the pinball closed all
* the time and all 4 energizers are populated when each maze starts just like pac-man does."
* Chosen on the difficulty menu (difficulty_menu3.asm): DIFF = 2. Easy and Pro are unchanged.
*
* Evidence (disassembly conclusions, checked with a MAME write trace of $602C and $6042):
* - $602C bits 0 and 1 are the right and left escape routes. The maze draw erases a door only
*   when its bit is set ($93C8-$93D9), and Baby leaves through an escape only when its bit is
*   set ($A7AD, $A7D1). The MPU opens them with a command handled at $86FC-$8720, which stores
*   the new bits at $8715 at each maze start and after each pinball return (runtime: $0B, then
*   $08). The next-maze setup opens both when neither is open ($92AF-$92B8: ORA #$23); with the
*   command masked that is every new maze, so its store is masked too (a first build without
*   it let Baby escape on level 2: runtime observation).
* - $6042 holds the energizers: bits 4-7 shown, bits 0-3 still to be eaten (all four: $FF).
*   They are earned only in pinball (the MPU command at $8725-$8735). A new game clears them
*   ($8836); the next-maze setup restores the saved value ($92D1).
* Changes, in Video only:
* - $8715 and $92B8: the escape bits are cleared before they are stored, so the doors stay
*   drawn and Baby cannot leave the maze; the MPU's commands are received as before.
* - A lost life clears $6042 ($9075), and every life starts through $8836 (runtime observation,
*   MAME: 9075 then 8836 at each of five deaths). So in Video only:
*   - $8836: all four energizers for the first life of a game (VFRESH, set by the menu);
*     after a lost life the maze keeps the energizers not yet eaten, as in Pac-Man;
*   - $9075: the energizers are not cleared when a life is lost;
*   - $92D1 (a new maze): all four energizers.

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
;; code

VFRESH   EQU   $62DD   nonzero: the game's first life has not started yet (set by the menu)

VESC    pshs    b               (B, as the original leaves it, goes on to $92D4)
        ldb     DIFF
        cmpb    #2
        bne     VES1
        anda    #$FC            Video only: both escape routes stay closed
VES1    puls    b
        sta     $602C           flags from A, as STA $2C,U
        rts

VGAME   pshs    b
        ldb     DIFF
        cmpb    #2
        beq     VGA1
        clr     $6042           Easy, Pro: as the original
        puls    b,pc
VGA1    tst     VFRESH
        beq     VGA2            a lost life: the remaining energizers stay
        clr     VFRESH
        ldb     #$FF            the game's first life: all four
        stb     $6042
VGA2    puls    b,pc

VDEATH  pshs    b
        ldb     DIFF
        cmpb    #2
        beq     VDE1
        clr     $6042           Easy, Pro: as the original
VDE1    puls    b,pc

VNEXT   sta     $6042
VFULL   pshs    b
        ldb     DIFF
        cmpb    #2
        bne     VRTS
        ldb     #$FF            Video only: all four energizers
        stb     $6042
VRTS    puls    b,pc
