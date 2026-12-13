; Baby Pac-Man set-1 MPU protocol routines (MC6800)
; Evidence source: verified 891-u2.732 / 891-u6.732 images.
; This is an annotated protocol excerpt, not a complete copyrighted disassembly.
;
; Key RAM:
;   $0051  one-byte MPU -> Vidiot pending slot; $FF means empty
;   $0052  one-byte Vidiot -> MPU received slot; $FF means empty
; Key PIA registers:
;   $0088/$0089  U10 port A (or DDRA) / control A
;   $008A/$008B  U10 port B (or DDRB) / control B
;   $0090/$0091  U11 port A (or DDRA) / control A

; Reset/SWI entry and IRQ discrimination.
RESET_SWI_597D:
        sei                     ; 597D: 0F
        ldaa    #$30            ; 597E: 86 30
        staa    $0091           ; 5980: 97 91  U11 CRA, CA2 low, DDRA selected
        ; reset diagnostics and PIA initialization continue at $5982

IRQ_5955:
        ldaa    $008B           ; 5955: 96 8B  U10 CRB
        bpl     CHECK_IRQ_A     ; 5957: 2A 0C
        ldab    #$34            ; 5959: C6 34
        stab    $008B           ; 595B: D7 8B
        ldaa    $008A           ; 595D: 96 8A  acknowledge/read U10 B
        cli                     ; 595F: 0E
        ldx     $506E           ; 5960: FE 50 6E
        jmp     ,x              ; 5963: 6E 00
CHECK_IRQ_A:
        ldaa    $0089           ; 5965: 96 89  U10 CRA
        bpl     BAD_IRQ_SWI     ; 5967: 2A 13
        ; CA1 service bookkeeping omitted
        ldaa    $0088           ; 5979: 96 88  acknowledge/read U10 A
        rti                     ; 597B: 3B

; PIA data-direction and port setup after destructive diagnostics.
PIA_INIT_5AF6:
        ldaa    #$38            ; 5AF6: 86 38
        staa    $0089           ; 5AF8: 97 89  U10 CRA, DDRA selected
        staa    $008B           ; 5AFA: 97 8B  U10 CRB, DDRB selected
        staa    $0091           ; 5AFC: 97 91  U11 CRA, DDRA selected
        staa    $0093           ; 5AFE: 97 93  U11 CRB, DDRB selected
        stab    $0088           ; 5B00: D7 88  U10 DDRA = $FF
        stab    $0090           ; 5B02: D7 90  U11 DDRA = $FF
        stab    $0092           ; 5B04: D7 92  U11 DDRB = $FF
        comb                    ; 5B06: 53
        stab    $008A           ; 5B07: D7 8A  U10 DDRB = $00 (input)
        ldaa    #$34            ; 5B09: 86 34
        staa    $0093           ; 5B0B: 97 93  U11 port B selected
        ldaa    #$35            ; 5B0D: 86 35
        staa    $0089           ; 5B0F: 97 89  U10 port A, CA1 IRQ enabled
        staa    $008B           ; 5B11: 97 8B  U10 port B, CB1 IRQ enabled
        deca                    ; 5B16: 4A     A = $34
        staa    $0091           ; 5B17: 97 91  U11 port A selected
        ; initialization later sets both $0051 and $0052 to $FF at $5B59-$5B5C

; Periodic transport service.  Trace callbacks report the PC after the bus
; operation, so a trace PC of $58EE corresponds to the STAA at $58EC.
PROTOCOL_SERVICE_58BF:
        clra                    ; 58BF: 4F
        staa    $0088           ; 58C0: 97 88
        sei                     ; 58C2: 0F
        ldaa    #$F7            ; 58C3: 86 F7  U11 A bit 3 low: select status
        staa    $0090           ; 58C5: 97 90
        ldaa    #$35            ; 58C7: 86 35
        staa    $0089           ; 58C9: 97 89
        ldaa    $0051           ; 58CB: B6 00 51  pending transmit byte
        tab                     ; 58CE: 16
        anda    #$F0            ; 58CF: 84 F0
        comb                    ; 58D1: 53
        andb    #$0F            ; 58D2: C4 0F
        aba                     ; 58D4: 1B
        ldab    $008A           ; 58D5: D6 8A  MAME returns ~U7A & $03
        pshb                    ; 58D7: 37
        psha                    ; 58D8: 36
        ldaa    #$FF            ; 58D9: 86 FF
        staa    $0090           ; 58DB: 97 90  stop status selection
        ldaa    $0051           ; 58DD: B6 00 51
        coma                    ; 58E0: 43     $FF means no pending byte
        pula                    ; 58E1: 32
        beq     CHECK_RECEIVE   ; 58E2: 27 16
        lsrb                    ; 58E4: 54
        lsrb                    ; 58E5: 54     outgoing-ready status -> carry
        bcs     CHECK_RECEIVE   ; 58E6: 25 12
        ldab    #$FB            ; 58E8: C6 FB  U11 A bit 2 low
        stab    $0090           ; 58EA: D7 90  assert MPU -> Vidiot latch control
        staa    $0088           ; 58EC: 97 88  write raw byte to U10 A
        nop                     ; 58EE: 01
        nop                     ; 58EF: 01
        ldaa    #$FF            ; 58F0: 86 FF
        staa    $0051           ; 58F2: B7 00 51  consume pending byte
        staa    $0090           ; 58F5: 97 90  release latch control
        coma                    ; 58F7: 43
        staa    $0088           ; 58F8: 97 88  return shared output to zero
