"""Sahara Leopard 1.77 BootstrapPaths. Read-only G4 inventory. Python 2.5+."""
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
    need(len(matches)==1,"Expected the spare at "+ROOT+". Check the G4 mount list. Do not rename a disk.")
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
    need(bus.startswith("FireWire"),"Use the restored FireWire spare after 1.70.")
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

SUPPORT=(
    ('SaharaMount24/mount', '077c570ebd48bb62f8470d71155f9ce3d3204764d4c9501e66a8dd703e2226a3'),
    ('SaharaMount24/libutil.dylib', 'c83d8ecc53460111e120e95becf68a48bb52f4b3fc6ec6fdb29293de418bed0b'),
    ('SaharaCompat07/patched/libSystem.B.dylib', 'f54137696b352b5b436708a692e9aaedf8a2cc0119fcd757bd1e85a0f497fb07'),
    ('SaharaCompat07/patched/libgcc_s.1.dylib', '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb'),
    ('SaharaCompat07/patched/libmathCommon.A.dylib', '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798'),
    ('SaharaCompat07/patched/libiconv.2.dylib', '2ee09343e7f77fc7175b022537e597d4ada7584feab1cfd8127b7d74474a6eea'),
    ('SaharaCompat07/patched/libncurses.5.4.dylib', '09f9242d22933ccd58cbccef0878c7c1d54d401afd407ba60e6c8703d429484d'),
)

PRIOR169=(
    ("s169/late","5e62352abe058409a8f61b7dfd8664c15e4ce7c26d6ad017145f54285bda1a0c"),
    ("s169/early","bc4647b24986cbcc2b95f64df6a8e6b01048573fd68dd58458d9eeb3f07d3545"),
    ("s169/c.sh","8e475641a1f089a4ecb03673dae20aa6184fe0df4fda286d08eeda48aea2e757"))
BASH140='b88ce3a563049c8c0fee69c42fcca86e81fe5ec811a5a160cd4eec4afb5803bd'
def digest(blob):
    return hashlib.sha256(blob).hexdigest()


ABSENT=("sbin/"+SAVE,"sbin/"+TEMP,"s126","sbin/Sahara-130-saved-supervisor",
        "sbin/Sahara-130-staging","sbin/Sahara-170-saved-supervisor",
        "sbin/Sahara-170-staging","sbin/launchd.s170")
PINS=(("sbin/"+ACTIVE,SUP),("sbin/"+ORIGINAL,APPLE),("usr/lib/dyld",DYLD),
      ("bin/bash",BASH140))+MARKERS[:3]+SUPPORT+PRIOR169
PINS+=(("bin/launchctl","9993084f804dc9d30344040f738d8909c83d6cfd8b3924f6d70b2aba86efcb34"),("bin/sh","849e10d0502bc9a71670933ce21c221ab1b1531ae5448f68d2ae7afa0d5dae3d"))
CTL=(
    '/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit',
    '/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation',
    '/usr/lib/libedit.2.dylib',
    '/System/Library/Frameworks/Security.framework/Versions/A/Security',
    '/usr/lib/libgcc_s.1.dylib',
    '/usr/lib/libSystem.B.dylib',
)
LIMIT=64*1024*1024

def guard():
    key=target()
    dev=key[2]
    for rel in ABSENT:
        absent(rel)
    seen=[]
    for rel,h in PINS:
        data,st=checked(rel,dev,h)
        if rel=="sbin/"+ACTIVE:
            need(st.st_nlink==1,"Unexpected supervisor link count.")
        if rel in ("sbin/"+ACTIVE,"sbin/"+ORIGINAL,"bin/bash","bin/sh","bin/launchctl"):
            executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    need(target()==key,"Spare changed during verification.")
    return key,seen

def read_local(rel,dev):
    f,st=open_input(rel,dev,LIMIT)
    try:
        blob=f.read(st.st_size+1)
        need(len(blob)==st.st_size,"Short read of "+rel)
        stable(f,rel,st)
    finally:
        f.close()
    return blob,stamp(st)

