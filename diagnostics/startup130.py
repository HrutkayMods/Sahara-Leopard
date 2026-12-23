"""Sahara 1.30. Read-only preflight and in-memory console model. Python 2.5 or later."""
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

EXPECTED = (
    ('libSystem.B.dylib',
     'fb6ace8c3e44e5219b0f25be6744f2d5049a87922d4044253785f77fc984e495',
     'f54137696b352b5b436708a692e9aaedf8a2cc0119fcd757bd1e85a0f497fb07'),
    ('libgcc_s.1.dylib',
     '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb',
     '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb'),
    ('libmathCommon.A.dylib',
     '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798',
     '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798'),
)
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

# The PPC32 cache path appears in the captured loader. Never follow /var.
CACHE = "private/var/db/dyld/dyld_shared_cache_ppc"
MAGIC = "dyld_v1     ppc\x00".encode("ascii")
LIBS = (BSM, GCC, SYSTEM, MATH)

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

def disk_info(dev):
    loader,st=checked(LOADER[1:],dev,DYLD)
    need(header(loader,7)==(10,[]) and MAGIC in loader and
         ("/var/db/dyld/dyld_shared_cache_ppc\x00").encode("ascii") in loader,
         "Unexpected loader reference.")
    say("Original launchd requests dyld, libbsm, libgcc and libSystem.")
    say("Verified PPC32 loader and its shared cache path string.")
    refs={BSM:MARKERS[3][1]}
    for path in (GCC,SYSTEM,MATH):
        refs[path]=[x[1] for x in EXPECTED if x[0]==os.path.basename(path)][0]
    requests={BSM:[GCC,SYSTEM], GCC:[SYSTEM], SYSTEM:[MATH], MATH:[]}
    files={}
    for path in LIBS:
        data,st=checked(path[1:],dev,refs[path])
        sub,deps=header(data,6)
        need(deps==requests[path],"Unexpected library requests in "+path)
        files[path]=(sub,st)
        say("Disk "+path+" verified, PPC32 subtype %d." % sub)
    return files

def read_at(f,size,offset,count):
    need(0<=offset<=size and 0<count<=size-offset,"Cache range outside file.")
    f.seek(offset)
    data=f.read(count)
    need(len(data)==count,"Incomplete cache read.")
    return data

def cache_index(f,size,details=False,index=None):
    raw=read_at(f,size,0,32)
    need(raw[:16]==MAGIC,"Unrecognized cache format. Expected PPC32 v1.")
    mo,mc,io,ic=struct.unpack(">4I",raw[16:])
    need(1<=mc<=32 and 1<=ic<=10000 and min(mo,io)>=32 and
         (mo+mc*32<=io or io+ic*32<=mo),"Unsupported cache tables.")
    maps=[]
    for i in range(mc):
        a,n,o,mx,ip=struct.unpack(">3Q2I",read_at(f,size,mo+i*32,32))
        need(0<n and a+n<=4294967296 and o+n<=size,"Unsupported cache mapping.")
        for start,count,off in maps:
            need((a+n<=start or start+count<=a) and (o+n<=off or off+count<=o),
                 "Ambiguous cache mappings.")
        maps.append((a,n,o))
    wanted=dict((name.encode("ascii"),name) for name in LIBS)
    records={}
    images={}
    rows=read_at(f,size,io,32*ic)
    for i in range(ic):
        addr,mtime,ino,po,pad=struct.unpack(">3Q2I",rows[i*32:i*32+32])
        need(32<=po<size,"Invalid cache name offset.")
        name=read_at(f,size,po,min(4096,size-po))
        end=name.find("\x00".encode("ascii"))
        need(end>0,"Incomplete cache name.")
        if index is not None:
            index.add(name[:end])
        path=wanted.get(name[:end])
        if path is None:
            continue
        need(path not in records,"Repeated startup library entry.")
        offsets=[o+addr-a for a,n,o in maps if a<=addr and addr+28<=a+n]
        need(len(offsets)==1,"Startup image is outside cache mappings.")
        magic,cpu,sub,kind,ncmds,total,flags=struct.unpack(">7I",read_at(f,size,offsets[0],28))
        need(magic==0xfeedface and cpu==18 and kind==6,"Unexpected cached PPC32 image header.")
        records[path]=(sub,mtime,ino)
        images[path]=addr
    if details:
        return records,maps,images
    return records

