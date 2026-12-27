"""Sahara Leopard 2.12 PID1Args. Only the spare on the G4. Python 2.5+."""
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
    need(bus.startswith("FireWire"),"Use the restored FireWire spare after 2.10.")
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
    need(init_record(original)==0x103e8,"Original initializer changed.")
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
    for rel,h in PREVIOUS+PRIOR148+PRIOR149+PRIOR150+PRIOR151+PRIOR152+PRIOR153+PRIOR154+PRIOR155+PRIOR156+PRIOR157+PRIOR158+PRIOR159+PRIOR160+PRIOR161+PRIOR162+PRIOR163+PRIOR164+PRIOR165+PRIOR166+PRIOR167+PRIOR168+PRIOR169:
        checked(rel,dev,h)
    executable(ROOT+"/s145/libs")
    executable(ROOT+"/s148/all")
    executable(ROOT+"/s149/length")
    executable(ROOT+"/s150/copy")
    executable(ROOT+"/s151/poll")
    executable(ROOT+"/s152/level")
    executable(ROOT+"/s153/full")
    executable(ROOT+"/s154/buffered")
    executable(ROOT+"/s155/halves")
    executable(ROOT+"/s156/drained")
    executable(ROOT+"/s157/open")
    executable(ROOT+"/s158/open")
    executable(ROOT+"/s159/open")
    executable(ROOT+"/s160/ab")
    executable(ROOT+"/s161/ab")
    executable(ROOT+"/s162/ab")
    executable(ROOT+"/s163/ab")
    executable(ROOT+"/s164/ab")
    executable(ROOT+"/s165/scan")
    executable(ROOT+"/s166/length")
    executable(ROOT+"/s167/copy")
    executable(ROOT+"/s168/both")
    executable(ROOT+"/s169/early")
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


PRIOR169=(
    ("s169/late","5e62352abe058409a8f61b7dfd8664c15e4ce7c26d6ad017145f54285bda1a0c"),
    ("s169/early","bc4647b24986cbcc2b95f64df6a8e6b01048573fd68dd58458d9eeb3f07d3545"),
    ("s169/c.sh","8e475641a1f089a4ecb03673dae20aa6184fe0df4fda286d08eeda48aea2e757"))
PRIOR168=(
    ("s168/late","2b82df2913efdaf3b340a69a903113cdbf896d6d47ed48367cb41f6aec9fa041"),
    ("s168/both","0377084a2c67bd1777dbdd01415c206c0deb985b8171013fecd860e03f863248"),
    ("s168/c.sh","5ad99f036a826ef7dd716c733f007b9e8dfa6105e8bc63f65f4e3209a67319e9"))
PRIOR167=(
    ("s167/zero","e27d0f81ce04094caf6346b4e64123132c873e312ad9984814416f7fd190fcce"),
    ("s167/copy","d5bdbd5f8a303268b44ce7b94b331e35e895dfd6d3e8f85a7fd8c7fa187ec0ed"),
    ("s167/c.sh","6daee85ec429bc93a04aa3657fc2396da6cb520e582714b2be1cf4853533ff7a"))
PRIOR166=(
    ("s166/pid","5e63412375759128d09b08d166326f9e48a3d121f69a1c58c5d3917f6ada6710"),
    ("s166/length","3d2a1d717ebc6f34231987c886eb273c65c7ce6092ab95c82f3a2a7dc585ca6b"),
    ("s166/c.sh","cf662da537c907cad71df58b8381ca8e0f5b00029940aadac65023bb04f19f8c"))
PRIOR165=(
    ("s165/flag","f5b772aa4008f7cced95dc3a3df8a03c7c729b2dd94d84e4b1746a5b19ba1636"),
    ("s165/scan","4a83bd6f147db0fe2d7d0dc50fb50d252136d65bc8f75180c1e69dca727ae992"),
    ("s165/c.sh","855b53f626ee2bf1dd54ac60b39a259f1401b511fff576c6afc153a5ad398ab9"))
