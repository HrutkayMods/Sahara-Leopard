"""Offline 14.0.0 IPv6Boot simulation for a synthetic PPC32 parent.

This models a read-only lo0 flags query via an IPv6 datagram socket. All system calls and external branches
are intercepted by the tests. The three import targets are placeholders.
This module contains no startup switch and no operating system images.
"""
import struct

ZERO = bytes(1)


class Stop(Exception):
    pass


def need(ok, message):
    if not ok:
        raise Stop(message)


def words(*args):
    return struct.pack(">%dI" % len(args), *args)


def branch1200(pc,dest,link=0):
    delta=dest-pc
    need(pc%4==0 and dest%4==0 and -33554432<=delta<33554432,"Trace branch out of range.")
    return 0x48000000|(delta&0x3fffffc)|link

def loop1400(start,displaced,sock,query,closer):
    # Only a non-branch scalar move or immediate add can be relocated.
    need((displaced>>26==14 or (displaced>>26==31 and displaced&2047==888
         and (displaced>>21)&31==(displaced>>11)&31)),"Unknown wait setup instruction.")
    ops=[]
    labels={"hold":0x811c,"call":0x80b0}
    jumps=[]
    loads=[]
    def pc():return start+4*len(ops)
    def put(*w):ops.extend(w)
    def label(name):labels[name]=pc()
    def jump(name,op=0x48000000):
        jumps.append((len(ops),name,op))
        put(0)
    def check(r,k,name,op=0x40820000):
        put(0x2c000000|(r<<16)|(k&65535))
        jump(name,op)
    def line(name):
        loads.append((len(ops),4,name))
        put(0,0)
        jump("emit")
    put(displaced,0x9421ff80,0x3b800001)
    check(3,1,"bad",0x41800000)
    put(0x90610040,0x38c0ffff,0x90c10038,0x38c05600,0x90c1003c)
    put(0x38810038,0x38a00000)
    jump("call")
    label("reaped")
    # Keep the returned PID even when open clobbers the volatile registers.
    # Leave inherited descriptors alone. Open a separate console after wait.
    put(0x9061004c)
    loads.append((len(ops),3,"tty"))
    put(0,0x3c800002,0x60840001,0x38a00000,0x38000005,0x44000002)
    jump("nofd")
    check(3,3,"nofd",0x41800000)
    def mark(name):
        loads.append((len(ops),4,name))
        put(0)
        jump("write1",0x48000001)
    def validate():
        put(0x8061004c,0x80c10040,0x7c033000)
        jump("bad",0x40820000)
        put(0x80c10038)
        check(6,0,"bad")
        put(0x80c1003c)
        check(6,0x5600,"bad")
    def close():
        put(0x387a0000)
        put(branch1200(pc(),closer,1))
    messages={"up":" UP HOLD\n","down":" DOWN HOLD\n",
              "stop":" STOP\n","tty":"/dev/console\0","socket":"6","get":"G"}
    jump("begin")
    label("validate")
    validate()
    put(0x4e800020)
    label("write1")
    put(0x387c0000,0x38a00001,0x38000004,0x44000002)
    jump("cleanup")
    check(3,1,"cleanup")
    put(0x4e800020)
    label("begin")
    put(0x3b830000)
    jump("validate",0x48000001)
    # Socket only. No bind, connect, transmit or interface writes.
    put(0x3860001e,0x38800002,0x38a00000)
    put(branch1200(pc(),sock,1))
    check(3,0,"bad",0x41800000)
    put(0x7c03e000)
    jump("bad",0x41820000)
    put(0x3b430000)
    check(3,3,"cleanup",0x41800000)
    mark("socket")
    # Saved wait PID and sentinel flank the 32-byte ifreq. lo0 plus 29 zero bytes.
    put(0x38005a5a,0x90010070)
    put(0x3c006c6f,0x60003000,0x90010050,0x38000000)
    for offset in range(84,112,4):put(0x90010000|offset)
    # ioctl(socket, SIOCGIFFLAGS, SP+80)
    put(0x387a0000,0x3c80c020,0x60846911,0x38a10050)
    put(branch1200(pc(),query,1))
    check(3,0,"cleanup")
    mark("get")
    close()
    check(3,0,"bad")
    jump("validate",0x48000001)
    put(0x80c10070)
    check(6,0x5a5a,"bad")
    # Require the same name and IFF_LOOPBACK. Test IFF_UP separately.
    put(0x80c10050,0x3ce06c6f,0x60e73000,0x7c063800)
    jump("bad",0x40820000)
    put(0xa0c10060,0x70c70008)
    jump("bad",0x41820000)
    put(0x70c70001)
    jump("down_result",0x41820000)
    line("up")
    label("down_result")
    line("down")
    label("cleanup")
    close()
    label("bad")
    label("nofd")
    line("stop")
    label("emit")
    put(0x387c0000,0x38000004,0x44000002)
    jump("hold")
    jump("hold")
    tail=ZERO[:0]
    for name in ("up","down","stop","tty","socket","get"):
        labels[name]=pc()+len(tail)
        tail+=messages[name].encode("ascii")
    for i,r,name in loads:
        need(4096<=labels[name]<32768,"Trace string outside low text window.")
        ops[i]=0x38000000|(r<<21)|labels[name]
        if r==4 and name not in ("socket","get"):ops[i+1]=0x38a00000+len(messages[name])
    for i,name,op in jumps:
        at=start+4*i
        delta=labels[name]-at
        if op in (0x48000000,0x48000001):
            ops[i]=branch1200(at,labels[name],op&1)
        else:
            need(-32768<=delta<32768 and delta%4==0,"Trace condition out of range.")
            ops[i]=op|(delta&0xfffc)
    return words(*ops)+tail,labels["reaped"]

def fixture(start=0x1740):
    """Use a synthetic parent and stub addresses intercepted by the model."""
    data = bytearray(0x8000)
    need(0x1000 <= start <= 0x1e00 and start % 16 == 0, "Invalid fixture address.")
    trace, resume = loop1400(start, 0x38a00000, 0x9880, 0x9660, 0x9600)
    data[start-4096:start-4096+len(trace)] = trace
    data[0x70ac:0x70b8] = words(branch1200(0x80ac, start),
                                branch1200(0x80b0, 0x9c50, 1),
                                branch1200(0x80b4, resume))
    data[0x711c:0x7128] = words(0x38600001, branch1200(0x8120, 0x9a60, 1),
                                branch1200(0x8124, 0x811c))
    return bytes(data)
