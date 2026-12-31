"""Sahara Leopard 4.0.0 BootHandoff. Includes the 3.9.0 readback routines."""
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
    # A numbered Finder mount sometimes shares the expected prefix.
    # Reject ambiguity and report only details about the test volume.
    names=[v for v in volumes if v.lower().startswith("sorbetg3-test ")]
    matches=[line for line in table.splitlines() if " on "+ROOT+" (" in line]
    if names:
        raise Stop("Similar volume name in /Volumes. Check Disk Utility for duplicate mounts. Do not rename or delete anything.")
    if not matches and "SorbetG3-Test" in volumes:
        raise Stop("Expected name present but no exact mounted volume. Check Disk Utility on the G4.")
    need(len(matches)==1,"Expected the spare at "+ROOT+". Check the G4 mount list. Do not rename a disk.")
    m = re.match(r"^/dev/((disk[0-9]+)(?:s[0-9]+)+) on "+re.escape(ROOT)+r" \(([^()]*)\)$",matches[0])
    need(m,"Expected a disk partition at the test mount.")
    flags = [x.strip() for x in m.group(3).split(",")]
    need(flags[0]=="hfs" and "local" in flags,
         "Expected a local HFS+ test volume on the G4.")
    need(not [x for x in flags if x in ("read-only","ro")],"The G4 sees a read-only spare. Leave it on the G4.")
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
    need(bus.startswith("FireWire"),"Use the restored FireWire test disk after 1.70.")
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
    raise Stop("Unexpected "+rel+". Check that this is the restored test disk.")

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

PINS+=(("s217/c.sh","c1f7255c2a12dfbf71016c418bc3a01d1814714825141d3e7b1bb7efefdd119d"),)

PINS+=(("s218/c.sh","14ad45c9bda23c50d8d1fa43f34ae82449da9969842039a7f077efdd462d2677"),)

PINS+=(("s219/c.sh","7c9f3e5dc912ab84f145aa68b1716ce3cadac3268577afa208ebca1f847a9b26"),)

PINS+=(("s220/c.sh","745d2ab062a40b485ee269772d6c3fa498c03015bada578e360e03e2c51b9b0c"),)

PINS+=(("s221/c.sh","6614562adf8873523c77653e6365ca9a1cf9598983d18ef8ea942555ff677e4f"),)

PINS+=(("s230/c.sh","3fccb5700e2612d4e5bd69985fcf746df987576cce7d09db3adc3275c3ea2779"),)

PINS+=(("s240/c.sh","786f3b352edcf4a43578617196e77ad342bd98d97487954bc1a75e99a034c7ad"),)

PINS+=(("s250/c.sh","74875ae52fbabb63c19fd3fc4c1f830c944f0ae09a6e7906711c8c365f5feb96"),)

PINS+=(("s260/c.sh","3bb28e099a16c6ce7c95181651f4195cff89d21f077c7cb157cffdb088882fda"),)

PINS+=(("s270/c.sh","8761fc0970e6ff7b0ec35bdce970411d12c25af3ef05d985e2f6f18e85130429"),)

PINS+=(("s280/c.sh","1781ddff77af89f77eb5c216ec54e8a8245e07d6cec7ecabccc098d9a57a2ccd"),)

PINS+=(("s290/c.sh","d4711698f2f29f9b88dd55115e7e699244e10161e667cbca6a890738fd250ad9"),)

PINS+=(("s300/c.sh","ae24997e105765d50d7149f5f20d24a4e653654ccb66b7ebc3de6305744d90a9"),)

PINS+=(("s310/c.sh","6d402a6a356d5f867fae8b2a3cae350bed870539ab6547d5ccc62410930c625f"),)

PINS+=(("s320/c.sh","e3c663170d4a2bbf60f84b6e3ad2d37bd011de1abbd80df00dc9a3cbdf3c3069"),)

PINS+=(("s330/c.sh","c64ac6df3820691dce6bc9b9d585bb7e8733283d14e680ae5b7c175da8b546cd"),)

PINS+=(("s340/c.sh","c8f3bd9abfa56ffd31a52f19604afdfd83a9388122e2a0b0cf61a459d2f1df66"),)

PINS+=(("s350/c.sh","5e92ad4d5682584b18957ca1b82bdcb9520d0ec319d43196d6305edfa898e241"),)

PINS+=(("s351/c.sh","5780495db4a0d72fec7f5d7e219beeb4232ef9aca9bab08a6c4b54964d016104"),)

PINS+=(("s360/c.sh","50923ea002bd2a25b7ea1ef37911da50b0e6642ecf3992cba3403d1cb919065b"),)

PINS+=(("s370/c.sh","1ec6db261f2049a6734071a6c95d4e161f18feb20e9c96d7ff26d04f7dccd9c2"),)

PINS+=(("s380/c.sh","41edcdb84db0c3c4f3aefb5c66be07b1662459fb00dc02bc3321d340856fef32"),)
ABSENT+=("sbin/Sahara-400-saved-supervisor","sbin/Sahara-400-staging",
         "sbin/launchd.s400","sbin/lctl.400","s400")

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

def preflight():
    before=guard()
    dev=before[0][2]
    for rel,sub in (("bin/bash",0),("bin/sh",10),("bin/launchctl",10)):
        data,st=checked(rel,dev,dict(PINS)[rel])
        need(header(data,2)[0]==sub,"Changed program header.")
        if rel=="bin/launchctl":
            versions=metadata(data)
            for name,values in zip(CTL,versions):
                say("  %s current=%d compatibility=%d"%(name,values[1],values[2]))
        say("/%s PPC32 subtype %d, hash verified."%(rel,sub))
    need(target()==before[0],"Spare changed during preflight.")
    return before,versions

PAGE=4096
ENTRY=1536
MESSAGE=1600
MARK="S180 marker\n".encode("ascii")
ZERO="\0".encode("ascii")


def words(*values):
    return struct.pack(">%dI"%len(values),*values)

def field(name):
    return name.encode("ascii").ljust(16,ZERO)