ZERO="\x00".encode("ascii")

def tables(b):
    # header() has already checked the PPC32 slice and command bounds.
    n,total,flags=struct.unpack_from(">3I",b,16)
    need(flags&0x80 and not flags&0x100,"Expected two-level namespace.")
    p=28
    sym=None
    dyn=None
    for i in range(n):
        cmd,length=struct.unpack_from(">2I",b,p)
        if cmd==2:
            need(sym is None and length==24,"Invalid LC_SYMTAB.")
            sym=struct.unpack_from(">4I",b,p+8)
        elif cmd==11:
            need(dyn is None and length==80,"Invalid LC_DYSYMTAB.")
            dyn=struct.unpack_from(">6I",b,p+8)
        p+=length
    need(sym is not None and dyn is not None,"Missing symbol tables.")
    off,count,strings,size=sym
    local,nlocal,ext,nextdef,und,nund=dyn
    need(count<=65536 and off>=28+total and off%4==0 and
         off+count*12<=strings and size>0 and strings+size<=len(b),
         "Bad symbol or string table bounds.")
    need(local==0 and nlocal==ext and ext+nextdef==und and und+nund==count,
         "Unexpected symbol partitions.")
    return off,strings,size,ext,und,count

# Count undefined symbol records by two-level ordinal. Only these fixed
# symbol labels may appear in the report. No binary strings become paths.
LAUNCH=("_execve","_execv","_execvp","_execl","_execlp","_execle",
        "_posix_spawn","_posix_spawnp","_fork","_vfork","_system","_popen")
SPECIAL=("self","dynamic lookup","main executable")

def inventory(blob,deps,details=None):
    sub,paths,image,requests=header(blob,2,True)
    need(sub==10,"Unexpected program subtype.")
    need([x for cmd,x in requests if cmd==14]==[LOADER.encode("ascii")],
         "Unexpected loader.")
    need([(cmd,name) for cmd,name in requests if cmd!=14]==
         [(12,path.encode("ascii")) for path in deps],"Unexpected library order.")
    off,strings,size,ext,und,count=tables(image)
    rows=dict((k,[0,0,0,0]) for k in deps+SPECIAL)
    marks=[]
    allowed=dict((s.encode("ascii"),s) for s in LAUNCH)
    for i in range(und,count):
        idx,typ,sect,desc,value=struct.unpack_from(">IBBHI",image,off+12*i)
        need(typ==1 and sect==0 and value==0,"Unexpected undefined symbol record.")
        need(0<idx<size,"Invalid symbol name offset.")
        start=strings+idx
        end=image.find(ZERO,start,min(strings+size,start+4097))
        need(start<end,"Missing or invalid symbol name.")
        name=image[start:end]
        ordinal=desc>>8
        if ordinal in (0,254,255):
            key={0:SPECIAL[0],254:SPECIAL[1],255:SPECIAL[2]}[ordinal]
        else:
            need(1<=ordinal<=len(deps),"Unknown dependency ordinal.")
            key=deps[ordinal-1]
        if details is not None:
            details.append((key,name,desc&7))
        category=desc&7
        row=rows[key]
        row[min(category,2)]+=1
        if desc&0x40:
            row[3]+=1
        if name in allowed:
            marks.append(allowed[name])
    return count-und,rows,sorted(set(marks))