def compare(disk,records):
    lines=[]
    for path in LIBS:
        if path not in records:
            lines.append("Cache "+path+" not listed at this exact path.")
            continue
        sub,mt,ino=records[path]
        disk_sub,st=disk[path]
        def match(x,y):
            if x==0:
                return "unset"
            if x==y:
                return "same"
            return "different"
        relation="different"
        if sub==disk_sub:
            relation="same"
        lines.append("Cache %s subtype %d (%s), file ID %s, mtime %s." %
                     (path,sub,relation,match(ino,st.st_ino),match(mt,int(st.st_mtime))))
    return lines

# Exact references from the earlier project faultmap, not the 0.79A boot.
EARLY_INIT = int("90f52dc0",16)
EARLY_PC = int("90fecf20",16)
EARLY_LR = int("90ff2898",16)
TEXT_KEY = ("__TEXT","__text")
INIT_KEY = ("__DATA","__mod_init_func")

def word(data,off):
    need(0<=off and off+4<=len(data),"Incomplete PPC32 word.")
    return struct.unpack(">I",data[off:off+4])[0]

def vm_read(f,size,maps,addr,count):
    offsets=[o+addr-a for a,n,o in maps if a<=addr and addr+count<=a+n]
    need(len(offsets)==1,"Requested libSystem range has no unique cache mapping.")
    return read_at(f,size,offsets[0],count)

def layout(data,expected_sub):
    need(len(data)>=28,"Short libSystem header.")
    magic,cpu,sub,typ,n,total,flags=struct.unpack(">7I",data[:28])
    need(magic==0xfeedface and cpu==18 and sub==expected_sub and typ==6,
         "Wrong libSystem image.")
    end=28+total
    need(0<n<=4096 and 8*n<=total<=262144 and end<=len(data),"Bad command table.")
    pos=28
    spans={}
    uid=None
    for i in range(n):
        need(pos+8<=end,"Short load command.")
        cmd,length=struct.unpack(">2I",data[pos:pos+8])
        need(length>=8 and length%4==0 and pos+length<=end,"Bad load command size.")
        if cmd==27:
            need(length==24 and uid is None,"Unexpected image ID record.")
            uid=data[pos+8:pos+24]
        if cmd==1:
            need(length>=56,"Short PPC32 segment.")
            seg,va,vs,fo,fs,maxprot,prot,count,flags=struct.unpack(">16s8I",data[pos+8:pos+56])
            need(56+68*count==length and va+vs<=4294967296,"Bad segment range.")
            for j in range(count):
                off=pos+56+68*j
                sec,owner,addr,sz,loc=struct.unpack(">16s16s3I",data[off:off+44])
                for key in (TEXT_KEY,INIT_KEY):
                    if sec!=key[1].encode("ascii").ljust(16,"\x00".encode("ascii")):
                        continue
                    if owner!=key[0].encode("ascii").ljust(16,"\x00".encode("ascii")):
                        continue
                    need(seg==owner and key not in spans and va<=addr and
                         addr+sz<=va+vs and addr%4==0 and sz%4==0 and sz>0,
                         "Unexpected libSystem section.")
                    if key==TEXT_KEY:
                        need(prot&4 and sz<=4194304,"Unexpected code section.")
                    else:
                        need(sz==4,"Expected one initializer pointer.")
                    spans[key]=(addr,sz,loc,va)
        pos+=length
    need(pos==end and TEXT_KEY in spans and INIT_KEY in spans,
         "Expected both libSystem sections.")
    return spans,uid

def disk_text(blob,sub):
    # Both full file hashes are pinned. Check their PPC slice independently.
    need(header(blob,6)==(sub,[MATH]),"Unexpected libSystem dependencies.")
    need(word(blob,0)==0xcafebabe,"Expected universal libSystem.")
    parts=[]
    for i in range(word(blob,4)):
        pos=8+20*i
        cpu,kind,start,size,align=struct.unpack(">5I",blob[pos:pos+20])
        if cpu==18:
            parts.append(blob[start:start+size])
    need(len(parts)==1,"Expected one PPC32 libSystem slice.")
    image=parts[0]
    spans,uid=layout(image,sub)
    addr,length,off,base=spans[TEXT_KEY]
    slot=spans[INIT_KEY][2]
    need(off+length<=len(image) and word(image,slot)==addr,"Unexpected disk layout.")
    return image[off:off+length],uid

