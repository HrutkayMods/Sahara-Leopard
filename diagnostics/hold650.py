"""Offline PPC32 generators for the supervised keyboard experiments.

parent625() checks the wait result before sleeping. parent650() saves
the wait result and checks it after three sleeps. The matching test
module models external calls. This code emits only the project-owned
routine and messages. It contains no Apple executable or installer.
"""
from lazy600 import LAZY600_PC, LAZY600_END, LAZY600_STUBS, ZERO, words, need

START625=0x8128
NOTES625=tuple(x.encode("ascii") for x in (
    "S621 lazy fork: keyboard child\n",
    "S622 wait PID and exit 46 OK at SP+56\n",
    "S623 sleep 3/3, saved state OK\n"))

NOTES650=tuple(x.encode("ascii") for x in (
    "S646 direct hold: keyboard child\n",
    "S647 post-hold PID and exit 46 OK at SP+56\n",
    "S648 direct sleep 3/3, guard OK\n"))

def parent650():
    return parent625(True)

def parent625(direct=False):
    notes=NOTES650 if direct else NOTES625
    success=65 if direct else 62
    ops=[]
    labels={}
    jumps=[]
    loads=[]
    def pc(): return LAZY600_PC+4*len(ops)
    def put(*words_): ops.extend(words_)
    def label(name): labels[name]=pc()
    def jump(name,op=0x48000000):
        jumps.append((len(ops),name,op))
        put(0)
    def call(site,stub):
        need(pc()==site,"Unexpected PPC call site.")
        put(0x48000001|(stub-site))
    def check(reg,n,rc,op=0x40820000):
        put(0x2c000000|(reg<<16)|(n&65535))
        jump(rc,op)
    def address(reg,name):
        loads.append((len(ops),reg,name))
        put(0,0)
    def syscall(n,err):
        put(0x38000000+n,0x44000002)
        jump(err)
    def marker(i):
        put(0x38600001)
        address(4,i)
        put(0x38a00000+len(notes[i]))
        syscall(4,96+i)
        check(3,len(notes[i]),96+i)
    label("fork")
    call(0x8094,LAZY600_STUBS[0])
    check(3,0,87,0x41800000)
    jump("child",0x41820000)
    put(0x90610050,0x38810038,0x38a00000)
    call(0x80b0,LAZY600_STUBS[1])
    if direct:
        # Skip validation until all three sleeps have returned. Save the
        # wait PID once at 8118. The historical trial went to 811c.
        jump("save")
        while pc()<0x8118: put(0x7fe00008)
        label("save")
        put(0x90610054)
        label("loop")
    else:
        put(0x80c10050,0x7c033000)
        jump(88,0x40820000)
        put(0x80c10038)
        check(6,0x2e00,89)
        put(0x90610054)
        marker(1)
        put(0x3bc00003)
        label("loop")
        put(0x93c1005c)
        while pc()<0x811c: put(0x60000000)
    put(0x38600001)
    call(0x8120,LAZY600_STUBS[2])
    jump("back")
    need(pc()==START625,"Unexpected PPC entry.")
    put(0x54210036,0x9421ff80)
    syscall(39,87)
    check(3,2,87)
    syscall(20,87)
    check(3,3,87,0x41800000)
    marker(0)
    if direct: put(0x3bc00003,0x93c1005c)
    put(0x38c0ffff,0x90c10038,0x38c05600,0x90c1003c)
    jump("fork")
    label("back")
    check(3,0,90)
    put(0x80c1005c,0x7c1e3000)
    jump(91,0x40820000)
    if direct:
        put(0x3bdeffff,0x93c1005c,0x2c1e0000)
        jump("loop",0x40820000)
        put(0x80610054,0x80c10050,0x7c033000)
        jump(88,0x40820000)
        put(0x80c10038)
        check(6,0x2e00,89)
        put(0x80c1003c)
        check(6,0x5600,95)
        marker(1)
    else:
        put(0x3bdeffff,0x2c1e0000)
        jump("loop",0x40820000)
        put(0x80c10038)
        check(6,0x2e00,95)
        put(0x80c1003c)
        check(6,0x5600,95)
        put(0x80610054,0x80c10050,0x7c033000)
        jump(95,0x40820000)
    marker(2)
    jump(success)
    label("child")
    address(3,"path")
    address(4,"argv")
    address(5,"env")
    syscall(59,71)
    jump(71)
    for rc in (success,71,87,88,89,90,91,95,96,97,98):
        label(rc)
        put(0x38600000+rc)
        jump("exit")
    label("exit")
    put(0x38000001,0x44000002,0x7fe00008,0x7fe00008)
    for i,name,op in jumps:
        delta=labels[name]-(LAZY600_PC+4*i)
        need(-32768<=delta<32768,"Invalid local branch.")
        ops[i]=op|(delta&(0x03fffffc if op==0x48000000 else 0xfffc))
    blob=[]
    def add(k,data):
        labels[k]=pc()+sum(len(x) for x in blob)
        blob.append(data)
    for i,note in enumerate(notes): add(i,note)
    add("path",("/s650/relay" if direct else "/s625/relay").encode("ascii")+ZERO)
    environment=("DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched",
                 "DYLD_SHARED_REGION=avoid","DYLD_NO_FIX_PREBINDING=1")
    for k in environment: add(k,k.encode("ascii")+ZERO)
    add("pad",ZERO*((-sum(len(x) for x in blob))%4))
    add("argv",words(labels["path"],0))
    add("env",words(*([labels[k] for k in environment]+[0])))
    for i,r,name in loads:
        addr=labels[name]
        ops[i]=0x3c000000|(r<<21)|(addr>>16)
        ops[i+1]=0x60000000|(r<<21)|(r<<16)|(addr&65535)
    code=words(*ops)+ZERO[:0].join(blob)
    need(LAZY600_PC+len(code)<=LAZY600_END,"Parent exceeds verified text.")
    return code
