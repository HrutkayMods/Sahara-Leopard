"""Sahara 10.2.5 and 10.5.0 offline branch analysis for synthetic PPC32 regions.

The tests supply small artificial instruction sequences. Addresses are
labels from the G4 review. The module never reads or runs a system image.
Graph edges include both sides of conditional branches. The result model
stops at the first exit from the short wait continuation, and forgets
register and condition state across an assumed call return.
"""
import struct

step = range

class Stop(Exception):
    pass

def need(ok, message):
    if not ok:
        raise Stop(message)

def words(*values):
    return struct.pack(">%dI"%len(values),*values)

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

VX={6:"lvsl",7:"lvebx",38:"lvsr",39:"lvehx",71:"lvewx",103:"lvx",
    135:"stvebx",167:"stvehx",199:"stvewx",231:"stvx",359:"lvxl",487:"stvxl"}

def vector_tag(w):
    if w>>26==4:return "op4"
    if w>>26==31 and not w&1:return VX.get((w>>1)&1023)
    return None

def instructions(regions):
    result={}
    for label,base,code in regions:
        need(base%4==0 and len(code)%4==0,"Unaligned text.")
        for i in range(0,len(code),4):
            need(base+i not in result,"Duplicate address.")
            result[base+i]=struct.unpack_from(">I",code,i)[0]
    return result

def classify(code):
    out={}
    for pc,w in code.items():
        tag=vector_tag(w)
        if tag:out[pc]=tag
    return out

def indirect(w):
    return w>>26==19 and (w>>1)&1023 in (16,528) and (w&1 or (w>>1)&1023==528)

def successors(pc,w,names,follow):
    op=w>>26
    if not w or w==0x7fe00008 or w==0x4c000064:return []
    if names.get(pc) in ("_exit","__exit","_abort","_reboot","___assert_rtn"):return []
    result=edges(pc,w)
    if follow and op==18 and w&1 and not w&2 and pc not in names:
        result.append(direct(pc,w))
    return result

def labels(items,cap):
    data=["%x"%i for i in items[:cap]]
    if len(items)>cap:data.append("+%d more"%(len(items)-cap))
    return ",".join(data) or "-"

def incoming(code,target):
    out=[]
    for pc,w in code.items():
        if w>>26 in (16,18) and not w&3 and target in successors(pc,w,{},False):
            if w>>26==18 or pc+signed(w&0xfffc)==target:out.append(pc)
    return sorted(out)

WAIT=0xcbbc
FIRST=0xca18
SECOND=0xcc00
GROUPS=((FIRST,(0xca28,0xca2c,0xca38,0xca40)),
        (SECOND,(0xcc10,0xcc24,0xcc2c,0xcc30)))

MASK=0xffffffff

def fields(w):
    return w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>1)&1023

def veczero(w):
    op,d,a,b,x=fields(w)
    if op!=4:return None
    kind=w&2047
    if kind==0x4c4 and a==b:return "vxor"
    if kind in (0x30c,0x34c,0x38c) and a==b==0:return "splat0"
    return None

def spr(w):
    op,d,a,b,x=fields(w)
    if op==31 and x in (339,467):return a+32*b
    return None