def segment(name,vm,offset,size,prot,sections):
    return (words(1,56+len(sections))+field(name)+
            words(vm,max(PAGE,size),offset,size,prot,prot,len(sections)//68,0)+sections)

def section(name,off,size,flags):
    return field(name)+field("__TEXT")+words(PAGE+off,size,off,2,0,0,flags,0,0)

def request(cmd,name,values=None):
    raw=name.encode("ascii")+ZERO
    raw=raw.ljust((len(raw)+3)&~3,ZERO)
    if cmd==14:
        return words(cmd,12+len(raw),12)+raw
    return words(cmd,24+len(raw),24)+words(*values)+raw

def marker():
    # Same write and exit sequence as the project's console model.
    # write(1, marker, length), then exit(41). No parameters are read.
    return words(0x38600001,0x38800000+PAGE+MESSAGE,0x38a00000+len(MARK),
                 0x38000004,0x44000002,0x60000000,
                 0x38600029,0x38000001,0x44000002,0x60000000)

PROBES=(("base",()),("io",(0,)),("cf",(1,)),("edit",(2,)),("security",(3,)),("all",(0,1,2,3)))

def metadata(blob):
    sub,paths,thin,requests=header(blob,2,True)
    need(sub==10 and [raw for cmd,raw in requests if cmd==14]==[LOADER.encode("ascii")],
         "Unexpected launchctl loader.")
    need([(cmd,raw) for cmd,raw in requests if cmd!=14]==[(12,p.encode("ascii")) for p in CTL],
         "Unexpected launchctl library list.")
    values=[]
    pos=28
    for i in range(struct.unpack(">I",thin[16:20])[0]):
        cmd,n=struct.unpack(">II",thin[pos:pos+8])
        if cmd==12:
            values.append(struct.unpack(">III",thin[pos+12:pos+24]))
        pos+=n
    need(len(values)==6,"Incomplete library metadata.")
    return tuple(values)

def fixture_image(indices,versions,code,msgpos,mark):
    need(indices in [v for k,v in PROBES] and len(versions)==6,"Unknown probe.")
    order=indices+(4,5)
    sub=0
    sections=section("__text",ENTRY,len(code),0x80000400)+section("__const",msgpos,len(mark),0)
    empty=ZERO[:0]
    commands=[segment("__PAGEZERO",0,0,0,0,empty),
              segment("__TEXT",PAGE,0,PAGE,5,sections),
              segment("__DATA",2*PAGE,PAGE,PAGE,3,empty),
              segment("__LINKEDIT",3*PAGE,2*PAGE,PAGE,1,empty),
              words(2,24,2*PAGE,0,2*PAGE,4),
              words(11,80,*([0]*18)),
              request(14,LOADER)]+[request(12,CTL[i],versions[i]) for i in order]+[
              words(5,176,1,40,PAGE+ENTRY,*([0]*39))]
    table=empty.join(commands)
    header=words(0xfeedface,18,sub,2,len(commands),len(table),0x85)
    need(len(header+table)<=ENTRY and ENTRY+len(code)<=msgpos and msgpos+len(mark)<=PAGE,"Image layout error.")
    body=(header+table).ljust(ENTRY,ZERO)+code
    return (body.ljust(msgpos,ZERO)+mark).ljust(3*PAGE,ZERO)

def build(indices,versions):
    return fixture_image(indices,versions,marker(),MESSAGE,MARK)

OLD_STACK_TEXT=("S347 PPC aligned frame and SP+80 OK\n"
            "S348 PPC SP+64..83 zero and guards OK\n"
            "S349 PPC rounded stores 16/16 OK\n").encode("ascii")
STACK_TEXT=("S347 PPC original SP+80 and guards OK\n"
            "S348 PPC aligned SP+64..83 zero and guards OK\n"
            "S349 PPC rounded stores 16/16 OK\n").encode("ascii")
STACK_MSG=3072

def stack_words(legacy=False):
    # Legacy bytes are generated only to check the previous file.
    message=STACK_TEXT
    if legacy:
        message=OLD_STACK_TEXT
    # Standalone process. No calls into launchctl and no vector instructions.
    # r3 holds the current failure status. CR0 drives every branch.
    out=[]
    failed=[]
    def require_eq():
        failed.append(len(out))
        out.append(0)
    def verify(lo,hi):
        for offset in range(56,92,4):
            expected=0xffff
            if lo<=offset<hi:
                expected=0
            out.extend([0x80a10000+offset,0x2c050000+expected]) # lwz, cmpwi
            require_eq()
    def fill():
        for offset in range(56,92,4):
            out.append(0x90c10000+offset) # stw r6,n(r1)
    if legacy:
        out.extend([0x3860002f,0x7025000f])
    else:
        # r30 records the low four bits of the incoming r1 before any stores.
        # Exit = 16 * stage + offset. Reject a non-word address before stwu.
        out.extend([0x703e000f,0x387e0010,0x70250003])
    require_eq()
    out.extend([0x9421f720,0x38c0ffff,0x38000000]) # frame, -1, 0
    if not legacy:
        out.append(0x387e0020)
    fill()
    out.append(0x90010050)
    verify(80,84)
    if legacy:
        out.append(0x38600030)
    else:
        # Restore SP from the back chain. Allocate 2272 + offset bytes
        # with an indexed updating store. Check alignment and re-seed.
        out.extend([0x80210000,0x211ef720,0x7c21416e,0x387e0060,0x7025000f])
        require_eq()
        out.append(0x387e0030)
        fill()
        out.append(0x90010050)
    for offset in range(64,80,4):
        out.append(0x90010000+offset)
    verify(64,84)
    out.extend([0x38600031 if legacy else 0x387e0040,0x39000040]) # 49, r8 starts at 64
    loop=len(out)
    fill()
    out.extend([0x7ce14214,0x54e70036]) # add r7,r1,r8, clear low four bits
    for offset in range(0,16,4):
        out.append(0x90070000+offset)
    verify(64,80)
    out.extend([0x39080001,0x2c080050]) # next offset, stop at 80
    out.append(0x40820000+(((loop-len(out))*4)&0xfffc))
    out.extend([0x38600001,0x38800000+PAGE+STACK_MSG,0x38a00000+len(message),
                0x38000004,0x44000002,0x60000000,0x38600029 if legacy else 0x387e0050])
    for i in failed:
        out[i]=0x40820000+4*(len(out)-i)
    out.extend([0x38000001,0x44000002,0x60000000])
    return out

def stack_image(versions,legacy=False):
    code=words(*stack_words(legacy))
    image=fixture_image((),versions,code,STACK_MSG,OLD_STACK_TEXT if legacy else STACK_TEXT)
    need(len(image)==3*PAGE and header(image,2)[0]==0,"Invalid PPC32 probe.")
    return image


FRAME_TEXT="S357 fixed OK\nS358 rounded OK\nS359 reverse OK\n".encode("ascii")
FRAME_TABLE=3072
FRAME_END=FRAME_TABLE+4*48

def frame_table():
    # A separate 48-byte reference for each word-aligned entry residue.
    rows=[]
    for low in (0,4,8,12):
        line=[255]*48
        start=64-low-44
        line[start:start+16]=[0]*16
        line[36:40]=[0]*4
        rows.append(struct.pack("48B",*line))
    return ZERO[:0].join(rows)


LANE_TEXT="S367 gap OK\nS368 rounded OK\nS369 state OK\n".encode("ascii")


CALL_TEXT="S377 frame OK\nS378 stores OK\nS379 return OK\n".encode("ascii")

def call_words():
    # Synthetic PPC32 caller and leaf. r8 is a software shadow, never an SPR.
    code=[]
    branches=[]
    def check(phase):
        branches.append((len(code),phase))
        code.append(0)
    def cmpw(a,b,phase):
        code.append(0x7c000000+(a<<16)+(b<<11))
        check(phase)
    def expect(reg,value,phase):
        code.append(0x2c000000+(reg<<16)+(value&65535))
        check(phase)
    code.extend([0x7026000f,0x70250003]) # r6 = entry residue
    check(1)
    code.extend([0x38e10000,0x9421ff80,0x39210000]) # r7 = entry, r9 = caller
    for n in range(15,32):
        code.append(0x38000000+(n<<21)+0x100+n)
    code.extend([0x39005678,0x38601234,0x38802345])
    call=len(code)
    code.append(0)
    cmpw(1,9,4)
    expect(8,0x5678,4)
    for n in range(15,32):
        expect(n,0x100+n,4)
    code.append(0x7c0802a6)
    cmpw(0,12,4)
    code.append(0x80210000)
    cmpw(1,7,4)
    code.extend([0x38600001,0x38800000+PAGE+FRAME_END,0x38a00000+len(CALL_TEXT),
                 0x38000004,0x44000002,0x60000000])
    for phase in (5,1,2,3,4):
        if phase==1:
            # Failures below the call also target this exit block.
            exitbase=len(code)
        code.extend([0x38660000+16*phase,0x38000001,0x44000002,0x60000000])
    code[call]=0x48000001+4*(len(code)-call)
    # Save LR and 17 nonvolatile GPRs in the layout observed at 0x3e98.
    code.extend([0x7c0802a6,0xbde1ffbc,0x90010008,0x9421f720,
                 0x7d8802a6,0x48000005,0x91010898,0x65088000,0x3d608000,0x616b5678])
    cmpw(8,11,2)
    code.append(0x80a10898)
    expect(5,0x5678,2)
    code.append(0x80a10000)
    cmpw(5,9,2)
    # Disturb every saved register before restoring it on the return path.
    for n in range(15,32):
        code.append(0x38000000+(n<<21)+0xffff)
    code.extend([0x1d46000c,0x394a0000+PAGE+FRAME_TABLE,0x38a0ffff])
    for n in range(44,92,4):
        code.append(0x90a10000+n)
    code.extend([0x38000000,0x3ec00001,0x3b810040,0x7c7b1b78,0x90010050,
                 0x7c9f2378,0x579c0036])
    for n in (0,4,8,12):
        code.append(0x901c0000+n)
    code.append(0x3b810040)
    for n in range(44,92,4):
        code.extend([0x80a10000+n,0x816a0000+n-44])
        cmpw(5,11,3)
    code.append(0x39610040)
    cmpw(28,11,3)
    cmpw(27,3,3)
    cmpw(31,4,3)
    code.extend([0x81010898,0x80210000])
    cmpw(1,9,4)
    code.extend([0xb9e1ffbc,0x80010008])
    cmpw(0,12,4)
    code.extend([0x7c0803a6,0x7c0802a6])
    cmpw(0,12,4)
    code.append(0x4e800020)
    for i,phase in branches:
        delta=4*(exitbase+4*(phase-1)-i)
        need(-32768<=delta<32768,"Branch out of range.")
        code[i]=0x40820000+(delta&65535)
    return code

def call_image(versions):
    data=frame_table()+CALL_TEXT
    image=fixture_image((),versions,words(*call_words()),FRAME_TABLE,data)
    need(len(image)==3*PAGE and header(image,2)[0]==0,"Invalid PPC32 call probe.")
    return image

def lane_words():
    # One isolated child. All code is fixed here, independent of the volume.
    code=[]
    branches=[]
    def check(phase):
        branches.append((len(code),phase))
        code.append(0)
    def cmpw(a,b,phase):
        code.append(0x7c000000+(a<<16)+(b<<11))
        check(phase)
    def expect(reg,value,phase):
        code.append(0x2c000000+(reg<<16)+(value&65535))
        check(phase)
    code.extend([0x703e000f,0x70250003])
    check(1)
    # r29 saves the incoming SP. Index an independent row via r30.
    code.extend([0x3ba10000,0x9421f720,0x38c0ffff,0x1d5e000c,0x394a0000+PAGE+FRAME_TABLE])
    for n in range(44,92,4):
        code.append(0x90c10000+n)
    code.extend([0x38601234,0x38802345,0x3800ffff,0x2c032345,0x7d800026])
    # Six integer operations between the zero and the store.
    code.extend([0x38000000,0x3ec00001,0x3b810040,0x7c7b1b78,0x90010050,0x7c9f2378])
    # Round a temporary address. The stack pointer itself stays fixed.
    code.append(0x579c0036)
    for n in (0,4,8,12):
        code.append(0x901c0000+n)
    code.extend([0x3b810040,0x7d600026])
    cmpw(11,12,4)
    expect(0,0,2)
    code.append(0x3d600001)
    cmpw(22,11,2)
    code.append(0x80a10050)
    expect(5,0,2)
    for n in range(44,92,4):
        code.extend([0x80a10000+n,0x812a0000+n-44])
        cmpw(5,9,3)
    expect(3,0x1234,4)
    expect(4,0x2345,4)
    cmpw(27,3,4)
    cmpw(31,4,4)
    code.append(0x39610040)
    cmpw(28,11,4)
    code.append(0x80a10000)
    cmpw(5,29,4)
    code.append(0x80210000)
    cmpw(1,29,4)
    code.extend([0x38600001,0x38800000+PAGE+FRAME_END,0x38a00000+len(LANE_TEXT),
                 0x38000004,0x44000002,0x60000000])
    for phase in (5,1,2,3,4):
        for i,kind in branches:
            if kind==phase:
                code[i]=0x40820000+4*(len(code)-i)
        code.extend([0x387e0000+16*phase,0x38000001,0x44000002,0x60000000])
    return code

def lane_image(versions):
    data=frame_table()+LANE_TEXT
    image=fixture_image((),versions,words(*lane_words()),FRAME_TABLE,data)
    need(len(image)==3*PAGE and header(image,2)[0]==0,"Invalid scalar child.")
    return image

def frame_words():
    # Keep the original frame throughout. Never use a rounded stack pointer.
    code=[]
    branches=[]
    def check():
        branches.append(len(code))
        code.append(0)
    # r30 = entry mod 16, r31 = incoming SP. No writes before word check.
    code.extend([0x703e000f,0x387e0010,0x70250003])
    check()
    code.extend([0x3be10000,0x9421f720,0x38c0ffff,0x38000000])
    # r10 points at the independent reference indexed by low * 12.
    code.extend([0x1d5e000c,0x394a0000+PAGE+FRAME_TABLE])
    for phase in (2,3,4):
        code.append(0x387e0000+16*phase)
        for n in range(44,92,4):
            code.append(0x90c10000+n)
        code.append(0x38e10040) # addi r7,r1,64
        if phase!=2:
            code.append(0x54e70036) # clear four low address bits
        if phase!=4:
            code.append(0x90010050)
        for n in range(0,16,4):
            code.append(0x90070000+n)
        if phase==4:
            code.append(0x90010050)
        for n in range(44,92,4):
            code.append(0x80a10000+n) # lwz r5,n(r1)
            if phase==2:
                value=0xffff
                if 64<=n<84:
                    value=0
                code.append(0x2c050000+value)
            else:
                code.extend([0x812a0000+n-44,0x7c054800]) # lwz r9, cmpw r5,r9
            check()
    # Validate the back chain before restoring r1. This child exits directly.
    code.extend([0x80a10000,0x7c05f800])
    check()
    code.extend([0x80210000,0x7c01f800])
    check()
    code.extend([0x38600001,0x38800000+PAGE+FRAME_END,0x38a00000+len(FRAME_TEXT),
                 0x38000004,0x44000002,0x60000000,0x387e0050])
    for i in branches:
        code[i]=0x40820000+4*(len(code)-i)
    code.extend([0x38000001,0x44000002,0x60000000])
    return code

def frame_image(versions):
    data=frame_table()+FRAME_TEXT
    need(len(data)==192+len(FRAME_TEXT),"Unexpected frame reference length.")
    image=fixture_image((),versions,words(*frame_words()),FRAME_TABLE,data)
    need(len(image)==3*PAGE and header(image,2)[0]==0,"Invalid PPC32 frame probe.")
    return image

PINS+=(("s180/c.sh","e05ba982f59943a01554f939b245ecb69a0eb1b5f6e264149c066bef40e8cbe9"),)
PINS+=(("s181/c.sh","422b9e0e8a30940732dfcc5145250bb777bd9d54847fd23000846f2aa06a6039"),)
PINS+=(("s182/c.sh","8868eee056f8d356a1bf2a9f0687a775ee9ef8a86882d9dbe1b820d817386475"),)
PINS+=(("s183/c.sh","936ef2d273fc44a0997e3a1803a623e31797323a96f206eb88face5d81c8683e"),)
PINS+=(("s184/c.sh","74ab21f395bad2868f60b431741fb4e2f33e00600bd18a33b77ad01f9b22a080"),)
PINS+=(("s185/c.sh","34f756bfcab885b3af7be623a8eb978247b6f3f169a71deaed057e7f8885f188"),)
PINS+=(("s186/c.sh","5332ea279ff42921c995eae4fce7b8240c1a167bd17e3940b224c0dc537cc00d"),)
PINS+=(("s189/c.sh","e7397aecca14752ce852797baa2b900151d0a7bee3129ff3b75fd242b8b44955"),)
PINS+=(("s190/c.sh","4ec18bc559d07597579c8c7e9bb56bc50aa4dc20589f8642764a843e29c0f261"),)
PINS+=(("s191/c.sh","6c1c045678dc3c87d392e854a6e0727916c0d91cadcb92dbb569e3c02e1cd27c"),)
PINS+=(("s192/c.sh","f819902ab6ecfaf74ae1baf1ce19a0ec449c0df3a78a0bb2203e8273250ddcf1"),)
PINS+=(("s193/c.sh","94ca2b56f04b3ea3562ff0f4e43ed4058b0accd06de77ea31d325e655b5a978e"),)
PINS+=(("s194/c.sh","52e7cfd9d3b27b68dfc7b989be4bf9c0d73a9710f18b2eef49a747535d1fab38"),)
PINS+=(("s195/c.sh","2a7f6e6e8ca81a1d424270e50f38efd9c680a117d29ea28144fe35cdbe68a3a2"),)
PINS+=(("s196/c.sh","9d62e2327e56f619ae7cac8d746d4369654e3de892623b30d1667decbb10f969"),)
PINS+=(("s197/c.sh","85aaa22614b9719038e29ca0539e580d8b105888cbf297e2e2bd9d9ad79d334f"),)
PINS+=(("s198/c.sh","e1b23774d97def545abe0673b81120207a335af36ffdaf78527a345f3aeff9c7"),)
PINS+=(("s199/c.sh","772e0632fc2bd0e65213b757528764ee25ce964ed763399b983549e26d94c3b3"),)
PINS+=(("s200/c.sh","1dc3f884c09d3258f0e5e3d08fc1af1f48bf25d2a9b7f7bf62b72c3951908beb"),)
PINS+=(("s201/c.sh","71637f8885a613ad6a9d5dd8136c30ac8ae8babb55b70a649aac69eb86ebe110"),)
PINS+=(("s202/c.sh","c959f78c198c20d0d260f1e792ef6c1478368ba5938d62bca1c4d0f7725fb1d4"),)
PINS+=(("s203/c.sh","9126df9401712a4f51a956806221f666702ed9a4603ebe9729c9f286bb114f34"),)
PINS+=(("s204/c.sh","e439e78b08b046ee74da3ead8e081d2d464febc2893ceb0c51c36b74bafe84b9"),)
PINS+=(("s205/c.sh","a95db98bb1eb55989bd466113e916144f877d1c58f9be0f8334467cdb2f3f42e"),)
PINS+=(("s206/c.sh","5ec1892e729f1eaa0af70eb872f1f6dfc540d5ee72c78d487d01759415233053"),)
PINS+=(("s207/c.sh","eb08b4ad89dddddedd45e63ebc400850723344437841f2b8d550a03ace0bc38d"),)
WRAPPER="18af601ab46da847c6905a172a66f3130dbf37ad7cd47c46595cc57d0b384314"
PRIVATE=tuple((path.rsplit("/",1)[1],rel) for path,rel,sub,h in LIBS if sub==10)
NAMES=("IOKit","CoreFoundation","libedit.2.dylib","Security","libz.1.dylib",
       "libicucore.A.dylib","libobjc.A.dylib","libstdc++.6.dylib")

def prior(key,versions):
    # Recreate the exact 1.80 markers in memory for byte comparison only.
    seen=[]
    for name,indices in PROBES:
        rel="s180/"+name
        expected=build(indices,versions)
        data,st=checked(rel,key[2],digest(expected))
        need(data==expected and st.st_nlink==1,"Changed 1.80 marker: "+rel)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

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


# Each pair counts regular non-lazy and lazy records in the 1.72 report.
COUNTS=((1,4),(4,26),(0,1),(0,1),(0,0),(9,137))
SETS=(("eager",14),("four",37),("full",183))
SLOT_MESSAGE=3968

def imports(blob,limit=183):
    sub,paths,image,reqs=header(blob,2,True)
    need(sub in (0,10) and reqs==[(14,LOADER.encode("ascii"))]+
         [(12,path.encode("ascii")) for path in CTL],"Unexpected program dependencies.")
    off,strings,size,ext,und,count=tables(image)
    need(0<count-und<=limit,"Unexpected import count.")
    entries=[]
    for i in range(und,count):
        index,typ,sect,desc,value=struct.unpack_from(">IBBHI",image,off+12*i)
        need(typ==1 and sect==0 and value==0 and 0<index<size,
             "Bad undefined symbol record.")
        a=strings+index
        b=image.find(ZERO,a,min(a+4097,strings+size))
        provider=desc>>8
        need(a<b and 1<=provider<=6 and (desc&7) in (0,1) and not (desc&0x40),
             "Invalid name, provider, category or weak reference.")
        entries.append((image[a:b],provider,desc&7))
    entries.sort()
    need(len(set(name for name,num,lazy in entries))==len(entries),"Duplicate import.")
    return entries

def groups(blob):
    metadata(blob)
    entries=imports(blob)
    actual=[[0,0] for i in CTL]
    for name,provider,lazy in entries:
        actual[provider-1][lazy]+=1
    need(tuple(tuple(pair) for pair in actual)==COUNTS,"Import counts differ from 1.72.")
    return ([e for e in entries if not e[2]],[e for e in entries if e[1]<=4],entries)

def slot_code(count,message,action=None,compact=False,bridge=False,data_base=2*PAGE,msg_off=SLOT_MESSAGE):
    # Original project code for PPC32. Each group loads one word from
    # our own __nl_symbol_ptr array, compares with zero, and branches
    # to exit(42) if empty. The 1.83 through 1.86 probes also make calls.
    need((183<=count<=183+len(REMOVE_NAMES) and compact) if bridge else count in (14,37,183),"Unexpected slot count.")
    success=words(0x38600001,0x38800000+PAGE+msg_off,0x38a00000+len(message),
                  0x38000004,0x44000002,0x60000000,
                  0x38600029,0x38000001,0x44000002,0x60000000)
    fail=words(0x3860002a,0x38000001,0x44000002,0x60000000)
    if action is None:
        action=ZERO[:0]
    failure_pc=12*count+len(action)+len(success)
    if compact:
        # Read every slot in address order before calling CoreFoundation.
        # li r7,start / lwz r6,0(r7) / cmpwi r6,0 / beq fail /
        # addi r7,r7,4 / cmpwi r7,end / bne back to lwz.
        need((bridge or count==183) and action,"Unexpected compact scan.")
        delta=28+len(action)+len(success)-12
        need(0<delta<32768 and delta%4==0,"Invalid compact branch.")
        scan=words(0x38e00000+data_base,0x80c70000,0x2c060000,0x41820000+delta,
                   0x38e70004,0x2c070000+data_base+4*count,0x4082ffec)
        return scan+action+success+fail
    parts=[]
    for i in range(count):
        delta=failure_pc-(12*i+8)
        need(0<delta<32768 and delta%4==0,"Bad branch displacement.")
        # lwz r6,slot(0) | cmpwi r6,0 | beq failure
        parts.append(words(0x80c00000+2*PAGE+4*i,0x2c060000,0x41820000+delta))
    return ZERO[:0].join(parts)+action+success+fail

def slot_image(entries,versions,mode=None,previous=False,prior_key=False,prior_value=False,xml=False,disk=False,sample=None,args=False,fields=False,walk=False,job=False,combined=False,cycle=False,bridge=False,array_data=False):
    need(sum((previous,prior_key,prior_value,xml,disk,sample is not None,args,fields,walk,job,combined,cycle,bridge,array_data))<=1,"Conflicting probe groups.")
    entry=KEY_ENTRY if mode is not None and not previous else ENTRY
    # Construct a standalone project executable, using only symbol
    # names and provider ordinals from the verified local input.
    scalar=bridge and mode in SCALAR_MODES
    editing=array_data and mode in EDIT_MODES
    removing=array_data and mode in REMOVE_MODES
    iterating=removing or (array_data and mode in ITER_MODES)
    copying=iterating or editing or (array_data and mode in COPY_MODES)
    whole=copying or (array_data and mode in WHOLE_MODES)
    pair=whole or (array_data and mode in PAIR_MODES)
    # A second text page holds the combined code and constants. Keep
    # all earlier binaries at their original single-page layout.
    text_size=2*PAGE if whole else PAGE
    data_base=PAGE+text_size
    msg_off=text_size-192 if editing else (text_size-256 if whole else SLOT_MESSAGE)
    if copying:
        entries=launch_entries(entries,REMOVE_NAMES if removing else (ITER_NAMES if iterating else COPY_NAMES))
    elif array_data:
        entries=launch_entries(entries,WHOLE_NAMES if whole else (PAIR_NAMES if pair else ARRAY_NAMES))
    elif bridge:
        entries=launch_entries(entries,SCALAR_NAMES if scalar else LD_NAMES)
    count=len(entries)
    message=("S182 slots %d nonzero\n"%count).encode("ascii")
    if fields or args or walk or job or combined or cycle or bridge or array_data:
        if removing:
            sample,path,messages=COMBINED_XML,REMOVE_PATH,REMOVE_MESSAGES
        elif iterating:
            sample,path,messages=COMBINED_XML,ITER_PATH,ITER_MESSAGES
        elif editing:
            sample,path,messages=COMBINED_XML,EDIT_PATH,EDIT_MESSAGES
        elif copying:
            sample,path,messages=COMBINED_XML,COPY_PATH,COPY_MESSAGES
        elif whole:
            sample,path,messages=COMBINED_XML,WHOLE_PATH,WHOLE_MESSAGES
        elif pair:
            sample,path,messages=COMBINED_XML,PAIR_PATH,PAIR_MESSAGES
        elif array_data:
            need(mode in ARRAY_MODES,"Unknown 2.01 test.")
            sample,path,messages=COMBINED_XML,ARRAY_PATH,ARRAY_MESSAGES
        elif scalar:
            sample,path,messages=COMBINED_XML,SCALAR_PATH,SCALAR_MESSAGES
        elif bridge:
            need(mode in LD_MODES,"Unknown 2.00 test.")
            sample,path,messages=COMBINED_XML,LD_PATH,LD_MESSAGES
        elif cycle:
            need(mode in CYCLE_MODES,"Unknown 1.99 job test.")
            sample,path,messages=COMBINED_XML,CYCLE_PATH,CYCLE_MESSAGES
        elif combined:
            need(mode in COMBINED_MODES,"Unknown 1.98 job test.")
            sample,path,messages=COMBINED_XML,COMBINED_PATH,COMBINED_MESSAGES
        elif job:
            need(mode in JOB_MODES,"Unknown 1.97 job test.")
            sample,path,messages=JOB_XML,JOB_PATH,JOB_MESSAGES
        elif walk:
            need(mode in WALK_MODES,"Unknown 1.96 dictionary test.")
            sample,path,messages=FIELD_XML,WALK_PATH,WALK_MESSAGES
        elif fields:
            need(mode in FIELD_MODES,"Unknown 1.95 settings test.")
            sample,path,messages=FIELD_XML,FIELD_PATH,FIELD_MESSAGES
        else:
            need(mode in ARG_MODES,"Unknown 1.94 argument test.")
            sample,path,messages=ARG_XML,ARG_PATH,ARG_MESSAGES
        message=(messages[mode]+"\n").encode("ascii")
        code=slot_code(count,message,version_calls(entries,mode,args=args,fields=fields,walk=walk,job=job,combined=combined,cycle=cycle,bridge=bridge,array_data=array_data),True,bridge or array_data,data_base,msg_off)
        need(len(message)<=32 and msg_off+32+len(path)+1<=text_size,"Plist path overlap.")
        message=message.ljust(32,ZERO)+path+ZERO
        if scalar:
            need(len(message)<=64 and [len(k) for k in COMBINED_KEYS[2:]]==[9,9,13],
                 "Unexpected setting keys.")
            message=message.ljust(64,ZERO)+ZERO.join(COMBINED_KEYS[2:])+ZERO
        if array_data:
            need(len(message)<=64 and len(EXPECTED_ARGS)==3 and
                 all(len(x)==7 and ZERO not in x for x in EXPECTED_ARGS),"Unexpected argument reference.")
            message=message.ljust(64,ZERO)+ZERO.join(EXPECTED_ARGS)+ZERO
            if pair:
                need([len(k) for k in JOB_TEXT]==[5,15,16],"Unexpected sample strings.")
                message+=JOB_TEXT[0]+ZERO+JOB_TEXT[2]+ZERO+ZERO+JOB_TEXT[1]+ZERO
                if whole:
                    need(len(message)==128 and [len(k) for k in COMBINED_KEYS[2:]]==[9,9,13],
                         "Unexpected combined keys.")
                    message+=ZERO.join(COMBINED_KEYS[2:])+ZERO
                    if editing:
                        need(len(message)==162,"Unexpected key layout.")
                        message+="changed".encode("ascii")+ZERO
    elif sample is not None:
        need(mode in DATA_MODES and 0<len(sample)<=65536,"Unexpected data probe or size.")
        message=(DATA_MESSAGES[mode]+"\n").encode("ascii")
        code=slot_code(count,message,version_calls(entries,mode,size=len(sample)),True)
        need(len(message)<=32 and SLOT_MESSAGE+32+len(PLIST)+1<=PAGE,"File path overlap.")
        message=message.ljust(32,ZERO)+PLIST+ZERO
    elif disk:
        need(mode in FILE_MODES,"Unknown file test.")
        message=(FILE_MESSAGES[mode]+"\n").encode("ascii")
        code=slot_code(count,message,version_calls(entries,mode,disk=True),True)
        need(len(message)<=32 and SLOT_MESSAGE+32+len(PLIST)+1<=PAGE,"File path overlap.")
        message=message.ljust(32,ZERO)+PLIST+ZERO
    elif xml:
        need(mode in XML_MODES,"Unexpected XML test.")
        message=(XML_MESSAGES[mode]+"\n").encode("ascii")
        code=slot_code(count,message,version_calls(entries,mode,True),True)
    elif mode is None:
        code=slot_code(count,message)
    elif previous:
        need(mode in PREV_MODES,"Unexpected 1.83 probe.")
        message=(PREV_MESSAGES[mode]+"\n").encode("ascii")
        code=slot_code(count,message,boolean_calls(entries,mode))
    elif prior_key:
        need(mode in KEY_MODES,"Unexpected 1.84 probe.")
        message=(KEY_MESSAGES[mode]+"\n").encode("ascii")
        code=slot_code(count,message,key_calls(entries,mode))
    elif prior_value:
        need(mode in VALUE_MODES,"Unexpected 1.85 probe.")
        message=(VALUE_MESSAGES[mode]+"\n").encode("ascii")
        code=slot_code(count,message,version_calls(entries,mode))
    else:
        need(mode in MODES,"Unexpected call probe.")
        message=(MESSAGES[mode]+"\n").encode("ascii")
        code=slot_code(count,message,trace_calls(entries,mode))
        if mode=="steps":
            need(len(message)<=32,"Trace text overlaps.")
            message=message.ljust(32,ZERO)+ZERO[:0].join(TRACE)
    strings=ZERO
    symbols=ZERO[:0]
    last_name=ZERO[:0]
    for name,provider,lazy in entries:
        need(1<=provider<=6 and name>last_name and ZERO not in name,
             "Unexpected symbol order or provider.")
        last_name=name
        # N_UNDF | N_EXT, two-level namespace, non-lazy in both tests.
        symbols+=struct.pack(">IBBHI",len(strings),1,0,provider<<8,0)
        strings+=name+ZERO
    strings=strings.ljust((len(strings)+3)&~3,ZERO)
    indirect=words(*range(count))
    link=symbols+indirect+strings
    linksize=((len(link)+PAGE-1)//PAGE)*PAGE
    need(PAGE<=linksize<=4*PAGE,"Unexpected link data length.")
    text=section("__text",entry,len(code),0x80000400)+section("__const",msg_off,len(message),0)
    ptrs=field("__nl_symbol_ptr")+field("__DATA")+words(data_base,count*4,text_size,2,0,0,6,0,0)
    empty=ZERO[:0]
    # The G4 reference is local data, never executable. Keep it separate
    # from the loader-managed addresses at the start of __DATA.
    block=empty
    if sample is not None and mode!="type":
        need(count*4<=1024,"Import array overlaps reference.")
        ptrs+=field("__reference")+field("__DATA")+words(
            data_base+1024,len(sample),text_size+1024,2,0,0,0,0,0)
        block=empty.ljust(1024,ZERO)+sample
    datasize=max(PAGE,((len(block)+PAGE-1)//PAGE)*PAGE)
    linkoff=text_size+datasize
    commands=[segment("__PAGEZERO",0,0,0,0,empty),
              segment("__TEXT",PAGE,0,text_size,5,text),
              segment("__DATA",data_base,text_size,datasize,3,ptrs),
              segment("__LINKEDIT",PAGE+linkoff,linkoff,linksize,1,empty),
              words(2,24,linkoff,count,linkoff+len(symbols)+len(indirect),len(strings)),
              words(11,80,0,0,0,0,0,count,0,0,0,0,0,0,linkoff+len(symbols),count,0,0,0,0),
              request(14,LOADER)]+[request(12,CTL[i],versions[i]) for i in range(6)]+[
              words(5,176,1,40,PAGE+entry,*([0]*39))]
    table=empty.join(commands)
    prefix=words(0xfeedface,18,0,2,len(commands),len(table),0x85)+table
    need(len(prefix)<=entry and entry+len(code)<=msg_off and msg_off+len(message)<=text_size,
         "Marker overlaps text sections.")
    body=prefix.ljust(entry,ZERO)+code
    image=(body.ljust(msg_off,ZERO)+message).ljust(text_size,ZERO)+block.ljust(datasize,ZERO)+link.ljust(linksize,ZERO)
    need(imports(image,count if bridge or array_data else 183)==[(name,provider,0) for name,provider,lazy in entries],
         "Generated import list changed.")
    return image

PREV_MODES=("type","object","value")
PREV_MESSAGES={"type":"S183 Boolean type stable","object":"S183 Boolean object matched",
          "value":"S183 Boolean true OK"}

def boolean_calls(entries,mode):
    # Only use the four known CoreFoundation records. Data imports supply
    # the address of a variable, which must be read once to obtain the object.
    need(len(entries)==183 and mode in PREV_MODES,"Unexpected import test.")
    def slot(name,lazy):
        record=(name.encode("ascii"),2,lazy)
        need(entries.count(record)==1,"Missing or changed CF import: "+name)
        return 2*PAGE+4*entries.index(record)
    def call(name):
        return [0x81800000+slot(name,1),0x7d8903a6,0x4e800421]
    type_call=call("_CFBooleanGetTypeID")
    object_call=call("_CFGetTypeID")
    value_call=call("_CFBooleanGetValue")
    variable=slot("_kCFBooleanTrue",0)
    # stwu r1,-96(r1). Save the type and object above the parameter area.
    # Child exits via syscall. It never returns to the loader.
    eq=0x41820000
    ne=0x40820000
    ops=[0x9421ffa0]+type_call+[0x2c030000,eq,0x90610040]
    if mode=="type":
        ops+=type_call
    else:
        # lwz r6,slot(0) | lwz r3,0(r6) | cmpwi r3,0 | beq mismatch
        ops+=[0x80c00000+variable,0x80660000,0x2c030000,eq,0x90610044]+object_call
    # Compare the returned ID with the saved CFBoolean type ID.
    ops+=[0x80c10040,0x7c033000,ne]
    if mode=="value":
        # Pass the checked object. Test the low byte of the Boolean result.
        ops+=[0x80610044]+value_call+[0x706300ff,eq]
    # Jump over the mismatch exit to the ordinary success sequence.
    ops+=[0x48000014]
    failure=len(ops)
    ops+=[0x3860002b,0x38000001,0x44000002,0x60000000]
    for i in range(failure):
        if ops[i] in (eq,ne):
            ops[i]+=4*(failure-i)
    return words(*ops)

KEY_ENTRY=1280
KEY_MODES=("key","ascii","utf8")
KEY_MESSAGES={"key":"S184 build key is a string",
          "ascii":"S184 ASCII ProductBuildVersion OK",
          "utf8":"S184 UTF8 ProductBuildVersion OK"}

def key_calls(entries,mode):
    need(len(entries)==183 and mode in KEY_MODES,"Unexpected key test.")
    def slot(name,lazy):
        record=(name.encode("ascii"),2,lazy)
        need(entries.count(record)==1,"Missing or changed CF import: "+name)
        return 2*PAGE+4*entries.index(record)
    def call(name):
        return [0x81800000+slot(name,1),0x7d8903a6,0x4e800421]
    type_call=call("_CFStringGetTypeID")
    object_call=call("_CFGetTypeID")
    convert=call("_CFStringGetCString")
    variable=slot("__kCFSystemVersionBuildVersionKey",0)
    eq=0x41820000
    ne=0x40820000
    # 128-byte stack frame, ID and object at +64 and +68.
    ops=[0x9421ff80]+type_call+[0x2c030000,eq,0x90610040]
    # Dereference the imported variable once. Reject a null object.
    ops+=[0x80c00000+variable,0x80660000,0x2c030000,eq,0x90610044]
    ops+=object_call+[0x80c10040,0x7c033000,ne]
    if mode!="key":
        # Fill the compared region with 0xff so a partial write fails.
        ops+=[0x38e0ffff]+[0x90e10050+i*4 for i in range(5)]
        # CFStringGetCString(key, sp+80, 32, encoding)
        ops+=[0x80610044,0x38810050,0x38a00020]
        if mode=="ascii":
            ops+=[0x38c00600]
        else:
            ops+=[0x3cc00800,0x60c60100]
        ops+=convert+[0x706300ff,eq]
        # Compare five aligned big-endian words including the terminator.
        for i,w in enumerate(struct.unpack(">5I","ProductBuildVersion\0".encode("ascii"))):
            ops+=[0x3c600000+(w>>16),0x60630000+(w&65535),
                  0x80c10050+i*4,0x7c033000,ne]
    ops+=[0x48000014]
    failure=len(ops)
    ops+=[0x3860002b,0x38000001,0x44000002,0x60000000]
    for i in range(failure):
        if ops[i] in (eq,ne):
            ops[i]+=4*(failure-i)
    return words(*ops)

VALUE_MODES=("dict","lookup","build")
VALUE_MESSAGES={"dict":"S185 version dictionary OK","lookup":"S185 build value is a string",
          "build":"S185 build conversion OK"}

XML_MODES=("xml","parse","round")
XML_MESSAGES={"xml":"S191 XML data OK","parse":"S191 parsed dictionary OK",
              "round":"S191 round trip OK"}

FILE_MODES=("url","read","file")
PLIST="/System/Library/CoreServices/SystemVersion.plist".encode("ascii")
FILE_MESSAGES={"url":"S192 file URL OK","read":"S192 file data OK",
               "file":"S192 file build OK"}

DATA_MODES=("type","bytes","file")
DATA_MESSAGES={"type":"S193 CFData type OK","bytes":"S193 G4 bytes matched",
               "file":"S193 bytes and build OK"}

ARG_MODES=("root","count","strings")
ARG_PATH="/s194/args.plist".encode("ascii")
ARG_MESSAGES={"root":"S194 array count 2 OK","count":"S194 ProgramArguments 3 OK",
              "strings":"S194 three UTF8 strings OK"}
# The first element provides a CFString lookup key without new imports.
# The second is a dictionary. No code executes the strings in the array.
ARG_XML=('<?xml version="1.0" encoding="UTF-8"?>\n'
         '<plist version="1.0"><array><string>ProgramArguments</string>'
         '<dict><key>ProgramArguments</key><array><string>/sample</string>'
         '<string>--label</string><string>caf&#233;42</string>'
         '</array></dict></array></plist>\n').encode("ascii")
EXPECTED_ARGS=("/sample".encode("ascii"),"--label".encode("ascii"),
               u"caf\u00e942".encode("utf-8"))

FIELD_MODES=("load","keep","interval")
FIELD_PATH="/s195/fields.plist".encode("ascii")
FIELD_MESSAGES={"load":"S195 RunAtLoad true OK","keep":"S195 KeepAlive false OK",
                "interval":"S195 StartInterval 300 OK"}
# Only a data sample. The first three elements provide CFString lookup keys.
FIELD_XML=('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<plist version="1.0"><array><string>RunAtLoad</string>'
           '<string>KeepAlive</string><string>StartInterval</string>'
           '<dict><key>StartInterval</key><integer>300</integer>'
           '<key>RunAtLoad</key><true/><key>KeepAlive</key><false/>'
           '</dict></array></plist>\n').encode("ascii")

WALK_MODES=("visits","pairs","values")
WALK_PATH="/s196/fields.plist".encode("ascii")
WALK_MESSAGES={"visits":"S196 callbacks 3 OK","pairs":"S196 key value pairs OK",
               "values":"S196 all three settings OK"}

JOB_MODES=("root","label","argv")
JOB_PATH="/s197/job.plist".encode("ascii")
JOB_MESSAGES={"root":"S197 two job pairs OK","label":"S197 label and count OK",
              "argv":"S197 label and arguments OK"}
# Inert sample only. No wrapper array or extra string keys.
JOB_XML=('<?xml version="1.0" encoding="UTF-8"?>\n'
         '<plist version="1.0"><dict>'
         '<key>ProgramArguments</key><array><string>/sample</string>'
         '<string>--label</string><string>caf&#233;42</string></array>'
         '<key>Label</key><string>org.sahara.test</string>'
         '</dict></plist>\n').encode("ascii")
JOB_TEXT=tuple(x.encode("ascii") for x in ("Label","org.sahara.test","ProgramArguments"))

COMBINED_MODES=("keys","settings","combined")
COMBINED_PATH="/s198/job.plist".encode("ascii")
COMBINED_MESSAGES={"keys":"S198 five job pairs OK","settings":"S198 true false 300 OK",
                   "combined":"S198 all five fields OK"}
COMBINED_KEYS=tuple(k.encode("ascii") for k in
                    ("Label","ProgramArguments","RunAtLoad","KeepAlive","StartInterval"))
# This sample stays outside service folders and is only read as data.
COMBINED_XML=('<?xml version="1.0" encoding="UTF-8"?>\n'
              '<plist version="1.0"><dict>'
              '<key>KeepAlive</key><false/>'
              '<key>ProgramArguments</key><array><string>/sample</string>'
              '<string>--label</string><string>caf&#233;42</string></array>'
              '<key>StartInterval</key><integer>300</integer>'
              '<key>Label</key><string>org.sahara.test</string>'
              '<key>RunAtLoad</key><true/>'
              '</dict></plist>\n').encode("ascii")

CYCLE_MODES=("encode","reparse","round")
CYCLE_PATH="/s199/job.plist".encode("ascii")
CYCLE_MESSAGES={"encode":"S199 job XML OK","reparse":"S199 five pairs reparsed OK",
                "round":"S199 five fields round trip OK"}

LD_MODES=("dict","string","lookup")
LD_PATH="/s200/job.plist".encode("ascii")
LD_MESSAGES={"dict":"S200 empty dictionary OK","string":"S200 label string OK",
             "lookup":"S200 Label lookup OK"}
LD_NAMES=tuple(("_launch_data_"+n).encode("ascii") for n in (
    "alloc","get_type","dict_get_count","new_string","dict_insert",
    "dict_lookup","get_string","free"))

ARRAY_MODES=("emptyarray","first","three")
ARRAY_PATH="/s201/job.plist".encode("ascii")
ARRAY_MESSAGES={"emptyarray":"S201 empty array OK","first":"S201 first argument OK",
                "three":"S201 three arguments OK"}
ARRAY_NAMES=tuple(("_launch_data_"+n).encode("ascii") for n in (
    "alloc","get_type","array_get_count","new_string","array_set_index",
    "array_get_index","get_string","free"))

PAIR_MODES=("nested","argslabel","labelargs")
PAIR_PATH="/s202/job.plist".encode("ascii")
PAIR_MESSAGES={"nested":"S202 nested arguments OK","argslabel":"S202 arguments then label OK",
               "labelargs":"S202 label then arguments OK"}
PAIR_NAMES=ARRAY_NAMES+tuple(n for n in LD_NAMES if n not in ARRAY_NAMES)

SCALAR_MODES=("run","flags","settings")
SCALAR_PATH="/s203/job.plist".encode("ascii")
SCALAR_MESSAGES={"run":"S203 RunAtLoad true OK","flags":"S203 true and false OK",
                 "settings":"S203 true false 300 OK"}
SCALAR_NAMES=tuple(("_launch_data_"+n).encode("ascii") for n in (
    "alloc","get_type","dict_get_count","dict_insert","dict_lookup",
    "new_bool","get_bool","new_integer","get_integer","free"))

WHOLE_MODES=("trio","quartet","complete")
WHOLE_PATH="/s204/job.plist".encode("ascii")
WHOLE_MESSAGES={"trio":"S204 three fields OK","quartet":"S204 four fields OK",
                "complete":"S204 all five fields OK"}
WHOLE_NAMES=PAIR_NAMES+tuple(n for n in SCALAR_NAMES if n not in PAIR_NAMES)

COPY_MODES=("clone","compare","survivor")
COPY_PATH="/s205/job.plist".encode("ascii")
COPY_MESSAGES={"clone":"S205 copy count OK","compare":"S205 copied fields OK",
               "survivor":"S205 copy after free OK"}
COPY_NAMES=WHOLE_NAMES+("_launch_data_copy".encode("ascii"),)

EDIT_MODES=("number","flag","nestededit")
EDIT_PATH="/s206/job.plist".encode("ascii")
EDIT_MESSAGES={"number":"S206 interval edit OK","flag":"S206 flag and interval OK",
               "nestededit":"S206 nested edit isolated OK"}

ITER_MODES=("visits","pairs","after")
ITER_PATH="/s207/job.plist".encode("ascii")
ITER_MESSAGES={"visits":"S207 five callbacks OK","pairs":"S207 five pairs OK",
               "after":"S207 walk after free OK"}
ITER_NAMES=COPY_NAMES+("_launch_data_dict_iterate".encode("ascii"),)

REMOVE_MODES=("drop","remaining","restore")
REMOVE_PATH="/s208/job.plist".encode("ascii")
REMOVE_MESSAGES={"drop":"S208 field removed OK","remaining":"S208 four pairs OK",
                 "restore":"S208 field restored OK"}
REMOVE_NAMES=ITER_NAMES+("_launch_data_dict_remove".encode("ascii"),)

def launch_entries(entries,functions=LD_NAMES):
    # Keep the original 183 symbols. Add only local data operations
    # not already present in the verified launchctl import set.
    names=dict((name,provider) for name,provider,lazy in entries)
    need(len(entries)==len(names)==183,"Bad source symbol set.")
    out=list(entries)
    need(functions in (LD_NAMES,ARRAY_NAMES,PAIR_NAMES,SCALAR_NAMES,WHOLE_NAMES,COPY_NAMES,ITER_NAMES,REMOVE_NAMES),"Unknown launch data calls.")
    for name in functions:
        if name in names:
            need(names[name]==6,"Unexpected launch data provider.")
        else:
            out.append((name,6,1))
    out.sort()
    return out

def walk_callback(capacity=3):
    # Capture r3 and r4 in ABI order, with r5 as context. CoreFoundation
    # supplies key/value and launch_data supplies value/key. No calls.
    # The context consists of a count and space for capacity borrowed pairs.
    body=[0x80c50000]  # lwz r6,0(r5)
    for i in range(capacity):
        body+=[0x2c060000+i,0x40820018,  # cmpwi r6,i / bne next case
               0x90650004+8*i,0x90850008+8*i,
               0x38c00001+i,0x90c50000,0x4e800020]
    # Excess calls saturate at capacity + 1 without storing another pair.
    return body+[0x38c00001+capacity,0x90c50000,0x4e800020]

def version_calls(entries,mode,xml=False,disk=False,size=None,args=False,fields=False,walk=False,job=False,combined=False,cycle=False,bridge=False,array_data=False):
    path=PLIST
    callback=[]
    scalar=bridge and mode in SCALAR_MODES
    editing=array_data and mode in EDIT_MODES
    removing=array_data and mode in REMOVE_MODES
    iterating=removing or (array_data and mode in ITER_MODES)
    copying=iterating or editing or (array_data and mode in COPY_MODES)
    whole=copying or (array_data and mode in WHOLE_MODES)
    pair=whole or (array_data and mode in PAIR_MODES)
    # A second text page holds the combined code and constants. Keep
    # all earlier binaries at their original single-page layout.
    text_size=2*PAGE if whole else PAGE
    data_base=PAGE+text_size
    msg_off=text_size-192 if editing else (text_size-256 if whole else SLOT_MESSAGE)
    if array_data:
        need(not (bridge or cycle or combined or job or walk or fields or args or xml or disk)
             and size is None and (pair or mode in ARRAY_MODES),"Invalid argument array probe.")
        path=WHOLE_PATH if whole else (PAIR_PATH if pair else ARRAY_PATH)
        if copying: path=COPY_PATH
        if editing: path=EDIT_PATH
        if iterating: path=ITER_PATH
        if removing: path=REMOVE_PATH
        size=len(COMBINED_XML)
        disk=True
        experiment=mode
        phase="keys"
        mode="dict"
    elif bridge:
        need(not (cycle or combined or job or walk or fields or args or xml or disk)
             and size is None and (scalar or mode in LD_MODES),"Invalid launch data probe.")
        path=SCALAR_PATH if scalar else LD_PATH
        size=len(COMBINED_XML)
        disk=True
        experiment=mode
        phase="keys"
        mode="dict"
    elif cycle:
        need(not (combined or job or walk or fields or args or xml or disk)
             and size is None and mode in CYCLE_MODES,"Invalid job XML test.")
        path=CYCLE_PATH
        size=len(COMBINED_XML)
        disk=True
        phase={"encode":"xml","reparse":"keys","round":"combined"}[mode]
        mode="dict"
    elif combined:
        need(not (job or walk or fields or args or xml or disk) and size is None and mode in COMBINED_MODES,
             "Invalid combined job test.")
        path=COMBINED_PATH
        size=len(COMBINED_XML)
        disk=True
        phase=mode
        mode="dict"
    elif job:
        need(not (walk or fields or args or xml or disk) and size is None and mode in JOB_MODES,
             "Invalid job dictionary test.")
        path=JOB_PATH
        size=len(JOB_XML)
        disk=True
        phase=mode
        mode="dict"
    elif walk:
        need(not (fields or args or xml or disk) and size is None and mode in WALK_MODES,
             "Invalid dictionary walk.")
        path=WALK_PATH
        size=len(FIELD_XML)
        disk=True
        phase=mode
        mode="dict"
    elif fields or args:
        need(not (fields and args) and not xml and not disk and size is None,
             "Conflicting array groups.")
        need(mode in (FIELD_MODES if fields else ARG_MODES),"Invalid array mode.")
        disk=True
        path=FIELD_PATH if fields else ARG_PATH
        size=len(FIELD_XML if fields else ARG_XML)
        phase=mode
        mode="dict"
    elif size is not None:
        need(not xml and not disk and mode in DATA_MODES and 0<size<=65536,
             "Unexpected CFData comparison.")
        disk=True
        phase=mode
        mode="build" if phase=="file" else "dict"
    elif disk:
        need(not xml and mode in FILE_MODES,"Unexpected file test.")
        phase=mode
        mode="build" if phase=="file" else "dict"
    if xml:
        need(mode in XML_MODES,"Unknown XML mode.")
        phase=mode
        mode="build" if phase=="round" else "dict"
    need((183<=len(entries)<=183+len(REMOVE_NAMES) if bridge or array_data else len(entries)==183) and mode in VALUE_MODES,"Unexpected version test.")
    def slot(name,lazy):
        record=(name.encode("ascii"),2,lazy)
        need(entries.count(record)==1,"Missing or changed CF import: "+name)
        return data_base+4*entries.index(record)
    def call(name):
        return [0x81800000+slot(name,1),0x7d8903a6,0x4e800421]
    copy=call("__CFCopySystemVersionDictionary")
    dictionary=call("_CFDictionaryGetTypeID")
    actual=call("_CFGetTypeID")
    lookup=call("_CFDictionaryGetValue")
    string=call("_CFStringGetTypeID")
    convert=call("_CFStringGetCString")
    release=call("_CFRelease")
    variable=slot("__kCFSystemVersionBuildVersionKey",0)
    eq,ne,lt,gt=0x41820000,0x40820000,0x41800000,0x41810000
    # PPC32. Stack +64 owns the dictionary. +68 holds the expected type.
    # +72 holds the borrowed value until conversion. +80..111 is the buffer.
    if disk:
        # Create a file URL from a fixed path in __const, excluding NUL.
        ops=[0x9421ff80,0x38600000,0x38800000+PAGE+msg_off+32,
             0x38a00000+len(path),0x38c00000]
        ops+=call("_CFURLCreateFromFileSystemRepresentation")+[0x2c030000,eq,0x90610040]
        if phase!="url":
            # NULL allocator, file URL, &data, NULL, NULL, &error.
            # +112 holds CFData, +116 parsed root, +120 SInt32 error.
            ops+=[0x38600000,0x90610070,0x90610078,0x80810040,
                  0x38a10070,0x38c00000,0x38e00000,0x39010078]
            ops+=call("_CFURLCreateDataAndPropertiesFromResource")
            ops+=[0x706300ff,eq,0x80610070,0x2c030000,eq,0x80610040]+release
            if size is not None:
                # Check CFData type while the object is still owned.
                ops+=call("_CFDataGetTypeID")+[0x2c030000,eq,0x90610044]
                ops+=[0x80610070]+actual+[0x80c10044,0x7c033000,ne]
            ops+=[0x80610070]+call("_CFDataGetLength")
            ops+=[0x2c030000,lt,eq,0x3cc00001,0x7c033000,gt]
            if size is not None and phase!="type":
                # Compare exact length before requesting a borrowed pointer.
                ops+=[0x3cc00000+(size>>16),0x60c60000+(size&65535),
                      0x7c033000,ne,0x9061004c,0x80610070]
                ops+=call("_CFDataGetBytePtr")+[0x2c030000,eq]
                # r3 = CF bytes, r4 = G4 bytes, r5 = positive remaining count.
                ops+=[0x38800000+data_base+1024,0x80a1004c]
                back=len(ops)
                ops+=[0x88c30000,0x88e40000,0x7c063800,ne,
                      0x38630001,0x38840001,0x38a5ffff,0x2c050000]
                ops+=[ne+((4*(back-len(ops)))&65535)]
            if phase in ("read","type","bytes"):
                ops+=[0x80610070,0x90610040]
            else:
                ops+=(call("_CFArrayGetTypeID") if (args or fields or walk) else dictionary)+[0x2c030000,eq,0x90610044]
                ops+=[0x38600000,0x80810070,0x38a00000,0x38c00000]
                ops+=call("_CFPropertyListCreateFromXMLData")
                ops+=[0x2c030000,eq,0x90610074,0x80610070]+release
                ops+=[0x80610074,0x90610040]+actual+[0x80c10044,0x7c033000,ne]
    else:
        ops=[0x9421ff80]+copy+[0x2c030000,eq,0x90610040]
        ops+=dictionary+[0x2c030000,eq,0x90610044,0x80610040]
        ops+=actual+[0x80c10044,0x7c033000,ne]
    if xml or cycle:
        # Cycle starts with the parsed private job. Its type ID stays at
        # +68 until the second parse has been checked. Reuse the XML
        # calls from 1.91, then walk only the newly parsed dictionary.
        if cycle:
            ops[0]=0x9421ff40
        # Original dictionary at +64. Serialize with default allocator.
        # Hold data at +112 until parsing completes. +116 holds the
        # parsed root. The XML never goes to disk or the terminal.
        ops+=[0x38600000,0x80810040]+call("_CFPropertyListCreateXMLData")
        ops+=[0x2c030000,eq,0x90610070,0x80610040]+release
        ops+=[0x80610070]+call("_CFDataGetLength")+[0x2c030000,lt,eq]
        if cycle:
            # Require a positive serialized length no larger than 64 KiB.
            ops+=[0x3cc00001,0x7c033000,gt]
        if phase=="xml":
            # Shared release below now owns the data object.
            ops+=[0x80610070,0x90610040]
        else:
            # NULL allocator, CFData, immutable, NULL error output.
            ops+=[0x38600000,0x80810070,0x38a00000,0x38c00000]
            ops+=call("_CFPropertyListCreateFromXMLData")
            ops+=[0x2c030000,eq,0x90610074,0x80610070]+release
            ops+=[0x80610074,0x90610040]+actual+[0x80c10044,0x7c033000,ne]
    if bridge or array_data or combined or (cycle and phase!="xml"):
        # Aligned frame. Root +64, count +68, borrowed pairs +72..111,
        # five named values +112..131, string type +132, current key +136,
        # cursor +140, UTF-8 +144..163, scalar or argument +164, type +168.
        ops[0]=0x9421ff40
        ops+=[0x38c00000]+[0x90c10000+i for i in range(68,132,4)]
        ops+=[0x80610040]
        callback_addr=len(ops)
        callback=walk_callback(5)
        ops+=[None,0x38a10044]+call("_CFDictionaryApplyFunction")
        ops+=[0x80610044,0x2c030005,ne]
        ops+=string+[0x2c030000,eq,0x90610084]
        def utf8(at):
            return ([0x38e0ffff]+[0x90e10090+i for i in range(0,20,4)]+
                    [0x80610000+at,0x38810090,0x38a00014,0x3cc00800,0x60c60100]+
                    convert+[0x706300ff,eq])
        def exact(text):
            raw=text+ZERO
            need(1<len(raw)<=20,"Bad UTF-8 size.")
            result=[]
            n=len(raw)&~3
            for i in range(0,n,4):
                w=struct.unpack(">I",raw[i:i+4])[0]
                result+=[0x80610090+i,0x3cc00000+(w>>16),0x60c60000+(w&65535),
                         0x7c033000,ne]
            for i in range(n,len(raw)):
                result+=[0x88c10090+i,0x2c060000+ord(raw[i:i+1]),ne]
            return result
        # Loop over five pairs. All pointers surviving calls are in the frame.
        ops+=[0x38c10048,0x90c1008c]
        loop=len(ops)
        ops+=[0x80c1008c,0x80660000,0x2c030000,eq,0x90610088]
        ops+=actual+[0x80c10084,0x7c033000,ne]
        ops+=[0x80610040,0x80810088]+lookup+[0x2c030000,eq]
        ops+=[0x80c1008c,0x80c60004,0x7c033000,ne]+utf8(136)
        # The five initials are unique. Check the full key including NUL,
        # reject duplicate visits and assign each borrowed value once.
        jumps=[]
        ops+=[0x88c10090]
        for i,text in enumerate(COMBINED_KEYS):
            at=112+4*i
            body=exact(text)+[0x80610000+at,0x2c030000,ne,0x80c1008c,
                              0x80660004,0x90610000+at]
            skip=ne+4*(len(body)+2) if i<4 else ne
            ops+=[0x2c060000+ord(text[:1]),skip]+body
            if i<4:
                jumps.append(len(ops))
                ops.append(None)
        for j in jumps:
            ops[j]=0x48000000+4*(len(ops)-j)
        ops+=[0x8061008c,0x38630008,0x9061008c,0x38c10070,0x7c033000]
        ops+=[ne+((4*(loop-len(ops)))&65535)]
        if bridge or array_data:
            functions=PAIR_NAMES if pair else (ARRAY_NAMES if array_data else (SCALAR_NAMES if scalar else LD_NAMES))
            if whole: functions=WHOLE_NAMES
            if copying: functions=REMOVE_NAMES if removing else (ITER_NAMES if iterating else COPY_NAMES)
            # +144..163 is the CF string buffer. +164 owns the dictionary,
            # +168 the string until insertion. +172..179 holds "Label".
            def ld(suffix):
                name=("_launch_data_"+suffix).encode("ascii")
                hits=[i for i,(sym,provider,lazy) in enumerate(entries)
                      if sym==name and provider==6]
                need(name in functions and len(hits)==1,"Missing launch data function.")
                return [0x81800000+data_base+4*hits[0],0x7d8903a6,0x4e800421]
        def settings_code(keys,count,prior_count):
            # +144 holds the dictionary. +148..159 hold borrowed values.
            # +164 is temporary number storage and +168 holds the type.
            ops=[]
            ops+=call("_CFBooleanGetTypeID")+[0x2c030000,eq,0x906100a8]
            for i in range(count):
                at=120+4*i
                if i==2:
                    ops+=call("_CFNumberGetTypeID")+[0x2c030000,eq,0x906100a8]
                ops+=[0x80610000+at]+actual+[0x80c100a8,0x7c033000,ne]
                if i<2:
                    ops+=[0x80610000+at]+call("_CFBooleanGetValue")
                    ops+=[0x706300ff,0x2c030000+(1-i),ne]+ld("new_bool")
                else:
                    ops+=[0x38e0ffff,0x90e100a4,0x80610080,0x38800003,0x38a100a4]
                    ops+=call("_CFNumberGetValue")+[0x706300ff,eq,0x808100a4,0x2c04012c,ne]
                    # Positive int64 on this PPC32 ABI has high word r3, low r4.
                    ops+=[0x38600000]+ld("new_integer")
                ops+=[0x2c030000,eq,0x90610094+4*i]
                ops+=[0x80610090,0x80810094+4*i,0x38a00000+keys[i]]+ld("dict_insert")
                ops+=[0x706300ff,eq,0x80610090]+ld("dict_get_count")+[0x2c030001+prior_count+i,ne]
            # Read in reverse order. A later insert must preserve earlier values.
            for i in range(count-1,-1,-1):
                ops+=[0x80610090,0x38800000+keys[i]]+ld("dict_lookup")
                ops+=[0x80c10094+4*i,0x7c033000,ne]+ld("get_type")
                ops+=[0x2c030000+(6 if i<2 else 4),ne,0x80610094+4*i]
                if i<2:
                    ops+=ld("get_bool")+[0x706300ff,0x2c030000+(1-i),ne]
                else:
                    ops+=ld("get_integer")+[0x2c030000,ne,0x2c04012c,ne]
            return ops
        if array_data:
            # +164 owns the array, +168 is the index, +172 the current
            # string, +176 the expected bytes. The CF array is at +116.
            count=3 if pair else {"emptyarray":0,"first":1,"three":3}[experiment]
            ops+=call("_CFArrayGetTypeID")+[0x2c030000,eq,0x906100a8]
            ops+=[0x80610074]+actual+[0x80c100a8,0x7c033000,ne]
            ops+=[0x80610074]+call("_CFArrayGetCount")+[0x2c030003,ne]
            ops+=[0x38600002]+ld("alloc")+[0x2c030000,eq,0x906100a4]
            ops+=ld("get_type")+[0x2c030002,ne]
            ops+=[0x806100a4]+ld("array_get_count")+[0x2c030000,ne]
            if count:
                ops+=[0x38600000,0x906100a8]
                fill=len(ops)
                ops+=[0x80610074,0x808100a8]+call("_CFArrayGetValueAtIndex")
                ops+=[0x2c030000,eq,0x906100ac]+actual+[0x80c10084,0x7c033000,ne]
                ops+=utf8(172)+[0x88c10097,0x2c060000,ne]
                ops+=[0x38610090]+ld("new_string")+[0x2c030000,eq,0x906100ac]
                ops+=[0x806100a4,0x808100ac,0x80a100a8]+ld("array_set_index")
                ops+=[0x706300ff,eq,0x806100a4]+ld("array_get_count")
                ops+=[0x80c100a8,0x38c60001,0x7c033000,ne,0x90c100a8,0x2c030000+count]
                ops+=[ne+((4*(fill-len(ops)))&65535)]
                if pair:
                    # +180 owns the job. +184 holds the label string.
                    # Keys and expected bytes are in read-only __const.
                    base=PAGE+msg_off
                    def match_bytes(length):
                        # r3 is the library string, r4 the reference. Advance
                        # both by one byte only after equality, through NUL.
                        return [0x38a00000+length,0x88c30000,0x88e40000,
                                0x7c063800,ne,0x38630001,0x38840001,
                                0x38a5ffff,0x2c050000,0x4082ffe0]
                    def insert(at,key,total):
                        return ([0x806100b4,0x80810000+at,0x38a00000+base+key]+ld("dict_insert")+
                                [0x706300ff,eq,0x806100b4]+ld("dict_get_count")+[0x2c030000+total,ne])
                    def retrieve(at,key,kind):
                        return ([0x806100b4,0x38800000+base+key]+ld("dict_lookup")+
                                [0x80c10000+at,0x7c033000,ne]+ld("get_type")+[0x2c030000+kind,ne])
                    ops+=[0x38600001]+ld("alloc")+[0x2c030000,eq,0x906100b4]
                    ops+=ld("get_type")+[0x2c030001,ne]
                    if experiment!="nested":
                        ops+=[0x80610070]+actual+[0x80c10084,0x7c033000,ne]
                        ops+=utf8(112)+[0x88c1009f,0x2c060000,ne]
                        ops+=[0x38610090]+ld("new_string")+[0x2c030000,eq,0x906100b8]
                    if whole or experiment=="labelargs":
                        ops+=insert(184,88,1)+insert(164,94,2)
                    else:
                        ops+=insert(164,94,1)
                        if experiment=="argslabel":
                            ops+=insert(184,88,2)
                    if whole:
                        # Reuse the completed CF walk's first pair slot to
                        # preserve the array while +164 holds the number.
                        ops+=[0x806100a4,0x90610048,0x806100b4,0x90610090]
                        keys=[base+i for i in (128,138,148)]
                        settings=3 if copying else {"trio":1,"quartet":2,"complete":3}[experiment]
                        ops+=settings_code(keys,settings,2)
                        if copying:
                            # Keep the three source identities before clearing
                            # the UTF-8 scratch buffer. The CF walk is over.
                            for i in range(3):
                                ops+=[0x80610094+4*i,0x9061004c+4*i]
                        ops+=[0x80610048,0x906100a4]
                # Read only after overwriting the shared conversion buffer.
                ops+=[0x38c00000]+[0x90c10090+i for i in range(0,20,4)]
                if pair:
                    if experiment!="nested":
                        ops+=retrieve(184,88,7)
                        ops+=[0x806100b8]+ld("get_string")+[0x2c030000,eq,0x38800000+base+112]
                        ops+=match_bytes(16)
                    ops+=retrieve(164,94,2)
                    ops+=[0x806100a4]+ld("array_get_count")+[0x2c030003,ne,0x38c00000]
                ops+=[0x90c100a8,0x38600000+PAGE+msg_off+64,0x906100b0]
                check=len(ops)
                ops+=[0x806100a4,0x808100a8]+ld("array_get_index")
                ops+=[0x2c030000,eq,0x906100ac]+ld("get_type")+[0x2c030007,ne]
                ops+=[0x806100ac]+ld("get_string")+[0x2c030000,eq,0x808100b0]
                # Compare through the NUL. Stop on the first different byte.
                if pair:
                    ops+=match_bytes(8)
                else:
                    for i in range(8):
                        ops+=[0x88c30000+i,0x88e40000+i,0x7c063800,ne]
                    ops+=[0x38840008]
                ops+=[0x908100b0,0x806100a8,0x38630001,0x906100a8,0x2c030000+count]
                ops+=[ne+((4*(check-len(ops)))&65535)]
            if copying:
                # +180 owns the original. +88 owns the copy. Check both
                # while live before dropping either root. All children
                # returned by lookup are borrowed from their own root.
                ops+=[0x806100b4]+ld("copy")+[0x2c030000,eq,0x80c100b4,
                                               0x7c033000,eq,0x90610058]
                def check_copy():
                    return ([0x80610058]+ld("get_type")+[0x2c030001,ne,0x80610058]+
                            ld("dict_get_count")+[0x2c030005,ne])
                ops+=check_copy()
                if experiment!="clone":
                    # +92..108 for the copied fields, +112..120 for array
                    # elements. No CF value is visited again after this.
                    specs=((88,184,7),(94,164,2),(128,76,6),(138,80,6),(148,84,4))
                    def fetch_field(i,again):
                        key,src,kind=specs[i]
                        dest=92+i*4
                        expected=dest if again else src
                        return ([0x80610058,0x38800000+base+key]+ld("dict_lookup")+
                                [0x2c030000,eq,0x80c10000+expected,0x7c033000,
                                 ne if again else eq,0x90610000+dest]+ld("get_type")+
                                [0x2c030000+kind,ne])
                    def check_children(again):
                        seq=[]
                        for i in range(5):
                            seq+=fetch_field(i,again)
                        seq+=[0x80610060]+ld("array_get_count")+[0x2c030003,ne]
                        for i in range(3):
                            dest=112+4*i
                            if not again:
                                seq+=[0x806100a4,0x38800000+i]+ld("array_get_index")
                                seq+=[0x2c030000,eq,0x90610000+dest]
                                if editing: seq+=[0x9061007c+4*i]
                            seq+=[0x80610060,0x38800000+i]+ld("array_get_index")
                            seq+=[0x2c030000,eq,0x80c10000+dest,0x7c033000,
                                  ne if again else eq,0x90610000+dest]
                            seq+=ld("get_type")+[0x2c030007,ne]
                        return seq
                    ops+=check_children(False)
                    if experiment in ("survivor","after"):
                        # From here on, use only the copied graph.
                        ops+=[0x806100b4]+ld("free")
                        ops+=check_copy()+check_children(True)
                    def read_values(interval,run,second):
                        seq=[]
                        for at,ref,n in ((92,112,16),(112,64,8),(116,second,8),(120,80,8)):
                            seq+=[0x80610000+at]+ld("get_string")
                            seq+=[0x2c030000,eq,0x38800000+base+ref]+match_bytes(n)
                        for at,bit in ((100,run),(104,0)):
                            seq+=[0x80610000+at]+ld("get_bool")+[0x706300ff,0x2c030000+bit,ne]
                        return seq+[0x8061006c]+ld("get_integer")+[0x2c030000,ne,0x2c040000+interval,ne]
                    ops+=read_values(300,1,72)
                    if removing:
                        # Remove RunAtLoad from the copy only. Discard its
                        # borrowed pointer before walking the surviving pairs.
                        def remove_field(expect):
                            return ([0x80610058,0x38800000+base+128]+ld("dict_remove")+
                                    [0x706300ff,0x2c030000+expect,ne,0x80610058]+
                                    ld("dict_get_count")+[0x2c030004,ne,0x80610058,0x38800000+base+128]+
                                    ld("dict_lookup")+[0x2c030000,ne])
                        ops+=remove_field(1)+[0x38600000,0x90610064]
                        if experiment!="drop":
                            ops+=remove_field(0)
                        # The original must still own its original true value.
                        ops+=[0x806100b4]+ld("dict_get_count")+[0x2c030005,ne]
                        ops+=[0x806100b4,0x38800000+base+128]+ld("dict_lookup")
                        ops+=[0x80c1004c,0x7c033000,ne]+ld("get_bool")+[0x706300ff,0x2c030001,ne]
                        if experiment=="restore":
                            ops+=[0x38600001]+ld("new_bool")
                            ops+=[0x2c030000,eq,0x90610064,0x80610058,0x80810064,0x38a00000+base+128]
                            ops+=ld("dict_insert")+[0x706300ff,eq]
                            ops+=check_copy()+check_children(True)+read_values(300,1,72)
                    if iterating:
                        # The copied children at +92..108 came from five
                        # checked lookups. Use +124..164 as a fresh bounded
                        # context after the last use of the original array.
                        ops+=[0x38c00000]+[0x90c10000+n for n in range(124,168,4)]
                        ops+=[0x80610058]
                        iter_addr=len(ops)
                        ops+=[None,0x38a1007c]+ld("dict_iterate")
                        visits=4 if removing and experiment!="restore" else 5
                        ops+=[0x8061007c,0x2c030000+visits,ne]
                        if experiment not in ("visits","drop"):
                            # +168 points at the current (value, key) pair.
                            # Match a live object by identity, compare every
                            # key byte through NUL, then consume that slot.
                            ops+=[0x38c10080,0x90c100a8]
                            top=len(ops)
                            ops+=[0x80c100a8,0x80660000,0x2c030000,eq]
                            exits=[]
                            for i,key in enumerate(COMBINED_KEYS):
                                slot=92+4*i
                                body=[0x80c100a8,0x80660004,0x2c030000,eq,
                                      0x38800000+base+specs[i][0]]
                                body+=match_bytes(len(key)+1)+[0x38c00000,0x90c10000+slot]
                                skip=ne+4*(len(body)+2) if i<4 else ne
                                ops+=[0x80c10000+slot,0x7c033000,skip]+body
                                if i<4:
                                    exits.append(len(ops))
                                    ops.append(None)
                            for j in exits:
                                ops[j]=0x48000000+4*(len(ops)-j)
                            ops+=[0x806100a8,0x38630008,0x906100a8,0x38c10080+8*visits,0x7c033000]
                            ops+=[ne+((4*(top-len(ops)))&65535)]
                    if editing:
                        # Change only the copy. On success the container owns
                        # the new child. Never use a displaced child again.
                        def replace_key(slot,key):
                            return ([0x2c030000,eq,0x90610000+slot,0x80610058,
                                     0x80810000+slot,0x38a00000+base+key]+
                                    ld("dict_insert")+[0x706300ff,eq])
                        ops+=[0x38600000,0x38800258]+ld("new_integer")+replace_key(108,148)
                        run=1
                        second=72
                        if experiment!="number":
                            run=0
                            ops+=[0x38600000]+ld("new_bool")+replace_key(100,128)
                        if experiment=="nestededit":
                            second=162
                            # Obtain the copied array again before writing it.
                            ops+=fetch_field(1,True)
                            ops+=[0x38600000+base+second]+ld("new_string")
                            ops+=[0x2c030000,eq,0x90610074,0x80610060,0x80810074,0x38a00001]
                            ops+=ld("array_set_index")+[0x706300ff,eq]
                        ops+=check_copy()+check_children(True)+read_values(600,run,second)
                        ops+=[0x80610058]+ld("free")
                        # Reuse the verification slots for the original. The
                        # three original arguments were saved at +124..132.
                        for i,src in enumerate((180,184,164,76,80,84,124,128,132)):
                            ops+=[0x80610000+src,0x90610058+4*i]
                        ops+=check_copy()+check_children(True)+read_values(300,1,72)
                if not editing:
                    ops+=[0x80610058]+ld("free")
                if experiment not in ("survivor","after"):
                    ops+=[0x806100b4]+ld("free")
            else:
                ops+=[0x806100b4 if pair else 0x806100a4]+ld("free")
        elif scalar:
            # The dictionary at +144 owns all inserted values. Keep their
            # borrowed addresses at +148..159 for lookup after the last insert.
            # +164 holds a signed 32-bit CF number and +168 the expected type.
            count={"run":1,"flags":2,"settings":3}[experiment]
            keys=[PAGE+msg_off+i for i in (64,74,84)]
            ops+=[0x38600001]+ld("alloc")+[0x2c030000,eq,0x90610090]
            ops+=ld("get_type")+[0x2c030001,ne]
            ops+=[0x80610090]+ld("dict_get_count")+[0x2c030000,ne]
            ops+=settings_code(keys,count,0)
            ops+=[0x80610090]+ld("free")
        elif bridge:
            if experiment in ("dict","lookup"):
                ops+=[0x38600001]+ld("alloc")+[0x2c030000,eq,0x906100a4]
                ops+=ld("get_type")+[0x2c030001,ne]
                ops+=[0x806100a4]+ld("dict_get_count")+[0x2c030000,ne]
            if experiment in ("string","lookup"):
                ops+=[0x80610070]+actual+[0x80c10084,0x7c033000,ne]
                ops+=utf8(112)+exact(JOB_TEXT[1])
                ops+=[0x38610090]+ld("new_string")+[0x2c030000,eq,0x906100a8]
                ops+=ld("get_type")+[0x2c030007,ne]
                # Clear the CF buffer. Read back the library's own copy.
                ops+=[0x38c00000]+[0x90c10090+i for i in range(0,20,4)]
                if experiment=="lookup":
                    ops+=[0x3cc04c61,0x60c66265,0x90c100ac,0x3cc06c00,0x90c100b0]
                    ops+=[0x806100a4,0x808100a8,0x38a100ac]+ld("dict_insert")
                    ops+=[0x706300ff,eq,0x806100a4]+ld("dict_get_count")+[0x2c030001,ne]
                    ops+=[0x806100a4,0x388100ac]+ld("dict_lookup")
                    ops+=[0x2c030000,eq,0x80c100a8,0x7c033000,ne]
                else:
                    ops+=[0x806100a8]
                ops+=ld("get_string")+[0x2c030000,eq]
                raw=JOB_TEXT[1]+ZERO
                for i,x in enumerate(struct.unpack(">%dB"%len(raw),raw)):
                    ops+=[0x88c30000+i,0x2c060000+x,ne]
            # Insertion transfers the value to the dictionary. Never free
            # the lookup result separately. The CF root is released below.
            ops+=[0x806100a8 if experiment=="string" else 0x806100a4]+ld("free")
        if phase!="keys":
            ops+=call("_CFBooleanGetTypeID")+[0x2c030000,eq,0x906100a8]
            for at in (120,124):
                ops+=[0x80610000+at]+actual+[0x80c100a8,0x7c033000,ne]
                ops+=[0x80610000+at]+call("_CFBooleanGetValue")+[0x706300ff,eq if at==120 else ne]
            ops+=call("_CFNumberGetTypeID")+[0x2c030000,eq,0x906100a8]
            ops+=[0x80610080]+actual+[0x80c100a8,0x7c033000,ne]
            ops+=[0x38e0ffff,0x90e100a4,0x80610080,0x38800003,0x38a100a4]
            ops+=call("_CFNumberGetValue")+[0x706300ff,eq,0x806100a4,0x2c03012c,ne]
        if phase=="combined":
            ops+=[0x80610070]+actual+[0x80c10084,0x7c033000,ne]
            ops+=utf8(112)+exact(JOB_TEXT[1])
            ops+=call("_CFArrayGetTypeID")+[0x2c030000,eq,0x906100a8]
            ops+=[0x80610074]+actual+[0x80c100a8,0x7c033000,ne]
            ops+=[0x80610074]+call("_CFArrayGetCount")+[0x2c030003,ne]
            for i,text in enumerate(EXPECTED_ARGS):
                ops+=[0x80610074,0x38800000+i]+call("_CFArrayGetValueAtIndex")
                ops+=[0x2c030000,eq,0x906100a4]+actual+[0x80c10084,0x7c033000,ne]
                ops+=utf8(164)+exact(text)
    elif job:
        # The file reader above already verified a dictionary root at +64.
        # The callback borrows two pairs at +72/+76 and +80/+84. The
        # third slot is scratch after the exact visit count is checked.
        ops+=[0x38c00000]+[0x90c10000+i for i in range(68,96,4)]
        ops+=[0x80610040]
        callback_addr=len(ops)
        callback=walk_callback()
        ops+=[None,0x38a10044]+call("_CFDictionaryApplyFunction")
        ops+=[0x80610044,0x2c030002,ne]
        ops+=string+[0x2c030000,eq,0x90610074]
        for start in (72,80):
            ops+=[0x80610000+start,0x2c030000,eq]
            if start==80:
                ops+=[0x80c10048,0x7c033000,eq]
            ops+=actual+[0x80c10074,0x7c033000,ne]
            ops+=[0x80610040,0x80810000+start]+lookup
            ops+=[0x2c030000,eq,0x80c10004+start,0x7c033000,ne]
        if phase!="root":
            # Put the string-valued pair first, regardless of callback order.
            swap=[0x80610048,0x8081004c,0x80a10050,0x80c10054,
                  0x90a10048,0x90c1004c,0x90610050,0x90810054]
            ops+=[0x8061004c]+actual+[0x80c10074,0x7c033000,eq+4*(1+len(swap))]+swap
            ops+=[0x8061004c]+actual+[0x80c10074,0x7c033000,ne]
            ops+=call("_CFArrayGetTypeID")+[0x2c030000,eq,0x90610078]
            ops+=[0x80610054]+actual+[0x80c10078,0x7c033000,ne]
            def exact(at,expected):
                # UTF-8 at +96..115. Require the NUL and every preceding byte.
                n=len(expected)+1
                need(1<n<=20,"Invalid job string size.")
                ins=[0x38e0ffff]+[0x90e10060+i for i in range(0,n,4)]
                ins+=[0x80610000+at,0x38810060,0x38a00000+n,0x3cc00800,0x60c60100]
                ins+=convert+[0x706300ff,eq]
                for i,x in enumerate(struct.unpack(">%dB"%n,expected+ZERO)):
                    ins+=[0x88c10060+i,0x2c060000+x,ne]
                return ins
            for place,text in zip((72,76,80),JOB_TEXT):
                ops+=exact(place,text)
            ops+=[0x80610054]+call("_CFArrayGetCount")+[0x2c030003,ne]
            if phase=="argv":
                for i,text in enumerate(EXPECTED_ARGS):
                    ops+=[0x80610054,0x38800000+i]+call("_CFArrayGetValueAtIndex")
                    ops+=[0x2c030000,eq,0x90610058]+actual+[0x80c10074,0x7c033000,ne]
                    ops+=exact(88,text)
    elif walk:
        # +64 owns the array. +68..92 is the callback context.
        # +96 number, +100/+104/+108 type IDs, +112 value, +116 dictionary.
        get=call("_CFArrayGetValueAtIndex")
        ops+=[0x80610040]+call("_CFArrayGetCount")+[0x2c030004,ne]
        ops+=dictionary+[0x2c030000,eq,0x90610070]
        ops+=[0x80610040,0x38800003]+get+[0x2c030000,eq,0x90610074]
        ops+=actual+[0x80c10070,0x7c033000,ne]
        ops+=[0x38c00000]+[0x90c10000+i for i in range(68,96,4)]
        ops+=[0x80610074]
        callback_addr=len(ops)
        callback=walk_callback()
        ops+=[None,0x38a10044]+call("_CFDictionaryApplyFunction")
        ops+=[0x80610044,0x2c030003,ne]
        if phase!="visits":
            ops+=string+[0x2c030000,eq,0x9061006c]
            for i in range(3):
                # Verify non-null and distinct keys, then check each delivered
                # value against a lookup using that exact key.
                ops+=[0x80610048+8*i,0x2c030000,eq]
                for j in range(i):
                    ops+=[0x80c10048+8*j,0x7c033000,eq]
                ops+=actual+[0x80c1006c,0x7c033000,ne]
                ops+=[0x80610074,0x80810048+8*i]+lookup
                ops+=[0x2c030000,eq,0x80c1004c+8*i,0x7c033000,ne]
        if phase=="values":
            ops+=call("_CFBooleanGetTypeID")+[0x2c030000,eq,0x90610064]
            ops+=call("_CFNumberGetTypeID")+[0x2c030000,eq,0x90610068]
            for i in range(3):
                # The three independent XML lookup keys are in a known order.
                ops+=[0x80610040,0x38800000+i]+get+[0x2c030000,eq,0x90610070]
                ops+=actual+[0x80c1006c,0x7c033000,ne]
                ops+=[0x80610074,0x80810070]+lookup+[0x2c030000,eq,0x90610070]
                # Require this value among the three results in any order.
                ops+=[0x80c1004c,0x7c033000,eq+28,0x80c10054,0x7c033000,eq+16,
                      0x80c1005c,0x7c033000,ne]
                ops+=actual+[0x80c10068 if i==2 else 0x80c10064,0x7c033000,ne]
                if i==2:
                    ops+=[0x38e0ffff,0x90e10060,0x80610070,0x38800003,0x38a10060]
                    ops+=call("_CFNumberGetValue")+[0x706300ff,eq,0x80610060,0x2c03012c,ne]
                else:
                    ops+=[0x80610070]+call("_CFBooleanGetValue")+[0x706300ff,eq if i==0 else ne]
    elif args or fields:
        # Stack +64 owns the root. +68 holds array type, +72 the key,
        # +76 the string type, +112 the lookup result, +116 the dictionary.
        count=call("_CFArrayGetCount")
        get=call("_CFArrayGetValueAtIndex")
        # Leopard Python 2.5 has list.index but lacks tuple.index.
        key_index=list(FIELD_MODES).index(phase) if fields else 0
        dict_index=3 if fields else 1
        ops+=[0x80610040]+count+[0x2c030001+dict_index,ne]
        if phase!="root":
            ops+=string+[0x2c030000,eq,0x9061004c]
            ops+=[0x80610040,0x38800000+key_index]+get+[0x2c030000,eq,0x90610048]
            ops+=actual+[0x80c1004c,0x7c033000,ne]
            ops+=dictionary+[0x2c030000,eq,0x90610070]
            ops+=[0x80610040,0x38800000+dict_index]+get+[0x2c030000,eq,0x90610074]
            ops+=actual+[0x80c10070,0x7c033000,ne]
            ops+=[0x80610074,0x80810048]+lookup+[0x2c030000,eq,0x90610070]
            if fields:
                number=phase=="interval"
                ops+=call("_CFNumberGetTypeID" if number else "_CFBooleanGetTypeID")
                ops+=[0x2c030000,eq,0x90610044,0x80610070]
            ops+=actual+[0x80c10044,0x7c033000,ne]
            if not fields:
                ops+=[0x80610070]+count+[0x2c030003,ne]
            elif number:
                # CFNumberGetValue(value, kCFNumberSInt32Type, &out).
                # Initialize the aligned 32-bit output at +80 to -1.
                ops+=[0x38e0ffff,0x90e10050,0x80610070,0x38800003,0x38a10050]
                ops+=call("_CFNumberGetValue")+[0x706300ff,eq,0x80610050,0x2c03012c,ne]
            else:
                # Check the Boolean return byte only, including an actual false.
                ops+=[0x80610070]+call("_CFBooleanGetValue")
                ops+=[0x706300ff,eq if phase=="load" else ne]
        if phase=="strings":
            for i,expected in enumerate(EXPECTED_ARGS):
                ops+=[0x80610070,0x38800000+i]+get+[0x2c030000,eq,0x90610048]
                ops+=actual+[0x80c1004c,0x7c033000,ne]
                # A seven-byte string and its NUL must fill exactly two words.
                need(len(expected)==7,"Unexpected UTF-8 length.")
                ops+=[0x38e0ffff,0x90e10050,0x90e10054]
                ops+=[0x80610048,0x38810050,0x38a00008,0x3cc00800,0x60c60100]
                ops+=convert+[0x706300ff,eq]
                for j,w in enumerate(struct.unpack(">2I",expected+ZERO)):
                    ops+=[0x80610050+4*j,0x3cc00000+(w>>16),0x60c60000+(w&65535),
                          0x7c033000,ne]
    if mode!="dict":
        ops+=[0x80c00000+variable,0x80860000,0x2c040000,eq,0x80610040]
        ops+=lookup+[0x2c030000,eq,0x90610048]
        ops+=string+[0x2c030000,eq,0x90610044,0x80610048]
        ops+=actual+[0x80c10044,0x7c033000,ne]
    if mode=="build":
        ops+=[0x38e0ffff]+[0x90e10050+i*4 for i in range(8)]
        ops+=[0x80610048,0x38810050,0x38a00020,0x3cc00800,0x60c60100]
        ops+=convert+[0x706300ff,eq]
    # No borrowed object is used after the root is released.
    ops+=[0x80610040]+release
    if mode=="build":
        # Require 1..31 printable bytes, followed by NUL within the buffer.
        ops+=[0x38810050,0x38a00000]
        loop=len(ops)
        ops+=[0x7cc428ae,0x2c060000,None,0x2c060021,lt,0x2c06007e,gt,
              0x2c05001f,eq,0x38a50001]
        ops+=[0x48000000+((4*(loop-len(ops)))&0x03fffffc)]
        ops[loop+2]=eq+4*(len(ops)-loop-2)
        ops+=[0x2c050000,eq,0x38c0000a,0x7cc429ae]
        # Prefix the retrieved value and replace the terminator with LF.
        for i,w in enumerate(struct.unpack(">2I",("S193 id " if size is not None else ("S192 id " if disk else ("S191 id " if xml else "S185 id "))).encode("ascii"))):
            ops+=[0x3c600000+(w>>16),0x60630000+(w&65535),0x90610048+4*i]
        ops+=[0x38600001,0x38810048,0x38a50009,0x90a10040,0x38000004,
              0x44000002,0x60000000,0x80c10040,0x7c033000,ne]
    ops+=[0x48000014+4*len(callback)]
    failure=len(ops)
    ops+=[0x3860002b,0x38000001,0x44000002,0x60000000]
    if callback:
        # The compact slot scan precedes the action by seven words.
        address=PAGE+KEY_ENTRY+28+4*len(ops)
        need(address<32768 and address%4==0,"Invalid callback location.")
        ops[callback_addr]=0x38800000+address
        if iterating:
            ops[iter_addr]=0x38800000+address
        ops+=callback
    for i in range(failure):
        if ops[i] in (eq,ne,lt,gt):
            ops[i]+=4*(failure-i)
    return words(*ops)

MODES=("type","steps")
MESSAGES={"type":"S186 dictionary type stable","steps":"S186 dictionary released"}
TRACE=tuple(("S186 > "+name+"\n").encode("ascii") for name in ("copy","type","object","release"))

def trace_calls(entries,mode):
    need(len(entries)==183 and mode in MODES,"Unexpected trace test.")
    def call(name):
        record=(name.encode("ascii"),2,1)
        need(entries.count(record)==1,"Missing or changed CF import: "+name)
        return [0x81800000+2*PAGE+4*entries.index(record),0x7d8903a6,0x4e800421]
    eq,ne=0x41820000,0x40820000
    def mark(i):
        address=PAGE+SLOT_MESSAGE+32+sum(len(line) for line in TRACE[:i])
        # Direct stdout write. Require a full line before making the call.
        return [0x38600001,0x38800000+address,0x38a00000+len(TRACE[i]),
                0x38000004,0x44000002,0x60000000,0x2c030000+len(TRACE[i]),ne]
    copy=call("__CFCopySystemVersionDictionary")
    dictionary=call("_CFDictionaryGetTypeID")
    actual=call("_CFGetTypeID")
    release=call("_CFRelease")
    ops=[0x9421ff80]
    if mode=="type":
        ops+=dictionary+[0x2c030000,eq,0x90610044]+dictionary+[0x80c10044,0x7c033000,ne]
    else:
        # Retain 1.85 B's call order and 128-byte frame. Store live values
        # above the outgoing parameter area before each diagnostic write.
        ops+=mark(0)+copy+[0x2c030000,eq,0x90610040]
        ops+=mark(1)+dictionary+[0x2c030000,eq,0x90610044]
        ops+=mark(2)+[0x80610040]+actual+[0x80c10044,0x7c033000,ne]
        ops+=mark(3)+[0x80610040]+release
    ops+=[0x48000014]
    failure=len(ops)
    ops+=[0x3860002b,0x38000001,0x44000002,0x60000000]
    for i in range(failure):
        if ops[i] in (eq,ne):ops[i]+=4*(failure-i)
    return words(*ops)

def old_value(key,versions):
    seen=[]
    records=source(key[2],versions)[2]
    for mode in VALUE_MODES:
        rel="s185/"+mode
        expected=slot_image(records,versions,mode,prior_value=True)
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.85 probe changed: "+mode)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

def old_trace(key,versions):
    seen=[]
    records=source(key[2],versions)[2]
    for mode in MODES:
        rel="s186/"+mode
        expected=slot_image(records,versions,mode)
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.86 probe changed: "+mode)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

def old_key(key,versions):
    seen=[]
    records=source(key[2],versions)[2]
    for mode in KEY_MODES:
        rel="s184/"+mode
        expected=slot_image(records,versions,mode,prior_key=True)
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.84 probe changed: "+mode)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

def old_boolean(key,versions):
    seen=[]
    records=source(key[2],versions)[2]
    for mode in PREV_MODES:
        rel="s183/"+mode
        expected=slot_image(records,versions,mode,previous=True)
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.83 probe changed: "+mode)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

def source(dev,versions):
    blob,st=checked("bin/launchctl",dev,dict(PINS)["bin/launchctl"])
    need(metadata(blob)==versions,"Library versions changed.")
    return groups(blob)

def old_slots(key,versions):
    seen=[]
    for (name,count),records in zip(SETS,source(key[2],versions)):
        rel="s182/"+name
        need(len(records)==count,"1.82 import group changed.")
        expected=slot_image(records,versions)
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.82 probe changed: "+name)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

CONTEXT=(
    (0x3b4c,0x7c0802a6),
    (0x3b50,0xbee1ffdc),
    (0x3b54,0x7c400026),
    (0x3b58,0x90010008),
    (0x3b5c,0x7c0042a6),
    (0x3b60,0x90410004),
    (0x3b64,0x9421ff60),
    (0x3b68,0x90010078),
    (0x3b6c,0x64008000),
    (0x3b70,0x7c0043a6),
    (0x3b74,0x38000000),
    (0x3b78,0x7c7d1b78),
    (0x3b7c,0x80630020),
    (0x3b80,0x7c9c2378),
    (0x3b84,0x7cbe2b78),
    (0x3b88,0x3b1d0024),
    (0x3b8c,0x981d0098),
    (0x3b90,0x7f83c000),
    (0x3b94,0x419e000c),
    (0x3b98,0x4800317d),
    (0x3b9c,0x931d0020),
    (0x3ba0,0x807d005c),
    (0x3ba4,0x2f830000),
    (0x3ba8,0x419e001c),
    (0x3bac,0x381d0060),
    (0x3bb0,0x7f830000),
    (0x3bb4,0x419e0010),
    (0x3bb8,0x4800315d),
    (0x3bbc,0x38000000),
    (0x3bc0,0x901d005c),
    (0x3bc4,0x2f9c0000),
    (0x3bc8,0x38400000),
    (0x3bcc,0x100004c4),
    (0x3bd0,0x38000050),
    (0x3bd4,0x9041003c),
    (0x3bd8,0x90410040),
    (0x3bdc,0x7c0101ce),
    (0x3be0,0x90410044),
    (0x3be4,0x90410048),
    (0x3be8,0x9041004c),
    (0x3bec,0x90410060),
    (0x3bf0,0x409e001c),
    (0x3bf4,0x4bfff605),
    (0x3bf8,0x7c641b78),
    (0x3bfc,0x7fa3eb78),
    (0x3ed8,0x7c7e1b78),
    (0x3edc,0x7f83e378),
    (0x3ee0,0x480ff945),
    (0x3ee4,0x2f9e0000),
    (0x3ee8,0x409efea8),
    (0x3eec,0x4bfffe70),
    (0x3ef0,0x81810078),
    (0x3ef4,0x7fa3eb78),
    (0x3ef8,0x7d8043a6),
    (0x3efc,0x382100a0),
    (0x3f00,0x80010008),
    (0x3f04,0x81610004),
    (0x3f08,0xbae1ffdc),
    (0x3f0c,0x7c0803a6),
    (0x3f10,0x7d708120),
    (0x3f14,0x4e800020),
)
ICU="libicucore.A.dylib"
ICU_SHA="2fb40460b649b386c3396e92548aee5490994f5d0a878927eb91fc15eb1b166d"
# Fixed offsets in the verified private thin 1.81 ICU image only.
# r1 is the new 160-byte frame at +0x3b68. r0 is zero until +0x3b74.
# r2 is set to zero at +0x3bc8. Keep li r0,80 and the comparison intact.
EDITS=((0x3b5c,0x7c0042a6,0x38000000), # li r0,0
       (0x3b6c,0x64008000,0x90010050), # stw r0,80(r1)
       (0x3b70,0x7c0043a6,0x90010054), # stw r0,84(r1)
       (0x3bcc,0x100004c4,0x90410058), # stw r2,88(r1)
       (0x3bdc,0x7c0101ce,0x9041005c), # stw r2,92(r1)
       (0x3ef8,0x7d8043a6,0x60000000)) # nop, no vector state to restore
def scalar_copy(data):
    need(digest(data)==ICU_SHA,"ICU differs from the 1.87 and 1.88 reports.")
    need(header(data,6,True)[0]==0 and data[:4]==words(0xfeedface),
         "Expected 1.81 thin PPC32 ICU.")
    for offset,expected in CONTEXT:
        need(data[offset:offset+4]==words(expected),"Locale context mismatch at 0x%x."%offset)
    parts=[]
    cursor=0
    for offset,expected,replacement in EDITS:
        need(cursor<=offset and offset%4==0 and data[offset:offset+4]==words(expected),
             "Unexpected original ICU word.")
        parts.extend([data[cursor:offset],words(replacement)])
        cursor=offset+4
    parts.append(data[cursor:])
    out="".encode("ascii").join(parts)
    need(len(out)==len(data),"ICU length changed.")
    cursor=0
    for offset,expected,replacement in EDITS:
        need(out[cursor:offset]==data[cursor:offset] and
             out[offset:offset+4]==words(replacement),"Unintended ICU difference.")
        cursor=offset+4
    need(out[cursor:]==data[cursor:],"Unintended ICU tail difference.")
    for offset in range(0x3b4c,0x3f18,4):
        w=struct.unpack_from(">I",out,offset)[0]
        need(w&0xfc1fffff not in (0x7c0042a6,0x7c0043a6) and w>>26!=4
             and w&0xfc0007ff not in (0x7c0000ce,0x7c0001ce),
             "Unexpected remaining Locale vector pattern.")
    return out

def old_icu(key):
    dev=key[2]
    path=ROOT+"/s189"
    st=os.lstat(path)
    need(stat.S_ISDIR(st.st_mode) and st.st_dev==dev and
         os.path.realpath(path)==path and not stat.S_IMODE(st.st_mode)&int("022",8)
         and sorted(os.listdir(path))==["c.sh",ICU],"Unexpected 1.89 directory.")
    old,_=checked("s181/"+ICU,dev,ICU_SHA)
    expected=scalar_copy(old)
    installed,info=checked("s189/"+ICU,dev,digest(expected))
    need(info.st_nlink==1 and installed==expected,"Unexpected private 1.89 ICU.")
    executable(path+"/"+ICU)
    return stamp(st),stamp(info),digest(installed)

def build_ref(dev):
    # Bounded optional XML hint. Never evaluate text from the spare.
    rel="System/Library/CoreServices/SystemVersion.plist"
    st,why=inspect_file(rel,dev)
    if st is None or not 0<st.st_size<=65536:
        return "?",None
    f,st=open_input(rel,dev,65536)
    try:
        data=f.read(st.st_size+1)
        stable(f,rel,st)
    finally:
        f.close()
    need(len(data)==st.st_size,"Build reference changed.")
    text=data.decode("ascii","replace")
    value="?"
    if ("<plist" in text and "</plist>" in text and "<!--" not in text
        and "<!ENTITY" not in text and "<![CDATA[" not in text and
        text.count("ProductBuildVersion")==1):
        match=re.search(r"<key>ProductBuildVersion</key>\s*<string>([A-Za-z0-9._-]{1,31})</string>",text)
        if match:value=str(match.group(1))
    return value,(stamp(st),digest(data),data)

def controls(key,versions):
    ref=build_ref(key[2])
    need(ref[0]!="?","G4 XML build reference unavailable. Keep the spare on the G4.")
    return (prior(key,versions),old_copies(key),old_slots(key,versions),
            old_boolean(key,versions),old_key(key,versions),old_value(key,versions),
            old_trace(key,versions),old_xml(key,versions),old_files(key,versions),old_data(key,versions,ref[1][2]),old_args(key,versions),old_fields(key,versions),old_walk(key,versions),old_job(key,versions),old_combined(key,versions),old_cycle(key,versions),old_launch(key,versions),old_array(key,versions),old_pair(key,versions),old_scalar(key,versions),old_whole(key,versions),old_copy(key,versions),old_edit(key,versions),old_iter(key,versions),old_icu(key),ref)

def reference(value):
    need(value=="?" or re.match(r"^[A-Za-z0-9._-]{1,31}\Z",value),"Invalid build hint.")
    return (("build.txt",(value+"\n").encode("ascii")),)

def xml_images(key,versions):
    records=source(key[2],versions)[2]
    return tuple((name,slot_image(records,versions,name,xml=True)) for name in XML_MODES)

def old_xml(key,versions):
    seen=[]
    for name,expected in xml_images(key,versions):
        rel="s191/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.91 probe changed: "+name)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

def file_images(key,versions):
    records=source(key[2],versions)[2]
    return tuple((name,slot_image(records,versions,name,disk=True)) for name in FILE_MODES)

def old_files(key,versions):
    seen=[]
    for name,expected in file_images(key,versions):
        rel="s192/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.92 program changed: "+name)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

def data_images(key,versions,sample):
    records=source(key[2],versions)[2]
    return tuple((name,slot_image(records,versions,name,sample=sample)) for name in DATA_MODES)

def old_data(key,versions,sample):
    seen=[]
    for name,expected in data_images(key,versions,sample):
        rel="s193/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.93 program changed: "+name)
        executable(ROOT+"/"+rel)
        seen.append(stamp(st))
    return seen

def arg_images(key,versions):
    records=source(key[2],versions)[2]
    return (("args.plist",ARG_XML),)+tuple(
        (name,slot_image(records,versions,name,args=True)) for name in ARG_MODES)

def old_args(key,versions):
    seen=[]
    for name,expected in arg_images(key,versions):
        rel="s194/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.94 input changed: "+name)
        if name in ARG_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def field_images(key,versions):
    records=source(key[2],versions)[2]
    return (("fields.plist",FIELD_XML),)+tuple(
        (name,slot_image(records,versions,name,fields=True)) for name in FIELD_MODES)

def old_fields(key,versions):
    seen=[]
    for name,expected in field_images(key,versions):
        rel="s195/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.95 input changed: "+name)
        if name in FIELD_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def walk_images(key,versions):
    records=source(key[2],versions)[2]
    return (("fields.plist",FIELD_XML),)+tuple(
        (name,slot_image(records,versions,name,walk=True)) for name in WALK_MODES)

