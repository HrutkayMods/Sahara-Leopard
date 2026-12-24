"""Sahara 1.69. FireWire spare initializer pipe test for Python 2.5 and newer."""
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
    for rel,h in PREVIOUS+PRIOR148+PRIOR149+PRIOR150+PRIOR151+PRIOR152+PRIOR153+PRIOR154+PRIOR155+PRIOR156+PRIOR157+PRIOR158+PRIOR159+PRIOR160+PRIOR161+PRIOR162+PRIOR163+PRIOR164+PRIOR165+PRIOR166+PRIOR167+PRIOR168:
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


PAGE=4096
ENTRY=1280
INIT=2304
STATE=2*PAGE+848
RESULT=STATE+4
READER=STATE+8
WRITER=STATE+12
INITPTR=STATE+16
MESSAGE=3840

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

def request(cmd,name):
    raw=name.encode("ascii")+ZERO
    raw=raw.ljust((len(raw)+3)&~3,ZERO)
    if cmd==14:
        return words(cmd,12+len(raw),12)+raw
    current=7274756 if name==SYSTEM else 65536
    return words(cmd,24+len(raw),24,2,current,65536)+raw

CALLS=(("_calloc",23),("_free",44),("_memcpy",121),("_getpid",53),("_strlen",184),("_close$UNIX2003",26),("_kevent",69),("_kqueue",70),("_pipe",135),
       ("_read$UNIX2003",149),("_write$UNIX2003",211))

def scan_slots():
    # Each iteration advances r7 by four. Stop before the state word.
    # A zero returns control to the failure path just after the loop.
    return [0x38e02000,0x80c70000,0x2c060000,0x41820014,
            0x38e70004,0x2c072350,0x4180ffec,0x48000010]

def queue_call(name):
    slot=dict(CALLS)[name]
    return [0x81800000+2*PAGE+4*slot,0x7d8903a6,0x4e800421]

def branch(ops,fixups,instruction,label):
    fixups.append((len(ops),label))
    ops.append(instruction)

def assemble(ops,fixups,labels):
    for i,label in fixups:
        delta=4*(labels[label]-i)
        need(0<delta<32768,"Bad queue branch.")
        ops[i]+=delta
    return words(*ops)

def check_fds(ops,fixups,status):
    # Never accept a standard descriptor or two equal descriptors.
    for addr in (RESULT,READER,WRITER):
        ops.extend([0x80c00000+addr,0x2c060002])
        branch(ops,fixups,0x40810000,status)
    for a,b in ((RESULT,READER),(RESULT,WRITER),(READER,WRITER)):
        ops.extend([0x80c00000+a,0x80e00000+b,0x7c063800])
        branch(ops,fixups,0x41820000,status)

def pipe_poll(ops,fixups,register,ready,status):
    # The 192-byte frame holds a zero timeout at +80, the change at
    # +96, a separate result at +128 and a 4-byte read buffer at +160.
    ops.extend([0x80600000+RESULT,0x38a00000])
    for offset in (80,84,88,92,128,132,136,140,144):
        ops.append(0x90a10000+offset)
    if register:
        # EVFILT_READ, EV_ADD, no extra flags, tag 169.
        ops.extend([0x80c00000+READER,0x90c10060,0x3ce0ffff,0x60e70001,
                    0x90e10064,0x90a10068,0x90a1006c,0x38e000a9,0x90e10070,
                    0x38810060,0x38a00001])
    else:
        ops.append(0x38800000)
    ops.extend([0x38c10080,0x38e00001,0x39010050])
    ops+=queue_call("_kevent")
    ops.append(0x2c030000+int(ready))
    branch(ops,fixups,0x40820000,status)
    if ready:
        ops.extend([0x80c10080,0x80e00000+READER,0x7c063800])
        branch(ops,fixups,0x40820000,53)
        ops.extend([0xa8c10084,0x2c06ffff])
        branch(ops,fixups,0x40820000,53)
        ops.extend([0xa0c10086,0x70c6c000])
        branch(ops,fixups,0x40820000,54)
        ops.extend([0x80c10090,0x2c0600a9])
        branch(ops,fixups,0x40820000,53)
        ops.extend([0x80c1008c,0x2c060004])
        branch(ops,fixups,0x40820000,55)

