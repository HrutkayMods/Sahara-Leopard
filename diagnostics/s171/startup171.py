"""Sahara Leopard 1.71 StartupDeps. Read-only G4 inventory. Python 2.5+."""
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


def word(data,off):
    return struct.unpack(">I",data[off:off+4])[0]

TOOLS = ("bin/launchctl","bin/sh","bin/bash")
MARKS = ("/bin/launchctl","bootstrap","SingleUser","Going to single-user mode",
         "/dev/console","/bin/sh","/bin/bash","/etc/rc","/etc/rc.boot",
         "/etc/rc.common","/etc/rc.single","/etc/rc.singleuser")
EXTRA = ("/usr/lib/libncurses.5.4.dylib","/usr/lib/libiconv.2.dylib",
         "/usr/lib/libedit.2.dylib","/usr/lib/libxml2.2.dylib",
         "/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation",
         "/System/Library/Frameworks/Security.framework/Versions/A/Security")
NUL="\x00".encode("ascii")

def fixed_strings(image):
    # Only complete strings in the PowerPC __TEXT,__cstring section.
    pos=28
    end=28+word(image,20)
    need(end<=len(image),"Incomplete executable header.")
    found=[]
    visited=False
    for i in range(word(image,16)):
        need(pos+8<=end,"Short executable command.")
        length=word(image,pos+4)
        need(8<=length<=end-pos,"Bad executable command.")
        if word(image,pos)==1:
            need(length>=56,"Short executable segment.")
            count=word(image,pos+48)
            need(56+68*count==length,"Bad executable section count.")
            for j in range(count):
                p=pos+56+68*j
                if image[p:p+16]!="__cstring".encode("ascii").ljust(16,NUL):
                    continue
                label="__TEXT".encode("ascii").ljust(16,NUL)
                if image[p+16:p+32]!=label:
                    continue
                need(not visited and image[pos+8:pos+24]==label,"Ambiguous string section.")
                visited=True
                off=word(image,p+40)
                size=word(image,p+36)
                seg_start=word(image,pos+32)
                seg_end=seg_start+word(image,pos+36)
                need(end<=off and seg_start<=off and off+size<=seg_end<=len(image),
                     "String data outside segment.")
                strings=NUL+image[off:off+size]
                for mark in MARKS:
                    if NUL+mark.encode("ascii")+NUL in strings:
                        found.append(mark)
        pos+=length
    need(pos==end,"Executable command count mismatch.")
    if not visited:
        return None
    return found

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
BY_NAME=dict((p.encode("ascii"),p) for p in LIBRARIES)
ABSENT=("sbin/"+SAVE,"sbin/"+TEMP,"s126","sbin/Sahara-130-saved-supervisor",
        "sbin/Sahara-130-staging","sbin/Sahara-170-saved-supervisor",
        "sbin/Sahara-170-staging","sbin/launchd.s170")
PINS=(("sbin/"+ACTIVE,SUP),("sbin/"+ORIGINAL,APPLE),("usr/lib/dyld",DYLD),
      ("bin/bash",BASH140))+MARKERS[:3]+SUPPORT+PRIOR169
PROGRAMS=("sbin/"+ORIGINAL,)+TOOLS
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
        if rel in ("sbin/"+ACTIVE,"sbin/"+ORIGINAL,"bin/bash"):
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

def model(sub):
    if sub in (0,9):
        return "listed"
    if sub==10:
        return "excluded"
    return "unclassified"

def inventory(rel,blob):
    need(rel in PROGRAMS,"Unexpected program.")
    sub,paths,image,requests=header(blob,2,True)
    need([x for cmd,x in requests if cmd==14]==[LOADER.encode("ascii")],
         "Unexpected loader in "+rel)
    deps=[(cmd,name) for cmd,name in requests if cmd!=14]
    need(1<=len(deps)<=64 and len(set([x for c,x in deps]))==len(deps),
         "Unexpected direct library table in "+rel)
    need(SYSTEM.encode("ascii") in [x for c,x in deps],"No libSystem in "+rel)
    return sub,deps,fixed_strings(image) or []

def probe(rel,dev,observed):
    st,why=inspect_file(rel,dev)
    signature=(st and stamp(st),why)
    need(rel not in observed or observed[rel]==signature,"Input changed between reads.")
    observed[rel]=signature
    if st is None:
        return why
    if st.st_size>LIMIT or st.st_size==0:
        return "size outside bounds"
    blob,signature=read_local(rel,dev)
    need(signature==stamp(st),"Library changed during inspection.")
    try:
        sub=header(blob,6)[0]
    except Stop:
        return "no validated PPC32 dylib"
    return "%d %s"%(sub,model(sub))

def describe_library(cmd,name,dev,observed):
    # Compare actual candidates, without guessing dyld search order or cache use.
    path=BY_NAME.get(name)
    kind={12:"regular",0x80000018:"weak",0x8000001f:"re-export",
          0x80000023:"upward",0x20:"lazy"}[cmd]
    if path is None:
        # Print only conventional Apple library names. Never follow an unknown name.
        label="unrecognized path"
        if re.match(r"^/usr/lib/lib[A-Za-z0-9_.+-]{1,64}\.dylib\Z".encode("ascii"),name):
            label=name.decode("ascii")
        say("  %s [%s] outside inventory, uninspected"%(label,kind))
        return
    leaf=path.rsplit("/",1)[-1]
    disk=probe(path[1:],dev,observed)
    first=probe("s79/"+leaf,dev,observed)
    second=probe("SaharaCompat07/patched/"+leaf,dev,observed)
    say("  %s [%s]"%(path,kind))
    say("    disk=%s | s79=%s | patched=%s"%(disk,first,second))

def scan():
    before=guard()
    dev=before[0][2]
    seen={}
    say("S171 G4. Restored supervisor and selected inputs verified.")
    say("PPC750 model from 1.31. Subtypes 0 and 9 listed, 10 excluded.")
    say("Direct files only. Compare disk with /s79 and /SaharaCompat07/patched.")
    for rel in PROGRAMS:
        blob,sig=read_local(rel,dev)
        executable(ROOT+"/"+rel)
        seen[rel]=(sig,"regular")
        sub,deps,marks=inventory(rel,blob)
        say("/%s PPC32 subtype %d %s, direct requests %d"%(rel,sub,model(sub),len(deps)))
        say("  File SHA256 "+digest(blob))
        if rel in ("sbin/"+ORIGINAL,"bin/launchctl"):
            say("  Fixed strings: "+(", ".join(marks) or "none"))
        for cmd,name in deps:
            describe_library(cmd,name,dev,seen)
    for rel,observed in seen.items():
        st,why=inspect_file(rel,dev)
        need((st and stamp(st),why)==observed,"Input changed. Discard results.")
    need(guard()==before,"Baseline changed. Discard results.")
    say("S171 CHECK COMPLETE. Inventory only. No trial or writes to the spare.")
    say("The 1.70 trial used a separate subtype 0 launchd copy.")
    say("These files cannot identify the failing process or confirm runtime loading.")

if __name__=="__main__":
    try:
        need(sys.platform=="darwin" and os.geteuid()!=0 and len(sys.argv)==1,
             "Use bash stage171.sh as a normal G4 user.")
        scan()
    except (Stop,OSError,IOError,struct.error,OverflowError):
        err=sys.exc_info()[1]
        say("STOP. "+(str(err) if isinstance(err,Stop) else "File check failed. Discard results."))
        sys.exit(1)