def desc(pc,w,names):
    op,d,a,b,x=fields(w)
    if op==4:return "%s v%d a%d b%d xo%x"%(veczero(w) or "op4",d,a,b,w&2047)
    if vector_tag(w)=="stvx":
        left="r%d"%a if a else "0"
        return "stvx v%d (%s+r%d)&~15"%(d,left,b)
    if spr(w)!=None:return "%sspr %d r%d"%("mf" if x==339 else "mt",spr(w),d)
    if op==18:return "%s %s"%("bl" if w&1 else "b",names.get(pc,"%x"%(direct(pc,w) if not w&2 else w&0x3fffffc)))
    if op==16:return "bc bo%d bi%d ->%x lk%d"%(d,a,(0 if w&2 else pc)+signed(w&0xfffc),w&1)
    if op in (10,11):return "cmp%si cr%d r%d %d"%("l" if op==10 else "",d>>2,a,w&65535 if op==10 else signed(w))
    if op in (12,13,14,15):return "%s r%d a%d %d"%({12:"addic",13:"addic.",14:"addi",15:"addis"}[op],d,a,signed(w))
    if op in (24,25,28,29):return "%s r%d r%d %x"%({24:"ori",25:"oris",28:"andi.",29:"andis."}[op],a,d,w&65535)
    if op in (32,34,36,37,38,40,44):return "%s r%d %d(r%d)"%({32:"lwz",34:"lbz",36:"stw",37:"stwu",38:"stb",40:"lhz",44:"sth"}[op],d,signed(w),a)
    if op==21:return "rlwinm r%d r%d %d %d %d rc%d"%(a,d,b,(w>>6)&31,(w>>1)&31,w&1)
    if op==31 and x==444 and d==b:return "mr r%d r%d rc%d"%(a,d,w&1)
    if op==31 and x==266:return "add r%d r%d r%d rc%d"%(d,a,b,w&1)
    return "op%d x%d d%d a%d b%d rc%d"%(op,x,d,a,b,w&1)

def scmp(v):
    return ((v&MASK)^0x80000000)-0x80000000

def comparison(left,right,logical):
    if left is None or right is None:return None
    if not logical:left,right=scmp(left),scmp(right)
    return (left<right,left>right,left==right,None)

def decide(bo,bi,cr):
    if (bo&20)==20:return True
    if (bo&30) not in (4,12):return None
    flags=cr.get(bi>>2)
    if flags is None or flags[bi&3] is None:return None
    return flags[bi&3]==bool(bo&8)

def advance(w,r,cr):
    op,d,a,b,x=fields(w)
    if op in (10,11) or (op==31 and x in (0,32)):
        if d&3:return False
        rhs=r.get(b) if op==31 else (w&65535 if op==10 else signed(w))
        cr[d>>2]=comparison(r.get(a),rhs,op==10 or op==31 and x==32)
        return True
    if op in (36,38,44,52,54):return True
    record=False
    dest=d
    value=None
    if op in (12,13,14,15):
        old=0 if a==0 and op in (14,15) else r.get(a)
        if old!=None:value=old+(signed(w)<<(16 if op==15 else 0))
        record=op==13
    elif op in (24,25,28,29):
        dest=a
        record=op>=28
        val=(w&65535)<<(16 if op&1 else 0)
        if r.get(d)!=None:value=(r[d]&val) if record else (r[d]|val)
    elif op==31 and x==444:
        dest=a
        record=w&1
        if r.get(d)!=None and r.get(b)!=None:value=r[d]|r[b]
    elif op==31 and x==266:
        record=w&1
        if r.get(a)!=None and r.get(b)!=None:value=r[a]+r[b]
    elif op in (32,34,40,42) or (op==31 and x==339):pass
    else:return False
    r[dest]=None if value is None else value&MASK
    if record:cr[0]=comparison(r[dest],0,False)
    return True

def route(code,names,result):
    r={3:result&MASK}
    cr={}
    pc=WAIT+4
    notes=[]
    seen=set()
    for i in range(64):
        if pc==SECOND:return "reaches cc00",notes
        if not WAIT<pc<SECOND:return "leaves interval at %x"%pc,notes
        if pc in seen:return "loop unresolved",notes
        seen.add(pc)
        w=code.get(pc,0)
        op,d,a,b,x=fields(w)
        if op in (16,18):
            if w&2 or (op==16 and w&1):return "unresolved at %x"%pc,notes
            if w&1:
                if not successors(pc,w,names,False):return "terminal call",notes
                notes.append("%x:assume-return"%pc)
                r={}
                cr={}
            else:
                take=decide(d,a,cr) if op==16 else True
                if take is None:return "unknown branch at %x"%pc,notes
                dst=pc+signed(w&0xfffc) if op==16 else direct(pc,w)
                notes.append("%x>%x"%(pc,dst if take else pc+4))
                if take:
                    pc=dst
                    continue
        elif not advance(w,r,cr):return "unmodeled at %x"%pc,notes
        pc+=4
    return "limit unresolved",notes

