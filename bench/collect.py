#!/usr/bin/python
"""Sahara G3 Collector 0.1. Target runtime is Leopard Python 2.5.
Only read the named data forks. Never run anything on the test disk.
"""
import sys, os, stat, hashlib, subprocess, re, struct, tempfile, zipfile

ROOT = "/Volumes/SorbetG3-Test"
OUTPUT = "Sahara-G3-Capture-036.zip"
MIB = 1024 * 1024
LIMIT = 64 * MIB
# Known bytes from the stage packages and G4 preparation reports.
KNOWN = {
    "SaharaCompat07/control/libSystem.B.dylib": "fb6ace8c3e44e5219b0f25be6744f2d5049a87922d4044253785f77fc984e495",
    "SaharaCompat07/control/libgcc_s.1.dylib": "6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb",
    "SaharaCompat07/control/libiconv.2.dylib": "e985722d6eb14f4c8af3f466230bf307ac24b10db53d1a8e9d6f1d167546f3f0",
    "SaharaCompat07/control/libmathCommon.A.dylib": "849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798",
    "SaharaCompat07/control/libncurses.5.4.dylib": "f057f7f0bba45a07d953eebefee57e699f8772e01edc4884df7fede306bb4262",
    "SaharaCompat07/patched/libSystem.B.dylib": "f54137696b352b5b436708a692e9aaedf8a2cc0119fcd757bd1e85a0f497fb07",
    "SaharaCompat07/patched/libgcc_s.1.dylib": "6c41d7a914094e06386f6d0ddd2708a4186e542fd8f20525ec425003519541fb",
    "SaharaCompat07/patched/libiconv.2.dylib": "2ee09343e7f77fc7175b022537e597d4ada7584feab1cfd8127b7d74474a6eea",
    "SaharaCompat07/patched/libmathCommon.A.dylib": "849d9ed51e4a7cbe563c32b0d94ae3d80a8d5e50f4946161b6700725a92ae798",
    "SaharaCompat07/patched/libncurses.5.4.dylib": "09f9242d22933ccd58cbccef0878c7c1d54d401afd407ba60e6c8703d429484d",
    "SaharaMount24/checks.sh": "0437775b57b5906467772f8217e120f10c6653a0b22635977e8ab47a59a114ad",
    "SaharaMount24/libutil.dylib": "c83d8ecc53460111e120e95becf68a48bb52f4b3fc6ec6fdb29293de418bed0b",
    "SaharaMount24/mount": "077c570ebd48bb62f8470d71155f9ce3d3204764d4c9501e66a8dd703e2226a3",
    "s30/c.sh": "ddc2087542b262d1b1ab2810f424cde990728273c76ec7599bff8ae68211a986",
    "s30/launchd-checkpoint": "ed9d0afd02e917777da9e3b1ef0f8a8fd548373a9573c23fa1fd29209d3f2a90",
    "s30/libbsm.dylib": "cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c",
    "s31/c.sh": "80c9399581756a021adeab24d73976cee54e6d1d2c37d34d1b7626af9535f504",
    "s31/launchd-checkpoint": "6f2f1689ff3ac0ef9d3332a3371f92d8d7c4cbdb549360a933047788ddffad7a",
    "s31/libbsm.dylib": "cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c",
    "s32/c.sh": "b5877fd4fac809f70801e4dca22cf9e8b56916f4bbe8fce36a7d562fd1fbffc5",
    "s32/cross-process": "70817dc50dc213e1989cc437fdf0f712031107691bd151769eb192e36f08a25c",
    "s33/c.sh": "45eabcea9312b4012c9c552fff8f2a86769c4a302a999e99c974de5ab29e916b",
    "s33/launchd-checkpoint": "81e417dbec379036940714b0d10f05270e7564ac5ffe1a39984170bf3964a43f",
    "s33/libbsm.dylib": "cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c",
    "s34/c.sh": "a8c2826675ad3847fb1a5bfbee85a825712788849101cce9a6fb38382012490a",
    "s34/launchd-checkpoint": "463bc744848a83a5e0e09162a3dea4d64978285b7a77af07482ac64e08b58b73",
    "s34/libbsm.dylib": "cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c",
    "s35/c.sh": "b49e4ea798f268c7b582c29aa8eb78e2d4e4d76bc5294860b1a1319043e57f73",
    "s35/launchd-checkpoint": "cff8938feb9b687224ba22a55cf9148cee8c986b8a1dec8fd33b7a3f3ada989a",
    "s35/libbsm.dylib": "cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c",
    "s36/c.sh": "651c337fc1baed26201327a4a5647a4f94310602ac8ec6833e19f81e605c3ad9",
    "s36/launchd-checkpoint": "6fe9f2cb9938a0f9ecb74c4501d5ddd9b61138fbb918eac2859cf839ebf43e58",
    "s36/libbsm.dylib": "cd92a12fa11045a53f23da1592468cb69f1b19d0a3ba27d589f79fa64df9859c",
    "sbin/launchd": "4459718d356c8d02e2b666402a6780f7c9ceb714e1fc9aef374e3366556362d9",
    "sbin/launchd.original": "7f1d3d5d5b6e2a7de47375f5b732ab08098e6637d0e826fd7460ab0128964889",
}
# The current kernel and loader have no assumed file digest.
SYSTEM = {"mach_kernel": 2, "usr/lib/dyld": 7}
FILES = sorted(list(KNOWN) + list(SYSTEM))
PREFIX = "volume/"
META = "bench/"
TARGET = """source=prior Tiger hardware report, not measured by this collector
hw.model=PowerBook4,3
hw.cputype=18
hw.cpusubtype=9
hw.memsize=671088640
hw.cpufrequency=800000000
hw.vectorunit=0
reference.stage=s36
reference.fault_pc=0x0000a430
reference.lr=0x0000a40c
reference.exception_subcode=0x0000a430
reference.raw_wait_status=0x00000004
"""

