"""Sahara Leopard 1.88 ICULocale. Offline inspection on the Leopard G4."""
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
    f,st=open_input(rel,dev,67108864)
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
PINS+=(("s178/c.sh","9a6c3fbafce5cc76cde2204652355ee37e2977ef5342843ad41de1b59e2dadc3"),)

CTL=(
    '/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit',
    '/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation',
    '/usr/lib/libedit.2.dylib',
    '/System/Library/Frameworks/Security.framework/Versions/A/Security',
    '/usr/lib/libgcc_s.1.dylib',
    '/usr/lib/libSystem.B.dylib',
)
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

PINS+=(("s179/c.sh","bf59e2b313245c16580b824f5775692e7a5462f566658de5a172d68d04876cf7"),)
PINS+=tuple((rel,h) for path,rel,sub,h in LIBS if rel.startswith(("System/","usr/lib/")))

def check_paths(dev):
    links={}
    for path,rel,sub,h in LIBS:
        if path[1:] in ALIASES:
            need(read_alias(path[1:],dev,links)==rel,"Unexpected library alias.")
        for prefix in ("s79/","SaharaCompat07/patched/"):
            name=prefix+path.split("/")[-1]
            if name!=rel:
                absent(name)
    return links

def guard():
    key=target()
    dev=key[2]
    for rel in ABSENT:
        absent(rel)
    seen=[check_paths(dev)]
    for rel,h in PINS:
        data,st=checked(rel,dev,h)
        if rel=="sbin/"+ACTIVE:
            need(st.st_nlink==1,"Unexpected supervisor link count.")
        if rel in ("sbin/"+ACTIVE,"sbin/"+ORIGINAL,"bin/bash","bin/sh","bin/launchctl","SaharaMount24/mount"):
            executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    need(target()==key,"Spare changed during verification.")
    return key,seen

ZERO="\0".encode("ascii")


def words(*values):
    return struct.pack(">%dI"%len(values),*values)

def field(name):
    return name.encode("ascii").ljust(16,ZERO)

PINS+=(("s180/c.sh","e05ba982f59943a01554f939b245ecb69a0eb1b5f6e264149c066bef40e8cbe9"),)
PINS+=(("s181/c.sh","422b9e0e8a30940732dfcc5145250bb777bd9d54847fd23000846f2aa06a6039"),)
PINS+=(("s182/c.sh","8868eee056f8d356a1bf2a9f0687a775ee9ef8a86882d9dbe1b820d817386475"),)
PINS+=(("s183/c.sh","936ef2d273fc44a0997e3a1803a623e31797323a96f206eb88face5d81c8683e"),)
PINS+=(("s184/c.sh","74ab21f395bad2868f60b431741fb4e2f33e00600bd18a33b77ad01f9b22a080"),)
PINS+=(("s185/c.sh","34f756bfcab885b3af7be623a8eb978247b6f3f169a71deaed057e7f8885f188"),)
PINS+=(("s186/c.sh","5332ea279ff42921c995eae4fce7b8240c1a167bd17e3940b224c0dc537cc00d"),)
PRIVATE=tuple((path.rsplit("/",1)[1],rel) for path,rel,sub,h in LIBS if sub==10)
NAMES=("IOKit","CoreFoundation","libedit.2.dylib","Security","libz.1.dylib",
       "libicucore.A.dylib","libobjc.A.dylib","libstdc++.6.dylib")

def candidate(data):
    # Retain the entire PPC32 slice apart from its CPU subtype.
    sub,paths,thin,requests=header(data,6,True)
    need(sub==10 and thin[8:12]==words(10),"Expected a subtype 10 library.")
    out=thin[:8]+words(0)+thin[12:]
    after=header(out,6,True)
    need(after[0]==0 and after[3]==requests and len(out)==len(thin)
         and out[:11]==thin[:11] and out[12:]==thin[12:],"Library copy mismatch.")
    return out


def old_copies(key):
    # Compare each installed library with the expected bytes from the original.
    dev=key[2]
    folder=ROOT+"/s181"
    st=os.lstat(folder)
    need(stat.S_ISDIR(st.st_mode) and st.st_dev==dev and
         not stat.S_IMODE(st.st_mode)&int("022",8) and
         sorted(os.listdir(folder))==sorted(list(NAMES)+["c.sh"]),
         "Expected the complete 1.81 directory.")
    seen=[stamp(st)]
    for name,rel in PRIVATE:
        source,orig=checked(rel,dev,dict(PINS)[rel])
        expected=candidate(source)
        data,installed=checked("s181/"+name,dev,digest(expected))
        need(installed.st_nlink==1 and data==expected,"1.81 copy changed: "+name)
        executable(folder+"/"+name)
        seen.append(stamp(installed))
    return seen