PRIOR164=(
    ("s164/ab","73cc88366cb693b713db97bb135eba83eacc55c817617073da1cd029ca7c49c8"),
    ("s164/ba","f5eb5f5c49eb75e666981fae9fc684684d802918a39ef75c5a82f5610cf727ca"),
    ("s164/c.sh","c547c2c379ac3421f89c5b61fd87fc3aab4201c49bc6bd7a35dc82b4599df8b4"))
PRIOR163=(
    ("s163/ab","4cd5a62892a86be2c207c9452e3ac4e2c53af312b5488d774e67b5a0b4bf89d8"),
    ("s163/ba","f3a49d7af80ac6e73dac000eaabd48c598810d4c8ac94c4594ca85745e43cd83"),
    ("s163/c.sh","be3a6e42303d2a33cc656e3480fa12c5b9ee8deaffa7bd0a98d7f24ec6e47403"))
PRIOR162=(
    ("s162/ab","87d9075208ae3774b92d584aebdf8886ebee69e8a9874c0424eef6f43f9ba919"),
    ("s162/ba","cfd3d6aaf9f854b0c1f28ba8196db7e5c07586680932dc5fa1a4f43708f2936a"),
    ("s162/c.sh","a2737e5ff3fde2c2aeb742c92d9b05200c63272d7e68e217fd89a12d88070113"))
PRIOR161=(
    ("s161/ab","d58aa09e990e436aa057bc7a4584652ce5fccc902596965f9249116c4881b57f"),
    ("s161/ba","f1310c536c3b82e0a468e6e354f50bd035530058da5b10e073cb0b95935ffcb3"),
    ("s161/c.sh","b334f5837b290b1845d5dba5d008b364c0e2b739da06392bc4f04af879b3ee97"))
PRIOR160=(
    ("s160/ab","95d0eb148f3896f02561a13ecf993c0d9faba684d48187257eade48332e0ddac"),
    ("s160/ba","e3f0ff0f794b86202b1bd5e5701222b2150c0d595c86ca5c7d19c4f4ada225ad"),
    ("s160/c.sh","905c58e2ffa27131c7ccb46813eb376f7ecf87331be6bf3124af7e31f6bda2b9"))
PRIOR159=(
    ("s159/open","74b9b72d3c97e508f82c85cee631b854bdaedadc72123ad7328411bf552ade6c"),
    ("s159/closed","e534ec0470176135c3dc5a8ba97c4ddb1af4b652b06df4d14ec6a0de4620db7d"),
    ("s159/c.sh","7dc1ed1e4e12b4c10592c84595ef1fa9345480a2c27377c54ba8c485b0d3e4e7"))
PRIOR158=(
    ("s158/open","4a18c72109c23fe3adc3187206ebe9bd5cf528948214f59421706c4bd81c798b"),
    ("s158/closed","1b6751d5d22c891ded22a2f8bba221c94fcd3240728fc2835c4e86b887d27077"),
    ("s158/c.sh","7ba5dcf607344ae579b809496f31bebc17b748958f1e9641c8fae8f6b71e13ed"))
PRIOR157=(
    ("s157/open","f426f8d2db61a07048695158ca0a0354d959aee07763602a55dec6f45d44fa0f"),
    ("s157/closed","7697b30a31a06e54f19717a0432e42e3bcfcb6dee3ce2b8d3ed9621f698ccdfb"),
    ("s157/c.sh","e01c48d4fc0503333347c4dbd2501a217d3d592f7ed6c92a5842acbbd7341564"))
PRIOR156=(
    ("s156/mid","bf10efc64d559b0af44a29b806c4bf4c2a7859c8060730aa9e633057a70c465c"),
    ("s156/drained","703a15d2cfcbd6c3b53a31f979261416752767b34be7ba98571a1f97588ba99a"),
    ("s156/c.sh","420f56d7e191bad4356a34830ddd39d64941a3507d023c6254605fc4cd579412"))