def references(dev):
    name,system_hash,overlay_hash=EXPECTED[0]
    first,st=checked(SYSTEM[1:],dev,system_hash)
    disk,uid=disk_text(first,10)
    del first
    other,stamp2=checked("SaharaCompat07/patched/"+name,dev,overlay_hash)
    overlay,unused=disk_text(other,0)
    need(len(disk)==len(overlay),"Reference lengths differ.")
    return disk,overlay,uid

def at(text,i):
    return 0<=i and i%4==0 and i+4<=len(text)

def count_sites(disk,overlay,cached):
    need(len(disk)==len(overlay)==len(cached) and len(disk)%4==0,
         "Different code lengths. Comparison inconclusive.")
    totals=[0,0,0]
    # Skip equal blocks; the references differ at only a few dozen sites.
    for start in range(0,len(disk),4096):
        if disk[start:start+4096]==overlay[start:start+4096]:
            continue
        for i in range(start,min(start+4096,len(disk)),4):
            a,b=disk[i:i+4],overlay[i:i+4]
            if a==b:
                continue
            v=cached[i:i+4]
            if v==a:
                totals[0]+=1
            elif v==b:
                totals[1]+=1
            else:
                totals[2]+=1
    return tuple(totals)

def diagnostics(disk,overlay,uid,cached,cache_uid,addr,init):
    same="unavailable"
    if uid is not None and cache_uid is not None:
        same="same" if uid==cache_uid else "different"
    say("libSystem disk and cache image IDs: "+same+".")
    need(same!="different","Different build IDs. Comparison inconclusive.")
    need(at(cached,init-addr),"Initializer outside cached code.")
    totals=count_sites(disk,overlay,cached)
    need(sum(totals)==96,"Unexpected reference difference count.")
    say("96 differing reference sites in libSystem code.")
    say("Cache matches by section offset: disk %d, overlay %d, neither %d." % totals)
    say("Earlier faultmap initializer matches cache pointer: "+("yes" if init==EARLY_INIT else "no")+".")
    for label,value in (("PC",EARLY_PC),("LR",EARLY_LR)):
        i=value-addr
        if not at(cached,i):
            say("Earlier "+label+" outside this cached code section.")
            continue
        a,b,c=disk[i:i+4],overlay[i:i+4],cached[i:i+4]
        result="neither"
        if c==a and c==b:
            result="both"
        elif c==a:
            result="disk only"
        elif c==b:
            result="overlay only"
        offsets=[k for k in range(i-32,i+33,4) if k!=i and at(cached,k)]
        equal=sum(1 for k in offsets if disk[k:k+4]==cached[k:k+4])
        say("Earlier %s site matches %s. Nearby disk words equal: %d/%d." %
            (label,result,equal,len(offsets)))

def inspect_text(f,size,maps,image,refs):
    head=vm_read(f,size,maps,image,28)
    length=word(head,20)
    need(0<length<=262144,"Unexpected cache header size.")
    spans,uid=layout(vm_read(f,size,maps,image,28+length),10)
    addr,sz,unused,base=spans[TEXT_KEY]
    need(base==image and addr>=base+28+length,"Unexpected cached code location.")
    code=vm_read(f,size,maps,addr,sz)
    init=word(vm_read(f,size,maps,spans[INIT_KEY][0],4),0)
    diagnostics(refs[0],refs[1],refs[2],code,uid,addr,init)

# Fixed paths only. Never execute a program or follow a dependency on the clone.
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

def describe(rel,blob,index):
    sub,paths,image,requests=header(blob,2,True)
    loader=[name for cmd,name in requests if cmd==14]
    need(loader==[LOADER.encode("ascii")],"Expected one system loader.")
    deps=set([name for cmd,name in requests if cmd!=14])
    labels=[path for path in LIBS+EXTRA if path.encode("ascii") in deps]
    names=[path.split("/")[-1] for path in labels]
    hits=len(deps.intersection(index))
    say("/%s PPC32 subtype %d. Direct library paths in cache %d/%d." %
        (rel,sub,hits,len(deps)))
    say("  Known names: %s. Other paths: %d." %
        (", ".join(names) or "none",len(deps)-len(labels)))
    say("  libSystem request: "+("yes" if SYSTEM.encode("ascii") in deps else "no")+".")
    if rel in ("sbin/launchd.original","bin/launchctl"):
        found=fixed_strings(image)
        if found is None:
            say("  No standard string section.")
        else:
            say("  Selected strings: "+(", ".join(found) or "none")+".")
    return hashlib.sha256(image).digest(),deps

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

