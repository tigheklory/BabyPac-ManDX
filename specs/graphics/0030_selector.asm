* Prompt 0030 ghost pattern selector, replacing original $BB25-$BB5E (58 bytes).
* U = $6000. $12,U: low nibble = score shown, high nibble = eyes or waiting in the pen
* (bits 0 and 4 = ghost 0). $08,U: low nibble = frightened (bit 3 = ghost 0).
* Runs on the same ticks as the original and skips the same ghosts. The only new
* decision is frightened art for a ghost whose frightened bit is set.
WRITE   EQU     $BC66           byte in A, SAT offset in B, destroys B
        ORG     $BB25
        LDA     $02,U
        BITA    #$03
        BNE     DONE
        ANDA    #$04
        ADDA    #$54
        PSHS    A               body pattern for this step
        LDA     $12,U
        LDB     #$10
        MUL                     low nibble moves to the high nibble of B
        ORB     $12,U
        LDA     $08,U
        PSHS    D               0,S frightened bits; 1,S bits 7-4 = ghosts 3-0 to skip
        LDB     #$0E            ghost 3 pattern byte
LOOP    LDA     2,S
        LSR     ,S
        BCC     BODY
        ORA     #$A0            $54/$58 -> $F4/$F8
BODY    ASL     1,S
        BCS     NEXT
        PSHS    B
        JSR     WRITE
        PULS    B
NEXT    SUBB    #$04
        BPL     LOOP
        LEAS    3,S
        BRA     DONE
        NOP
        NOP
        NOP
        NOP
DONE    EQU     *
        END