def old_walk(key,versions):
    seen=[]
    for name,expected in walk_images(key,versions):
        rel="s196/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.96 input changed: "+name)
        if name in WALK_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def job_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",JOB_XML),)+tuple(
        (name,slot_image(records,versions,name,job=True)) for name in JOB_MODES)

def old_job(key,versions):
    seen=[]
    for name,expected in job_images(key,versions):
        rel="s197/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.97 input changed: "+name)
        if name in JOB_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def combined_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,combined=True)) for name in COMBINED_MODES)

def old_combined(key,versions):
    seen=[]
    for name,expected in combined_images(key,versions):
        rel="s198/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.98 input changed: "+name)
        if name in COMBINED_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def cycle_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,cycle=True)) for name in CYCLE_MODES)

def old_cycle(key,versions):
    seen=[]
    for name,expected in cycle_images(key,versions):
        rel="s199/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"1.99 input changed: "+name)
        if name in CYCLE_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def launch_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,bridge=True)) for name in LD_MODES)

def old_launch(key,versions):
    seen=[]
    for name,expected in launch_images(key,versions):
        rel="s200/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"2.00 input changed: "+name)
        if name in LD_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def array_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,array_data=True)) for name in ARRAY_MODES)

def old_array(key,versions):
    seen=[]
    for name,expected in array_images(key,versions):
        rel="s201/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"2.01 input changed: "+name)
        if name in ARRAY_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def pair_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,array_data=True)) for name in PAIR_MODES)

