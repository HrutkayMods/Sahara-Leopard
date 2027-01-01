"""Offline PPC32 queue argument decoder for the 11.5.0 investigation.

Use synthetic instruction tables. Register values and memory stay in
Python. This model makes no system calls to register or observe events.
The test addresses illustrate the control flow and differ from the G4
addresses in the hardware log.
"""
import struct
from event1050 import advance, decide, direct, fields, need, signed, spr, MASK

def branch1100(pc,dest,link=0):
    delta=dest-pc
    need(pc%4==0 and dest%4==0 and -33554432<=delta<33554432,"Trace branch out of range.")
    return 0x48000000|(delta&0x3fffffc)|link

MODELSP=0x100000

def event1150(mem,p):
    if p is None or p%4 or not MODELSP<=p<=MODELSP+492:return None
    data=[mem.get(i) for i in range(p,p+20)]
    if None in data:return None
    return struct.unpack(">IhHIiI",struct.pack(">20B",*data))

def stack1150(w,r,mem):
    op,d,a,b,x=fields(w)
    base=r.get(a) if a else 0
    if base is None:return False
    off=base+signed(w)
    n={32:4,34:1,36:4,38:1,40:2,42:2,44:2}[op]
    if off%n or not MODELSP<=off<=MODELSP+512-n:return False
    if op in (36,38,44):
        val=r.get(d)
        for i in range(n):
            mem[off+i]=None if val is None else ((val>>(8*(n-1-i)))&255)
    else:
        v=0
        for i in range(n):
            if mem.get(off+i) is None:
                r[d]=None
                return True
            v=(v<<8)|mem[off+i]
        r[d]=(signed(v)&MASK) if op==42 else v
    return True

def params1150(r,mem,fd):
    event=event1150(mem,r.get(4))
    args=tuple([r.get(i) for i in range(3,9)])
    ok=(args[0]==fd and args[2:]==(1,0,0,0) and event is not None)
    return args,event,ok

def run1150(code,names,fd,answers):
    need(fd==-1 or 0<=fd<=0x7fffffff,"Bad queue input.")
    need(names.get(0x8194)=="_kqueue" and code.get(0x8194)==branch1100(0x8194,0x9710,1),
         "Unexpected kqueue entry.")
    r={1:MODELSP,3:fd&MASK}
    cr={}
    mem={}
    seen=set()
    events=[]
    pc=0x8198
    for tick in range(128):
        if pc in seen:return events,pc,"loop"
        if not 0x8198<=pc<0x83c0 or pc not in code:return events,pc,"boundary"
        seen.add(pc)
        w=code[pc]
        op,d,a,b,x=fields(w)
        nxt=pc+4
        if op==18 and w&1 and not w&2:
            name=names.get(pc,"local-%x"%direct(pc,w))
            if name!="_kevent" or len(events)>=2:return events,pc,name
            args,event,ok=params1150(r,mem,fd)
            events.append((pc,args,event,ok))
            if len(events)>len(answers):return events,pc,"no simulated result"
            # A returned call invalidates volatile state and the pointed-to
            # event. Never infer missing stores from earlier argument bytes.
            r=dict([(k,v) for k,v in r.items() if k>=14 or k==1])
            r[3]=answers[len(events)-1]&MASK
            cr={}
            mem={}
        elif op in (16,18) and not w&3:
            take=decide(d,a,cr) if op==16 else True
            if take is None:return events,pc,"unknown condition"
            if take:nxt=pc+signed(w&0xfffc) if op==16 else direct(pc,w)
        elif op in (32,34,36,38,40,42,44):
            if not stack1150(w,r,mem):return events,pc,"unresolved memory"
        elif op in (52,54) or spr(w) is not None or not advance(w,r,cr):
            return events,pc,"unsupported instruction"
        pc=nxt
    return events,pc,"limit"

def analyze1150(code,names):
    rows=[]
    cases=[(-1,()),(3,(-1,)),(3,(0,-1)),(3,(0,0)),(19,(0,0))]
    expected=[(0,-7,17,1,60,0),(15,-6,1,0,0,0)]
    for fd,answers in cases:
        events,pc,why=run1150(code,names,fd,answers)
        rows.append("S1150 model fd=%d results=%s events=%d stop=%x %s"%
                    (fd,str(answers),len(events),pc,why))
        if fd>=0 and answers==(0,0):
            for i,item in enumerate(events):
                at,args,event,ok=item
                rows.append("S1150 %x args r3..8=%s layout=%s reference=%s"%
                            (at,str(args),str(event),"match" if ok and event==expected[i] else "unresolved or different"))
    return rows

