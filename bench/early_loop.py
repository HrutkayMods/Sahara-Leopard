"""Replay the private two-port loops in the 0.30 and 0.31 PPC images.

Start after the socket and buffer setup, with a modeled registration table
and worker markers. Interpret the captured instructions. Only three imported
functions are modeled. Nothing is mapped as host executable memory.
"""
from collections import deque


def signed(x, bits):
    sign = 1 << (bits - 1)
    return (x & (sign - 1)) - (x & sign)


def simulate(image, stubs, exchanges, flags=0, fault=""):
    assert exchanges in (1, 16)
    messages = exchanges * 2
    timeouts = 1 if exchanges == 1 else 2
    pc, lr, ctr = 0xa3e0, None, 0
    r, cr = [0]*32, [False]*32
    r[1], r[16], r[26] = 0x40000, 0x40044, 4096
    for i in (13,18,21,22,24,25):
        r[i] = 0x20000
    output, incoming = 0x50000, 0x60000
    request, reply = 0x347, 0x527
    mem = {
        r[1]+56: output, r[1]+60: incoming,
        0x22ab4: request, 0x22ad4: 0x70000, 0x22ad8: 16, 0x7000c: 0x93a0,
        0x22aac: 19, 0x22ad0: 4096, 0x22adc: flags & 1,
        0x22ae8: flags & 2, 0x22ae0: 99,
        0x22ff0: 0x5341, 0x22ff4: 0 if fault == "worker" else 0x5342,
        0x223d4: 0x85000, 0x85000: 0x231,
        0x223c4: 0x80000, 0x80000: 0, 0x80004: 1,
    }
    queue = deque()
    allocated = sent = received = calls = 0
    for _ in range(10000):
        if pc == 0x93a0:
            assert r[3:5] == [incoming,output] and lr == 0xa308 and calls == sent//2
            calls += 1
        if pc == 0xa308:
            assert r[1] == 0x40000 and r[3] == 0 and r[30:32] == [incoming,0x93a0]
            assert [mem[output+j] for j in (4,8,12,20,24,28,32)] == [
                36,reply,0,0x538a+calls-1,0,1,0xfffffed1]
        word = image.word(pc)
        if not word:
            if pc in (0x7adc,0x7ae0):
                assert sent == messages and received == messages+timeouts
                assert not queue and allocated == 1 and calls == exchanges
                assert lr == 0xa1d4 and r[16] == timeouts+1
            return pc

        nxt = pc+4
        op, t, a, b = word>>26, (word>>21)&31, (word>>16)&31, (word>>11)&31
        xo, u = (word>>1)&1023, word&65535
        imm = signed(u,16)
        if op in (14,15):
            r[t] = ((r[a] if a else 0) + (imm << (16 if op==15 else 0))) & 0xffffffff
        elif op == 21:
            assert (b,(word>>6)&31,(word>>1)&31) == (26,6,29)
            r[a] = (r[t] >> 8)*4
        elif op == 31 and xo == 23:
            assert pc == 0xa2dc and r[a]+4 <= mem[0x22ad8]
            r[t] = mem[r[a]+r[b]]
        elif word == 0x7c0802a6:
            r[0] = lr
        elif word == 0x7c0803a6:
            lr = r[0]
        elif word == 0x4e800020 or (word == 0x4d9d0020 and cr[29]):
            nxt = lr
        elif op == 37:
            mem[r[a]+imm] = r[t]
            r[a] += imm
        elif op in (46,47):
            for j in range(t,32):
                addr = r[a]+imm+4*(j-t)
                if op == 46:
                    r[j] = mem[addr]
                else:
                    mem[addr] = r[j]
        elif op == 34:
            assert imm == 3
            r[t] = mem[r[a]] & 255
        elif op == 32:
            r[t] = mem[r[a]+imm]
        elif op == 36:
            mem[r[a]+imm] = r[t]
        elif op == 24:
            r[a] = r[t] | u
        elif op == 28:
            r[a] = r[t] & u
            cr[:3] = [False,r[a]!=0,r[a]==0]
        elif op == 31 and xo == 444:
            r[a] = r[t] | r[b]
        elif op == 31 and xo == 467:
            # Bound the busy wait. The simulated markers never change.
            ctr = min(3,r[t])
        elif op in (10,11) or (op == 31 and xo in (0,32)):
            x, y = r[a], (r[b] if op==31 else u if op==10 else imm)
            if op == 11 or (op == 31 and xo == 0):
                x,y = signed(x,32),signed(y,32)
            idx = t & 28
            cr[idx:idx+3] = [x<y,x>y,x==y]
        elif op == 16:
            if t == 16:
                ctr -= 1
                take = ctr != 0
            else:
                assert t in (4,5,12,13)
                take = bool(t & 8) == cr[a]
            if take:
                nxt = pc+imm
        elif op == 18:
            dst = pc+signed(word & 0x3fffffc,26)
            if word & 1:
                lr = nxt
            if not word & 1 or dst not in stubs:
                pc = dst
                continue
            symbol = stubs[dst]
            if symbol == "_mach_port_allocate":
                assert pc == 0x7c34 and r[3:6] == [0x231,1,output+12] and allocated == 0
                allocated += 1
                ret = 3 if fault == "allocate" else 0
                if not ret:
                    mem[r[5]] = reply
            elif symbol == "___error":
                assert pc == 0x7c3c
                ret = 0x86000
            elif symbol == "_mach_msg" and pc == 0xa188:
                assert sent == received and sent < messages and r[16] == sent%2
                size = (24,36)[sent%2]
                assert r[3:10] == [output,17,size,0,0,0,0]
                msg = [mem[output+j] for j in range(0,size,4)]
                if sent%2:
                    assert msg == [17,36,reply,0,0,0x538a+sent//2,0,1,0xfffffed1]
                else:
                    assert msg == [0x1413,24,request,reply,0,0x5326+sent//2]
                sent += 1
                queue.append(msg)
                ret = 0
            else:
                assert symbol == "_mach_msg" and pc == 0xa1d0
                assert r[3:10] == [incoming,258,0,4096,(19,reply)[received%2],25,0]
                received += 1
                ret = 0x10004003
                if queue:
                    msg = queue.popleft()
                    msg[0] = 0x1111 if received%2 else 0x1100
                    msg[2],msg[3] = msg[3],msg[2]
                    if received == messages and fault == "stale":
                        msg[5] -= 1
                    for j,value in enumerate(msg):
                        mem[incoming+4*j] = value
                    ret = 0
            r[0],r[2:13] = 0x123,[0xdead]*11
            r[3] = ret
        else:
            raise AssertionError("Unsupported instruction %08x at %08x" % (word,pc))
        pc = nxt
    raise AssertionError("PowerPC loop exceeded instruction budget")
