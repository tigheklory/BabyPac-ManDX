; Baby Pac-Man set-1 Vidiot protocol routines (MC6809)
; Evidence source: verified U9/U10/U11/U12 set-1 ROM images.
; This is an annotated protocol excerpt, not a complete copyrighted disassembly.
;
; Runtime U register = $6000.  Relevant state relative to U:
;   +$2D/+2E  MPU->Vidiot ring producer/consumer indices
;   +$2F/+30  Vidiot->MPU ring producer/consumer indices
;   +$4A..4D  counters selected by incoming $D0-$D3
;   +$0130     MPU->Vidiot 128-byte ring
;   +$01B0     Vidiot->MPU 128-byte ring

; MC6809 vectors in the verified image:
;   FFF0=8010 FFF2=8013 FFF4=8016 FFF6=8019
;   FFF8=801C FFFA=801F FFFC=E17C FFFE=E016

; Protocol PIA U7 initialization in the post-diagnostic entry.
PIA_INIT_8091:
        lda     #$38            ; 8091: 86 38
        sta     $2001           ; 8093: B7 20 01  CRA, DDRA selected
        ldb     #$FF            ; 8096: C6 FF
        stb     $2000           ; 8098: F7 20 00  DDRA = $FF
        sta     $2003           ; 809B: B7 20 03  CRB, DDRB selected
        stb     $2002           ; 809E: F7 20 02  DDRB = $FF
        lda     #$1F            ; 80A1: 86 1F
        sta     $2001           ; 80A3: B7 20 01  port A, CA1 IRQ enabled
        lda     #$34            ; 80A6: 86 34
        sta     $2003           ; 80A8: B7 20 03  port B selected
        lda     #$03            ; 80AB: 86 03
        sta     $2000           ; 80AD: B7 20 00  both status bits idle/high
        sta     ,u              ; 80B0: A7 C4     shadow U7 port A

; After the Vidiot's destructive startup diagnostics, it consumes the incoming
; ring until the MPU's logical $F0 link request arrives, queues logical $A0 to
; the outgoing ring, and waits for the MPU to stop repeating $F0.
LINK_INIT_8123:
        jsr     DEQUEUE_MPU_8A3A ; 8123: BD 8A 3A
        cmpa    #$F0            ; 8126: 81 F0
        bne     LINK_INIT_8123   ; 8128: 26 F9
        lda     #$A0            ; 812A: 86 A0
        jsr     ENQUEUE_MPU_8A52 ; 812C: BD 8A 52
WAIT_INIT_REQUEST_END:
        jsr     DEQUEUE_MPU_8A3A ; 812F: BD 8A 3A
        cmpa    #$F0            ; 8132: 81 F0
        beq     WAIT_INIT_REQUEST_END ; 8134: 27 F9
        clr     $2A,u           ; 8136: 6F C8 2A

; Ring helpers used by link setup and gameplay code.  The periodic service at
; $A120 moves bytes between these rings and the physical latch.
DEQUEUE_MPU_8A3A:
        pshs    x,b             ; 8A3A: 34 14
WAIT_INCOMING:
        ldb     $2E,u           ; 8A3C: E6 C8 2E
        cmpb    $2D,u           ; 8A3F: E1 C8 2D
        beq     WAIT_INCOMING   ; 8A42: 27 F8
        leax    $0130,u         ; 8A44: 30 C9 01 30
        incb                    ; 8A48: 5C
        andb    #$7F            ; 8A49: C4 7F
        lda     b,x             ; 8A4B: A6 85
        stb     $2E,u           ; 8A4D: E7 C8 2E
        puls    pc,x,b          ; 8A50: 35 94

ENQUEUE_MPU_8A52:
        pshs    x               ; 8A52: 34 10
WAIT_OUTGOING_SPACE:
        ldb     $2F,u           ; 8A54: E6 C8 2F
        incb                    ; 8A57: 5C
        andb    #$7F            ; 8A58: C4 7F
        cmpb    $30,u           ; 8A5A: E1 C8 30
        beq     WAIT_OUTGOING_SPACE ; 8A5D: 27 F5
        leax    $01B0,u         ; 8A5F: 30 C9 01 B0
        sta     b,x             ; 8A63: A7 85
        stb     $2F,u           ; 8A65: E7 C8 2F
        puls    pc,x            ; 8A68: 35 90

; FIRQ/IRQ-side status update.  CA1/CA2 flags in U7 CRA determine which
; low status bit is changed, then the shadow is written back to port A.
STATUS_IRQ_A01F:
        pshs    a,b             ; A01F: 34 06
        lda     $2001           ; A021: B6 20 01
        ldb     $2000           ; A024: F6 20 00
        bita    #$80            ; A027: 85 80
        beq     CHECK_CA2       ; A029: 27 04
        orb     #$01            ; A02B: CA 01
        bra     WRITE_STATUS    ; A02D: 20 06
