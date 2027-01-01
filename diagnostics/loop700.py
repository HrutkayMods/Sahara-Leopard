"""Offline PPC32 model of the supervised 6.7.5 through 8.5.0 keyboard parents.

Only project-owned routines are generated. The tests supply all external
results. The model never installs, loads or executes an OS image.
"""
import struct
from lazy600 import LAZY600_PC, LAZY600_END, LAZY600_STUBS, ZERO, words, need, lazy_code600, LAZY600_NOTES

Stop = ValueError

def locate(regions,pc):
    for name,base,code in regions:
        if base<=pc<base+len(code):
            return name,base,code
    return None

def instruction(regions,pc):
    loc=locate(regions,pc)
    need(loc is not None and pc%4==0 and pc+4<=loc[1]+len(loc[2]),
         "Invalid required code address 0x%x."%pc)
    name,base,code=loc
    return struct.unpack_from(">I",code,pc-base)[0]

def destination520(pc,w,link):
    need(w>>26==18 and w&3==link,"Expected relative branch at %x."%pc)
    return pc+(((w&0x3fffffc)^0x2000000)-0x2000000)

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

NOTES675=tuple(x.encode("ascii") for x in (
    "S671 branch 811c: keyboard child\n",
    "S672 post-hold exit 46 at SP+56 OK\n",
    "S673 branch sleep 3/3, guard OK\n"))

def parent675():
    return parent625(True,True)

NOTES700=tuple(x.encode("ascii") for x in (
    "S696 branch 8124: keyboard child\n",
    "S697 post-hold exit 46 at SP+56 OK\n",
    "S698 loop sleep 3/3, guard OK\n"))

def parent700():
    return parent625(True,True,True)

NOTES725=tuple(x.encode("ascii") for x in (
    "S721 fixed 47 then keyboard\n",
    "S722 PID/47, exit 46 at SP+56 OK\n",
    "S723 loop sleep 3/3, guard OK\n"))

def parent725():
    return parent625(True,True,True,True)

NOTES750=tuple(x.encode("ascii") for x in (
    "S746 fixed 47 then keyboard\n",
    "S747 two PIDs, exits 47/46 OK\n",
    "S748 loop sleep 3/3, guard OK\n"))

def parent750():
    return parent625(True,True,True,True,True)

NOTES775=tuple(x.encode("ascii") for x in (
    "S771 keyboard first\n",
    "S772 PID/46, sleep 3/3 OK\n",
    "S773 fresh PID/47, guard OK\n"))

def parent775():
    return parent625(True,True,True,True,True,True)

NOTES800=tuple(x.encode("ascii") for x in (
    "S796 keyboard\n",
    "S797 PID/46, sleep 3/3 OK\n",
    "S798 Bash/47 OK\n"))

def parent800():
    return parent625(True,True,True,True,True,True,True)

NOTES825=tuple(x.encode("ascii") for x in (
    "S821 keyboard\n",
    "S822 PID/46, sleep 3/3 OK\n",
    "S823 login/47 OK\n"))

def parent825():
    return parent625(True,True,True,True,True,True,True,True)

NOTES850=tuple(x.encode("ascii") for x in (
    "S846 keyboard\n",
    "S847 PID/46, sleep 3/3 OK\n",
    "S848 login/47 OK\n"))

def parent850():
    return parent625(direct=True,branch=True,loop_return=True,warm=True,
                     twin=True,after=True,second=True,login=850)

