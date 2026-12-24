"""Sahara 1.47. Read-only PPC32 binding metadata check for Python 2.5 and newer."""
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

# Only the files identified by 1.45 C are used for the symbol comparison.
# The G4 reads them as data. The report contains counts, not file contents.
PREVIOUS=(
    ("s145/libs","7745dea7a6da581c09e49dfd500920d3759eeeefba7d187f77bfe19c07e0a776"),
    ("s145/c.sh","a8000a285b144372e3791325d6a043f305a4bc0143957b1f454de5147d8c250b"))
IMAGES=(
    ("launchd","sbin/"+ORIGINAL,APPLE,2,10,(BSM,GCC,SYSTEM)),
    ("libbsm",MARKERS[2][0],MARKERS[2][1],6,0,(GCC,SYSTEM)),
    ("libgcc",SUPPORT[3][0],SUPPORT[3][1],6,0,(SYSTEM,)),
    ("libSystem",SUPPORT[2][0],SUPPORT[2][1],6,0,(MATH,)),
    ("libmathCommon",SUPPORT[4][0],SUPPORT[4][1],6,0,()))
# The Leopard G4 Python lacks tuple.index(). Map each library to
# its row in IMAGES once, including libraries with no direct imports.
PROVIDERS=dict((path,i) for i,path in enumerate((None,BSM,GCC,SYSTEM,MATH)) if i)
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

def read_names(data,spec):
    label,rel,digest,kind,cpu,deps=spec
    sub,paths,b,req=header(data,kind,True)
    expected=[(12,name.encode("ascii")) for name in deps]
    if label=="libSystem":
        expected=[(0x8000001f,MATH.encode("ascii"))]  # LC_REEXPORT_DYLIB
    if kind==2:
        expected.insert(0,(14,LOADER.encode("ascii")))
    need(sub==cpu and req==expected,"Unexpected library order for "+label)
    off,strings,size,ext,und,count=tables(b)
    exports=set()
    imports=[]
    for i in range(ext,count):
        idx,t,sect,desc,value=struct.unpack_from(">IBBHI",b,off+12*i)
        need(0<idx<size,"Symbol name outside string table.")
        start=strings+idx
        end=b.find(ZERO,start,strings+size)
        need(start<end and end-start<=4096,"Bad symbol name.")
        name=b[start:end]
        if i<und:
            need((t==15 and sect>0) or (t==3 and sect==0),"Unsupported export type.")
            need(name not in exports,"Duplicate export.")
            exports.add(name)
        else:
            need(t==1 and sect==0 and value==0,"Unsupported undefined entry.")
            ordinal=desc>>8
            need(1<=ordinal<=len(deps),"Cannot assign import to a direct library.")
            need((desc&255) in (0,1),"Unexpected reference flags.")
            imports.append((deps[ordinal-1],name,desc&1))
    return exports,imports

def compare(rows):
    need(len(rows)==len(IMAGES),"Incomplete set of libraries.")
    results=[]
    for i,row in enumerate(rows):
        label=IMAGES[i][0]
        counts=dict((path,[0,0,0]) for path in IMAGES[i][5])
        for path,name,lazy in row[1]:
            need(path in counts and path in PROVIDERS,"Unexpected import target.")
            provider=PROVIDERS[path]
            counts[path][lazy]+=1
            if name not in rows[provider][0]:
                counts[path][2]+=1
        for path in IMAGES[i][5]:
            direct,lazy,missing=counts[path]
            results.append((label,IMAGES[PROVIDERS[path]][0],direct,lazy,missing))
    return results

# Legacy big-endian PPC32 metadata only. Never apply relocations.
REFERENCE=((0,2),(0,2),(6,202),(0,0),(0,46),(1,14),(5,18))

def record_name(b,p,length):
    need(length>=24,"Short library record.")
    offset,stamp_id,current,compat=struct.unpack_from(">4I",b,p+8)
    need(24<=offset<length,"Invalid library record offset.")
    start=p+offset
    end=b.find(ZERO,start,p+length)
    need(end>start,"Unterminated library record.")
    return b[start:end],current,compat