class Stop(Exception):
    pass

def require(condition, message):
    if not condition:
        raise Stop(message)

def say(line):
    sys.stdout.write(line + "\n")
    sys.stdout.flush()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def command(args):
    job = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = job.communicate()
    require(job.returncode == 0, "System command failed: " + args[0])
    return out.decode("ascii", "replace").strip()

def mount_flags(table):
    pattern = r"^/dev/disk[0-9]+(?:s[0-9]+)* on " + re.escape(ROOT) + r" \((hfs(?:, [^()]*)?)\)$"
    hits = [line for line in table.splitlines() if " on " + ROOT + " (" in line]
    require(len(hits) == 1, "Connect the one test disk at " + ROOT + ".")
    match = re.match(pattern, hits[0])
    require(match, "Expected a local HFS disk at " + ROOT + ".")
    return match.group(1).split(", ")

def qualify(root, desktop, boot_dev):
    require(os.path.realpath(root) == root and os.path.isdir(root),
            "The test mount must be a real directory.")
    dev = os.stat(root).st_dev
    require(dev != boot_dev, "Boot the G4 from its internal disk.")
    require(os.path.isdir(desktop) and os.stat(desktop).st_dev == boot_dev,
            "Use a Desktop on the G4 startup volume.")
    require(os.stat(os.path.realpath(__file__)).st_dev == boot_dev,
            "Run the collector from the G4 startup volume.")
    return dev

def filesystem(path):
    # Some older Python builds do not expose statvfs.
    try:
        fs = os.statvfs(path)
        return fs.f_frsize or fs.f_bsize, fs.f_blocks, fs.f_bavail
    except (AttributeError, OSError, NotImplementedError):
        line = command(["/bin/df","-kP",path]).splitlines()[-1].split()
        require(len(line) >= 5 and line[1].isdigit() and line[3].isdigit(),
                "Could not determine filesystem size.")
        return 1024, int(line[1]), int(line[3])