# Fixed observations from the 1.86 G3 photo. These are runtime addresses.
TEXT_BASE=0x009a0000
PC=0x009a3b5c
LR=0x009a33fc
ICU="libicucore.A.dylib"
MASKS={0x100004c4:"vxor",0x7c0000ce:"lvx",0x7c0001ce:"stvx"}
LABELS=("vxor","lvx","stvx","other-op4")
REFERENCE=(264229,8,1,18,0)

def pattern(w):
    label=MASKS.get(w&0xfc0007ff)
    if label is None and w>>26==4:
        label="other-op4"
    return label

def layout(data):
    # Coordinates here and below are relative to the thin PPC32 image.
    subtype,unused,b,requests=header(data,6,True)
    need(subtype==0 and len(b)==len(data),"Expected the thin private ICU image.")
    n,total=struct.unpack_from(">2I",b,16)
    pos=28
    ordinal=0
    found=None
    syms=None
    seen=False
    for i in range(n):
        cmd,length=struct.unpack_from(">2I",b,pos)
        if cmd==1:
            need(length>=56,"Short segment.")
            vm,sz,fo,fs,maxp,prot,count,flags=struct.unpack_from(">8I",b,pos+24)
            need(56+68*count==length,"Invalid section count.")
            if b[pos+8:pos+24]==field("__TEXT"):
                need(not seen and prot&4 and vm+sz<=0x100000000 and fs<=sz and
                     fo+fs<=len(b),"Invalid or duplicate TEXT segment.")
                seen=True
                for j in range(count):
                    q=pos+56+68*j
                    if b[q:q+16]!=field("__text"):
                        continue
                    need(found is None and b[q+16:q+32]==field("__TEXT"),
                         "Duplicate or misnamed code section.")
                    addr,size,off=struct.unpack_from(">3I",b,q+32)
                    need(0<size<=33554432 and (addr|size|off|vm)%4==0 and
                         (struct.unpack_from(">I",b,q+56)[0]&255)==0 and
                         vm<=addr and addr+size<=vm+sz and off>=28+total and
                         off==fo+addr-vm and off+size<=fo+fs,
                         "Inconsistent code section mapping.")
                    found=(vm,addr,size,off,ordinal+j+1)
            ordinal+=count
        elif cmd==2:
            need(syms is None and length==24,"Unexpected symbol table.")
            syms=struct.unpack_from(">4I",b,pos+8)
            off,num,strings,size=syms
            need(num<=1000000 and off+12*num<=len(b) and strings+size<=len(b)
                 and (not num or (off>=28+total and strings>=28+total and
                 (off+12*num<=strings or strings+size<=off))),"Invalid symbol table bounds.")
        pos+=length
    need(found is not None,"No ICU code section.")
    return found,syms

def nearest(b,syms,section,lo,at):
    if syms is None:
        return "unavailable"
    off,num,strings,size=syms
    nearest_addr=None
    label=""
    for i in xrange_compat(num):
        idx,t,sec,desc,value=struct.unpack_from(">IBBHI",b,off+12*i)
        if t&0xe0 or (t&0x0e)!=0x0e or sec!=section or not lo<=value<=at:
            continue
        if idx==0 or (nearest_addr is not None and value<=nearest_addr):
            continue
        need(idx<size,"Bad symbol string index.")
        start=strings+idx
        end=b.find(ZERO,start,strings+size)
        need(end>=start,"Unterminated symbol.")
        if end>start:
            raw=b[start:min(end,start+96)].decode("ascii","replace")
            label="".join([chr(ord(c)) if 33<=ord(c)<=126 else "?" for c in raw])
            nearest_addr=value
    if nearest_addr is None:
        return "unavailable"
    return "%s +0x%x"%(label,at-nearest_addr)

try:
    xrange_compat=xrange
except NameError:
    xrange_compat=range

# The PPC32 copy and the reference words are from the user's 1.87 report.
ICU_SHA="2fb40460b649b386c3396e92548aee5490994f5d0a878927eb91fc15eb1b166d"
CALL=LR-TEXT_BASE-4
START=0x3b4c
FAULT=PC-TEXT_BASE
ZERO_SITE=0x3bcc
STORE=0x3bdc
EXPECTED=((CALL,0x48000755),(CALL+4,0x839e0020),
          (START,0x7c0802a6),(START+4,0xbee1ffdc),(START+8,0x7c400026),
          (START+12,0x90010008),(FAULT,0x7c0042a6),(FAULT+4,0x90410004),
          (FAULT+8,0x9421ff60),(FAULT+12,0x90010078),(FAULT+16,0x64008000),
          (ZERO_SITE,0x100004c4),(STORE,0x7c0101ce))