PRIOR155=(
    ("s155/halves","a7ebbfd7dba0245d3bdae5dbd637d406fc80deb6263de821581d3779b8c55fb7"),
    ("s155/singles","6ba5296bf9781e676f044578dad256e916931e9c21f453e001659703cd477548"),
    ("s155/c.sh","8dfc83bbb8d8650cc402b0d9fce7eda37dc24597f0573f0a6027d973611eacde"))
PRIOR154=(
    ("s154/empty","77ff9e7d55082fb77f6d1715f0a245b7762ba22b18d9d0e66945a3baa994fd93"),
    ("s154/buffered","3a076f926eb6054da4d1c7b6d87d52e4de68059434b0fd0b758b2196d977f060"),
    ("s154/c.sh","12585ba17c90be5d338931c6330a8338d07acc53be815396c256d13441b09481"))
PRIOR153=(
    ("s153/full","86e973fbeb30ec70e862e3aee68650ac4c9bd5ff73597214e2689934b7a14d7f"),
    ("s153/split","c22a80d564ec27ed5c89980ab20556fed228a98081f37799cb63223003cf1a86"),
    ("s153/c.sh","6f631845ef52fefa09f56611364223685de97cf924ba529a661516798c0a93cb"))
PRIOR152=(
    ("s152/level","4a7283af0ea64ed12ee2859d34cfca203431ec12bfcaa873331ac65205b5d295"),
    ("s152/once","a6ca01954bfd6ce88dafbfc27f7922544c26ff2babd1f1adf0a688cc8a45a02a"),
    ("s152/c.sh","b59013e0971960666c216635805b40aff3443d625afc21f7e1abc06e59b0ef97"))
PRIOR151=(
    ("s151/queue","f836cde35ce687d73df8445deff9bc3e16f5e34faa73db91a6d86dd8a717de88"),
    ("s151/poll","d271339207efb58ab70f7edd60199050036d7f814b35e9148877e19c83018edb"),
    ("s151/c.sh","13b6aaa649e09fa9d6981240132ee21647866bc1a9ace42cc4b24c92106bab32"))
PRIOR150=(
    ("s150/zero","6a0508dc37397dce26881749ad625b914ef91f1d9a4f189da2383e23b6451470"),
    ("s150/copy","605d4087ceb0cc3a4e965404f783c728a1d7950863e3ca188d3f0e9ac4ed8509"),
    ("s150/c.sh","8e55c95689843581f89453d5e84986e0f8bbb67d17198389c7e5d57685c2bd8b"))
PRIOR149=(
    ("s149/pid","161a7b8612b5544b8aa48478b27cf8e6a7b04d68c318b9d9f668754492704cf4"),
    ("s149/length","a320ff84860caadb9bbbe5a78ff15c1b8f882ff75d370970b7ca5a2c357e5310"),
    ("s149/c.sh","5578a105313b9cb3c2f7577895cade15f7fd5700db4c2bfa936eb0cc058be83d"))
PRIOR148=(
    ("s148/six","ed6d23489e1532d259240b48a49ab4464bbd4e559d805a3cebebe95e2745867c"),
    ("s148/all","15e95373a9c7ba724516d065b87de0aaff299f4dead540daaf1e62f71ecef363"),
    ("s148/c.sh","32f7ed32a613cc7501c75bb37f6c157af125d7f83b9ae6595cbfe1be492e5150"))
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


def field(name):
    return name.encode("ascii").ljust(16,ZERO)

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

def source_entries(dev):
    rows=[]
    versions=[]
    for spec in IMAGES:
        data,st=checked(spec[1],dev,spec[2])
        rows.append(read_names(data,spec))
        own,requests,regions,indices=metadata(header(data,spec[3],True)[2])
        versions.append((own,requests))
    need(version_check(versions)==7,"Changed dependency count.")
    need(tuple((a,b,c) for x,y,a,b,c in compare(rows))==
         tuple((a,b,0) for a,b in REFERENCE),"1.47 reference counts changed.")
    return rows[0][1]

