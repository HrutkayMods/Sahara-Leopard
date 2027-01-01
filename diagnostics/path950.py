"""Bounded PowerPC caller analysis from 9.2.5 and 9.5.0.

Use synthetic regions (section name, start address, big-endian bytes)
and a mapping from stub addresses to symbol names in bytes. The
analysis assumes returning calls and considers both sides of branches.
The caller graph cannot identify executed code or diagnose a live reboot.
"""
import struct

step = range
integer_types = (int,)
ZERO = bytes(1)


class Stop(Exception):
    pass


def need(ok, message):
    if not ok:
        raise Stop(message)


def locate(regions,pc):
    for name,base,code in regions:
        if base<=pc<base+len(code):
            return name,base,code
    return None


def lookup(regions,at):
    match=locate(regions,at)
    if not match or at%4:return None
    unused,base,data=match
    return struct.unpack_from(">I",data,at-base)[0]


def direct(pc,w):
    if w>>26!=18 or w&2:return None
    return pc+(((w&0x3fffffc)^0x2000000)-0x2000000)


def calls(regions,stubs):
    hits=[]
    for unused,base,data in regions:
        for i in step(0,len(data),4):
            w=struct.unpack_from(">I",data,i)[0]
            at=base+i
            to=direct(at,w)
            if to in stubs:
                label=stubs[to].decode("ascii").split("$")[0]
                hits.append((at,str(label),bool(w&1)))
    return sorted(hits)


def const_arg(regions,pc):
    # Only adjacent li r3,n is definite. Do not infer through other code.
    w=lookup(regions,pc-4)
    if w is not None and w>>16==0x3860:return ((w&65535)^32768)-32768
    return None


def triplets(regions,rows):
    found=[]
    for i in step(2,len(rows)):
        a,b,c=rows[i-2:i+1]
        if [x[1] for x in (a,b,c)]!=["_sync","_sleep","_reboot"]:continue
        if not a[2] or not b[2] or c[0]-a[0]>64:continue
        if const_arg(regions,b[0])!=3 or const_arg(regions,c[0])!=0:continue
        same=True
        for pc in step(a[0]+4,c[0],4):
            w=lookup(regions,pc)
            if w is None or (pc!=b[0] and w>>26 in (16,18,19)):same=False
        if same:found.append((a[0],b[0],c[0]))
    return found


def words(*values):
    return struct.pack(">%dI"%len(values),*values)


def fork_path(code,fork_result,wait_result,raw):
    need(-1<=fork_result<=0x7fffffff and 0<=raw<=65535,"Bad simulated inputs.")
    regs={1:0x10000}
    eq={}
    pc=0x8094
    seen=[]
    status=None
    for tick in range(48):
        if pc in (0x8128,0x8194) or (pc==0x8094 and seen):
            return (pc,seen)
        need(pc in code,"Unexpected PC in single-user model.")
        seen.append(pc)
        w=code[pc]
        op=w>>26
        a=(w>>21)&31
        b=(w>>16)&31
        imm=((w&65535)^32768)-32768
        nxt=pc+4
        if op==18:
            need(not w&2,"Absolute jump in model.")
            dest=pc+(((w&0x3fffffc)^0x2000000)-0x2000000)
            if not w&1:
                nxt=dest
            elif dest==0x95c0:
                regs[3]=fork_result
            elif dest==0x9c50:
                need(regs[3]==fork_result and regs[4]==0x10038 and regs[5]==0,
                     "Unexpected wait arguments.")
                if wait_result==-1:
                    return ("wait error",seen)
                need(wait_result==fork_result,"Unrelated wait result.")
                regs[3]=wait_result
                status=raw
            else:
                need(pc in (0x80f8,0x8108,0x8118,0x8120),"Unknown linked transfer.")
                regs[3]=None
        elif op==11:
            need(regs.get(b) is not None,"Unknown compare input.")
            eq[(a&28)+2]=(regs[b]==imm)
        elif op==16:
            need(a in (4,5,12,13) and b in eq and not w&3,"Unexpected conditional.")
            if eq[b]==bool(a&8):
                nxt=pc+imm
        elif op==14:
            regs[a]=(regs[b] if b else 0)+imm
        elif op==32:
            if b==1:
                need(regs[b]+imm==0x10038 and status is not None,"No wait status.")
                regs[a]=status
            else:
                need(b==24 and imm==0,"Unknown load.")
                regs[a]=None
        elif op==28:
            regs[b]=regs[a]&(w&65535)
            eq[2]=(regs[b]==0)
        elif op==21:
            shift=(w>>11)&31
            mb=(w>>6)&31
            me=(w>>1)&31
            need(mb<=me and not w&1,"Unexpected mask.")
            mask=(0xffffffff>>mb)&(0xffffffff<<(31-me))
            regs[b]=((regs[a]<<shift)|(regs[a]>>(32-shift)))&mask
        elif op==31 and (w&2047)==888 and a==((w>>11)&31):
            regs[b]=regs.get(a)
        else:
            raise Stop("Unmodeled instruction at 0x%x."%pc)
        pc=nxt
    raise Stop("Exceeded branch model limit.")


