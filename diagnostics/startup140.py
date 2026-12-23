"""Sahara 1.40. Read-only restored spare check for Python 2.5 and newer."""
import sys
if __name__ == "__main__":
    # -E -S already omits environment and site packages. Exclude the script directory.
    if sys.path and sys.path[0] == sys.argv[0].rsplit("/",1)[0]:
        del sys.path[0]
import struct, errno, os, re, stat, hashlib, subprocess

ROOT = "/Volumes/SorbetG3-Test"
ACTIVE = "launchd"
ORIGINAL = "launchd.original"
SAVE = ".sahara-079A-supervisor"
TEMP = ".sahara-079A-candidate"
SUP = "4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9"
APPLE = "7f1d3d5d5b6e2a7de47375f5b732ab08098e6637d0e826fd7460ab0128964889"
MARKERS = (
    ("s79/c.sh","5492144d3830a31152e5bbaa20fe6ccaad1f0e745efe790a03fb13bc86bab67e"),
    ("s79/launchd-checkpoint","d4681dcb266d959dc733c581f96e0e8b5aef485910972db91ea689a38d338081"),
    ("s79/libbsm.dylib","cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c"),
    ("usr/lib/libbsm.dylib","e7bc61f47d85b796188743f25f97eff3893299f0205c8cb6098b481898376bee"))
class Stop(Exception):
    pass

def need(ok, message):
    if not ok:
        raise Stop(message)

def say(s):
    sys.stdout.write(s+"\n")
    sys.stdout.flush()

def output(args):
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         env={"LC_ALL":"C","PATH":"/usr/bin:/bin:/usr/sbin:/sbin"})
    data, error = p.communicate()
    need(p.returncode==0,"Could not inspect the mounted disk.")
    return data.decode("ascii","replace")

def identify(table, volumes):
    matches = [s for s in table.splitlines() if " on "+ROOT+" " in s]
    need(len(matches)==1,"Mount the clone alone at "+ROOT)
    need(not [v for v in volumes if v.lower().startswith("sorbetg3-test ")],
         "Another similarly named volume is present.")
    m = re.match(r"^/dev/((disk[0-9]+)(?:s[0-9]+)+) on "+re.escape(ROOT)+r" \(([^()]*)\)$",matches[0])
    need(m,"Expected a disk partition at the test mount.")
    flags = [x.strip() for x in m.group(3).split(",")]
    need(flags[0]=="hfs" and "local" in flags,
         "Expected a local HFS+ test volume on the G4.")
    roots = [s for s in table.splitlines() if " on / (" in s]
    need(len(roots)==1,"Cannot identify G4 startup disk.")
    boot = re.match(r"^/dev/(disk[0-9]+)(?:s[0-9]+)* on / \(",roots[0])
    need(boot and boot.group(1)!=m.group(2),"Test volume must be on a separate disk.")
    return str(m.group(1))

def external(info):
    bus = re.search(r"(?im)^\s*(?:Protocol|Bus Protocol|Connection Bus|Interface Type)\s*:\s*(FireWire|FireWire 400|FireWire 800|USB)\s*$",info)
    need(bus and not re.search(r"(?im)^\s*(?:Internal\s*:\s*Yes|Device Location\s*:\s*Internal)\s*$",info),
         "Could not confirm an external FireWire or USB disk. Check diskutil info on the G4.")
    return str(bus.group(1))

def target():
    dev = identify(output(["/sbin/mount"]), os.listdir("/Volumes"))
    info = output(["/usr/sbin/diskutil","info","/dev/"+dev])
    bus = external(info)
    need(bus.startswith("FireWire"),"Use the restored FireWire spare from 0.79D.")
    root = os.lstat(ROOT)
    sb = os.lstat(ROOT+"/sbin")
    need(os.path.realpath(ROOT+"/sbin")==ROOT+"/sbin" and stat.S_ISDIR(root.st_mode)
         and stat.S_ISDIR(sb.st_mode) and sb.st_dev==root.st_dev and
         root.st_dev!=os.stat("/").st_dev and root.st_dev!=os.stat("/Volumes").st_dev,
         "Refusing linked or unexpected volume layout.")
    return (dev,bus,root.st_dev,sb.st_ino)

def executable(name):
    mode = stat.S_IMODE(os.lstat(name).st_mode)
    need((mode & int("111",8)) and not (mode & int("7022",8)),
         "Unexpected executable permissions: "+name)

DYLD = '481b3da238f88aa1cabdfc8484d892501609f16fe289f1c1491b08090dd7e51a'
def inspect_file(rel, device):
    # Never walk through a link, including /var on the clone.
    path = ROOT
    parts = rel.split("/")
    for i,part in enumerate(parts):
        path = os.path.join(path,part)
        try:
            st = os.lstat(path)
        except OSError:
            if sys.exc_info()[1].errno==errno.ENOENT:
                return None,"missing"
            return None,"unavailable"
        if st.st_dev!=device or stat.S_ISLNK(st.st_mode):
            return None,"skipped link or different device"
        if i<len(parts)-1 and not stat.S_ISDIR(st.st_mode):
            return None,"unexpected directory layout"
    if not stat.S_ISREG(st.st_mode):
        return None,"not a regular file"
    return st,"regular"

MATH = "/usr/lib/system/libmathCommon.A.dylib"
SYSTEM = "/usr/lib/libSystem.B.dylib"
GCC = "/usr/lib/libgcc_s.1.dylib"
BSM = "/usr/lib/libbsm.dylib"
LOADER = "/usr/lib/dyld"
KNOWN = (LOADER,BSM,GCC,SYSTEM,MATH)