BASH140='b88ce3a563049c8c0fee69c42fcca86e81fe5ec811a5a160cd4eec4afb5803bd'
def digest(blob):
    return hashlib.sha256(blob).hexdigest()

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

REPORT209=(
    ('s79/libbsm.dylib', 'cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c'),
    ('SaharaCompat07/patched/libgcc_s.1.dylib', '6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb'),
    ('SaharaCompat07/patched/libSystem.B.dylib', 'f54137696b352b5b436708a692e9aaedf8a2cc0119fcd757bd1e85a0f497fb07'),
    ('SaharaCompat07/patched/libmathCommon.A.dylib', '849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798'),
    ('s181/IOKit', 'a9873ed19faaa67b2c594f8128c32d83c522fd8ba0a89b705fd2e91ace09f8c6'),
    ('s181/CoreFoundation', '195623fab06b3323a12b2326795a2062e627e1c797afde982a0de943fadf607d'),
    ('s181/libedit.2.dylib', '9ab6dc01e9a0a6d2fbe9fd1ec11734bf709a4271e52876727df4446447ec160f'),
    ('s181/Security', '3bed632aa4e7b76caaccf9c3f3282e58861996a0e10365cc6ba39a0926439f45'),
    ('s181/libz.1.dylib', '99ba76891ef93167d7ae9c9f10251d0d7efacf92f130ed10af216f54b101a259'),
    ('s189/libicucore.A.dylib', '3bb20f11cd677c6eb51e937c44715524cf31c1d4b4cbf6bbf7d9ba33a55fa9b7'),
    ('s181/libobjc.A.dylib', '45ffef296bd1ab4db720adf0715aa18cb7bce68f0ec232dda876a3d121781a1e'),
    ('usr/lib/libauto.dylib', '07b23b40e81d5e5509f11f374cc43d685cfd69944d1928d9936b36d132a12ec4'),
    ('SaharaCompat07/patched/libncurses.5.4.dylib', '09f9242d22933ccd58cbccef0878c7c1d54d401afd407ba60e6c8703d429484d'),
    ('s181/libstdc++.6.dylib', 'a009f9b1e8920424d248ddfe9b35cc3a0eb0d5cba58b722ea438d5a738325c1c'),
    ('SaharaCompat07/patched/libiconv.2.dylib', '2ee09343e7f77fc7175b022537e597d4ada7584feab1cfd8127b7d74474a6eea'),
    ('bin/launchctl', '9993084f804dc9d30344040f738d8909c83d6cfd8b3924f6d70b2aba86efcb34'),
    ('bin/sh', '849e10d0502bc9a71670933ce21c221ab1b1531ae5448f68d2ae7afa0d5dae3d'),
    ('bin/bash', 'b88ce3a563049c8c0fee69c42fcca86e81fe5ec811a5a160cd4eec4afb5803bd'),
    ('s208/c.sh', '18af601ab46da847c6905a172a66f3130dbf37ad7cd47c46595cc57d0b384314'),
)

def check209(dev):
    for rel,sha in REPORT209:
        blob,st=checked(rel,dev,sha)
        if rel.startswith("bin/"):
            executable(ROOT+"/"+rel)
            need(st.st_nlink==1,"Changed helper links.")
    for folder in ("sbin","bin"):
        st=os.lstat(ROOT+"/"+folder)
        need(st.st_dev==dev and stat.S_ISDIR(st.st_mode) and
             stat.S_IMODE(st.st_mode)==int("755",8),"Changed directory "+folder)
    need(os.lstat(ROOT+"/sbin/"+ORIGINAL).st_nlink==1,"Original links changed.")
    need(build_ref(dev)[0]=="9L31b","Build reference changed.")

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
    check209(dev)
    need(target()==key,"Spare changed during checks.")
    return key,before

