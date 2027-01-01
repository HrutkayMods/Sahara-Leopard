"""Offline model of the 12.2.5 and 12.5.0 G4 observations.

Supply synthetic PPC32 instruction dictionaries and data segments.
No Mac OS image, machine access or operating system calls are required.
A matching pair identifies a static argument, not a live hostname.
The simulated success path stops before the first socket call.
"""
import struct
from event1050 import (advance, decide, desc, direct, fields, need, signed,
                       words, MASK, Stop)
from queue1150 import MODELSP, stack1150

ZERO = bytes(1)

def signal1225(code,names,result):
    need(0<=result<=MASK,"Invalid simulated return.")
    r={1:MODELSP}
    cr={}
    signal_args=None
    for pc in range(0x829c,0x82d0,4):
        w=code.get(pc)
        need(w is not None,"Missing continuation instruction.")
        op,d,a,b,x=fields(w)
        if pc in (0x82a4,0x82cc):
            need(op==18 and w&3==1,"Unexpected call form.")
            if pc==0x82a4:
                signal_args=(r.get(3),r.get(4))
                need(names.get(pc)=="_signal" and signal_args==(15,1),"Unexpected signal request.")
                r={1:MODELSP,3:result}
                cr={}
            else:
                need(result==MASK and direct(pc,w)==0x6490 and pc not in names,
                     "Unexpected signal failure path.")
                return signal_args,pc,None
        elif pc==0x82ac:
            need(op==16 and not w&3 and pc+signed(w&0xfffc)==0x82d0 and
                 decide(d,a,cr)==(result!=MASK),"Unexpected signal branch.")
            if result!=MASK:break
        else:
            need((pc!=0x82a8 and op in (14,15)) or (pc==0x82a8 and w==0x2f83ffff),"Unexpected argument setup.")
            need(advance(w,r,cr) and r.get(1)==MODELSP,"Unresolved signal setup.")
    else:
        raise Stop("Missing signal branch.")
    for pc in range(0x82d0,0x82ec,4):
        w=code.get(pc)
        need(w is not None and w>>26 in (14,15) and advance(w,r,cr) and r[1]==MODELSP,
             "Unresolved sysctl setup.")
    w=code.get(0x82ec)
    args=tuple([r.get(i) for i in range(3,9)])
    need(w is not None and w>>26==18 and w&3==1 and names.get(0x82ec)=="_sysctl" and
         args==(MODELSP+64,2,0,0,0x10000-17996,10),"Unexpected sysctl request.")
    return signal_args,0x82ec,args

def label1225(strings,addr):
    for base,data in strings:
        off=addr-base
        if 0<=off<=len(data)-10:
            if data[off:off+10]=="localhost".encode("ascii")+ZERO:return "localhost with NUL"
    return "unresolved"

def report1225(code,names,strings):
    paths=[signal1225(code,names,v) for v in (MASK,0,1,0x12345678)]
    need([pc for sig,pc,args in paths]==[0x82cc,0x82ec,0x82ec,0x82ec],"Unexpected model boundaries.")
    args=paths[1][2]
    rows=["S1250 original path model. signal arguments 15,1 at 82a4.",
          "S1250 error stops at 82cc before local 6490. Three successes stop before sysctl at 82ec.",
          "S1250 sysctl name=SP+64 count=2 old=0 oldlen=0 new=%x len=%d."%(args[4],args[5]),
          "S1250 candidate new data: "+label1225(strings,args[4])+". No host changes.",
          "S1250 static context only. Stack writes are candidates, not proven values."]
    sites=[]
    for pc in sorted(code):
        if 0x7800<=pc<0x82ec:
            w=code[pc]
            op,d,a,b,x=fields(w)
            if a==1 and op in (36,38,44) and 64<=signed(w)<=71:sites.append(pc)
    rows.append("S1250 direct stack writes in 7800..82e8: %d."%len(sites))
    show=set(range(0x82ec,0x8358,4))
    for pc in sites[-12:]:show.update(range(pc-16,pc+4,4))
    for pc in sorted(show):
        if pc in code:rows.append("S1250 %04x %s"%(pc,desc(pc,code[pc],names)))
    return rows

# Use the synthetic mappings supplied by the caller.
# Resolve virtual addresses only against a single file-backed segment.
def read1250(maps,addr,count):
    if addr is None or addr%4 or addr<4096 or count not in (1,2):return None
    matches=[]
    for va,buf in maps:
        off=addr-va
        if 0<=off<=len(buf)-4*count:
            matches.append(struct.unpack_from(">%dI"%count,buf,off))
    if len(matches)==1:return matches[0]
    return None

