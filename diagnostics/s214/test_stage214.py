"""Offline only. Uses temporary directories and synthetic Mach-O records."""
import struct,contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage214 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
VERS=tuple((2,0x110000+i,0x10000+i) for i in range(6))
def entries():
    names={(2,0,0):"_kCFBooleanTrue",(2,1,0):"_CFBooleanGetTypeID",
           (2,1,1):"_CFGetTypeID",(2,1,2):"_CFBooleanGetValue",
           (2,0,1):"__kCFSystemVersionBuildVersionKey",
           (2,1,3):"_CFStringGetTypeID",(2,1,4):"_CFStringGetCString",
           (2,1,5):"__CFCopySystemVersionDictionary",(2,1,6):"_CFDictionaryGetTypeID",
           (2,1,7):"_CFDictionaryGetValue",(2,1,8):"_CFRelease",
           (2,1,9):"_CFPropertyListCreateXMLData",(2,1,10):"_CFDataGetLength",
           (2,1,11):"_CFPropertyListCreateFromXMLData",
           (2,1,12):"_CFURLCreateFromFileSystemRepresentation",
           (2,1,13):"_CFURLCreateDataAndPropertiesFromResource",
           (2,1,14):"_CFDataGetTypeID",(2,1,15):"_CFDataGetBytePtr",
           (2,1,16):"_CFArrayGetTypeID",(2,1,17):"_CFArrayGetCount",
           (2,1,18):"_CFArrayGetValueAtIndex",
           (2,1,19):"_CFNumberGetTypeID",(2,1,20):"_CFNumberGetValue",
           (2,1,21):"_CFDictionaryApplyFunction"}
    return [(names.get((i,lazy,j),"_test_%03d_%d_%03d"%(i,lazy,j)),i,lazy)
            for i,row in enumerate(s.COUNTS,1) for lazy,n in enumerate(row) for j in range(n)]

def fixture(paths=s.CTL,sub=10,items=None):
    if items is None:items=entries()
    table=s.request(14,s.LOADER)+b"".join(s.request(12,p,v) for p,v in zip(paths,VERS))
    sym=b""
    strings=b"\x00"
    for name,provider,lazy in items:
        sym+=s.struct.pack(">IBBHI",len(strings),1,0,provider*256+lazy,0)
        strings+=name.encode()+b"\x00"
    off=28+len(table)+104
    table+=s.words(2,24,off,len(items),off+len(sym),len(strings))
    table+=s.words(11,80,0,0,0,0,0,len(items),*([0]*12))
    return s.words(0xfeedface,18,sub,2,len(paths)+3,len(table),0x85)+table+sym+strings


# Stand-ins for the dependency lists in the G4 reports.
EDGES=((1,2),(2,),(3,),(),(5,8,1,2),(9,10,11,1,2),(12,1,2),
       (13,5,1,2),(1,2),(13,1,2),(11,13,1,2),(2,13,1),(1,2),(2,1),(1,2))
def dylib(i):
    deps=EDGES[i]
    table=b"".join(s.request(0x8000001f if i==2 else 12,s.LIBS[j][0],VERS[0]) for j in deps)
    if not table:table=s.words(0,8)
    return s.words(0xfeedface,18,s.LIBS[i][2],6,max(1,len(deps)),len(table),0)+table
def executable(requests,sub):
    table=s.request(14,s.LOADER)+b"".join(s.request(12,p,VERS[0]) for p in requests)
    return s.words(0xfeedface,18,sub,2,len(requests)+1,len(table),0x85)+table

def mock_icu():
    b=bytearray(dylib(9).ljust(0x4000,b"\0"))
    for off,w in s.CONTEXT:b[off:off+4]=s.words(w)
    return bytes(b)
ORIG=s.candidate(mock_icu())
TEST_HASH=s.digest(ORIG)
with patch.object(s,"ICU_SHA",TEST_HASH):
    NEW=s.scalar_copy(ORIG)