def old_pair(key,versions):
    seen=[]
    for name,expected in pair_images(key,versions):
        rel="s202/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"2.02 input changed: "+name)
        if name in PAIR_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def scalar_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,bridge=True)) for name in SCALAR_MODES)

def old_scalar(key,versions):
    seen=[]
    for name,expected in scalar_images(key,versions):
        rel="s203/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"2.03 input changed: "+name)
        if name in SCALAR_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def whole_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,array_data=True)) for name in WHOLE_MODES)

def old_whole(key,versions):
    seen=[]
    for name,expected in whole_images(key,versions):
        rel="s204/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"2.04 input changed: "+name)
        if name in WHOLE_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def copy_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,array_data=True)) for name in COPY_MODES)

def old_copy(key,versions):
    seen=[]
    for name,expected in copy_images(key,versions):
        rel="s205/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"2.05 input changed: "+name)
        if name in COPY_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def edit_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,array_data=True)) for name in EDIT_MODES)

def old_edit(key,versions):
    seen=[]
    for name,expected in edit_images(key,versions):
        rel="s206/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"2.06 input changed: "+name)
        if name in EDIT_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def iter_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,array_data=True)) for name in ITER_MODES)

def old_iter(key,versions):
    seen=[]
    for name,expected in iter_images(key,versions):
        rel="s207/"+name
        data,st=checked(rel,key[2],digest(expected))
        need(st.st_nlink==1 and data==expected,"2.07 input changed: "+name)
        if name in ITER_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable sample.")
        seen.append(stamp(st))
    return seen

