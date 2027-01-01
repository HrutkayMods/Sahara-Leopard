"""12.0.0 QueueBoot simulation for a synthetic PowerPC parent.

The fixture has no startup switch or disk access. All external calls
and console operations are intercepted in the tests. The synthetic
close address is a placeholder. The tests cover registration only.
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

def queue1200(start,displaced,closer):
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
    put(0x90610044)
    loads.append((len(ops),3,"tty"))
    put(0,0x3c800002,0x60840001,0x38a00000,0x38000005,0x44000002)
    jump("nofd")
    check(3,3,"nofd",0x41800000)
    def mark(name):
        loads.append((len(ops),4,name))
        put(0)
        jump("write1",0x48000001)
    def validate():
        put(0x80610044,0x80c10040,0x7c033000)
        jump("bad",0x40820000)
        put(0x80c10038)
        check(6,0,"bad")
        put(0x80c1003c)
        check(6,0x5600,"bad")
    def register():
        put(0x387a0000,0x38810050,0x38a00001,0x38c00000,0x38e00000,0x39000000)
        put(branch1200(pc(),0x9700,1))
        check(3,0,"cleanup")
    def close():
        put(0x387a0000)
        put(branch1200(pc(),closer,1))
    messages={"ok":" CLOSED HOLD\n","stop":" STOP\n",
              "tty":"/dev/console\0","q":"Q","timer":"T","sig":"S"}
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
    put(branch1200(pc(),0x9710,1))
    check(3,0,"bad",0x41800000)
    put(0x7c03e000)
    jump("bad",0x41820000)
    put(0x3b430000)
    check(3,3,"cleanup",0x41800000)
    mark("q")
    # PPC32 struct kevent at SP+80, all 20 bytes set for each call.
    put(0x38000000,0x90010050,0x90010060,0x38000001,0x90010058,
        0x3800003c,0x9001005c,0x3c00fff9,0x60000011,0x90010054)
    register()
    mark("timer")
    put(0x3800000f,0x90010050,0x3c00fffa,0x60000001,0x90010054,
        0x38000000,0x90010058,0x9001005c,0x90010060)
    register()
    mark("sig")
    close()
    check(3,0,"bad")
    jump("validate",0x48000001)
    line("ok")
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
    for name in ("ok","stop","tty","q","timer","sig"):
        labels[name]=pc()+len(tail)
        tail+=messages[name].encode("ascii")
    for i,r,name in loads:
        need(4096<=labels[name]<32768,"Trace string outside low text window.")
        ops[i]=0x38000000|(r<<21)|labels[name]
        if r==4 and name not in ("q","timer","sig"):ops[i+1]=0x38a00000+len(messages[name])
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
    trace, resume = queue1200(start, 0x38a00000, 0x9600)
    data[start-4096:start-4096+len(trace)] = trace
    data[0x70ac:0x70b8] = words(branch1200(0x80ac, start),
                                branch1200(0x80b0, 0x9c50, 1),
                                branch1200(0x80b4, resume))
    data[0x711c:0x7128] = words(0x38600001, branch1200(0x8120, 0x9a60, 1),
                                branch1200(0x8124, 0x811c))
    return bytes(data)