NUL=ZERO
# Standalone PowerPC entry point using Sahara's console and Darwin ABI.
# No Apple bytes are modified. No interpreter, child process or input loop.
BASE=4096
PAGE=8192
ENTRY=512
DATA=4608
def pack(*words):
    return struct.pack(">"+("I"*len(words)),*words)

def build_console(marker=False):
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
    push("console","/dev/console\x00".encode("ascii"))
    if marker:
        # Compare only known words. Never echo arbitrary argv or environment bytes.
        cases=(("/sbin/lctl.212","/bin/launchctl","launchctl"),
               ("bootstrap",),("-S","SingleUser"),("System",),("-s",))
        for key,msg in (
            ("ready","S212P C: launchctl path reached. Parent PID 1.\n"),
            ("count","S212P argc=0x"),
            ("hex","".join(["%02x"%i for i in range(256)])),
            ("newline","\n"),
            ("match","S212P D: all five arguments matched.\n"),
            ("other","S212P D: different argument layout.\n"),
            ("done","S212P HOLD. Diagnostic child only. Photograph screen.\n")):
            push(key,msg.encode("ascii"))
        for slot,words in enumerate(cases):
            for word in words+("<other>","<null>"):
                push((slot,word),("S212P argv[%d] = %s\n"%(slot,word)).encode("ascii"))
    else:
        for name,text in (
            ("target","/sbin/launchd.s212\x00"),
            ("argv0","/sbin/launchd\x00"),
            ("single","-s\x00"),
            ("libs","DYLD_PRINT_LIBRARIES=1\x00"),
            ("inits","DYLD_PRINT_INITIALIZERS=1\x00"),
            ("search","DYLD_LIBRARY_PATH=/s79:/SaharaCompat07/patched\x00"),
            ("region","DYLD_SHARED_REGION=avoid\x00"),
            ("prebind","DYLD_NO_FIX_PREBINDING=1\x00"),
            ("ready","S212P A: Sahara is PID 1. Console attached.\n"),
            ("hold","S212P STOP: kernel did not supply exactly -s. No handoff.\n"),
            ("handoff","S212P B: requesting /sbin/launchd.s212 -s as PID 1.\n"),
            ("failed","S212P STOP: exec returned errno 0x"),
            ("newline","\n"),
            ("hex","".join(["%02x"%i for i in range(256)]))):
            push(name,text.encode("ascii"))
        push("argv",pack(addr("argv0"),addr("single"),0))
        push("env",pack(addr("libs"),addr("inits"),addr("search"),addr("region"),addr("prebind"),0))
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
        require(8,5,"other")
        require(29,1,"other")
        code.append(0x81010018)
        require(8,0,"other")
        print_line("match")
        jump("done")
        label("other")
        print_line("other")
        label("done")
        print_line("done")
    else:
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

# The three trial files are local to the spare. The saved Apple file is read only.
BACKUP="Sahara-212-saved-supervisor"
STAGE="Sahara-212-staging"
CANDIDATE="launchd.s212"
MARKER="lctl.212"
MARKER_HASH="e900e64bb36ce162d8f025bc1a1e616386c0b12d32f8b08be44094f4da161256"
SLICE_HASH="ade94933f0f8c2c93658c09c7bdaa603c1d56b09e386ef77daa748afff6a67ee"
COPY_HASH="1b30e751e042a13a57977447e671b5abd8148c1c86b44b50379565a75fd72f15"
TRIAL_HASH="34ee14ccac2239d6b3638457b6fe310abfe40b04af8acb52de1a4438d9f0c8da"