def parent625(direct=False,branch=False,loop_return=False,warm=False,twin=False,after=False,second=False,login=False):
    need(login in (False,True,850),"Unknown login mode.")
    need(not login or second,"Second login requires two executable paths.")
    need(not second or after,"Second shell requires checked logout.")
    need(not after or twin,"AfterLogout needs two checked waits.")
    need(not twin or warm,"Twin mode requires the first child.")
    need(not warm or loop_return,"Warm mode needs the bounded loop.")
    need(not loop_return or branch,"Invalid loop mode.")
    need(not branch or direct,"Invalid branch mode.")
    notes=NOTES675 if branch else (NOTES650 if direct else NOTES625)
    success=67 if branch else (65 if direct else 62)
    if loop_return:
        notes=NOTES700
        success=70
    if warm:
        notes=NOTES725
        success=72
    if twin:
        notes=NOTES750
        success=75
    if after:
        notes=NOTES775
        success=77
    if second:
        notes=NOTES800
        success=80
    if login:
        notes=NOTES825
        success=82
    # Keep the second fork error distinct from this parent's success.
    if login==850:
        notes=NOTES850
        success=85
    guard_error=93 if login==850 else 85
    fork_error=92 if login else 82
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
    if branch:
        # TwinWait saves the second result just before the sleep
        # argument replaces r3. Earlier branch tests lose that PID.
        jump("save" if twin else "loop")
        if loop_return:
            # The first wait branch skips this block. 8120 enters it
            # with r3=1. Only successful non-final calls reach 8124.
            label("sleep_gate")
            call(0x80b8,LAZY600_STUBS[2])
            check(3,0,90)
            put(0x80c1005c,0x7c1e3000)
            jump(91,0x40820000)
            check(30,1,91,0x41800000)
            check(30,4,91,0x40800000)
            put(0x3bdeffff,0x93c1005c,0x2c1e0000)
            jump("edge",0x40820000)
            if twin:
                # The final lap checks keyboard wait against fork.
                # TwinWait retains the fixed PID in r29 and SP+88.
                put(0x80610054,0x80c10050,0x7c033000)
                jump(88,0x40820000)
                if after:
                    # Keep the keyboard PID in r29 and SP+84 across
                    # the later fork. SP+80 can then be reused.
                    put(0x83a10050)
                    jump("back")
                    label("pair")
                    put(0x80c10054,0x7c1d3000)
                    jump(86,0x40820000)
                    jump("done")
                else:
                    put(0x80c10058,0x7c1d3000)
                    jump(86,0x40820000)
                    put(0x7c033000)
                    jump(86,0x41820000)
                    jump("back")
                need(pc()==0x8118,"Unexpected wait save site.")
                label("save")
                put(0x90610054)
            else:
                jump("back")
        while pc()<0x811c: put(0x7fe00008)
        label("loop")
    elif direct:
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
    if loop_return:
        need(pc()==0x8120,"Sleep dispatch moved.")
        jump("sleep_gate")
        label("edge")
        jump("loop")
    else:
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
    jump("warm" if warm and not after else "fork")
    label("back")
    if not loop_return:
        check(3,0,90)
        put(0x80c1005c,0x7c1e3000)
        jump(91,0x40820000)
    if direct:
        if not loop_return:
            put(0x3bdeffff,0x93c1005c,0x2c1e0000)
            jump("loop",0x40820000)
        if not branch:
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
    if after:
        jump("warm")
        label("done")
    marker(2)
    jump(success)
    if warm:
        # Exactly one fixed child. In AfterLogout only a checked
        # keyboard hold reaches this block, and it cannot loop back.
        label("warm")
        if after: put(0x38c0ffff,0x90c10038)
        call(pc(),LAZY600_STUBS[0])
        check(3,0,fork_error,0x41800000)
        jump("again" if second else 47,0x41820000)
        put(0x90610050,0x38810038,0x38a00000)
        call(pc(),LAZY600_STUBS[1])
        put(0x80c10050,0x7c033000)
        jump(83,0x40820000)
        put(0x80c10038)
        check(6,0x2f00,84)
        put(0x80c1003c)
        check(6,0x5600,guard_error)
        if after:
            put(0x7c03e800)
            jump(86,0x41820000)
            jump("pair")
        else:
            put(0x38c0ffff,0x90c10038)
            if twin: put(0x90610058,0x83a10050)
            jump("fork")
    if second:
        # Each child has its own immutable [path, NULL] vector.
        label("again")
        address(4,"nextargv")
        jump("exec")
        label("child")
        address(4,"argv")
        label("exec")
        put(0x80640000)
    else:
        label("child")
        address(3,"path")
        address(4,"argv")
    address(5,"env")
    syscall(59,71)
    jump(71)
    for rc in (success,71,87,88,89,90,91,95,96,97,98)+((fork_error,83,84,guard_error) if second else ((47,82,83,84,85) if warm else ()))+((86,) if twin else ()):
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
    path="/s675/relay" if branch else ("/s650/relay" if direct else "/s625/relay")
    add("path",("/s850/relay" if login==850 else "/s825/relay" if login else "/s800/relay" if second else "/s775/relay" if after else "/s750/relay" if twin else ("/s725/relay" if warm else ("/s700/relay" if loop_return else path))).encode("ascii")+ZERO)
    environment=("DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched",
                 "DYLD_SHARED_REGION=avoid","DYLD_NO_FIX_PREBINDING=1")
    if second: add("againpath",("/s850/again" if login==850 else "/s825/again" if login else "/s800/again").encode("ascii")+ZERO)
    for k in environment: add(k,k.encode("ascii")+ZERO)
    add("pad",ZERO*((-sum(len(x) for x in blob))%4))
    add("argv",words(labels["path"],0))
    if second: add("nextargv",words(labels["againpath"],0))
    add("env",words(*([labels[k] for k in environment]+[0])))
    for i,r,name in loads:
        addr=labels[name]
        ops[i]=0x3c000000|(r<<21)|(addr>>16)
        ops[i+1]=0x60000000|(r<<21)|(r<<16)|(addr&65535)
    code=words(*ops)+ZERO[:0].join(blob)
    need(LAZY600_PC+len(code)<=LAZY600_END,"Parent exceeds verified text.")
    return code

