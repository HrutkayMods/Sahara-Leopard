# 0.27-Route edits for the hardware-tested 0.26-Loop input only.
# Address, expected word, new word. No handler is invoked.
EDITS = (
    (0x00007ab8,0x41820014,0x41820018),  # both worker markers present
    (0x00007ad0,0x3cc00002,0x00000000),  # 0.27 success only
    (0x0000a250,0x3d200002,0x00000000),  # null table
    (0x0000a254,0x38a00408,0x00000000),  # slot outside allocation
    (0x0000a258,0x3862bae4,0x00000000),  # empty slot
    (0x0000a25c,0x3c400002,0x00000000),  # unexpected handler
    (0x0000a29c,0x3a000001,0x48000158),  # after the 0.26 header checks
    (0x0000a2c0,0x906f2ae4,0x81922ad4),  # lwz r12,0x2ad4(r18) - handler table
    (0x0000a2c4,0x4800000c,0x2c0c0000),  # cmpwi r12,0
    (0x0000a2c8,0x38020014,0x4182ff88),  # beq null
    (0x0000a2cc,0x900f2ae4,0x81322ad8),  # lwz r9,0x2ad8(r18) - allocation in bytes
    (0x0000a2d0,0x8013205c,0x38020004),  # addi r0,r2,4 - end of masked slot
    (0x0000a2d4,0x2f80ffff,0x7f804840),  # cmplw cr7,r0,r9
    (0x0000a2d8,0x409e001c,0x419dff7c),  # bgt cr7,out of bounds
    (0x0000a2dc,0x3c400002,0x7fe2602e),  # original lwzx r31,r2,r12 from 0xa410
    (0x0000a2e0,0x38800000,0x48000134),  # return to original null comparison
    (0x0000a3f8,0x4082fe78,0x40820010),  # require receive flag before original slot calculation
    (0x0000a3fc,0x7f9ee378,0x00000000),  # missing receive flag
    (0x0000a410,0x7fe2602e,0x4bfffeb0),  # guard the original indexed load
    (0x0000a418,0x41befe84,0x419efe40),  # beq cr7,empty
    (0x0000a41c,0x805e0004,0x281f93a0),  # cmplwi r31,0x93a0 - registered at 0x8d78..0x8d84
    (0x0000a420,0x38420003,0x4082fe3c),  # bne unexpected
    (0x0000a424,0x5442003a,0x3a000001),  # li r16,1 - validated route
    (0x0000a428,0x7c42f214,0x4bfffc78),  # second receive must time out
)
RANGES = (
    (0x79ec,0x7a20),
    (0x7a3c,0x7a40),
    (0x7a68,0x7a6c),
    (0x7a88,0x7a98),
    (0x7b90,0x7bfc),
    (0x74c8,0x752c),
    (0x764c,0x7758),
    (0x00007a98,0x00007ad4),
    (0x00015b50,0x00015be4),
    (0x00015608,0x00015b50),
    (0x00015488,0x00015608),
    (0x00014fc0,0x00015488),
    (0x00007c08,0x00007cf4),
    (0x0000b560,0x0000b6e0),
    (0x00008ab8,0x00008bf4),
    (0x00009f30,0x0000a42c),
)
LOOP_HASH = "1baf96175ccbaeff53fb0d7a1590e1d9d1374698da28eb7de1f4fb51c8d21e3d"