def origin1250(code,maps):
    # Local straight-line constant propagation up to the frame setup.
    # Discard prior state at transfers and whenever a write is unknown.
    r={}
    for pc in range(0x7fc0,0x803c,4):
        w=code.get(pc)
        if w is None:
            r={}
            continue
        op,d,a,b,x=fields(w)
        if op==32:
            base=r.get(a) if a else 0
            loaded=None
            if base is not None:loaded=read1250(maps,(base+signed(w))&MASK,1)
            r[d]=None if loaded is None else loaded[0]
        elif op in (36,38,44,47):continue
        elif op in (14,15,24,25,10,11) or (op==31 and x in (339,467,444,266,0,32)):
            if op==31 and x==467:continue
            if not advance(w,r,{}):r={}
        else:r={}
    return r.get(9)

def pair1250(code,maps):
    # stwu r1,-320(r1), lwz r2/3 from r9, stw at SP+64/68.
    ops=(0x9421fec0,0x80490000,0x80690004,0x90410040,0x90610044)
    for i,w in enumerate(ops):
        need(code.get(0x803c+4*i)==w,"Unexpected stack argument copy.")
    base=origin1250(code,maps)
    vals=read1250(maps,base,2)
    if vals is None:return base,None
    # Reconstruct both stores through the existing big-endian stack model.
    mem={}
    reg={1:MODELSP,2:vals[0],3:vals[1]}
    for pc in (0x8048,0x804c):
        need(stack1150(code[pc],reg,mem),"Cannot decode name stores.")
    return base,struct.unpack(">II",struct.pack(">8B",*[mem[MODELSP+i] for i in range(64,72)]))

def next1250(code,names,result):
    need(result in (-1,0) and names.get(0x82ec)=="_sysctl","Invalid sysctl simulation.")
    need(code.get(0x81cc)==0x3be00000,"Missing zero seed for r31.")
    # r31=0 is conditional on preservation along the successful queue path.
    r={1:MODELSP,3:result&MASK,31:0}
    mem={}
    cr={}
    pc=0x82f0
    for tick in range(32):
        w=code.get(pc)
        need(w is not None and 0x82f0<=pc<=0x8354,"Missing continuation.")
        op,d,a,b,x=fields(w)
        if pc==0x82f0:
            need(w==0x2f83ffff and advance(w,r,cr),"Unexpected result comparison.")
        elif pc==0x82f4:
            need(op==16 and not w&3 and signed(w)==0x24 and decide(d,a,cr)==(result==0),
                 "Unexpected sysctl result branch.")
            if result==0:
                pc=0x8318
                continue
        elif pc==0x8314:
            need(result==-1 and direct(pc,w)==0x6490 and w&1 and pc not in names,
                 "Unexpected sysctl failure path.")
            return pc,None
        elif pc==0x8354:
            args=tuple([r.get(i) for i in (3,4,5)])
            need(result==0 and op==18 and w&3==1 and names.get(pc)=="_socket" and
                 args==(2,2,0) and r.get(27)==MODELSP+120 and r.get(25)==MODELSP+152,
                 "Unexpected first socket boundary.")
            want="lo0".encode("ascii")+ZERO*29
            need(len(mem)==32 and all(mem.get(MODELSP+120+i)==v for i,v in enumerate(struct.unpack(">32B",want))),
                 "Unexpected modeled interface field.")
            return pc,args
        elif op==36:
            need(a==1 and 120<=signed(w)<=148 and stack1150(w,r,mem),"Unexpected stack store.")
        else:
            need(op in (14,15,24) and advance(w,r,cr) and r.get(1)==MODELSP,"Unexpected continuation instruction.")
        pc+=4
    raise Stop("No bounded continuation.")

def report1250(code,names,strings,maps):
    paths=[signal1225(code,names,v) for v in (MASK,0,1,0x12345678)]
    need([pc for sig,pc,args in paths]==[0x82cc,0x82ec,0x82ec,0x82ec],"Signal boundaries changed.")
    args=paths[1][2]
    need(label1225(strings,args[4])=="localhost with NUL","Unexpected proposed hostname.")
    base,pair=pair1250(code,maps)
    error,unused=next1250(code,names,-1)
    success,sock=next1250(code,names,0)
    rows=["S1250 signal 15,1 model matched. Four cases. No handler change.",
          "S1250 stack copy at 8040..804c to SP+64/+68 verified.",
          "S1250 r9 source="+("unresolved" if base is None else "%08x"%base)]
    if pair==(1,10):
        rows.append("S1250 static name=(1,10) CTL_KERN/KERN_HOSTNAME matches.")
    elif pair is None:
        rows.append("S1250 REVIEW. Static name unresolved. Send the listing.")
    else:
        rows.append("S1250 REVIEW. Static name differs from (1,10). Send the listing.")
    rows.extend(["S1250 proposed data localhost with NUL, 10 bytes. No write.",
                 "S1250 simulated -1 stops at %x before local 6490."%error,
                 "S1250 simulated 0 stops at %x before socket%s."%(success,str(sock)),
                 "S1250 modeled lo0 and zero padding assuming r31 stays 0.",
                 "S1250 static listing only. No target code executed."])
    for pc in list(range(0x7ff0,0x805c,4))+list(range(0x8358,0x83a0,4)):
        if pc in code:rows.append("S1250 %04x %s"%(pc,desc(pc,code[pc],names)))
    return rows