def candidate(original,imports):
    need(digest(original)==APPLE,"The original is not the reference file.")
    sub,paths,b,requests=header(original,2,True)
    need(sub==10 and paths==[LOADER,BSM,GCC,SYSTEM] and len(b)==152656 and
         digest(b)==SLICE_HASH,"Unexpected PPC32 launchd slice.")
    # Preserve the instructions. Select generic PPC and redirect the
    # single helper pathname in this separate copy only.
    old="/bin/launchctl".encode("ascii")+NUL
    new=("/sbin/"+MARKER).encode("ascii")+NUL
    pos=0x1f2d0
    need(len(old)==len(new) and b.count(old)==1 and b.find(old)==pos and
         b[pos-1:pos]==NUL and new not in b,"Unexpected launchctl reference.")
    copy=b[:8]+pack(0)+b[12:pos]+new+b[pos+len(old):]
    need(len(copy)==len(b) and digest(copy)==COPY_HASH and
         copy[:11]+b[11:12]+copy[12:pos]+old+copy[pos+len(old):]==b,
         "Unexpected change to local candidate.")
    need(header(copy,2)==(0,paths) and init_record(copy)==0x103e8,"Candidate layout changed.")
    need(struct.unpack_from(">5I",copy,0x4c8)==(5,176,1,40,0x1b58),"Wrong entry point.")
    spec=("launchd","sbin/"+CANDIDATE,COPY_HASH,2,0,(BSM,GCC,SYSTEM))
    need(read_names(copy,spec)[1]==imports and len(imports)==212,"Changed candidate imports.")
    own,requests,regions,indices=metadata(copy)
    need(inspect_links(copy,imports,regions,indices)==(206,6,0,0),"Changed binding layout.")
    points=[]
    for off in range(0xb58,0x19d24,4):
        w=struct.unpack_from(">I",copy,off)[0]
        if (w>>26)==4 or ((w>>26)==31 and ((w>>1)&1023) in (103,231)):
            points.append(off+4096)
    need(points==[0xca18,0xca28,0xca2c,0xca38,0xca40,
                  0xcc00,0xcc10,0xcc24,0xcc2c,0xcc30],"Changed vector pattern list.")
    return copy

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

def disk_guard(identity):
    here=os.stat(".")
    need(target()==identity and (here.st_dev,here.st_ino)==identity[2:],
         "Volume or sbin directory changed.")
    for name in ("s126","s212","s210","sbin/Sahara-210-saved-supervisor",
                 "sbin/Sahara-210-staging","sbin/launchd.s210","sbin/lctl.210",
                 "sbin/Sahara-170-saved-supervisor",
                 "sbin/Sahara-170-staging","sbin/launchd.s170","sbin/"+TEMP,"sbin/"+SAVE,
                 "sbin/Sahara-130-saved-supervisor","sbin/Sahara-130-staging"):
        absent(name)
    need(identity[1].startswith("FireWire"),"Expected the FireWire spare.")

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
    return digest(data),st.st_ino,st.st_nlink

def auxiliary(name,dev,expected):
    # Unknown or partial extra files never authorize unlink or overwrite.
    try:
        info=entry(name,dev)
    except (Stop,OSError,IOError):
        return "unknown"
    if info and (info[0]!=expected or info[2]!=1):
        return "unknown"
    return info

def state(key):
    disk_guard(key)
    a=entry(ACTIVE,key[2])
    b=entry(BACKUP,key[2])
    c=auxiliary(CANDIDATE,key[2],COPY_HASH)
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
    return name,a,b,c,t,m

def require_state(key,name,a,b,c,t,m):
    need(state(key)==(name,a,b,c,t,m),"Unexpected trial state. Check status before proceeding.")

def preparation(key):
    before=state(key)
    need(before[0]=="BASELINE","Check requires a restored spare.")
    need(guard()[0]==key,"Device changed.")
    imports=source_entries(key[2])
    original,st=checked("sbin/"+ORIGINAL,key[2],APPLE)
    data=candidate(original,imports)
    boot=image_check()
    marker=marker_check()
    need(state(key)==before,"Spare changed during verification.")
    say("Build 9L31b, 2.08 wrapper, 2.11 helper and library hashes verified.")
    say("Saved launchd.original SHA256 "+APPLE)
    say("Local PPC32 candidate SHA256 "+digest(data))
    say("PPC subtype 10 to 0. Private copy requests /sbin/lctl.212 for /bin/launchctl.")
    say("Expected argc=5 with /sbin/lctl.212 bootstrap -S System -s.")
    say("The child compares fixed words and waits. No bootstrap or prompt expected.")
    say("Entry 0x1b58 and initializer 0x103e8 unchanged. 206 lazy and 6 non-lazy imports.")
    say("All 296 reference imports and 7 dependencies matched on disk.")
    say("WARNING: signature invalid on copy. Ten potential vector sites remain.")
    say("A loader rejection, illegal instruction, freeze or panic is possible.")
    say("PID 1 console SHA256 "+digest(boot))
    say("Static child marker SHA256 "+digest(marker))
    return data,boot,marker