def verify_loop700(regions,history,twin=False,after=False,login=False):
    # Match the historical wait, wait branch, argument and loop branch.
    # In the private loop diagnostics, the call moves to 80b8 so the
    # 8124 back edge cannot run without a checked decrement.
    for pc,word in ((0x80b0,0x48001ba1),(0x80b4,0x48000068),
                    (0x811c,0x38600001),(0x8124,0x4bfffff8)):
        expected=0x48000064 if twin and pc==0x80b4 else word
        need(history.get(pc)==word and instruction(regions,pc)==expected,
             "Historical loop mismatch at %x."%pc)
    need(history.get(0x8120)==0x48001941 and
         destination520(0x8120,instruction(regions,0x8120),0)==0x80b8 and
         destination520(0x80b8,instruction(regions,0x80b8),1)==0x9a60,
         "Unexpected sleep stub route.")
    checks=(0x2c030000,0x4082,0x80c1005c,0x7c1e3000,0x4082,
            0x2c1e0001,0x4180,0x2c1e0004,0x4080,
            0x3bdeffff,0x93c1005c,0x2c1e0000,0x40820038)
    for i,expected in enumerate(checks):
        pc=0x80bc+4*i
        value=instruction(regions,pc)
        if expected<=65535:
            target=pc+((value&65535)^32768)-32768
            rc=90 if i==1 else 91
            need(value>>16==expected and value&3==0 and
                 instruction(regions,target)==0x38600000+rc,
                 "Invalid failure branch.")
        else:
            need(value==expected,"Invalid bounded sleep check at %x."%pc)
    if after:
        # Direct targets for the keyboard path and single follow-up.
        for pc,dest in ((0x8194,0x8094),(0x8104,0x8198),(0x81d4,0x8200),
                        (0x8254,0x8108),(0x8114,0x81d8)):
            need(destination520(pc,instruction(regions,pc),0)==dest,
                 "Unexpected post-logout branch at %x."%pc)
        for pc,op,rc in ((0x80fc,0x4082,88),(0x8110,0x4082,86),
                         (0x8250,0x4182,86),(0x8230,0x4082,83),
                         (0x823c,0x4082,84),(0x8248,0x4082,93 if login==850 else 85)):
            w=instruction(regions,pc)
            dest=pc+((w&65535)^32768)-32768
            need(w>>16==op and w&3==0 and instruction(regions,dest)==0x38600000+rc,
                 "Invalid post-logout failure route.")
        for pc,w in ((0x80f0,0x80610054),(0x80f4,0x80c10050),(0x80f8,0x7c033000),
                     (0x8100,0x83a10050),(0x8108,0x80c10054),(0x810c,0x7c1d3000),
                     (0x8118,0x90610054),(0x819c,0x2c062e00),(0x81a8,0x2c065600),
                     (0x8200,0x38c0ffff),(0x8204,0x90c10038),(0x8218,0x90610050),
                     (0x8228,0x80c10050),(0x822c,0x7c033000),(0x8238,0x2c062f00),
                     (0x8244,0x2c065600),(0x824c,0x7c03e800)):
            need(instruction(regions,pc)==w,"Changed child check at %x."%pc)
        for pc,dest in ((0x8208,0x95c0),(0x8224,0x9c50)):
            need(destination520(pc,instruction(regions,pc),1)==dest,
                 "Unexpected follow-up call.")
        target=0x8198
    elif twin:
        # Check both stored PIDs, compare directions, error routes,
        # and the sole successful exit past the save instruction.
        for i,value in enumerate((0x80610054,0x80c10050,0x7c033000,None,
                                  0x80c10058,0x7c1d3000,None,0x7c033000,
                                  None,0x48000084,0x90610054)):
            addr=0x80f0+4*i
            w=instruction(regions,addr)
            if value is None:
                dest=addr+((w&65535)^32768)-32768
                rc=88 if i==3 else 86
                need(w>>16==(0x4182 if i==8 else 0x4082) and w&3==0 and
                     instruction(regions,dest)==0x38600000+rc,
                     "Invalid PID failure route.")
            else:
                need(w==value,"Twin PID path changed at %x."%addr)
        target=destination520(0x8114,instruction(regions,0x8114),0)
    else:
        target=destination520(0x80f0,instruction(regions,0x80f0),0)
    need(target==0x8198 and instruction(regions,target)==0x80c10038,
         "Invalid final hold exit.")

