"""Sahara Leopard 1.74 LibraryTree. Read-only G4 inventory. Python 2.5+."""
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

GAP_PINS=(
    (4,"bee04d8d0d1f00ef185af842f057d3be8fabe723d02a69d70f2d3dab1a684ad1"),
    (5,"c6dcce9dc176692855e690488bada4a9d36e2c555fd61e52922298af27eb8ebe"),
    (3,"c1d497a288e3b7002c7aeb4e72ceb5f6e5de044f9d737e852066eb0039880a35"),
    (4,"b057a30e1ae2647116ae78587cbdc8020a1dca97a41c19281e5cff93c708aca2"),
)
EXTRA = ("/usr/lib/libncurses.5.4.dylib","/usr/lib/libiconv.2.dylib",
         "/usr/lib/libedit.2.dylib","/usr/lib/libxml2.2.dylib",
         "/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation",
         "/System/Library/Frameworks/Security.framework/Versions/A/Security")
# Read only fixed lab/system paths. A Mach-O string never becomes a file path.
LIBRARIES=(BSM,GCC,SYSTEM,MATH)+EXTRA+(
    "/usr/lib/libobjc.A.dylib","/usr/lib/libz.1.dylib",
    "/usr/lib/libsqlite3.0.dylib","/usr/lib/libresolv.9.dylib",
    "/usr/lib/libSystem.dylib","/usr/lib/libutil.dylib",
    "/usr/lib/libbsm.0.dylib","/usr/lib/libncurses.5.dylib",
    "/usr/lib/libcurl.4.dylib","/usr/lib/libstdc++.6.dylib",
    "/System/Library/Frameworks/SystemConfiguration.framework/Versions/A/SystemConfiguration",
    "/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit",
    "/System/Library/Frameworks/Foundation.framework/Versions/C/Foundation")
# All candidate paths are constants. Unknown names can be described but
# never used to open any file. Only the two narrow alias families below have special handling.
EXTRA_LIBS=("libicucore.A","libobjc","libauto","libmx.A","libstdc++.6.0.4",
            "libxml2","libresolv","libssl.0.9.7","libcrypto.0.9.7",
            "libpam.2","libcups.2","libsqlite3","libz","libm","libinfo",
            "libdnsinfo","libgcc_s.10.4","libgcc_s.10.5","libcharset.1",
            "libbsm.0","libiodbc.2","libncurses","libSystem.B")
FRAMEWORKS=("Carbon","CoreServices","ApplicationServices","DiskArbitration",
            "CoreAudio","Kerberos","DirectoryService","SecurityFoundation",
            "CFNetwork","CoreFoundation","CoreVideo","OpenDirectory")
FIXED=LIBRARIES+CTL+tuple("/usr/lib/"+k+".dylib" for k in EXTRA_LIBS)+tuple(
    "/System/Library/Frameworks/"+k+".framework/Versions/A/"+k for k in FRAMEWORKS)
BY_NAME=dict((p.encode("ascii"),p) for p in FIXED)
VERSION=("__CFCopySystemVersionDictionary","_CFDictionaryGetValue",
         "__kCFSystemVersionBuildVersionKey","_CFStringGetCString","_CFRelease")
EXPECTED=((1,4,0,0),(4,26,0,0),(0,1,0,0),(0,1,0,0),(0,0,0,0),(9,137,0,0))

def display(raw):
    if raw in BY_NAME:
        return BY_NAME[raw]
    if re.match(r"^/usr/lib/lib[A-Za-z0-9._+-]{1,70}\.dylib\Z".encode("ascii"),raw):
        return raw.decode("ascii")
    if re.match(r"^/System/Library/(?:Private)?Frameworks/([A-Za-z0-9_]+)\.framework/Versions/[A-Z]/\1\Z".encode("ascii"),raw):
        return raw.decode("ascii")
    return "unrecognized name "+digest(raw)[:12]

def summary(details):
    names=set()
    for key in CTL[:4]:
        say("  "+key.rsplit("/",1)[-1])
        for cat,label in ((0,"nonlazy"),(1,"lazy")):
            selected=[]
            for dep,raw,kind in details:
                if dep==key and kind==cat:
                    if re.match(r"^_[A-Za-z0-9_$]{1,120}\Z".encode("ascii"),raw):
                        symbol=raw.decode("ascii")
                        selected.append(symbol)
                        names.add(symbol)
                    else:
                        selected.append("[unlisted spelling]")
            if selected:
                say("    "+label+"  "+", ".join(sorted(selected)))
    say("  Version-query names matched %d of 5"%len(names.intersection(VERSION)))
    say("  _readline present in four groups: "+("yes" if "_readline" in names else "no"))

def requests_for(blob,index):
    count,ref=GAP_PINS[index]
    need(digest(blob)==ref,"1.72 file mismatch for "+CTL[index])
    sub,paths,image,requests=header(blob,6,True)
    need(sub==10 and len(requests)==count and all(cmd==12 for cmd,k in requests),
         "Unexpected dependency table for "+CTL[index])
    return [k for cmd,k in requests]

def observe(rel,dev,seen):
    st,why=inspect_file(rel,dev)
    signature=(st and stamp(st),why)
    need(rel not in seen or seen[rel]==signature,"File changed during inspection.")
    seen[rel]=signature
    return st,why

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