CHECK_CA2:
        bita    #$40            ; A02F: 85 40
        beq     STATUS_RTI      ; A031: 27 07
        andb    #$FD            ; A033: C4 FD
WRITE_STATUS:
        stb     ,u              ; A035: E7 C4
        stb     $2000           ; A037: F7 20 00
STATUS_RTI:
        puls    a,b             ; A03A: 35 06
        rti                     ; A03C: 3B

; Periodic Vidiot -> MPU transmit side.  A trace callback reports $A13E for
; the write whose actual instruction begins at $A13B.
VIDIOT_TX_A120:
        ldb     $30,u           ; A120: E6 C8 30  consumer
        cmpb    $2F,u           ; A125: E1 C8 2F  producer
        beq     CHECK_MPU_RX    ; A128: 27 1D
        lda     ,u              ; A12A: A6 C4     U7 A shadow
        lsra                    ; A12C: 44        bit 0 must be set/ready
        bcc     CHECK_MPU_RX    ; A12D: 24 18
        leax    $01B0,u         ; A12F: 30 C9 01 B0
        incb                    ; A133: 5C
        andb    #$7F            ; A134: C4 7F
        lda     b,x             ; A136: A6 85
        stb     $30,u           ; A138: E7 C8 30
        sta     >$0000          ; A13B: B7 00 00  write Vidiot->MPU latch
        lda     ,u              ; A13E: A6 C4
        anda    #$FE            ; A140: 84 FE     clear status bit 0
        sta     ,u              ; A142: A7 C4
        sta     $2000           ; A144: B7 20 00

; MPU -> Vidiot receive side.
CHECK_MPU_RX:
        ldb     $2D,u           ; A147: E6 C8 2D  producer
        incb                    ; A14A: 5C
        andb    #$7F            ; A14B: C4 7F
        cmpb    $2E,u           ; A14D: E1 C8 2E  consumer
        beq     FINISH_TICK     ; A150: 27 46     receive ring full
        lda     ,u              ; A152: A6 C4
        bita    #$02            ; A154: 85 02     no new byte if status bit 1 set
        bne     FINISH_TICK     ; A156: 26 40
        ora     #$02            ; A158: 8A 02     acknowledge/consume
        sta     ,u              ; A15A: A7 C4
        sta     $2000           ; A15C: B7 20 00
        lda     >$0000          ; A15F: B6 00 00  read MPU->Vidiot latch
        ldb     $2A,u           ; A162: E6 C8 2A
        bitb    #$20            ; A165: C5 20
        bne     ENQUEUE_GENERIC ; A167: 26 20
        cmpa    #$D0            ; A169: 81 D0
        bcs     CHECK_SOUND     ; A16B: 25 0D
        cmpa    #$D3            ; A16D: 81 D3
        bhi     CHECK_SOUND     ; A16F: 22 09
        suba    #$D0            ; A171: 80 D0
        leax    $4A,u           ; A173: 30 C8 4A
        inc     a,x             ; A176: 6C 86     increment selected counter
        bra     FINISH_TICK     ; A178: 20 1E
CHECK_SOUND:
        cmpa    #$A0            ; A17A: 81 A0
        bcs     ENQUEUE_GENERIC ; A17C: 25 0B
        cmpa    #$BF            ; A17E: 81 BF
        bhi     ENQUEUE_GENERIC ; A180: 22 07
        suba    #$A0            ; A182: 80 A0
        jsr     $8025           ; A184: BD 80 25 -> JMP $8502, sound select
        bra     FINISH_TICK     ; A187: 20 0F
ENQUEUE_GENERIC:
        leax    $0130,u         ; A189: 30 C9 01 30
        ldb     $2D,u           ; A18D: E6 C8 2D
        incb                    ; A190: 5C
        andb    #$7F            ; A191: C4 7F
        sta     b,x             ; A193: A7 85
        stb     $2D,u           ; A195: E7 C8 2D
FINISH_TICK:
        ; $A198-$A1AA restores U7 CRB/DDRB for the sound/periodic path

; Incoming $A0-$BF values are not a gameplay dispatch table.  $8025 jumps
; here; the low and high nibbles are presented sequentially through U7 B.
SOUND_SELECT_8502:
        pshs    a               ; 8502: 34 02
        ora     #$F0            ; 8504: 8A F0
        sta     $2002           ; 8506: B7 20 02
        ldb     #$3C            ; 8509: C6 3C
        stb     $2003           ; 850B: F7 20 03
        puls    a               ; 850E: 35 02
        lsra                    ; 8510: 44
        lsra                    ; 8511: 44
        lsra                    ; 8512: 44
        lsra                    ; 8513: 44
        ora     #$F0            ; 8514: 8A F0
        sta     $2002           ; 851A: B7 20 02
        ldb     #$34            ; 851D: C6 34
        stb     $2003           ; 851F: F7 20 03
        rts                     ; 8522: 39