def header(data,kind,details=False):
    # Read the sole PPC32 slice from a thin or universal Mach-O.
    need(len(data)>=28,"short header")
    magic = struct.unpack(">I",data[:4])[0]
    base,size,outer = 0,len(data),None
    if magic in (0xcafebabe,0xbebafeca):
        order = {0xcafebabe:">",0xbebafeca:"<"}[magic]
        n = struct.unpack(order+"I",data[4:8])[0]
        need(1<=n<=128 and 8+20*n<=len(data),"bad architecture count")
        spans = []
        for i in range(n):
            off = 8+20*i
            cpu,sub,start,count,align = struct.unpack(order+"5I",data[off:off+20])
            need(align<=30 and not start%(1<<align) and start>=8+20*n and
                 count>=28 and start+count<=len(data),"invalid architecture range")
            spans.append((start,start+count))
            if cpu==18:
                need(outer is None,"multiple PPC32 slices")
                base,size,outer = start,count,sub
        spans.sort()
        for i in range(1,n):
            need(spans[i-1][1]<=spans[i][0],"overlapping architecture ranges")
        need(outer is not None,"no PPC32 slice")
    magic,cpu,sub,typ,n,total,flags = struct.unpack(">7I",data[base:base+28])
    need(magic==0xfeedface and cpu==18 and typ==kind,"unexpected PPC32 file type")
    need(outer is None or outer==sub,"PPC32 header mismatch")
    need(0<n<=4096 and n*8<=total<=size-28,"invalid load command table")
    pos = base+28
    end = pos+total
    requests = []
    paths = []
    for i in range(n):
        need(pos+8<=end,"short load command")
        cmd,length = struct.unpack(">2I",data[pos:pos+8])
        need(length>=8 and length%4==0 and pos+length<=end,"invalid load command")
        if cmd in (0xe,0xc,0x80000018,0x8000001f,0x80000023,0x20):
            minimum = 24
            if cmd==0xe:
                minimum = 12
            need(length>=minimum,"short dependency record")
            off = struct.unpack(">I",data[pos+8:pos+12])[0]
            need(minimum<=off<length,"invalid dependency offset")
            term = data.find("\x00".encode("ascii"),pos+off,pos+length)
            need(term>pos+off,"invalid dependency name")
            raw = data[pos+off:term]
            requests.append((cmd,raw))
            known = [p for p in KNOWN if p.encode("ascii")==raw]
            paths.append((known or ["other"])[0])
        pos += length
    need(pos==end,"unexpected load command length")
    if details:
        return sub,paths,data[base:base+size],requests
    return sub,paths