def signed(x):
    return ((x&65535)^32768)-32768


def edges(pc,w):
    # Stay in the caller. Treat linked calls as returning. Do not enter
    # an indirect target or invent a fallthrough at an unconditional return.
    op=w>>26
    if op==18:
        if w&1:return [pc+4]
        return [] if w&2 else [direct(pc,w)]
    if op in (16,19):
        if op==19 and (w>>1)&1023 not in (16,528):return [pc+4]
        if w&1:return [pc+4]
        out=[] if ((w>>21)&20)==20 else [pc+4]
        if op==16 and not w&2:out.append(pc+signed(w&0xfffc))
        return out
    if op==17:return [pc+4,pc+8]
    return [pc+4]


def walk(regions,start,end,low,high,blocked=()):
    from collections import deque
    queue=deque([start])
    prev={start:None}
    while queue:
        at=queue.popleft()
        if at in blocked or not low<=at<=high:continue
        w=lookup(regions,at)
        if w is None or w==0:continue
        if at==end:
            result=[]
            while at is not None:
                result.append(at)
                at=prev[at]
            result.reverse()
            return result
        for dest in edges(at,w):
            if dest not in prev:
                prev[dest]=at
                queue.append(dest)
    return []


def gates(regions,start,end,low,high,checks,blocked=()):
    path=walk(regions,start,end,low,high,blocked)
    if not path:return [],[]
    required=[pc for pc in checks if pc in path and
              not walk(regions,start,end,low,high,tuple(blocked)+(pc,))]
    return path,required


def fmt(x):
    if not isinstance(x,integer_types):return "?"
    if abs(x-0x70000000)<65536:return "sp%+d"%(x-0x70000000)
    return "%x"%x


def describe(path,names):
    if not path:return "no route resolved"
    return "%d steps, calls "%(len(path)-1)+" ".join(
        "%x/%s"%(p,names[p]) for p in path if p in names)


def propagate(regions,pcs,names):
    # Local constants on one path. A synthetic stack tag distinguishes
    # an address based on r1 from a low executable address.
    tag=0x70000000
    regs={1:tag}
    stack={}
    facts=[]
    for pc in pcs:
        w=lookup(regions,pc)
        if w is None:regs={1:tag};stack={};continue
        op=w>>26
        rt,ra,rb=(w>>21)&31,(w>>16)&31,(w>>11)&31
        val=regs.get(rt)
        base=regs.get(ra) if ra else 0
        imm=signed(w)
        if pc in names:
            ptr=regs.get(4)
            facts.append((pc,regs.get(3),ptr,stack.get(ptr)))
        if op in (14,15):
            regs[rt]=None if base is None else (base+(imm<<(16 if op==15 else 0)))&0xffffffff
        elif op in (24,25):
            regs[ra]=None if val is None else val|((w&65535)<<(16 if op==25 else 0))
        elif op==31 and w&2047==888 and rt==rb:regs[ra]=val
        elif op in (32,34,40,42):
            regs[rt]=stack.get(base+imm) if op==32 and base is not None else None
        elif op in (36,38,44):
            if base is not None and abs(base-tag)<65536:
                addr=base+imm
                stack[addr&~3]=val if op==36 and addr%4==0 else None
        elif op in (10,11) or (op==31 and (w>>1)&1023 in (0,32,339,467)): 
            if op==31 and (w>>1)&1023==339:regs[rt]=None
        elif op==16 and not w&1 and ((w>>21)&20)!=20:pass
        elif op==18 and not w&1 and pc+4 not in pcs:pass
        elif op==18 and w&1:
            regs=dict((r,v) for r,v in regs.items() if r==1 or r>=14)
            stack={}
        else:
            regs={1:tag}
            stack={}
    return facts


def string_name(strings,p):
    if p is None:return "?"
    for base,b in strings:
        i=p-base
        if 0<=i<len(b):
            for key in ("/dev/console","/s400/h","-sh","/usr/bin/sample","/var/log/launchd-pid1.crash"):
                if b[i:i+len(key)+1]==key.encode("ascii")+ZERO:return key
    return "?"