def pipe_write(ops,fixups):
    ops.extend([0x80600000+WRITER,0x38800000+PAGE+MESSAGE,0x38a00004])
    ops+=queue_call("_write$UNIX2003")
    ops.append(0x2c030004)
    branch(ops,fixups,0x40820000,50)

def initializer(mode):
    # Keep the queue and both ends of the private pipe open across
    # the return to dyld. Preserve the link register at +64.
    ops=[0x80c00000+STATE,0x2c060000,0x41820010,
         0x38c0002b,0x90c00000+STATE,0x4e800020]
    ops+=scan_slots()+[0x38c0002a,0x90c00000+STATE,0x4e800020]
    fixups=[]
    labels={}
    ops.extend([0x7c0802a6,0x9421ff40,0x90010040])
    ops+=queue_call("_kqueue")
    ops.append(0x2c030002)
    branch(ops,fixups,0x40810000,46)
    ops.extend([0x90600000+RESULT,0x38600000+READER])
    ops+=queue_call("_pipe")
    ops.append(0x2c030000)
    branch(ops,fixups,0x40820000,47)
    check_fds(ops,fixups,48)
    pipe_poll(ops,fixups,True,False,49)
    if mode=="early":
        pipe_write(ops,fixups)
    for status in (1,46,47,48,49,50):
        labels[status]=len(ops)
        ops.extend([0x38c00000+status,0x90c00000+STATE,
                    0x80010040,0x382100c0,0x7c0803a6,0x4e800020])
    return assemble(ops,fixups,labels)

def marker(mode,message):
    need(message[:4]=="S169".encode("ascii"),"Bad pipe sample.")
    ops=[0x80600000+STATE,0x2c030001]
    labels={}
    fixups=[]
    branch(ops,fixups,0x41820000,"ready")
    for status in (42,43,46,47,48,49,50):
        ops.append(0x2c030000+status)
        branch(ops,fixups,0x41820000,"exit")
    ops.append(0x3860002c)
    labels["exit"]=len(ops)
    ops.extend([0x38000001,0x44000002])
    labels["ready"]=len(ops)
    ops+=scan_slots()+[0x3860002d,0x38000001,0x44000002]
    ops.append(0x9421ff40)
    check_fds(ops,fixups,51)
    if mode=="late":
        pipe_write(ops,fixups)
    pipe_poll(ops,fixups,False,True,52)
    # Only read after a verified event with exactly four bytes.
    ops.extend([0x38e00000,0x90e100a0,0x80600000+READER,0x388100a0,0x38a00004])
    ops+=queue_call("_read$UNIX2003")
    ops.append(0x2c030004)
    branch(ops,fixups,0x40820000,56)
    ops.extend([0x80c100a0,0x80e00000+PAGE+MESSAGE,0x7c063800])
    branch(ops,fixups,0x40820000,57)
    pipe_poll(ops,fixups,False,False,58)
    for addr in (RESULT,WRITER,READER):
        ops.append(0x80600000+addr)
        ops+=queue_call("_close$UNIX2003")
        ops.append(0x2c030000)
        branch(ops,fixups,0x40820000,59)
    ops.extend([0x38600001,0x38800000+PAGE+MESSAGE,0x38a00000+len(message),
                0x38000004,0x44000002,0x60000000])
    for status in (41,50,51,52,53,54,55,56,57,58,59):
        labels[status]=len(ops)
        ops.extend([0x382100c0,0x38600000+status,0x38000001,0x44000002,0x60000000])
    return assemble(ops,fixups,labels)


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