def candidate(rel,dev,seen,links):
    st,why=observe(rel,dev,seen)
    note=""
    if st is None and rel in ALIASES and why=="skipped link or different device":
        dest=read_alias(rel,dev,links)
        if dest is None:
            return "unresolved alias or device",None,[],None
        note="alias "+dest.rsplit("/",1)[-1]+" "
        rel=dest
        st,why=observe(rel,dev,seen)
    if st is None:
        return note+why,None,[],None
    if not 0<st.st_size<=LIMIT:
        return note+"size outside bounds",None,[],None
    blob,sig=read_local(rel,dev)
    need(sig==stamp(st),"Input changed during inspection.")
    try:
        sub,paths,image,req=header(blob,6,True)
    except Stop:
        return note+"no validated PPC32 image",None,[],None
    need(len(req)<=128 and all(c in KIND and len(k)<=512 for c,k in req),
         "Unexpected library request list.")
    return note+"subtype "+str(sub),sub,req,digest(blob)

def short(raw):
    return display(raw).rsplit("/",1)[-1]

def inspect_node(raw,dev,seen,links):
    path=BY_NAME.get(raw)
    if path is None:
        say("  "+display(raw)+"  unresolved, outside fixed list")
        return "unresolved",[]
    leaf=path.rsplit("/",1)[-1]
    options=(("s79","s79/"+leaf),("patched","SaharaCompat07/patched/"+leaf),
             ("disk",path[1:]))
    choices=[(label,candidate(rel,dev,seen,links)) for label,rel in options]
    say("  "+path+"  "+" | ".join("%s=%s"%(label,x[0]) for label,x in choices))
    valid=[item for item in choices if item[1][1] in (0,9)]
    if valid:
        verdict="listed"
        chosen=valid[0]
    else:
        verdict="none listed"
        if any(x[1]!=10 and x[0]!="missing" for label,x in choices):
            verdict="unresolved"
        chosen=choices[-1]
    label,(note,sub,req,h)=chosen
    if h is not None:
        say("    %s, tracing %s SHA256 %s"%(verdict,label,h))
        if req:
            say("    "+", ".join(KIND[c]+" "+short(k) for c,k in req))
    else:
        say("    "+verdict+", no image traced")
    return verdict,req

def walk(first,dev,seen,links,nodes):
    # Reachability is computed separately per executable. Cache only
    # immutable header summaries, and handle cycles by requested name.
    queue=list(first)
    reached=set()
    grouped={"listed":[],"none listed":[],"unresolved":[]}
    while queue:
        raw=queue.pop(0)
        if raw in reached:
            continue
        reached.add(raw)
        if raw not in nodes:
            need(len(nodes)<96,"Dependency limit reached.")
            nodes[raw]=inspect_node(raw,dev,seen,links)
        verdict,req=nodes[raw]
        grouped[verdict].append(short(raw))
        for cmd,k in req:
            if cmd in (12,0x8000001f) and k not in reached:
                queue.append(k)
    say("  Total unique regular/re-export names %d"%len(reached))
    for verdict in ("listed","none listed","unresolved"):
        group=sorted(grouped[verdict])
        say("    %s %d  %s"%(verdict,len(group),", ".join(group)))
    return grouped

def scan():
    before=guard()
    dev=before[0][2]
    seen={}
    pins=dict(PINS)
    say("S174 G4. Restored supervisor and selected files verified.")
    orig="sbin/"+ORIGINAL
    deps=(BSM,GCC,SYSTEM)
    control=inventory(checked(orig,dev,pins[orig])[0],deps)
    need(control[0]==212 and [control[1][k] for k in deps]==
         [[0,2,0,0],[0,2,0,0],[6,202,0,0]],"Original import control mismatch.")
    details=[]
    name="bin/launchctl"
    total,rows,marks=inventory(checked(name,dev,pins[name])[0],CTL,details)
    need(total==183 and tuple(tuple(rows[k]) for k in CTL)==EXPECTED,
         "1.72 launchctl counts changed.")
    say("Controls matched. launchd 212, launchctl 183, four groups 37.")

    users={}
    for i in range(4):
        rel=CTL[i][1:]
        st,why=observe(rel,dev,seen)
        need(st is not None,"Required input unavailable: "+rel)
        blob,sig=read_local(rel,dev)
        need(sig==stamp(st),"Input changed before inspection.")
        for req in requests_for(blob,i):
            users.setdefault(req,[]).append(CTL[i].rsplit("/",1)[-1])
        del blob
    need(len(users)==9,"Expected nine distinct requests from 1.72.")
    links={}
    nodes={}
    for rel in (orig,name,"bin/sh","bin/bash"):
        sub,paths,body,commands=header(checked(rel,dev,pins[rel])[0],2,True)
        first=[raw for cmd,raw in commands if cmd!=14]
        need(1<=len(first)<=16,"Unexpected program dependency count.")
        need([raw for cmd,raw in commands if cmd==14]==[LOADER.encode("ascii")],
             "Unexpected loader.")
        say("/%s  executable subtype=%d  regular requests=%d"%(rel,sub,len(first)))
        need(all(cmd in (12,14) for cmd,raw in commands),"Unexpected executable request.")
        walk(first,dev,seen,links,nodes)
    need(guard()==before,"Baseline changed. Discard results.")
    for rel in list(seen):
        observe(rel,dev,seen)
    for rel in list(links):
        read_alias(rel,dev,links)
    need(target()==before[0],"Spare changed. Discard results.")
    say("S174 CHECK COMPLETE. Static model only. No writes to the spare.")
    say("No process identification or boot test.")
    
if __name__=="__main__":
    try:
        need(sys.platform=="darwin" and os.geteuid()!=0 and len(sys.argv)==1,
             "Use bash stage174.sh as a normal G4 user.")
        scan()
    except (Stop,OSError,IOError,struct.error,OverflowError):
        err=sys.exc_info()[1]
        say("STOP. "+(str(err) if isinstance(err,Stop) else "File check failed. Discard results."))
        sys.exit(1)