def remove_images(key,versions):
    records=source(key[2],versions)[2]
    return (("job.plist",COMBINED_XML),)+tuple(
        (name,slot_image(records,versions,name,array_data=True)) for name in REMOVE_MODES)

def location(key):
    st=os.lstat(ROOT+"/s208")
    need(st.st_dev==key[2] and stat.S_ISDIR(st.st_mode) and
         os.path.realpath(ROOT+"/s208")==ROOT+"/s208" and
         not stat.S_IMODE(st.st_mode)&int("022",8),"Unsafe /s208 directory.")
    return st.st_dev,st.st_ino

def check_folder(key,files):
    stamps=[]
    here=location(key)
    need(sorted(os.listdir(ROOT+"/s208"))==sorted([n for n,b in files]),
         "Unexpected or incomplete /s208. Nothing will be replaced.")
    for name,blob in files:
        rel="s208/"+name
        content,st=checked(rel,key[2],digest(blob))
        need(content==blob and st.st_nlink==1 and not stat.S_IMODE(st.st_mode)&int("7022",8),
             "Invalid installed file: "+name)
        if name in REMOVE_MODES:
            executable(ROOT+"/"+rel)
        else:
            need(not stat.S_IMODE(st.st_mode)&int("111",8),"Unexpected executable bit.")
        stamps.append(stamp(st))
    need(location(key)==here,"Test folder changed.")
    return (here,stamps)

def init_record(image):
    # Read only. Restrict the check to one PPC32 initializer pointer
    # in the verified file. The target must fall within __TEXT,__text.
    b=header(image,2,True)[2]
    pos=28
    records=[]
    code=[]
    for i in range(struct.unpack_from(">I",b,16)[0]):
        cmd,n=struct.unpack_from(">II",b,pos)
        if cmd==1:
            need(n>=56,"Truncated segment.")
            vm,mem,fo,fs,mp,ip,count=struct.unpack_from(">7I",b,pos+24)
            need(n==56+68*count and fo+fs<=len(b),"Bad section bounds.")
            for j in range(count):
                q=pos+56+68*j
                name,seg,addr,size,off,align,rel,nrel,flags,a,z=struct.unpack_from(">16s16s9I",b,q)
                if (name,seg)==(field("__text"),field("__TEXT")):
                    need(ip&4 and addr==vm+off-fo and fo<=off and off+size<=fo+fs,
                         "Bad text section.")
                    code.append((addr,addr+size))
                if flags&255==9:
                    need(name==field("__mod_init_func") and seg==field("__DATA") and
                         size==4 and off%4==0 and addr==vm+off-fo and fo<=off and off+4<=fo+fs,
                         "Unexpected initializer section.")
                    records.append(struct.unpack_from(">I",b,off)[0])
        pos+=n
    need(len(records)==1 and len(code)==1 and records[0]%4==0 and
         code[0][0]<=records[0] and records[0]+4<=code[0][1],"Unexpected initializer target.")
    return records[0]

# No installation, boot switch or recovery command in this version.
PINS+=(("s208/c.sh",WRAPPER),)
ABSENT+=("sbin/Sahara-210-saved-supervisor","sbin/Sahara-210-staging",
         "sbin/launchd.s210","s210")
BUILD="9L31b"
ICU209="3bb20f11cd677c6eb51e937c44715524cf31c1d4b4cbf6bbf7d9ba33a55fa9b7"
NC="/usr/lib/libncurses.5.4.dylib"
ICONV="/usr/lib/libiconv.2.dylib"
PROGRAMS=(("sbin/launchd.original",10,(BSM,GCC,SYSTEM),4),
          ("bin/launchctl",10,CTL,13),
          ("bin/sh",10,(NC,ICONV,SYSTEM,GCC),5),
          ("bin/bash",0,(NC,ICONV,SYSTEM),5))

# The complete original is hash-checked before this build-specific decoder.
# Positions are PPC32 virtual addresses. __TEXT starts at 0x1000.
ABSENT+=("sbin/lctl.210","sbin/Sahara-212-saved-supervisor","sbin/Sahara-212-staging",
         "sbin/launchd.s212","sbin/lctl.212","s212","s213","s215","s216")
WINDOWS=(
    (30800, 30876, '532321fb57e9570fea0273b54258820a2313062150f14f8f50c3253a49811070'),
    (31632, 31640, '2923e3d522bc1982f410eab24b5c97a98197cc480521866e815b40c22b84d11d'),
    (88912, 88984, '3f8727b13d6d37848cdbd1f93f07b93d46c9b69a2b0ccb9332e2464b1e254eaa'),
    (87560, 87608, 'a815aa3117e86681c43a397d0692806d20ab970056b997c2c940a401c79159be'),
    (88604, 88620, 'cbe8d637fffa89215eb0cd474cde40b2b20059ee9433bc1a32baa37ea2283ec0'),
    (87176, 87320, 'a52b6531a21682d1709d8562ee7c1a97977deee8443879a7ab293a034b11187b'),
)

def startup_words(image):
    need(len(image)==152656,"Bad argument image size.")
    for lo,hi,sha in WINDOWS:
        need(digest(image[lo-4096:hi-4096])==sha,"Changed bootstrap call site.")
    def word(pc):
        return struct.unpack_from(">I",image,pc-4096)[0]
    def address(hi,lo,reg):
        need(word(hi)>>16==(15<<10)|(reg<<5) and
             word(lo)>>16==(14<<10)|(reg<<5)|reg,"Unexpected address construction.")
        return ((word(hi)&65535)<<16)+struct.unpack_from(">h",image,lo-4094)[0]
    def string(pos,expected):
        need(4096<=pos<=4096+len(image)-len(expected)-1,"String out of bounds.")
        raw=image[pos-4096:pos-4096+len(expected)+1]
        need(raw==expected.encode("ascii")+ZERO,"Unexpected bootstrap constant.")
        return raw[:-1].decode("ascii")
    session=string(address(0x15b70,0x15b74,7),"System")
    option=string(address(0x154ac,0x154b0,10),"-s")
    values={2:string(address(0x154b8,0x154d0,2),"/bin/launchctl"),
            9:string(address(0x154c4,0x154d4,9),"bootstrap"),
            11:string(address(0x154c8,0x154d8,11),"-S"),
            8:session,10:option,0:None}
    slots={}
    for pc in (0x154bc,0x154c0,0x154e4,0x154ec,0x154f0,0x154f4):
        w=word(pc)
        reg=(w>>21)&31
        offset=w&65535
        need(w>>26==36 and (w>>16)&31==1 and offset not in slots and reg in values,
             "Unexpected argument store.")
        slots[offset]=values[reg]
    need(sorted(slots)==[56,60,64,68,72,76] and slots[76] is None,
         "Unexpected argument layout.")
    return tuple(slots[k] for k in (56,60,64,68,72))

def argument_report(image):
    words=startup_words(image)
    need(words==("/bin/launchctl","bootstrap","-S","System","-s"),
         "Unexpected argument order.")
    return ("S390 Static model for PID 1 with -s, argc=5\n"+
            "S390 original argv = "+" ".join(words)+"\n"+
            "S390 2.12 observed /sbin/lctl.212 bootstrap -S System -s.")


def inspect_original(data):
    subtype,paths,image,requests=header(data,2,True)
    need(subtype==10 and paths==[LOADER,BSM,GCC,SYSTEM],"Unexpected launchd header.")
    need(len(image)==152656 and struct.unpack_from(">5I",image,0x4c8)==(5,176,1,40,0x1b58),
         "Unexpected launchd entry record.")
    need(init_record(data)==0x103e8,"Unexpected launchd initializer.")
    off,strings,size,ext,und,count=tables(image)
    need(count-und==212,"Unexpected launchd import count.")
    for word in ("/bin/launchctl","SingleUser"):
        need(word.encode("ascii")+ZERO in image,"Missing launchd constant "+word)
    return "launchd PPC32 entry 0x1b58, initializer 0x103e8, 212 imports.\n"+argument_report(image)

def dependencies(requests,program):
    # Interpret only the absolute regular and re-export records observed
    # on this spare. A library name never supplies a path to open.
    if program:
        need([p for c,p in requests if c==14]==[LOADER.encode("ascii")],
             "Unexpected dynamic loader.")
    names=[]
    for cmd,raw in requests:
        if cmd==14 and program:
            continue
        need(cmd in (12,0x8000001f),"Unsupported library request.")
        name=str(raw.decode("ascii"))
        need(name not in names,"Repeated library request.")
        names.append(name)
    return names

def closure(graph,direct):
    todo=list(direct)
    seen=set()
    while todo:
        name=todo.pop()
        if name in seen:
            continue
        need(name in graph,"Unaccounted library "+name)
        seen.add(name)
        todo.extend(graph[name])
    return sorted(seen)

def library_map(dev):
    # Check the exact private images used by the later child probes.
    # This is a static comparison, without predicting dyld's environment.
    rows=[]
    graph={}
    for path,rel,sub,h in LIBS:
        leaf=path.rsplit("/",1)[1]
        if sub==10:
            blob,st=checked(rel,dev,dict(PINS)[rel])
            rel="s181/"+leaf
            h=digest(candidate(blob))
        if leaf==ICU:
            rel="s189/"+ICU
            h=ICU209
        for prefix in ("s189/","s181/","s79/","SaharaCompat07/patched/"):
            if prefix+leaf==rel:
                break
            absent(prefix+leaf)
        image,st=checked(rel,dev,h)
        kind,unused,thin,requests=header(image,6,True)
        need(kind==0,"Unexpected PPC32 library subtype for "+rel)
        need(path not in graph,"Duplicate library name.")
        graph[path]=dependencies(requests,False)
        rows.append((path,rel,stamp(st),h))
    return graph,rows

try:
    step=xrange
except NameError:
    step=range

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