def metadata(b):
    # The enclosing Mach-O reader already validated the command ranges.
    n,total=struct.unpack_from(">2I",b,16)
    p=28
    own=None
    requests=[]
    regions={}
    indices=None
    for i in range(n):
        cmd,length=struct.unpack_from(">II",b,p)
        if cmd==13:
            need(own is None,"Duplicate library ID.")
            own=record_name(b,p,length)
        elif cmd in (12,0x8000001f):
            requests.append(record_name(b,p,length))
        elif cmd==11:
            need(length==80 and indices is None,"Invalid dynamic symbol command.")
            indices=struct.unpack_from(">4I",b,p+56)
        elif cmd==1:
            need(length>=56,"Short segment.")
            count=struct.unpack_from(">I",b,p+48)[0]
            need(56+68*count==length,"Unexpected section count.")
            for j in range(count):
                q=p+56+68*j
                flags,first,stride=struct.unpack_from(">3I",b,q+56)
                kind=flags&255
                if kind not in (6,7,8):
                    continue
                size,filepos=struct.unpack_from(">2I",b,q+36)
                if kind!=8:
                    stride=4
                need(kind not in regions and stride>0 and size%stride==0 and
                     filepos>=28+total and filepos+size<=len(b),"Unexpected pointer or stub section.")
                regions[kind]=(first,size//stride)
        p+=length
    need(indices is not None,"Missing dynamic symbol command.")
    return own,requests,regions,indices

def inspect_links(b,imports,regions,indices):
    off,strings,size,ext,und,count=tables(b)
    start,nind,rel,nrel=indices
    need(und+len(imports)==count,"Import count changed.")
    need(nind<=65536 and nrel<=65536 and start%4==rel%4==0 and
         start+4*nind<=len(b) and rel+8*nrel<=len(b),"Invalid linkage table bounds.")
    groups={6:(),7:(),8:()}
    cursor=0
    for first,n,kind in sorted((first,n,k) for k,(first,n) in regions.items()):
        need(first==cursor and first+n<=nind,"Gap or overlap in indirect symbols.")
        if n:
            groups[kind]=struct.unpack_from(">%dI"%n,b,start+4*first)
        cursor+=n
    need(cursor==nind,"Unassigned indirect symbols.")
    need(groups[7]==groups[8],"Lazy pointers and stubs disagree.")
    lazy=set()
    plain=set()
    relocated=set()
    for kind in (6,7):
        for index in groups[kind]:
            if index==0x80000000 or index<und:
                continue
            need(index<count,"Invalid indirect symbol index.")
            if kind==7:
                lazy.add(index)
            else:
                plain.add(index)
    for i in range(nrel):
        address,info=struct.unpack_from(">II",b,rel+i*8)
        # This set uses non-scattered, external, vanilla 32-bit entries.
        need(address<0x80000000 and (info&255)==0x50,"Unsupported external relocation.")
        index=info>>8
        need(index<count,"Relocation outside symbol table.")
        if index>=und:
            relocated.add(index)
    expected_lazy=set(und+i for i,item in enumerate(imports) if item[2])
    expected_plain=set(range(und,count))-expected_lazy
    need(lazy==expected_lazy,"Lazy imports differ from stub references.")
    need(plain.issubset(expected_plain),"Non-lazy pointers include lazy imports.")
    need((plain | relocated)-lazy==expected_plain,"A non-lazy import lacks a reference.")
    return len(lazy),len(plain),len(relocated),len(relocated-lazy-plain)

def version_check(recs):
    need(len(recs)==len(IMAGES),"Missing version records.")
    edges=0
    for i,spec in enumerate(IMAGES):
        own,requests=recs[i]
        if i==0:
            need(own is None,"Unexpected executable ID.")
        else:
            need(own is not None and PROVIDERS.get(own[0].decode("ascii"))==i,
                 "Unexpected library ID.")
            need(0<own[2]<=own[1],"Invalid provider version range.")
        need(len(requests)==len(spec[5]),"Incorrect dependency count.")
        for path,request in zip(spec[5],requests):
            provider=recs[PROVIDERS[path]][0]
            need(provider is not None and request[0]==path.encode("ascii") and
                 provider[0]==request[0],"Library ID and install name disagree.")
            need(0<request[2]<=request[1] and provider[1]>=request[2],
                 "Library current version below requested minimum.")
            edges+=1
    return edges


def scan():
    key=target()
    dev=key[2]
    for rel in ("sbin/Sahara-130-saved-supervisor","sbin/Sahara-130-staging"):
        absent(rel)
    first=baseline(dev)
    checked("usr/lib/dyld",dev,DYLD)
    for rel,digest in PREVIOUS:
        checked(rel,dev,digest)
    rows=[]
    seen=[]
    versions=[]
    coverage=[]
    for spec in IMAGES:
        rel,digest=spec[1:3]
        data,st=checked(rel,dev,digest)
        seen.append((rel,stamp(st)))
        rows.append(read_names(data,spec))
        b=header(data,spec[3],True)[2]
        own,requests,regions,indices=metadata(b)
        versions.append((own,requests))
        coverage.append(inspect_links(b,rows[-1][1],regions,indices))
    results=compare(rows)
    need(tuple((a,b) for x,y,a,b,c in results)==REFERENCE,"1.46A counts changed.")
    edges=version_check(versions)
    for rel,prior in seen:
        need(stamp(os.lstat(ROOT+"/"+rel))==prior,"File changed during scan.")
    need(target()==key and baseline(dev)==first,"Disk or startup files changed.")
    say("S147 G4 static check. Spare, 1.45 files and five PPC32 images verified.")
    say("Apple launchd subtype 10. Four library images subtype 0.")
    say("Consumer -> provider   non-lazy / lazy / missing")
    for label,provider,normal,lazy,missing in results:
        say("%s -> %s   %d / %d / %d"%(label,provider,normal,lazy,missing))
    for title,subset in (("launchd",results[:3]),("Libraries",results[3:])):
        total=sum(a+b for x,y,a,b,c in subset)
        misses=sum(c for x,y,a,b,c in subset)
        say("%s matched %d of %d import entries."%(title,total-misses,total))
    need(not any(c for x,y,a,b,c in results),"Unmatched names. Keep the report.")
    say("Library IDs and minimum versions matched for %d dependencies."%edges)
    say("Imports by reference type: lazy pairs / non-lazy pointers / external relocations / relocation only")
    for i,row in enumerate(coverage):
        say("%s   %d / %d / %d / %d"%((IMAGES[i][0],)+row))
    covered=sum(a+b+d for a,b,c,d in coverage)
    need(covered==sum(len(row[1]) for row in rows),"Coverage total changed.")
    say("Accounted for %d import entries. Relocation counts can overlap pointer counts."%covered)
    say("S147 CHECK COMPLETE. Static check only. No spare writes or startup attempt.")

if __name__=="__main__":
    try:
        need(len(sys.argv)==1 and sys.platform=="darwin" and os.geteuid()!=0
             and sys.byteorder=="big" and os.uname()[2].split(".")[0]=="9",
             "Run bash stage147.sh on the Leopard G4 as a normal user.")
        scan()
    except Stop:
        say("STOP: "+str(sys.exc_info()[1]))
        sys.exit(1)
    except (OSError,IOError,struct.error,UnicodeError,KeyboardInterrupt):
        say("STOP: Could not finish reading the spare. Keep it on the G4.")
        sys.exit(1)