def sync_disk():
    program="/bin/sync" if os.path.isfile("/bin/sync") else "/usr/bin/sync"
    need(subprocess.call([program])==0,"Sync failed. Do not boot.")

def create(name,data):
    need((name,digest(data)) in ((STAGE,TRIAL_HASH),(CANDIDATE,COPY_HASH),(MARKER,MARKER_HASH)),
         "Unexpected output.")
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
    say("Match the FireWire spare in Disk Utility. Keep the main SSD unplugged.")
    if action=="arm":
        say("ARM replaces only the spare's active supervisor until G4 restore.")
        say("Use only an expendable spare. Have the recovery instructions ready.")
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
    say("S212P STATUS "+name)
    if action=="status":
        say("Status only. No changes requested.")
        return
    if action in ("check","arm"):
        data,boot,marker=preparation(key)
        if action=="check":
            say("S212P CHECK COMPLETE. Memory only. Leave the spare on the G4.")
            return
        confirm(action,key)
        need(state(key)==before,"Target changed during confirmation.")
        need(preparation(key)==(data,boot,marker),"Inputs changed after confirmation.")
        need(state(key)==before,"Target changed before backup.")
        os.link(ACTIVE,BACKUP)
        sync_disk()
        pair=(SUP,a[1],2)
        require_state(key,"INTERRUPTED",pair,pair,None,None,None)
        c=create(CANDIDATE,data)
        sync_disk()
        require_state(key,"INTERRUPTED",pair,pair,c,None,None)
        m=create(MARKER,marker)
        sync_disk()
        require_state(key,"INTERRUPTED",pair,pair,c,None,m)
        t=create(STAGE,boot)
        sync_disk()
        require_state(key,"INTERRUPTED",pair,pair,c,t,m)
        need(guard()[0]==key,"Changed disk before switch.")
        source_entries(key[2])
        require_state(key,"INTERRUPTED",pair,pair,c,t,m)
        os.rename(STAGE,ACTIVE)
        sync_disk()
        require_state(key,"ARMED",t,a,c,None,m)
        checked("sbin/"+ORIGINAL,key[2],APPLE)
        disk_guard(key)
        say("S212P ARMED. Candidate, marker, Apple original and saved supervisor verified.")
        say("One isolated -s boot only. Manual G4 restore required.")
        return
    if name=="BASELINE":
        say("S212P BASELINE. Already restored.")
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
    say("S212P RESTORED. Original Sahara supervisor verified. Run status.")

def main():
    need(sys.platform=="darwin" and len(sys.argv)==2,"Use stage212.sh on the G4.")
    action=sys.argv[1]
    need(action in ("check","status","arm","restore"),"Unknown action.")
    need((os.geteuid()==0)==(action in ("arm","restore")),"Use the wrapper without sudo.")
    key=target()
    os.chdir(ROOT+"/sbin")
    os.umask(int("022",8))
    say("Sahara Leopard 2.12 PID1Args | G4 "+action)
    switch(action,key)

if __name__=="__main__":
    try:
        main()
    except (Stop,OSError,IOError,struct.error,OverflowError):
        err=sys.exc_info()[1]
        say("STOP. "+(str(err) if isinstance(err,Stop) else "Disk or file operation did not complete."))
        say("Do not boot. Leave the spare on the G4. Send the Terminal output.")
        sys.exit(1)