def trace(regions,roots,sites=None,edges=None,follow_calls=True,cut=False,graph=None):
    # A branch may leave one code section and enter another in the same file.
    from array import array
    seen={}
    for name,base,code in regions:
        seen[base]=array("B",[0])*(len(code)//4)
    todo=list(roots)
    def push(source,dest,kind):
        if graph is not None:
            graph.setdefault(source,[]).append((dest,kind))
        todo.append(dest)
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
                push(pc,dest & 0xffffffff,"call" if w&1 else "branch")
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
            push(pc,pc+8,"syscall")
        push(pc,pc+4,"next")
    return (total,tuple(hits),outside,indirect)

SECTION_NAMES=("__text","__StaticInit","__textcoal_nt","__textcoal")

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

def program_map(blob,regions,string_output=None):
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
    if string_output is not None:
        string_output.extend(strings)
    return entry,stubs,command_rows(strings,arrays,regions)

def command_rows(strings,arrays,regions):
    # Locate the verified remove/bootstrap/list triple first. Search only
    # adjacent 12-byte rows, in either direction, for the help command.
    def text_at(ptr):
        for base,values in strings:
            off=ptr-base
            if 0<=off<len(values):
                end=values.find(ZERO,off)
                if end>off:
                    return values[off:end]
        return None
    def row(data,i):
        if i<0 or i+12>len(data):
            return None
        label,pc,desc=struct.unpack_from(">III",data,i)
        if pc%4 or not locate(regions,pc):
            return None
        name=text_at(label)
        if not name or len(name)>128:
            return None
        return name,pc,text_at(desc)
    anchors=[]
    for base,data in arrays:
        for i in step(12,len(data)-23,4):
            mid=row(data,i)
            if not mid or mid[0]!="bootstrap".encode("ascii") or mid[2]!="Bootstrap launchd".encode("ascii"):
                continue
            prev=row(data,i-12)
            nxt=row(data,i+12)
            if prev and nxt and prev[0]=="remove".encode("ascii") and nxt[0]=="list".encode("ascii"):
                anchors.append((data,i,mid[1]))
    need(len(anchors)==1,"Expected one anchored bootstrap command row.")
    data,i,boot=anchors[0]
    help_rows=[]
    for delta in (-12,12):
        for n in step(1,257):
            item=row(data,i+n*delta)
            if not item:
                break
            if item[0]=="help".encode("ascii"):
                need(item[2] is not None,"Missing help description.")
                help_rows.append(item[1])
    need(len(help_rows)==1 and help_rows[0]!=boot,"No unique separate help handler in the command table.")
    return help_rows[0],boot

def ctl_paths(blob):
    regions,initial=sections(blob,2)
    entry,stubs,handlers=program_map(blob,regions)
    need(not initial and len(stubs)==169,"Unexpected launchctl initializer or stub count.")
    lines=["S390 Direct branches only. Pattern order vxor/lvx/stvx/other-op4."]
    for label,pc in (("entry",entry),("help",handlers[0]),("bootstrap",handlers[1])):
        edges=set()
        sites=set()
        count,hits,outside,indirect=trace(regions,[pc],sites,edges)
        if label=="entry":
            need((count,hits,outside,indirect)==(380,(0,0,0,0),29,1),"Entry differs from 1.77.")
        if label=="bootstrap":
            need((count,hits,outside,indirect)==(3496,(1,0,1,0),354,1),"Bootstrap differs from 1.77.")
        names=set(stubs[x] for x in edges if x in stubs)
        lines.append("S390 %s at 0x%x words=%d hits=%d/%d/%d/%d outside=%d indirect=%d stubs=%d"%
                     ((label,pc,count)+hits+(outside,indirect,len(names))))
        for addr in sorted(sites):
            name,base,code=locate(regions,addr)
            lines.append("  %s %s 0x%x word 0x%08x"%
                         (label,name,addr,struct.unpack_from(">I",code,addr-base)[0]))
        if label=="help":
            known=sorted(k.decode("ascii") for k in names)
            lines.append("  help imports via direct stubs = "+(", ".join(known) or "none"))
            if sum(hits):
                lines.append("S390 REVIEW. Vector pattern on a modeled help path.")
    lines.append("S390 Indirect calls and library code remain untested.")
    return lines

def ctl_review(blob):
    sub,paths,image,requests=header(blob,2,True)
    need(sub==10 and image[8:12]==words(10),"Expected the original launchctl slice.")
    # Fingerprint a possible generic PowerPC slice in memory only.
    model=image[:8]+words(0)+image[12:]
    need(header(model,2,True)==(0,paths,model,requests) and
         model[:11]==image[:11] and model[11:12]!=image[11:12] and
         model[12:]==image[12:] and imports(model)==groups(blob)[2],
         "Unexpected difference in launchctl model.")
    return ["S390 launchctl PPC32 slice bytes=%d SHA256 %s"%(len(image),digest(image)),
            "S390 subtype 0 model SHA256 "+digest(model),
            "S390 Only byte 11 differs. All 183 imports match. No code changed.",
            "The 2.14 copy has an invalid signature. No target program runs here."]+ctl_paths(blob)


CTL214="d3280b2787c1228c6fa0e7ca039dabe9c1aa278d6c9af0a4963a0a15246edc5d"
SH214="2b83983b42af56ea4a1098e442a966fc7bef00da8cba8705ba061c509c1d8f41"

def read214(dev,blob):
    path=ROOT+"/s214"
    st=os.lstat(path)
    need(stat.S_ISDIR(st.st_mode) and st.st_dev==dev and os.path.realpath(path)==path
         and not stat.S_IMODE(st.st_mode)&int("022",8) and
         sorted(os.listdir(path))==["c.sh","launchctl"],"Unexpected /s214 folder.")
    copy,cs=checked("s214/launchctl",dev,CTL214)
    wrapper,ws=checked("s214/c.sh",dev,SH214)
    need(cs.st_nlink==1 and ws.st_nlink==1 and stat.S_IMODE(cs.st_mode)==int("755",8)
         and stat.S_IMODE(ws.st_mode)==int("644",8),"Changed /s214 links or modes.")
    image=header(blob,2,True)[2]
    need(copy==image[:8]+words(0)+image[12:],"Mismatch between 2.14 and original helper.")
    return (stamp(st),stamp(cs),stamp(ws))

def paths_from(graph,start,block=(),skip_calls=False):
    # Breadth first over the same over-approximation as trace().
    from collections import deque
    pending=deque([start])
    parent={start:None}
    while pending:
        pc=pending.popleft()
        if pc in block:
            continue
        for dest,kind in graph.get(pc,()):
            if (skip_calls and kind=="call") or dest in parent:
                continue
            parent[dest]=(pc,kind)
            pending.append(dest)
    return parent

def route(parent,end):
    need(end in parent,"No route to the requested site.")
    result=[]
    while parent[end] is not None:
        pc,kind=parent[end]
        result.append((pc,end,kind))
        end=pc
    result.reverse()
    return result

def instruction(regions,pc):
    loc=locate(regions,pc)
    need(loc is not None and pc%4==0 and pc+4<=loc[1]+len(loc[2]),
         "Invalid required code address 0x%x."%pc)
    name,base,code=loc
    return struct.unpack_from(">I",code,pc-base)[0]

def branch_info(regions,stubs,root,first,second):
    graph={}
    sites=set()
    trace(regions,[root],sites=sites,graph=graph)
    need(sites==set([first,second]) and instruction(regions,first)==0x100004c4
         and instruction(regions,second)==0x7c00e1ce,"Vector pair differs from 2.13.")
    parent=paths_from(graph,root)
    local=paths_from(graph,root,skip_calls=True)
    cut=paths_from(graph,root,block=(first,second))
    lines=["S390 Static bootstrap graph. Addresses are PPC32 virtual addresses.",
           "S390 stvx reachable with vxor blocked = "+("yes" if second in cut else "no")]
    for end in (first,second):
        chain=route(parent,end)
        calls=[(x,y) for x,y,k in chain if k=="call"]
        lines.append("S390 0x%x without following calls=%s. Shortest modeled route has %d edges, %d linked transfers."%
                     (end,("yes" if end in local else "no"),len(chain),len(calls)))
        for x,y in calls:
            lines.append("  linked 0x%x -> 0x%x"%(x,y))
        lines.append("  Last branch decisions on this route")
        decisions=[(x,y,k) for x,y,k in chain if k!="next" or instruction(regions,x)>>26==16]
        for x,y,k in decisions[-12:]:
            lines.append("    0x%x %08x %s 0x%x"%(x,instruction(regions,x),k,y))
    lines.append("S390 Direct transfers into and around the vector pair")
    for pc in sorted(graph):
        for dest,kind in graph[pc]:
            if kind in ("call","branch") and first-128<=dest<=second+64:
                lines.append("  0x%x %s 0x%x"%(pc,kind,dest))
    lines.append("S390 Selected stub edges. A route avoiding the pair is only a model.")
    for pc in sorted(graph):
        for dest,kind in graph[pc]:
            if dest in stubs:
                name=stubs[dest].decode("ascii")
                if name.startswith(("_exec","_posix_spawn","_fork","_vfork","_bootstrap_","_getopt","_launch_msg")):
                    lines.append("  0x%x %s site reachable with both sites blocked=%s"%
                                 (pc,name,("yes" if pc in cut else "no")))
    for label,start,stop in (("pair",first-128,second+132),("bootstrap entry",root,root+256)):
        lines.append("S390 %s context. Four-byte words with modeled direct targets."%label)
        for pc in step(start,stop,4):
            if not locate(regions,pc):
                continue
            details=[]
            for dest,kind in graph.get(pc,()):
                if kind in ("call","branch"):
                    details.append("%s 0x%x"%(kind,dest))
                    if dest in stubs:
                        details.append(stubs[dest].decode("ascii"))
            if pc not in parent:
                details.append("outside modeled route set")
            lines.append("  %08x %08x %s"%(pc,instruction(regions,pc)," ".join(details)))
    return lines

def route_report(blob):
    regions,initial=sections(blob,2)
    entry,stubs,(help_pc,boot)=program_map(blob,regions)
    need((entry,help_pc,boot)==(0x24d8,0x3b5c,0x8f5c),"Command roots differ from 2.13.")
    need(trace(regions,[help_pc])==(52,(0,0,0,0),4,0),"Unexpected help trace.")
    return branch_info(regions,stubs,boot,0x3eb8,0x3ed4)


def literal_at(strings,addr):
    hits=[]
    for base,buf in strings:
        index=addr-base
        if 0<=index<len(buf):
            end=buf.find(ZERO,index,index+257)
            need(index<end and all(32<=ord(buf[i:i+1])<=126 for i in step(index,end)),
                 "Unexpected constant at 0x%x."%addr)
            hits.append(buf[index:end].decode("ascii"))
    need(len(hits)==1,"Missing or overlapping string at 0x%x."%addr)
    return hits[0]

def pair_address(regions,hi,lo,reg):
    a=instruction(regions,hi)
    b=instruction(regions,lo)
    need(a>>16==((15<<10)|(reg<<5)) and b>>16==((14<<10)|(reg<<5)|reg),
         "Expected lis/addi at 0x%x and 0x%x."%(hi,lo))
    return (((a&65535)<<16)+((b&65535)^32768)-32768)&0xffffffff

def dispatch216(regions,strings,stubs):
    # These words come from the 2.15 G4 report. The file hash is checked
    # separately before interpreting this build-specific instruction sequence.
    pins=((0x8f78,0x3b800000),(0x8f88,0x3b400000),
          (0x8f90,0x2f830053),(0x8f94,0x419e0014),(0x8f98,0x2f830073),
          (0x8f9c,0x409e0010),(0x8fa0,0x3b400001),(0x8fa8,0x839b0000),
          (0x8fb4,0x7fa5eb78),(0x8fb8,0x480006b9),(0x8fbc,0x2f83ffff),
          (0x8fc0,0x409effd0),(0x8fcc,0x2f9c0000),(0x8fe4,0x409e0030),
          (0x9018,0x7f83e378),(0x9020,0x48000aa1),(0x9024,0x2f830000),
          (0x9028,0x409e0014),(0x902c,0x7f43d378),(0x9030,0x4bffeff5),
          (0x9034,0x38600000),(0x9038,0x48000184))
    for pc,w in pins:
        need(instruction(regions,pc)==w,"Different dispatch instruction at 0x%x."%pc)
    need(stubs.get(0x9670)=="_getopt$UNIX2003".encode("ascii") and
         stubs.get(0x9ac0)=="_strcasecmp".encode("ascii"),"Dispatch imports changed.")
    opt=pair_address(regions,0x8f68,0x8f84,29)
    cmpaddr=pair_address(regions,0x9014,0x901c,4)
    options=literal_at(strings,opt)
    compare=literal_at(strings,cmpaddr)
    lines=["S390 getopt at 0x%x = %s. Session comparison at 0x%x = %s."%
           (opt,options,cmpaddr,compare)]
    if "S:" not in options or "S::" in options or "s" not in options or "s:" in options:
        lines.append("S390 REVIEW. Option syntax differs. No session route selected.")
        return None,lines
    match=compare.lower()=="system"
    selected=0x8024 if match else 0x903c
    lines.append("S390 Assuming normal parsing of bootstrap -S System -s, r26=1.")
    lines.append("S390 System matches=%s. Selected route begins at 0x%x."%
                 ("yes" if match else "no",selected))
    return selected,lines

def session_graph(regions,stubs,start):
    graph={}
    sites=set()
    total,hits,outside,indirect=trace(regions,[start],sites=sites,graph=graph)
    parent=paths_from(graph,start)
    blocked=paths_from(graph,start,block=(0x3eb8,0x3ed4))
    lines=["S390 From 0x%x words=%d outside=%d indirect=%d vector sites=%s"%
           (start,total,outside,indirect,", ".join("0x%x"%i for i in sorted(sites)) or "none")]
    for pc in (0x8cc8,0x91b8,0x3eb8,0x3ed4,0x8094,0x8e90,0x661c,0x6648):
        if pc not in parent:
            lines.append("  0x%x absent from this graph."%pc)
            continue
        chain=route(parent,pc)
        links=["0x%x->0x%x"%(a,b) for a,b,k in chain if k=="call"]
        lines.append("  0x%x reached. Requires prior passage through a vector site=%s. Linked steps %s."%
                     (pc,"no" if pc in blocked else "yes",", ".join(links) or "none"))
        if pc in (0x8cc8,0x91b8,0x8e90,0x6648):
            branches=[(a,b) for a,b,k in chain if instruction(regions,a)>>26==16]
            lines.append("    Conditional route "+(", ".join("%x>%x"%(a,b) for a,b in branches) or "none"))
    return lines

def context_rows(regions,first,last):
    # Optional disassembly only. Leave holes visible and maintain offsets.
    need(first%4==0 and last%4==0 and first<last,"Bad context range.")
    rows=[]
    missing=[]
    for pc in step(first,last,32):
        fields=[]
        for x in step(pc,min(pc+32,last),4):
            loc=locate(regions,x)
            if loc is None or x+4>loc[1]+len(loc[2]):
                fields.append("--------")
                missing.append(x)
            else:
                fields.append("%08x"%instruction(regions,x))
        rows.append("  %08x  "%pc+" ".join(fields))
    if missing:
        rows.append("S390 Optional context outside code. First omitted 0x%x, words omitted %d."%
                    (missing[0],len(missing)))
    return rows

def before_fork(regions,stubs,graph):
    # Restrict this route to caller instructions, assuming calls return.
    # Analyze each callee separately. This is not a runtime trace.
    first=0x8024
    last=0x8094
    parent=paths_from(graph,first,skip_calls=True)
    if last not in parent:
        return ["S390 REVIEW. No direct caller route from 0x8024 to fork."]
    chain=route(parent,last)
    lines=["S390 Before fork at 0x8094. One shortest static caller path from 0x8024.",
           "S390 Calls assume return. Branch outcomes and indirect targets are unknown."]
    for pc,dest,kind in chain:
        w=instruction(regions,pc)
        if w>>26==16:
            lines.append("  branch 0x%x modeled next 0x%x"%(pc,dest))
        if w>>26==19 and w&1:
            lines.append("  indirect call at 0x%x"%pc)
        for address,edge in graph.get(pc,()):
            if edge!="call":
                continue
            prefix="  0x%x calls 0x%x"%(pc,address)
            if address in stubs:
                lines.append(prefix+" "+stubs[address].decode("ascii"))
                continue
            if locate(regions,address) is None:
                lines.append(prefix+" unresolved")
                continue
            sites=set()
            edges=set()
            size,hits,outside,indirect=trace(regions,[address],sites,edges)
            names=sorted(set(stubs[k].decode("ascii") for k in edges if k in stubs))
            lines.append(prefix+" words=%d indirect=%d external edges=%d"%(size,indirect,outside))
            lines.append("    modeled imports "+(", ".join(names) or "none"))
            lines.append("    vector sites "+(", ".join(["0x%x"%k for k in sorted(sites)]) or "none"))
    return lines


def exec_detail(regions,stubs,graph,strings,child,first,preserve=True):
    # Only one witness route. The old map drops all known values at calls.
    api="X"
    regs={}
    lines=[]
    if first:
        for dest,edge in graph.get(first,()):
            if edge=="call" and dest in stubs:
                api=stubs[dest].decode("ascii").split("$")[0][1:]
        chain=route(child,first)
        for pc,dest,kind in chain:
            w=instruction(regions,pc)
            old=regs.get(28)
            op=w>>26
            rt=(w>>21)&31
            ra=(w>>16)&31
            rb=(w>>11)&31
            imm=w&65535
            signed=(imm^32768)-32768
            if op in (14,15):
                base=0 if ra==0 else regs.get(ra)
                regs[rt]=None if base is None else (base+(signed<<(16 if op==15 else 0)))&0xffffffff
            elif op in (24,25):
                base=regs.get(rt)
                regs[ra]=None if base is None else base|(imm<<(16 if op==25 else 0))
            elif op==31 and (w&2047)==888 and rt==rb:
                regs[ra]=regs.get(rt)
            elif op in (10,11,36) or (op in (16,18) and not (w&1)):
                pass
            elif preserve and op==18 and w&1 and dest==pc+4 and any(
                    k=="call" and addr in stubs for addr,k in graph.get(pc,())):
                # Assume a returning direct stub call respects the PPC ABI.
                regs=dict((r,x) for r,x in regs.items() if 14<=r<=31)
            elif preserve and op in (32,34,40,42):
                regs[rt]=None
            elif preserve and op in (33,35,41,43):
                regs[rt]=regs[ra]=None
            elif preserve and op in (37,39,45):
                regs[ra]=None
            elif preserve and op in (38,44):
                pass
            else:
                regs.clear()
            if preserve and (old!=regs.get(28) or (old is not None and
                    (w==0x7f83e378 or (op==18 and w&1)))):
                value=regs.get(28)
                lines.append("S390 pc=%08x word=%08x r28=%s"%(pc,w,
                            "X" if value is None else "%08x"%value))
        lines.append("S390 Shortest caller path tail through exec. PC and instruction word")
        for pc in [item[0] for item in chain[-52:]]+[first]:
            lines.append("  %08x %08x"%(pc,instruction(regions,pc)))
    def classify(addr):
        if addr is None:return "X"
        if addr==0:return "nil"
        for base,buf in strings:
            if base<=addr<base+len(buf):
                for tag,value in [("login","-sh"),("sh","/bin/sh"),("bash","/bin/bash")]:
                    if buf.startswith(value.encode("ascii")+ZERO,addr-base):return tag
        return "other"
    def has_return(block):
        for pc in paths_from(graph,0x3e98,block=block,skip_calls=True):
            if pc not in block and locate(regions,pc) is not None and instruction(regions,pc)==0x4e800020:
                return True
        return False
    ret="Y" if has_return((0x3eb8,0x3ed4)) else ("N" if has_return(()) else "X")
    tags=[classify(regs.get(i)) for i in (3,4,5)]
    lines.append("S390 DETAIL "+" ".join([api]+tags+[ret]))
    lines.append("S390 Single route register estimates r3 r4 r5. Last flag tests for a plain return from 3e98 avoiding both sites. X unresolved.")
    return lines

def shell_chain(regions,stubs,graph,strings,child,first):
    # Walk backward over the last 46 instructions on the observed build.
    # Each instruction after lis must have exactly one reachable predecessor
    # on the fork child caller graph. Unknown indirect edges stay unmodeled.
    def fail(reason):
        return ["S390 Chain unresolved. "+reason,"S390 CHAIN X"]
    start=0x8dd8
    if first!=0x8e90 or start not in child or first not in child:
        return fail("Different exec site or no setup.")
    incoming={}
    for pc in child:
        if pc in (0x8094,0x8194):
            continue
        for addr,kind in graph.get(pc,()):
            if kind!="call" and start<addr<=first:
                incoming.setdefault(addr,set()).add(pc)
    for pc in range(start+4,first+1,4):
        if incoming.get(pc)!=set([pc-4]):
            return fail("Missing or alternate entry at %08x."%pc)
    # Replay only this suffix with empty incoming registers. The normal
    # map is computed separately over the original full shortest path.
    suffix=paths_from(graph,start,block=(first,),skip_calls=True)
    if first not in suffix or len(route(suffix,first))!=(first-start)//4:
        return fail("Unexpected path length.")
    calls=[]
    for pc in range(start,first+1,4):
        if locate(regions,pc) is None:
            return fail("Missing text.")
        for dest,kind in graph.get(pc,()):
            if kind=="call":
                if dest not in stubs:
                    return fail("Unresolved call.")
                calls.append(stubs[dest].decode("ascii").split("$")[0])
    if calls!=["_setenv"]+["_fwrite"]*6+["_fflush","_execl"]:
        return fail("Different call sequence.")
    replay=exec_detail(regions,stubs,graph,strings,suffix,first)
    if not any(line.startswith("S390 DETAIL execl sh login nil ") for line in replay):
        return fail("Arguments did not resolve from the local setup.")
    return ["S390 Single-entry suffix 8dd8 through 8e90 in the caller model.",
            "S390 Local replay gives execl /bin/sh -sh NULL. Returning stubs assumed.",
            "S390 CHAIN Y"]

def return_sites(regions,graph):
    # Remove one instruction at a time and look for any remaining plain blr.
    # Drop call edges. Fall-through edges assume each call can return.
    start=0x3e98
    nodes=paths_from(graph,start,skip_calls=True)
    returns=set()
    vectors=set()
    for pc in nodes:
        if locate(regions,pc) is None:
            continue
        word=instruction(regions,pc)
        if word==0x4e800020:
            returns.add(pc)
        if pattern(word) is not None:
            vectors.add(pc)
    lines=["S390 3e98 caller model. Plain returns=%d recognized vector sites=%d."%
           (len(returns),len(vectors))]
    if not returns:
        return lines+["S390 PATHS XXX"]
    def surviving(cut):
        live=paths_from(graph,start,block=cut,skip_calls=True)
        return sorted((returns-set(cut)).intersection(live))
    flags=""
    for pc in (0x3eb8,0x3ed4):
        left=surviving((pc,))
        flags+=("N" if left else "Y")
        lines.append("S390 Without 0x%x, reachable plain returns=%d."%(pc,len(left)))
    left=surviving(vectors)
    flags+=("Y" if left else "N")
    if left:
        lines.append("S390 First return by address avoiding recognized vectors 0x%x."%left[0])
    lines.append("S390 PATHS "+flags)
    return lines

def shell_bridge(regions,stubs,graph,strings=()):
    # Independent caller paths. Do not cross a call edge or infer a
    # successful exec from a stub reference. The failed exec may return.
    lines=["S390 BRIDGE. Static PPC32 caller routes. Callees assumed to return."]
    def describe(parent,start,end,name):
        chain=route(parent,end)
        branches=indirect=0
        vectors=[]
        rows=[]
        for pc in [r[0] for r in chain]+[end]:
            w=instruction(regions,pc)
            if pattern(w) is not None:
                vectors.append("0x%x"%pc)
            if w>>26==16:
                branches+=1
            if w>>26==19 and (w>>1)&1023 in (16,528) and w&1:
                indirect+=1
                rows.append("  0x%x indirect call"%pc)
            for addr,edge in graph.get(pc,()):
                if edge=="call":
                    symbol="internal" if locate(regions,addr) is not None else "unknown"
                    if addr in stubs:
                        symbol=stubs[addr].decode("ascii")
                    rows.append("  0x%x calls 0x%x %s"%(pc,addr,symbol))
        lines.append("S390 %s 0x%x to 0x%x. Shortest path %d edges, conditional branches=%d, indirect calls=%d."%
                     (name,start,end,len(chain),branches,indirect))
        lines.append("  vector sites on caller path "+(", ".join(vectors) or "none"))
        lines.extend(rows[:48])
        if len(rows)>48:
            lines.append("  %d more calls omitted."%(len(rows)-48))
    child=paths_from(graph,0x8128,block=(0x8094,0x8194),skip_calls=True)
    candidates=set()
    for pc in child:
        if pc in (0x8094,0x8194):
            continue
        for addr,edge in graph.get(pc,()):
            if edge=="call" and addr in stubs:
                symbol=stubs[addr].decode("ascii").split("$")[0]
                if symbol in ("_execl","_execle","_execlp","_execv","_execve","_execvp","_execvP"):
                    candidates.add(pc)
    lines.append("S390 Fork child direct exec call sites=%d. Fork and success continuation blocked."%len(candidates))
    if not candidates:
        lines.append("S390 REVIEW. No direct exec stub found from 0x8128.")
    for pc in sorted(candidates)[:6]:
        describe(child,0x8128,pc,"fork child")
    if len(candidates)>6:
        lines.append("S390 REVIEW. Showing first six sites only.")
    cont=paths_from(graph,0x8194,block=(0x8094,0x8128),skip_calls=True)
    if 0x8cc8 in cont and (0x3e98,"call") in graph.get(0x8cc8,()):
        describe(cont,0x8194,0x8cc8,"zero exit")
    else:
        lines.append("S390 REVIEW. No caller route from 0x8194 to the 0x8cc8 call to 0x3e98.")
    # In addition to the shortest paths, ask whether any caller route
    # avoids recognized vector instructions. Calls still assume return.
    vector=set(pc for pc in graph if locate(regions,pc) is not None and
               pattern(instruction(regions,pc)) is not None)
    def avoids(start,end,block):
        if start in vector or end in vector:
            return "N"
        cut=vector.union(set(block))
        return "Y" if end in paths_from(graph,start,block=cut,skip_calls=True) else "N"
    first=0
    scalar="X"
    if candidates:
        first=min(candidates)
        scalar=avoids(0x8128,first,(0x8094,0x8194))
    zero="X"
    if 0x8cc8 in cont and (0x3e98,"call") in graph.get(0x8cc8,()):
        zero=avoids(0x8194,0x8cc8,(0x8094,0x8128))
    pair="X"
    if 0x3ed4 in paths_from(graph,0x3e98,skip_calls=True):
        pair="Y" if 0x3ed4 not in paths_from(graph,0x3e98,block=(0x3eb8,),skip_calls=True) else "N"
    lines.append("S390 MAP %x %d %s %s %s"%(first,len(candidates),scalar,zero,pair))
    lines.append("S390 Map fields are first exec PC by address, count, caller paths without recognized vectors to exec and zero-exit call, then 3eb8 required before 3ed4. X means unresolved.")
    for item in exec_detail(regions,stubs,graph,strings,child,first,False):
        if item.startswith("S390 DETAIL "):
            lines.append(item.replace("S390 DETAIL ","S390 LEGACY "))
    lines.extend(exec_detail(regions,stubs,graph,strings,child,first))
    lines.extend(return_sites(regions,graph))
    lines.extend(shell_chain(regions,stubs,graph,strings,child,first))
    lines.append("S390 BRIDGE END. Actual branch outcomes and indirect targets are unknown.")
    return lines


def pair_plain(w):
    # Limited to common integer opcodes. Unknown means unresolved.
    op=w>>26
    if op in (7,8,10,11,12,13,14,15,20,21,23,24,25,26,27,28,29) or 32<=op<=47:
        return True
    return op==31 and ((w>>1)&1023) in (0,23,28,32,40,55,87,119,151,183,
                                       215,247,266,279,311,316,339,343,
                                       375,407,439,444,467,536,792,824,922,954)

def pair_report(regions,graph):
    start,end=0x3eb8,0x3ed4
    lines=["S390 PPC32 model only. Indirect entries may be absent."]
    if (instruction(regions,start)!=0x100004c4 or
        instruction(regions,end)!=0x7c00e1ce):
        return lines+["S390 Unexpected vector endpoints."]
    head=[instruction(regions,pc) for pc in range(0x3e98,start,4)]
    gap=[instruction(regions,pc) for pc in range(start+4,end,4)]
    straight=True
    for pc in range(start,end,4):
        if graph.get(pc)!=[(pc+4,"next")]:
            straight=False
    for pc,edges in graph.items():
        for dest,kind in edges:
            if start<dest<=end and (kind!="next" or dest!=pc+4):
                straight=False
    plain=all(pair_plain(w) for w in gap)
    flags=("Y" if straight else "X")+("Y" if plain else "X")
    lines.append("S390 vxor v0,v0,v0 at 3eb8. stvx v0,0,r28 at 3ed4.")
    lines.append("S390 Modeled fall-through and unique interior entry="+flags[0]+
                 " intervening integer words only="+flags[1])
    if flags=="YY":
        lines.append("S390 Local model stores 16 zeros at r28 rounded down to 16.")
    else:
        lines.append("S390 Local data flow unresolved. No inference about stored contents.")
    lines.append("S390 PAIR "+flags+" "+"".join("%08x"%x for x in head)+
                 " "+"".join("%08x"%x for x in gap))
    return lines

def pair_data(lines):
    import re
    rows=[x[10:] for x in lines if x.startswith("S390 PAIR ")]
    need(len(rows)==1 and re.match(r"^[YX]{2} [0-9a-f]{64} [0-9a-f]{48}\Z",rows[0]),
         "Missing, duplicate or invalid G4 pair record.")
    fields=rows[0].split()
    gap=fields[2]
    plain=all(pair_plain(int(gap[i:i+8],16)) for i in range(0,48,8))
    need((fields[0][1]=="Y")==plain,"Inconsistent pair classification.")
    # Independent byte reference for the two blocks and their union.
    for lo,hi in ((16,32),(32,48),(16,48)):
        fields.append("".join("00" if lo<=i<hi else "%02X"%(i+1) for i in range(64)))
    return ("\n".join(fields)+"\n").encode("ascii")


def return_audit(regions,graph):
    # Stay in the caller after the store. Calls may return, targets are excluded.
    start=0x3ed4
    returns=set()
    writers=set()
    extra=set()
    indirect=set()
    for pc in paths_from(graph,start,skip_calls=True):
        if locate(regions,pc) is None:
            continue
        w=instruction(regions,pc)
        if w==0x4e800020:
            returns.add(pc)
        elif (w&0xfc1fffff)==0x7c0043a6:
            writers.add(pc)
        elif w>>26==19 and ((w>>1)&1023) in (16,528):
            indirect.add(pc)
        elif pc!=start and pattern(w) is not None:
            extra.add(pc)
    avoid=returns.intersection(paths_from(graph,start,block=writers,skip_calls=True))
    groups=[returns,writers,avoid,extra,indirect]
    lines=["S390 Static caller after stvx. Calls assumed to return. No callee analysis."]
    for name,group in zip(("blr","mtVRSAVE","blr reachable without mtVRSAVE","extra recognized vector","other indirect transfer"),groups):
        lines.append("S390 %s count=%d first sites %s"%(name,len(group),
                     " ".join("0x%x"%pc for pc in sorted(group)[:12]) or "none"))
    lines.append("S390 Writes do not establish saved value restoration. Indirect edges may be absent.")
    lines.append("S390 ROUTES "+" ".join(str(len(g)) for g in groups))
    return lines

def route_data(lines):
    import re
    rows=[row[12:] for row in lines if row.startswith("S390 ROUTES ")]
    need(len(rows)==1 and re.match(r"^(?:0|[1-9][0-9]{0,3})(?: (?:0|[1-9][0-9]{0,3})){4}\Z",rows[0]),
         "Invalid return summary.")
    counts=list(map(int,rows[0].split()))
    need(counts[2]<=counts[0],"Inconsistent return counts.")
    return (rows[0]+"\n").encode("ascii")

def session_report(blob,progress=None):
    regions,initial=sections(blob,2)
    strings=[]
    entry,stubs,(help_pc,boot)=program_map(blob,regions,strings)
    bounds=["S390 Code %s 0x%x to 0x%x exclusive."%(name,base,base+len(code))
            for name,base,code in regions]
    if progress is not None:
        for line in bounds:
            progress(line)
    selected,lines=dispatch216(regions,strings,stubs)
    # Preserve the model in a partial report if a later check stops.
    if progress is not None:
        for line in lines:
            progress(line)
    lines=bounds+lines
    graph={}
    trace(regions,[boot],graph=graph)
    for pc in (0x8cc8,0x91b8):
        need((0x3e98,"call") in graph.get(pc,()),"Changed call site at 0x%x."%pc)
    for start in (0x8024,0x903c):
        instruction(regions,start)
        part=session_graph(regions,stubs,start)
        if progress is not None:
            progress(part[0])
        lines.extend(part)
    lines.extend(before_fork(regions,stubs,graph))
    lines.extend(shell_bridge(regions,stubs,graph,strings))
    lines.extend(pair_report(regions,graph))
    lines.extend(return_audit(regions,graph))
    lines.append("S390 Static paths include untaken conditions and assumed returns.")
    lines.append("S390 Relevant constant addresses")
    for base,buf in strings:
        for name in ("/bin/sh","-sh","/bin/bash","/dev/console","/etc/rc","System","SingleUser","load","unload"):
            key=name.encode("ascii")+ZERO
            pos=buf.find(key)
            while pos>=0:
                lines.append("  0x%x %s"%(base+pos,name))
                pos=buf.find(key,pos+1)
    lines.append("S390 Selected direct calls and possible shell/option string loads")
    for pc in sorted(graph):
        w=instruction(regions,pc)
        if w>>26==14 and (w>>16)&31:
            addr=w&65535
            for base,buf in strings:
                if base<=addr<base+len(buf):
                    raw=buf[addr-base:].split(ZERO,1)[0]
                    if 0<len(raw)<=96 and all(32<=ord(raw[i:i+1])<=126 for i in step(len(raw))):
                        lines.append("  0x%x addi r%d,r%d low16=0x%x possible %s"%
                                     (pc,(w>>21)&31,(w>>16)&31,addr,raw.decode("ascii")))
        if 0x8024<=pc<0x8f5c:
            for dest,kind in graph[pc]:
                if kind=="call":
                    lines.append("  0x%x -> 0x%x %s"%(pc,dest,stubs.get(dest,"".encode("ascii")).decode("ascii")))
    # Include enough surrounding code to distinguish the single-user test
    # and its error continuations. Group continuous words for a compact log.
    for first,last in ((0x8024,0x8f5c),(0x91b0,0x91d8),(0x65d0,0x6670)):
        lines.append("S390 Context 0x%x through 0x%x (four-byte words)"%(first,last-4))
        lines.extend(context_rows(regions,first,last))
    return lines


def guard_usage(regions,stubs,strings):
    pcs=list(step(0x8f5c,0x9014,4))+list(step(0x91bc,0x91d0,4))
    data=words(*[instruction(regions,pc) for pc in pcs])
    need(digest(data)=="f50c154289eb523fde232d5fbc79760f212b89f7f232a5c7e74fe87c707cb6c5",
         "Different missing-session code or return sequence.")
    for pc,name in ((0x9670,"_getopt$UNIX2003"),(0x9690,"_getprogname"),
                    (0x95d0,"_fprintf$LDBL128")):
        need(stubs.get(pc)==name.encode("ascii"),"Changed usage import at 0x%x."%pc)
    need(literal_at(strings,0xbf00)=="sS:","Unexpected option syntax.")
    address=pair_address(regions,0x8ff8,0x9000,4)
    hits=[]
    for base,buf in strings:
        i=address-base
        if 0<=i<len(buf):
            end=buf.find(ZERO,i,i+45)
            need(i<end,"Missing usage format terminator.")
            hits.append(buf[i:end].decode("ascii").strip())
    need(len(hits)==1 and "bootstrap" in hits[0] and "-S" in hits[0],
         "Unrecognized bootstrap usage format at 0x%x."%address)
    return ["S390 Verified missing-session branch and return 1.",
            "S390 Format at 0x%x = %s"%(address,repr(hits[0])),
            "S390 No session name supplied in the G3 parser tests."]

# Interpret only the pinned PPC32 basic blocks used for fork and wait.
# No machine code or imported functions are run on the G4. Logging calls
# and sleep are assumed to return. Never consume a failed wait's buffer.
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

def retry_model(code,exits):
    need(0<len(exits)<=8,"Need one to eight exit codes.")
    out=[]
    for i,value in enumerate(exits):
        need(0<=value<=255,"Bad normal exit.")
        end,steps=fork_path(code,11+i,11+i,value<<8)
        out.append(end)
        if end==0x8194:
            break
        need(end==0x8094,"Unexpected parent route.")
    return out

def model_report(code):
    child,steps=fork_path(code,0,None,0)
    fail,errors=fork_path(code,-1,None,0)
    need(child==0x8128 and fail==0x8094 and 0x80b0 not in steps+errors and
         errors[3:]==list(range(0x8110,0x8128,4)),
         "Fork split differs.")
    need(fork_path(code,11,-1,0)[0]=="wait error","Invalid wait path.")
    for value in range(256):
        end,steps=fork_path(code,11,11,value<<8)
        need(end==(0x8094 if value else 0x8194) and 0x80b0 in steps,
             "Normal exit path differs.")
    need(retry_model(code,[1,0,1])==[0x8094,0x8194] and
         retry_model(code,[0,1])==[0x8194],"Retry simulation differs.")
    return ["S223 Fork child reaches 0x8128. Fork failure loops to 0x8094.",
            "S224 Parent wait arguments match. Failed wait excluded from predictions.",
            "S225 All 256 normal exit routes matched the pinned PPC32 instructions.",
            "S226 Modeled 1,0 reaches 0x8194 after one retry. Zero first skips retry.",
            "S390 Calls are modeled. No System session or real fork in this analysis."]


def gate_route(code,records):
    # Bounded diagnostic policy. Only normal exits 0 and 1 are stimuli.
    need(1<=len(records)<=2,"Invalid number of attempts.")
    seen=[]
    for pid,waited,status in records:
        need(pid>2 and pid not in seen and pid==waited,"Invalid child identity.")
        need(status in (0,256),"Unexpected wait status.")
        seen.append(pid)
        target,steps=fork_path(code,pid,waited,status)
        need(0x80b0 in steps and 0x80e4 in steps,"Missing wait or decision.")
        if target==0x8194:
            need(status==0 and len(seen)==len(records),"Unexpected continuation.")
            return "control"
        need(target==0x8094 and status==256 and 0x8124 in steps,"Unexpected retry.")
    need(len(seen)==2,"Missing second attempt.")
    return "skip"

def gate_report(code):
    ok=(17,17,0)
    retry=(17,17,256)
    need(gate_route(code,[ok])=="control" and
         gate_route(code,[retry,(23,23,0)])=="control" and
         gate_route(code,[retry,(23,23,256)])=="skip","Gate mismatch.")
    for first,last,target in [(1,0,0x8194),(41,0,0x8194),(1,41,0x8094)]:
        need(retry_model(code,[first,last])==[0x8094,target],
             "Unexpected shared-parent retry branch.")
    return ["S390 Verified PPC branch pairs 1,0 and 41,0 and 1,41.",
            "S390 PPC model confirms routes for 0, 1 then 0, and 1 then 1.",
            "S390 Two attempts is the diagnostic limit only. No session started."]

def wait390(regions,stubs):
    pcs=step(0x8094,0x8128,4)
    code=words(*[instruction(regions,pc) for pc in pcs])
    need(digest(code)=="c3e56b7b6df7b2d22d08e842719a05368c2bbe665018eeced62bba280d8cc749","Single-user wait instructions changed.")
    need(stubs.get(0x95c0)=="_fork".encode("ascii") and
         stubs.get(0x9c50)=="_waitpid$UNIX2003".encode("ascii"),
         "Unexpected single-user child imports.")
    model=model_report(dict((pc,instruction(regions,pc)) for pc in step(0x8094,0x8128,4)))
    return ["S390 Static single-user fork 0x8094 and waitpid 0x80b0 verified.",
            "S390 Normal exit 0 branches to 0x8194. Nonzero path returns to 0x8094.",
            "S390 G3 script compares shell exits with waits."]+model+gate_report(dict((pc,instruction(regions,pc)) for pc in pcs))

def usage390(blob):
    regions,unused=sections(blob,2)
    strings=[]
    entry,stubs,commands=program_map(blob,regions,strings)
    need(commands[1]==0x8f5c,"Unexpected bootstrap handler.")
    return guard_usage(regions,stubs,strings)+wait390(regions,stubs)

def startup(key,progress=None):
    dev=key[2]
    pins=dict(PINS)
    data,st=checked("sbin/launchd",dev,pins["sbin/launchd"])
    need(st.st_nlink==1 and header(data,2)==(0,[]),"Expected the restored supervisor.")
    info=["S390 supervisor SHA256 "+digest(data)]
    observed=[stamp(st)]
    for folder in ("sbin","bin"):
        f=os.lstat(ROOT+"/"+folder)
        need(stat.S_ISDIR(f.st_mode) and f.st_dev==dev and
             os.path.realpath(ROOT+"/"+folder)==ROOT+"/"+folder,"Unexpected "+folder)
        observed.append(stamp(f))
        info.append("/%s mode %04o uid %d gid %d"%(folder,stat.S_IMODE(f.st_mode),f.st_uid,f.st_gid))
    graph,rows=library_map(dev)
    used=set()
    for rel,sub,direct,total in PROGRAMS:
        blob,st=checked(rel,dev,pins[rel])
        observed.append(stamp(st))
        kind,unused,thin,requests=header(blob,2,True)
        need(kind==sub and dependencies(requests,True)==list(direct),
             "Unexpected program or requests for "+rel)
        if rel=="sbin/launchd.original":
            info.append(inspect_original(blob))
        if rel=="bin/launchctl":
            need(st.st_nlink==1 and len(groups(blob)[2])==183,"Unexpected launchctl links or imports.")
            observed.append(read214(dev,blob))
            info.append("S390 Verified /s214/c.sh and /s214/launchctl against the 2.14 readback.")
            info.extend(ctl_review(blob))
            route_report(blob)
            info.extend(session_report(blob,progress))
            info.extend(usage390(blob))
        reached=closure(graph,direct)
        need(len(reached)==total,"Unexpected dependency count for "+rel)
        used.update(reached)
        info.append("/%s PPC32 subtype %d, mode %04o, links %d, uid %d, gid %d"%
                    (rel,kind,stat.S_IMODE(st.st_mode),st.st_nlink,st.st_uid,st.st_gid))
        info.append("  SHA256 "+digest(blob))
        info.append("  %d direct, %d distinct libraries in private model"%(len(direct),len(reached)))
        info.append("  "+", ".join([x.rsplit("/",1)[1] for x in reached]))
    need(used==set(graph),"Unused library in model.")
    info.append("Verified subtype 0 library files in the model")
    for path,rel,record,h in rows:
        info.append("  /"+rel+"  "+h)
    return observed,rows,info

def snapshot(key,versions,progress=None):
    prior_state=controls(key,versions)
    value=prior_state[-1][0]
    need(value==BUILD,"Unexpected system build "+value)
    wrapper,st=checked("s208/c.sh",key[2],WRAPPER)
    files=reference(value)+remove_images(key,versions)+(("c.sh",wrapper),)
    current=check_folder(key,files)
    return prior_state,current,startup(key,progress)

def review():
    say("S390 G4 recovery probe preflight. Checking the restored FireWire test disk.")
    before,versions=preflight()
    key=before[0]
    say("Target "+ROOT+"  "+key[0]+"  "+key[1])
    preview=[]
    def progress(line):
        preview.append(line)
        say(line)
    state=snapshot(key,versions,progress)
    say("S390 ProductBuildVersion="+state[0][-1][0])
    say("Verified /s208 probes, sample, wrapper and build reference.")
    for line in state[2][2]:
        if line not in preview:
            say(line)
    say("Checking disk identity and reading the reference files again.")
    need(guard()==before,"Volume or reference files changed during preflight.")
    need(snapshot(key,versions)==state,"Test or startup inputs changed during readback.")
    need(target()==key,"Disk changed before completion.")
    for rel in ABSENT:
        absent(rel)
    say("S390 BASELINE. Restored supervisor verified. Trial paths clear.")
    say("Stock launchctl and sh retain subtype 10. Both failed in the 1.78 child test.")
    say("2.14 help passed under Sahara. System bootstrap remains untested.")
    say("S390 reference review complete. Wait for S400P.")
    return before,versions,state

SCRIPT_SHA="f209d6494edb90adbd794f81663293c226d176bfa24dbbf7981948752b4f267a"

def summary390(lines):
    import re
    found=[line[9:] for line in lines if line.startswith("S390 MAP ")]
    need(len(found)==1 and re.match(r"^[a-f0-9]{1,8} [0-9]{1,4} [YNX] [YNX] [YNX]\Z",found[0]),
         "Missing or invalid G4 map.")
    detail=[line[12:] for line in lines if line.startswith("S390 DETAIL ")]
    need(len(detail)==1 and re.match(r"^(execl|execle|execlp|execv|execve|execvp|execvP|X)( (sh|bash|login|nil|other|X)){3} [YNX]\Z",detail[0]),
         "Missing or invalid G4 detail.")
    return (found[0]+"\n"+detail[0]+"\n").encode("ascii")

def chain_map(lines):
    fields=[line[11:] for line in lines if line.startswith("S390 CHAIN ")]
    need(len(fields)==1 and fields[0] in ("X","Y"),"Missing or invalid G4 chain.")
    data=summary390(lines)
    if fields[0]=="Y":
        need(data.splitlines()[1].startswith("execl sh login nil ".encode("ascii")),
             "Inconsistent G4 chain and arguments.")
    return data+(fields[0]+"\n").encode("ascii")

def path_map(lines):
    values=[row[11:] for row in lines if row.startswith("S390 PATHS ")]
    need(len(values)==1,"Missing or duplicate path result.")
    result=values[0]
    need(result=="XXX" or (len(result)==3 and all(x in "YN" for x in result)),
         "Invalid path result.")
    return chain_map(lines)+(result+"\n").encode("ascii")

def stack_data(lines):
    data=pair_data(lines)
    fields=data.decode("ascii").splitlines()
    need(fields[:3]==["YY","7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6","380000003ec000013b8100407c7b1b78900100507c9f2378"],
         "Stack words differ from the 3.3.0 photo. Check the G4 report.")
    lead,gap=fields[1:3]
    frame=65536-int(lead[28:32],16)
    save=int(lead[44:48],16)
    vector=int(gap[20:24],16)
    tail=int(gap[36:40],16)
    need(frame%16==0 and save+4<=frame-68 and 0<vector<tail<save and
         vector%16==0 and vector+16==tail,"Unexpected stack geometry.")
    say("S390 Model frame=%d saved VRSAVE=%d vector=%d word=%d."%(frame,save,vector,tail))
    say("S390 Contiguous zero range assumes an aligned incoming stack.")
    return data

def location390(key):
    path=ROOT+"/s390"
    st=os.lstat(path)
    need(st.st_dev==key[2] and stat.S_ISDIR(st.st_mode) and
         os.path.realpath(path)==path and not stat.S_IMODE(st.st_mode)&int("022",8),
         "Unsafe /s390 folder.")
    return st.st_dev,st.st_ino

def verify390(key,files):
    here=location390(key)
    need(sorted(os.listdir(ROOT+"/s390"))==["c.sh","map.txt","pair.txt","route.txt","supervisor.bin"],
         "Unexpected or incomplete /s390. Nothing will be replaced.")
    for name,blob in files:
        content,st=checked("s390/"+name,key[2],digest(blob))
        mode=int("755" if name=="stack" else "644",8)
        need(content==blob and st.st_nlink==1 and stat.S_IMODE(st.st_mode)==mode,
             "Invalid /s390/"+name)
        say("Verified /s390/"+name+" SHA256 "+digest(blob))
    need(location390(key)==here,"Test folder changed.")
    return here

def optional222(key):
    path=ROOT+"/s222"
    if not os.path.lexists(path):
        return None
    st=os.lstat(path)
    need(stat.S_ISDIR(st.st_mode) and st.st_dev==key[2] and
         os.path.realpath(path)==path and not stat.S_IMODE(st.st_mode)&int("022",8) and
         os.listdir(path)==["c.sh"],"Unexpected optional /s222.")
    data,cs=checked("s222/c.sh",key[2],"9497e66c727d6161646e367d7680af1a97459f0df892968fd6449f21c8a28a46")
    need(cs.st_nlink==1 and stat.S_IMODE(cs.st_mode)==int("644",8),
         "Changed optional /s222 links or mode.")
    return stamp(st),stamp(cs)

def previous_summary(lines):
    return summary390([x.replace("S390 LEGACY ","S390 DETAIL ") for x in lines
                       if not x.startswith("S390 DETAIL ")])

def prior_map(key,expected,current,full,paths,pair):
    return (prior_record(key,expected,"s270"),prior_record(key,expected,"s280"),
            prior_record(key,current,"s290"),prior_record(key,full,"s300"),
            prior_record(key,full,"s310"),prior_record(key,paths,"s320"),
            prior_record(key,paths,"s330"),prior_record(key,pair,"s330","pair.txt"),
            prior_record(key,paths,"s340"),prior_record(key,pair,"s340","pair.txt"),
            prior_record(key,paths,"s350"),prior_record(key,pair,"s350","pair.txt"),
            prior_record(key,paths,"s351"),prior_record(key,pair,"s351","pair.txt"),
            prior_record(key,paths,"s360"),prior_record(key,pair,"s360","pair.txt"),
            prior_record(key,paths,"s370"),prior_record(key,pair,"s370","pair.txt"),
            prior_record(key,paths,"s380"),prior_record(key,pair,"s380","pair.txt"),
            prior_record(key,"1 1 0 0 0\n".encode("ascii"),"s380","route.txt"))

def prior_record(key,expected,prefix,name="map.txt"):
    folder=ROOT+"/"+prefix
    st=os.lstat(folder)
    need(stat.S_ISDIR(st.st_mode) and st.st_dev==key[2] and os.path.realpath(folder)==folder and
         not stat.S_IMODE(st.st_mode)&int("022",8),"Unsafe prior map folder.")
    data,record=checked(prefix+"/"+name,key[2],digest(expected))
    need(record.st_nlink==1 and stat.S_IMODE(record.st_mode)==int("755" if name=="stack" else "644",8) and data==expected,
         "Unexpected prior map or permissions.")
    return stamp(st),stamp(record)

def prior_children(key,versions):
    return (prior_record(key,stack_image(versions,True),"s350","stack"),
            prior_record(key,stack_image(versions),"s351","stack"),
            prior_record(key,frame_image(versions),"s360","stack"),
            prior_record(key,lane_image(versions),"s370","stack"),
            prior_record(key,call_image(versions),"s380","stack"))


def baseline400(key):
    before,versions,state=review()
    need(key==before[0],"Device changed.")
    prior=optional222(key)
    oldstamp=prior_children(key,versions)
    say("S390 Entry from 3.8.0. Optional 2.22 "+("verified." if prior else "absent."))
    rows=state[2][2]
    files=(("c.sh",checked("s390/c.sh",key[2],SCRIPT_SHA)[0]),("map.txt",path_map(rows)),
           ("pair.txt",stack_data(rows)),("supervisor.bin",checked("sbin/launchd",key[2],SUP)[0]),
           ("route.txt",route_data(rows)))
    verify390(key,files)
    need(files[1][1]=="8e90 1 Y Y Y\nexecl sh login nil N\nY\nYYN\n".encode("ascii"),"Unexpected route.")
    need(files[4][1]=="1 1 0 0 0\n".encode("ascii"),"Return counts changed from 3.8.0.")
    baseline=previous_summary(state[2][2])
    current=summary390(state[2][2])
    full=chain_map(state[2][2])
    previous=prior_map(key,baseline,current,full,files[1][1],files[2][1])
    say("S390 Previous scripts and thirteen maps, prior pairs and five stack files matched.")
    need(guard()==before and prior==optional222(key) and oldstamp==prior_children(key,versions)
         and previous==prior_map(key,baseline,current,full,files[1][1],files[2][1]),"Baseline changed.")
    verify390(key,files)
    say("S400P Verified the 3.9.0 reference and recovery files.")

NUL=ZERO
PBASE=4096
PPAGE=8192
PENTRY=512
PDATA=4608
def pack(*words):
    return struct.pack(">"+("I"*len(words)),*words)

def build_console(marker=False):
    terminal=marker==2
    strings={}
    const=[]
    def push(name,value):
        at=sum(len(c) for c in const)
        pad=(-at)%4
        const.append(NUL*pad)
        strings[name]=(PBASE+PDATA+at+pad,len(value))
        const.append(value)
    def addr(name):
        return strings[name][0]
    push("console","/dev/console\x00".encode("ascii"))
    if marker:
        # Compare only known words. Never echo arbitrary argv or environment bytes.
        cases=(("/sbin/lctl.400","/bin/launchctl","launchctl"),
               ("bootstrap",),("-S","SingleUser"),("System",),("-s",))
        if terminal: cases=(("-sh",),)
        for key,msg in (
            ("ready","S400P E. Shell handoff reached.\n" if terminal else "S400P C: launchctl path reached. Parent PID 1.\n"),
            ("count","S400P argc=0x"),
            ("hex","".join(["%02x"%i for i in range(256)])),
            ("newline","\n"),
            ("match","S400P F. Login argument -sh confirmed.\n" if terminal else "S400P D: all five arguments matched.\n"),
            ("other","S400P STOP. Unexpected login arguments.\n" if terminal else "S400P STOP. Different argument layout.\n"),
            ("done","S400P HOLD. Photograph this screen. Manual G4 restore required.\n" if terminal else "S400P STOP. No further handoff. Photograph this screen.\n")):
            push(key,msg.encode("ascii"))
        for slot,words in enumerate(cases):
            for word in words+("<other>","<null>"):
                push((slot,word),("S400P argv[%d] = %s\n"%(slot,word)).encode("ascii"))
    else:
        for name,text in (
            ("target","/sbin/launchd.s400\x00"),
            ("argv0","/sbin/launchd\x00"),
            ("single","-s\x00"),
            ("libs","DYLD_PRINT_LIBRARIES=1\x00"),
            ("inits","DYLD_PRINT_INITIALIZERS=1\x00"),
            ("search","DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched\x00"),
            ("region","DYLD_SHARED_REGION=avoid\x00"),
            ("prebind","DYLD_NO_FIX_PREBINDING=1\x00"),
            ("ready","S400P A: Sahara is PID 1. Console attached.\n"),
            ("hold","S400P STOP: kernel did not supply exactly -s. No handoff.\n"),
            ("handoff","S400P B: requesting /sbin/launchd.s400 -s as PID 1.\n"),
            ("failed","S400P STOP: exec returned errno 0x"),
            ("newline","\n"),
            ("hex","".join(["%02x"%i for i in range(256)]))):
            push(name,text.encode("ascii"))
        push("argv",pack(addr("argv0"),addr("single"),0))
        push("env",pack(addr("libs"),addr("inits"),addr("search"),addr("region"),addr("prebind"),0))
    if marker and not terminal:
        args=("/s400/launchctl","bootstrap","-S","System","-s")
        env=("DYLD_PRINT_LIBRARIES=1","DYLD_PRINT_INITIALIZERS=1",
             "DYLD_LIBRARY_PATH=/s189:/s181:/s79:/SaharaCompat07/patched",
             "DYLD_SHARED_REGION=avoid","DYLD_NO_FIX_PREBINDING=1",
             "PATH=/usr/bin:/bin:/usr/sbin:/sbin","HOME=/")
        for s in args+env:
            push(s,(s+"\0").encode("ascii"))
        push("argv",pack(*([addr(x) for x in args]+[0])))
        push("env",pack(*([addr(x) for x in env]+[0])))
        push("failed","S400P STOP. Private launchctl exec returned.\n".encode("ascii"))
    labels={}
    jumps=[]
    code=[]
    def imm(reg,n,src=0):
        need(-32768<=n<32768,"Constant out of range.")
        code.append(0x38000000|(reg<<21)|(src<<16)|(n&65535))
    def jump(label,op=0x48000000):
        jumps.append((len(code),label,op))
        code.append(0)
    def require(reg,value,fail):
        code.append(0x2c000000|(reg<<16)|value)
        jump(fail,0x40820000)
    def label(name):
        labels[name]=len(code)
    def syscall(number,fail):
        imm(0,number)
        code.append(0x44000002)
        # On PPC Darwin a successful BSD syscall skips the error branch.
        jump(fail)
    def print_line(name):
        imm(3,1)
        imm(4,addr(name))
        imm(5,strings[name][1])
        syscall(4,"wait")
        require(3,strings[name][1],"wait")
    # This probe never hands off when invoked as a normal application.
    syscall(20,"ordinary")
    if marker:
        code.append(0x2c030001)
        jump("ordinary",0x41820000)
        syscall(39,"ordinary")  # getppid
    if terminal:
        code.append(0x2c030001)
        jump("ordinary",0x41820000)
    else:
        require(3,1,"ordinary")
    imm(3,addr("console"))
    imm(4,2)
    imm(5,0)
    syscall(5,"wait")
    imm(30,0,3)
    for fd in (0,1,2):
        imm(3,0,30)
        imm(4,fd)
        syscall(90,"wait")
    code.append(0x2c1e0002)
    jump("ready",0x41800000)
    jump("ready",0x41820000)
    imm(3,0,30)
    syscall(6,"wait")
    label("ready")
    print_line("ready")
    if marker:
        # At process entry r1 points to a 32-bit count followed by argv.
        # Read the count as bytes to avoid formatting code or a scratch buffer.
        print_line("count")
        for i in range(4):
            code.append(0x88810000+i)
            code.append(0x1c840002)
            imm(4,addr("hex"),4)
            imm(3,1)
            imm(5,2)
            syscall(4,"wait")
            require(3,2,"wait")
        print_line("newline")
        imm(29,1)  # nonvolatile flag, cleared on any alternate or unknown word
        for slot,words in enumerate(cases):
            # Do not access slots past argc. Stop immediately on a null pointer.
            code.append(0x81010000)
            code.append(0x2c080000|(slot+1))
            jump("other",0x41800000)
            code.append(0x81210000|(4+4*slot))
            code.append(0x2c090000)
            jump(("null",slot),0x41820000)
            for index,word in enumerate(words):
                miss=("miss",slot,index)
                for off,ch in enumerate(word+"\x00"):
                    code.append(0x89090000|off)
                    require(8,ord(ch),miss)
                if index:
                    imm(29,0)
                print_line((slot,word))
                jump(("next",slot))
                label(miss)
            imm(29,0)
            print_line((slot,"<other>"))
            jump(("next",slot))
            label(("null",slot))
            print_line((slot,"<null>"))
            jump("other")
            label(("next",slot))
        code.append(0x81010000)
        require(8,len(cases),"other")
        require(29,1,"other")
        code.append(0x81010000+4*(len(cases)+1))
        require(8,0,"other")
        print_line("match")
        if not terminal:
            imm(3,addr(args[0]))
            imm(4,addr("argv"))
            imm(5,addr("env"))
            syscall(59,"ctlerr")
            jump("wait")
            label("ctlerr")
            print_line("failed")
        jump("done")
        label("other")
        print_line("other")
        label("done")
        print_line("done")
    else:
        # Static 32-bit Mach-O startup stack: argc, argv[0], argv[1], NULL.
        code.append(0x81010000)
        require(8,2,"hold")
        code.append(0x8101000c)
        require(8,0,"hold")
        code.append(0x81010004)
        code.append(0x2c080000)
        jump("hold",0x41820000)
        code.append(0x81210008)
        code.append(0x2c090000)
        jump("hold",0x41820000)
        for off,ch in enumerate((45,115,0)):
            code.append(0x89090000|off)
            require(8,ch,"hold")
        print_line("handoff")
        imm(3,addr("target"))
        imm(4,addr("argv"))
        imm(5,addr("env"))
        syscall(59,"error")
        jump("wait")
        label("hold")
        print_line("hold")
        jump("wait")
        label("error")
        imm(1,-64,1)
        code.append(0x90610020)
        print_line("failed")
        for i in range(4):
            # Two lower-case hex digits for each byte of the returned errno.
            code.append(0x88810020+i)
            code.append(0x1c840002)
            imm(4,addr("hex"),4)
            imm(3,1)
            imm(5,2)
            syscall(4,"wait")
        print_line("newline")
    label("wait")
    for reg in range(3,8):
        imm(reg,0)
    syscall(93,"wait")
    jump("wait")
    label("ordinary")
    imm(3,64)
    syscall(1,"ordinary")
    jump("ordinary")
    for pc,dest,op in jumps:
        delta=4*(labels[dest]-pc)
        need(-32768<=delta<32768,"Bad branch.")
        mask=0x03fffffc if op==0x48000000 else 0xfffc
        code[pc]=op|(delta&mask)
    raw=pack(*code)
    pz=struct.pack(">2I16s8I",1,56,"__PAGEZERO".encode("ascii"),0,PBASE,0,0,0,0,0,0)
    text=struct.pack(">2I16s8I",1,192,"__TEXT".encode("ascii"),PBASE,PPAGE,0,PPAGE,5,5,2,0)
    for sec,off,sz,flags in (("__text",PENTRY,len(raw),0x80000400),("__const",PDATA,PPAGE-PDATA,0)):
        text+=struct.pack(">16s16s9I",sec.encode("ascii"),"__TEXT".encode("ascii"),
                          PBASE+off,sz,off,2,0,0,flags,0,0)
    cmds=pz+text+pack(5,176,1,40,PBASE+PENTRY,*([0]*39))
    head=pack(0xfeedface,18,0,2,3,len(cmds),1)+cmds
    tail="".encode("ascii").join(const)
    need(len(head)<=PENTRY and PENTRY+len(raw)<=PDATA and PDATA+len(tail)<=PPAGE,"Image overflow.")
    return (head.ljust(PENTRY,NUL)+raw).ljust(PDATA,NUL)+tail.ljust(PPAGE-PDATA,NUL)

# The three trial files are local to the spare. The saved Apple file is read only.
BACKUP="Sahara-400-saved-supervisor"
STAGE="Sahara-400-staging"
CANDIDATE="launchd.s400"
MARKER="lctl.400"
SLICE_HASH="ade94933f0f8c2c93658c09c7bdaa603c1d56b09e386ef77daa748afff6a67ee"

TRIAL_HASH="11c46577851a4fe20fed36153fe7a35445aba1b8c461fa306b421e400845487e"
MARKER_HASH="faf55006ca38a2af3ab7f6fa2ca2a676663c2a3f123af1d72b1c51ca83f2c4c3"
HOLD_HASH="d0195420f5b74494d5f5591da1b03a49604f426089fced001b7d67aeb0686992"
def image_check():
    data=build_console()
    need(len(data)==8192 and digest(data)==TRIAL_HASH and header(data,2)==(0,[]),
         "Unexpected console image.")
    return data

def marker_check():
    data=build_console(True)
    need(len(data)==8192 and digest(data)==MARKER_HASH and header(data,2)==(0,[]),
         "Unexpected child image.")
    return data


def replace400(data,changes,reverse=False):
    end=0
    for off,old,new in changes:
        if reverse:
            old,new=new,old
        need(end<=off and 0<len(old)==len(new) and data[off:off+len(old)]==old,
             "Copy layout mismatch at file offset 0x%x."%off)
        end=off+len(old)
        data=data[:off]+new+data[end:]
    return data

LD_EDITS=((8,pack(10),pack(0)),(0x1f2d0,"/bin/launchctl".encode("ascii")+ZERO,
                              "/sbin/lctl.400".encode("ascii")+ZERO))

def verify_ld(data):
    need(digest(replace400(data,LD_EDITS,True))==SLICE_HASH,"Unknown private launchd.")
    return True

def trial_launchd(original):
    need(digest(original)==APPLE,"Original hash changed.")
    inspect_original(original)
    image=header(original,2,True)[2]
    need(digest(image)==SLICE_HASH and image.count(LD_EDITS[1][1])==1 and
         LD_EDITS[1][2] not in image,"Unexpected launchd slice.")
    data=replace400(image,LD_EDITS)
    verify_ld(data)
    need(header(data,2)==(0,[LOADER,BSM,GCC,SYSTEM]) and init_record(data)==0x103e8,
         "Unexpected trial layout.")
    return data

# Keep the single-user fork, console setup, wait and execl. Any return
# from wait or execl goes to the existing sleep(1), now in a closed loop.
def ctl_edits():
    changes=[]
    for pc,word in ((0x8058,0x419e013c),(0x809c,0x419e0074),(0x80b4,0x2f83ffff),
                    (0x8124,0x4bffff70),(0x8194,0x4800157d),(0x8e94,0x3c800001)):
        delta=0x811c-pc
        if pc in (0x8058,0x809c):
            branch=0x419e0000|(delta&0xfffc)
        else:
            branch=0x48000000|(delta&0x3fffffc)
        changes.append((pc-4096,pack(word),pack(branch)))
    changes.append((0xa7d4,"/bin/sh".encode("ascii")+ZERO,"/s400/h".encode("ascii")+ZERO))
    return changes

def verify_ctl(data):
    need(len(data)==61280 and digest(replace400(data,ctl_edits(),True))==CTL214,
         "Unknown private launchctl.")
    return True

def ctl_layout(data):
    regions,unused=sections(data,2)
    strings=[]
    entrypoint,stubs,commands=program_map(data,regions,strings)
    need(commands[1]==0x8f5c and literal_at(strings,0xb7d4)=="/bin/sh" and
         literal_at(strings,0xbed8)=="-sh","Unexpected bootstrap inputs.")
    for addr,name in ((0x95c0,"_fork"),(0x9c50,"_waitpid$UNIX2003"),(0x9a60,"_sleep$UNIX2003"),
                      (0x9520,"_execl"),(0x9900,"_login_tty")):
        need(stubs.get(addr)==name.encode("ascii"),"Unexpected stub at 0x%x."%addr)
    wait390(regions,stubs)
    for off,old,new in ctl_edits()[:-1]:
        need(pack(instruction(regions,off+4096))==old,"Trial instruction mapping changed.")

def trial_ctl(raw):
    need(digest(raw)==CTL214 and len(raw)==61280,"Unexpected /s214/launchctl.")
    ctl_layout(raw)
    need(raw[0x711c:0x7124]==pack(0x38600001,0x48001941) and
         raw[0x7e90:0x7e94]==pack(0x48000691),"Unexpected sleep or exec site.")
    out=replace400(raw,ctl_edits())
    verify_ctl(out)
    return out

def desktop400(desktop):
    base=os.stat("/")
    folder=os.path.join(desktop,"Sahara-Recovery-390")
    path=folder+"/supervisor.bin"
    st=os.lstat(folder)
    need(os.path.realpath(folder)==folder and stat.S_ISDIR(st.st_mode) and
         st.st_dev==base.st_dev and stat.S_IMODE(st.st_mode)==int("700",8) and
         st.st_uid==os.stat(desktop).st_uid,"Check the private G4 recovery folder.")
    info=os.lstat(path)
    need(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==st.st_uid and
         info.st_dev==st.st_dev and stat.S_IMODE(info.st_mode)==int("600",8)
         and 0<info.st_size<=152656,"Check the private G4 recovery file.")
    f=os.fdopen(os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)),"rb")
    try:
        need(stamp(os.fstat(f.fileno()))==stamp(info) and digest(f.read(152657))==SUP and
             stamp(os.lstat(path))==stamp(info),"Changed G4 recovery copy.")
    finally:
        f.close()
    say("S400P G4 Desktop recovery copy verified.")