LOCALE="__ZN3icu6Locale4initEPKca"
VRS={0x7c0042a6:"mfvrsave",0x7c0043a6:"mtvrsave"}

def vector(w):
    return VRS.get(w&0xfc1fffff) or pattern(w)

def signed(x,bits):
    sign=1<<(bits-1)
    return (x^sign)-sign

def target_delta(pc,w):
    # Only direct PowerPC branches. pc and return value are TEXT offsets.
    op=w>>26
    if op not in (16,18):
        return None
    bits=26 if op==18 else 16
    d=signed(w&((1<<bits)-4),bits)
    if w&2:
        return (d&0xffffffff)-TEXT_BASE
    return ((TEXT_BASE+pc+d)&0xffffffff)-TEXT_BASE

def describe(pc,w):
    # A limited display. Leave unknown words unlabelled.
    op=w>>26
    d,a,r=(w>>21)&31,(w>>16)&31,(w>>11)&31
    v=vector(w)
    if v in ("mfvrsave","mtvrsave"):
        return "%s r%d"%(v,d)
    if v=="vxor":
        return "vxor v%d,v%d,v%d"%(d,a,r)
    if v in ("lvx","stvx"):
        base=("r%d"%a) if a else "0"
        return "%s v%d,%s,r%d"%(v,d,base,r)
    if v:return v
    if w==0x4e800020:return "blr"
    if w==0x4e800421:return "bctrl"
    if w==0x60000000:return "nop"
    if op in (16,18):
        name="bc" if op==16 else "b"
        if w&1:name+="l"
        if w&2:name+="a"
        return "%s target TEXT offset %#x"%(name,target_delta(pc,w))
    imm=signed(w&65535,16)
    if op in (14,15):
        suffix="s" if op==15 else ""
        if not a:return "li%s r%d,%d"%(suffix,d,imm)
        return "addi%s r%d,r%d,%d"%(suffix,d,a,imm)
    if op in (24,25):
        return "%s r%d,r%d,0x%x"%("ori" if op==24 else "oris",a,d,w&65535)
    name={32:"lwz",34:"lbz",36:"stw",37:"stwu",38:"stb",40:"lhz",44:"sth",
          46:"lmw",47:"stmw"}.get(op)
    if name and a:return "%s r%d,%d(r%d)"%(name,d,imm,a)
    return ""

def follow(at,low,high):
    # Local paths only. Assume calls return and conditional branches can
    # go either way. Keep all places where the model loses the next PC.
    seen=set()
    queue=[low]
    ends=[]
    while queue:
        p=queue.pop()
        if p in seen:continue
        if not low<=p<high:
            ends.append((p,"out of range"))
            continue
        seen.add(p)
        w=at(p)
        op=w>>26
        if op in (16,18):
            if w&1:
                queue.append(p+4)
                continue
            queue.append(target_delta(p,w))
            if op==16 and ((w>>21)&20)!=20:queue.append(p+4)
        elif op==19 and ((w>>1)&1023) in (16,528):
            if not w&1:
                ends.append((p,"return" if w==0x4e800020 else "indirect"))
            if w&1 or ((w>>21)&20)!=20:queue.append(p+4)
        elif w==0 or op==17 or (op==3 and ((w>>21)&31)==31):
            ends.append((p,"unmodelled"))
        else:
            queue.append(p+4)
    return seen,sorted(set(ends))