def describe(flags, root):
    # No usernames, serials, UUIDs, network interfaces or full mount tables.
    info = ["collector=0.1", "profile=036", "filesystem=hfs",
            "read_only_mount=%d" % int("read-only" in flags),
            "journaled=%d" % int("journaled" in flags),
            "host.python=%d.%d.%d" % sys.version_info[:3]]
    unit, total, available = filesystem(root)
    info.extend(["block_bytes=%d" % unit, "total_blocks=%d" % total])
    for key in ("hw.model","hw.cputype","hw.cpusubtype","hw.memsize",
                "hw.cpufrequency","hw.vectorunit","kern.osrelease"):
        try:
            value = command(["/usr/sbin/sysctl","-n",key])
            if not re.match(r"^[A-Za-z0-9.,_-]{1,48}$",value):
                value = "unknown"
        except (OSError, Stop):
            value = "unknown"
        info.append("host." + key + "=" + value)
    return "\n".join(info) + "\n"

def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime, st.st_ctime)

def inspect_path(root, dev, name):
    require(name in FILES, "Unexpected input path.")
    path = root
    parts = name.split("/")
    for part in parts[:-1]:
        path = os.path.join(path, part)
        st = os.lstat(path)
        require(st.st_dev == dev and stat.S_ISDIR(st.st_mode),
                "Unexpected directory, symlink or mount for " + name)
    path = os.path.join(path, parts[-1])
    st = os.lstat(path)
    require(st.st_dev == dev and stat.S_ISREG(st.st_mode),
            "Expected an ordinary file on the test disk: " + name)
    require(0 < st.st_size <= LIMIT, "Empty or oversized file: " + name)
    return stamp(st)

def read_source(root, dev, name, expected):
    require(inspect_path(root,dev,name) == expected, "Input changed: " + name)
    fd = os.open(os.path.join(root,name), os.O_RDONLY | getattr(os,"O_NOFOLLOW",0))
    f = os.fdopen(fd,"rb")
    try:
        require(stamp(os.fstat(fd)) == expected, "Input replaced: " + name)
        data = f.read(expected[3] + 1)
        require(len(data) == expected[3] and stamp(os.fstat(fd)) == expected,
                "Input changed while reading: " + name)
        return data
    finally:
        f.close()