def console(regions,strings,names):
    start=0x8128
    sites=(0x8134,0x8140,0x8db4)
    code=dict((pc,lookup(regions,pc)) for pc in range(0x8094,0x8128,4))
    dest,via=fork_path(code,0,0,0)
    need(dest==start and 0x80ac not in via,"Unexpected fork-zero route.")
    out=["S950 fork result 0 reaches 8128 without parent trace."]
    blocked=tuple([pc for pc,n in names.items() if n in ("__exit","_exit","_abort")]+[0x8194,0x8094,0x811c])
    path,required=gates(regions,start,0x8e90,0x8000,0x8e90,sites,blocked)
    out.append("S950 child to execl "+describe(path,names))
    if path:
        out.append("S950 sites required in bounded graph "+(" ".join(map(fmt,required)) or "none"))
        for pc,arg,ptr,handler in propagate(regions,path,names):
            if pc in sites or pc==0x8e90:
                out.append("S950 %x %s r3=%s %s r4=%s %s"%(pc,names[pc],fmt(arg),
                        string_name(strings,arg),fmt(ptr),string_name(strings,ptr)))
    for key in ("/dev/console","/s400/h"):
        literal=key.encode("ascii")+ZERO
        for base,data in strings:
            i=data.find(literal)
            if i<0:continue
            addr=base+i
            refs=[]
            for p in range(0x8000,0x8e94,4):
                w=lookup(regions,p)
                if w is not None and w>>26 in (14,24) and w&65535==addr&65535:refs.append(fmt(p))
            out.append("S950 %s at %x low 16-bit clues "%(key,addr)+(" ".join(refs) or "none"))
    need(code[0x811c]==0x38600001 and names.get(0x8120)=="_sleep" and
         edges(0x8124,code[0x8124])==[0x811c],"Hold loop changed.")
    out.append("S950 parent hold 811c sleep(1), 8124 back to 811c if returned.")
    return out


def setup_clues(regions,first,last):
    # Report just signal argument and address setup metadata if a compiler
    # obscures the handler. Avoid copying raw instruction windows.
    out=[]
    for pc in range(first,last+1,4):
        w=lookup(regions,pc)
        if w is None:continue
        op=w>>26
        rt,ra,rb=(w>>21)&31,(w>>16)&31,(w>>11)&31
        imm=signed(w)
        clue=None
        if op in (14,15) and (rt in (3,4) or 0x6800<=imm<=0x7174):
            clue="r%d=%s%+d"%(rt,"r%d"%ra if ra else "0",imm if op==14 else imm*65536)
        elif op==36 and ra==1:clue="stack%+d<-r%d"%(imm,rt)
        elif op==31 and w&2047==888 and rt==rb and ra in (3,4):
            clue="r%d<-r%d"%(ra,rt)
        if clue:out.append("%x %s"%(pc,clue))
    return ["S950 setup "+" | ".join(out[i:i+4]) for i in range(0,len(out),4)]


def delay_context(regions,names):
    out=[]
    for site in sorted(names):
        if names[site]!="_sleep" or const_arg(regions,site)!=3:continue
        route=walk(regions,site,0x7184,0x6800,0x7600)
        out.append("S950 sleep(3) %x to 7184 in local graph "%site+describe(route,names))
    return out


def signals(regions,names):
    out=[]
    sites=sorted(pc for pc,n in names.items() if n=="_sigaction")
    handlers=set()
    for site in sites:
        # Scan a local setup window. Conditional fallthrough is an
        # assumption. Report the store/setup clues as well as the inference.
        pcs=list(range(site-96,site+4,4))
        pc,sig,ptr,h=propagate(regions,pcs,names)[-1]
        desc={4:"ILL",8:"FPE",10:"BUS",11:"SEGV"}.get(sig,"?")
        out.append("S950 %x sigaction signal=%s/%s stack-handler=%s"%(site,
                   str(sig) if sig is not None else "?",desc,fmt(h)))
        if h is not None and 0x6800<=h<=0x7174 and lookup(regions,h) is not None:handlers.add(h)
    # Include address materialization clues if a compiler scheduled
    # part of the setup across a branch or saved the pointer earlier.
    hints=set()
    if sites:
        for pc in range(sites[0]-256,sites[-1],4):
            w=lookup(regions,pc)
            if w is None:continue
            x=w&65535
            if w>>26 in (14,24) and 0x6800<=x<=0x7174 and x%4==0:hints.add(x)
        out.append("S950 local address hints only "+(" ".join(map(fmt,sorted(hints))) or "none"))
    if sites:out.extend(setup_clues(regions,sites[0]-100,sites[-1]))
    out.extend(delay_context(regions,names))
    for addr in sorted(handlers|hints):
        path,necessary=gates(regions,addr,0x7184,addr,0x71fc,(0x70d4,0x7110,0x7174,0x717c))
        kind="stack candidate" if addr in handlers else "immediate clue"
        out.append("S950 %s %x to reboot "%(kind,addr)+describe(path,names))
        if path:out.append("S950 required on bounded route "+(" ".join(map(fmt,necessary)) or "none"))
    for pc in (0x70d4,0x7110):
        out.append("S950 from %x "%pc+describe(walk(regions,pc,0x7184,0x6800,0x71fc),names))
    for pc in sorted(names):
        if 0x6fc0<=pc<=0x71bc or 0x7440<=pc<=0x74f0:
            out.append("S950 nearby %x %s"%(pc,names[pc]))
    return out