def verify_second800(regions,code,login=False):
    # Reject a return to the immediate-exit child, swapped exec paths,
    # or an argv vector pointing outside the verified window.
    for pc,target in ((0x80a0,0x8264),(0x8214,0x8258)):
        w=instruction(regions,pc)
        need(w>>16==0x4182 and pc+((w&65535)^32768)-32768==target,
             "Unexpected child dispatch.")
    need(destination520(0x8260,instruction(regions,0x8260),0)==0x826c and
         instruction(regions,0x826c)==0x80640000 and
         instruction(regions,0x8278)==0x3800003b and
         instruction(regions,0x827c)==0x44000002,"Unexpected exec route.")
    prefix="/s850/" if login==850 else ("/s825/" if login else "/s800/")
    fork_branch=instruction(regions,0x8210)
    fail=0x8210+((fork_branch&65535)^32768)-32768
    success=destination520(0x81fc,instruction(regions,0x81fc),0)
    need(fork_branch>>16==0x4180 and fork_branch&3==0 and
         instruction(regions,fail)==0x38600000+(92 if login else 82) and
         instruction(regions,success)==0x38600000+(85 if login==850 else (82 if login else 80)),
         "Invalid follow-up fork failure or success code.")
    for pc,path in ((0x8258,prefix+"again"),(0x8264,prefix+"relay")):
        w=instruction(regions,pc+4)
        ptr=w&65535
        need(instruction(regions,pc)==0x3c800000 and w>>16==0x6084 and
             ptr%4==0 and 0x8094<=ptr and ptr+8<=0x8094+len(code),
             "Unsafe child vector.")
        start,end=struct.unpack_from(">II",code,ptr-0x8094)
        offset=start-0x8094
        need(end==0 and offset>=0 and code[offset:offset+len(path)+1]==path.encode("ascii")+ZERO,
             "Unexpected child executable.")
