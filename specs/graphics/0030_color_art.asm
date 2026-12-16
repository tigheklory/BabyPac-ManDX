* Prompt 0030 shared routine: write a ghost color, then make its art agree.
* A = color, B = SAT color offset ($03, $07, $0B, $0F). Both are preserved.
* Color $04 selects frightened art; any other color selects body art. Eyes ($5C) are
* unchanged because it is only reached with $04 when the ghost shows a body.
READ    EQU     $BC5B           SAT offset in A, returns byte in A, keeps B
WRITE   EQU     $BC66           byte in A, SAT offset in B, destroys B
        ORG     $FC22           pattern slots $EC-$F3, never displayed
        PSHS    D
        JSR     WRITE
        LDA     1,S
        DECA                    the pattern byte is just before the color byte
        JSR     READ
        ANDA    #$5F            $F4/$F8 -> $54/$58; $54, $58 and $5C stay
        LDB     ,S
        CMPB    #$04
        BNE     BODY
        ORA     #$A0            $54/$58 -> $F4/$F8
BODY    LDB     1,S
        DECB
        JSR     WRITE
        PULS    D,PC
        END