LIBS=(
    ('/usr/lib/libbsm.dylib', 's79/libbsm.dylib', 0, 'cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c'),
    ('/usr/lib/libgcc_s.1.dylib', 'SaharaCompat07/patched/libgcc_s.1.dylib', 0, '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb'),
    ('/usr/lib/libSystem.B.dylib', 'SaharaCompat07/patched/libSystem.B.dylib', 0, 'f54137696b352b5b436708a692e9aaedf8a2cc0119fcd757bd1e85a0f497fb07'),
    ('/usr/lib/system/libmathCommon.A.dylib', 'SaharaCompat07/patched/libmathCommon.A.dylib', 0, '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798'),
    ('/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit', 'System/Library/Frameworks/IOKit.framework/Versions/A/IOKit', 10, 'bee04d8d0d1f00ef185af842f057d3be8fabe723d02a69d70f2d3dab1a684ad1'),
    ('/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation', 'System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation', 10, 'c6dcce9dc176692855e690488bada4a9d36e2c555fd61e52922298af27eb8ebe'),
    ('/usr/lib/libedit.2.dylib', 'usr/lib/libedit.2.dylib', 10, 'c1d497a288e3b7002c7aeb4e72ceb5f6e5de044f9d737e852066eb0039880a35'),
    ('/System/Library/Frameworks/Security.framework/Versions/A/Security', 'System/Library/Frameworks/Security.framework/Versions/A/Security', 10, 'b057a30e1ae2647116ae78587cbdc8020a1dca97a41c19281e5cff93c708aca2'),
    ('/usr/lib/libz.1.dylib', 'usr/lib/libz.1.2.3.dylib', 10, 'ff17d0137c03dd7141bff98475d8788710b952ccc9fc8ece94a3e0ddb5ee5180'),
    ('/usr/lib/libicucore.A.dylib', 'usr/lib/libicucore.A.dylib', 10, '7201f6e922a3855f5ff8c4d2302007211510254d962932db684fc3ec172059f0'),
    ('/usr/lib/libobjc.A.dylib', 'usr/lib/libobjc.A.dylib', 10, '63b6886d98634090ddd17cab17693ad75c82957d96a13004adb06c890e6a00fb'),
    ('/usr/lib/libauto.dylib', 'usr/lib/libauto.dylib', 0, '07b23b40e81d5e5509f11f374cc43d685cfd69944d1928d9936b36d132a12ec4'),
    ('/usr/lib/libncurses.5.4.dylib', 'SaharaCompat07/patched/libncurses.5.4.dylib', 0, '09f9242d22933ccd58cbccef0878c7c1d54d401afd407ba60e6c8703d429484d'),
    ('/usr/lib/libstdc++.6.dylib', 'usr/lib/libstdc++.6.0.4.dylib', 10, '227032a31d558ee7675af925758f8ca4da94b8c4646d4c94f697aca7cb22a9a4'),
    ('/usr/lib/libiconv.2.dylib', 'SaharaCompat07/patched/libiconv.2.dylib', 0, '2ee09343e7f77fc7175b022537e597d4ada7584feab1cfd8127b7d74474a6eea'),
)
ZLIB="usr/lib/libz.1.dylib"
CXX="usr/lib/libstdc++.6.dylib"
ALIASES={ZLIB:"libz.1.",CXX:"libstdc++.6."}
KIND={12:"regular",0x80000018:"weak",0x8000001f:"re-export",
      0x80000023:"upward",0x20:"lazy"}
def read_alias(rel,dev,links):
    # Inspect the link itself. Never dereference the link with open().
    need(rel in ALIASES,"Unknown alias.")
    for part in ("usr","usr/lib"):
        st=os.lstat(ROOT+"/"+part)
        need(st.st_dev==dev and stat.S_ISDIR(st.st_mode),"Unexpected usr/lib layout.")
    path=ROOT+"/"+rel
    st=os.lstat(path)
    if st.st_dev!=dev or not stat.S_ISLNK(st.st_mode):
        need(rel not in links,"Library alias changed.")
        return None
    raw=os.readlink(path)
    record=(stamp(st),raw)
    need(stamp(os.lstat(path))==stamp(st) and links.get(rel,record)==record,
         "Library alias changed.")
    links[rel]=record
    # Accept one versioned leaf in the same family. Absolute names are
    # interpreted under the *spare*. No nested aliases or parent steps.
    if raw.startswith("/usr/lib/"):
        raw=raw[len("/usr/lib/"):]
    elif raw.startswith("./"):
        raw=raw[2:]
    if not re.match("^"+re.escape(ALIASES[rel])+r"[0-9]{1,4}(?:\.[0-9]{1,4}){0,3}\.dylib\Z",raw):
        return None
    return "usr/lib/"+raw

try:
    step=xrange