def extra_dir(key):
    folder=ROOT+"/s400"
    d=os.lstat(folder)
    need(stat.S_ISDIR(d.st_mode) and d.st_dev==key[2] and os.path.realpath(folder)==folder
         and stat.S_IMODE(d.st_mode)==int("755",8),"Unexpected /s400 directory.")
    return (d.st_dev,d.st_ino)

def extra(key):
    folder=ROOT+"/s400"
    try:
        try:
            d=os.lstat(folder)
        except OSError:
            if sys.exc_info()[1].errno==errno.ENOENT:
                return None
            raise
        ident=extra_dir(key)
        names=sorted(os.listdir(folder))
        if names and not set(names).issubset(set(("h","launchctl"))):
            return "unknown"
        for name in names:
            rel="s400/"+name
            f,st=open_input(rel,key[2],61280)
            try:
                data=f.read(st.st_size+1)
                stable(f,rel,st)
            finally:
                f.close()
            need(st.st_nlink==1 and stat.S_IMODE(st.st_mode)==int("755",8)
                 and len(data)==st.st_size,"Unsafe /s400 file.")
            if name=="h":
                need(digest(data)==HOLD_HASH,"Changed handoff marker.")
            else:
                verify_ctl(data)
        need(ident==extra_dir(key),"Changed folder.")
        return "ok" if len(names)==2 else "partial"
    except (OSError,IOError,Stop):
        return "unknown"