def check_ppc(data, kind, name):
    # Require one big-endian 32-bit PowerPC kernel or dyld slice.
    err = "Unexpected PPC Mach-O layout: " + name
    require(len(data) >= 28, err)
    magic, count = struct.unpack(">II",data[:8])
    offset, size = 0, len(data)
    if magic in (0xcafebabe,0xbebafeca):
        order = ">" if magic == 0xcafebabe else "<"
        count = struct.unpack(order+"I",data[4:8])[0]
        require(0 < count <= 128 and 8 + 20*count <= len(data), err)
        matches = []
        for i in range(count):
            pos = 8 + 20*i
            cpu, sub, off, length, align = struct.unpack(order+"5I",data[pos:pos+20])
            require(8+20*count <= off and length >= 28 and off+length <= len(data), err)
            if cpu == 18:
                matches.append((off,length))
        require(len(matches) == 1, err)
        offset, size = matches[0]
    magic,cpu,sub,typ,ncmd,cmdsize,flags = struct.unpack(">7I",data[offset:offset+28])
    require(magic == 0xfeedface and cpu == 18 and typ == kind and
            0 < ncmd <= cmdsize//8 and 28+cmdsize <= size, err)
    return "%s\t%d\t%d\t%d\t%d\n" % (name,offset,size,sub,typ)

def add(z, name, data):
    # Do not copy original paths, timestamps, executability or ownership.
    info = zipfile.ZipInfo(name)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = 33152 << 16  # regular file, 0600
    z.writestr(info, data)

def build_archive(handle, root, dev, snapshot, details):
    hashes = {}
    index = ["path\tbytes\tsource_mode\tvalidation\n"]
    slices = ["path\tppc_offset\tppc_bytes\tcpu_subtype\tfile_type\n"]
    z = zipfile.ZipFile(handle, "w", zipfile.ZIP_DEFLATED)
    try:
        for name in FILES:
            say("Reading " + name)
            data = read_source(root,dev,name,snapshot[name])
            digest = sha(data)
            if name in SYSTEM:
                slices.append(check_ppc(data,SYSTEM[name],name))
                method = "PPC-header"
            else:
                require(digest == KNOWN[name], "SHA-256 mismatch: " + name)
                method = "known-SHA256"
            index.append("%s\t%d\t%04o\t%s\n" % (name,len(data),
                         stat.S_IMODE(snapshot[name][2]),method))
            hashes[PREFIX+name] = digest
            add(z,PREFIX+name,data)
            del data
        for name, value in (("host-volume.txt",details),("target-g3.txt",TARGET),
                            ("inventory.tsv","".join(index)),("slices.tsv","".join(slices))):
            data = value.encode("ascii")
            add(z,META+name,data)
            hashes[META+name] = sha(data)
        manifest = "".join(["%s  %s\n" % (hashes[k],k) for k in sorted(hashes)]).encode("ascii")
        add(z,"SHA256SUMS",manifest)
        hashes["SHA256SUMS"] = sha(manifest)
    finally:
        z.close()
    return hashes

def verify(path, hashes):
    z = zipfile.ZipFile(path,"r")
    try:
        require(sorted(z.namelist()) == sorted(hashes.keys()), "Unexpected archive contents.")
        for name in sorted(hashes):
            require(sha(z.read(name)) == hashes[name], "Readback failed: " + name)
    finally:
        z.close()

def collect(root, desktop, dev, details):
    out = os.path.join(desktop,OUTPUT)
    require(not os.path.lexists(out), "Move the existing " + OUTPUT + " elsewhere first.")
    snapshot = {}
    for name in FILES:
        snapshot[name] = inspect_path(root,dev,name)
    total = sum(st[3] for st in snapshot.values())
    require(total <= 192*MIB, "Unexpected collection size. Stop for review.")
    unit, blocks, available = filesystem(desktop)
    require(available*unit > total + 16*MIB,
            "Insufficient free space on the startup disk.")
    fd, temp = tempfile.mkstemp(prefix=".Sahara-036-", suffix=".part", dir=desktop)
    try:
        f = os.fdopen(fd,"w+b")
        try:
            hashes = build_archive(f,root,dev,snapshot,details)
            f.flush()
            os.fsync(f.fileno())
        finally:
            f.close()
        say("Reopening and checking the compressed archive...")
        verify(temp,hashes)
        for name in FILES:
            require(inspect_path(root,dev,name) == snapshot[name], "Source changed: " + name)
        # HFS+ link publishes an already verified file and refuses a collision.
        os.link(temp,out)
    finally:
        os.unlink(temp)
    say("Verified %d files, including %d known hashes and two PPC headers." %
        (len(FILES),len(KNOWN)))
    say("Ready to upload: " + OUTPUT)

def main():
    require(len(sys.argv)==1, "This collector takes no arguments.")
    require(sys.platform=="darwin", "Run on the G4 under Mac OS X.")
    require(os.geteuid()!=0, "Use your regular account without sudo.")
    os.umask(63)
    desktop = os.path.realpath(os.path.expanduser("~/Desktop"))
    flags = mount_flags(command(["/sbin/mount"]))
    dev = qualify(ROOT,desktop,os.stat("/").st_dev)
    details = describe(flags,ROOT)
    say("Sahara G3 Collector 0.1 | G4 host | SorbetG3-Test")
    collect(ROOT,desktop,dev,details)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Cancelled.")
    except Exception:
        err = sys.exc_info()[1]
        if isinstance(err,EnvironmentError):
            name = getattr(err,"filename",None)
            where = ""
            if name and name.startswith(ROOT+"/"):
                where = " at " + name[len(ROOT)+1:]
            sys.exit("Stopped: " + str(err.strerror) + where + ". Share this error line.")
        sys.exit("Stopped: " + str(err) + ". Share this error line.")
