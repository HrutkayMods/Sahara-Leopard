"""Sahara 1.45. FireWire spare launch library check for Python 2.5 and newer."""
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

SUPPORT=(
    ('SaharaMount24/mount', '077c570ebd48bb62f8470d71155f9ce3d3204764d4c9501e66a8dd703e2226a3'),
    ('SaharaMount24/libutil.dylib', 'c83d8ecc53460111e120e95becf68a48bb52f4b3fc6ec6fdb29293de418bed0b'),
    ('SaharaCompat07/patched/libSystem.B.dylib', 'f54137696b352b5b436708a692e9aaedf8a2cc0119fcd757bd1e85a0f497fb07'),
    ('SaharaCompat07/patched/libgcc_s.1.dylib', '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb'),
    ('SaharaCompat07/patched/libmathCommon.A.dylib', '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798'),
    ('SaharaCompat07/patched/libiconv.2.dylib', '2ee09343e7f77fc7175b022537e597d4ada7584feab1cfd8127b7d74474a6eea'),
    ('SaharaCompat07/patched/libncurses.5.4.dylib', '09f9242d22933ccd58cbccef0878c7c1d54d401afd407ba60e6c8703d429484d'),
)

# Pinned inputs from the delivered 1.42 package and earlier disk check.
PAIR142=(
    ("s142/p00","4e34bdab882e244724db73b2c02fcc8738f9661051fdb845ddf6aa68e36fbeba"),
    ("s142/p10","3d66f50f050232b9c38d38fda3d3c48dfb13c6a4fbf3f3fce0cf313370ff9271"),
    ("s142/c.sh","0e19268ad34dfb1d3a3c88392011f06ff205d9ebce8d359881f769960bfb84cd"))
DISK_SYSTEM="fb6ace8c3e44e5219b0f25be6744f2d5049a87922d4044253785f77fc984e495"
DISK_MATH="849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798"

def check_inputs(dev):
    checked("s143/c.sh",dev,"745dd8a8d3371b3e9ece29b9f79d70ca2a4e7cf1f59e6f99de53436881452093")
    checked("s144/c.sh",dev,"46140a000f63e4f42e6f9457a4c6fa1312689492af4cf2a4480a2a3615929b54")
    # Avoid shadowing any library in the two search paths.
    for rel in ("SaharaCompat07/patched/libbsm.dylib","s79/libgcc_s.1.dylib",
                "s79/libSystem.B.dylib","s79/libmathCommon.A.dylib"):
        absent(rel)
    disk,st=checked(MARKERS[3][0],dev,MARKERS[3][1])
    need(header(disk,6)==(10,[GCC,SYSTEM]),"Unexpected disk libbsm subtype.")
    compat,st=checked(MARKERS[2][0],dev,MARKERS[2][1])
    need(header(compat,6)==(0,[GCC,SYSTEM]),"Unexpected 0.79 libbsm.")
    gcc,st=checked(SUPPORT[3][0],dev,SUPPORT[3][1])
    need(header(gcc,6)==(0,[SYSTEM]),"Unexpected compatibility libgcc.")
    images=[]
    for rel,h in PAIR142:
        data,st=checked(rel,dev,h)
        need(st.st_nlink==1 and not stat.S_IMODE(st.st_mode)&int("7022",8),
             "Unexpected marker file permissions or links.")
        if rel!="s142/c.sh":
            executable(ROOT+"/"+rel)
            images.append(data)
    a,b=images
    need(len(a)==len(b)==12288 and a[:11]==b[:11] and a[12:]==b[12:]
         and header(a,2)==(0,[LOADER,SYSTEM]) and header(b,2)==(10,[LOADER,SYSTEM]),
         "Unexpected 1.42 inputs.")
    for rel,h,sub,deps in ((SYSTEM[1:],DISK_SYSTEM,10,[MATH]),
                           (MATH[1:],DISK_MATH,0,[]),
                           (SUPPORT[2][0],SUPPORT[2][1],0,[MATH]),
                           (SUPPORT[4][0],SUPPORT[4][1],0,[])):
        data,st=checked(rel,dev,h)
        need(header(data,6)==(sub,deps),"Library metadata changed: "+rel)