XML=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,xml=True)) for name in s.XML_MODES)
FILES=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,disk=True)) for name in s.FILE_MODES)
SAMPLE=b'<plist version="1.0"><dict><key>ProductBuildVersion</key>\n<string>9Z123</string></dict></plist>'
NEWFILES=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,sample=SAMPLE)) for name in s.DATA_MODES)
ARGS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,args=True)) for name in s.ARG_MODES)
PRIOR_ARGS=(("args.plist",s.ARG_XML),)+ARGS
FIELDS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,fields=True)) for name in s.FIELD_MODES)
PRIOR_FIELDS=(("fields.plist",s.FIELD_XML),)+FIELDS
WALKS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,walk=True)) for name in s.WALK_MODES)
PRIOR_WALK=(("fields.plist",s.FIELD_XML),)+WALKS
JOBS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,job=True)) for name in s.JOB_MODES)
PRIOR_JOB=(("job.plist",s.JOB_XML),)+JOBS
COMBINED=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,combined=True)) for name in s.COMBINED_MODES)
PRIOR_COMBINED=(("job.plist",s.COMBINED_XML),)+COMBINED
CYCLES=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,cycle=True)) for name in s.CYCLE_MODES)
PRIOR_CYCLE=(("job.plist",s.COMBINED_XML),)+CYCLES
LAUNCH=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,bridge=True)) for name in s.LD_MODES)
PRIOR_LAUNCH=(("job.plist",s.COMBINED_XML),)+LAUNCH
ARRAYS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,array_data=True)) for name in s.ARRAY_MODES)
PRIOR_ARRAY=(("job.plist",s.COMBINED_XML),)+ARRAYS
PAIRS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,array_data=True)) for name in s.PAIR_MODES)
PRIOR_PAIR=(("job.plist",s.COMBINED_XML),)+PAIRS
SCALARS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,bridge=True)) for name in s.SCALAR_MODES)
PRIOR_SCALAR=(("job.plist",s.COMBINED_XML),)+SCALARS
WHOLES=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,array_data=True)) for name in s.WHOLE_MODES)
PRIOR_WHOLE=(("job.plist",s.COMBINED_XML),)+WHOLES
COPIES=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,array_data=True)) for name in s.COPY_MODES)
PRIOR_COPY=(("job.plist",s.COMBINED_XML),)+COPIES
EDITS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,array_data=True)) for name in s.EDIT_MODES)
PRIOR_EDIT=(("job.plist",s.COMBINED_XML),)+EDITS
ITERS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,array_data=True)) for name in s.ITER_MODES)
PRIOR_ITER=(("job.plist",s.COMBINED_XML),)+ITERS
REMOVALS=tuple((name,s.slot_image(s.groups(fixture())[2],VERS,name,array_data=True)) for name in s.REMOVE_MODES)
OUTPUT=s.reference("9Z123")+(("job.plist",s.COMBINED_XML),)+REMOVALS

def lib(i):
    if i<len(s.NAMES) and s.NAMES[i]==s.ICU:return mock_icu()
    return dylib(next(k for k,row in enumerate(s.LIBS) if row[1]==s.PRIVATE[i][1]))
OLD=tuple((name,s.candidate(lib(i))) for i,name in enumerate(s.NAMES))

CONTROLS=tuple((key,s.slot_image(group,VERS)) for (key,n),group in zip(s.SETS,s.groups(fixture())))

OLDER=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode,previous=True)) for mode in s.PREV_MODES)
KEYS=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode,prior_key=True)) for mode in s.KEY_MODES)
VALUES=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode,prior_value=True)) for mode in s.VALUE_MODES)
IMAGES=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode)) for mode in s.MODES)

class Disk(unittest.TestCase):
    def test_buses(self):
        self.assertEqual(s.external("Protocol: FireWire"),"FireWire")
        self.assertRaises(s.Stop,s.external,"Protocol: FireWire\nInternal: Yes")
        self.assertRaises(s.Stop,s.external,"Protocol: SATA")
    def test_mount(self):
        view="/dev/disk0s2 on / (hfs, local)\n/dev/disk2s2 on "+s.ROOT+" (hfs, local)"
        self.assertEqual(s.identify(view,[]),"disk2s2")
        for bad in (view.replace("disk2","disk0"),view+"\n"+view,view.replace("hfs","msdos")):
            self.assertRaises(s.Stop,s.identify,bad,[])
        self.assertRaises(s.Stop,s.identify,view,["SorbetG3-Test 1"])

    def test_missing_mount(self):
        self.assertRaises(s.Stop,s.identify,"/dev/disk0s2 on / (hfs, local)",[])
    def test_mount_diagnostics(self):
        view="/dev/disk0s2 on / (hfs, local)\n/dev/disk2s2 on "+s.ROOT
        with self.assertRaisesRegex(s.Stop,"Similar volume"):
            s.identify(view+" 1 (hfs, local)",["SorbetG3-Test 1"])
        with self.assertRaisesRegex(s.Stop,"no exact mounted"):
            s.identify("",["SorbetG3-Test"])
        with self.assertRaisesRegex(s.Stop,"read-only"):
            s.identify(view+" (hfs, local, read-only)",[])
