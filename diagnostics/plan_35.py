"""Sahara 0.35. Emit PPC32 instructions for the private diagnostic only.
No general service dispatch. No calls into user libraries from the child.
Python 2.5 or later. All addresses are virtual addresses in the PPC slice.
"""
START, END = 0x9f30, 0xa43c
HANDLER, SIGNAL = 0x93a0, 0x1b754
MARKERS, SUCCESS = 0x7a98, 0xa434
REQUEST, QUERY = 0x21729, 0x1b3e4
def d(op,t,a,n):
    return (op<<26)|(t<<21)|(a<<16)|(n&65535)
def addi(t,a,n):return d(14,t,a,n)
def li(t,n):return addi(t,0,n)
def lis(t,n):return d(15,t,0,n)
def cmpi(a,n):return d(11,0,a,n)
def cmp(a,b):return d(31,0,a,b<<11)
def lw(t,a,n):return d(32,t,a,n)
def sw(t,a,n):return d(36,t,a,n)
def move(t,a):return addi(t,a,0)
def branch(pc,target,op=0x48000000):
    delta=target-pc
    lim=1<<(25 if op>>26==18 else 15)
    if delta%4 or not -lim<=delta<lim:raise ValueError("branch range")
    return op|(delta&(2*lim-4))

def generate():
    code={};labels={};fix=[];syscalls={};cursor=[START]
    def pc():return cursor[0]
    def emit(*ops):
        for op in ops:
            code[pc()]=op
            cursor[0]+=4
    def label(name):
        if name in labels:raise ValueError(name)
        labels[name]=pc()
    def b(name,op=0x48000000):
        fix.append((pc(),name,op));emit(0)
    def eq(name):b(name,0x41820000)
    def ne(name):b(name,0x40820000)
    def lt(name):b(name,0x41800000)
    def gt(name):b(name,0x41810000)
    def call(dest):b(dest,0x48000001)
    def sc(n,error=None):
        emit(li(0,n));syscalls[pc()]=n;emit(0x44000002)
        if error:b(error)
        else:emit(0x60000000)
    def valid(reg,bad):
        emit(addi(10,reg,1),d(10,0,10,1));b(bad,0x40810000)
    def port(reg,n,bad):
        emit(li(0,n));call("port");b(bad,0x40810000);emit(move(reg,3))
    def fields(items):
        for j,v in enumerate(items):
            if isinstance(v,str):reg=int(v[1:])
            elif j==1:
                # r5 is also the send length for the following Mach trap.
                reg=5
                emit(li(5,v))
            elif v==0:reg=31
            else:
                reg=10
                if v>32767:emit(lis(10,v>>16),d(24,10,10,v))
                else:emit(li(10,v))
            emit(sw(reg,30,4*j))
    def check(base,items,bad):
        for j,v in enumerate(items):
            if v is None:continue
            emit(lw(3,base,4*j))
            if isinstance(v,str):emit(cmp(3,int(v[1:])))
            else:emit(cmpi(3,v))
            ne(bad)
    def msg(size,recv,ms,bad,base=30,empty=False):
        if recv:
            emit(move(7,recv),li(8,ms))
            if size:call("rpc")
            else:call("receive")
        else:
            emit(move(3,base))
            if base==29:emit(li(5,size))  # response built by the handler
            call("send")
        if empty:emit(cmp(3,22))
        ne(bad)
    # r30 request/RPC, r29 response, r31 zero, r22 MACH_RCV_TIMED_OUT.
    # Keep the outgoing argument area free. No return to the service loop.
    emit(d(37,1,1,-2304),addi(30,1,128),addi(29,1,1152),li(31,0),
         lis(22,0x1000),d(24,22,22,0x4003))
    sc(20);emit(cmpi(3,2));ne("identity")
    sc(39);emit(cmpi(3,1));ne("identity")
    # Earlier launchd initialization ignores signals. Ensure wait4 can
    # collect this child. Change only the disposable PID 2 process.
    emit(li(3,20),li(4,0));call(SIGNAL);emit(cmpi(3,-1));eq("signal")
    emit(lis(18,2),lw(28,18,0x2ab4),lw(24,18,0x2aac))
    valid(28,"endpoint");valid(24,"endpoint")
    emit(cmp(28,24));eq("endpoint")
    # Check the actual registration for this port before creating the child.
    emit(0x5782d1ba,lw(12,18,0x2ad4),cmpi(12,0));eq("table")
    emit(lw(9,18,0x2ad8),addi(0,2,4),0x7f804840);b("table",0x419d0000)
    emit(0x7d42602e,d(10,0,10,HANDLER));ne("table")
    port(27,-26,"ports");port(23,-28,"ports")
    fields((0x80001513,52,"r23","r27",0,3410,1,"r28",0,0x1400,0,0,4))
    msg(52,27,2000,"set_port")
    check(30,(None,36,None,"r27",None,3510),"set_port")
    # Require both a null remote port and KERN_SUCCESS.
    emit(lw(3,30,8),lw(4,30,32),0x7c632379);ne("set_port")  # or. r3,r3,r4
    # Exact internal request 137001 and expected reply 137101.
    emit(lis(14,REQUEST>>16),d(24,14,14,REQUEST),addi(19,14,100))
    sc(2,"fork")
    emit(move(26,3));sc(20);emit(cmpi(3,2));eq("server")
    # A fork child gets fresh port names. Never use a name copied from PID 2.
    label("client")
    emit(li(18,1));lt("child_exit")
    sc(39);emit(cmpi(3,2));ne("child_exit")
    port(23,-28,"child_exit");port(27,-26,"child_exit")
    emit(li(15,0x1513))
    fields(("r15",36,"r23","r27",0,3409,0,0,4))
    msg(36,27,2000,"child_exit")
    check(30,(None,40,0,"r27",None,3509,1),"child_exit")
    emit(lw(3,30,0),cmpi(3,0));b("child_exit",0x40800000)
    emit(d(40,3,30,38),cmpi(3,0x1100));ne("child_exit")  # lhz, descriptor type and disposition
    emit(lw(28,30,28));valid(28,"child_exit")
    port(25,-26,"child_exit")
    emit(cmp(25,28));eq("child_exit");emit(cmp(25,27));eq("child_exit")
    emit(li(18,3))
    fields(("r15",24,"r28","r25",0,"r14"))
    msg(24,0,2000,"child_exit")
    emit(li(18,4))
    msg(0,25,5000,"child_exit")
    check(30,(0x1200,36,0,"r25",None,"r19",None,None,0),"child_exit")
    emit(li(18,6))
    msg(0,25,25,"child_exit",empty=True)
    emit(li(18,0))
    label("child_exit")
    emit(move(3,18));sc(1);emit(0)

    label("server")
    emit(cmpi(26,2));b("fork",0x40810000)
    # r20 holds the last attempted phase until the reply has been sent.
    emit(li(20,1))
    msg(0,24,6000,"reap")
    emit(li(20,2))
    check(30,(0x1112,24,None,"r28",None,"r14"),"reap")
    emit(lw(25,30,8));valid(25,"reap")
    emit(li(20,3),move(3,30),move(4,29))
    call(HANDLER)
    label("after_handler")
    emit(cmpi(3,1));ne("reap")  # recognized by the MIG server
    check(29,(18,36,"r25",0,None,"r19",None,None,0),"reap")
    emit(li(20,4),sw(31,29,16))
    msg(36,0,2000,"reap",29)
    emit(li(20,0))
    label("reap")
    emit(li(21,160))
    label("poll")
    emit(move(3,26),addi(4,1,96),li(5,1),li(6,0));sc(7,"waiterr")
    emit(cmp(3,26));eq("reaped")
    emit(cmpi(3,0));ne("wait")
    label("pause")
    msg(0,27,50,"timer",empty=True)
    emit(d(13,21,21,-1));gt("poll");b("timeout")
    label("waiterr")
    emit(cmpi(3,4));eq("pause");b("wait")
    label("reaped")
    emit(lw(3,1,96))
    for j in (1,3):
        emit(cmpi(3,j*256));eq("client%d"%j)
    for j in (2,3,4):
        emit(cmpi(20,j));eq("query_failure" if j==3 else "server%d"%j)
    for j in (4,6):
        emit(cmpi(3,j*256));eq("client%d"%j)
    emit(cmpi(20,1));eq("server1")
    emit(0x7c63a379);ne("status")  # or. r3,r3,r20 checks status and phase
    msg(0,24,25,"queue",empty=True)
    b(MARKERS)
    if pc()>SUCCESS:raise ValueError("main overflow %d"%((pc()-SUCCESS)//4))
    cursor[0]=0x7ae8
    # Small bounded trap helpers. The child does not enter dyld or libc.
    label("send")
    emit(li(4,17),li(6,0),li(7,0),li(8,2000));b("mach")
    label("rpc")
    emit(li(4,275));b("input")
    label("receive")
    emit(li(4,258),li(5,0))
    label("input")
    emit(move(3,30),li(6,1024))
    label("mach")
    emit(li(9,0));sc(-31);emit(cmpi(3,0),0x4e800020)

    label("port")
    syscalls[pc()]=(-26,-28)
    emit(0x44000002,0x60000000,addi(10,3,1),d(10,0,10,1),0x4e800020)
    for name in ('identity','signal','endpoint','table','ports','set_port','fork',
                 'client1','client3','client4','client6',
                 'server1','server2','server3','server4','wait','timer','timeout','status','queue'):
        label(name);emit(0)
    if pc()>0x7b90:raise ValueError("aux overflow")
    # The internal routine table covers 137000 and 137001. Permit
    # only index 1. Keep the original table reads, stack restoration,
    # request validation and reply construction. No indirect calls.
    code[0x208c]=0x4c9e0020                 # bnelr cr7
    code[0x2090]=0x1d220018                 # mulli r9,r2,24
    code[0x93c4]=addi(1,1,80)
    code[0x2010]=branch(0x2010,0x2030,0x409e0000)  # bne cr7
    code[0x2058]=cmpi(2,0x1f44)
    code[0x205c]=branch(0x205c,0x2030,0x40820000)
    code[0x2060]=branch(0x2060,0x1f44,0x48000001)
    # The original b80c routine obtains demand_port_set membership at
    # b844. Seed the out count so a missing write cannot look empty.
    # Return before any member lookup, callback, or logging. Use only
    # local diagnostic errors and the original success epilogue.
    code[0xb82c]=li(0,-1)
    code[0xb830]=sw(0,1,60)
    cursor[0]=0xb848
    emit(cmpi(3,0));ne("query_error")
    emit(lw(0,1,60),cmpi(0,0));eq(0xb978)
    emit(li(0,-35));b(0xb978)
    label("query_error")
    emit(li(0,-36));b(0xb978)
    # The reply buffer survives wait4. Only inspect it after reaping.
    label("query_failure")
    emit(lw(16,29,32),cmpi(16,-35));eq("members")
    emit(cmpi(16,-36));eq("kernel")
    b("server3")
    label("members");emit(0)
    label("kernel");emit(0)
    if pc()!=0xb88c:raise ValueError("query guard layout")
    for k,dest,op in fix:
        if isinstance(dest,str):dest=labels[dest]
        code[k]=branch(k,dest,op)
    # All edits stay inside the verified 0.34 copy.
    code[SUCCESS]=0
    code[0x7ab8]=branch(0x7ab8,SUCCESS,0x41820000)
    for a in list(range(START,END,4))+list(range(0x7ae4,0x7b90,4)):
        code.setdefault(a,0)
    return code,labels,syscalls