def inspect_icu(b):
    need(digest(b)==ICU_SHA,"1.87 ICU digest mismatch.")
    (vm,addr,size,off,section),syms=layout(b)
    need((vm,addr,size,off)==(0,0xeb0,0x102094,0xeb0),"ICU section differs from 1.87.")
    first=addr-vm
    limit=first+size
    def at(p):
        need(first<=p and p+4<=limit and p%4==0,"Address outside the ICU code section.")
        return struct.unpack_from(">I",b,off+p-first)[0]
    for p,w in EXPECTED:
        need(at(p)==w,"1.87 word mismatch at TEXT+0x%x."%p)
    need(target_delta(CALL,at(CALL))==START,"Unexpected call target.")
    need(nearest(b,syms,section,addr,vm+START)==LOCALE+" +0x0","Unexpected ICU Locale symbol.")
    nxt=limit
    symoff,num,strings,strlen=syms
    for i in xrange_compat(num):
        index,t,sec,desc,value=struct.unpack_from(">IBBHI",b,symoff+12*i)
        if not (t&0xe0) and (t&0x0f)==15 and sec==section and index and START<value-vm<nxt:
            nxt=value-vm
    # An external symbol is a limit for this local model, not a proven end.
    high=min(nxt,START+4096)
    walk,ends=follow(at,START,high)
    labels=LABELS+("mfvrsave","mtvrsave")
    counts=dict((k,0) for k in labels)
    sites=[]
    targets={}
    for p in xrange_compat(first,limit,4):
        w=struct.unpack_from(">I",b,off+p-first)[0]
        kind=vector(w)
        if kind:
            counts[kind]+=1
            if len(sites)<512:sites.append(p)
        if w>>26 in (16,18):
            dest=target_delta(p,w)
            if START<=dest<max(high,STORE+36):
                targets.setdefault(dest,[]).append(p)
    need((size//4,)+tuple(counts[k] for k in LABELS)==REFERENCE,
         "ICU code counts differ from 1.87.")
    need(sum(counts.values())==len(sites),"Unexpectedly many ICU sites.")
    report=["Verified 1.87 ICU SHA256 "+ICU_SHA,
            "Offsets relative to __TEXT. File offsets match here.",
            "PC 0x%08x = TEXT+0x%x. LR 0x%08x."%(PC,FAULT,LR),
            "Direct call +0x%x to +0x%x, symbol %s."%(CALL,START,LOCALE),
            "Local model [+0x%x,+0x%x), %d words visited."%(START,high,len(walk)),
            "Model follows both conditional paths and assumes calls return.",
            "A * marks a modelled path. It cannot establish G3 execution.",
            "Selected ICU instructions across __text"]
    for p in sites:
        report.append("  +0x%06x  %08x  %s%s"%(p,at(p),describe(p,at(p))," *" if p in walk else ""))
    report.append("Local exits or model limits")
    for p,why in ends[:64]:report.append("  offset %#x %s"%(p,why))
    if len(ends)>64:report.append("Exit list truncated.")
    report.append("Direct branch destinations inside the local window and their sources")
    for dest in sorted(targets):
        report.append("  +0x%x from %s (%d total)"%(dest," ".join(["+0x%x"%p for p in targets[dest][:10]]),len(targets[dest])))
    report.append("Locale entry, zero/store, local vector and exit context")
    context=set(range(START,STORE+36,4))
    context.update(range(CALL-8,CALL+12,4))
    for p in sites:
        if START<=p<high or p in walk:context.update(range(p-32,p+20,4))
    for p,why in ends[:16]:
        if START<=p<high:context.update(range(p-24,p+4,4))
    for p in sorted(context):
        if first<=p<limit:
            report.append(("  %s +0x%06x  %08x  %s"%("*" if p in walk else " ",p,at(p),describe(p,at(p)))).rstrip())
    report.append("S188 ICU VRSAVE reads=%d writes=%d. vxor=%d lvx=%d stvx=%d."%(
                  counts["mfvrsave"],counts["mtvrsave"],counts["vxor"],counts["lvx"],counts["stvx"]))
    report.append("S188 call +0x33f8 -> Locale::init +0x3b4c. PC +0x3b5c mfvrsave r0.")
    for p in (FAULT,ZERO_SITE,STORE):
        report.append("S188 +0x%x %s in local model=%s"%(p,describe(p,at(p)),"yes" if p in walk else "no"))
    report.append("S188 local VRSAVE writes: "+(" ".join(["+0x%x"%p for p in sites if p in walk and vector(at(p))=="mtvrsave"]) or "none observed"))
    return report

def stage():
    say("S188 ICULocale. Inspecting files only. Leave the G3 off.")
    before=guard()
    key=before[0]
    copies=old_copies(key)
    orig="usr/lib/"+ICU
    expected=candidate(checked(orig,key[2],dict(PINS)[orig])[0])
    data,st=checked("s181/"+ICU,key[2],digest(expected))
    need(data==expected and st.st_nlink==1,"Unexpected ICU copy.")
    report=inspect_icu(data)
    need(guard()==before and old_copies(key)==copies and target()==key,
         "Spare or reference files changed. Discard this run.")
    say("Verified %s %s, supervisor, previous scripts and all eight 1.81 copies."%(key[0],key[1]))
    for line in report:
        say(line)
    say("S188 END. Read-only analysis complete. Leave G3 off and send the report.")

if __name__=="__main__":
    try:
        need(len(sys.argv)==1 and sys.platform=="darwin" and os.geteuid()==0
             and sys.stdin.isatty() and sys.byteorder=="big" and os.uname()[2].split(".")[0]=="9",
             "Use bash stage188.sh in Terminal on the Leopard G4.")
        folder=os.path.dirname(os.path.realpath(sys.argv[0]))
        need(os.stat(folder).st_dev==os.stat("/").st_dev,"Use the G4 internal disk.")
        os.umask(int("022",8))
        stage()
    except Stop:
        say("STOP: "+str(sys.exc_info()[1]))
        sys.exit(1)
    except (OSError,IOError,struct.error,KeyboardInterrupt):
        say("STOP: Disk check or file operation interrupted. Leave the spare on the G4.")
        sys.exit(1)
