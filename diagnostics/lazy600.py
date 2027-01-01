"""Offline generator for the 6.0.0 supervisor diagnostic instruction stream.

This produces only the project-owned PPC32 routine. Addresses refer to
the verified lab image. The simulator supplies all call and syscall
results. No loader, OS code, installer or executable image is included.
"""
import struct

ZERO = bytes(1)

def words(*values):
    return struct.pack(">%dI" % len(values), *values)

def need(condition, message):
    if not condition:
        raise ValueError(message)

LAZY600_PC=0x8094
LAZY600_END=0x8400
LAZY600_STUBS=(0x95c0,0x9c50,0x9a60)

LAZY600_NOTES=tuple(x.encode("ascii") for x in (
    "S595 stock lazy stub trial: fork\n",
    "S596 lazy wait returned matching PID and exit 46\n",
    "S597 lazy sleep 3/3, PID/status/guard OK\n"))

def lazy_code600():
    # Standalone entry at the old startup code address; no stock main path.
    # Child exits 46 directly, no exec, files, services or privileged actions.
    ops=[0x54210036,0x9421ff80]
    jumps=[]
    labels={}
    notes=[]
    def put(*w): ops.extend(w)
    def label(name): labels[name]=len(ops)
    def jump(target,op=0x48000000):
        jumps.append((len(ops),target,op))
        put(0)
    def require(reg,value,rc,op=0x40820000):
        put(0x2c000000|(reg<<16)|(value&65535))
        jump("error%d"%rc,op)
    def syscall(num,rc):
        put(0x38000000+num,0x44000002)
        jump("error%d"%rc)
    def mark(i):
        put(0x38600001)
        notes.append((len(ops),i))
        put(0,0,0x38a00000+len(LAZY600_NOTES[i]))
        syscall(4,96+i)
        require(3,len(LAZY600_NOTES[i]),96+i)
    def call(addr):
        pc=LAZY600_PC+4*len(ops)
        d=addr-pc
        need(d%4==0 and -(1<<25)<=d<(1<<25),"Invalid lazy stub displacement.")
        put(0x48000001|(d&0x03fffffc))
    def finish(rc):
        put(0x38600000+rc,0x38000001,0x44000002,0x7fe00008,0x7fe00008)
    syscall(39,87)
    require(3,2,87)
    syscall(20,87)
    require(3,3,87,0x41800000)
    mark(0)
    call(LAZY600_STUBS[0])
    require(3,0,87,0x41800000)
    jump("child",0x41820000)
    put(0x90610050,0x38c0ffff,0x90c10038,0x38810038,0x38a00000,
        0x38c05600,0x90c1003c)
    call(LAZY600_STUBS[1])
    put(0x80c10050,0x7c033000)
    jump("error88",0x40820000)
    put(0x80c10038)
    require(6,0x2e00,89)
    put(0x90610054)
    mark(1)
    put(0x3bc00003)
    label("loop")
    put(0x93c1005c,0x38600001)
    call(LAZY600_STUBS[2])
    require(3,0,90)
    put(0x80c1005c,0x7c1e3000)
    jump("error91",0x40820000)
    put(0x3bdeffff,0x2c1e0000)
    jump("loop",0x40820000)
    put(0x80c10038)
    require(6,0x2e00,95)
    put(0x80c1003c)
    require(6,0x5600,95)
    put(0x80610054,0x80c10050,0x7c033000)
    jump("error95",0x40820000)
    mark(2)
    finish(60)
    label("child")
    finish(46)
    for rc in (87,88,89,90,91,95,96,97,98):
        label("error%d"%rc)
        finish(rc)
    for pc,target,op in jumps:
        d=4*(labels[target]-pc)
        need(-32768<=d<32768,"Local branch out of range.")
        ops[pc]=op|(d&(0x03fffffc if op==0x48000000 else 0xfffc))
    start=LAZY600_PC+4*len(ops)
    for pc,i in notes:
        addr=start+sum(len(x) for x in LAZY600_NOTES[:i])
        # lis/ori r4, full address, not a signed 16-bit li.
        ops[pc]=0x3c800000|(addr>>16)
        ops[pc+1]=0x60840000|(addr&65535)
    code=words(*ops)+ZERO[:0].join(LAZY600_NOTES)
    need(LAZY600_PC+len(code)<=LAZY600_END,"Lazy diagnostic too large.")
    return code
