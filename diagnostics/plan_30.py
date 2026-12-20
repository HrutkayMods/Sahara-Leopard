# 0.30-ReplyPort changes against the confirmed 0.29-RoundTrip input.
# Address, expected word, new word. Two private ports in one process.
EDITS = (
    (0x00007ab8,0x41820020,0x41820024),  # both workers present
    (0x00007adc,0x3884baf8,0x00000000),  # 0.30 success
    (0x0000a064,0x3d200002,0x387c000c),  # r3 = address of request local port field
    (0x0000a068,0x38a00278,0x4bffdba1),  # call original receive right allocator
    (0x0000a06c,0x3862bae4,0x2c030000),  # check allocation result
    (0x0000a070,0x3c400002,0x40820020),  # allocation failed
    (0x0000a074,0x3889bf80,0x81fc000c),  # r15 = reply port name
    (0x0000a078,0x38c2ca60,0x2c0f0000),  # check for null
    (0x0000a07c,0x4800023c,0x40820008),  # continue only with nonzero name
    (0x0000a084,0x3d200002,0x7c0f8800),  # cmpw r15,r17
    (0x0000a088,0x38a0027b,0x41820010),  # reply port must differ from request port
    (0x0000a08c,0x3862bae4,0x4800031c),  # initialize request phase
    (0x0000a090,0x3c400002,0x00000000),  # stop: receive right allocation failed
    (0x0000a098,0x38c2cab0,0x00000000),  # stop: duplicate port name
    (0x0000a09c,0x4800021c,0x00000000),  # stop: unexpected reply disposition
    (0x0000a0b8,0x57bd07fa,0x2c100001),  # phase 1 expects reply
    (0x0000a0bc,0x545f07fa,0x418200fc),  # receive directly from reply port
    (0x0000a0c0,0x4182fed4,0x480000f4),  # use request port set for request and empty queue check
    (0x0000a148,0x48000260,0x4bffff1c),  # allocate private reply port after validating buffers
    (0x0000a160,0x901c000c,0x91fc000c),  # request local port = r15
    (0x0000a1b0,0x38a00000,0x48000038),  # select receive endpoint
    (0x0000a1e8,0x2f800000,0x38a00000),  # receive only
    (0x0000a1ec,0x409cfeb4,0x7de77b78),  # r7 = r15 for reply
    (0x0000a1f0,0x7fc3f378,0x4bfffec8),  # check phase
    (0x0000a238,0x7c008800,0x7c007800),  # compare received reply local port with r15
    (0x0000a338,0x2c000000,0x7c007800),  # compare handler reply destination with r15
    (0x0000a34c,0x2c000000,0x7c007800),  # compare received request return address with r15
    (0x0000a364,0x38000013,0x801c0000),  # read unmodified handler reply bits
    (0x0000a368,0x901c0000,0x28000011),  # require only MOVE_SEND
    (0x0000a36c,0x923c0008,0x4082fd30),  # reject other dispositions before send
    (0x0000a3ac,0x38000013,0x38001413),  # request: COPY_SEND to private port, MAKE_SEND for reply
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
    (0x00007a98,0x00007ae0),
    (0x00015b50,0x00015be4),
    (0x00015608,0x00015b50),
    (0x00015488,0x00015608),
    (0x00014fc0,0x00015488),
    (0x00007c08,0x00007cf4),
    (0x0000b560,0x0000b6e0),
    (0x00008ab8,0x00008bf4),
    (0x00009f30,0x0000a42c),
)
LOOP_HASH = "a26cdd358f0f1406efd295892b9fa82646da17f250dab04c93c361d758eb6e6c"
