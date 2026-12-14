        org     $8000

start
        bra     short_target
        lbra    long_target
        jsr     subroutine
        leax    <near_data,pcr
        leay    far_data,pcr
        ldx     #near_data
ram_reference
        ldx     >$6000
hardware_reference
        lda     >$4000

grow_site
        nop
        nop
        nop

short_target
        nop
        rts

subroutine
        lda     #$5a
        rts

long_target
        clra
        rts

near_data
        fcb     $11,$22,$33,$44

pointer_table
        fdb     subroutine
        fdb     near_data
        fdb     far_data

dispatch_table
        fdb     short_target-dispatch_table
        fdb     long_target-dispatch_table

        fill    $00,$80c2-*
far_data
        fcb     $a5,$5a,$c3,$3c

        fill    $00,$80e2-*
shrink_site
        nop

        fill    $00,$80f0-*
vector_table
        fdb     subroutine
        fdb     long_target
        fdb     short_target
        fdb     start
        fdb     subroutine
        fdb     long_target
        fdb     short_target
        fdb     start
