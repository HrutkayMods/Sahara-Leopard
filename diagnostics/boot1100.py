"""11.0.0 parent trace for offline PowerPC simulation.

The fixture is synthetic. It represents the parent from the last wait
argument through entry to the hold loop. It contains no startup switch,
file operations or Apple images. Reaching the hold in simulation tells
us nothing about the duration of a real machine's uptime.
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


def branch1100(pc,dest,link=0):
    delta=dest-pc
    need(pc%4==0 and dest%4==0 and -33554432<=delta<33554432,"Trace branch out of range.")
    return 0x48000000|(delta&0x3fffffc)|link

def trace1100(start,displaced):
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
    def prefix(line):
        for j,w in enumerate(struct.unpack(">II",line.encode("ascii"))):
            put(0x3cc00000|(w>>16),0x60c60000|(w&65535),0x90c10060+j*4)
    def line(name):
        loads.append((len(ops),4,name))
        put(0,0)
        jump("emit")
    put(displaced,0x9421ff80,0x3b800001)
    check(3,1,"bad",0x41800000)
    put(0x90610050,0x38c0ffff,0x90c10038,0x38c05600,0x90c1003c)
    put(0x38810038,0x38a00000)
    jump("call")
    label("reaped")
    # Keep the returned PID even when open clobbers the volatile registers.
    # Leave inherited descriptors alone. Open a separate console after wait.
    put(0x90610054)
    loads.append((len(ops),3,"tty"))
    put(0,0x3c800002,0x60840001,0x38a00000,0x38000005,0x44000002)
    jump("nofd")
    check(3,3,"nofd",0x41800000)
    put(0x3b830000,0x80610054)
    prefix("S1102 0x")
    label("hex")
    put(0x38e10068,0x39000008)
    label("digit")
    put(0x5463203e,0x5466073e,0x2c06000a)
    jump("decimal",0x41800000)
    put(0x38c60027)
    label("decimal")
    put(0x38c60030,0x98c70000,0x38e70001,0x3908ffff,0x2c080000)
    jump("digit",0x40820000)
    put(0x38c0000a,0x98c70000,0x387c0000,0x38810060,0x38a00011,0x38000004,0x44000002)
    jump("bad")
    check(3,17,"bad")
    put(0x80610054,0x80c10050,0x7c033000)
    jump("bad",0x40820000)
    put(0x80c10038)
    check(6,0x2e00,"bad")
    put(0x80c1003c)
    check(6,0x5600,"bad")
    put(0x3bc00005,0x93c1005c)
    label("progress")
    # r30 counts down from five. Index 5 prints K after the status
    # checks. Indices 4 through 0 print 1 through 5 after each sleep.
    progress=len(ops)
    put(0x387c0000,0,0x38a00001,0x38000004,0x44000002)
    jump("bad")
    check(3,1,"bad")
    check(30,0,"finish",0x41820000)
    label("lap")
    put(0x38600001,branch1100(pc()+4,0x9a60,1))
    check(3,0,"bad")
    put(0x80c1005c,0x7c1e3000)
    jump("bad",0x40820000)
    check(30,1,"bad",0x41800000)
    check(30,6,"bad",0x40800000)
    put(0x3bdeffff,0x93c1005c)
    jump("progress")
    label("finish")
    put(0x80c10038)
    check(6,0x2e00,"bad")
    put(0x80c1003c)
    check(6,0x5600,"bad")
    put(0x80610054,0x80c10050,0x7c033000)
    jump("bad",0x40820000)
    line("ok")
    label("bad")
    line("stop")
    label("nofd")
    line("openfail")
    label("emit")
    put(0x387c0000,0x38000004,0x44000002)
    jump("hold")
    jump("hold")
    messages={"ok":" HOLD\n","stop":" STOP\n",
              "openfail":" OPEN FAIL\n","tty":"/dev/console\0"}
    need(pc()+6<32768,"Progress range.")
    ops[progress+1]=0x389e0000|pc()
    tail="54321K".encode("ascii")
    for name in ("ok","stop","openfail","tty"):
        labels[name]=pc()+len(tail)
        tail+=messages[name].encode("ascii")
    for i,r,name in loads:
        need(4096<=labels[name]<32768,"Trace string outside low text window.")
        ops[i]=0x38000000|(r<<21)|labels[name]
        if r==4:ops[i+1]=0x38a00000+len(messages[name])
    for i,name,op in jumps:
        at=start+4*i
        delta=labels[name]-at
        if op==0x48000000:
            ops[i]=branch1100(at,labels[name])
        else:
            need(-32768<=delta<32768 and delta%4==0,"Trace condition out of range.")
            ops[i]=op|(delta&0xfffc)
    return words(*ops)+tail,labels["reaped"]


def fixture():
    """Use a synthetic parent and stub addresses intercepted by the model."""
    data = bytearray(0x8000)
    start = 0x1740
    trace, resume = trace1100(start, 0x38a00000)
    data[start-4096:start-4096+len(trace)] = trace
    data[0x70ac:0x70b8] = words(branch1100(0x80ac, start),
                                branch1100(0x80b0, 0x9c50, 1),
                                branch1100(0x80b4, resume))
    data[0x711c:0x7128] = words(0x38600001, branch1100(0x8120, 0x9a60, 1),
                                branch1100(0x8124, 0x811c))
    return bytes(data)
