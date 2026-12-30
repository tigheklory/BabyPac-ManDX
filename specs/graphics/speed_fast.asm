* DX 1.2 SPEED setting, FAST (Tighe, 2026-12-30): "The Speed should match the speed mod that
* pac-man and ms pac-man have." docs/design/SPEED_MODE_RESEARCH.md: the speed-up (pacmanf,
* mspacmnf) makes Pac-Man skip his dot delay and speed pattern, so he moves 2 pixels every frame
* (runtime observation, MAME); the ghosts are unchanged.
*
* Baby's step (disassembly conclusions, confirmed by runtime observation in MAME, original ROMs):
* - Once per frame the maze routine reads Baby's position back from sprite 4 ($A696-$A6A2), then
*   decides at $A6A4: if $6008's low 4 bits are set (an energizer sets them) or the frame count
*   $6002's low 4 bits are not 0, Baby steps ($A6B2); otherwise not ($AA81). So Baby moves 1 pixel
*   on 15 frames of 16, and on every frame while frightening ghosts. There is no dot delay.
* - The step moves 1 pixel ($A6EE INCA / $A701 DECA; $A98x for the other axis) and every path of
*   it ends at $AA81, where the ghosts' part of the routine begins (in DX: JSR EFRAME, the eyes
*   and Namco AI frame step, eyes_returning2.asm).
*
* FAST, during a game (SSPEED, settings_menu.asm; $602B bit 7): Baby steps on every frame
* (SGATE) and the step runs twice per frame (SFRAME: the first arrival at $AA81 goes back to
* $A696 once; the second goes on to EFRAME). Baby moves 2 pixels every frame, as Pac-Man in the
* speed-up. The ghosts' part runs once per frame, so the ghosts are unchanged. NORMAL runs the
* original instructions.
*
* SSPEED is defined in settings_menu.asm.
SREP     EQU   $62F5   nonzero: Baby's second step of this frame is running

;; hook $A6A4
        jmp     SGATE           was LDA 8,U / ANDA #$0F (U = $6000)
        nop
;; code

SGATE   tst     SSPEED
        beq     SGT1
        tst     $602B
        bpl     SGT1
        jmp     $A6B2           FAST: Baby steps on every frame
SGT1    lda     8,u             the replaced instructions; BNE $A6B2 follows at $A6A8
        anda    #$0F
        jmp     $A6A8

* Called from $AA81 (JSR) at the end of every path of Baby's step.
SFRAME  tst     SSPEED
        beq     SFR9
        tst     $602B
        bpl     SFR9
        tst     SREP
        bne     SFR8
        inc     SREP            FAST, first step done: run it once more from $A696
        leas    2,s             (the JSR's return; $A696 is reached at the same stack depth)
        jmp     $A696
SFR8    clr     SREP
SFR9    jmp     EFRAME          then $AA84, as before