def add_extra(key,ctl,h):
    disk_guard(key)
    need(extra(key) is None and verify_ctl(ctl) and digest(h)==HOLD_HASH,"Unsafe trial folder.")
    os.mkdir(ROOT+"/s400",int("755",8))
    ident=extra_dir(key)
    for name,data in (("h",h),("launchctl",ctl)):
        disk_guard(key)
        need(extra_dir(key)==ident,"Folder changed.")
        write_new(ROOT+"/s400/"+name,data)
    need(extra(key)=="ok","Trial readback failed.")

def remove_extra(key):
    disk_guard(key)
    kind=extra(key)
    if kind is None:
        return
    need(kind in ("ok","partial"),"Supervisor present. Unknown /s400 left untouched.")
    ident=extra_dir(key)
    folder=ROOT+"/s400"
    for name in sorted(os.listdir(folder)):
        disk_guard(key)
        need(name in ("h","launchctl") and extra(key) in ("ok","partial") and
             extra_dir(key)==ident,"Trial folder changed.")
        os.unlink(folder+"/"+name)
    need(extra_dir(key)==ident,"Folder changed.")
    os.rmdir(folder)
    sync_disk()

def sources400(key):
    baseline400(key)
    original,st=checked("sbin/"+ORIGINAL,key[2],APPLE)
    data=trial_launchd(original)
    ctl=trial_ctl(checked("s214/launchctl",key[2],CTL214)[0])
    return data,ctl

def final_inputs(key):
    checked("sbin/"+ORIGINAL,key[2],APPLE)
    checked("s390/supervisor.bin",key[2],SUP)
    checked("s214/launchctl",key[2],CTL214)
    for rel,h in PINS:
        checked(rel,key[2],h)
    disk_guard(key)

def preparation(key):
    before=state(key)
    need(before[0]=="BASELINE","Check requires a restored SSD.")
    data,ctl=sources400(key)
    boot=image_check()
    marker=marker_check()
    h=build_console(2)
    need(header(h,2)==(0,[]) and digest(h)==HOLD_HASH,"Unexpected hold image.")
    need(state(key)==before,"SSD changed during verification.")
    say("S400P Original launchd SHA256 "+APPLE)
    for name,blob in ((CANDIDATE,data),(MARKER,marker),("PID1",boot),("/s400/launchctl",ctl),("/s400/h",h)):
        say("S400P "+name+" SHA256 "+digest(blob))
    say("S400P Expected /sbin/lctl.400 bootstrap -S System -s")
    say("S400P One single-user fork. Shell target /s400/h with -sh.")
    say("S400P Six branch edits. Wait return and exec failure lead to sleep.")
    say("S400P Modified copies may fail signature checks or hit unsupported instructions.")
    return data,boot,marker,ctl,h

def disk_guard(identity):
    here=os.stat(".")
    need(target()==identity and (here.st_dev,here.st_ino)==identity[2:],
         "Volume or sbin directory changed.")
    for name in ("sbin/Sahara-212-saved-supervisor","sbin/Sahara-212-staging",
                 "sbin/launchd.s212","sbin/lctl.212","s126","s212","s210","sbin/Sahara-210-saved-supervisor",
                 "sbin/Sahara-210-staging","sbin/launchd.s210","sbin/lctl.210",
                 "sbin/Sahara-170-saved-supervisor",
                 "sbin/Sahara-170-staging","sbin/launchd.s170","sbin/"+TEMP,"sbin/"+SAVE,
                 "sbin/Sahara-130-saved-supervisor","sbin/Sahara-130-staging"):
        absent(name)
    need(identity[1].startswith("FireWire"),"Expected the FireWire test disk.")

def entry(name,dev):
    try:
        st=os.lstat(name)
    except OSError:
        if sys.exc_info()[1].errno==errno.ENOENT:
            return None
        raise
    need(stat.S_ISREG(st.st_mode) and st.st_dev==dev and 0<st.st_size<=152656,
         "Unexpected file: "+name)
    f,before=open_input("sbin/"+name,dev,152656)
    try:
        data=f.read(before.st_size+1)
        stable(f,"sbin/"+name,before)
        need(stamp(st)==stamp(before) and len(data)==before.st_size,"File changed.")
    finally:
        f.close()
    executable(name)
    if name==CANDIDATE:
        verify_ld(data)
    return digest(data),st.st_ino,st.st_nlink

def auxiliary(name,dev,expected):
    # Unknown or partial extra files never authorize unlink or overwrite.
    try:
        info=entry(name,dev)
    except (Stop,OSError,IOError):
        return "unknown"
    if info and ((expected is not None and info[0]!=expected) or info[2]!=1):
        return "unknown"
    return info

def state(key):
    disk_guard(key)
    a=entry(ACTIVE,key[2])
    b=entry(BACKUP,key[2])
    c=auxiliary(CANDIDATE,key[2],None)
    m=auxiliary(MARKER,key[2],MARKER_HASH)
    t=auxiliary(STAGE,key[2],TRIAL_HASH)
    need(a and a[0] in (SUP,TRIAL_HASH),"Unknown active file. Do not boot.")
    if a[0]==TRIAL_HASH:
        need(b and b[0]==SUP and b[2]==1 and a[2]==1,"Missing or bad backup. Stop.")
        name="ARMED" if c and m and "unknown" not in (c,m) and t is None else "RESTORE_ONLY"
    else:
        if b:
            need(b==a and a[2]==2,"Unexpected backup or links. Stop.")
        else:
            need(a[2]==1,"Unexpected supervisor links.")
        if "unknown" in (c,t,m):
            name="REVIEW"
        elif b or t or c or m:
            name="INTERRUPTED"
        else:
            name="BASELINE"
    disk_guard(key)
    companions=extra(key)
    if name=="ARMED" and companions!="ok":
        name="RESTORE_ONLY"
    if name=="BASELINE" and companions is not None:
        name="REVIEW"
    return name,a,b,c,t,m

def require_state(key,name,a,b,c,t,m):
    need(state(key)==(name,a,b,c,t,m),"Unexpected trial state. Check status before proceeding.")

def sync_disk():
    program="/bin/sync" if os.path.isfile("/bin/sync") else "/usr/bin/sync"
    need(subprocess.call([program])==0,"Sync failed. Do not boot.")

def create(name,data):
    if name==CANDIDATE:
        verify_ld(data)
    else:
        need((name,digest(data)) in ((STAGE,TRIAL_HASH),(MARKER,MARKER_HASH)),"Unknown output.")
    return write_new(name,data)

def write_new(name,data):
    fd=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|getattr(os,"O_NOFOLLOW",0),int("755",8))
    try:
        pos=0
        while pos<len(data):
            n=os.write(fd,data[pos:])
            need(n>0,"Incomplete write.")
            pos+=n
        os.fsync(fd)
        st=os.fstat(fd)
        need(st.st_nlink==1 and st.st_size==len(data),"New file changed.")
        return digest(data),st.st_ino,1
    finally:
        os.close(fd)

def confirm(action,key):
    need(sys.stdin.isatty(),"Use an interactive G4 Terminal.")
    say("Verify the backed-up FireWire test SSD in Disk Utility. Disconnect all other external disks.")
    if action=="arm":
        say("ARM replaces only the test disk's active supervisor until G4 restore.")
        say("Use only an expendable test disk. Have the recovery instructions ready.")
    else:
        say("RESTORE returns the saved supervisor and removes verified trial files.")
    sys.stdout.write("Proceed? [y/N] ")
    sys.stdout.flush()
    reply=sys.stdin.readline().strip().lower()
    say("")
    need(reply in ("y","yes"),"Cancelled.")

def switch(action,key):
    need(action in ("check","arm","status","restore"),"Unknown operation.")
    before=state(key)
    name,a,b,c,t,m=before
    say("Target: "+ROOT+"  "+key[0]+"  "+key[1])
    if action=="status" and name=="ARMED":
        try:
            checked("sbin/"+ORIGINAL,key[2],APPLE)
        except (IOError,OSError,Stop):
            name="RESTORE_ONLY"
    say("S400P STATUS "+name)
    if action=="status":
        say("Status only. No changes requested.")
        return
    if action in ("check","arm"):
        data,boot,marker,ctl,h=preparation(key)
        if action=="check":
            say("S400P CHECK COMPLETE. Memory only. Leave the test disk on the G4.")
            return
        confirm(action,key)
        need(state(key)==before,"Target changed during confirmation.")
        need(preparation(key)==(data,boot,marker,ctl,h),"Inputs changed after confirmation.")
        if __name__=="__main__":
            desktop400(sys.argv[2])
        need(state(key)==before,"Target changed before backup.")
        os.link(ACTIVE,BACKUP)
        sync_disk()
        pair=(SUP,a[1],2)
        require_state(key,"INTERRUPTED",pair,pair,None,None,None)
        c=create(CANDIDATE,data)
        sync_disk()
        require_state(key,"INTERRUPTED",pair,pair,c,None,None)
        add_extra(key,ctl,h)
        sync_disk()
        require_state(key,"INTERRUPTED",pair,pair,c,None,None)
        m=create(MARKER,marker)
        sync_disk()
        require_state(key,"INTERRUPTED",pair,pair,c,None,m)
        t=create(STAGE,boot)
        sync_disk()
        require_state(key,"INTERRUPTED",pair,pair,c,t,m)
        final_inputs(key)
        need(extra(key)=="ok","Invalid handoff files.")
        require_state(key,"INTERRUPTED",pair,pair,c,t,m)
        os.rename(STAGE,ACTIVE)
        sync_disk()
        require_state(key,"ARMED",t,a,c,None,m)
        checked("sbin/"+ORIGINAL,key[2],APPLE)
        disk_guard(key)
        say("S400P ARMED. Candidate, marker, Apple original and saved supervisor verified.")
        say("One isolated -s boot only. Manual G4 restore required.")
        return
    if name=="BASELINE":
        say("S400P BASELINE. Already restored.")
        return
    need(name!="REVIEW","Supervisor present. Unexpected trial files left untouched.")
    confirm(action,key)
    need(state(key)==before,"Files changed during confirmation.")
    if name in ("ARMED","RESTORE_ONLY"):
        # Restore the known supervisor first even if a companion file is damaged.
        os.rename(BACKUP,ACTIVE)
        sync_disk()
        a=b
        b=None
        current=state(key)
        need(current[1]==a and current[2] is None,"Supervisor restore did not verify.")
        if name=="RESTORE_ONLY" and (t or "unknown" in (c,m)):
            raise Stop("Supervisor returned. Unexpected trial files remain for review.")
        need(current[3:]==(c,t,m),"Unexpected file after restore.")
    remove_extra(key)
    if t:
        require_state(key,"INTERRUPTED",a,b,c,t,m)
        os.unlink(STAGE)
        sync_disk()
    if m:
        require_state(key,"INTERRUPTED",a,b,c,None,m)
        os.unlink(MARKER)
        sync_disk()
    if c:
        require_state(key,"INTERRUPTED",a,b,c,None,None)
        os.unlink(CANDIDATE)
        sync_disk()
    if b:
        require_state(key,"INTERRUPTED",a,b,None,None,None)
        os.unlink(BACKUP)
        sync_disk()
    require_state(key,"BASELINE",(SUP,a[1],1),None,None,None,None)
    say("S400P RESTORED. Original Sahara supervisor verified. Run status.")

def main():
    need(sys.platform=="darwin" and len(sys.argv)==3,"Use stage400.sh on the G4.")
    action=sys.argv[1]
    need(action in ("check","status","arm","restore"),"Unknown action.")
    need((os.geteuid()==0)==(action in ("arm","restore")),"Use the wrapper without sudo.")
    if action in ("check","arm"):
        need(sys.byteorder=="big" and os.uname()[2].split(".")[0]=="9","Use the Leopard G4.")
        desktop400(sys.argv[2])
    key=target()
    os.chdir(ROOT+"/sbin")
    os.umask(int("022",8))
    say("Sahara Leopard 4.0.0 BootHandoff | G4 "+action)
    switch(action,key)

if __name__=="__main__":
    try:
        main()
    except (Stop,OSError,IOError,struct.error,OverflowError,ValueError,KeyboardInterrupt):
        err=sys.exc_info()[1]
        say("STOP. "+(str(err) if isinstance(err,Stop) else "Disk or file operation did not complete."))
        say("Do not boot. Leave the test disk on the G4. Send the Terminal output.")
        sys.exit(1)
