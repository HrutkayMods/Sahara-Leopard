# 0.31-Series changes against the confirmed 0.30-ReplyPort input.
# Address, expected word, new word. Two private ports in one process.
EDITS = (
    (0x00007ab8,0x41820024,0x41820028),  # both worker markers present
    (0x00007ae0,0x38c6beec,0x00000000),  # 0.31 success
    (0x00009fc0,0x3d200002,0x39c05326),  # li r14,0x5326 (first request ID)
    (0x00009fc4,0x38a0026e,0x3a6e0064),  # addi r19,r14,100 (expected reply ID)
    (0x00009fc8,0x3862bae4,0x480003e0),  # reuse request preparation, phase 0
    (0x00009fcc,0x3c400002,0x2c100002),  # cmpwi r16,2 (request queue check)
    (0x00009fd0,0x3889bf80,0x4082024c),  # premature timeout
    (0x00009fd4,0x38c2c9d0,0x3a000003),  # li r16,3
    (0x00009fd8,0x4bffd1c1,0x480000c8),  # last receive on reply port
    (0x0000a010,0x3d200002,0x39ce0001),  # addi r14,r14,1
    (0x0000a014,0x38a00272,0x280e5336),  # cmplwi r14,0x5336 (exclusive limit)
    (0x0000a018,0x3862bae4,0x4180ffac),  # another request
    (0x0000a01c,0x3c400002,0x40820008),  # counter overflow
    (0x0000a020,0x3889bf80,0x480003e0),  # phase 2 after 16 replies
    (0x0000a024,0x38c2ca18,0x00000000),  # stop on counter overflow
    (0x0000a08c,0x4800031c,0x4bffff34),  # initialize once after allocating distinct ports
    (0x0000a0b8,0x2c100001,0x72000001),  # andi. r0,r16,1
    (0x0000a0bc,0x418200fc,0x408200fc),  # odd phases use reply port
    (0x0000a114,0x2800538a,0x7c009800),  # cmpw r0,r19 (received reply ID)
    (0x0000a168,0x38005326,0x380e0000),  # r0 = current request ID
    (0x0000a20c,0x2c100002,0x2c100003),  # only phase 3 timeout goes to worker checks
    (0x0000a210,0x4082000c,0x4082fdbc),  # check other timeout
    (0x0000a294,0x28005326,0x7c007000),  # cmpw r0,r14 (received request ID)
    (0x0000a2ac,0x48000154,0x4bfffd64),  # advance only after all reply checks
    (0x0000a320,0x2800538a,0x7c009800),  # cmpw r0,r19 (generated reply ID)
)
REPLY_RANGES = (
    (0x2078,0x2094),
    (0x6efc,0x6f14),
    (0x93a0,0x9428),
    (0x6608,0x66c0),
)
RANGES = REPLY_RANGES + (
    (0x79ec,0x7a20),
    (0x7a3c,0x7a40),
    (0x7a68,0x7a6c),
    (0x7a88,0x7a98),
    (0x7b90,0x7bfc),
    (0x74c8,0x752c),
    (0x764c,0x7758),
    (0x00007a98,0x00007ae4),
    (0x00015b50,0x00015be4),
    (0x00015608,0x00015b50),
    (0x00015488,0x00015608),
    (0x00014fc0,0x00015488),
    (0x00007c08,0x00007cf4),
    (0x0000b560,0x0000b6e0),
    (0x00008ab8,0x00008bf4),
    (0x00009f30,0x0000a42c),
)
LOOP_HASH = "d9efec81e184fca97cd6534848f20847276f669110b9597d310ddda7aa39ae05"