def preflight(dev,index):
    say("Single-user startup candidates. Only launchd.original is compared with a known hash in this group.")
    blob,st=checked("sbin/launchd.original",dev,APPLE)
    describe("sbin/launchd.original",blob,index)
    observed={}
    results={}
    skipped=[]
    for rel in TOOLS:
        try:
            blob,state=read_tool(dev,rel)
            results[rel]=describe(rel,blob,index)
            observed[rel]=state
        except (Stop,IOError,OSError,struct.error,OverflowError):
            why="unavailable"
            if isinstance(sys.exc_info()[1],Stop):
                why=str(sys.exc_info()[1])
            say("Unconfirmed /"+rel+": "+why)
            skipped.append(rel)
    if "bin/sh" in results and "bin/bash" in results:
        sh=results["bin/sh"]
        bash=results["bin/bash"]
        say("sh versus bash PPC32 content: "+("same" if sh[0]==bash[0] else "different")+".")
        say("sh versus bash direct library sets: "+("same" if sh[1]==bash[1] else "different")+".")
    say("Static references do not establish execution order, runtime loading or a working prompt.")
    return observed,skipped

def recheck(dev,observed):
    for rel in TOOLS:
        if rel in observed:
            st,why=inspect_file(rel,dev)
            need(st is not None and stamp(st)==observed[rel],"Tool changed during inspection: "+rel)

# Check only fixed library names. Never follow a link or print an unfamiliar path.
def launchctl_paths(dev,index):
    data,observed=read_tool(dev,"bin/launchctl")
    sub,paths,image,requests=header(data,2,True)
    direct=set([name for cmd,name in requests if cmd!=14])
    missing=direct.difference(index)
    fixed=LIBS+EXTRA+("/usr/lib/libutil.dylib","/usr/lib/libz.1.dylib",
        "/usr/lib/libsqlite3.dylib","/usr/lib/libresolv.9.dylib",
        "/usr/lib/libxml2.2.dylib","/usr/lib/libcups.2.dylib",
        "/usr/lib/libobjc.A.dylib","/usr/lib/libcrypto.0.9.7.dylib",
        "/usr/lib/libcrypto.0.9.8.dylib","/usr/lib/libstdc++.6.dylib",
        "/usr/lib/libffi.dylib","/usr/lib/libauditd.0.dylib",
        "/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit",
        "/System/Library/Frameworks/SystemConfiguration.framework/Versions/A/SystemConfiguration")
    say("launchctl direct paths without an exact cache entry: %d." % len(missing))
    for path in fixed:
        raw=path.encode("ascii")
        if raw not in missing:
            continue
        missing.remove(raw)
        st,why=inspect_file(path[1:],dev)
        if st is not None:
            why="regular file present"
        say("  "+path+" - "+why)
    say("  Other unmatched paths withheld: %d." % len(missing))
    recheck(dev,{"bin/launchctl":observed})
    return observed

def inspect_cache(dev,disk):
    refs=references(dev)
    say("Verified system and Sahara overlay libSystem references.")
    f,st=open_input(CACHE,dev,2147483647)
    try:
        index=set()
        records,maps,images=cache_index(f,st.st_size,True,index)
        need(len(records)==4,"Expected all four startup paths from 1.27.")
        for line in compare(disk,records):
            say(line)
        inspect_text(f,st.st_size,maps,images[SYSTEM],refs)
        stable(f,CACHE,st)
    finally:
        f.close()
    say("Earlier faultmap addresses are separate from the 0.79A boot.")
    return index,stamp(st)