class Volume(unittest.TestCase):
    def setUp(self):
        from struct import pack
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        pins=[]
        for rel,h in s.PINS:
            f=self.root/rel
            f.parent.mkdir(exist_ok=True,parents=True)
            data=pack(">9I",0xfeedface,18,0 if rel=="bin/bash" else 10,2,1,8,0,0,8)
            if rel=="bin/launchctl":data=fixture()
            for path,sub,req,n in s.PROGRAMS:
                if rel==path and rel!="bin/launchctl":data=executable(req,sub)
            if rel=="sbin/launchd":data=pack(">9I",0xfeedface,18,0,2,1,8,0,0,8)
            for ix,row in enumerate(s.LIBS):
                if rel==row[1]:data=dylib(ix)
            for i,(leaf,source) in enumerate(s.PRIVATE):
                if rel==source:data=lib(i)
            f.write_bytes(data)
            f.chmod(0o644 if rel.endswith("c.sh") else 0o755)
            pins.append((rel,s.digest(data)))
        for path,target in ((s.ZLIB,"libz.1.2.3.dylib"),(s.CXX,"libstdc++.6.0.4.dylib")):
            (self.root/path).symlink_to(target)
        for name,indices in s.PROBES:
            f=self.root/"s180"/name
            f.write_bytes(s.build(indices,VERS))
            f.chmod(0o755)
        for name,blob in CONTROLS:
            f=self.root/"s182"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in OLDER:
            f=self.root/"s183"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in KEYS:
            f=self.root/"s184"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in VALUES:
            f=self.root/"s185"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in IMAGES:
            f=self.root/"s186"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in OLD:
            f=self.root/"s181"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in XML:
            f=self.root/"s191"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in FILES:
            f=self.root/"s192"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in NEWFILES:
            f=self.root/"s193"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        for name,blob in PRIOR_ARGS:
            f=self.root/"s194"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.ARG_MODES else 0o644)
        for name,blob in PRIOR_FIELDS:
            f=self.root/"s195"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.FIELD_MODES else 0o644)
        for name,blob in PRIOR_WALK:
            f=self.root/"s196"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.WALK_MODES else 0o644)
        for name,blob in PRIOR_JOB:
            f=self.root/"s197"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.JOB_MODES else 0o644)
        for name,blob in PRIOR_COMBINED:
            f=self.root/"s198"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.COMBINED_MODES else 0o644)
        for name,blob in PRIOR_CYCLE:
            f=self.root/"s199"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.CYCLE_MODES else 0o644)
        for name,blob in PRIOR_LAUNCH:
            f=self.root/"s200"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.LD_MODES else 0o644)
        for name,blob in PRIOR_ARRAY:
            f=self.root/"s201"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.ARRAY_MODES else 0o644)
        for name,blob in PRIOR_PAIR:
            f=self.root/"s202"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.PAIR_MODES else 0o644)
        for name,blob in PRIOR_SCALAR:
            f=self.root/"s203"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.SCALAR_MODES else 0o644)
        for name,blob in PRIOR_WHOLE:
            f=self.root/"s204"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.WHOLE_MODES else 0o644)
        for name,blob in PRIOR_COPY:
            f=self.root/"s205"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.COPY_MODES else 0o644)
        for name,blob in PRIOR_EDIT:
            f=self.root/"s206"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.EDIT_MODES else 0o644)
        for name,blob in PRIOR_ITER:
            f=self.root/"s207"/name
            f.write_bytes(blob)
            f.chmod(0o755 if name in s.ITER_MODES else 0o644)
        testicu=self.root/"s189"/s.ICU
        testicu.write_bytes(NEW)
        testicu.chmod(0o755)
        self.plist=self.root/"System/Library/CoreServices/SystemVersion.plist"
        self.plist.parent.mkdir(parents=True,exist_ok=True)
        self.plist.write_bytes(SAMPLE)
        for name,data in OUTPUT:
            f=self.root/"s208"/name
            f.write_bytes(data)
            f.chmod(0o755 if name in s.REMOVE_MODES else 0o644)
        libs=tuple((path,rel,sub,dict(pins)[rel]) for path,rel,sub,h in s.LIBS)
        guard=patch.multiple(s,ICU_SHA=TEST_HASH,PINS=tuple(pins),ROOT=str(self.root),
                             BUILD="9Z123",ICU209=s.digest(NEW),LIBS=libs,WRAPPER=dict(pins)["s208/c.sh"])
        original=patch.object(s,"inspect_original",return_value="simulated initializer")
        cmdmap=patch.object(s,"ctl_paths",return_value=["synthetic map"])
        cmdmap.start()
        self.addCleanup(cmdmap.stop)
        original.start()
        self.addCleanup(original.stop)
        disk=patch.object(s,"target",return_value=self.key)
        disk.start()
        self.addCleanup(disk.stop)
        guard.start()
        self.addCleanup(guard.stop)
    def run_stage(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.review()
        return out.getvalue()
    def tree(self):
        return {p:(s.stamp(p.lstat()),os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None)
                for p in self.root.rglob("*")}
    def test_full_readback(self):
        before=self.tree()
        out=self.run_stage()
        self.assertEqual(before,self.tree())
        for text in ("S214 subtype 0 model SHA256","S214 BASELINE","S214 CHECK COMPLETE","6 direct, 13 distinct",
                     "3 direct, 4 distinct","4 direct, 5 distinct","3 direct, 5 distinct",
                     "bin/sh PPC32 subtype 10","bin/bash PPC32 subtype 0","/s189/libicucore.A.dylib"):
            self.assertIn(text,out)
        self.assertNotIn("/s181/libicucore.A.dylib",out)
    def test_reject_every_pin_change(self):
        for rel,h in s.PINS:
            p=self.root/rel
            data=p.read_bytes()
            p.write_bytes(data+b"?")
            with self.assertRaises(s.Stop,msg=rel):self.run_stage()
            p.write_bytes(data)
    def test_old_trial_and_new_collision(self):
        for rel in s.ABSENT:
            p=self.root/rel
            p.symlink_to("missing")
            with self.assertRaises(s.Stop,msg=rel):self.run_stage()
            p.unlink()
    def test_extra_helper_link(self):
        (self.root/"other").hardlink_to(self.root/"bin/launchctl")
        self.assertRaises(s.Stop,self.run_stage)
    def test_extra_supervisor_link(self):
        (self.root/"other").hardlink_to(self.root/"sbin/launchd")
        self.assertRaises(s.Stop,self.run_stage)
    def test_library_shadow(self):
        for rel in ("s189/libSystem.B.dylib","s181/libbsm.dylib","s79/libSystem.B.dylib"):
            p=self.root/rel
            p.write_bytes(b"unexpected")
            self.assertRaises(s.Stop,self.run_stage)
            p.unlink()
    def test_wrong_icu(self):
        (self.root/"s189"/s.ICU).write_bytes(ORIG)
        self.assertRaises(s.Stop,self.run_stage)
    def test_probe_damage(self):
        for name,data in OUTPUT:
            f=self.root/"s208"/name
            f.write_bytes(data+b"x")
            with self.assertRaises(s.Stop,msg=name):self.run_stage()
            f.write_bytes(data)
    def test_linked_probe(self):
        f=self.root/"s208/drop"
        f.rename(self.root/"moved")
        f.symlink_to(self.root/"moved")
        self.assertRaises(s.Stop,self.run_stage)
    def test_unknown_file(self):
        (self.root/"s208/more").touch()
        self.assertRaises(s.Stop,self.run_stage)
    def test_wrong_build(self):
        with patch.object(s,"BUILD","unexpected"):
            self.assertRaises(s.Stop,self.run_stage)
    def test_changed_snapshot(self):
        with patch.object(s,"snapshot",side_effect=[((("9Z123",),),(),(0,0,[])),None]):
            self.assertRaises(s.Stop,self.run_stage)
    def test_changed_target(self):
        with patch.object(s,"target",side_effect=[self.key,("disk3s1",)+self.key[1:]]):
            self.assertRaises(s.Stop,self.run_stage)
    def test_nonexecutables(self):
        for name in ["s208/drop","sbin/launchd","sbin/launchd.original","bin/launchctl","bin/sh","bin/bash"]:
            p=self.root/name
            p.chmod(0o644)
            self.assertRaises(s.Stop,self.run_stage)
            p.chmod(0o755)
    def test_wrong_model(self):
        with patch.object(s,"PROGRAMS",(("bin/bash",0,(s.NC,s.ICONV,s.SYSTEM),4),)):
            self.assertRaises(s.Stop,self.run_stage)
    def test_prior_damage(self):
        for rel in ("s207/after","s206/nestededit","s193/file","s181/IOKit"):
            p=self.root/rel
            data=p.read_bytes()
            p.write_bytes(b"x")
            self.assertRaises(s.Stop,self.run_stage)
            p.write_bytes(data)

class Model(unittest.TestCase):
    def test_cycle(self):
        self.assertEqual(s.closure({"a":["b"],"b":["a"]},["a"]),["a","b"])
    def test_missing(self):
        self.assertRaises(s.Stop,s.closure,{"a":["b"]},["a"])
    def test_dependency_kinds(self):
        self.assertRaises(s.Stop,s.dependencies,[(12,b"a")],True)
        self.assertRaises(s.Stop,s.dependencies,[(12,b"a"),(12,b"a")],False)
        self.assertRaises(s.Stop,s.dependencies,[(0x80000018,b"a")],False)
        self.assertEqual(s.dependencies([(0x8000001f,b"a")],False),["a"])
    def test_bad_original(self):
        for blob in (b"",fixture(),executable([s.BSM,s.GCC,s.SYSTEM],10)):
            self.assertRaises(s.Stop,s.inspect_original,blob)
    def test_wrapper(self):
        shell=(HERE/"stage214.sh").read_text()
        self.assertIn(s.digest((HERE/"stage214.py").read_bytes()),shell)
        self.assertIn("/usr/bin/sudo /usr/bin/python -E -S",shell)
        self.assertIn(s.digest((HERE/"c.sh").read_bytes()),(HERE/"stage214.py").read_text())
    def test_no_arm(self):
        with patch.object(s.sys,"argv",["stage214.py","arm"]),patch.object(s,"review") as review:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(s.main(),1)
            review.assert_not_called()

class Arguments(unittest.TestCase):
    def fixture(self):
        data=bytearray(152656)
        def put(pc,w):struct.pack_into(">I",data,pc-4096,w)
        for hi,lo,r,x,text in [(0x15b70,0x15b74,7,0x1c98c,b"System"),
                (0x154ac,0x154b0,10,0x202cc,b"-s"),(0x154b8,0x154d0,2,0x202d0,b"/bin/launchctl"),
                (0x154c4,0x154d4,9,0x202e0,b"bootstrap"),(0x154c8,0x154d8,11,0x202ec,b"-S")]:
            put(hi,15<<26|r<<21|((x+32768)>>16))
            put(lo,14<<26|r<<21|r<<16|(x&65535))
            data[x-4096:x-4096+len(text)]=text
        for pc,reg,off in ((0x154bc,10,72),(0x154c0,8,68),(0x154e4,2,56),
                           (0x154ec,9,60),(0x154f0,11,64),(0x154f4,0,76)):
            put(pc,36<<26|reg<<21|1<<16|off)
        return data
    def test_model(self):
        raw=bytes(self.fixture())
        with patch.object(s,"WINDOWS",()):
            self.assertEqual(s.startup_words(raw),("/bin/launchctl","bootstrap","-S","System","-s"))
            self.assertIn("2.12 observed /sbin/lctl.212",s.argument_report(raw))
    def test_guard(self):
        self.assertRaises(s.Stop,s.argument_report,bytes(self.fixture()))
        self.assertIn("sbin/lctl.210",s.ABSENT)
    def test_layout(self):
        with patch.object(s,"WINDOWS",()):
            for pc in (0x154bc,0x154c0,0x154e4,0x154ec,0x154f0,0x154f4,
                       0x15b74,0x154b0,0x154d0,0x154d4,0x154d8,0x202ec,0x1c98c,0x202cc):
                raw=self.fixture()
                raw[pc-4096]^=1
                self.assertRaises(s.Stop,s.argument_report,bytes(raw))


def dispatch_image(helpname=b"help",second=False,first=0,idx=0,stride=4,vl=False):
    # Synthetic layout matching the 1.77 entry/handler totals, with
    # a small separate help body. No machine code is executed.
    words=s.words
    off=28+56+4*68+176+104
    base=0x3b5c
    ret=0x4e800020
    code=[]
    stub=base+4*(380+3496+52)
    def calls(n):
        for j in range(n):
            code.append(0x48000001|(stub-base-len(code)*4))
    def pad(end):
        code.extend([0x60000000]*(end-len(code)-2))
        code.extend([0x4e800421,ret])
    code.extend([0]*52)
    calls(29)
    pad(432)
    boot=base+4*len(code)
    code.extend([0x100004c4,0x7c0001ce])
    calls(354)
    pad(432+3496)
    helpaddr=base
    code[:52]=[0x60000000]*51+[ret]
    for k in range(4):code[k]=0x48000001|(stub-base-k*4+(k%3)*4)
    if vl:code[6]=0x7c0000ce
    raw=words(*code)
    names=(b"remove\0bootstrap\0list\0Bootstrap launchd\0"+helpname+b"\0")
    names=names.ljust((len(names)+3)//4*4,b"\0")
    labels=stub+169*4
    rows=words(labels,base,labels+22,labels+7,boot,labels+22,labels+17,base+8,labels+22)
    rows+=words(labels+40,helpaddr,labels+22)*(1+int(second))
    body=raw+bytes(169*4)+names+rows
    length=off+len(body)
    head=words(0xfeedface,18,10,2,4,off-28,128)
    seg=struct.pack(">2I16s8I",1,56+68*4,b"__TEXT",base-off,length,0,length,7,5,4,0)
    def sec(name,delta,sz,flags,r1=0,r2=0):
        return struct.pack(">16s16s9I",name,b"__TEXT",base+delta,sz,off+delta,2,0,0,flags,r1,r2)
    sc=(sec(b"__text",0,len(raw),0)+sec(b"__stubs",stub-base,169*4,8,first,stride)+
        sec(b"__cstring",labels-base,len(names),2)+sec(b"__const",labels-base+len(names),len(rows),0))
    thread=words(5,176,1,40,base+52*4).ljust(176,b"\0")
    string=b"\0_fprintf$LDBL128\0_getprogname\0_strlen\0"
    sym=words(2,24,length+169*4,3,length+169*4+36,len(string))
    dyn=words(11,80,0,0,0,0,0,3,*([0]*6+[length,169]+[0]*4))
    return head+seg+sc+thread+sym+dyn+body+words(idx,1,2)+words(0)*166+b"".join(words(string.index(q),0x01000101,0) for q in (b"_fprintf",b"_getprogname",b"_strlen"))+string

class MapTests(unittest.TestCase):
    def test_paths(self):
        lines="\n".join(s.ctl_paths(dispatch_image()))
        self.assertIn("words=52 hits=0/0/0/0",lines)
        self.assertIn("stubs = _fprintf",lines)
        self.assertIn("words=3496 hits=1/0/1/0",lines)
        self.assertEqual(lines.count("word 0x"),2)
    def test_vector_review(self):
        self.assertRaises(s.Stop,s.ctl_paths,dispatch_image(vl=True))
    def test_command_table(self):
        for b in (dispatch_image(helpname=b"other"),dispatch_image(second=True),
                  dispatch_image().replace(b"Bootstrap launchd",b"Bootstrap launchX"),
                  dispatch_image().replace(b"remove",b"removx")):
            self.assertRaises(s.Stop,s.ctl_paths,b)
    def test_bad_stub(self):
        for kw in (dict(first=1),dict(stride=0),dict(idx=3)):
            self.assertRaises(s.Stop,s.ctl_paths,dispatch_image(**kw))
    def test_header_only(self):
        b=fixture()
        generic=b[:11]+bytes(1)+b[12:]
        fat=s.words(0xcafebabe,1,18,10,28,len(b),2)+b
        with patch.object(s,"ctl_paths",return_value=[]):
            for data in (b,fat):
                msg="\n".join(s.ctl_review(data))
                self.assertIn(s.digest(generic),msg)
                self.assertIn(s.digest(b),msg)
            self.assertRaises(s.Stop,s.ctl_review,generic)
            self.assertRaises(s.Stop,s.ctl_review,fat[:-1])
    def test_recovery_names(self):
        for n in ("s212","s213","sbin/lctl.212","sbin/launchd.s212",
                  "sbin/Sahara-212-saved-supervisor","sbin/Sahara-212-staging"):
            self.assertIn(n,s.ABSENT)


class Console(unittest.TestCase):
    # Stand-in programs emit traces, without starting the real loader.
    def check(self,cmd="s214 c",mount=MOUNTS,pid=True,fail="",**env):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text().replace("DYLD_","FAKE_")
            if pid:
                src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/SaharaMount24/mount",tmp+"/mount").replace("/s79/libbsm.dylib",tmp+"/bsm").replace("/s193",tmp+"/s193").replace("/s181",tmp+"/s181").replace("/s185",tmp+"/s185").replace("/s189",tmp+"/s189").replace("/s214",tmp+"/s214")
            src=src.replace("/System/",tmp+"/System/").replace("in /System ","in "+tmp+"/System ")
            plist=root/"System/Library/CoreServices/SystemVersion.plist"
            plist.parent.mkdir(parents=True)
            if fail!="plist":plist.write_bytes(b"" if fail=="empty" else b"plist")
            if fail=="alias":
                plist.rename(root/"real")
                plist.symlink_to(root/"real")
            if fail=="linkdir":
                plist.parent.rename(root/"real")
                plist.parent.symlink_to(root/"real")
            if fail!="bsm": (root/"bsm").touch()
            if fail!="mount":
                m=root/"mount"
                m.write_text('#!/bin/bash\nprintf "%s\\n" "$MOUNTS"\nexit "$MRC"\n')
                m.chmod(0o755)
                if fail=="link":m.rename(root/"alt");m.symlink_to("alt")
            (root/"s193").mkdir()
            (root/"s185").mkdir()
            (root/"s189").mkdir()
            (root/"s214").mkdir()
            (root/"s208").mkdir()
            src=src.replace("/s208",tmp+"/s208")
            if fail!="new":(root/"s189"/s.ICU).touch()
            if fail!="ref":(root/"s208"/"build.txt").write_text(env.pop("REF","9L31b")+"\n")
            (root/"s181").mkdir()
            for name in s.NAMES:
                if fail!=name:(root/"s181"/name).touch()
            if fail=="symlink":
                f=root/"s181/IOKit"
                f.unlink()
                f.symlink_to(root/"bsm")
            for name in ["file","launchctl"]:
                if fail==name:continue
                f=root/("s193" if name=="file" else "s214")/name
                f.write_text(r"""#!/bin/bash
nm=${0##*/}
if [ "$nm" = file ] && [ -f "$HOME/ran" ]; then nm=again; fi
if [ "$nm" = file ]; then touch "$HOME/ran"; fi
path=/s79:/SaharaCompat07/patched
path="$HOME/s181:$path"
path="$HOME/s189:$path"
icu=s189
[ "$FAKE_PRINT_SEGMENTS" = 1 ] || exit 43
printf 'dyld: Mapping /s189/libicucore.A.dylib\n    __TEXT at 0x980000->0xadffff with permissions r.x\n'
if [ "$nm" = "$WRONG" ]; then icu=s181; fi
[ "$FAKE_LIBRARY_PATH" = "$path" ] || exit 42
[ "$FAKE_PRINT_LIBRARIES" = 1 ] && [ "$FAKE_PRINT_INITIALIZERS" = 1 ] || exit 43
if [ "$nm" = "$BAD" ]; then printf '%s\n' "$OUTPUT" >&2; exit "$RC"; fi
trace() {
    if [ "$nm" != "$WHICH" ] || [ "${1##*/}" != "$SKIP" ]; then echo "dyld: loaded: $1"; fi
}
trace "$0"
for f in libSystem.B.dylib libgcc_s.1.dylib libmathCommon.A.dylib; do trace "/SaharaCompat07/patched/$f"; done
trace /SaharaCompat07/patched/libncurses.5.4.dylib
trace /usr/lib/libauto.dylib
for f in CoreFoundation libobjc.A.dylib libstdc++.6.dylib libicucore.A.dylib libedit.2.dylib Security IOKit libz.1.dylib; do
    if [ "$f" = libicucore.A.dylib ]; then trace "$HOME/$icu/$f"; else trace "$HOME/s181/$f"; fi
done
if [ "$nm" = "$EXTRA" ]; then trace "$HOME/s181/libicucore.A.dylib"; fi
case "$nm" in
    file|again) msg="S193 bytes and build OK"
        if [ "$NOBUILD" != 1 ]; then printf 'S193 id %s\n' "${BUILD-9L31b}"; fi ;;
    launchctl)
        [ "$#" = 1 ] && [ "$1" = help ] || exit 44
        printf 'usage: launchctl <command>\n  list    list jobs\n\tremove  remove job\n'
        if [ "$NOMARK" != launchctl ]; then echo '  help     usage'; fi
        exit "${HELP_RC:-0}" ;;
esac
if [ "$nm" != "$NOMARK" ]; then echo "$msg"; fi
if [ "$nm" = "$ZERO" ]; then exit 0; fi
exit 41
""")
                f.chmod(0o755)
            e=dict(PATH="/usr/bin:/bin",MOUNTS=mount,MRC="0",TERM="parent",HOME=tmp,
                   FAKE_LIBRARY_PATH="/SaharaCompat07/patched",FAKE_PRINT_SEGMENTS="1",
                   FAKE_SHARED_REGION="avoid",FAKE_NO_FIX_PREBINDING="1")
            e.update(env)
            r=subprocess.run(["/bin/bash","--noprofile","--norc","-c",src+"\n"+cmd+
                '\nrc=$?; echo kept=$FAKE_LIBRARY_PATH,$TERM,$FAKE_PRINT_SEGMENTS; exit "$rc"'],
                env=e,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,timeout=5)
            self.assertIn("kept="+e["FAKE_LIBRARY_PATH"]+",parent,1",r.stdout,r.stdout)
            return r
    def test_ok(self):
        r=self.check()
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),2)
        self.assertEqual(r.stdout.count("help status=0 commands=yes paths=yes"),1)
        self.assertIn("S214 END.",r.stdout)
    def test_control_stops(self):
        for prog in ("file","again"):
            r=self.check(NOMARK=prog)
            self.assertNotIn("S214 END.",r.stdout)
            self.assertNotEqual(r.returncode,0)
            if prog=="file":self.assertNotIn("S214 B /",r.stdout)
    def test_help_stops(self):
        for args in (dict(HELP_RC="1"),dict(NOMARK="launchctl"),dict(EXTRA="launchctl"),
                     dict(WRONG="launchctl"),dict(WHICH="launchctl",SKIP="Security"),
                     dict(BAD="launchctl",OUTPUT="dyld: incompatible cpu-subtype",RC="133")):
            r=self.check(**args)
            self.assertIn("STOP at B",r.stdout)
            self.assertNotIn("S214 A2",r.stdout)
            self.assertNotEqual(r.returncode,0)
    def test_fail_closed(self):
        for kw in (dict(REF="9L31"),dict(fail="link"),dict(fail="launchctl"),dict(fail="symlink"),
                   dict(fail="empty"),dict(mount=MOUNTS.replace("read-only","rw")),dict(pid=False),
                   dict(FAKE_INSERT_LIBRARIES="yes"),dict(FAKE_IMAGE_SUFFIX="x"),dict(MRC="1"),
                   dict(cmd="s214 bootstrap"),dict(cmd="s214 c extra")):
            r=self.check(**kw)
            self.assertNotEqual(r.returncode,0,r.stdout)
            self.assertNotIn("S214 A /",r.stdout)
    def test_fault(self):
        r=self.check(BAD="launchctl",RC="132",OUTPUT="Fault PC (SRR0): 0x1000")
        for text in ("status=132","Fault PC","STOP at B","TEXT libicucore"):
            self.assertIn(text,r.stdout)
    def test_only_help(self):
        raw=(HERE/"c.sh").read_text()
        for bad in ("/bin/sh","/bin/launchctl","/sbin/launchd","/dev/console","/etc/profile"," -i ","exec ","bootstrap"):
            self.assertNotIn(bad,raw)

