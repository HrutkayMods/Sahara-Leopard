#!/usr/bin/env python3
"""Build standalone PPC Mach-O exception supervisors for a console shell.
No C runtime or dyld is linked. No binary is modified by the probes.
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
def gen(selftest=False, variant="control", interactive=True):
    assert variant in ("control","patched")
    interactive = interactive and not selftest
    records={}; off=DATA
    def data(n,b):
        nonlocal off
        off=(off+3)&~3; records[n]=(off,b); off+=len(b)
    for n,b in [("console",b"/dev/console\0"),("bash",b"./faulttarget\0" if selftest else b"/bin/bash\0"),("dashc",b"-c\0"),
       ("cmd",b"printf 'Sahara Leopard: BASH PASS\\n'\0"),
       ("noprofile",b"--noprofile\0"),("norc",b"--norc\0"),("noediting",b"--noediting\0"),("interactive",b"-i\0"),
       ("envstr1",b"DYLD_PRINT_LIBRARIES=1\0"),("envstr2",b"DYLD_PRINT_INITIALIZERS=1\0"),
       ("envstr3",("DYLD_LIBRARY_PATH=/SaharaCompat07/"+variant+"\0").encode("ascii")),
       ("envstr4",b"DYLD_SHARED_REGION=avoid\0"),("envstr5",b"DYLD_NO_FIX_PREBINDING=1\0"),("envstr6",b"DYLD_PRINT_SEGMENTS=1\0"),
       ("envstr7",b"TERM=dumb\0"),("envstr8",("PS1=Sahara"+("G3" if variant=="patched" else "G4")+"# \0").encode("ascii")),
       ("envstr9",b"PATH=/bin:/sbin:/usr/bin:/usr/sbin\0"),("envstr10",b"HOME=/var/root\0"),
       ("envstr11",b"HISTFILE=/dev/null\0"),("envstr12",b"HISTSIZE=0\0"),("envstr13",b"LC_ALL=C\0"),
       ("intro",("Sahara Leopard 0.8: "+variant+" console shell test\n").encode("ascii")),
       ("consoleerr",b"Console open/dup2 errno: 0x"),("consoleok",b"Sahara Leopard: console read/write attached\n"),
       ("setup",b"Exception port setup OK\n"),("seterr",b"Exception setup error: 0x"),
       ("child",b"Child: "+(b"executing static faulttarget\n" if selftest else b"starting interactive /bin/bash\n" if interactive else b"attempting /bin/bash\n")),
       ("expected",b"Expected self-test PC: 0x"),
       ("forkerr",b"fork errno: 0x"),("execerr",b"execve errno: 0x"),
       ("caught",b"Mach exception received\n"),("pc",b"Fault PC (SRR0): 0x"),
       ("srr1",b"SRR1: 0x"),("lr",b"LR: 0x"),("code",b"Exception code: 0x"),
       ("subcode",b"Exception subcode: 0x"),("badmsg",b"Unexpected exception message; terminating child\n"),
       ("receiveerr",b"Mach receive error: 0x"),("replyerr",b"Mach reply error: 0x"),
       ("waiterr",b"wait4 errno: 0x"),("status",b"Raw wait status: 0x"),
       ("nocapture",b"No exception message captured\n"),("timeout",b"Child timed out; sending SIGKILL\n"),
       ("done",b"Sahara Leopard: supervisor finished\n"),("nl",b"\n")]:
        data(n,b)
    def addr(n): return BASE+records[n][0]
    if selftest:
        data("argv",pack(addr("bash"),0)); data("env",pack(0))
    elif interactive:
        data("argv",pack(addr("bash"),addr("noprofile"),addr("norc"),addr("noediting"),addr("interactive"),0))
        data("env",pack(*([addr("envstr%d"%i) for i in range(1,14)]+[0])))
    else:
        data("argv",pack(addr("bash"),addr("dashc"),addr("cmd"),0))
        data("env",pack(*([addr("envstr%d"%i) for i in range(1,7)]+[0])))
    assert off<=TABLE
    records["table"]=(TABLE,b"".join(("%02x"%i).encode() for i in range(256)))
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
    def setword(offset,word):
        emit(lis(8,word>>16),ori(8,8,word&65535),stw(8,1,M+offset))
    def machmsg(option,send,recv,portreg,timeout):
        emit(addi(3,1,M),li(4,option),li(5,send),li(6,recv),
             addi(7,portreg,0) if portreg else li(7,0),li(8,timeout),li(9,0))
        sc(-31)
    # Parent registers: 29 parent PID, 28 exception receive name, 27 reply name,
    # 26 child PID, 25 state ptr, 24 timeout counter, 23 capture flag, 22 exit.
    emit(addi(1,1,-2048))
    sc(20); emit(addi(29,3,0),cmpwi(29,1)); bne("ready")
    # O_RDWR on /dev/console and dup2 for keyboard input as well as output.
    emit(li(3,addr("console")),li(4,2),li(5,0)); sc(5,"console_error")
    emit(addi(30,3,0))
    for fd in (0,1,2):
        emit(addi(3,30,0),li(4,fd)); sc(90,"console_error")
    emit(cmpwi(30,2)); blt("console_attached"); beq("console_attached")
    emit(addi(3,30,0)); sc(6)
    label("console_attached"); wr("consoleok")
    label("ready"); wr("intro")
    sc(-26); emit(addi(28,3,0),cmpwi(28,0)); beq("setup_error")
    sc(-26); emit(addi(27,3,0),cmpwi(27,0)); beq("setup_error")
    sc(-28); emit(addi(30,3,0),cmpwi(30,0)); beq("setup_error")
    # task_set_exception_ports (3413). Complex message, one port descriptor.
    # Header: COPY_SEND task, MAKE_SEND_ONCE reply. Descriptor MAKE_SEND.
    for offset,value in [(0,0x80001513),(4,60),(16,0),(20,3413),(24,1),
                         (32,0),(36,0x00001400),(40,0),(44,0),(48,4),(52,2),(56,1)]:
        setword(offset,value)
    emit(stw(30,1,M+8),stw(27,1,M+12),stw(28,1,M+28))
    machmsg(3|0x10|0x100,60,1024,27,2000)
    emit(cmpwi(3,0)); bne("setup_error")
    emit(lwz(3,1,M+20),cmpwi(3,3513)); bne("setup_error")
    emit(lwz(3,1,M+4),cmpwi(3,36)); bne("setup_error")
    emit(lwz(3,1,M+32),cmpwi(3,0)); bne("setup_error")
    wr("setup")
    if selftest:
        emit(li(30,BASE+ENTRY)); hexline("expected",30)
    sc(2,"fork_error"); emit(addi(26,3,0))
    sc(20); emit(cmpw(3,29)); beq("parent")
    wr("child")
    emit(li(3,addr("bash")),li(4,addr("argv")),li(5,addr("env"))); sc(59,"exec_error")
    label("exec_error"); hexline("execerr",3); emit(li(3,100)); sc(1); br("exec_error")
    label("console_error"); hexline("consoleerr",3); emit(li(22,1)); br("finish")
    label("setup_error"); hexline("seterr",3); emit(li(22,1)); br("finish")
    label("fork_error"); hexline("forkerr",3); emit(li(22,1)); br("finish")
    label("parent")
    emit(li(24,20),li(23,0))
    label("poll")
    emit(addi(3,26,0),addi(4,1,16),li(5,1),li(6,0)); sc(7,"wait_error")
    emit(cmpwi(3,0)); bne("status")
    # Receive with a one-second timeout; an ordinary child can exit meanwhile.
    machmsg(2|0x100,0,1024,28,1000)
    emit(cmpwi(3,0)); beq("exception")
    # MACH_RCV_TIMED_OUT = 0x10004003.
    emit(lis(8,0x1000),ori(8,8,0x4003),cmpw(3,8)); beq("tick")
    hexline("receiveerr",3); br("kill")
    label("tick")
    if interactive:
        # A human may leave the shell idle; never kill it merely for waiting.
        br("poll")
    else:
        emit(addi(24,24,-1),cmpwi(24,0)); bgt("poll")
        wr("timeout"); br("kill")
    label("exception")
    # Request exception_raise_state: header, NDR, exception, codeCnt, variable
    # 32-bit code array, flavor, state count, then PPC state (40 words).
    emit(lwz(8,1,M+20),cmpwi(8,2402)); bne("unexpected")
    emit(lwz(8,1,M+32),cmpwi(8,2)); bne("unexpected")
    emit(lwz(8,1,M+36),cmpwi(8,0)); blt("unexpected")
    emit(cmpwi(8,2)); bgt("unexpected")
    # Validate message length before reading fields.
    emit(mulli(9,8,4),addi(9,9,208),lwz(10,1,M+4),cmpw(10,9)); blt("unexpected")
    emit(mulli(9,8,4),addi(25,1,M+40),add(25,25,9))
    emit(lwz(9,25,0),cmpwi(9,1)); bne("unexpected")
    emit(lwz(9,25,4),cmpwi(9,40)); bne("unexpected")
    emit(li(23,1)); wr("caught")
    emit(lwz(30,25,8),stw(30,1,36)); hexline("pc",30)
    emit(lwz(30,25,12)); hexline("srr1",30)
    emit(lwz(30,25,8+36*4)); hexline("lr",30)
    emit(lwz(8,1,M+36),cmpwi(8,0)); beq("reply")
    emit(lwz(30,1,M+40)); hexline("code",30)
    emit(lwz(8,1,M+36),cmpwi(8,2)); bne("reply")
    emit(lwz(30,1,M+44)); hexline("subcode",30)
    label("reply")
    # Return KERN_FAILURE (5) to allow standard SIGILL delivery. Do not
    # advance the instruction or change the child's registers.
    emit(lwz(30,1,M+8))
    for offset,value in [(0,18),(4,36),(12,0),(16,0),(20,2502),(24,0),(28,0),(32,5)]:
        setword(offset,value)
    emit(stw(30,1,M+8))
    machmsg(1|0x10,36,0,0,1000)
    emit(cmpwi(3,0)); beq("tick")
    hexline("replyerr",3); br("kill")
    label("unexpected"); wr("badmsg")
    label("kill")
    # Only ever kill the one positive child PID returned from fork.
    emit(cmpwi(26,1)); bgt("do_kill")
    emit(li(22,1)); br("finish")
    label("do_kill")
    emit(addi(3,26,0),li(4,9),li(5,1)); sc(37)
    # A bounded wait after kill, no blocking on a failed debugger protocol.
    emit(addi(3,26,0),addi(4,1,16),li(5,1),li(6,0)); sc(7,"wait_error")
    emit(cmpwi(3,0)); bne("status")
    emit(li(22,1)); br("finish")
    label("wait_error")
    hexline("waiterr",3); emit(li(22,1)); br("finish")
    label("status")
    emit(lwz(30,1,16)); hexline("status",30)
    emit(cmpwi(23,0)); bne("result")
    wr("nocapture")
    label("result")
    emit(li(22,1))
    if selftest:
        emit(cmpwi(23,1)); bne("finish")
        emit(lwz(8,1,36),cmpwi(8,BASE+ENTRY)); bne("finish")
        emit(lwz(8,1,16),cmpwi(8,4)); beq("pass")
        emit(cmpwi(8,132)); bne("finish")
    else:
        emit(lwz(8,1,16),cmpwi(8,0)); bne("finish")
    label("pass"); emit(li(22,0))
    label("finish"); wr("done")
    emit(cmpwi(29,1)); beq("stay")
    emit(addi(3,22,0)); sc(1)
    label("stay")
    emit(*[li(r,0) for r in range(3,8)]); sc(93); br("stay")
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
if __name__=="__main__":
    for variant in ("control","patched"):
        image,words,_,_=gen(False,variant)
        out=Path(__file__).with_name("sahara-shell-"+variant)
        out.write_bytes(image);out.chmod(0o755)
        print(out.name,len(image),"bytes",len(words),"instructions")