PAGE=4096
ENTRY=1024
MESSAGE=1088
MARK="S141 marker\n".encode("ascii")
ZERO="\0".encode("ascii")


def words(*values):
    return struct.pack(">%dI"%len(values),*values)

def field(name):
    return name.encode("ascii").ljust(16,ZERO)

def segment(name,vm,offset,size,prot,sections):
    return (words(1,56+len(sections))+field(name)+
            words(vm,PAGE,offset,size,prot,prot,len(sections)//68,0)+sections)

def section(name,off,size,flags):
    return field(name)+field("__TEXT")+words(PAGE+off,size,off,2,0,0,flags,0,0)

def request(cmd,name):
    raw=name.encode("ascii")+ZERO
    raw=raw.ljust((len(raw)+3)&~3,ZERO)
    if cmd==14:
        return words(cmd,12+len(raw),12)+raw
    current=7274756 if name==SYSTEM else 65536
    return words(cmd,24+len(raw),24,2,current,65536)+raw

def marker():
    # Same write and exit sequence as the project's console model.
    # write(1, marker, length), then exit(41). No parameters are read.
    return words(0x38600001,0x38800000+PAGE+MESSAGE,0x38a00000+len(MARK),
                 0x38000004,0x44000002,0x60000000,
                 0x38600029,0x38000001,0x44000002,0x60000000)

def build():
    sub=0
    code=marker()
    sections=section("__text",ENTRY,len(code),0x80000400)+section("__const",MESSAGE,len(MARK),0)
    empty=ZERO[:0]
    commands=[segment("__PAGEZERO",0,0,0,0,empty),
              segment("__TEXT",PAGE,0,PAGE,5,sections),
              segment("__DATA",2*PAGE,PAGE,PAGE,3,empty),
              segment("__LINKEDIT",3*PAGE,2*PAGE,PAGE,1,empty),
              words(2,24,2*PAGE,0,2*PAGE,4),
              words(11,80,*([0]*18)),
              request(14,LOADER),request(12,BSM),request(12,GCC),request(12,SYSTEM),
              words(5,176,1,40,PAGE+ENTRY,*([0]*39))]
    table=empty.join(commands)
    header=words(0xfeedface,18,sub,2,len(commands),len(table),0x85)
    need(len(header+table)<=ENTRY and ENTRY+len(code)<=MESSAGE,"Image layout error.")
    body=(header+table).ljust(ENTRY,ZERO)+code
    return (body.ljust(MESSAGE,ZERO)+MARK).ljust(3*PAGE,ZERO)

LIBS="7745dea7a6da581c09e49dfd500920d3759eeeefba7d187f77bfe19c07e0a776"
BASH140='b88ce3a563049c8c0fee69c42fcca86e81fe5ec811a5a160cd4eec4afb5803bd'
WRAPPER='a8000a285b144372e3791325d6a043f305a4bc0143957b1f454de5147d8c250b'

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def payload(folder):
    script=os.path.join(folder,"c.sh")
    need(not os.path.islink(script) and os.path.isfile(script),"Missing or linked c.sh.")
    f=open(script,"rb")
    try:
        wrapper=f.read(32769)
    finally:
        f.close()
    need(digest(wrapper)==WRAPPER,"Unexpected c.sh. Extract a fresh package.")
    image=build()
    need(len(image)==3*PAGE and digest(image)==LIBS,"Unexpected project marker.")
    need(header(image,2)==(0,[LOADER,BSM,GCC,SYSTEM]),"Unexpected dependency list.")
    return (("libs",image),("c.sh",wrapper))

def guard():
    key=target()
    dev=key[2]
    for rel in ("sbin/Sahara-130-saved-supervisor","sbin/Sahara-130-staging"):
        absent(rel)
    before=baseline(dev)
    for rel,h in (("usr/lib/dyld",DYLD),("bin/bash",BASH140))+SUPPORT:
        checked(rel,dev,h)
        if rel in ("bin/bash","SaharaMount24/mount"):
            executable(ROOT+"/"+rel)
    check_inputs(dev)
    need(target()==key,"Spare changed during checks.")
    return key,before

def location(key):
    st=os.lstat(ROOT+"/s145")
    need(st.st_dev==key[2] and stat.S_ISDIR(st.st_mode) and
         os.path.realpath(ROOT+"/s145")==ROOT+"/s145" and
         not stat.S_IMODE(st.st_mode)&int("022",8),"Unsafe /s145 directory.")
    return st.st_dev,st.st_ino

def check_folder(key,files):
    here=location(key)
    need(sorted(os.listdir(ROOT+"/s145"))==sorted([n for n,b in files]),
         "Unexpected or incomplete /s145. Nothing will be replaced.")
    for name,blob in files:
        rel="s145/"+name
        content,st=checked(rel,key[2],digest(blob))
        need(content==blob and st.st_nlink==1 and not stat.S_IMODE(st.st_mode)&int("7022",8),
             "Invalid installed file: "+name)
        if name=="libs":
            executable(ROOT+"/"+rel)
        say("Verified /%s SHA256 %s"%(rel,digest(blob)))
    need(location(key)==here,"Test folder changed.")

def create_only(name,blob):
    need(name in ("c.sh","libs"),"Unexpected output.")
    flags=os.O_CREAT|os.O_EXCL|os.O_WRONLY|getattr(os,"O_NOFOLLOW",0)
    fd=os.open(name,flags,int("644" if name=="c.sh" else "755",8))
    try:
        offset=0
        while offset<len(blob):
            n=os.write(fd,blob[offset:])
            need(n>0,"Incomplete write.")
            offset+=n
        os.fsync(fd)
    finally:
        os.close(fd)

def install(key,files):
    # Hold the mount as the working directory. Never replace any path.
    saved=os.getcwd()
    try:
        os.chdir(ROOT)
        need(os.stat(".").st_dev==key[2] and target()==key,"Disk changed before creation.")
        os.mkdir("s145",int("755",8))
        here=location(key)
        os.chdir("s145")
        st=os.stat(".")
        need((st.st_dev,st.st_ino)==here and not os.listdir("."),"New directory changed.")
        for name,blob in files:
            need(target()==key and location(key)==here,"Spare changed before write.")
            create_only(name,blob)
        need(location(key)==here,"New folder changed during installation.")
    finally:
        os.chdir(saved)

def stage(folder,confirm):
    files=payload(folder)
    before=guard()
    key=before[0]
    say("S145 restored FireWire spare, 1.40 Bash and support files verified.")
    say("Verified the 1.42 pair, 1.43 and 1.44 scripts, and both libbsm files.")
    say("Subtype 0 project marker requests libbsm, libgcc and libSystem in Apple launchd order.")
    say("Only /s145/libs and /s145/c.sh are staged. Apple launchd stays inactive.")
    if os.path.lexists(ROOT+"/s145"):
        say("Existing /s145. Verification only.")
    else:
        phrase="ADD s145 "+key[0]
        need(confirm(phrase),"Cancelled. No files created.")
        need(guard()==before,"Spare changed after confirmation.")
        install(key,files)
        say("New folder /s145 created on the spare.")
    check_folder(key,files)
    need(guard()==before,"Spare or boot files changed at readback.")
    say("S145 G4 READY. Boot files unchanged. G3 test pending.")

def prompt(phrase):
    say("Check the physical spare in Disk Utility. Keep the main SSD disconnected.")
    say("To add only /s145 on "+ROOT+", type exactly: "+phrase)
    say("Press Return without typing to cancel.")
    return sys.stdin.readline().rstrip("\r\n")==phrase

if __name__=="__main__":
    try:
        need(len(sys.argv)==1 and sys.platform=="darwin" and os.geteuid()==0
             and sys.stdin.isatty() and sys.byteorder=="big" and os.uname()[2].split(".")[0]=="9",
             "Use bash stage145.sh in Terminal on the Leopard G4.")
        folder=os.path.dirname(os.path.realpath(sys.argv[0]))
        need(os.stat(folder).st_dev==os.stat("/").st_dev,"Use the G4 internal disk.")
        os.umask(int("022",8))
        stage(folder,prompt)
    except Stop:
        say("STOP: "+str(sys.exc_info()[1]))
        sys.exit(1)
    except (OSError,IOError,struct.error,KeyboardInterrupt):
        say("STOP: Disk check or file operation interrupted. Leave the spare on the G4.")
        sys.exit(1)
