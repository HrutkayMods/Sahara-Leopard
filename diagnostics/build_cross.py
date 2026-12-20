#!/usr/bin/env python3
"""Generate the self-contained 32-bit PowerPC Sahara 0.32 lab diagnostic.
Reuses the 0.8 supervisor's PPC encoding, stack layout and Darwin trap ABI.
Requires Python 3 on a development host. The generated image stays local.
"""
import struct
from pathlib import Path
BASE=0x1000; PAGE=8192; ENTRY=0x200; DATA=0x1200; TABLE=0x1c00
def pack(*v): return struct.pack(">"+"I"*len(v),*v)
def addi(t,a,v): assert -32768<=v<=32767; return 0x38000000|t<<21|a<<16|(v&65535)
def li(t,v): return addi(t,0,v)
def lis(t,v): return 0x3c000000|t<<21|(v&65535)
def ori(t,a,v): return 0x60000000|a<<21|t<<16|(v&65535)
def cmpwi(a,v): return 0x2c000000|a<<16|(v&65535)
def cmpw(a,b): return 0x7c000000|a<<16|b<<11
def mulli(t,a,v): return 0x1c000000|t<<21|a<<16|(v&65535)
def add(t,a,b): return 0x7c000214|t<<21|a<<16|b<<11
def lwz(t,a,d): return 0x80000000|t<<21|a<<16|(d&65535)
def stw(s,a,d): return 0x90000000|s<<21|a<<16|(d&65535)
def lbz(t,a,d): return 0x88000000|t<<21|a<<16|(d&65535)