CHECK_RECEIVE:
        ldab    $0052           ; 58FA: F6 00 52
        pula                    ; 58FD: 32     saved status
        comb                    ; 58FE: 53     $FF means receive slot occupied/closed
        bne     SERVICE_DONE    ; 58FF: 26 14
        lsra                    ; 5901: 44
        bcc     SERVICE_DONE    ; 5902: 24 11
        ldaa    #$FD            ; 5904: 86 FD  U11 A bit 1 low: select data
        staa    $0090           ; 5906: 97 90
        ldab    #$03            ; 5908: C6 03  short settling delay
RX_DELAY:
        decb                    ; 590A: 5A
        bne     RX_DELAY        ; 590B: 26 FD
        ldaa    $008A           ; 590D: 96 8A  receive Vidiot byte
        staa    $0052           ; 590F: B7 00 52
        comb                    ; 5912: 53     B was zero after delay
        stab    $0090           ; 5913: D7 90  restore U11 A to $FF
SERVICE_DONE:
        ; normal executive dispatch resumes at $5915

; Outgoing producer used throughout the MPU game code.  Callers put the byte
; in B; this routine blocks until the single pending slot becomes $FF.
QUEUE_MPU_TO_VIDIOT_5396:
        psha                    ; 5396: 36
WAIT_TX_EMPTY:
        ldaa    $0051           ; 5397: 96 51
        coma                    ; 5399: 43
        beq     STORE_TX        ; 539A: 27 02
        bra     WAIT_TX_EMPTY   ; 539C: 20 F9
STORE_TX:
        stab    $0051           ; 539E: D7 51
        pula                    ; 53A0: 32
        rts                     ; 53A1: 39

; Startup link negotiation.  The MPU queues logical $F0 and waits for logical
; $A0 from the Vidiot.  The transport routine applies the low-nibble physical
; encoding later; these constants are the protocol-level values.
LINK_INIT_53A2:
        ldaa    #$FF            ; 53A2: 86 FF
        staa    $0052           ; 53A4: 97 52  empty receive slot
QUEUE_INIT_REQUEST:
        ldab    #$F0            ; 53AF: C6 F0
        jsr     QUEUE_MPU_TO_VIDIOT_5396 ; 53B1: BD 53 96
        ldaa    $0052           ; 53BD: 96 52
        cmpa    #$A0            ; 53BF: 81 A0
        beq     LINK_READY      ; 53C1: 27 05
        coma                    ; 53C3: 43     $FF means no reply yet
        beq     QUEUE_INIT_REQUEST ; 53C4: 27 E0
        bra     LINK_INIT_53A2  ; 53C6: 20 DA  discard unexpected reply/retry
LINK_READY:
        ldaa    #$FF            ; 53C8: 86 FF
        staa    $0052           ; 53CA: 97 52
        staa    $0051           ; 53CC: 97 51

; Received-byte dispatch.  Verified classes:
;   $A1 -> $1B0D; $A2 -> $1501
;   $A4-$A7 apply masks $EF/$DE/$BC/$78 to battery RAM $0248
;   $B0-$B5 increment RAM counters $000E-$0013; $B6 only sets the common flag
;   $A3 and $A8 enter additional multi-byte paths
RX_DISPATCH_52AA:
        ldaa    $0052           ; 52AA: 96 52
        tab                     ; 52AC: 16
        comb                    ; 52AD: 53
        bne     HAVE_RX         ; 52AE: 26 03
        jmp     $536F           ; 52B0: 7E 53 6F
HAVE_RX:
        cmpa    #$A1            ; 52B3: 81 A1
        bne     CHECK_A2        ; 52B5: 26 06
        jsr     $1B0D           ; 52B7: BD 1B 0D
        jmp     CONSUME_RX      ; 52BA: 7E 53 6B
CHECK_A2:
        cmpa    #$A2            ; 52BD: 81 A2
        bne     CHECK_A4_A7     ; 52BF: 26 06
        jsr     $1501           ; 52C1: BD 15 01
        jmp     CONSUME_RX      ; 52C4: 7E 53 6B
CHECK_A4_A7:
        cmpa    #$A3            ; 52C7: 81 A3
        bls     CHECK_B0_B6     ; 52C9: 23 1B
        cmpa    #$A7            ; 52CB: 81 A7
        bhi     CHECK_B0_B6     ; 52CD: 22 17
        ; $52CF-$52E3 selects $EF/$DE/$BC/$78, ANDs $0248, then calls $5649
CHECK_B0_B6:
        cmpa    #$AF            ; 52E6: 81 AF
        bls     CHECK_A3_A8     ; 52E8: 23 1B
        cmpa    #$B6            ; 52EA: 81 B6
        bhi     CHECK_A3_A8     ; 52EC: 22 17
        ; $52F0-$5303 increments the selected counter for $B0-$B5
CHECK_A3_A8:
        ; command-specific handling continues through $5368
CONSUME_RX:
        ldaa    #$FF            ; 536B: 86 FF
        staa    $0052           ; 536D: 97 52