except NameError:
    step=range

# Counts only, for PPC32 big-endian __TEXT,__text. Ignore operands.
# Encodings checked against Apple's cctools-750 as/ppc-opcode.h.
def counts(code):
    need(len(code)>0 and len(code)%4==0,"Incomplete code words.")
    result=[0,0,0,0]
    for i in step(0,len(code),4):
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

def locate(regions,pc):
    for name,base,code in regions:
        if base<=pc<base+len(code):
            return name,base,code
    return None

def trace(regions,roots,sites=None,edges=None,follow_calls=True,cut=False):
    # A branch may leave one code section and enter another in the same file.
    from array import array
    seen={}
    for name,base,code in regions:
        seen[base]=array("B",[0])*(len(code)//4)
    todo=list(roots)
    total=outside=indirect=0
    hits=[0,0,0,0]
    while todo:
        pc=todo.pop()
        region=locate(regions,pc)
        if region is None:
            if edges is not None:
                edges.add(pc)
            outside+=1
            continue
        name,base,code=region
        need(pc%4==0,"Unaligned code target.")
        idx=(pc-base)//4
        if seen[base][idx]:
            continue
        seen[base][idx]=1
        total+=1
        w=struct.unpack_from(">I",code,pc-base)[0]
        k=pattern(w)
        if k is not None:
            hits[k]+=1
            if sites is not None:
                sites.add(pc)
            if cut:
                continue
        op=w>>26
        # A zero word or unconditional trap ends this modeled path.
        if w==0 or (op==3 or (op==31 and (w>>1)&1023==4)) and (w>>21)&31==31:
            continue
        if op==18 or op==16:
            bits=(26 if op==18 else 16)
            delta=w & ((1<<bits)-4)
            if delta & (1<<(bits-1)):
                delta-=1<<bits
            dest=(0 if w&2 else pc)+delta
            if follow_calls or not w&1:
                todo.append(dest & 0xffffffff)
            # Follow fall-through for conditional branches and assume
            # calls can return. Do not infer which condition was true.
            if not w&1 and (op==18 or (w>>21)&20==20):
                continue
        elif op==19:
            xo=(w>>1)&1023
            if xo in (16,528):
                if xo==528 or w&1:
                    indirect+=1
                if not w&1 and (w>>21)&20==20:
                    continue
            elif xo==50:
                continue
        elif op==17:
            # Include both Darwin PPC syscall continuations.
            todo.append(pc+8)
        todo.append(pc+4)
    return (total,tuple(hits),outside,indirect)

SECTION_NAMES=("__text","__StaticInit","__textcoal_nt","__textcoal")
CF_NAMES=("__CFCopySystemVersionDictionary","_CFDictionaryGetValue",
          "_CFStringGetCString","_CFRelease")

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

def code_scan(blob,kind):
    regions,roots=sections(blob,kind)
    code=[b for name,base,b in regions if name=="__text"][0]
    inside=[pc for pc in roots if locate(regions,pc)]
    return (header(blob,kind)[0],len(code)//4)+counts(code)+(len(roots),len(roots)-len(inside),trace(regions,inside))

def describe(leaf,regions,roots):
    locations=[]
    inside=[]
    for pc in roots:
        region=locate(regions,pc)
        if region is None or pc%4:
            locations.append("unmapped")
        else:
            locations.append(region[0])
            inside.append(pc)
    say("  %s  slots=%d modeled=%d  %s"%(leaf,len(roots),len(inside),", ".join(locations)))
    for label,base,code in regions:
        if label!="__text":
            say("    %s whole section words=%d hits=%d/%d/%d/%d"%
                ((label,len(code)//4)+counts(code)))
    if inside:
        summary("combined initializer paths",trace(regions,inside))
    return len(inside)

def selected_cf(blob,regions):
    b=header(blob,6,True)[2]
    off,strings,size,ext,und,count=tables(b)
    names=dict((name.encode("ascii"),name) for name in CF_NAMES)
    found={}
    for i in step(ext,und):
        idx,t,section,desc,value=struct.unpack_from(">IBBHI",b,off+i*12)
        need(0<idx<size,"Invalid export name.")
        start=strings+idx
        end=b.find(ZERO,start,min(start+4097,strings+size))
        need(start<end,"Malformed export name.")
        raw=b[start:end]
        if raw in names and t==15 and section>0 and value%4==0 and locate(regions,value):
            need(names[raw] not in found,"Duplicate function entry.")
            found[names[raw]]=value
    return found

def overlap(sets):
    union=set()
    for x in sets:
        union.update(x)
    return [sum(1 for pc in union if sum(1 for x in sets if pc in x)==n)
            for n in range(1,len(sets)+1)]

def cf_report(blob,regions):
    found=selected_cf(blob,regions)
    say("CoreFoundation version-query function entries modeled %d of 4."%len(found))
    sites=[]
    for name in CF_NAMES:
        if name in found:
            selected=set()
            summary(name,trace(regions,[found[name]],sites=selected))
            local=trace(regions,[found[name]],follow_calls=False)
            say("    Without following linked calls: %d words, %d hits."%(local[0],sum(local[1])))
            sites.append(selected)
        else:
            say("  "+name+" not mapped to a code section.")
    if len(sites)==4:
        bins=overlap(sites)
        say("  Distinct CF hits %d. Seen from exactly 1/2/3/4 roots: %d/%d/%d/%d."%
            ((sum(bins),)+tuple(bins)))
        say("  Shared by copy, string and release: %d."%len(sites[0]&sites[2]&sites[3]))
    else:
        say("  CF comparison incomplete.")

# The source describes contiguous three-pointer records in cmds[].
# Require two matching neighbor rows and the matching description.
def command_rows(strings,arrays,regions):
    labels={}
    for label in ("remove","bootstrap","list","Bootstrap launchd"):
        key=label.encode("ascii")+ZERO
        locations=set()
        for base,values in strings:
            at=values.find(key)
            while at>=0:
                locations.add(base+at)
                need(len(locations)<=256,"Unexpected command string count.")
                at=values.find(key,at+1)
        labels[label]=locations
    matches=[]
    for base,data in arrays:
        for j in step(12,len(data)-23,4):
            word=struct.unpack_from(">I",data,j)[0]
            if word not in labels["bootstrap"]:
                continue
            fields=struct.unpack_from(">9I",data,j-12)
            if (fields[0] in labels["remove"] and fields[6] in labels["list"] and
                fields[5] in labels["Bootstrap launchd"] and
                all(pc%4==0 and locate(regions,pc) for pc in fields[1::3])):
                matches.append(fields[4])
    return matches

def program_map(blob,regions):
    b=header(blob,2,True)[2]
    sym,stroff,strsize,ext,und,count=tables(b)
    n,total=struct.unpack_from(">2I",b,16)
    p=28
    entry=None
    strings=[]
    arrays=[]
    parts=[]
    for i in range(n):
        cmd,length=struct.unpack_from(">II",b,p)
        if cmd==5:
            need(entry is None and length>=176,"Unexpected UNIX thread record.")
            flavor,nreg,entry=struct.unpack_from(">3I",b,p+8)
            need(flavor==1 and nreg==40 and entry%4==0 and locate(regions,entry),
                 "Unknown program entry.")
        elif cmd==11:
            idx,nind=struct.unpack_from(">2I",b,p+56)
            need(nind<=65536 and idx%4==0 and idx+4*nind<=len(b) and
                 (not nind or idx>=28+total),"Invalid indirect symbol table.")
        elif cmd==1:
            need(length>=56,"Short segment.")
            seg,va,vs,fo,fs,maximum,prot,num,flags=struct.unpack_from(">16s8I",b,p+8)
            need(length==56+68*num,"Invalid section count.")
            for j in range(num):
                q=p+56+68*j
                name,owner,start,size,loc=struct.unpack_from(">16s16s3I",b,q)
                typ,first,stride=struct.unpack_from(">3I",b,q+56)
                typ=typ&255
                if not size or typ not in (0,2,8,11):
                    continue
                need(seg==owner and va<=start and start+size<=va+vs<=4294967296
                     and 28+total<=loc and fo<=loc and loc+size<=fo+fs<=len(b)
                     and start-va==loc-fo,"Invalid program section range.")
                if typ==8:
                    need(prot&4 and stride>=4 and stride%4==0 and size%stride==0
                         and start%4==0,"Malformed stub section.")
                    parts.append((start,size//stride,stride,first))
                elif typ==2 or name==field("__cstring"):
                    strings.append((start,b[loc:loc+size]))
                elif (owner==field("__DATA") or name==field("__const")) and start%4==0:
                    arrays.append((start,b[loc:loc+size]))
        p+=length
    need(entry is not None,"Missing program entry.")
    stubs={}
    for va,n,stride,first in parts:
        need(first+n<=nind and len(stubs)+n<=65536,"Stub table overflow.")
        for j in step(n):
            index=struct.unpack_from(">I",b,idx+4*(first+j))[0]
            need(und<=index<count,"Unexpected stub reference.")
            pos=struct.unpack_from(">I",b,sym+12*index)[0]
            need(0<pos<strsize,"Bad stub name index.")
            start=stroff+pos
            end=b.find(ZERO,start,min(start+4097,stroff+strsize))
            need(start<end and va+j*stride not in stubs,"Bad or duplicated stub.")
            stubs[va+j*stride]=b[start:end]
    return entry,stubs,command_rows(strings,arrays,regions)

def report_root(name,regions,root,stubs):
    edges=set()
    result=trace(regions,[root],edges=edges)
    summary(name,result)
    calls=set(stubs[k] for k in edges if k in stubs)
    names=[k for k in LAUNCH+CF_NAMES if k.encode("ascii") in calls]
    say("    Distinct stub names reached %d. Selected names: %s."%
        (len(calls),", ".join(names) or "none"))
    if sum(result[1]):
        pruned=set()
        trace(regions,[root],edges=pruned,cut=True)
        names=[k for k in LAUNCH+CF_NAMES if k.encode("ascii") in
               set(stubs[pc] for pc in pruned if pc in stubs)]
        say("    Stopping at first vector pattern per path: %s."%(", ".join(names) or "none"))
    return calls

def programs(blob,ctl):
    regions,roots=sections(blob,2)
    entry,stubs,rows=program_map(blob,regions)
    name="launchctl" if ctl else "launchd"
    say("%s import stubs %d."%(name,len(stubs)))
    report_root(name+" entry",regions,entry,stubs)
    if ctl:
        say("  launchctl bootstrap command table matches %d."%len(rows))
        if len(rows)==1:
            report_root("bootstrap handler",regions,rows[0],stubs)
        else:
            say("  No unique verified row. Handler analysis incomplete.")

def summary(label,result):
    n,hits,outside,indirect=result
    say("  %s: %d words, hits %d/%d/%d/%d, outside %d, indirect %d."%
        ((label,n)+hits+(outside,indirect)))

# 1.32 reference counts. Only __TEXT,__text is scanned.
PROGRAMS=(("sbin/launchd.original",(10,25715,2,0,8,0)),
          ("bin/launchctl",(10,6974,1,0,1,0)),
          ("bin/sh",(10,134367,44,10,452,3)),
          ("bin/bash",(0,301965,0,0,0,0)))
EXPECTED=((1,4,0,0),(4,26,0,0),(0,1,0,0),(0,1,0,0),(0,0,0,0),(9,137,0,0))

def exports(blob):
    b=header(blob,6,True)[2]
    off,strings,size,ext,und,count=tables(b)
    names=set()
    for i in step(ext,und):
        idx,t,sect,desc,val=struct.unpack_from(">IBBHI",b,off+12*i)
        need(0<idx<size,"Bad export offset.")
        start=strings+idx
        end=b.find(ZERO,start,min(start+4097,strings+size))
        need(end>start,"Invalid export name.")
        # Only externally defined section and absolute symbols count.
        if (t==15 and sect>0) or (t==3 and sect==0):
            names.add(b[start:end])
    return names

def match(imports,path,names):
    assigned=[n for dep,n,kind in imports if dep==path]
    return len([n for n in assigned if n in names]),len(assigned)

def confirm_aliases(dev,links):
    for path,rel,sub,h in LIBS:
        if path[1:] in ALIASES:
            need(read_alias(path[1:],dev,links)==rel,"1.74 alias mismatch: "+path)

def scan():
    before=guard()
    dev=before[0][2]
    pins=dict(PINS)
    links={}
    confirm_aliases(dev,links)
    say("S177 G4. Restored supervisor verified. Static counts only.")
    say("Hits in order: vxor/lvx/stvx/other-op4. No target code runs.")
    loader=checked("usr/lib/dyld",dev,pins["usr/lib/dyld"])[0]
    regions,roots=sections(loader,7)
    need(len(roots)==4 and all(locate(regions,x) and locate(regions,x)[0]=="__StaticInit"
                               for x in roots),"Saved dyld control mismatch.")
    describe("dyld control",regions,roots)
    imports=[]
    for rel,ref in PROGRAMS:
        blob=checked(rel,dev,pins[rel])[0]
        values=code_scan(blob,2)
        need(values[:6]==ref,"Program control mismatch: "+rel)
        if rel=="sbin/launchd.original":
            need(inventory(blob,(BSM,GCC,SYSTEM))[0]==212,"Original import mismatch.")
            regions,roots=sections(blob,2)
            describe(rel,regions,roots)
            programs(blob,False)
        if rel=="bin/launchctl":
            total,rows,marks=inventory(blob,CTL,imports)
            need(total==183 and tuple(tuple(rows[k]) for k in CTL)==EXPECTED,
                 "launchctl import mismatch.")
            programs(blob,True)
        del blob
    need(len(LIBS)==15 and len(set([x[0] for x in LIBS]))==15,"Incomplete manifest.")
    seen={}
    hits=0
    slots=modeled=0
    for path,rel,sub,h in LIBS:
        blob,sig=read_local(rel,dev)
        need(digest(blob)==h and header(blob,6)[0]==sub,"Reference mismatch: "+rel)
        seen[rel]=sig
        if path in CTL:
            hits+=match(imports,path,exports(blob))[0]
        if path in (SYSTEM,"/usr/lib/libobjc.A.dylib","/"+CXX,CTL[1]):
            regions,roots=sections(blob,6)
            if path==CTL[1]:
                cf_report(blob,regions)
            else:
                expected=5 if path=="/"+CXX else 1
                need(len(roots)==expected,"1.75 initializer count changed.")
                slots+=len(roots)
                modeled+=describe(path.rsplit("/",1)[-1],regions,roots)
                if path=="/"+CXX:
                    for i,pc in enumerate(roots):
                        if locate(regions,pc) and pc%4==0:
                            summary("C++ slot %d"%(i+1),trace(regions,[pc]))
        del blob
    need(hits==183 and slots==7,"Reference import or initializer count mismatch.")
    need(guard()==before,"Baseline changed. Discard results.")
    confirm_aliases(dev,links)
    for rel,sig in seen.items():
        st,why=inspect_file(rel,dev)
        need(st is not None and stamp(st)==sig,"Library changed. Discard results.")
    need(target()==before[0],"Spare changed. Discard results.")
    say("All 183 launchctl names matched. Library initializers modeled %d of %d."%(modeled,slots))
    say("S177 CHECK COMPLETE. No boot trial or writes to the spare.")
    say("Only direct transfers modeled. Stub names and patterns do not establish execution.")

if __name__=="__main__":
    try:
        need(sys.platform=="darwin" and os.geteuid()!=0 and len(sys.argv)==1,
             "Use bash stage177.sh as a normal G4 user.")
        scan()
    except (Stop,OSError,IOError,struct.error,OverflowError):
        err=sys.exc_info()[1]
        say("STOP. "+(str(err) if isinstance(err,Stop) else "File check failed. Discard results."))
        sys.exit(1)