def gen():
    records = {}
    off = DATA
    def data(n, b):
        nonlocal off
        assert n not in records
        records[n] = (off,b)
        off += len(b)
    def addr(n): return BASE+records[n][0]
    data('nl', b'\n')
    records['table'] = (TABLE,b''.join(('%02x'%i).encode() for i in range(256)))
    words=[]; labels={}; fixes=[]
    def emit(*v): words.extend(v)
    def label(n): assert n not in labels; labels[n]=len(words)
    def br(n,opc=0x48000000): fixes.append((len(words),n,opc)); emit(0)
    def beq(n): br(n,0x41820000)
    def bne(n): br(n,0x40820000)
    def blt(n): br(n,0x41800000)
    def bgt(n): br(n,0x41810000)
    def sc(n,err=None):
        emit(li(0,n),0x44000002)
        if err: br(err)
        else: emit(0x60000000)
    def wr(n):
        emit(li(3,1),li(4,addr(n)),li(5,len(records[n][1]))); sc(4)
    def hexline(n,reg):
        emit(stw(reg,1,32)); wr(n)
        for i in range(4):
            emit(li(3,1),lbz(4,1,32+i),mulli(4,4,2),addi(4,4,addr("table")),li(5,2)); sc(4)
        wr("nl")
    # Message buffer r1+64, size 1024. wait status r1+16.
    M=64
    def say(s):
        key = 'msg%d'%len(records)
        data(key,(s+'\n').encode('ascii'))
        wr(key)
    def constant(r,x):
        if -32768 <= x <= 32767:
            emit(li(r,x))
        else:
            emit(lis(r,x>>16),ori(r,r,x))
    def fields(*items):
        # Numeric fields are constants. Strings like 'r30' select a register.
        for i,x in enumerate(items):
            if isinstance(x,str):
                emit(stw(int(x[1:]),1,M+4*i))
            else:
                constant(10,x)
                emit(stw(10,1,M+4*i))
    def check(offset,expected,bad):
        emit(lwz(3,1,M+offset))
        if isinstance(expected,str):
            emit(cmpw(3,int(expected[1:])))
        elif -32768 <= expected <= 32767:
            emit(cmpwi(3,expected))
        else:
            constant(10,expected)
            emit(cmpw(3,10))
        bne(bad)
    def port(r,trap,bad):
        sc(trap)
        valid(r,bad)
    def valid(r,bad):
        emit(addi(r,3,0),cmpwi(3,0)); beq(bad)
        emit(cmpwi(3,-1)); beq(bad)
    def msg(send,rcvreg,ms,bad=None):
        flags=(0x11 if send else 0)|(0x102 if rcvreg else 0)
        emit(addi(3,1,M),li(4,flags),li(5,send),li(6,1024 if rcvreg else 0),
             addi(7,rcvreg,0) if rcvreg else li(7,0),li(8,ms),li(9,0))
        sc(-31)
        if bad:
            emit(cmpwi(3,0)); bne(bad)
    def empty(reg,ms,bad):
        msg(0,reg,ms)
        constant(10,0x10004003)
        emit(cmpw(3,10)); bne(bad)
    def leave(code):
        emit(li(3,code))
        sc(1)
        emit(0)  # exit never returns
    # r29 = parent PID. r28 = private receive port. r27 = MIG reply port.
    # r30 = own task port. r26 = child PID. Never send to PID 1's ports.
    emit(addi(1,1,-2048))
    sc(20)
    emit(addi(29,3,0),cmpwi(29,2)); bne('pid')
    sc(39)
    emit(cmpwi(3,1)); bne('pid')
    say('Sahara 0.32-CrossProcess | parent PID 2')
    port(28,-26,'ports')
    port(27,-26,'ports')
    emit(cmpw(27,28)); beq('ports')
    port(30,-28,'ports')
    # task_set_special_port(own task, TASK_BOOTSTRAP_PORT, MAKE_SEND(request)).
    # Only this disposable helper and its child use this bootstrap slot.
    fields(0x80001513,52,'r30','r27',0,3410,1,'r28',0,0x1400,0,0,4)
    msg(52,27,2000,'set_rpc')
    check(20,3510,'set_reply')
    check(4,36,'set_reply')
    check(12,'r27','set_reply')
    check(32,0,'set_code')
    say('Parent: private port ready')
    sc(2,'fork')
    emit(addi(26,3,0))
    sc(20)
    emit(cmpw(3,29)); beq('parent')
    # Child obtains a name in its own IPC space. Never use a copied port name.
    emit(addi(26,3,0),cmpwi(26,2)); blt('pid'); beq('pid')
    sc(39)
    emit(cmpw(3,29)); bne('pid')
    port(30,-28,'child_ports')
    port(27,-26,'child_ports')
    fields(0x1513,36,'r30','r27',0,3409,0,0,4)
    msg(36,27,2000,'get_rpc')
    check(20,3509,'get_reply')
    check(12,'r27','get_reply')
    emit(lwz(3,1,M+4),cmpwi(3,36)); beq('get_error')
    check(4,40,'get_reply')
    emit(lwz(3,1,M),cmpwi(3,0)); br('get_reply',0x40800000) # bge, complex bit required
    check(24,1,'descriptor')
    emit(lbz(3,1,M+38),cmpwi(3,17)); bne('descriptor')
    emit(lbz(3,1,M+39),cmpwi(3,0)); bne('descriptor')
    emit(lwz(3,1,M+28)); valid(28,'descriptor')
    port(25,-26,'child_ports')
    emit(cmpw(25,28)); beq('child_ports')
    emit(cmpw(25,27)); beq('child_ports')
    say('Child: inherited send right acquired')
    # Child sends a private request carrying its PID and a send-once reply right.
    fields(0x1513,32,'r28','r25',0,0x5326,'r26','r29')
    msg(32,0,2000,'request_send')
    msg(0,25,5000,'reply_recv')
    for i,x in enumerate((0x1200,32,0,'r25',None,0x538a,'r29','r26')):
        if x is not None: check(4*i,x,'reply_field')
    empty(25,25,'reply_queue')
    say('Child: reply verified, queue empty')
    leave(0)
    label('get_error')
    emit(lwz(3,1,M+32)); br('get_code')

    label('parent')
    emit(cmpwi(26,2)); blt('fork'); beq('fork')
    emit(li(24,0))  # zero until all request and send checks pass
    msg(0,28,6000,'request_recv')
    for i,x in enumerate((0x1112,32,None,'r28',None,0x5326,'r26','r29')):
        if x is not None: check(4*i,x,'request_field')
    emit(lwz(3,1,M+8)); valid(25,'request_field')
    say('Parent: request ID and child PID verified')
    fields(18,32,'r25',0,0,0x538a,'r29','r26')
    msg(32,0,2000,'reply_send')
    emit(li(24,1))
    label('reap')
    # WNOHANG and a bounded series of 50 ms pauses on the unused MIG port.
    emit(li(23,160))
    label('poll')
    emit(addi(3,26,0),addi(4,1,16),li(5,1),li(6,0))
    sc(7,'wait_error')
    emit(cmpw(3,26)); beq('reaped')
    emit(cmpwi(3,0)); bne('wait_bad')
    label('pause')
    empty(27,50,'pause_bad')
    emit(addi(23,23,-1),cmpwi(23,0)); bgt('poll')
    emit(addi(3,26,0)); br('timeout')
    label('wait_error')
    emit(cmpwi(3,4)); beq('pause') # EINTR
    br('wait_bad')
    label('reaped')
    emit(lwz(3,1,16),cmpwi(3,0)); bne('child_status')
    emit(cmpwi(24,1)); bne('failed')
    empty(28,25,'request_queue')
    data('childpid',b'Parent: reaped child PID 0x')
    hexline('childpid',26)
    say('Sahara 0.32 PASS - cross-process Mach round trip')
    leave(0)

    # Print a failure stage and the actual unexpected value, never a target.
    failures = [
        ('pid','PID or PPID'),('ports','parent port'),('set_rpc','set RPC'),
        ('set_reply','set reply'),('set_code','set result'),('fork','fork'),
        ('child_ports','child port'),('get_rpc','get RPC'),('get_reply','get reply'),
        ('get_code','get result'),('descriptor','send right'),('request_send','send request'),
        ('reply_recv','receive reply'),('reply_field','reply field'),('reply_queue','reply queue'),
        ('request_recv','receive request'),('request_field','request field'),('reply_send','send reply'),
        ('pause_bad','wait timer'),('wait_bad','wait4'),('timeout','wait timeout, PID'),
        ('child_status','child status'),('request_queue','request queue')]
    for name,desc in failures:
        label(name)
        key='err_'+name
        data(key,('FAIL '+desc+' 0x').encode('ascii'))
        emit(addi(21,3,0),li(3,1),li(4,addr(key)),li(5,len(records[key][1])))
        sc(4)
        emit(li(20,int(name in ('request_recv','request_field','reply_send'))))
        br('err_hex')
    label('err_hex')
    data('blank',b'')
    hexline('blank',21)
    emit(cmpwi(20,1)); beq('reap')
    label('failed')
    leave(1)
    assert off <= TABLE, hex(off)
    for i,n,opc in fixes:
        d=(labels[n]-i)*4
        assert -(1<<15)<=d<1<<15
        words[i]=opc|(d&(0x03fffffc if opc==0x48000000 else 0xfffc))
    code=pack(*words)
    assert ENTRY+len(code)<=DATA,(len(code),DATA-ENTRY)
    pagezero=struct.pack(">2I16s8I",1,56,b"__PAGEZERO",0,BASE,0,0,0,0,0,0)
    text=struct.pack(">2I16s8I",1,56+2*68,b"__TEXT",BASE,PAGE,0,PAGE,5,5,2,0)
    text+=struct.pack(">16s16s9I",b"__text",b"__TEXT",BASE+ENTRY,len(code),ENTRY,2,0,0,0x80000400,0,0)
    text+=struct.pack(">16s16s9I",b"__const",b"__TEXT",BASE+DATA,PAGE-DATA,DATA,2,0,0,0,0,0)
    thread=pack(5,176,1,40,BASE+ENTRY,*([0]*39))
    cmds=pagezero+text+thread; hdr=pack(0xfeedface,18,0,2,3,len(cmds),1)
    image=bytearray(PAGE); image[:len(hdr+cmds)]=hdr+cmds
    image[ENTRY:ENTRY+len(code)]=code
    for n,(o,b) in records.items():
        assert o+len(b)<=PAGE; image[o:o+len(b)]=b
    return bytes(image),words,records,labels

if __name__=='__main__':
    image,words,_,_=gen()
    target=Path(__file__).with_name('cross-process')
    with target.open('xb') as out:
        out.write(image)
    target.chmod(0o755)
    print(target.name, len(image), 'bytes,', len(words), 'PPC instructions')