def ancestors(code,names,target,block):
    rev={}
    for pc in code:
        if pc==block or not 0xc700<=pc<=0xcc60:continue
        for nxt in successors(pc,code[pc],names,False):
            rev.setdefault(nxt,[]).append(pc)
    todo=[target]
    seen=set(todo)
    while todo:
        for p in rev.get(todo.pop(),[]):
            if p not in seen:
                seen.add(p)
                todo.append(p)
    return seen

def splits(code,names):
    left=ancestors(code,names,FIRST,WAIT)
    right=ancestors(code,names,WAIT,FIRST)
    out=[]
    for pc in sorted(left&right):
        w=code[pc]
        if w>>26!=16 or w&3:continue
        pair=edges(pc,w)
        if len(pair)!=2:continue
        for u,v in (pair,pair[::-1]):
            if u in left-right and v in right-left:out.append((pc,u,v))
    return out

def clues(strings,code,label):
    addrs=[]
    for base,data in strings:
        at=data.find(label.encode("ascii"))
        if at>=0:addrs.append(base+at)
    hits=sorted([p for p,w in code.items() if 0xc700<=p<=0xce00 and
        w>>26 in (14,24) and (w&65535) in [a&65535 for a in addrs]])
    return labels(addrs,8),labels(hits,12)

def wait_review(regions,stubs,strings):
    code=instructions(regions)
    names=dict([(p,n) for p,n,lk in calls(regions,stubs) if lk])
    need(names.get(WAIT)=="_wait4","Wait site changed.")
    tags={}
    for at,stores in GROUPS:
        tags[at]="op4"
        for p in stores:tags[p]="stvx"
    need(classify(code)==tags,"Vector map changed.")
    out=["S1050 PID 1 wait4 at cbbc. Hypothetical r3 on return. Stop at first interval exit."]
    for value in (-1,0,1,3,42):
        result,notes=route(code,names,value)
        out.append("S1050 r3=%d %s [%s]"%(value,result," ".join(notes) or "-"))
    for label in ("Reaping","Working around 5020256"):
        addrs,hits=clues(strings,code,label)
        out.append("S1050 %s string=%s possible low16 refs=%s"%(label,addrs,hits))
    forks=splits(code,names)
    out.append("S1050 local splits=%d. Each arm excludes the other site on its way to the named site."%len(forks))
    lines=set()
    for pc,u,v in forks[-6:]:
        out.append("S1050 %x via %x to ca18 without wait4, via %x to wait4 without ca18"%(pc,u,v))
        lines.update(range(pc-16,pc+4,4))
    for at,stores in GROUPS:
        reg=fields(code[at])[1]
        same=[p for p in stores if fields(code[p])[1]==reg]
        out.append("S1050 %x zero=%s v%d same-source stores=%s"%(at,veczero(code[at]) or "unknown",reg,labels(same,4)))
        for p in range(at,stores[-1]+4,4):
            via=incoming(code,p)
            if via:out.append("S1050 direct branches to %x from %s"%(p,labels(via,12)))
        lines.update(range(at-(120 if at==SECOND else 80),stores[-1]+24,4))
    vr=sorted([pc for pc in code if spr(code[pc])==256])
    out.append("S1050 VRSAVE accesses=%d PCs=%s"%(len(vr),labels(vr,24)))
    lines.update(vr[:24])
    out.append("S1050 decoded context. Hex PCs. Indexed stores use aligned addresses. Register matches alone do not prove execution.")
    for pc in sorted(lines):
        if pc in code:out.append("S1050 %x %s"%(pc,desc(pc,code[pc],names)))
    return out

