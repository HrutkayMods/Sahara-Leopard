# 0.29-RoundTrip changes against the confirmed 0.28-Reply input.
# Address, expected word, new word. All messages stay on one private port.
EDITS = (
    (0x00007ab8,0x4182001c,0x41820020),  # both worker markers present
    (0x00007ad8,0x3863bae4,0x00000000),  # 0.29 success
    (0x0000a110,0x2f800000,0x801e0014),  # load received ID (0x538a)
    (0x0000a114,0x409e0034,0x2800538a),  # check received ID (0x538a)
    (0x0000a118,0x80142020,0x40820150),  # unexpected received ID (0x538a)
    (0x0000a11c,0x2f800000,0x4800025c),  # check error code
    (0x0000a148,0x38000013,0x48000260),  # set phase before sending the request
    (0x0000a190,0x4082001c,0x40820224),  # distinguish send errors
    (0x0000a194,0x3a000000,0x60000000),  # preserve phase after each send
    (0x0000a19c,0x38c2cb1c,0x00000000),  # stop: unexpected received remote port (null)
    (0x0000a1a0,0x4bffcff9,0x00000000),  # stop: unexpected received complex bit
    (0x0000a20c,0x2c100001,0x2c100002),  # empty queue counts only after reply verified
    (0x0000a220,0x4bffd159,0x2c100001),  # phase 1: expect reply
    (0x0000a224,0x4bfffe7c,0x4082008c),  # reject any further message
    (0x0000a228,0x80152adc,0x801e0004),  # load received size (36)
    (0x0000a22c,0x2f800000,0x28000024),  # check received size (36)
    (0x0000a230,0x419efe70,0x40820030),  # unexpected received size (36)
    (0x0000a234,0x7c0903a6,0x801e000c),  # load received local port (r17)
    (0x0000a238,0x7c0c0378,0x7c008800),  # check received local port (r17)
    (0x0000a23c,0x4e800421,0x40820028),  # unexpected received local port (r17)
    (0x0000a240,0x4bfffe60,0x4bfffed0),  # check reply ID
    (0x0000a260,0x3889bf80,0x00000000),  # stop: unexpected received size (36)
    (0x0000a264,0x38c2cb70,0x00000000),  # stop: unexpected received local port (r17)
    (0x0000a268,0x4bffcf31,0x00000000),  # stop: unexpected received ID (0x538a)
    (0x0000a26c,0x4bfffe34,0x00000000),  # stop: unexpected received error (-303)
    (0x0000a274,0x4082003c,0x4082ffac),  # non-request phase, never re-enter handler
    (0x0000a2a0,0x4bfffe00,0x801e0000),  # load received complex bit
    (0x0000a2a4,0x38a0041c,0x2c000000),  # check received complex bit
    (0x0000a2a8,0x3862bae4,0x4180fef8),  # unexpected received complex bit
    (0x0000a2ac,0x3c400002,0x48000154),  # all reply checks passed
    (0x0000a2e4,0x3862cbb4,0x801e0008),  # load received remote port (null)
    (0x0000a2e8,0x4801123d,0x2c000000),  # check received remote port (null)
    (0x0000a2ec,0x4bffd1dd,0x4082feb0),  # unexpected received remote port (null)
    (0x0000a2f0,0x9073205c,0x4bffffb0),  # require a simple reply
    (0x0000a344,0x4bfffd5c,0x48000020),  # after in-memory validation, deliver to our own port
    (0x0000a364,0x7fc3f378,0x38000013),  # copy send to fixed private port
    (0x0000a368,0x901e0008,0x901c0000),  # set simple header bits
    (0x0000a36c,0x48011039,0x923c0008),  # use only the original private destination r17
    (0x0000a370,0x801c0008,0x38a00024),  # 36 bytes
    (0x0000a374,0x2f800000,0x4bfffdfc),  # reuse bounded send, no reply port
    (0x0000a378,0x409e0014,0x801e0020),  # load received error (-303)
    (0x0000a37c,0x7fc0f378,0x2c00fed1),  # check received error (-303)
    (0x0000a380,0x7f9ee378,0x4082feec),  # unexpected received error (-303)
    (0x0000a384,0x7c1c0378,0x4bffff60),  # check reply header
    (0x0000a3a8,0x4bfffcfc,0x3a000000),  # phase 0: expect request
    (0x0000a3ac,0x7fc0f378,0x38000013),  # same private send disposition
    (0x0000a3b0,0x63a20011,0x4bfffd9c),  # finish preparing request
    (0x0000a3b4,0x7f9ee378,0x2c100000),  # request phase?
    (0x0000a3b8,0x7c1c0378,0x4182fdf4),  # request send failed
    (0x0000a3bc,0x4bfffce8,0x00000000),  # reply send failed
    (0x0000a400,0x7ffcfb78,0x3a000002),  # phase 2: expect timeout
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
    (0x00007a98,0x00007adc),
    (0x00015b50,0x00015be4),
    (0x00015608,0x00015b50),
    (0x00015488,0x00015608),
    (0x00014fc0,0x00015488),
    (0x00007c08,0x00007cf4),
    (0x0000b560,0x0000b6e0),
    (0x00008ab8,0x00008bf4),
    (0x00009f30,0x0000a42c),
)
LOOP_HASH = "893244ceed25fb2b0c81f428492f4541199543b5411c800bb96ff97bc34a85c9"