class Install(unittest.TestCase):
    def setUp(self):
        v=Volume("test_full_readback")
        v.setUp()
        self.addCleanup(v.doCleanups)
        self.v=v
        self.root=v.root
        self.p=self.root/"s214"
        b=fixture()
        self.generic=b[:11]+bytes(1)+b[12:]
        m=patch.multiple(s,SLICE_LEN=len(b),SLICE_SHA=s.digest(b),MODEL_SHA=s.digest(self.generic))
        m.start()
        self.addCleanup(m.stop)
    def run_install(self,confirm=lambda p:True):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.stage(str(HERE),confirm)
        return out.getvalue()
    def test_add_and_recheck(self):
        old=self.v.tree()
        self.assertIn("S214 G4 READY",self.run_install())
        new=self.v.tree()
        self.assertEqual(set(new)-set(old),{self.p,self.p/"launchctl",self.p/"c.sh"})
        self.assertTrue(all(old[k]==new[k] for k in old))
        self.assertEqual((self.p/"launchctl").read_bytes(),self.generic)
        self.assertEqual((self.p/"c.sh").read_bytes(),(HERE/"c.sh").read_bytes())
        self.assertIn("Verify only",self.run_install(lambda p:self.fail("Unexpected prompt")))
        self.assertEqual(new,self.v.tree())
    def test_cancel(self):
        self.assertRaises(s.Stop,self.run_install,lambda p:False)
        self.assertFalse(self.p.exists())
    def test_changed_media(self):
        def change(p):
            (self.root/"sbin/lctl.212").touch()
            return True
        self.assertRaises(s.Stop,self.run_install,change)
        self.assertFalse(self.p.exists())
    def test_mismatch(self):
        for name in ("MODEL_SHA","SLICE_SHA","SCRIPT_SHA"):
            with patch.object(s,name,"wrong"):
                self.assertRaises(s.Stop,self.run_install)
                self.assertFalse(self.p.exists())
    def test_existing(self):
        self.p.mkdir()
        (self.p/"notes").write_text("preserve")
        tree=self.v.tree()
        self.assertRaises(s.Stop,self.run_install)
        self.assertEqual(tree,self.v.tree())
    def test_link(self):
        self.p.symlink_to(self.root/"s208")
        self.assertRaises(s.Stop,self.run_install)
        self.assertTrue(self.p.is_symlink())
    def test_damage(self):
        self.run_install()
        (self.p/"launchctl").write_bytes(b"keep")
        self.assertRaises(s.Stop,self.run_install)
        self.assertEqual((self.p/"launchctl").read_bytes(),b"keep")
    def test_exclusive(self):
        with patch.object(s.os,"write",return_value=0):
            self.assertRaises(s.Stop,self.run_install)
        self.assertFalse((self.p/"c.sh").exists())
        self.assertRaises(s.Stop,self.run_install)
        self.assertRaises(s.Stop,s.create214,"../c.sh",b"no")

if __name__=="__main__":unittest.main()