def stamp(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mode, st.st_mtime, st.st_ctime

def open_input(rel, dev, limit):
    st, why = inspect_file(rel, dev)
    need(st is not None, rel+" "+why)
    path = ROOT+"/"+rel
    need(0 < st.st_size <= limit and os.path.realpath(path)==path,
         "Unexpected size or path for "+rel)
    fd = os.open(path, os.O_RDONLY | getattr(os,"O_NOFOLLOW",0) | getattr(os,"O_NONBLOCK",0))
    f = os.fdopen(fd,"rb")
    if stamp(os.fstat(fd))!=stamp(st):
        f.close()
        raise Stop("File changed before read: "+rel)
    return f,st

def stable(f,rel,st):
    need(stamp(os.fstat(f.fileno()))==stamp(st) and
         stamp(os.lstat(ROOT+"/"+rel))==stamp(st),"File changed during read: "+rel)

def checked(rel,dev,digest):
    f,st=open_input(rel,dev,16777216)
    try:
        data=f.read(st.st_size+1)
        stable(f,rel,st)
    finally:
        f.close()
    need(len(data)==st.st_size and hashlib.sha256(data).hexdigest()==digest,
         "Reference mismatch: "+rel)
    return data,st

def absent(rel):
    try:
        os.lstat(ROOT+"/"+rel)
    except OSError:
        if sys.exc_info()[1].errno==errno.ENOENT:
            return
        raise
    raise Stop("Unexpected "+rel+". Check that this is the restored spare.")

def baseline(dev):
    for rel in ("sbin/"+SAVE,"sbin/"+TEMP,"s126"):
        absent(rel)
    supervisor,a=checked("sbin/"+ACTIVE,dev,SUP)
    original,b=checked("sbin/"+ORIGINAL,dev,APPLE)
    executable(ROOT+"/sbin/"+ACTIVE)
    executable(ROOT+"/sbin/"+ORIGINAL)
    for name,digest in MARKERS[:3]:
        checked(name,dev,digest)
    need(header(original,2)==(10,[LOADER,BSM,GCC,SYSTEM]),"Unexpected Apple load requests.")
    need("DYLD_SHARED_REGION=avoid\x00".encode("ascii") in supervisor and
         "DYLD_LIBRARY_PATH=/SaharaCompat07/patched\x00".encode("ascii") in supervisor,
         "Missing supervisor settings.")
    return stamp(a),stamp(b)

TOOLS = ("bin/launchctl","bin/sh","bin/bash")
def read_tool(dev,rel):
    need(rel in TOOLS,"Unexpected tool path.")
    f,st=open_input(rel,dev,16777216)
    try:
        data=f.read(st.st_size+1)
        need(len(data)==st.st_size,"Partial executable read.")
        executable(ROOT+"/"+rel)
        stable(f,rel,st)
    finally:
        f.close()
    return data,stamp(st)

# Model only the PPC750 row in dyld-97.1. The host running this
# check is the G4, so querying that host would give the wrong answer.
def model(sub):
    if sub in (9,0):
        return "listed"
    return "excluded"

def compare_images(original,checkpoint,loader):
    a,paths,left,requests=header(original,2,True)
    b,other,right,second=header(checkpoint,2,True)
    need(a==10 and b==0 and paths==[LOADER,BSM,GCC,SYSTEM] and
         requests==second,"Unexpected executable pair or load requests.")
    need(len(left)==len(right),"Unexpected PPC32 slice sizes.")
    sub,paths,image,links=header(loader,7,True)
    need(sub==10 and not links and
         "@(#)PROGRAM:dyld  PROJECT:dyld-97.1\n\x00".encode("ascii") in image and
         "\x00incompatible cpu-subtype\x00".encode("ascii") in image,
         "Unexpected PPC32 loader identification or diagnostic.")
    # Compare bytes beyond the fixed 28-byte mach_header. This includes
    # load commands and data. It is not an instruction count.
    count=sum(1 for i in range(28,len(left)) if left[i]!=right[i])
    need(count>0,"Expected a distinct diagnostic beyond the fixed header.")
    return a,b,count

def restored(dev):
    for name in ("Sahara-130-saved-supervisor","Sahara-130-staging"):
        absent("sbin/"+name)
    return baseline(dev)

# Counts only, for PPC32 big-endian __TEXT,__text. Ignore operands.
# Encodings checked against Apple's cctools-750 as/ppc-opcode.h.
def counts(code):
    need(len(code)>0 and len(code)%4==0,"Incomplete code words.")
    result=[0,0,0,0]
    for i in range(0,len(code),4):
        word=struct.unpack_from(">I",code,i)[0]
        index=pattern(word)
        if index is not None:
            result[index]+=1
    return tuple(result)

def field(label):
    return label.encode("ascii").ljust(16,"\x00".encode("ascii"))

# Static, conservative within one code section. Collect counts only.
def pattern(word):
    op=word & 0xfc0007ff
    if op==0x100004c4:
        return 0
    if op==0x7c0000ce:
        return 1
    if op==0x7c0001ce:
        return 2
    if word>>26==4:
        return 3
    return None

def nearby(code,pos,word):
    # Look only at consecutive words. A different branch could enter
    # the middle of this window, so this is not a data-flow guarantee.
    if pattern(word)!=0 or ((word>>16)&31)!=((word>>11)&31):
        return None
    reg=(word>>21)&31
    stores=0
    for off in range(pos+4,min(len(code),pos+17*4),4):
        w=struct.unpack_from(">I",code,off)[0]
        if pattern(w)==2 and (w>>21)&31==reg:
            stores+=1
        elif w>>26 not in (14,32,36):
            break
    return stores

# Each scalar register is a pair (entry symbol or None, byte offset).
# A new load discards all knowledge of that register. Unknown sums
# never count as a known address. No address is used for a memory read.
def footprint(code,pos,w,layouts=None):
    if not nearby(code,pos,w):
        return None
    regs=[(i,0) for i in range(32)]
    dest=(w>>21)&31
    addresses=[]
    for off in range(pos+4,min(len(code),pos+17*4),4):
        inst=struct.unpack_from(">I",code,off)[0]
        op=inst>>26
        d,a,b=(inst>>21)&31,(inst>>16)&31,(inst>>11)&31
        left=(None,0) if a==0 else regs[a]
        if op==14:
            imm=struct.unpack_from(">h",code,off+2)[0]
            regs[d]=None if left is None else (left[0],left[1]+imm)
        elif op==32:
            regs[d]=None
        elif op==36:
            continue
        elif pattern(inst)==2 and d==dest:
            right=regs[b]
            if left is None or right is None:
                return "unresolved"
            if (left[0] is None)==(right[0] is None):
                return "unresolved"
            ref=right[0] if left[0] is None else left[0]
            addresses.append((ref,left[1]+right[1]))
        else:
            break
    if len(set(r for r,v in addresses))!=1:
        return "unresolved"
    if layouts is not None:
        layouts.append(tuple(v for r,v in addresses))
    offsets=sorted(v for r,v in addresses)
    if offsets==[0,16,32,48]:
        return "block"
    return "other"

def verify_model():
    # Compare the final bytes within a private 96-byte model only.
    # Misaligned vector addresses use the containing 16-byte block.
    orderings=((0,16,48,32),(48,16,32,0))
    cases=0
    for order in orderings:
        for residue in range(16):
            for seed in (1,85,170,255):
                vector=[seed]*96
                scalar=list(vector)
                for offset in order:
                    start=(16+residue+offset)&~15
                    vector[start:start+16]=[0]*16
                for i in range(16,80,4):
                    scalar[i:i+4]=[0]*4
                need(len(vector)==96 and vector==scalar and
                     scalar==[seed]*16+[0]*64+[seed]*16,"Scratch comparison failed.")
                cases+=1
    return cases


# Only model a straight-line sequence following a known self-XOR.
# Treat each register's initial value as a distinct symbolic source.
def extend_group(code,pos,w):
    need(nearby(code,pos,w),"Expected a prior store group.")
    regs=[(i,0) for i in range(32)]
    dest=(w>>21)&31
    source=None
    vectors=[]
    scalar=[]
    why="64-word limit"
    used=0
    for step in range(1,65):
        off=pos+step*4
        if off+4>len(code):
            why="section end"
            break
        inst=struct.unpack_from(">I",code,off)[0]
        op=inst>>26
        d,a,b=(inst>>21)&31,(inst>>16)&31,(inst>>11)&31
        left=(None,0) if a==0 else regs[a]
        imm=struct.unpack_from(">h",code,off+2)[0]
        if op==14:
            regs[d]=None if left is None else (left[0],left[1]+imm)
        elif op==32:
            regs[d]=None
        elif op==36:
            scalar.append(None if left is None else (left[0],left[1]+imm))
        elif pattern(inst)==2 and d==dest:
            right=regs[b]
            if left is None or right is None or (left[0] is None)==(right[0] is None):
                why="unresolved vector address"
                break
            symbol=right[0] if left[0] is None else left[0]
            if source is None:
                source=symbol
            if symbol!=source:
                why="different vector base"
                break
            vectors.append((step,left[1]+right[1]))
        else:
            if op in (16,17,18,19):
                why="control or system instruction"
            elif pattern(inst) is not None:
                why="other vector pattern"
            else:
                why="other instruction"
            break
        used=step
    before=tuple(offset for step,offset in vectors if step<=16)
    after=tuple(offset for step,offset in vectors if step>16)
    same=tuple(v[1] for v in scalar if v is not None and source is not None and v[0]==source)
    return before,after,used,why,same,len(scalar)-len(same)

def block_coverage(offsets,same):
    # Offset 160 refers to bytes 160..175 relative to the rounded base.
    # Scalar coverage concerns addresses only. Values may be nonzero.
    need(0<len(offsets)<=64 and len(same)<=64,"Invalid group size.")
    touched=partial=complete=0
    for low in range(16):
        if any((low+x)//16==10 for x in offsets):
            touched+=1
        mask=set()
        for addr in same:
            for byte in range(addr+low,addr+low+4):
                if 160<=byte<176:
                    mask.add(byte)
        if len(mask)==16:
            complete+=1
        elif mask:
            partial+=1
    return touched,partial,complete

def report_window(rel,index,window):
    before,after,used,why,same,other=window
    text=", ".join(str(x) for x in after) or "none"
    say("  Group %d: %d words modeled, stopped at %s."%(index+1,used,why))
    say("  Original stores %d. Additional offsets after word 16: %s."%(len(before),text))
    say("  Scalar stores: same base %d, other or unknown %d."%(len(same),other))
    if rel=="bin/sh" and index==1:
        v,p,c=block_coverage(before+after,same)
        say("  Block +160: vector %d/16, scalar partial %d/16, scalar full %d/16."%(v,p,c))
        say("  Scalar values unknown. Only same-base stores counted here.")


def follow(w,pc,todo):
    indirect=0
    op=w>>26
    # A zero word or unconditional trap ends this modeled path.
    if w==0 or (op==3 or (op==31 and (w>>1)&1023==4)) and (w>>21)&31==31:
        return indirect
    if op==18 or op==16:
        bits=(26 if op==18 else 16)
        delta=w & ((1<<bits)-4)
        if delta & (1<<(bits-1)):
            delta-=1<<bits
        dest=(0 if w&2 else pc)+delta
        todo.append(dest & 0xffffffff)
        # Follow fall-through for conditional branches and assume
        # calls can return. Do not infer which condition was true.
        if not w&1 and (op==18 or (w>>21)&20==20):
            return indirect
    elif op==19:
        xo=(w>>1)&1023
        if xo in (16,528):
            if xo==528 or w&1:
                indirect+=1
            if not w&1 and (w>>21)&20==20:
                return indirect
        elif xo==50:
            return indirect
    elif op==17:
        # Include both Darwin PPC syscall continuations.
        todo.append(pc+8)
    todo.append(pc+4)
    return indirect

# The two sections may have intervening data. Resolve each PC against
# the section table rather than concatenating bytes across the gap.
def check_sections(sections):
    need(len(sections)==2,"Expected two loader code sections.")
    ranges=[]
    for base,code,loc in sections:
        need(0<=base and 0<=loc and base%4==loc%4==0 and
             0<len(code)<=8388608 and len(code)%4==0 and
             base+len(code)<=4294967296,"Invalid loader code range.")
        ranges.append((base,loc,len(code)))
    (a,b,n),(c,d,m)=ranges
    need((a+n<=c or c+m<=a) and (b+n<=d or d+m<=b),
         "Overlapping loader code.")

def section_at(sections,pc):
    for i in (0,1):
        base,code,loc=sections[i]
        if base<=pc<base+len(code):
            return i
    return None

def trace_sections(sections,roots):
    check_sections(sections)
    need(0<len(roots)<=1024,"Unexpected loader roots.")
    for pc in roots:
        need(pc%4==0 and section_at(sections,pc) is not None,
             "Loader root outside selected code.")
    from array import array
    visited=[array("B",[0])*(len(x[1])//4) for x in sections]
    todo=list(roots)
    sizes=[0,0]
    hits=[0,0,0,0]
    outside=indirect=0
    while todo:
        pc=todo.pop()
        i=section_at(sections,pc)
        if i is None:
            outside+=1
            continue
        base,code,loc=sections[i]
        word=(pc-base)//4
        if visited[i][word]:
            continue
        visited[i][word]=1
        sizes[i]+=1
        w=struct.unpack_from(">I",code,pc-base)[0]
        k=pattern(w)
        if k is not None:
            hits[k]+=1
        indirect+=follow(w,pc,todo)
    return tuple(sizes),tuple(hits),outside,indirect

def loader_summary(sections,entry,init):
    check_sections(sections)
    need(len(init)==4 and len(set(init))==4 and
         all(section_at(sections,x)==1 for x in init) and
         section_at(sections,entry)==0,"Unexpected loader initializer layout.")
    rows=[trace_sections(sections,[entry])]
    rows.extend(trace_sections(sections,[pc]) for pc in init)
    union=trace_sections(sections,init)
    for column in (0,1):
        for i,v in enumerate(union[column]):
            counts_here=[r[column][i] for r in rows[1:]]
            need(max(counts_here)<=v<=sum(counts_here),"Loader union mismatch.")
    rows.append(union)
    return len(sections[1][1])//4,counts(sections[1][1]),tuple(rows)

def show_loader(result):
    n,raw,rows=result
    say("dyld: four distinct initializer pointers in __StaticInit.")
    say("Selected patterns in order: vxor/lvx/stvx/other opcode 4.")
    say("Whole __StaticInit: %d words, hits %d/%d/%d/%d."%((n,)+raw))
    for name,row in zip(("Entry","Init 1","Init 2","Init 3","Init 4","Init union"),rows):
        sizes,hits,outside,indirect=row
        say("%s: text %d, StaticInit %d, hits %d/%d/%d/%d, outside %d, indirect %d."%
            ((name,)+sizes+hits+(outside,indirect)))
    say("Union counts shared words once. Indirect targets were not followed.")

def walk(code,base,roots,first=False,groups_out=None,layouts=None,windows=None):
    zero=groups=stores=0
    # One byte per instruction. Bound the walk by the section size.
    from array import array
    need(len(code)>0 and len(code)%4==0 and base%4==0,"Bad text range.")
    end=base+len(code)
    seen=array("B",[0])*(len(code)//4)
    todo=list(roots)
    for pc in todo:
        need(base<=pc<end and pc%4==0,"Startup pointer outside code.")
    total=outside=indirect=0
    hits=[0,0,0,0]
    while todo:
        pc=todo.pop()
        if not base<=pc<end:
            outside+=1
            continue
        idx=(pc-base)//4
        if seen[idx]:
            continue
        seen[idx]=1
        total+=1
        w=struct.unpack_from(">I",code,pc-base)[0]
        k=pattern(w)
        if k is not None:
            hits[k]+=1
            if first:
                count=nearby(code,pc-base,w)
                if count is not None:
                    zero+=1
                    if count:
                        groups+=1
                        stores+=count
                        if groups_out is not None:
                            groups_out.append(footprint(code,pc-base,w,layouts))
                            if windows is not None:
                                windows.append(extend_group(code,pc-base,w))
                continue
        indirect+=follow(w,pc,todo)
    if first:
        return tuple(hits),zero,groups,stores
    return (total,tuple(hits),outside,indirect)

def paths(blob,kind):
    sub,_,image,requests=header(blob,kind,True)
    n,total=struct.unpack_from(">2I",image,16)
    offset=28
    code=None
    entry=None
    initial=[]
    extra=None
    for i in range(n):
        cmd,length=struct.unpack_from(">II",image,offset)
        if cmd==5:
            need(entry is None and length>=176,"Unexpected UNIX thread record.")
            flavor,count,entry=struct.unpack_from(">3I",image,offset+8)
            need(flavor==1 and count==40,"Unexpected initial PowerPC state.")
        if cmd==1:
            need(length>=56,"Short segment.")
            seg,va,vs,fo,fs,maximum,prot,num,flags=struct.unpack_from(">16s8I",image,offset+8)
            need(length==56+num*68,"Unexpected section table.")
            for j in range(num):
                pos=offset+56+68*j
                name,owner,start,size,loc=struct.unpack_from(">16s16s3I",image,pos)
                typ=struct.unpack_from(">I",image,pos+56)[0]&255
                text=name==field("__text") and owner==field("__TEXT")
                extra_code=kind==7 and name==field("__StaticInit") and owner==field("__TEXT")
                if not text and not extra_code and typ!=9:
                    continue
                need(seg==owner and size>0 and size%4==0 and loc%4==0 and start%4==0,
                     "Invalid startup section.")
                need(28+total<=loc and fo<=loc and loc+size<=fo+fs<=len(image)
                     and va<=start and start+size<=va+vs<=4294967296
                     and loc-fo==start-va,"Invalid startup section bounds.")
                if text:
                    need(code is None and prot&4 and typ==0 and size<=8388608,
                         "Unexpected code section.")
                    code=image[loc:loc+size]
                    base=start
                    textloc=loc
                elif extra_code:
                    need(extra is None and prot&4 and typ==0 and size<=8388608,
                         "Unexpected loader initializer section.")
                    extra=(start,image[loc:loc+size],loc)
                else:
                    need(len(initial)+size//4<=1024,"Too many initializers.")
                    initial.extend(struct.unpack_from(">%dI"%(size//4),image,loc))
        offset+=length
    need(code is not None and entry is not None,"Missing code or UNIX thread entry.")
    whole=(sub,len(code)//4)+counts(code)
    # Some images use a separate __StaticInit section. Keep these
    # roots visible but outside the 1.32 __text comparison.
    inside=[addr for addr in initial if base<=addr<base+len(code)]
    entry_result=walk(code,base,[entry])
    init_result=walk(code,base,inside)
    clusters=[]
    layouts=[]
    windows=[]
    first_entry=walk(code,base,[entry],True,clusters,layouts,windows)
    first_init=walk(code,base,inside,True)
    for original,cut in ((entry_result,first_entry),(init_result,first_init)):
        need(all(x<=y for x,y in zip(cut[0],original[1])),"Inconsistent first counts.")
    summary=None
    if kind==7:
        need(extra is not None,"Loader initializer section missing.")
        summary=loader_summary(((base,code,textloc),extra),entry,initial)
    return (whole,entry_result,len(initial),init_result,len(initial)-len(inside),
            first_entry,first_init,tuple(clusters),tuple(layouts),tuple(windows),summary)

PRIOR={
    'sbin/launchd.original': ((8275, (2, 0, 8, 0), 385, 7), 1, (594, (0, 0, 0, 0), 48, 0), 0),
    's79/launchd-checkpoint': ((2807, (0, 0, 0, 0), 126, 0), 1, (23, (0, 0, 0, 0), 2, 0), 0),
    'usr/lib/dyld': ((21007, (0, 0, 0, 0), 11, 243), 4, (0, (0, 0, 0, 0), 0, 0), 4),
    'bin/launchctl': ((380, (0, 0, 0, 0), 29, 1), 0, (0, (0, 0, 0, 0), 0, 0), 0),
    'bin/sh': ((52078, (20, 5, 190, 1), 1779, 63), 0, (0, (0, 0, 0, 0), 0, 0), 0),
    'bin/bash': ((127970, (0, 0, 0, 0), 2162, 97), 0, (0, (0, 0, 0, 0), 0, 0), 0),
}

EXPECTED={
    'sbin/launchd.original': (10, 25715, 2, 0, 8, 0),
    's79/launchd-checkpoint': (0, 25715, 2, 0, 8, 0),
    'usr/lib/dyld': (10, 40650, 0, 12, 12, 0),
    'bin/launchctl': (10, 6974, 1, 0, 1, 0),
    'bin/sh': (10, 134367, 44, 10, 452, 3),
    'bin/bash': (0, 301965, 0, 0, 0, 0),
}

FIRST={
    'sbin/launchd.original': (((2, 0, 0, 0), 2, 2, 8), ((0, 0, 0, 0), 0, 0, 0)),
    's79/launchd-checkpoint': (((0, 0, 0, 0), 0, 0, 0), ((0, 0, 0, 0), 0, 0, 0)),
    'usr/lib/dyld': (((0, 0, 0, 0), 0, 0, 0), ((0, 0, 0, 0), 0, 0, 0)),
    'bin/launchctl': (((0, 0, 0, 0), 0, 0, 0), ((0, 0, 0, 0), 0, 0, 0)),
    'bin/sh': (((5, 0, 2, 0), 5, 2, 8), ((0, 0, 0, 0), 0, 0, 0)),
    'bin/bash': (((0, 0, 0, 0), 0, 0, 0), ((0, 0, 0, 0), 0, 0, 0)),
}

def group_report(rel,groups):
    # Leopard's system Python lacks tuple.count. Tally in one pass.
    totals={"block":0,"other":0,"unresolved":0}
    for item in groups:
        need(item in totals,"Unrecognized store group.")
        totals[item]+=1
    return ("/%s: groups %d, 64-byte shapes %d, other %d, unresolved %d."%
            (rel,len(groups),totals["block"],totals["other"],totals["unresolved"]))

# Measure only relative store locations in the bounded first-match windows.
# A rounded block index is a model coordinate, never a disk or RAM address.
def describe(offsets):
    need(0<len(offsets)<=16,"Invalid store count.")
    contiguous=exact=overlap=gaps=0
    widths=[]
    for residue in range(16):
        blocks=set((v+residue)//16 for v in offsets)
        widths.append(16*len(blocks))
        if len(blocks)<len(offsets):
            overlap+=1
        if max(blocks)-min(blocks)+1!=len(blocks):
            gaps+=1
        elif len(blocks)==4:
            contiguous+=1
        if blocks==set((0,1,2,3)):
            exact+=1
    return min(widths),max(widths),contiguous,exact,overlap,gaps

def profile(rel,layouts):
    say("/%s: %d zero-store groups."%(rel,len(layouts)))
    for i,offsets in enumerate(layouts):
        lo,hi,run,exact,repeat,gaps=describe(offsets)
        say("  Group %d offsets in order: %s."%
            (i+1,", ".join(str(v) for v in offsets)))
        say("  Distinct bytes %d to %d. Contiguous 64 %d/16, at base %d/16."%
            (lo,hi,run,exact))
        say("  Repeated blocks %d/16, gaps %d/16."%(repeat,gaps))

def replay(layouts):
    # Compare a sparse byte model against independent block arithmetic.
    # Each word-store pass must leave all unselected guard bytes intact.
    count=0
    for offsets in layouts:
        describe(offsets)
        for residue in range(16):
            vector=set()
            for delta in offsets:
                start=(residue+delta)&~15
                vector.update(range(start,start+16))
            words=set()
            for block in set((delta+residue)//16 for delta in offsets):
                for word in range(4):
                    start=16*block+4*word
                    words.update(range(start,start+4))
            need(words==vector,"Scratch coverage differs.")
            probes=set()
            for byte in vector:
                probes.update((byte-1,byte,byte+1))
            for fill in (85,170):
                left=dict((x,fill) for x in probes)
                right=left.copy()
                for x in vector:
                    left[x]=0
                for x in words:
                    right[x]=0
                need(left==right and all(right[x]==fill for x in probes-words),
                     "Scratch guard mismatch.")
                count+=1
    return count


LAYOUTS={'sbin/launchd.original': ((0, 16, 48, 32), (48, 16, 32, 0)), 'bin/sh': ((64,), (64, 176, 80, 96, 112, 128, 144))}

WINDOWS={'sbin/launchd.original': (((0, 16, 48, 32), (), 11, 'control or system instruction', (), 3), ((48, 16, 32, 0), (), 13, 'other instruction', (), 3)), 'bin/sh': (((64,), (), 5, 'other instruction', (), 0), ((64, 176, 80, 96, 112, 128, 144), (160,), 17, 'control or system instruction', (), 0))}

LOADER138=(218, (0, 0, 0, 0), (((21007, 0), (0, 0, 0, 0), 11, 243), ((1955, 118), (0, 0, 0, 0), 5, 25), ((1955, 26), (0, 0, 0, 0), 5, 25), ((1955, 26), (0, 0, 0, 0), 5, 25), ((1955, 48), (0, 0, 0, 0), 5, 25), ((1955, 218), (0, 0, 0, 0), 5, 25)))

# Inspect only these fixed files, never a path taken from a Mach-O.
# sysctl is listed for hardware identification planning only.
CONTROLS=("usr/bin/true","usr/bin/false","bin/echo","bin/pwd",
          "usr/bin/basename","usr/bin/dirname","usr/bin/printf","usr/bin/uname")
INFO="usr/sbin/sysctl"
CANDIDATES=CONTROLS+(INFO,)

def candidate(blob):
    sub,names,image,req=header(blob,2,True)
    row=paths(blob,2)
    n,words=row[0][:2]
    need(n==sub,"Inconsistent PPC32 subtype.")
    thin=len(image)==len(blob)
    vector=sum(row[0][2:])
    # Compare the ordered loader and ordinary library requests. Only
    # include names already known to this reader, never arbitrary strings.
    libraries=[name for name in names if name!=LOADER]
    simple=(names and len(libraries)+1==len(names) and SYSTEM in libraries
            and len(set(libraries))==len(libraries)
            and all(name in (SYSTEM,GCC) for name in libraries)
            and all(cmd==(14 if name==LOADER else 12)
                    for name,(cmd,raw) in zip(names,req)))
    reason="eligible"
    if sub not in (0,9,10):
        reason="other subtype"
    elif not simple:
        reason="other load requests"
    elif row[2]:
        reason="initializer pointers"
    elif vector:
        reason="selected patterns"
    fmt="thin" if thin else "universal"
    # The file digest is a repeatability check, not evidence of origin.
    return (sub,fmt,words,vector,row[2],tuple(names),reason,hashlib.sha256(blob).hexdigest())

def inspect_candidate(rel,dev):
    need(rel in CANDIDATES,"Unknown utility path.")
    st,why=inspect_file(rel,dev)
    if st is None:
        return None,why,None
    record=stamp(st)
    mode=stat.S_IMODE(st.st_mode)
    if not (mode & int("111",8)) or mode & int("7022",8):
        return None,"permissions skipped",record
    if not 0<st.st_size<=4194304:
        return None,"size skipped",record
    f,opened=open_input(rel,dev,4194304)
    try:
        need(record==stamp(opened),"Utility changed before read.")
        blob=f.read(st.st_size+1)
        need(len(blob)==st.st_size,"Incomplete utility read.")
        stable(f,rel,opened)
    finally:
        f.close()
    try:
        info=candidate(blob)
    except Stop:
        return None,"unsupported or incomplete PPC32 image",record
    return info,"",record

def match_controls(results):
    pairs=[]
    for a in CONTROLS:
        x=results.get(a)
        if not x or x[6]!="eligible" or x[0] not in (0,9):
            continue
        for b in CONTROLS:
            y=results.get(b)
            if not y or y[6]!="eligible" or y[0]!=10:
                continue
            if x[1]==y[1] and x[5]==y[5]:
                pairs.append((x[2]+y[2],a,b))
    pairs.sort()
    return pairs

def show_controls(results,skipped):
    labels={LOADER:"dyld",SYSTEM:"System",GCC:"gcc",BSM:"bsm",MATH:"math"}
    say("Static comparison only. No utility was launched.")
    say("PPC750 model: 0 and 9 listed, 10 excluded. Apple launchd requests 10.")
    for rel in CANDIDATES:
        if rel not in results:
            say("/%s: %s."%(rel,skipped[rel]))
            continue
        sub,fmt,words,vector,init,names,reason,digest=results[rel]
        deps=",".join(labels.get(x,"other") for x in names[:8]) or "none"
        if len(names)>8:
            deps+=",more"
        if rel==INFO:
            reason="inventory only"
        say("/%s: subtype %d %s, %d words, hits %d, init %d, %s, %s."%
            (rel,sub,fmt,words,vector,init,deps,reason))
    pairs=match_controls(results)
    if pairs:
        total,a,b=pairs[0]
        say("Matching pairs: %d. Smallest by combined text size:"%len(pairs))
        for rel in (a,b):
            say("  /%s subtype %d SHA256 %s"%(rel,results[rel][0],results[rel][7]))
    else:
        say("No matching pair among the selected utilities.")
    say("Different programs can behave differently even with matching library requests.")

SUPPORT=(
    ('SaharaMount24/mount', '077c570ebd48bb62f8470d71155f9ce3d3204764d4c9501e66a8dd703e2226a3'),
    ('SaharaMount24/libutil.dylib', 'c83d8ecc53460111e120e95becf68a48bb52f4b3fc6ec6fdb29293de418bed0b'),
    ('SaharaCompat07/patched/libSystem.B.dylib', 'f54137696b352b5b436708a692e9aaedf8a2cc0119fcd757bd1e85a0f497fb07'),
    ('SaharaCompat07/patched/libgcc_s.1.dylib', '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb'),
    ('SaharaCompat07/patched/libmathCommon.A.dylib', '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798'),
    ('SaharaCompat07/patched/libiconv.2.dylib', '2ee09343e7f77fc7175b022537e597d4ada7584feab1cfd8127b7d74474a6eea'),
    ('SaharaCompat07/patched/libncurses.5.4.dylib', '09f9242d22933ccd58cbccef0878c7c1d54d401afd407ba60e6c8703d429484d'),
)

# Compare all and only the fields observable in the 1.39 hardware report.
SIZES139=(35,35,188,124,146,81,798,257,2232)
def check_controls(results):
    for rel,size in zip(CANDIDATES,SIZES139):
        need(rel in results,"Missing or skipped 1.39 utility: /"+rel)
        x=results[rel]
        need(x[:6]==(10,"universal",size,0,0,(LOADER,GCC,SYSTEM)),
             "Utility changed from 1.39: /"+rel)
        if rel!=INFO:
            need(x[6]=="eligible","Load requests changed: /"+rel)
    need(not match_controls(results),"Unexpected matched pair.")

def check_bash(blob):
    sub,labels,image,links=header(blob,2,True)
    names=(SYSTEM,"/usr/lib/libiconv.2.dylib","/usr/lib/libncurses.5.4.dylib")
    expected=[(14,LOADER.encode("ascii"))]+[(12,v.encode("ascii")) for v in names]
    need(sub==0 and sorted(links)==sorted(expected),"Unexpected /bin/bash dependencies.")
    return hashlib.sha256(blob).hexdigest()

def verify_support(dev,reads):
    for name,digest in SUPPORT:
        blob,st=checked(name,dev,digest)
        is_mount=name=="SaharaMount24/mount"
        need(header(blob,2 if is_mount else 6)[0]==0,"Unexpected support subtype: "+name)
        need(not stat.S_IMODE(st.st_mode) & int("7022",8),"Unexpected support mode: "+name)
        if is_mount:
            executable(ROOT+"/"+name)
        reads.append((name,stamp(st)))

def show_pair(results,bash_digest):
    say("Prior scans match through 1.39. Nine utilities have PPC32 subtype 10.")
    say("Verified the mount helper, its library and five compatibility libraries.")
    say("A /bin/bash subtype 0 SHA256 "+bash_digest)
    say("B /bin/echo subtype 10 SHA256 "+results["bin/echo"][7])
    say("Different programs and dependencies. No matched pair.")
    say("G3 pending. See 01-G3.txt for the spare-only console check.")
    say("S140 G4 CHECK COMPLETE. No changes to the spare.")

def run():
    identity=target()
    dev=identity[2]
    before=restored(dev)
    say("S140 restored spare verified. G4 preflight only.")
    original,st=checked("sbin/"+ORIGINAL,dev,APPLE)
    check,st=checked(MARKERS[1][0],dev,MARKERS[1][1])
    loader,ld=checked(LOADER[1:],dev,DYLD)
    need(compare_images(original,check,loader)==(10,0,3753),"Unexpected executable pair.")
    rows=[("sbin/"+ORIGINAL,paths(original,2)),(MARKERS[1][0],paths(check,2)),
          (LOADER[1:],paths(loader,7))]
    reads=[(LOADER[1:],stamp(ld))]
    for rel in TOOLS:
        data,record=read_tool(dev,rel)
        reads.append((rel,record))
        rows.append((rel,paths(data,2)))
        if rel=="bin/bash":
            bash_digest=check_bash(data)
    results={}
    for rel in CANDIDATES:
        info,why,record=inspect_candidate(rel,dev)
        if record is not None:
            reads.append((rel,record))
        need(info is not None,"Cannot confirm /"+rel+" "+why)
        results[rel]=info
    verify_support(dev,reads)
    need(target()==identity and restored(dev)==before,"Volume or boot files changed.")
    for rel,record in reads:
        need(stamp(os.lstat(ROOT+"/"+rel))==record,"Input changed: "+rel)
    need(target()==identity,"Spare changed at completion.")
    for rel,row in rows:
        need(row[0]==EXPECTED[rel],"Scan differs from 1.32 for /"+rel)
        need(row[1:5]==PRIOR[rel],"Paths differ from 1.33 for /"+rel)
        need(row[5:7]==FIRST[rel],"First candidates differ from 1.34 for /"+rel)
        need(len(row[7])==row[5][2],"Group count mismatch.")
        expected={"sbin/launchd.original":("block","block"),
                  "bin/sh":("other","other")}.get(rel,())
        need(row[7]==expected,"Groups differ from 1.35A for /"+rel)
        need(len(row[8])==len(expected) and sum(len(t) for t in row[8])==row[5][3],
             "Incomplete store group.")
        need(row[8]==LAYOUTS.get(rel,()),"Store offsets differ from 1.36 for /"+rel)
        need(tuple(win[0] for win in row[9])==row[8],"First 16 words differ for /"+rel)
        need(row[9]==WINDOWS.get(rel,()),"Store windows differ from 1.37 for /"+rel)
    need(verify_model()==128 and sum(replay(row[8]) for rel,row in rows)==128,
         "Prior scratch comparison incomplete.")
    expanded=[win[0]+win[1] for rel,row in rows for win in row[9]]
    shell=dict(rows)["bin/sh"][9][1]
    offsets=shell[0]+shell[1]
    need(replay(expanded)==128 and sorted(offsets)==list(range(64,192,16))
         and describe(offsets)==(128,128,0,0,0,0),"Extended coverage mismatch.")
    need(dict(rows)[LOADER[1:]][10]==LOADER138,"Loader results differ from 1.38.")
    check_controls(results)
    show_pair(results,bash_digest)

if __name__=="__main__":
    try:
        need(sys.platform=="darwin" and len(sys.argv)==1 and os.geteuid()!=0,
             "Run bash stage140.sh from the G4 Desktop without sudo.")
        run()
    except Stop:
        say("STOP: "+str(sys.exc_info()[1]))
        sys.exit(1)
    except (OSError,IOError,struct.error,OverflowError):
        say("STOP: Cannot read a required file or disk record. Leave the disk unchanged.")
        sys.exit(1)