def build(entries,mode):
    count=len(entries)
    need(count==212,"Unexpected import count.")
    for symbol,slot in CALLS:
        need(entries[slot]==(SYSTEM,symbol.encode("ascii"),1),
             "Unexpected libSystem import at slot %d."%slot)
    need(mode in ("late","early"),"Unknown initializer test.")
    message=("S169 late init 212 entry 212 ready 4 quiet close OK\n" if mode=="late" else
             "S169 early init 212 entry 212 ready 4 quiet close OK\n").encode("ascii")
    code=marker(mode,message)
    init=initializer(mode)
    strings=ZERO
    symbols=ZERO[:0]
    previous=ZERO[:0]
    for path,name,lazy in entries:
        provider=PROVIDERS.get(path,0)
        need(provider in (1,2,3) and name>previous and ZERO not in name,
             "Unexpected symbol order or provider.")
        previous=name
        # N_UNDF | N_EXT, two-level namespace, non-lazy in both tests.
        symbols+=struct.pack(">IBBHI",len(strings),1,0,provider<<8,0)
        strings+=name+ZERO
    strings=strings.ljust((len(strings)+3)&~3,ZERO)
    indirect=words(*range(count))
    link=symbols+indirect+strings
    linksize=((len(link)+PAGE-1)//PAGE)*PAGE
    need(linksize in (PAGE,2*PAGE),"Unexpected link data length.")
    text=section("__text",ENTRY,INIT-ENTRY+len(init),0x80000400)+section("__const",MESSAGE,len(message)+1,0)
    ptrs=field("__nl_symbol_ptr")+field("__DATA")+words(2*PAGE,count*4,PAGE,2,0,0,6,0,0)
    ptrs+=field("__data")+field("__DATA")+words(STATE,16,STATE-PAGE,2,0,0,0,0,0)
    ptrs+=field("__mod_init_func")+field("__DATA")+words(INITPTR,4,INITPTR-PAGE,2,0,0,9,0,0)
    empty=ZERO[:0]
    commands=[segment("__PAGEZERO",0,0,0,0,empty),
              segment("__TEXT",PAGE,0,PAGE,5,text),
              segment("__DATA",2*PAGE,PAGE,PAGE,3,ptrs),
              segment("__LINKEDIT",3*PAGE,2*PAGE,linksize,1,empty),
              words(2,24,2*PAGE,count,2*PAGE+len(symbols)+len(indirect),len(strings)),
              words(11,80,0,0,0,0,0,count,0,0,0,0,0,0,2*PAGE+len(symbols),count,0,0,0,0),
              request(14,LOADER),request(12,BSM),request(12,GCC),request(12,SYSTEM),
              words(5,176,1,40,PAGE+ENTRY,*([0]*39))]
    table=empty.join(commands)
    prefix=words(0xfeedface,18,0,2,len(commands),len(table),0x85)+table
    need(len(prefix)<=ENTRY and ENTRY+len(code)<=INIT and INIT+len(init)<=MESSAGE and MESSAGE+len(message)<PAGE,
         "Marker overlaps text sections.")
    body=(prefix.ljust(ENTRY,ZERO)+code).ljust(INIT,ZERO)+init
    body=(body.ljust(MESSAGE,ZERO)+message+ZERO).ljust(INITPTR-PAGE,ZERO)+words(PAGE+INIT)
    image=body.ljust(2*PAGE,ZERO)+link.ljust(linksize,ZERO)
    need(init_record(image)==PAGE+INIT,"Incorrect test initializer.")
    spec=("marker","",None,2,0,(BSM,GCC,SYSTEM))
    exports,imports=read_names(image,spec)
    need(not exports and imports==[(path,name,0) for path,name,lazy in entries],
         "Generated import list changed.")
    own,requests,regions,indices=metadata(image)
    need(inspect_links(image,imports,regions,indices)==(0,count,0,0),
         "Incorrect pointer table.")
    return image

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

IMAGE_HASHES=('5e62352abe058409a8f61b7dfd8664c15e4ce7c26d6ad017145f54285bda1a0c', 'bc4647b24986cbcc2b95f64df6a8e6b01048573fd68dd58458d9eeb3f07d3545')
BASH140='b88ce3a563049c8c0fee69c42fcca86e81fe5ec811a5a160cd4eec4afb5803bd'
WRAPPER='8e475641a1f089a4ecb03673dae20aa6184fe0df4fda286d08eeda48aea2e757'

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def payload(folder,entries):
    script=os.path.join(folder,"c.sh")
    need(not os.path.islink(script) and os.path.isfile(script),"Missing or linked c.sh.")
    f=open(script,"rb")
    try:
        wrapper=f.read(32769)
    finally:
        f.close()
    need(digest(wrapper)==WRAPPER,"Unexpected c.sh. Extract a fresh package.")
    late=build(entries,"late")
    early=build(entries,"early")
    need((digest(late),digest(early))==IMAGE_HASHES,"Generated test mismatch.")
    return (("late",late),("early",early),("c.sh",wrapper))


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
    st=os.lstat(ROOT+"/s169")
    need(st.st_dev==key[2] and stat.S_ISDIR(st.st_mode) and
         os.path.realpath(ROOT+"/s169")==ROOT+"/s169" and
         not stat.S_IMODE(st.st_mode)&int("022",8),"Unsafe /s169 directory.")
    return st.st_dev,st.st_ino

def check_folder(key,files):
    here=location(key)
    need(sorted(os.listdir(ROOT+"/s169"))==sorted([n for n,b in files]),
         "Unexpected or incomplete /s169. Nothing will be replaced.")
    for name,blob in files:
        rel="s169/"+name
        content,st=checked(rel,key[2],digest(blob))
        need(content==blob and st.st_nlink==1 and not stat.S_IMODE(st.st_mode)&int("7022",8),
             "Invalid installed file: "+name)
        if name!="c.sh":
            executable(ROOT+"/"+rel)
        say("Verified /%s SHA256 %s"%(rel,digest(blob)))
    need(location(key)==here,"Test folder changed.")

def create_only(name,blob):
    need(name in ("c.sh","late","early"),"Unexpected output.")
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
        os.mkdir("s169",int("755",8))
        here=location(key)
        os.chdir("s169")
        st=os.stat(".")
        need((st.st_dev,st.st_ino)==here and not os.listdir("."),"New directory changed.")
        for name,blob in files:
            need(target()==key and location(key)==here,"Spare changed before write.")
            create_only(name,blob)
        need(location(key)==here,"New folder changed during installation.")
    finally:
        os.chdir(saved)

def stage(folder,confirm):
    before=guard()
    key=before[0]
    files=payload(folder,source_entries(key[2]))
    say("S169 1.68 FireWire spare, 1.40 Bash and support files verified.")
    say("1.68 control verified. All 296 reference imports matched by name.")
    say("Original initializer pointer verified at 0x103e8. Sahara children check pipe events across startup.")
    say("Only /s169/late, /s169/early and /s169/c.sh will be added.")
    if os.path.lexists(ROOT+"/s169"):
        say("Existing /s169. Verification only.")
    else:
        need(confirm(key[0]),"Cancelled. No files created.")
        need(guard()==before,"Spare changed after confirmation.")
        install(key,files)
        say("New folder /s169 created on the spare.")
    check_folder(key,files)
    need(guard()==before,"Spare or boot files changed at readback.")
    say("S169 G4 READY. Boot files unchanged. G3 test pending.")

def prompt(partition):
    say("Target: "+ROOT+" ("+partition+"), FireWire spare.")
    say("Match the partition in Disk Utility. Keep the main SSD unplugged.")
    say("Add /s169 only? Type y to proceed or n to cancel.")
    say("Proceed? [y/N]")
    return sys.stdin.readline().rstrip("\r\n").lower() in ("y","yes")

if __name__=="__main__":
    try:
        need(len(sys.argv)==1 and sys.platform=="darwin" and os.geteuid()==0
             and sys.stdin.isatty() and sys.byteorder=="big" and os.uname()[2].split(".")[0]=="9",
             "Use bash stage169.sh in Terminal on the Leopard G4.")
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