def run():
    say("Read-only clone preflight.")
    identity=target()
    dev=identity[2]
    before=baseline(dev)
    say("Restored supervisor, Apple original and s79 verified.")
    say("Supervisor contains shared-region avoid and patched library settings.")
    disk=disk_info(dev)
    need(target()==identity,"Volume changed before cache check.")
    index,cache_stamp=inspect_cache(dev,disk)
    need(target()==identity,"Volume changed before tool check.")
    observed,skipped=preflight(dev,index)
    if not skipped:
        need(launchctl_paths(dev,index)==observed["bin/launchctl"],"launchctl changed.")
    recheck(dev,observed)
    need(stamp(os.lstat(ROOT+"/"+CACHE))==cache_stamp,"Cache changed.")
    need(target()==identity and before==baseline(dev),"Volume or boot files changed.")
    for path in LIBS:
        need(stamp(os.lstat(ROOT+path))==stamp(disk[path][1]),"Library changed.")
    need(target()==identity,"Volume changed at completion.")
    say("Boot files rechecked.")
    need(not skipped,"Some candidate files could not be checked. Leave the spare unchanged.")
    say("Inspection complete. Three candidate programs read. No boot settings changed.")
    say("Disk evidence only. Runtime cache use and Apple PID 1 execution remain unknown.")
    return identity

# Standalone PowerPC entry point using Sahara's console and Darwin ABI.
# No Apple bytes are modified. No interpreter, child process or input loop.
BASE=4096
PAGE=8192
ENTRY=512
DATA=4608
def pack(*words):
    return struct.pack(">"+("I"*len(words)),*words)

def build_console():
    strings={}
    const=[]
    def push(name,value):
        at=sum(len(c) for c in const)
        pad=(-at)%4
        const.append(NUL*pad)
        strings[name]=(BASE+DATA+at+pad,len(value))
        const.append(value)
    def addr(name):
        return strings[name][0]
    for name,text in (
        ("console","/dev/console\x00"),
        ("target","/sbin/launchd.original\x00"),
        ("argv0","/sbin/launchd\x00"),
        ("single","-s\x00"),
        ("libs","DYLD_PRINT_LIBRARIES=1\x00"),
        ("inits","DYLD_PRINT_INITIALIZERS=1\x00"),
        ("ready","S130 A: Sahara is PID 1. Console attached.\n"),
        ("hold","S130 STOP: kernel did not supply exactly -s. No handoff.\n"),
        ("handoff","S130 B: requesting Apple launchd.original -s as PID 1.\n"),
        ("failed","S130 STOP: exec returned errno 0x"),
        ("newline","\n"),
        ("hex","".join(["%02x"%i for i in range(256)]))):
        push(name,text.encode("ascii"))
    push("argv",pack(addr("argv0"),addr("single"),0))
    push("env",pack(addr("libs"),addr("inits"),0))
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
    # Static 32-bit Mach-O startup stack: argc, argv[0], argv[1], NULL.
    code.append(0x81010000)
    require(8,2,"hold")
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
    pz=struct.pack(">2I16s8I",1,56,"__PAGEZERO".encode("ascii"),0,BASE,0,0,0,0,0,0)
    text=struct.pack(">2I16s8I",1,192,"__TEXT".encode("ascii"),BASE,PAGE,0,PAGE,5,5,2,0)
    for sec,off,sz,flags in (("__text",ENTRY,len(raw),0x80000400),("__const",DATA,PAGE-DATA,0)):
        text+=struct.pack(">16s16s9I",sec.encode("ascii"),"__TEXT".encode("ascii"),
                          BASE+off,sz,off,2,0,0,flags,0,0)
    cmds=pz+text+pack(5,176,1,40,BASE+ENTRY,*([0]*39))
    head=pack(0xfeedface,18,0,2,3,len(cmds),1)+cmds
    tail="".encode("ascii").join(const)
    need(len(head)<=ENTRY and ENTRY+len(raw)<=DATA and DATA+len(tail)<=PAGE,"Image overflow.")
    return (head.ljust(ENTRY,NUL)+raw).ljust(DATA,NUL)+tail.ljust(PAGE-DATA,NUL)

TRIAL_HASH="f693af5d888eb550b9bf3ed2649e116eb6637775c764df18769103fe5afc5606"
BACKUP="Sahara-130-saved-supervisor"
STAGE="Sahara-130-staging"
def image_check():
    data=build_console()
    need(len(data)==8192 and hashlib.sha256(data).hexdigest()==TRIAL_HASH and
         header(data,2)==(0,[]),"Generated console image differs. Check failed.")
    return data
