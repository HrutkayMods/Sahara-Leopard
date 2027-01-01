"""15.0.0 VerboseBoot. Model helper results and inspect supplied PPC32 bytes.

No disk reads, tool execution or configuration changes. The outcome model
uses launchd-258.25 launchctl.c as a reference. It does not identify an
offending image or establish filesystem health. Opcode counts are clues
only and do not establish reachability or processor compatibility.
"""
import hashlib, re, struct

class Stop(Exception):
    pass

def need(ok, message):
    if not ok:
        raise Stop(message)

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

ZERO="\0".encode("ascii")
SECTION_NAMES=("__text","__StaticInit","__textcoal_nt","__textcoal")
def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def field(name):
    return name.encode("ascii").ljust(16,ZERO)

def sections(blob,kind):
    sub,paths,image,requests=header(blob,kind,True)
    n,total=struct.unpack_from(">2I",image,16)
    offset=28
    regions=[]
    spans=[]
    initial=[]
    labels=dict((field(k),k) for k in SECTION_NAMES)
    for i in range(n):
        cmd,length=struct.unpack_from(">II",image,offset)
        if cmd==1:
            need(length>=56,"Short segment.")
            seg,va,vs,fo,fs,maximum,prot,num,flags=struct.unpack_from(">16s8I",image,offset+8)
            need(length==56+num*68,"Unexpected section table.")
            for j in range(num):
                pos=offset+56+68*j
                name,owner,start,size,loc=struct.unpack_from(">16s16s3I",image,pos)
                typ=struct.unpack_from(">I",image,pos+56)[0]&255
                iscode=owner==field("__TEXT") and name in labels
                if not iscode and typ!=9:
                    continue
                if size==0:
                    continue
                need(seg==owner and size%4==0 and loc%4==0 and start%4==0,
                     "Invalid startup section.")
                need(28+total<=loc and fo<=loc and loc+size<=fo+fs<=len(image)
                     and va<=start and start+size<=va+vs<=4294967296
                     and loc-fo==start-va,"Invalid startup section bounds.")
                for v,f,z in spans:
                    need((start>=v+z or start+size<=v) and
                         (loc>=f+z or loc+size<=f),"Overlapping startup sections.")
                spans.append((start,loc,size))
                if iscode:
                    label=labels[name]
                    need(prot&4 and typ in (0,11) and size<=33554432 and
                         label not in [r[0] for r in regions],"Unexpected code section.")
                    regions.append((label,start,image[loc:loc+size]))
                else:
                    need(len(initial)+size//4<=1024,"Too many initializers.")
                    initial.extend(struct.unpack_from(">%dI"%(size//4),image,loc))
        offset+=length
    need("__text" in [r[0] for r in regions],"Missing primary code section.")
    return regions,initial

VX={6:"lvsl",7:"lvebx",38:"lvsr",39:"lvehx",71:"lvewx",103:"lvx",
    135:"stvebx",167:"stvehx",199:"stvewx",231:"stvx",359:"lvxl",487:"stvxl"}

def vector_tag(w):
    if w>>26==4:return "op4"
    if w>>26==31 and not w&1:return VX.get((w>>1)&1023)
    return None

def fields(w):
    return w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31,(w>>1)&1023

def spr(w):
    op,d,a,b,x=fields(w)
    if op==31 and x in (339,467):return a+32*b
    return None

# 15.0.0 passed the System argument check. Model the helper boundary
# from launchd-258.25, launchctl.c lines 2728-2798 and 3004-3034.
def result1500(settings,normal,forced):
    need(all(type(x) is bool for x in list(settings)+[normal,forced]),"Expected success flags.")
    # Assume local read-only root, non-safe boot and no CD or netboot.
    failed=list(settings).count(False)
    if normal:return failed,("preen","remount requested")
    if forced:return failed,("preen","forced","remount requested")
    return failed,("preen","forced","halt requested")

def search1500(name):
    need(name in ("sysctl","fsck","fsck_hfs","mount","mount_hfs"),"Unknown tool.")
    return [folder+"/"+name for folder in ("usr/bin","bin","usr/sbin","sbin")]

def inventory1500(data,kind):
    need(kind in (2,6,7),"Unexpected image class.")
    sub,unused,image,requests=header(data,kind,True)
    libs=[]
    for cmd,raw in requests:
        # Display dependency names only. Never use them as input paths.
        if len(raw)<=160 and re.match("^[A-Za-z0-9@/_.+-]+\\Z".encode("ascii"),raw):
            libs.append(str(raw.decode("ascii")))
        else:libs.append("<unresolved>")
    return sub,digest(image),libs

def tags1500(data,kind):
    regions,unused=sections(data,kind)
    vector=save=0
    for label,base,body in regions:
        for i in range(0,len(body),4):
            w=struct.unpack_from(">I",body,i)[0]
            if vector_tag(w):vector+=1
            if spr(w)==256:save+=1
    return vector,save
