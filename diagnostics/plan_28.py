# 0.28-Reply edits for the tested 0.27-Route input only.
# Address, expected word, new word. Private rejection path only.
EDITS = (
    (0x00002090,0x1d220018,0x00000000),  # recognized request path disabled
    (0x0000665c,0x1c420018,0x00000000),  # recognized request path disabled
    (0x00006f10,0x1d220018,0x00000000),  # recognized request path disabled
    (0x00007ab8,0x41820018,0x4182001c),  # both workers present
    (0x00007ad4,0x38a000bf,0x00000000),  # 0.28 success
    (0x000093c4,0x38210050,0x00000000),  # recognized request path disabled
    (0x000093f0,0x38210050,0x00000000),  # recognized request path disabled
    (0x0000a124,0x281a0020,0x281a0024),  # require at least 36 bytes
    (0x0000a304,0x00000000,0x4bfff09d),  # direct bl to private handler only
    (0x0000a30c,0x409e001c,0x409e0080),  # require false return
    (0x0000a310,0x801e0014,0x801c0004),  # load reply size (36)
    (0x0000a314,0x2f800046,0x28000024),  # check reply size (36)
    (0x0000a318,0x409e0010,0x40820078),  # fail on unexpected reply size (36)
    (0x0000a31c,0x7fc3f378,0x801c0014),  # load reply ID (0x5326 + 100)
    (0x0000a320,0x7f84e378,0x2800538a),  # check reply ID (0x5326 + 100)
    (0x0000a324,0x4bffcb21,0x40820070),  # fail on unexpected reply ID (0x5326 + 100)
    (0x0000a328,0x801c0000,0x801c0020),  # load return code (-303)
    (0x0000a32c,0x2f800000,0x2c00fed1),  # check return code (-303)
    (0x0000a330,0x419c0040,0x40820068),  # fail on unexpected return code (-303)
    (0x0000a334,0x801c0020,0x801c0008),  # load reply destination (null)
    (0x0000a338,0x2f80fecf,0x2c000000),  # check reply destination (null)
    (0x0000a33c,0x409e0010,0x40820060),  # fail on unexpected reply destination (null)
    (0x0000a340,0x38000000,0x3a000001),  # mark rejection verified
    (0x0000a344,0x901c0008,0x4bfffd5c),  # receive only, require timeout
    (0x0000a348,0x48000028,0x801e0008),  # load request reply port
    (0x0000a34c,0x2f800000,0x2c000000),  # check request reply port
    (0x0000a350,0x419e0020,0x40820050),  # fail on unexpected request reply port
    (0x0000a358,0x2f800000,0x2c000000),  # check complex bit
    (0x0000a35c,0x409c0014,0x41800048),  # fail on unexpected complex bit
    (0x0000a360,0x38000000,0x4bffff98),  # use original argument setup
    (0x0000a38c,0x881c0003,0x00000000),  # handler unexpectedly accepted request
    (0x0000a390,0x63a20001,0x00000000),  # invalid reply size (36)
    (0x0000a394,0x2f800012,0x00000000),  # invalid reply ID (0x5326 + 100)
    (0x0000a398,0x409e0014,0x00000000),  # invalid return code (-303)
    (0x0000a39c,0x7fc0f378,0x00000000),  # invalid reply destination (null)
    (0x0000a3a0,0x7f9ee378,0x00000000),  # invalid request reply port
    (0x0000a3a4,0x7c1c0378,0x00000000),  # invalid complex bit
    (0x0000a424,0x3a000001,0x4bffff24),  # after exact handler match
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
    (0x00007a98,0x00007ad8),
    (0x00015b50,0x00015be4),
    (0x00015608,0x00015b50),
    (0x00015488,0x00015608),
    (0x00014fc0,0x00015488),
    (0x00007c08,0x00007cf4),
    (0x0000b560,0x0000b6e0),
    (0x00008ab8,0x00008bf4),
    (0x00009f30,0x0000a42c),
)
LOOP_HASH = "4b502a489a3bfe2bf88b2dec0fc9201838ddf1bf7383a16444e290d47b365240"
