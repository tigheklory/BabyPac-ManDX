* Settings for eyes_hybrid.asm and eyes_bitmap6.asm (bitmap eyes experiment, version 6, XOR):
* eyes go into the bitmap only for ghosts whose eyes lines meet three or more sprites in front,
* at most two ghosts at a time; one of them moves per frame (the other waits, its body held with its eyes).
BALL    EQU   0
BMAX    EQU   2
BMOVES  EQU   1
