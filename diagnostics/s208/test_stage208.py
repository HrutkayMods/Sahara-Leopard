"""Offline only. Uses temporary directories and stand-in Bash programs."""
import struct,contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage208 as s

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


def mock_icu():
    b=bytearray(s.words(0xfeedface,18,10,6,1,8,0,0,8).ljust(0x4000,b"\0"))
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
    return s.words(0xfeedface,18,10,6,1,8,0,0,8)+bytes(range(256))+bytes([i])
OLD=tuple((name,s.candidate(lib(i))) for i,name in enumerate(s.NAMES))

CONTROLS=tuple((key,s.slot_image(group,VERS)) for (key,n),group in zip(s.SETS,s.groups(fixture())))

OLDER=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode,previous=True)) for mode in s.PREV_MODES)
KEYS=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode,prior_key=True)) for mode in s.KEY_MODES)
VALUES=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode,prior_value=True)) for mode in s.VALUE_MODES)
IMAGES=tuple((mode,s.slot_image(s.groups(fixture())[2],VERS,mode)) for mode in s.MODES)

class Pair(unittest.TestCase):
    def test_script(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"c.sh"
            f.write_text("changed")
            self.assertRaises(s.Stop,s.payload,d,OUTPUT)
            f.unlink()
            f.symlink_to(HERE/"c.sh")
            self.assertRaises(s.Stop,s.payload,d,OUTPUT)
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
class Staging(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"s208"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"old_trace",return_value=[]),patch.object(s,"old_value",return_value=[]),patch.object(s,"old_key",return_value=[]),patch.object(s,"old_boolean",return_value=[]),patch.object(s,"old_slots",return_value=[]),patch.object(s,"old_icu",return_value=(1,2,TEST_HASH)),patch.object(s,"build_ref",return_value=("9Z123",(0,s.digest(SAMPLE),SAMPLE))),patch.object(s,"remove_images",return_value=OUTPUT[1:]),patch.object(s,"old_iter",return_value=[]),patch.object(s,"old_edit",return_value=[]),patch.object(s,"old_copy",return_value=[]),patch.object(s,"old_whole",return_value=[]),patch.object(s,"old_scalar",return_value=[]),patch.object(s,"old_pair",return_value=[]),patch.object(s,"old_array",return_value=[]),patch.object(s,"old_launch",return_value=[]),patch.object(s,"old_cycle",return_value=[]),patch.object(s,"old_combined",return_value=[]),patch.object(s,"old_job",return_value=[]),patch.object(s,"old_walk",return_value=[]),patch.object(s,"old_fields",return_value=[]),patch.object(s,"old_args",return_value=[]),patch.object(s,"old_data",return_value=[]),patch.object(s,"old_files",return_value=[]),patch.object(s,"old_xml",return_value=[]),patch.object(s,"old_copies",return_value=[]),patch.object(s,"prior",return_value=[]),
                  patch.object(s,"preflight",return_value=((self.key,42),VERS)),
                  patch.object(s,"ROOT",str(self.root)),patch.object(s,"target",return_value=self.key),
                  patch.object(s,"guard",return_value=(self.key,42))):
            p.start()
            self.addCleanup(p.stop)
    def stage(self,answer=True):
        log=io.StringIO()
        with contextlib.redirect_stdout(log):
            s.stage(str(HERE),lambda word:answer and word=="disk2s2")
        return log.getvalue()
    def test_y(self):
        log=io.StringIO()
        with patch("sys.stdin",io.StringIO("y\n")), contextlib.redirect_stdout(log):
            s.stage(str(HERE),s.prompt)
        self.assertIn("disk2s2",log.getvalue())
        self.assertIn("Proceed? [y/N]",log.getvalue())
        self.assertIn("G4 READY",log.getvalue())
        self.assertTrue(self.folder.is_dir())
    def test_confirm_variants(self):
        for reply in ("Y\n","yes\n","YES\r\n"):
            with patch("sys.stdin",io.StringIO(reply)), contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(s.prompt(self.key[0]))
    def test_cancel_default(self):
        for reply in ("n\n","N\n","no\n","\n","","y extra\n","ADD s208 disk2s2\n","yesterday\n"):
            with patch("sys.stdin",io.StringIO(reply)), contextlib.redirect_stdout(io.StringIO()):
                self.assertRaises(s.Stop,s.stage,str(HERE),s.prompt)
            self.assertFalse(self.folder.exists())
    def test_existing_no_prompt(self):
        self.stage()
        with contextlib.redirect_stdout(io.StringIO()):
            s.stage(str(HERE),lambda word:self.fail("Prompt on verification"))
    def test_create(self):
        self.assertIn("G4 READY",self.stage())
        for n,b in s.payload(str(HERE),OUTPUT):
            f=self.folder/n
            self.assertEqual(f.read_bytes(),b)
            self.assertEqual(bool(f.stat().st_mode&0o111),n in s.REMOVE_MODES)
    def test_verify_only(self):
        self.stage()
        stamp=[(x,x.stat().st_mtime_ns) for x in self.folder.iterdir()]
        self.assertIn("Verification only",self.stage(False))
        self.assertTrue(all(x.stat().st_mtime_ns==t for x,t in stamp))
    def test_decline(self):
        self.assertRaises(s.Stop,self.stage,False)
        self.assertFalse(self.folder.exists())
    def test_changed_device(self):
        with patch.object(s,"guard",side_effect=[(self.key,43)]):
            self.assertRaises(s.Stop,self.stage)
        self.assertFalse(self.folder.exists())
    def test_link(self):
        self.folder.symlink_to(self.root)
        self.assertRaises(s.Stop,self.stage)
        self.assertEqual(list(self.root.iterdir()),[self.folder])
    def test_partial(self):
        self.folder.mkdir()
        f=self.folder/"p00"
        f.write_bytes(b"old")
        self.assertRaises(s.Stop,self.stage)
        self.assertEqual(f.read_bytes(),b"old")
    def test_modified(self):
        self.stage()
        f=self.folder/"c.sh"
        f.write_bytes(b"changed")
        self.assertRaises(s.Stop,self.stage)
        self.assertEqual(f.read_bytes(),b"changed")
    def test_unexpected(self):
        self.stage()
        (self.folder/"other").touch()
        self.assertRaises(s.Stop,self.stage)
    def test_early_failure(self):
        with patch.object(s,"create_only",side_effect=OSError()):
            self.assertRaises(OSError,self.stage)
        self.assertFalse((self.folder/"c.sh").exists())
    def test_race(self):
        self.folder.mkdir()
        self.assertRaises(OSError,s.install,self.key,s.payload(str(HERE),OUTPUT))
        self.assertFalse(list(self.folder.iterdir()))
    def test_unknown_output(self):
        self.assertRaises(s.Stop,s.create_only,"../outside",b"x")

    def test_hardlink(self):
        self.stage()
        (self.root/"other").hardlink_to(self.folder/"c.sh")
        self.assertRaises(s.Stop,self.stage)
    def test_post_change(self):
        with patch.object(s,"guard",side_effect=[(self.key,42),(self.key,43)]):
            self.assertRaises(s.Stop,self.stage)
    def test_exclusive(self):
        old=os.getcwd()
        try:
            os.chdir(self.root)
            Path("c.sh").write_bytes(b"old")
            self.assertRaises(FileExistsError,s.create_only,"c.sh",b"new")
            self.assertEqual(Path("c.sh").read_bytes(),b"old")
        finally:
            os.chdir(old)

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
            if rel in [row[1] for row in s.LIBS]:data=lib(42)
            for i,(leaf,source) in enumerate(s.PRIVATE):
                if rel==source:data=lib(i)
            f.write_bytes(data)
            f.chmod(0o755)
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
        self.plist.write_bytes(self.xml)
        guard=patch.multiple(s,ICU_SHA=TEST_HASH,PINS=tuple(pins),ROOT=str(self.root))
        disk=patch.object(s,"target",return_value=self.key)
        disk.start()
        self.addCleanup(disk.stop)
        guard.start()
        self.addCleanup(guard.stop)
    def run_stage(self,reply=True):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.stage(str(HERE),lambda word:reply)
        return out.getvalue()
    def test_leopard_field_generation(self):
        # Use the full staging path, including the source table and readback.
        class LeopardTuple(tuple):
            def __getattribute__(self,name):
                if name in ("index","count"):
                    raise AttributeError("tuple object has no attribute "+name)
                return super().__getattribute__(name)
        with patch.multiple(s,FIELD_MODES=LeopardTuple(s.FIELD_MODES),WALK_MODES=LeopardTuple(s.WALK_MODES),JOB_MODES=LeopardTuple(s.JOB_MODES),COMBINED_MODES=LeopardTuple(s.COMBINED_MODES),CYCLE_MODES=LeopardTuple(s.CYCLE_MODES),LD_MODES=LeopardTuple(s.LD_MODES),ARRAY_MODES=LeopardTuple(s.ARRAY_MODES),PAIR_MODES=LeopardTuple(s.PAIR_MODES),SCALAR_MODES=LeopardTuple(s.SCALAR_MODES),WHOLE_MODES=LeopardTuple(s.WHOLE_MODES),COPY_MODES=LeopardTuple(s.COPY_MODES),EDIT_MODES=LeopardTuple(s.EDIT_MODES),ITER_MODES=LeopardTuple(s.ITER_MODES),REMOVE_MODES=LeopardTuple(s.REMOVE_MODES)):
            self.assertIn("S208 G4 READY",self.run_stage())
            for name,expected in REMOVALS:
                self.assertEqual((self.root/"s208"/name).read_bytes(),expected)
            self.assertIn("Verification only",self.run_stage(False))
    def test_only_addition(self):
        before={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        self.assertIn("S208 G4 READY",self.run_stage())
        after={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        for name,blob in s.payload(str(HERE),OUTPUT):
            self.assertEqual(after.pop(self.root/"s208"/name)[1],blob)
        self.assertEqual(before,after)
    def test_207_changes(self):
        for name,blob in PRIOR_ITER:
            f=self.root/"s207"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_iter_at_confirmation(self):
        def answer(dev):
            (self.root/"s207/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_206_changes(self):
        for name,blob in PRIOR_EDIT:
            f=self.root/"s206"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_edit_at_confirmation(self):
        def answer(dev):
            (self.root/"s206/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_205_changes(self):
        for name,blob in PRIOR_COPY:
            f=self.root/"s205"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_copy_at_confirmation(self):
        def answer(dev):
            (self.root/"s205/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_204_changes(self):
        for name,blob in PRIOR_WHOLE:
            f=self.root/"s204"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_whole_at_confirmation(self):
        def answer(dev):
            (self.root/"s204/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_203_changes(self):
        for name,blob in PRIOR_SCALAR:
            f=self.root/"s203"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_scalar_at_confirmation(self):
        def answer(dev):
            (self.root/"s203/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_202_changes(self):
        for name,blob in PRIOR_PAIR:
            f=self.root/"s202"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_pair_at_confirmation(self):
        def answer(dev):
            (self.root/"s202/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_201_changes(self):
        for name,blob in PRIOR_ARRAY:
            f=self.root/"s201"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_array_at_confirmation(self):
        def answer(dev):
            (self.root/"s201/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_200_changes(self):
        for name,blob in PRIOR_LAUNCH:
            f=self.root/"s200"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_launch_at_confirmation(self):
        def answer(dev):
            (self.root/"s200/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_199_changes(self):
        for name,blob in PRIOR_CYCLE:
            f=self.root/"s199"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_cycle_at_confirmation(self):
        def answer(dev):
            (self.root/"s199/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_198_changes(self):
        for name,blob in PRIOR_COMBINED:
            f=self.root/"s198"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_combined_at_confirmation(self):
        def answer(dev):
            (self.root/"s198/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_197_changes(self):
        for name,blob in PRIOR_JOB:
            f=self.root/"s197"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_job_at_confirmation(self):
        def answer(dev):
            (self.root/"s197/job.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_196_changes(self):
        for name,blob in PRIOR_WALK:
            f=self.root/"s196"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_walk_at_confirmation(self):
        def answer(dev):
            (self.root/"s196/fields.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_195_changes(self):
        for name,blob in PRIOR_FIELDS:
            f=self.root/"s195"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_fields_at_confirmation(self):
        def answer(dev):
            (self.root/"s195/fields.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_194_changes(self):
        for name,blob in PRIOR_ARGS:
            f=self.root/"s194"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_sample_at_confirmation(self):
        def answer(dev):
            (self.root/"s194/args.plist").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_193_changes(self):
        for name,blob in NEWFILES:
            f=self.root/"s193"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_192_changes(self):
        for name,blob in FILES:
            f=self.root/"s192"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_same_build_different_content(self):
        self.run_stage()
        self.plist.write_bytes(self.xml.replace(b"1.0",b"1.1"))
        self.assertRaises(s.Stop,self.run_stage)
    def test_191_changes(self):
        for name,blob in XML:
            f=self.root/"s191"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_182_control_changes(self):
        for name,blob in CONTROLS:
            f=self.root/"s182"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_182_change_at_prompt(self):
        def answer(dev):
            (self.root/"s182/full").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_183_control_changes(self):
        for name,blob in OLDER:
            f=self.root/"s183"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_183_change_at_prompt(self):
        def answer(dev):
            (self.root/"s183/value").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_184_control_changes(self):
        for name,blob in KEYS:
            f=self.root/"s184"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_184_change_at_prompt(self):
        def answer(dev):
            (self.root/"s184/utf8").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_185_control_changes(self):
        for name,blob in VALUES:
            f=self.root/"s185"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_185_change_at_prompt(self):
        def answer(dev):
            (self.root/"s185/dict").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_trace_changed(self):
        for name,blob in IMAGES:
            f=self.root/"s186"/name
            f.write_bytes(blob+b"x")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s208").exists())
    def test_private_digest(self):
        with patch.object(s,"ICU_SHA","bad"):
            self.assertRaises(s.Stop,self.run_stage)
            self.assertFalse((self.root/"s208").exists())
    def test_readback(self):
        self.run_stage()
        self.assertIn("Verification only",self.run_stage())
        self.assertEqual((self.root/"s181"/s.ICU).read_bytes(),ORIG)
        self.assertEqual((self.root/"s189"/s.ICU).read_bytes(),NEW)
        f=self.root/"s189"/s.ICU
        f.write_bytes(ORIG)
        self.assertRaises(s.Stop,self.run_stage)
        self.assertEqual(f.read_bytes(),ORIG)
    def test_old_programs(self):
        for name,indices in s.PROBES:
            f=self.root/"s180"/name
            data=f.read_bytes()
            f.write_bytes(data[:-1]+b"x")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(data)
            self.assertFalse((self.root/"s208").exists())
    def test_old_probe_changed(self):
        def change(dev):
            (self.root/"s180/base").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),change)
        self.assertFalse((self.root/"s208").exists())
    def test_private_change(self):
        self.run_stage()
        (self.root/"s181/CoreFoundation").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_stage)
        self.assertEqual((self.root/"s181/CoreFoundation").read_bytes(),b"changed")
    def test_wrong_alias(self):
        (self.root/s.ZLIB).unlink()
        (self.root/s.ZLIB).symlink_to("libz.1.2.4.dylib")
        self.assertRaises(s.Stop,self.run_stage)
    def test_override(self):
        (self.root/"s79/IOKit").touch()
        self.assertRaises(s.Stop,self.run_stage)
    def test_not_executable(self):
        self.run_stage()
        (self.root/"s181/libedit.2.dylib").chmod(0o644)
        self.assertRaises(s.Stop,self.run_stage)
    def test_all_pins(self):
        for rel,h in s.PINS:
            f=self.root/rel
            data=f.read_bytes()
            f.write_bytes(b"changed")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(data)
            self.assertFalse((self.root/"s208").exists())
    def test_armed(self):
        for rel in s.ABSENT:
            f=self.root/rel
            f.touch()
            self.assertRaises(s.Stop,self.run_stage)
            f.unlink()
    def test_unexpected_mode(self):
        (self.root/"bin/sh").chmod(0o4777)
        self.assertRaises(s.Stop,self.run_stage)
    def test_link(self):
        f=self.root/"bin/launchctl"
        f.unlink()
        f.symlink_to("sh")
        self.assertRaises(s.Stop,self.run_stage)
    def test_change_after_yes(self):
        def answer(dev):
            (self.root/"sbin/launchd").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s208").exists())
    def test_pin(self):
        wrapper=(HERE/"stage208.sh").read_text()
        self.assertIn(s.digest((HERE/"stage208.py").read_bytes()),wrapper)
        self.assertIn('"$pkg/stage208.py"',wrapper)
        self.assertIn(s.digest((HERE/"c.sh").read_bytes()),(HERE/"stage208.py").read_text())


    xml=SAMPLE
    def test_xml(self):
        self.plist.write_bytes(self.xml)
        self.assertIn("G4 XML ProductBuildVersion=9Z123",self.run_stage())
        hint=self.root/"s208/build.txt"
        self.assertEqual(hint.read_bytes(),b"9Z123\n")
        self.plist.write_bytes(self.xml.replace(b"9Z123",b"9A456"))
        self.assertRaises(s.Stop,self.run_stage)
        self.assertEqual(hint.read_bytes(),b"9Z123\n")
    def test_optional(self):
        for bad in (b"",b"bplist00",self.xml*2,self.xml+b"x"*65536,b"<!--"+self.xml+b"-->",self.xml.replace(b"9Z123",b"$(x)"),self.xml.replace(b"9Z123",b"x"*32),b'<!ENTITY foo "no">'+self.xml):
            self.plist.write_bytes(bad)
            self.assertEqual(s.build_ref(self.key[2])[0],"?")
        self.plist.unlink()
        self.plist.symlink_to(self.root/"s181"/s.ICU)
        self.assertEqual(s.build_ref(self.key[2]),("?",None))
    def test_reference(self):
        for bad in ("","9X\n","?x","a b","x"*32,"<&'"):
            self.assertRaises(s.Stop,s.reference,bad)
    def test_missing_ref(self):
        self.plist.unlink()
        self.assertRaises(s.Stop,self.run_stage)
        self.assertFalse((self.root/"s208").exists())
    def test_change_at_confirm(self):
        def change(name):
            self.plist.write_bytes(self.xml.replace(b"9Z123",b"9Z456"))
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),change)
        self.assertFalse((self.root/"s208").exists())
    def test_icu_unsafe(self):
        f=self.root/"s189"/s.ICU
        f.chmod(0o644)
        self.assertRaises(s.Stop,self.run_stage)
        f.unlink()
        f.symlink_to(self.root/"s181"/s.ICU)
        self.assertRaises(s.Stop,self.run_stage)
        self.assertFalse((self.root/"s208").exists())

def run_callback(image,address,context,mem,k,v,capacity=3):
    # Execute the generated leaf routine, including its return and store bounds.
    pc=address-4096
    section=image.index(b"__text"+bytes(10)+b"__TEXT"+bytes(10))
    size,offset=struct.unpack_from(">II",image,section+36)
    assert offset==1280
    reg=[None]*32
    reg[3:6]=[k,v,context]
    eq=None
    for _ in range(32):
        assert 1308<=pc<offset+size and pc%4==0
        op=struct.unpack_from(">I",image,pc)[0]
        pc+=4
        imm=op&65535
        if op==0x80c50000:reg[6]=mem[context]
        elif op>>16==0x2c06:eq=reg[6]==imm
        elif op>>16==0x4082:
            assert eq is not None
            if not eq:pc+=imm-4
        elif op>>16==0x38c0:reg[6]=imm
        elif op>>26==36:
            assert ((op>>16)&31)==5 and imm in range(0,4+8*capacity,4)
            source=(op>>21)&31
            assert source in (3,4,6)
            mem[context+imm]=reg[source]
        elif op==0x4e800020:return
        else:raise AssertionError(hex(op))
    raise AssertionError("callback did not return")

def emulate(image,bad="",empty=None,build=b"9Z123",raw=SAMPLE,args=False,fields=False,walk=False,order=None,job=False,combined=False,cycle=False,bridge=False,array_data=False,pair=False,scalar=False,whole=False,copying=False,editing=False,iterating=False,visits=None,removing=False):
    iterating=iterating or removing
    removed=0
    restored=False
    auto_visits=visits is None
    copying=copying or iterating
    keyptr=0x91900000
    names207={}
    if visits is None:visits=(2,0,4,1,3)
    copying=copying or editing
    edits={}
    fresh={}
    whole=whole or copying
    clone=0x91800000
    cloned=False
    dead=[]
    children=[]
    contents={}
    clonekeys=(b"Label",b"ProgramArguments",b"RunAtLoad",b"KeepAlive",b"StartInterval")
    pair=pair or whole
    start=12288 if whole else 8192
    msg_off=8000 if editing else 7936 if whole else s.SLOT_MESSAGE
    bridge=bridge or scalar
    readback=[]
    array_data=array_data or pair
    table={}
    owner=0x91703000
    bridge=bridge or array_data
    items=[]
    stored={}
    combined=combined or cycle or bridge
    ld_dict,ld_str,ld_ptr=0x91700000,0x91701000,0x91702000
    ld_bytes=None
    inserted=freed=False
    def stack(addr,size):
        return b"".join(struct.pack(">I",mem[addr+i]) for i in range(0,size,4))[:size]
    frame=192 if combined else 128
    if combined:
        if order is None:order=(3,1,4,0,2)
        if raw is SAMPLE:raw=s.COMBINED_XML
    jobtest=job
    if order is None:order=(1,0) if jobtest else (2,0,1)
    if jobtest and raw is SAMPLE:raw=s.JOB_XML
    if walk and raw is SAMPLE:raw=s.FIELD_XML
    returned=[0x91400000+i for i in range(5 if combined else 3)]
    if fields and raw is SAMPLE:raw=s.FIELD_XML
    keys=[0x91200000+i for i in range(3)]
    vals=[0x91300000+i for i in range(3)]
    selected=None
    if args and raw is SAMPLE:raw=s.ARG_XML
    arrkey,job,nested=0x91100000,0x91100001,0x91100002
    strings=[0x91100003,0x91100004,0x91100005]
    # Limited big-endian model with stand-in call targets. Resolve the
    # ordinal and address from the generated executable's symbol table.
    names=s.imports(image,201 if removing else 200 if iterating else 199 if copying else 198 if whole else 194 if pair else 193 if scalar else 191 if bridge else 183)
    assert 183<=len(names)<=(201 if removing else 200 if iterating else 199 if copying else 198 if whole else 194 if pair else 193 if scalar else 191) if bridge else len(names)==183
    byaddr={0x80010000+4*i:(name.decode(),num) for i,(name,num,_) in enumerate(names)}
    mem={start+i*4:0 if i==empty else addr for i,addr in enumerate(byaddr)}
    obj=0x91001000
    url=0x91002000
    value=0x91003000
    buf=bytearray(32)
    released=[]
    data,parsed=0x91004000,0x91005000
    original,encoded=0x91006000,0x91007000
    before_walk=[url,data,original,encoded] if cycle else [url,data]
    if combined:
        objects=[value,nested]+vals
        texts=returned+[value]+strings
        expected_texts=[b"Label",b"ProgramArguments",b"RunAtLoad",b"KeepAlive",b"StartInterval",
                        b"org.sahara.test",b"/sample",b"--label","caf\u00e942".encode("utf8")]
    for addr,(name,num) in byaddr.items():
        if name=="__kCFSystemVersionBuildVersionKey":
            assert num==2
            mem[addr]=0 if bad=="null" else obj
    calls=[]
    out=[]
    reads=[]
    r=[0]*32
    r[1]=0x400000
    pc=1280
    eq=False
    ctr=0
    baseptr=0x91500000
    compared=0
    for step in range((5100 if copying else 3600)+10*len(raw)):
        op=struct.unpack_from(">I",image,pc)[0]
        pc+=4
        primary=op>>26
        rd=(op>>21)&31
        ra=(op>>16)&31
        u=op&65535
        base=r[ra] if ra else 0
        imm=u-65536 if u>=32768 else u
        if primary==32:
            r[rd]=mem[base+imm]
            if not calls and r[1]==0x400000:reads.append(base+imm)
        elif primary==34 and ra==1:
            assert rd==6 and calls[-1]=="_CFStringGetCString" and ((jobtest and 96<=imm<116) or (combined and 144<=imm<164))
            r[rd]=struct.pack(">I",mem[base+(imm&~3)])[imm%4]
        elif primary==34 and iterating and calls[-1]=="_launch_data_dict_iterate":
            assert not freed and imm==0
            if ra==3:
                assert rd==6 and base in names207
                r[rd]=names207[base]
            else:
                assert ra==4 and rd==7 and 88<=base-4096-msg_off<=161
                r[rd]=image[base-4096]
        elif primary==34 and pair and calls[-1]=="_launch_data_get_string":
            pos=r[3]-ld_ptr
            ref=112 if read_idx==3 else 64+8*read_idx
            if editing and read_idx==1 and 6 in edits and not dead:ref=162
            assert not freed and imm==0 and 0<=pos<len(ld_bytes)
            if ra==3:
                assert rd==6
                r[rd]=ld_bytes[pos]^int(bad=="ldbyte%d.%d"%(read_idx,pos))
            else:
                assert ra==4 and rd==7 and base==4096+msg_off+ref+pos
                r[rd]=image[base-4096]
        elif primary==34 and array_data and calls[-1]=="_launch_data_get_string":
            assert not freed and 0<=imm<8
            if ra==3:
                assert rd==6 and base==ld_ptr
                r[rd]=ld_bytes[imm]^int(bad=="ldbyte%d.%d"%(read_idx,imm))
            else:
                assert ra==4 and rd==7 and base==4096+s.SLOT_MESSAGE+64+8*read_idx
                r[rd]=image[base+imm-4096]
        elif primary==34 and bridge and ra==3 and calls[-1]=="_launch_data_get_string":
            assert rd==6 and base==ld_ptr and calls[-1]=="_launch_data_get_string"
            assert not freed and 0<=imm<len(ld_bytes)
            r[rd]=ld_bytes[imm]^int(bad=="ldbyte%d"%imm)
        elif primary==34:
            assert released==[url] and calls[-1]=="_CFDataGetBytePtr"
            assert compared<len(raw)
            if rd==6:
                assert base+imm==baseptr+compared
                r[rd]=raw[compared]
            else:
                assert rd==7 and base+imm==start+1024+compared
                r[rd]=image[base+imm-4096]
                compared+=1
        elif op==0x7c063800:eq,lt,gt=r[6]==r[7],r[6]<r[7],r[6]>r[7]
        elif primary==11:eq,lt,gt=r[ra]==imm,r[ra]<imm,r[ra]>imm
        elif primary==14:r[rd]=base+imm
        elif primary==37:
            assert rd==ra==1 and imm==-frame
            mem[base+imm]=r[rd]
            r[ra]=base+imm
        elif primary==36:
            assert ra==1 and imm in range(64,188 if pair else 180 if bridge else 172 if combined else 124,4)
            mem[base+imm]=r[rd]&0xffffffff
            if 80<=imm<112:struct.pack_into(">I",buf,imm-80,r[rd]&0xffffffff)
        elif op==0x7cc428ae:
            assert r[4]==r[1]+80 and 0<=r[5]<32
            r[6]=buf[r[5]]
        elif op==0x7cc429ae:
            assert r[4]==r[1]+80 and 0<r[5]<32 and r[6]==10 and buf[r[5]]==0
            buf[r[5]]=r[6]
        elif primary==15:r[rd]=(base+(imm<<16))&0xffffffff
        elif primary==24:r[ra]=r[rd]|u
        elif primary==28:
            r[ra]=r[rd]&u
            eq=r[ra]==0
        elif primary==16:
            if op>>16==0x4182:take=eq
            elif op>>16==0x4082:take=not eq
            elif op>>16==0x4180:take=lt
            elif op>>16==0x4181:take=gt
            else:raise AssertionError(hex(op))
            if take:pc+=imm-4
        elif primary==18:
            assert op&3==0
            pc+=(op&0x3fffffc)-(0x4000000 if op&0x2000000 else 0)-4
        elif op==0x7c033000:eq,lt,gt=r[3]==r[6],r[3]<r[6],r[3]>r[6]
        elif op==0x7d8903a6:ctr=r[12]
        elif op==0x4e800421:
            assert r[1]==0x400000-frame
            name,provider=byaddr[ctr]
            local=bridge and name.startswith("_launch_data_")
            assert provider==(6 if local else 2) and r[12]==ctr
            calls.append(name)
            assert parsed not in released
            if local and scalar:
                assert not freed and released==[url,data] and calls.count("_CFDictionaryGetValue")==5
                fn=name[len("_launch_data_"):]
                idx=len(table)
                fields203=[b"RunAtLoad",b"KeepAlive",b"StartInterval"]
                if fn=="alloc":
                    assert r[3]==1
                    result=0 if bad=="alloc" else owner
                elif fn=="get_type":
                    if r[3]==owner:result=1+int(bad=="ownertype")
                    else:
                        k=readback[-1]
                        assert r[3]==table[fields203[k]]
                        result=(6 if k<2 else 4)+int(bad=="kind%d"%k)
                elif fn=="dict_get_count":
                    assert r[3]==owner
                    result=idx+int(bad=="total%d"%idx)
                elif fn in ("new_bool","new_integer"):
                    if fn=="new_bool":assert idx in (0,1) and r[3]==1-idx
                    else:assert idx==2 and r[3:5]==[0,300]
                    result=0 if bad=="new%d"%idx else ld_str+idx
                    stored[result]=r[3] if idx<2 else r[4]
                elif fn in ("dict_insert","dict_lookup"):
                    assert r[3]==owner
                    offset=r[5 if fn=="dict_insert" else 4]-4096
                    key=image[offset:image.index(b"\0",offset)]
                    if fn=="dict_insert":
                        assert key==fields203[idx] and r[4]==ld_str+idx and r[4] in stored and not readback
                        table[key]=r[4]
                        result=0x100+int(bad!="insert%d"%idx)
                    else:
                        k=idx-len(readback)-1
                        assert k>=0 and key==fields203[k]
                        readback.append(k)
                        result=0 if bad=="miss%d"%k else table[key]+int(bad=="wrong%d"%k)
                elif fn in ("get_bool","get_integer"):
                    k=readback[-1]
                    assert r[3]==table[fields203[k]]
                    if fn=="get_bool":
                        assert k<2
                        result=0x100|(stored[r[3]]^int(bad=="bit%d"%k))
                    else:
                        assert k==2
                        low=stored[r[3]]+int(bad=="low")
                        result=int(bad=="high")
                elif fn=="free":
                    assert r[3]==owner and readback==list(reversed(range(idx)))
                    result=0xdead
                    freed=True
                else:raise AssertionError(fn)
            elif local and array_data:
                assert not freed and released==[url,data] and calls.count("_CFDictionaryGetValue")==5
                fn=name[len("_launch_data_"):]
                idx=len(items)
                if copying and fn=="copy":
                    assert not cloned and not dead and r[3]==owner
                    assert list(table)==list(clonekeys) and len(items)==3 and readback==[2,1,0]
                    cloned=True
                    children=[table[key] for key in clonekeys]+list(items)
                    contents={clone+1+i:stored[x] for i,x in enumerate(children) if x in stored}
                    result={"no_copy":0,"same_root":owner}.get(bad,clone)
                elif removing and cloned and fn=="dict_remove":
                    assert not dead and not restored and r[3]==clone and removed<2
                    assert r[4]==4096+msg_off+128 and image[msg_off+128:msg_off+138]==b"RunAtLoad\0"
                    if not removed:del contents[clone+3]
                    removed+=1
                    result=0x100|((removed==1)^(bad=="remove%d"%removed))
                elif removing and removed and r[3]==owner and fn in ("dict_get_count","dict_lookup"):
                    assert not dead and not restored
                    if fn=="dict_get_count":
                        result=len(table)-int(bad=="original_count")
                    else:
                        assert r[4]==4096+msg_off+128
                        result=table[clonekeys[2]]+int(bad=="original_id")
                elif removing and removed and fn=="get_bool" and r[3]==table[clonekeys[2]]:
                    assert not dead and not restored
                    result=0x100|(stored[r[3]]^int(bad=="original_bit"))
                elif removing and removed and fn=="new_bool":
                    assert not dead and not restored and removed==2 and r[3]==1
                    result=0 if bad=="restore_alloc" else clone+18
                    contents[result]=r[3]
                elif removing and removed and fn=="dict_insert":
                    assert not dead and not restored and removed==2
                    assert r[3:6]==[clone,clone+18,4096+msg_off+128] and r[4] in contents
                    edits[2]=r[4]
                    restored=True
                    result=0x100|int(bad!="restore_insert")
                elif iterating and fn=="dict_iterate":
                    if removing and not restored and auto_visits:
                        visits=tuple(i for i in visits if i!=2)
                    assert cloned and r[3]==clone and clone not in dead
                    assert r[4]-4096==image.index(s.words(*s.walk_callback(5)))
                    assert r[5]==r[1]+124 and all(mem[r[5]+j]==0 for j in range(0,44,4))
                    for i in visits:
                        rawkey=clonekeys[i]+b"\0"
                        ptr=keyptr+32*i
                        for off,byte in enumerate(rawkey):
                            names207[ptr+off]=byte^int(bad=="key%d.%d"%(i,off))
                        valptr=edits.get(i,clone+1+i)
                        if bad=="badpair%d"%i:valptr=clone+1+(i+1)%5
                        if bad=="nilvalue%d"%i:valptr=0
                        if bad=="foreign%d"%i:valptr=0x91911000
                        if bad=="nilkey%d"%i:ptr=0
                        run_callback(image,r[4],r[5],mem,valptr,ptr,5)
                    assert mem[r[5]]==min(len(visits),6)
                    result=0xdead
                elif copying and cloned and fn=="free":
                    assert r[3] in (owner,clone) and r[3] not in dead
                    dead.append(r[3])
                    if r[3]==owner:
                        stored.clear()
                        items.clear()
                        table.clear()
                    else:
                        contents.clear()
                    freed=len(dead)==2
                    result=0xdead
                elif editing and cloned and fn in ("new_integer","new_bool","new_string"):
                    assert not dead
                    if fn=="new_integer":
                        assert not edits and r[3:5]==[0,600]
                        j=4
                        val=r[4]
                    elif fn=="new_bool":
                        assert list(fresh)==[4] and r[3]==0
                        j=2
                        val=r[3]
                    else:
                        assert list(fresh)==[4,2] and r[3]==4096+msg_off+162
                        j=6
                        val=image[r[3]-4096:r[3]-4096+8]
                        assert val==b"changed\0"
                    result=clone+16+j
                    fresh[j]=result
                    contents[result]=val
                    if bad=="new_edit%d"%j:result=0
                elif editing and cloned and fn in ("dict_insert","array_set_index"):
                    assert not dead
                    if fn=="dict_insert":
                        assert r[3]==clone
                        off=r[5]-4096
                        j=clonekeys.index(image[off:image.index(b"\0",off)])
                        assert j in (2,4)
                    else:
                        assert r[3]==clone+2 and r[5]==1
                        j=6
                    assert r[4]==fresh[j] and j not in edits
                    result=0x100+int(bad!="fail_edit%d"%j)
                    if bad!="ignore_edit%d"%j:
                        edits[j]=r[4]
                        del contents[clone+1+j]
                    if bad=="leak%d"%j:stored[children[j]]=contents[r[4]]
                elif editing and cloned and dead==[clone]:
                    assert owner not in dead
                    if fn=="dict_get_count":
                        assert r[3]==owner
                        result=len(table)+int(bad=="source_count")
                    elif fn in ("dict_lookup","array_get_index"):
                        if fn=="dict_lookup":
                            assert r[3]==owner
                            off=r[4]-4096
                            key=image[off:image.index(b"\0",off)]
                            result=table[key]
                        else:
                            assert r[3]==ld_dict and r[4]<3
                            result=items[r[4]]
                        if bad=="source_id%d"%children.index(result):result=0
                    else:
                        j=-1 if r[3]==owner else children.index(r[3])
                        if fn=="get_type":
                            result=(7,2,6,6,4,7,7,7,1)[j]+int(bad=="source_type%d"%j)
                        elif fn=="array_get_count":
                            assert j==1
                            result=len(items)+int(bad=="source_size")
                        elif fn=="get_string":
                            assert j in (0,5,6,7)
                            read_idx=3 if j==0 else j-5
                            ld_bytes=stored[r[3]]
                            if bad=="source_value%d"%j:ld_bytes=b"X"+ld_bytes[1:]
                            result=ld_ptr
                        elif fn=="get_bool":
                            assert j in (2,3)
                            result=0x100|(stored[r[3]]^int(bad=="source_value%d"%j))
                        elif fn=="get_integer":
                            assert j==4
                            result=int(bad=="source_high")
                            low=stored[r[3]]+int(bad=="source_value4")
                        else:raise AssertionError(fn)
                elif copying and cloned and clone<=r[3]<=clone+22:
                    assert clone not in dead
                    index=r[3]-clone-1
                    fault=bad[5:] if owner in dead and bad.startswith("late_") else bad
                    if (editing or removing) and edits:
                        if bad.startswith("edited_"):fault=bad[7:]
                        if index>=15:index-=15
                        if index in edits:assert r[3]==edits[index]
                    if fn=="get_type":
                        result=(7,2,6,6,4,7,7,7,1)[index]+int(fault=="kind_copy%d"%index)
                    elif fn=="dict_get_count":
                        assert r[3]==clone
                        result=5-int(fault=="copy_count")
                        if removed and not restored:result-=int(bad!="size_after%d"%removed)
                    elif fn in ("dict_lookup","array_get_index"):
                        if fn=="dict_lookup":
                            assert r[3]==clone
                            offset=r[4]-4096
                            key=image[offset:image.index(b"\0",offset)]
                            j=clonekeys.index(key)
                        else:
                            assert index==1 and r[4]<3
                            j=5+r[4]
                        result=edits.get(j,clone+1+j)
                        if removed and not restored:
                            assert j==2
                            if bad!="found_after%d"%removed:result=0
                        if fault=="alias%d"%j:result=children[j]
                        if fault=="absent%d"%j:result=0
                        if fault=="swap_copy" and j in (5,6):result=clone+1+(11-j)
                    elif fn=="array_get_count":
                        assert index==1
                        result=3-int(fault=="copy_size")
                    elif fn=="get_string":
                        assert index in (0,5,6,7)
                        read_idx=(calls.count("_launch_data_get_string")-6)%4
                        ld_bytes=contents[r[3]]
                        if fault=="corrupt%d"%index:ld_bytes=ld_bytes[:-1]+b"!"
                        result=0 if fault=="ptr_copy%d"%index else ld_ptr
                    elif fn=="get_bool":
                        assert index in (2,3)
                        result=0x100|(contents[r[3]]^int(fault=="flip_copy%d"%index))
                    elif fn=="get_integer":
                        assert index==4
                        result=int(fault=="copy_high")
                        low=contents[r[3]]+int(fault=="copy_low")
                    else:raise AssertionError(fn)
                elif copying and cloned:
                    assert owner not in dead and fn=="array_get_index" and r[3]==ld_dict
                    assert r[4]<3
                    result=items[r[4]]
                elif whole and fn in ("new_bool","new_integer"):
                    k=len(table)-2
                    if fn=="new_bool":assert k in (0,1) and r[3]==1-k
                    else:assert k==2 and r[3:5]==[0,300]
                    result=0 if bad=="scalar%d"%k else ld_str+4+k
                    stored[result]=r[3] if k<2 else r[4]
                elif whole and fn in ("get_type","get_bool","get_integer") and ld_str+4<=r[3]<=ld_str+6:
                    k=r[3]-ld_str-4
                    assert readback[-1]==k
                    if fn=="get_type":
                        result=(6 if k<2 else 4)+int(bad=="scalar_kind%d"%k)
                    elif fn=="get_bool":
                        assert k<2
                        result=0x100|(stored[r[3]]^int(bad=="bit%d"%k))
                    else:
                        assert k==2
                        result=int(bad=="high")
                        low=stored[r[3]]+int(bad=="low")
                elif pair and fn=="alloc" and r[3]==1:
                    assert idx==3 and not table
                    result=0 if bad=="owner" else owner
                elif pair and fn=="get_type" and r[3]==owner:
                    result=1+int(bad=="ownertype")
                elif pair and fn=="new_string" and idx==3:
                    assert r[3]==r[1]+144
                    stored[ld_str+3]=stack(r[3],16)
                    result=0 if bad=="new3" else ld_str+3
                elif pair and fn in ("dict_insert","dict_lookup"):
                    assert r[3]==owner
                    offset=r[5 if fn=="dict_insert" else 4]-4096
                    key=image[offset:image.index(b"\0",offset)]
                    extra=(b"RunAtLoad",b"KeepAlive",b"StartInterval")
                    if whole and key in extra:
                        k=extra.index(key)
                        if fn=="dict_insert":
                            assert list(table)==[b"Label",b"ProgramArguments"]+list(extra[:k])
                            assert not readback and key not in table and r[4]==ld_str+4+k
                            table[key]=r[4]
                            result=0x100+int(bad!="scalar_insert%d"%k)
                        else:
                            assert k==len(table)-3-len(readback)
                            readback.append(k)
                            result=0 if bad=="miss%d"%k else table[key]+int(bad=="wrong%d"%k)
                    else:
                        if whole and fn=="dict_lookup":
                            assert readback==list(reversed(range(len(table)-2)))
                        assert key in (b"Label",b"ProgramArguments")
                        field="label" if key==b"Label" else "args"
                        if fn=="dict_insert":
                            assert key not in table and r[4]==(ld_str+3 if field=="label" else ld_dict)
                            table[key]=r[4]
                            result=0x100+int(bad!="insert"+field)
                            calls[-1]+="."+field
                        else:
                            assert key in table and stack(r[1]+144,20)==bytes(20)
                            result=0 if bad=="missing"+field else table[key]+int(bad=="wrong"+field)
                elif pair and fn=="dict_get_count":
                    assert r[3]==owner
                    result=len(table)+int(bad=="total%d"%len(table))
                elif pair and fn=="get_type" and r[3]==ld_str+3:
                    assert table[b"Label"]==r[3]
                    result=7+int(bad=="strkind3")
                elif pair and fn=="get_string" and r[3]==ld_str+3:
                    read_idx=3
                    ld_bytes=stored[r[3]]
                    result=0 if bad=="ptr3" else ld_ptr
                elif pair and fn=="get_type" and table and r[3]==ld_dict:
                    result=2+int(bad=="borrowkind")
                elif pair and fn=="array_get_count" and table:
                    assert r[3]==table[b"ProgramArguments"]
                    result=idx+int(bad=="borrowsize")
                elif pair and fn=="free":
                    assert r[3]==owner and table[b"ProgramArguments"]==ld_dict
                    freed=True
                    result=0xdead
                elif fn=="alloc":
                    assert r[3]==2
                    result=0 if bad=="alloc" else ld_dict
                elif fn=="get_type":
                    if r[3]==ld_dict:result=2+int(bad=="kind")
                    else:
                        assert r[3] in items
                        result=7+int(bad=="strkind%d"%read_idx)
                elif fn=="array_get_count":
                    assert r[3]==ld_dict
                    result=idx+int(bad=="size%d"%idx)
                elif fn=="new_string":
                    assert r[3]==r[1]+144 and idx<3
                    stored[ld_str+idx]=stack(r[3],8)
                    result=0 if bad=="new%d"%idx else ld_str+idx
                elif fn=="array_set_index":
                    assert r[3:6]==[ld_dict,ld_str+idx,idx]
                    items.append(r[4])
                    result=0x100+int(bad!="set%d"%idx)
                elif fn=="array_get_index":
                    read_idx=r[4]
                    assert r[3]==ld_dict and 0<=read_idx<idx and stack(r[1]+144,20)==bytes(20)
                    result=0 if bad=="get%d"%read_idx else items[(read_idx+int(bad=="swap"))%idx]
                elif fn=="get_string":
                    assert r[3] in items
                    ld_bytes=stored[r[3]]
                    result=0 if bad=="ptr%d"%read_idx else ld_ptr
                elif fn=="free":
                    assert r[3]==ld_dict
                    freed=True
                    result=0xdead
                else:raise AssertionError(fn)
            elif local:
                assert not freed and released==[url,data]
                assert calls.count("_CFDictionaryGetValue")==5
                fn=name[len("_launch_data_"):]
                if fn=="alloc":
                    assert r[3]==1
                    result=0 if bad=="alloc" else ld_dict
                elif fn=="get_type":
                    assert r[3] in (ld_dict,ld_str)
                    result=1+int(bad=="dictkind") if r[3]==ld_dict else 7+int(bad=="strkind")
                elif fn=="dict_get_count":
                    assert r[3]==ld_dict
                    result=int(inserted)+int(bad==("postcount" if inserted else "precount"))
                elif fn=="new_string":
                    assert r[3]==r[1]+144 and calls.count("_CFStringGetCString")==6
                    ld_bytes=stack(r[3],16)
                    assert ld_bytes==b"org.sahara.test\0"
                    result=0 if bad=="newstr" else ld_str
                elif fn=="dict_insert":
                    assert not inserted and r[3:6]==[ld_dict,ld_str,r[1]+172]
                    assert stack(r[5],6)==b"Label\0"
                    inserted=bad!="insert"
                    result=0x100+int(inserted)
                elif fn=="dict_lookup":
                    assert inserted and r[3]==ld_dict and stack(r[4],6)==b"Label\0"
                    result=0 if bad=="notfound" else ld_str+int(bad=="wrong")
                elif fn=="get_string":
                    assert r[3]==ld_str and stack(r[1]+144,20)==bytes(20)
                    assert ld_bytes and (not inserted or calls[-2]=="_launch_data_dict_lookup")
                    result=0 if bad=="getstr" else ld_ptr
                elif fn=="free":
                    assert r[3]==(ld_dict if inserted or ld_bytes is None else ld_str)
                    freed=True
                    result=0xdead
                else:raise AssertionError(fn)
            elif name=="_CFURLCreateFromFileSystemRepresentation":
                expected=b"/s208/job.plist" if removing else b"/s207/job.plist" if iterating else b"/s206/job.plist" if editing else b"/s205/job.plist" if copying else b"/s204/job.plist" if whole else b"/s203/job.plist" if scalar else b"/s202/job.plist" if pair else b"/s201/job.plist" if array_data else b"/s200/job.plist" if bridge else b"/s199/job.plist" if cycle else b"/s198/job.plist" if combined else b"/s197/job.plist" if jobtest else b"/s196/fields.plist" if walk else b"/s195/fields.plist" if fields else b"/s194/args.plist" if args else b"/System/Library/CoreServices/SystemVersion.plist"
                assert r[3]==0 and r[6]==0 and r[5]==len(expected)
                assert image[r[4]-4096:r[4]-4096+r[5]+1]==expected+b"\0"
                result=0 if bad=="url" else url
            elif name=="_CFURLCreateDataAndPropertiesFromResource":
                assert r[3:9]==[0,url,r[1]+112,0,0,r[1]+120]
                assert mem[r[5]]==0 and mem[r[8]]==0
                mem[r[5]]=0 if bad=="nodata" else data
                result=0x100 if bad=="read" else 1
            elif name=="_CFDataGetTypeID":
                assert released==[url]
                result=0 if bad=="no_type" else 19
            elif name=="_CFDataGetBytePtr":
                assert released==[url] and r[3]==data
                result=0 if bad=="pointer" else baseptr
            elif cycle and name=="_CFGetTypeID" and r[3]==original:
                assert released==[url,data]
                result=22 if bad=="firsttype" else 21
            elif cycle and name=="_CFPropertyListCreateXMLData":
                assert r[3:5]==[0,original] and released==[url,data]
                import plistlib
                xmlbuf=plistlib.dumps(plistlib.loads(raw),fmt=plistlib.FMT_XML,sort_keys=True)
                assert xmlbuf!=raw
                result=0 if bad=="encode" else encoded
            elif cycle and name=="_CFDataGetLength" and r[3]==encoded:
                assert released==[url,data,original]
                result={"xmlzero":0,"xmlneg":-1,"xmlhuge":65537,"xmllimit":65536}.get(bad,len(xmlbuf))
            elif cycle and name=="_CFPropertyListCreateFromXMLData" and r[4]==encoded:
                assert r[3:7]==[0,encoded,0,0] and released==[url,data,original]
                assert plistlib.loads(xmlbuf)==plistlib.loads(raw)
                result=0 if bad=="reparse" else parsed
            elif combined and name=="_CFDictionaryApplyFunction":
                assert released==before_walk and r[3]==parsed and r[5]==r[1]+68
                assert all(mem[r[5]+j]==0 for j in range(0,64,4))
                assert r[4]-4096==image.index(s.words(*s.walk_callback(5)))
                for i in order:
                    k=0 if bad=="nullkey%d"%i else returned[i]
                    v=0 if bad=="nullval%d"%i else objects[(i+int(bad=="mispair%d"%i))%5]
                    run_callback(image,r[4],r[5],mem,k,v,5)
                assert mem[r[5]]==min(6,len(order))
                assert all(mem[r[5]+j]==0 for j in range(44,64,4))
                result=0xdead
            elif combined and name=="_CFDictionaryGetValue":
                assert r[3]==parsed and r[4] in returned
                i=returned.index(r[4])
                result=0 if bad=="missing%d"%i else objects[i]
            elif combined and name=="_CFGetTypeID" and r[3]!=data:
                types={parsed:(21,"parsedtype")}
                for i,addr in enumerate(returned):types[addr]=(73,"keytype%d"%i)
                for i,addr in enumerate(objects):types[addr]=((73,31,56,56,57)[i],"valuetype%d"%i)
                for i,addr in enumerate(strings):types[addr]=(73,"type%d"%i)
                result,err=types[r[3]]
                if bad==err:result+=1
            elif combined and name=="_CFStringGetCString":
                i=texts.index(r[3])
                assert r[4:7]==[r[1]+144,20,0x08000100]
                assert all(mem[r[4]+j]==0xffffffff for j in range(0,20,4))
                text=expected_texts[i]
                if bad=="duplicate" and i==4:text=b"KeepAlive"
                chunk=bytearray(text+b"\0")
                for j in range(len(chunk)):
                    if bad=="byte%d.%d"%(i,j):chunk[j]^=1
                chunk.extend(b"\xff"*(20-len(chunk)))
                for j in range(0,20,4):
                    mem[r[4]+j]=struct.unpack_from(">I",chunk,j)[0]
                result=0x100 if bad=="false%d"%i else 0x101
            elif combined and name=="_CFNumberGetValue":
                assert r[3:6]==[vals[2],3,r[1]+164] and mem[r[5]]==0xffffffff
                if bad!="omitted":mem[r[5]]=301 if bad=="different" else 300
                result=0x100 if bad=="failed" else 1
            elif jobtest and name=="_CFDictionaryApplyFunction":
                assert released==before_walk and r[3]==parsed and r[5]==r[1]+68
                assert all(mem[r[5]+j]==0 for j in range(0,28,4))
                assert r[4]-4096==image.index(s.words(*s.walk_callback()))
                for i in order:
                    k=0 if bad=="nullkey%d"%i else returned[i]
                    v=0 if bad=="nullval%d"%i else (value,nested)[i^int(bad=="mispair%d"%i)]
                    run_callback(image,r[4],r[5],mem,k,v)
                assert mem[r[5]]==min(4,len(order))
                result=0xdead
            elif jobtest and name=="_CFDictionaryGetValue":
                assert r[3]==parsed and r[4] in returned[:2]
                i=returned.index(r[4])
                result=0 if bad=="missing%d"%i else (value,nested)[i]
            elif jobtest and name=="_CFGetTypeID" and r[3]!=data:
                types={parsed:(21,"parsedtype"),value:(73,"labeltype"),nested:(31,"nestedtype"),
                       returned[0]:(73,"keytype0"),returned[1]:(73,"keytype1")}
                for i,addr in enumerate(strings):types[addr]=(73,"type%d"%i)
                result,err=types[r[3]]
                if bad==err:result+=1
            elif (jobtest or combined) and name=="_CFArrayGetCount":
                assert r[3]==nested and released==before_walk
                result=2 if bad=="count" else 3
            elif (jobtest or combined) and name=="_CFArrayGetValueAtIndex":
                assert r[3]==nested and 0<=r[4]<3 and released==before_walk
                i=r[4]
                result=0 if bad=="null%d"%i else strings[(i+int(bad=="reorder%d"%i))%3]
            elif jobtest and name=="_CFStringGetCString":
                ids=[returned[0],value,returned[1]]+strings
                i=ids.index(r[3])
                expected=(b"Label",b"org.sahara.test",b"ProgramArguments",b"/sample",b"--label",b"caf\xc3\xa942")[i]
                n=len(expected)+1
                assert r[4:7]==[r[1]+96,n,0x08000100]
                assert all(mem[r[4]+j]==0xffffffff for j in range(0,n,4))
                chunk=bytearray(expected+b"\0")
                for j in range(n):
                    if bad=="byte%d.%d"%(i,j):chunk[j]^=1
                chunk.extend(b"\xff"*((-n)%4))
                for j in range(0,n,4):
                    mem[r[4]+j]=struct.unpack_from(">I",chunk,j)[0]
                result=0x100 if bad=="false%d"%i else 0x101
            elif walk and name=="_CFDictionaryApplyFunction":
                assert released==before_walk and r[3]==job and r[5]==r[1]+68
                assert all(mem[r[5]+j]==0 for j in range(0,28,4))
                assert r[4]-4096==image.index(s.words(*s.walk_callback()))
                for i in order:
                    key=0 if bad=="nullkey%d"%i else returned[i]
                    val=0 if bad=="nullval%d"%i else vals[(i+int(bad=="mispair%d"%i))%3]
                    run_callback(image,r[4],r[5],mem,key,val)
                assert mem[r[5]]==min(4,len(order))
                result=0xdead
            elif walk and name=="_CFArrayGetCount":
                assert r[3]==parsed and released==before_walk
                result=3 if bad=="rootcount" else 4
            elif walk and name=="_CFArrayGetValueAtIndex":
                assert released==before_walk and r[3]==parsed
                i=r[4]
                assert 0<=i<=3
                if i==3:result=0 if bad=="jobnull" else job
                else:result=0 if bad=="keynull%d"%i else keys[i]
            elif walk and name=="_CFGetTypeID" and r[3]!=data:
                types={parsed:(31,"parsedtype"),job:(21,"jobtype")}
                for i in range(3):
                    types[returned[i]]=(73,"callbacktype%d"%i)
                    types[keys[i]]=(73,"keytype%d"%i)
                    types[vals[i]]=(57 if i==2 else 56,"valuetype%d"%i)
                result,err=types[r[3]]
                if bad==err:result+=1
            elif walk and name=="_CFDictionaryGetValue":
                assert r[3]==job and released==before_walk
                if r[4] in returned:
                    i=returned.index(r[4])
                    result=0 if bad=="lost%d"%i else vals[i]
                else:
                    i=keys.index(r[4])
                    result=0 if bad=="missing%d"%i else vals[i]
                    if bad=="other%d"%i:result=0x91910000
            elif (walk or combined) and name in ("_CFBooleanGetTypeID","_CFNumberGetTypeID"):
                result=0 if bad==name else (57 if name=="_CFNumberGetTypeID" else 56)
            elif (walk or combined) and name=="_CFBooleanGetValue":
                i=vals.index(r[3])
                assert i<2
                result=0xaa00 | ((1-i)^int(bad=="reversed%d"%i))
            elif walk and name=="_CFNumberGetValue":
                assert r[3:6]==[vals[2],3,r[1]+96] and mem[r[5]]==0xffffffff
                if bad!="omitted":mem[r[5]]=301 if bad=="different" else 300
                result=0x100 if bad=="failed" else 1
            elif fields and name=="_CFArrayGetCount":
                assert r[3]==parsed and released==before_walk
                result=3 if bad=="rootcount" else 4
            elif fields and name=="_CFArrayGetValueAtIndex":
                assert released==before_walk and r[3]==parsed
                if selected is None:
                    selected=r[4]
                    assert 0<=selected<3
                    result=0 if bad=="keynull" else keys[selected]
                else:
                    assert r[4]==3
                    result=0 if bad=="jobnull" else job
            elif fields and name=="_CFGetTypeID" and r[3]!=data:
                types={parsed:(31,"parsedtype"),job:(21,"jobtype")}
                if selected is not None:
                    types[keys[selected]]=(73,"keytype")
                    types[vals[selected]]=(57 if selected==2 else 56,"valuetype")
                result,err=types[r[3]]
                if bad==err:result+=1
            elif fields and name=="_CFDictionaryGetValue":
                assert r[3:5]==[job,keys[selected]] and released==before_walk
                result=0 if bad=="missing" else vals[selected]
            elif fields and name in ("_CFBooleanGetTypeID","_CFNumberGetTypeID"):
                assert name==("_CFNumberGetTypeID" if selected==2 else "_CFBooleanGetTypeID")
                result=0 if bad=="fieldzero" else (57 if selected==2 else 56)
            elif fields and name=="_CFBooleanGetValue":
                assert selected in (0,1) and r[3]==vals[selected]
                result=0xaa00 | ((1-selected)^int(bad=="reversed"))
            elif fields and name=="_CFNumberGetValue":
                assert selected==2 and r[3:6]==[vals[2],3,r[1]+80]
                assert mem[r[5]]==0xffffffff
                if bad!="omitted":
                    mem[r[5]]={"other":301,"negativeout":0xfffffed4,"swapped":0x2c010000}.get(bad,300)
                result=0x100 if bad=="failed" else 1
            elif name=="_CFArrayGetTypeID":
                assert args or fields or walk or jobtest or combined
                result=0 if bad=="arrayzero" else 31
            elif name=="_CFArrayGetCount":
                assert args and r[3] in (parsed,nested) and released==before_walk
                if r[3]==parsed:result=1 if bad=="rootcount" else 2
                else:result=4 if bad=="count" else 3
            elif name=="_CFArrayGetValueAtIndex":
                assert args and released==before_walk
                i=r[4]
                if r[3]==parsed:
                    assert 0<=i<2
                    result=0 if bad==("keynull","jobnull")[i] else (arrkey,job)[i]
                else:
                    assert r[3]==nested and 0<=i<3
                    result=0 if bad=="null%d"%i else strings[i]
            elif args and name=="_CFGetTypeID" and r[3]!=data:
                types={parsed:(31,"parsedtype"),arrkey:(73,"keytype"),job:(21,"jobtype"),nested:(31,"nestedtype")}
                for i,addr in enumerate(strings):types[addr]=(73,"type%d"%i)
                result,err=types[r[3]]
                if bad==err:result+=1
            elif args and name=="_CFDictionaryGetValue":
                assert r[3:5]==[job,arrkey]
                result=0 if bad=="missing" else nested
            elif args and name=="_CFStringGetCString":
                assert r[3] in strings and r[4:7]==[r[1]+80,8,0x08000100]
                assert buf[:8]==b"\xff"*8
                i=strings.index(r[3])
                word=s.EXPECTED_ARGS[(i+int(bad=="reorder%d"%i))%3]+b"\0"
                for j in range(8):
                    if bad=="byte%d.%d"%(i,j):word=word[:j]+bytes([word[j]^1])+word[j+1:]
                buf[:8]=word
                mem[r[1]+80],mem[r[1]+84]=struct.unpack(">2I",word)
                result=0x100 if bad=="false%d"%i else 1
            elif name=="_CFDictionaryGetTypeID":result=0 if bad=="dictzero" else 21
            elif name=="_CFGetTypeID":
                if r[3]==data:result=20 if bad=="bad_type" else 19
                elif r[3]==parsed:result=22 if bad=="parsedtype" else 21
                else:
                    assert r[3]==value
                    result=74 if bad=="wrong" else 73
            elif name=="_CFDictionaryGetValue":
                assert r[3]==parsed and r[4]==obj and released==before_walk
                result=0 if bad=="missing" else value
            elif name=="_CFStringGetTypeID":result=0 if bad=="zero" else 73
            elif name=="_CFStringGetCString":
                assert r[3]==value and r[4]==r[1]+80 and r[5]==32 and r[6]==0x08000100
                assert buf==b"\xff"*32
                result=0x100 if bad=="false" or len(build)>31 else 1
                if len(build)<=31:
                    buf[:len(build)]=build
                    if bad!="unterminated":buf[len(build)]=0
            elif name=="_CFDataGetLength":
                assert r[3]==data and released==[url]
                result={"empty":0,"negative":-1,"large":65537,"limit":65536,"one":1}.get(bad,len(raw))
            elif name=="_CFPropertyListCreateFromXMLData":
                assert compared==len(raw)
                assert r[3:7]==[0,data,0,0] and released==[url]
                result=0 if bad=="decode" else (original if cycle else parsed)
            elif name=="_CFRelease":
                assert r[3]==(before_walk+[parsed])[len(released)]
                released.append(r[3])
                result=0xdead
            else:raise AssertionError(name)
            r[3:13]=[result]+[0xdead]*9
            if (scalar or whole) and name=="_launch_data_get_integer":r[4]=low
            ctr=0
        elif op==0x44000002:
            if r[0]==4:
                assert r[3]==1
                if bridge:assert freed
                if copying:assert set(dead)=={clone,owner}
                if cycle:
                    assert released==before_walk+([parsed] if calls.count("_CFPropertyListCreateFromXMLData")==2 else [])
                else:assert released==[url,data,parsed][:1+int("_CFDataGetLength" in calls)+int("_CFPropertyListCreateFromXMLData" in calls)]
                if "_CFDataGetBytePtr" in calls:assert compared==len(raw)
                if r[4]==r[1]+72:
                    assert 10<=r[5]<=40
                    prefix=struct.pack(">II",mem[r[4]],mem[r[4]+4])
                    out.append(prefix+buf[:r[5]-8])
                    r[3]=r[5]-int(bad=="partial")
                else:
                    msgstart=r[4]-4096
                    out.append(image[msgstart:msgstart+r[5]])
            else:
                assert r[0]==1 and reads==list(range(start,start+4*(len(names) if empty is None else empty+1),4))
                if fields and r[3]==41:
                    assert out==[(s.FIELD_MESSAGES[s.FIELD_MODES[selected]]+"\n").encode()]
                return r[3],calls,b"".join(out)
        else:assert op==0x60000000,hex(op)
    raise AssertionError("model did not terminate")


class PropertyList(unittest.TestCase):
    def test_sequence(self):
        b=["_CFURLCreateFromFileSystemRepresentation","_CFURLCreateDataAndPropertiesFromResource",
           "_CFRelease","_CFDataGetTypeID","_CFGetTypeID","_CFDataGetLength"]
        c=b+["_CFDataGetBytePtr"]
        d=c+["_CFDictionaryGetTypeID","_CFPropertyListCreateFromXMLData","_CFRelease",
             "_CFGetTypeID","_CFDictionaryGetValue","_CFStringGetTypeID","_CFGetTypeID","_CFStringGetCString"]
        for (mode,image),calls in zip(NEWFILES,(b,c,d)):
            prefix=b"S193 id 9Z123\n" if mode=="file" else b""
            self.assertEqual(emulate(image),(41,calls+["_CFRelease"],prefix+(s.DATA_MESSAGES[mode]+"\n").encode()))
    def test_all_slots(self):
        for mode,image in NEWFILES:
            for i in range(183):
                self.assertEqual(emulate(image,empty=i),(42,[],b""))
    def test_errors(self):
        cases=["url","read","nodata","no_type","bad_type","empty","negative","large"]
        for mode,image in NEWFILES:
            if mode=="bytes":cases+=["pointer","one","limit"]
            if mode=="file":cases+=["dictzero","decode","parsedtype","null","missing","zero","wrong","false","unterminated","partial"]
            for bad in cases:
                status,calls,out=emulate(image,bad)
                self.assertEqual(status,43,(mode,bad))
                self.assertNotIn(b"OK",out)
    def test_file_limits(self):
        entries=s.groups(fixture())[2]
        for length in (1,255,3072,3073,32767,32768,65535,65536):
            payload=(bytes(range(256))*256)[:length]
            img=s.slot_image(entries,VERS,"bytes",sample=payload)
            self.assertEqual(img[5120:5120+length],payload)
            self.assertEqual(emulate(img,raw=payload)[0],41)
        for n in (0,65537):
            self.assertRaises(s.Stop,s.slot_image,entries,VERS,"bytes",sample=b"A"*n)
    def test_all_single_byte_changes(self):
        for mode,img in NEWFILES[1:]:
            for i in range(len(SAMPLE)):
                raw=bytearray(SAMPLE)
                raw[i]^=1
                status,calls,out=emulate(img,raw=raw)
                self.assertEqual((status,out),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_short_or_long(self):
        for mode,img in NEWFILES[1:]:
            for raw in [SAMPLE[:-1],SAMPLE+b" "]:
                status,calls,out=emulate(img,raw=raw)
                self.assertEqual((status,out),(43,b""))
                self.assertNotIn("_CFDataGetBytePtr",calls)
    def test_bounds(self):
        image=dict(NEWFILES)["file"]
        for n in range(35):
            self.assertEqual(emulate(image,build=b"X"*n)[0],41 if 1<=n<=31 else 43)
        for b in (b"x\ny",b" ",b"\x7f",b"\xff"):
            self.assertEqual(emulate(image,build=b)[0],43)
    def test_symbols(self):
        records=s.groups(fixture())[2]
        for n in ("_CFDataGetTypeID","_CFDataGetBytePtr","_CFDataGetLength","_CFPropertyListCreateFromXMLData","_CFURLCreateFromFileSystemRepresentation","_CFURLCreateDataAndPropertiesFromResource"):
            i=records.index((n.encode(),2,1))
            for row in [(n.encode(),3,1),(n.encode(),2,0),(b"_wrong",2,1)]:
                changed=records[:]
                changed[i]=row
                self.assertRaises(s.Stop,s.version_calls,changed,"file",size=len(SAMPLE))
        for mode,image in NEWFILES:
            self.assertEqual(s.imports(image),s.imports(dict(CONTROLS)["full"]))

class Arguments(unittest.TestCase):
    def test_parse(self):
        import plistlib
        expected=["/sample","--label","caf\u00e942"]
        self.assertEqual(plistlib.loads(s.ARG_XML),["ProgramArguments",{"ProgramArguments":expected}])
        self.assertEqual(tuple(x.encode("utf8") for x in expected),s.EXPECTED_ARGS)
    def test_sequence(self):
        b=["_CFURLCreateFromFileSystemRepresentation","_CFURLCreateDataAndPropertiesFromResource",
           "_CFRelease","_CFDataGetTypeID","_CFGetTypeID","_CFDataGetLength","_CFDataGetBytePtr",
           "_CFArrayGetTypeID","_CFPropertyListCreateFromXMLData","_CFRelease","_CFGetTypeID","_CFArrayGetCount"]
        c=b+["_CFStringGetTypeID","_CFArrayGetValueAtIndex","_CFGetTypeID","_CFDictionaryGetTypeID",
             "_CFArrayGetValueAtIndex","_CFGetTypeID","_CFDictionaryGetValue","_CFGetTypeID","_CFArrayGetCount"]
        d=c+3*["_CFArrayGetValueAtIndex","_CFGetTypeID","_CFStringGetCString"]
        for (mode,image),calls in zip(ARGS,(b,c,d)):
            self.assertEqual(emulate(image,args=True),(41,calls+["_CFRelease"],(s.ARG_MESSAGES[mode]+"\n").encode()))
    def test_slots(self):
        for mode,img in ARGS:
            self.assertEqual(s.imports(img),s.imports(dict(CONTROLS)["full"]))
            for i in range(183):
                self.assertEqual(emulate(img,args=True,empty=i),(42,[],b""))
    def test_array_symbols(self):
        records=s.groups(fixture())[2]
        for n in ("_CFArrayGetTypeID","_CFArrayGetValueAtIndex","_CFArrayGetCount"):
            i=records.index((n.encode(),2,1))
            for row in [(n.encode(),3,1),(n.encode(),2,0),(b"_wrong",2,1)]:
                changed=records[:]
                changed[i]=row
                self.assertRaises(s.Stop,s.version_calls,changed,"strings",args=True)
    def test_byte_guards(self):
        for mode,img in ARGS:
            for i in range(len(s.ARG_XML)+2):
                raw=bytearray(s.ARG_XML)
                if i<len(raw):raw[i]^=1
                elif i==len(raw):raw=raw[:-1]
                else:raw+=b" "
                status,calls,out=emulate(img,args=True,raw=raw)
                self.assertEqual((status,out),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_errors(self):
        cases="url read nodata no_type bad_type empty negative large pointer arrayzero decode parsedtype rootcount".split()
        for mode,img in ARGS:
            if mode=="count":cases+="zero dictzero keynull keytype jobnull jobtype missing nestedtype count".split()
            if mode=="strings":
                for i in range(3):
                    cases+=[k+str(i) for k in ("null","type","false","reorder")]
                    cases+=["byte%d.%d"%(i,j) for j in range(8)]
            for bad in cases:
                status,calls,out=emulate(img,bad,args=True)
                self.assertEqual((status,out),(43,b""),(mode,bad))

class Fields(unittest.TestCase):
    def test_fixture(self):
        import plistlib
        sample=plistlib.loads(s.FIELD_XML)
        self.assertEqual(sample[:3],["RunAtLoad","KeepAlive","StartInterval"])
        self.assertEqual(len(sample),4)
        self.assertEqual(set(sample[3]),set(sample[:3]))
        for key,val in zip(sample[:3],(True,False,300)):
            self.assertIs(type(sample[3][key]),type(val))
            self.assertEqual(sample[3][key],val)
    def test_calls(self):
        prefix=["_CFURLCreateFromFileSystemRepresentation","_CFURLCreateDataAndPropertiesFromResource",
                "_CFRelease","_CFDataGetTypeID","_CFGetTypeID","_CFDataGetLength","_CFDataGetBytePtr",
                "_CFArrayGetTypeID","_CFPropertyListCreateFromXMLData","_CFRelease","_CFGetTypeID",
                "_CFArrayGetCount","_CFStringGetTypeID","_CFArrayGetValueAtIndex","_CFGetTypeID",
                "_CFDictionaryGetTypeID","_CFArrayGetValueAtIndex","_CFGetTypeID","_CFDictionaryGetValue"]
        for mode,img in FIELDS:
            kind="_CFNumber" if mode=="interval" else "_CFBoolean"
            calls=prefix+[kind+"GetTypeID","_CFGetTypeID",kind+"GetValue","_CFRelease"]
            self.assertEqual(emulate(img,fields=True),(41,calls,(s.FIELD_MESSAGES[mode]+"\n").encode()))
    def test_slots(self):
        for mode,img in FIELDS:
            self.assertEqual(s.imports(img),s.imports(dict(CONTROLS)["full"]))
            for i in range(183):
                self.assertEqual(emulate(img,fields=True,empty=i),(42,[],b""))
    def test_field_symbols(self):
        records=s.groups(fixture())[2]
        for mode,img in FIELDS:
            for suffix in ("GetTypeID","GetValue"):
                n=(("_CFNumber" if mode=="interval" else "_CFBoolean")+suffix).encode()
                i=records.index((n,2,1))
                for row in [(n,3,1),(n,2,0),(b"_wrong",2,1)]:
                    changed=records[:]
                    changed[i]=row
                    self.assertRaises(s.Stop,s.version_calls,changed,mode,fields=True)
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,fields=True,args=True)
    def test_bytes(self):
        for mode,img in FIELDS:
            for i in range(len(s.FIELD_XML)+2):
                raw=bytearray(s.FIELD_XML)
                if i<len(raw):raw[i]^=1
                elif i==len(raw):raw=raw[:-1]
                else:raw+=b" "
                status,calls,out=emulate(img,fields=True,raw=raw)
                self.assertEqual((status,out),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_errors(self):
        common="url read nodata no_type bad_type empty negative large pointer arrayzero decode parsedtype rootcount zero dictzero keynull keytype jobnull jobtype missing valuetype fieldzero".split()
        for mode,img in FIELDS:
            extra="other negativeout swapped omitted failed".split() if mode=="interval" else ["reversed"]
            for bad in common+extra:
                status,calls,out=emulate(img,bad,fields=True)
                self.assertEqual((status,out),(43,b""),(mode,bad))
                if bad in ("missing","valuetype","fieldzero"):
                    self.assertFalse(set(calls)&{"_CFBooleanGetValue","_CFNumberGetValue"})

class Walk(unittest.TestCase):
    def test_order(self):
        from itertools import permutations
        for mode,img in WALKS:
            for order in permutations(range(3)):
                status,calls,out=emulate(img,walk=True,order=order)
                self.assertEqual((status,out),(41,(s.WALK_MESSAGES[mode]+"\n").encode()))
                self.assertEqual(calls.count("_CFDictionaryApplyFunction"),1)
                self.assertEqual(calls.count("_CFDictionaryGetValue"),{"visits":0,"pairs":3,"values":6}[mode])
                self.assertEqual(calls.count("_CFBooleanGetValue"),2 if mode=="values" else 0)
                self.assertEqual(calls.count("_CFNumberGetValue"),1 if mode=="values" else 0)
                self.assertEqual(calls[-1],"_CFRelease")
    def test_excess_and_short(self):
        for mode,img in WALKS:
            for order in ((),(0,),(1,0),(0,1,2,0),(2,1,0)*20):
                status,calls,out=emulate(img,walk=True,order=order)
                self.assertEqual((status,out),(43,b""))
                self.assertNotIn("_CFDictionaryGetValue",calls)
    def test_repeated_keys(self):
        from itertools import product
        for mode,img in WALKS[1:]:
            for order in product(range(3),repeat=3):
                if len(set(order))<3:
                    self.assertEqual(emulate(img,walk=True,order=order)[0],43)
    def test_errors(self):
        cases="url read nodata no_type bad_type empty negative large pointer arrayzero decode parsedtype rootcount dictzero jobnull jobtype".split()
        for mode,img in WALKS:
            if mode=="pairs":
                cases+=["zero"]+[stem+str(i) for i in range(3) for stem in ("lost","nullkey","nullval","callbacktype","mispair")]
            if mode=="values":
                cases+="_CFBooleanGetTypeID _CFNumberGetTypeID reversed0 reversed1 omitted different failed".split()
                cases+=[stem+str(i) for i in range(3) for stem in ("keynull","keytype","missing","other","valuetype")]
            for bad in cases:
                status,calls,out=emulate(img,bad,walk=True)
                self.assertEqual((status,out),(43,b""),(mode,bad))
    def test_bytes(self):
        for mode,img in WALKS:
            for i in range(len(s.FIELD_XML)):
                raw=bytearray(s.FIELD_XML)
                raw[i]^=1
                status,calls,out=emulate(img,raw=raw,walk=True)
                self.assertEqual((status,out),(43,b""))
                self.assertNotIn("_CFDictionaryApplyFunction",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        n=b"_CFDictionaryApplyFunction"
        i=records.index((n,2,1))
        for mode,img in WALKS:
            self.assertEqual(s.imports(img),s.imports(dict(CONTROLS)["full"]))
            for j in range(183):
                self.assertEqual(emulate(img,walk=True,empty=j),(42,[],b""))
            for row in [(n,3,1),(n,2,0),(b"_wrong",2,1)]:
                changed=records[:]
                changed[i]=row
                self.assertRaises(s.Stop,s.version_calls,changed,mode,walk=True)
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,walk=True,fields=True)

class JobDictionary(unittest.TestCase):
    def test_xml(self):
        import plistlib
        sample=plistlib.loads(s.JOB_XML)
        self.assertEqual(sample,{"Label":"org.sahara.test","ProgramArguments":["/sample","--label","caf\u00e942"]})
        self.assertEqual(tuple(x.encode("utf8") for x in sample["ProgramArguments"]),s.EXPECTED_ARGS)
    def test_orders(self):
        for idx,(mode,img) in enumerate(JOBS):
            for order in [(0,1),(1,0)]:
                rc,calls,msg=emulate(img,job=True,order=order)
                self.assertEqual((rc,msg),(41,(s.JOB_MESSAGES[mode]+"\n").encode()))
                self.assertEqual(calls.count("_CFDictionaryApplyFunction"),1)
                self.assertEqual(calls.count("_CFDictionaryGetValue"),2)
                self.assertEqual(calls.count("_CFStringGetCString"),(0,3,6)[idx])
                self.assertEqual(calls.count("_CFArrayGetValueAtIndex"),(0,0,3)[idx])
                self.assertEqual(calls[-1],"_CFRelease")
    def test_visit_count(self):
        for mode,img in JOBS:
            for order in [(),(0,),(1,),(0,0),(1,1),(0,1,1),(1,0)*9]:
                self.assertEqual(emulate(img,job=True,order=order)[0],43)
    def test_pairs(self):
        for idx,(mode,img) in enumerate(JOBS):
            faults=["url","read","nodata","no_type","bad_type","pointer","decode","dictzero","parsedtype","zero"]
            faults+=[name+str(i) for name in ("nullkey","nullval","mispair","missing","keytype") for i in range(2)]
            if idx:
                faults+=["labeltype","nestedtype","arrayzero","count"]
            if idx==2:
                faults+=[name+str(i) for name in ("null","type","reorder") for i in range(3)]
            for fault in faults:
                for order in [(0,1),(1,0)]:
                    rc,_,msg=emulate(img,fault,job=True,order=order)
                    self.assertEqual((rc,msg),(43,b""),(mode,fault,order))
    def test_utf8(self):
        for mode,img in JOBS[1:]:
            for i,text in enumerate(s.JOB_TEXT+(s.EXPECTED_ARGS if mode=="argv" else ())):
                for fault in ["false%d"%i]+["byte%d.%d"%(i,j) for j in range(len(text)+1)]:
                    self.assertEqual(emulate(img,fault,job=True)[0],43,fault)
    def test_job_reference(self):
        for mode,img in JOBS:
            for i in range(len(s.JOB_XML)):
                raw=bytearray(s.JOB_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,raw=raw,job=True)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
            for raw in [b"",s.JOB_XML[:-1],s.JOB_XML+b"\n",s.FIELD_XML]:
                self.assertEqual(emulate(img,raw=raw,job=True)[0],43)
    def test_job_slots(self):
        records=s.groups(fixture())[2]
        for mode,img in JOBS:
            for i in range(183):
                self.assertEqual(emulate(img,job=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,walk=True,job=True)
            for name in ("_CFDictionaryApplyFunction","_CFDictionaryGetValue"):
                changed=[(a,b,c) if a!=name.encode() else (a,1,c) for a,b,c in records]
                self.assertRaises(s.Stop,s.version_calls,changed,mode,job=True)

class CombinedDictionary(unittest.TestCase):
    def test_job_schema(self):
        import plistlib
        sample=plistlib.loads(s.COMBINED_XML)
        old=plistlib.loads(s.JOB_XML)
        old.update(plistlib.loads(s.FIELD_XML)[3])
        self.assertEqual(sample,old)
        self.assertEqual(len(sample),5)
        self.assertIs(sample["RunAtLoad"],True)
        self.assertIs(sample["KeepAlive"],False)
        self.assertIs(type(sample["StartInterval"]),int)
        self.assertEqual(sample["StartInterval"],300)
    def test_every_order(self):
        from itertools import permutations
        for idx,(mode,img) in enumerate(COMBINED):
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,combined=True,order=order)
                self.assertEqual((rc,msg),(41,(s.COMBINED_MESSAGES[mode]+"\n").encode()),(mode,order))
                self.assertEqual(calls.count("_CFDictionaryApplyFunction"),1)
                self.assertEqual(calls.count("_CFDictionaryGetValue"),5)
                self.assertEqual(calls.count("_CFStringGetCString"),(5,5,9)[idx])
                self.assertEqual(calls.count("_CFArrayGetValueAtIndex"),(0,0,3)[idx])
                self.assertEqual(calls.count("_CFBooleanGetValue"),(0,2,2)[idx])
                self.assertEqual(calls.count("_CFNumberGetValue"),(0,1,1)[idx])
                self.assertEqual(calls[-1],"_CFRelease")
    def test_incomplete_or_duplicate(self):
        for mode,img in COMBINED:
            for order in [(),(0,),tuple(range(4)),(0,3,3,2,4),(0,1,2,3,4,2),(1,0)*9]:
                self.assertEqual(emulate(img,combined=True,order=order)[0],43)
    def test_invalid(self):
        for idx,(mode,img) in enumerate(COMBINED):
            faults=["url","read","nodata","no_type","bad_type","pointer","decode","dictzero","parsedtype","zero","duplicate"]
            faults+=[name+str(i) for name in ("nullkey","nullval","mispair","missing","keytype") for i in range(5)]
            if idx:
                faults+=["valuetype2","valuetype3","valuetype4","_CFBooleanGetTypeID","_CFNumberGetTypeID",
                         "reversed0","reversed1","failed","omitted","different"]
            if idx==2:
                faults+=["valuetype0","valuetype1","arrayzero","count"]
                faults+=[name+str(i) for name in ("null","type","reorder") for i in range(3)]
            for fault in faults:
                rc,_,msg=emulate(img,fault,combined=True)
                self.assertEqual((rc,msg),(43,b""),(mode,fault))
    def test_utf8(self):
        for mode,img in COMBINED:
            for i,text in enumerate(s.COMBINED_KEYS+((s.JOB_TEXT[1],)+s.EXPECTED_ARGS if mode=="combined" else ())):
                for fault in ["false%d"%i]+["byte%d.%d"%(i,j) for j in range(len(text)+1)]:
                    self.assertEqual(emulate(img,fault,combined=True)[0],43,fault)
    def test_combined_reference(self):
        for mode,img in COMBINED:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,raw=raw,combined=True)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
            for raw in [b"",s.COMBINED_XML[:-1],s.COMBINED_XML+b"\n",s.JOB_XML]:
                self.assertEqual(emulate(img,raw=raw,combined=True)[0],43)
    def test_slots(self):
        records=s.groups(fixture())[2]
        for mode,img in COMBINED:
            for i in range(183):
                self.assertEqual(emulate(img,combined=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,job=True,combined=True)
            for name in ("_CFDictionaryApplyFunction","_CFDictionaryGetValue","_CFStringGetCString"):
                changed=[(a,b,c) if a!=name.encode() else (a,1,c) for a,b,c in records]
                self.assertRaises(s.Stop,s.version_calls,changed,mode,combined=True)

class JobRoundTrip(unittest.TestCase):
    def test_lifetimes(self):
        for mode,img in CYCLES:
            rc,calls,msg=emulate(img,cycle=True)
            self.assertEqual((rc,msg),(41,(s.CYCLE_MESSAGES[mode]+"\n").encode()))
            again=int(mode!="encode")
            self.assertEqual(calls.count("_CFPropertyListCreateXMLData"),1)
            self.assertEqual(calls.count("_CFPropertyListCreateFromXMLData"),1+again)
            self.assertEqual(calls.count("_CFRelease"),4+again)
            self.assertEqual(calls.count("_CFDictionaryApplyFunction"),again)
    def test_bad_xml(self):
        for mode,img in CYCLES:
            self.assertEqual(emulate(img,"xmllimit",cycle=True)[0],41)
            faults=["firsttype","encode","xmlzero","xmlneg","xmlhuge"]
            if mode!="encode":faults+=["reparse","parsedtype"]
            for fault in faults:
                rc,calls,msg=emulate(img,fault,cycle=True)
                self.assertEqual((rc,msg),(43,b""),(mode,fault))
                self.assertNotIn("_CFDictionaryApplyFunction",calls)
    def test_every_order(self):
        from itertools import permutations
        for idx,(mode,img) in enumerate(CYCLES[1:],1):
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,cycle=True,order=order)
                self.assertEqual((rc,msg),(41,(s.CYCLE_MESSAGES[mode]+"\n").encode()),(mode,order))
                self.assertEqual(calls.count("_CFDictionaryApplyFunction"),1)
                self.assertEqual(calls.count("_CFDictionaryGetValue"),5)
                self.assertEqual(calls.count("_CFStringGetCString"),(0,5,9)[idx])
                self.assertEqual(calls.count("_CFArrayGetValueAtIndex"),(0,0,3)[idx])
                self.assertEqual(calls.count("_CFBooleanGetValue"),(0,0,2)[idx])
                self.assertEqual(calls.count("_CFNumberGetValue"),(0,0,1)[idx])
                self.assertEqual(calls[-1],"_CFRelease")
    def test_incomplete_or_duplicate(self):
        for mode,img in CYCLES[1:]:
            for order in [(),(0,),tuple(range(4)),(0,3,3,2,4),(0,1,2,3,4,2),(1,0)*9]:
                self.assertEqual(emulate(img,cycle=True,order=order)[0],43)
    def test_invalid(self):
        for idx,(mode,img) in enumerate(CYCLES[1:],1):
            faults=["url","read","nodata","no_type","bad_type","pointer","decode","dictzero","parsedtype","zero","duplicate"]
            faults+=[name+str(i) for name in ("nullkey","nullval","mispair","missing","keytype") for i in range(5)]
            if idx==2:
                faults+=["valuetype2","valuetype3","valuetype4","_CFBooleanGetTypeID","_CFNumberGetTypeID",
                         "reversed0","reversed1","failed","omitted","different"]
            if idx==2:
                faults+=["valuetype0","valuetype1","arrayzero","count"]
                faults+=[name+str(i) for name in ("null","type","reorder") for i in range(3)]
            for fault in faults:
                rc,_,msg=emulate(img,fault,cycle=True)
                self.assertEqual((rc,msg),(43,b""),(mode,fault))
    def test_utf8(self):
        for mode,img in CYCLES[1:]:
            for i,text in enumerate(s.COMBINED_KEYS+((s.JOB_TEXT[1],)+s.EXPECTED_ARGS if mode=="round" else ())):
                for fault in ["false%d"%i]+["byte%d.%d"%(i,j) for j in range(len(text)+1)]:
                    self.assertEqual(emulate(img,fault,cycle=True)[0],43,fault)
    def test_combined_reference(self):
        for mode,img in CYCLES:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,raw=raw,cycle=True)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
            for raw in [b"",s.COMBINED_XML[:-1],s.COMBINED_XML+b"\n",s.JOB_XML]:
                self.assertEqual(emulate(img,raw=raw,cycle=True)[0],43)
    def test_slots(self):
        records=s.groups(fixture())[2]
        for mode,img in CYCLES:
            for i in range(183):
                self.assertEqual(emulate(img,cycle=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,job=True,cycle=True)
            for name in ("_CFPropertyListCreateXMLData","_CFPropertyListCreateFromXMLData"):
                changed=[(a,b,c) if a!=name.encode() else (a,1,c) for a,b,c in records]
                self.assertRaises(s.Stop,s.version_calls,changed,mode,cycle=True)

class LaunchData(unittest.TestCase):
    def test_order(self):
        from itertools import permutations
        sequences={"dict":"alloc get_type dict_get_count free",
                   "string":"new_string get_type get_string free",
                   "lookup":"alloc get_type dict_get_count new_string get_type dict_insert dict_get_count dict_lookup get_string free"}
        for mode,img in LAUNCH:
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,bridge=True,order=order)
                self.assertEqual((rc,msg),(41,(s.LD_MESSAGES[mode]+"\n").encode()))
                self.assertEqual([n for n in calls if not n.startswith("_CF")],
                                 ["_launch_data_"+n for n in sequences[mode].split()])
                self.assertEqual(calls[-2:],["_launch_data_free","_CFRelease"])
    def test_bad_data(self):
        for mode,img in LAUNCH:
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate"]
            if mode!="string":faults+=["alloc","dictkind","precount"]
            if mode!="dict":
                faults+=["newstr","strkind","getstr","valuetype0","false5"]
                faults+=[f+str(i) for i in range(16) for f in ("ldbyte","byte5.")]
            if mode=="lookup":faults+=["insert","postcount","notfound","wrong"]
            for fault in faults:
                rc,_,msg=emulate(img,fault,bridge=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,bridge=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in LAUNCH:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,bridge=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in LAUNCH:
            self.assertEqual(len(s.imports(img,191)),191)
            for i in range(191):
                self.assertEqual(emulate(img,bridge=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,bridge=True,cycle=True)
        for count in range(9):
            overlap=[(name,6,1) for name in s.LD_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.LD_MODES:
                image=s.slot_image(base,VERS,mode,bridge=True)
                self.assertEqual(len(s.imports(image,191)),191-count)
                self.assertEqual(emulate(image,bridge=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.LD_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class ArgumentArray(unittest.TestCase):
    def test_order(self):
        from itertools import permutations
        for mode,img in ARRAYS:
            count={"emptyarray":0,"first":1,"three":3}[mode]
            seq=("alloc get_type array_get_count "+"new_string array_set_index array_get_count "*count+
                 "array_get_index get_type get_string "*count+"free")
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,array_data=True,order=order)
                self.assertEqual((rc,msg),(41,(s.ARRAY_MESSAGES[mode]+"\n").encode()))
                self.assertEqual([n for n in calls if not n.startswith("_CF")],
                                 ["_launch_data_"+n for n in seq.split()])
                self.assertEqual(calls[-2:],["_launch_data_free","_CFRelease"])
    def test_bad_data(self):
        for mode,img in ARRAYS:
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate",
                    "alloc","kind","size0","count","arrayzero","valuetype1"]
            if mode=="three":faults+=["swap"]
            for i in range({"emptyarray":0,"first":1,"three":3}[mode]):
                faults+=["size%d"%(i+1),"false%d"%(6+i)]
                faults+=[f+str(i) for f in ("null","type","new","set","get","strkind","ptr","reorder")]
                faults+=["ldbyte%d.%d"%(i,j) for j in range(8)]
                faults+=["byte%d.%d"%(6+i,j) for j in range(8)]
            for fault in faults:
                rc,_,msg=emulate(img,fault,array_data=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,array_data=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in ARRAYS:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,array_data=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in ARRAYS:
            self.assertEqual(len(s.imports(img,191)),191)
            for i in range(191):
                self.assertEqual(emulate(img,array_data=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,array_data=True,cycle=True)
        for count in range(9):
            overlap=[(name,6,1) for name in s.ARRAY_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.ARRAY_MODES:
                image=s.slot_image(base,VERS,mode,array_data=True)
                self.assertEqual(len(s.imports(image,191)),191-count)
                self.assertEqual(emulate(image,array_data=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.ARRAY_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class LaunchJob(unittest.TestCase):
    def test_order(self):
        from itertools import permutations
        for mode,img in PAIRS:
            count=3
            seq="alloc get_type array_get_count "+"new_string array_set_index array_get_count "*count
            seq+="alloc get_type "
            if mode!="nested":seq+="new_string "
            for key in {"nested":["args"],"argslabel":["args","label"],"labelargs":["label","args"]}[mode]:
                seq+="dict_insert."+key+" dict_get_count "
            if mode!="nested":seq+="dict_lookup get_type get_string "
            seq+="dict_lookup get_type array_get_count "+"array_get_index get_type get_string "*count+"free"
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,pair=True,order=order)
                self.assertEqual((rc,msg),(41,(s.PAIR_MESSAGES[mode]+"\n").encode()))
                self.assertEqual([n for n in calls if not n.startswith("_CF")],
                                 ["_launch_data_"+n for n in seq.split()])
                self.assertEqual(calls[-2:],["_launch_data_free","_CFRelease"])
    def test_bad_data(self):
        for mode,img in PAIRS:
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate",
                    "alloc","kind","size0","count","arrayzero","valuetype1"]
            faults+=["swap","owner","ownertype","insertargs","missingargs","wrongargs","total1","borrowkind","borrowsize"]
            if mode!="nested":
                faults+=["valuetype0","false5","new3","insertlabel","missinglabel","wronglabel","total2","strkind3","ptr3"]
                faults+=[f+str(i) for i in range(16) for f in ("ldbyte3.","byte5.")]
            for i in range(3):
                faults+=["size%d"%(i+1),"false%d"%(6+i)]
                faults+=[f+str(i) for f in ("null","type","new","set","get","strkind","ptr","reorder")]
                faults+=["ldbyte%d.%d"%(i,j) for j in range(8)]
                faults+=["byte%d.%d"%(6+i,j) for j in range(8)]
            for fault in faults:
                rc,_,msg=emulate(img,fault,pair=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,pair=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in PAIRS:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,pair=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in PAIRS:
            self.assertEqual(len(s.imports(img,194)),194)
            for i in range(194):
                self.assertEqual(emulate(img,pair=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,array_data=True,cycle=True)
        for count in range(12):
            overlap=[(name,6,1) for name in s.PAIR_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.PAIR_MODES:
                image=s.slot_image(base,VERS,mode,array_data=True)
                self.assertEqual(len(s.imports(image,194)),194-count)
                self.assertEqual(emulate(image,pair=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.PAIR_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class SettingsData(unittest.TestCase):
    def test_order(self):
        from itertools import permutations
        for count,(mode,img) in enumerate(SCALARS,1):
            seq="alloc get_type dict_get_count "
            for i in range(count):
                seq+=("new_bool " if i<2 else "new_integer ")+"dict_insert dict_get_count "
            for i in reversed(range(count)):
                seq+="dict_lookup get_type "+("get_bool " if i<2 else "get_integer ")
            seq+="free"
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,scalar=True,order=order)
                self.assertEqual((rc,msg),(41,(s.SCALAR_MESSAGES[mode]+"\n").encode()))
                self.assertEqual([n for n in calls if not n.startswith("_CF")],
                                 ["_launch_data_"+n for n in seq.split()])
                self.assertEqual(calls[-2:],["_launch_data_free","_CFRelease"])
    def test_bad_data(self):
        for count,(mode,img) in enumerate(SCALARS,1):
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate",
                    "alloc","ownertype","total0","_CFBooleanGetTypeID"]
            for i in range(count):
                faults+=["valuetype%d"%(i+2),"total%d"%(i+1)]
                faults+=[f+str(i) for f in ("new","kind","insert","miss","wrong")]
                if i<2:faults+=["reversed%d"%i,"bit%d"%i]
                else:faults+=["_CFNumberGetTypeID","failed","omitted","different","high","low"]
            for fault in faults:
                rc,_,msg=emulate(img,fault,scalar=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,scalar=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in SCALARS:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,scalar=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in SCALARS:
            self.assertEqual(len(s.imports(img,193)),193)
            for i in range(193):
                self.assertEqual(emulate(img,scalar=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,bridge=True,cycle=True)
        for count in range(11):
            overlap=[(name,6,1) for name in s.SCALAR_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.SCALAR_MODES:
                image=s.slot_image(base,VERS,mode,bridge=True)
                self.assertEqual(len(s.imports(image,193)),193-count)
                self.assertEqual(emulate(image,scalar=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.SCALAR_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class WholeDictionary(unittest.TestCase):
    def test_layout(self):
        for mode,img in WHOLES:
            pos=28
            segments=[]
            for _ in range(struct.unpack_from(">I",img,16)[0]):
                cmd,size=struct.unpack_from(">II",img,pos)
                if cmd==1:
                    name,vm,n,off,length,mp,prot,nsect=struct.unpack_from(">16s7I",img,pos+8)
                    segments.append((name.rstrip(b"\0"),vm,n,off,length,prot))
                    self.assertEqual(mp,prot)
                    for k in range(nsect):
                        addr,width,loc=struct.unpack_from(">III",img,pos+56+68*k+32)
                        self.assertEqual(addr-vm,loc-off)
                        self.assertTrue(off<=loc<loc+width<=off+length)
                pos+=size
            self.assertEqual(segments[1:],[(b"__TEXT",4096,8192,0,8192,5),
                (b"__DATA",12288,4096,8192,4096,3),
                (b"__LINKEDIT",16384,len(img)-12288,12288,len(img)-12288,1)])
            self.assertEqual(img[9216:9216+len(s.COMBINED_XML)],s.COMBINED_XML)
    def test_order(self):
        from itertools import permutations
        for count,(mode,img) in enumerate(WHOLES,1):
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,whole=True,order=order)
                self.assertEqual((rc,msg),(41,(s.WHOLE_MESSAGES[mode]+"\n").encode()))
                seq=[n[13:] for n in calls if n.startswith("_launch_data_")]
                self.assertEqual([n for n in seq if n.startswith("dict_insert")],
                                 ["dict_insert.label","dict_insert.args"]+count*["dict_insert"])
                self.assertEqual(seq.count("dict_lookup"),count+2)
                self.assertEqual(seq.count("get_bool"),min(count,2))
                self.assertEqual(seq.count("get_integer"),int(count==3))
                self.assertEqual(seq.count("get_string"),4)
                self.assertEqual(seq.count("free"),1)
                self.assertEqual(calls[-2:],["_launch_data_free","_CFRelease"])
    def test_bad_data(self):
        for count,(mode,img) in enumerate(WHOLES,1):
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate",
                    "alloc","kind","size0","count","arrayzero","valuetype1","swap","owner","ownertype",
                    "insertargs","missingargs","wrongargs","total1","borrowkind","borrowsize",
                    "valuetype0","false5","new3","insertlabel","missinglabel","wronglabel","total2",
                    "strkind3","ptr3","_CFBooleanGetTypeID"]
            faults+=[f+str(i) for i in range(16) for f in ("ldbyte3.","byte5.")]
            for i in range(3):
                faults+=["size%d"%(i+1),"false%d"%(6+i)]
                faults+=[f+str(i) for f in ("null","type","new","set","get","strkind","ptr","reorder")]
                faults+=["ldbyte%d.%d"%(i,j) for j in range(8)]
                faults+=["byte%d.%d"%(6+i,j) for j in range(8)]
            for i in range(count):
                faults+=["valuetype%d"%(i+2),"total%d"%(i+3)]
                faults+=[f+str(i) for f in ("scalar","scalar_kind","scalar_insert","miss","wrong")]
                if i<2:faults+=["reversed%d"%i,"bit%d"%i]
                else:faults+=["_CFNumberGetTypeID","failed","omitted","different","high","low"]
            for fault in faults:
                rc,_,msg=emulate(img,fault,whole=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,whole=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in WHOLES:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,whole=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in WHOLES:
            self.assertEqual(len(s.imports(img,198)),198)
            for i in range(198):
                self.assertEqual(emulate(img,whole=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,array_data=True,cycle=True)
        for count in range(16):
            overlap=[(name,6,1) for name in s.WHOLE_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.WHOLE_MODES:
                image=s.slot_image(base,VERS,mode,array_data=True)
                self.assertEqual(len(s.imports(image,198)),198-count)
                self.assertEqual(emulate(image,whole=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.WHOLE_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class LaunchCopy(unittest.TestCase):
    def test_layout(self):
        for mode,img in COPIES:
            pos=28
            segments=[]
            for _ in range(struct.unpack_from(">I",img,16)[0]):
                cmd,size=struct.unpack_from(">II",img,pos)
                if cmd==1:
                    name,vm,n,off,length,mp,prot,nsect=struct.unpack_from(">16s7I",img,pos+8)
                    segments.append((name.rstrip(b"\0"),vm,n,off,length,prot))
                    self.assertEqual(mp,prot)
                    for k in range(nsect):
                        addr,width,loc=struct.unpack_from(">III",img,pos+56+68*k+32)
                        self.assertEqual(addr-vm,loc-off)
                        self.assertTrue(off<=loc<loc+width<=off+length)
                pos+=size
            self.assertEqual(segments[1:],[(b"__TEXT",4096,8192,0,8192,5),
                (b"__DATA",12288,4096,8192,4096,3),
                (b"__LINKEDIT",16384,len(img)-12288,12288,len(img)-12288,1)])
            self.assertEqual(img[9216:9216+len(s.COMBINED_XML)],s.COMBINED_XML)
    def test_order(self):
        from itertools import permutations
        for mode,img in COPIES:
            count=3
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,copying=True,order=order)
                self.assertEqual((rc,msg),(41,(s.COPY_MESSAGES[mode]+"\n").encode()))
                seq=[n[13:] for n in calls if n.startswith("_launch_data_")]
                self.assertEqual([n for n in seq if n.startswith("dict_insert")],
                                 ["dict_insert.label","dict_insert.args"]+count*["dict_insert"])
                self.assertEqual(seq.count("copy"),1)
                self.assertEqual(seq.count("free"),2)
                self.assertEqual(seq.count("dict_lookup"),{"clone":5,"compare":10,"survivor":15}[mode])
                self.assertEqual(seq.count("get_string"),4 if mode=="clone" else 8)
                self.assertEqual(seq.count("get_bool"),2 if mode=="clone" else 4)
                self.assertEqual(seq.count("get_integer"),1 if mode=="clone" else 2)
                self.assertEqual(calls[-2:],["_launch_data_free","_CFRelease"])
                between=seq[seq.index("free")+1:-1]
                if mode=="survivor":
                    for op,n in (("dict_lookup",5),("array_get_index",3),("get_string",4),
                                 ("get_bool",2),("get_integer",1)):
                        self.assertEqual(between.count(op),n)
                else:self.assertEqual(between,[])
    def test_copy_failures(self):
        root=["copy_count","kind_copy-1"]
        child=["copy_size","swap_copy","flip_copy2","flip_copy3","copy_high","copy_low"]
        child+=[stem+str(i) for i in range(8) for stem in ("alias","absent","kind_copy")]
        child+=[stem+str(i) for i in (0,5,6,7) for stem in ("ptr_copy","corrupt")]
        for mode,img in COPIES:
            cases=root+["no_copy","same_root"]
            if mode!="clone":cases+=child
            if mode=="survivor":cases+=["late_"+x for x in root+child]
            for fault in cases:
                rc,calls,msg=emulate(img,fault,copying=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
                if fault.startswith("late_"):
                    self.assertEqual(calls.count("_launch_data_free"),1)
    def test_bad_data(self):
        for mode,img in COPIES:
            count=3
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate",
                    "alloc","kind","size0","count","arrayzero","valuetype1","swap","owner","ownertype",
                    "insertargs","missingargs","wrongargs","total1","borrowkind","borrowsize",
                    "valuetype0","false5","new3","insertlabel","missinglabel","wronglabel","total2",
                    "strkind3","ptr3","_CFBooleanGetTypeID"]
            faults+=[f+str(i) for i in range(16) for f in ("ldbyte3.","byte5.")]
            for i in range(3):
                faults+=["size%d"%(i+1),"false%d"%(6+i)]
                faults+=[f+str(i) for f in ("null","type","new","set","get","strkind","ptr","reorder")]
                faults+=["ldbyte%d.%d"%(i,j) for j in range(8)]
                faults+=["byte%d.%d"%(6+i,j) for j in range(8)]
            for i in range(count):
                faults+=["valuetype%d"%(i+2),"total%d"%(i+3)]
                faults+=[f+str(i) for f in ("scalar","scalar_kind","scalar_insert","miss","wrong")]
                if i<2:faults+=["reversed%d"%i,"bit%d"%i]
                else:faults+=["_CFNumberGetTypeID","failed","omitted","different","high","low"]
            for fault in faults:
                rc,_,msg=emulate(img,fault,copying=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,copying=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in COPIES:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,copying=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in COPIES:
            self.assertEqual(len(s.imports(img,199)),199)
            for i in range(199):
                self.assertEqual(emulate(img,copying=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,array_data=True,cycle=True)
        for count in range(17):
            overlap=[(name,6,1) for name in s.COPY_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.COPY_MODES:
                image=s.slot_image(base,VERS,mode,array_data=True)
                self.assertEqual(len(s.imports(image,199)),199-count)
                self.assertEqual(emulate(image,copying=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.COPY_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class LaunchEdit(unittest.TestCase):
    def test_layout(self):
        for mode,img in EDITS:
            pos=28
            segments=[]
            for _ in range(struct.unpack_from(">I",img,16)[0]):
                cmd,size=struct.unpack_from(">II",img,pos)
                if cmd==1:
                    name,vm,n,off,length,mp,prot,nsect=struct.unpack_from(">16s7I",img,pos+8)
                    segments.append((name.rstrip(b"\0"),vm,n,off,length,prot))
                    self.assertEqual(mp,prot)
                    for k in range(nsect):
                        addr,width,loc=struct.unpack_from(">III",img,pos+56+68*k+32)
                        self.assertEqual(addr-vm,loc-off)
                        self.assertTrue(off<=loc<loc+width<=off+length)
                pos+=size
            self.assertEqual(segments[1:],[(b"__TEXT",4096,8192,0,8192,5),
                (b"__DATA",12288,4096,8192,4096,3),
                (b"__LINKEDIT",16384,len(img)-12288,12288,len(img)-12288,1)])
            self.assertEqual(img[9216:9216+len(s.COMBINED_XML)],s.COMBINED_XML)
    def test_order(self):
        from itertools import permutations
        for mode,img in EDITS:
            count=3
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,editing=True,order=order)
                self.assertEqual((rc,msg),(41,(s.EDIT_MESSAGES[mode]+"\n").encode()))
                seq=[n[13:] for n in calls if n.startswith("_launch_data_")]
                self.assertEqual(seq.count("copy"),1)
                self.assertEqual(seq.count("free"),2)
                self.assertEqual(seq.count("dict_insert"),4 if mode=="number" else 5)
                self.assertEqual(seq.count("array_set_index"),4 if mode=="nestededit" else 3)
                self.assertEqual(calls[-2:],["_launch_data_free","_CFRelease"])
                between=seq[seq.index("free")+1:-1]
                for op,n in (("dict_lookup",5),("array_get_index",3),("get_string",4),
                             ("get_bool",2),("get_integer",1)):
                    self.assertEqual(between.count(op),n)
    def test_edit_failures(self):
        root=["copy_count","kind_copy-1"]
        child=["copy_size","swap_copy","flip_copy2","flip_copy3","copy_high","copy_low"]
        child+=[stem+str(i) for i in range(8) for stem in ("alias","absent","kind_copy")]
        child+=[stem+str(i) for i in (0,5,6,7) for stem in ("ptr_copy","corrupt")]
        for n,(mode,img) in enumerate(EDITS,1):
            cases=root+child+["no_copy","same_root"]+["edited_"+x for x in root+child]
            cases+=[stem+str(j) for j in (4,2,6)[:n] for stem in ("new_edit","fail_edit","ignore_edit","leak")]
            cases+=["source_size","source_count","source_high","source_type-1"]
            cases+=["source_value%d"%j for j in (0,2,3,4,5,6,7)]
            cases+=[stem+str(j) for j in range(8) for stem in ("source_type","source_id")]
            for fault in cases:
                rc,calls,msg=emulate(img,fault,editing=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
                if fault.startswith(("source_","leak")):
                    self.assertEqual(calls.count("_launch_data_free"),1)
    def test_bad_data(self):
        for mode,img in EDITS:
            count=3
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate",
                    "alloc","kind","size0","count","arrayzero","valuetype1","swap","owner","ownertype",
                    "insertargs","missingargs","wrongargs","total1","borrowkind","borrowsize",
                    "valuetype0","false5","new3","insertlabel","missinglabel","wronglabel","total2",
                    "strkind3","ptr3","_CFBooleanGetTypeID"]
            faults+=[f+str(i) for i in range(16) for f in ("ldbyte3.","byte5.")]
            for i in range(3):
                faults+=["size%d"%(i+1),"false%d"%(6+i)]
                faults+=[f+str(i) for f in ("null","type","new","set","get","strkind","ptr","reorder")]
                faults+=["ldbyte%d.%d"%(i,j) for j in range(8)]
                faults+=["byte%d.%d"%(6+i,j) for j in range(8)]
            for i in range(count):
                faults+=["valuetype%d"%(i+2),"total%d"%(i+3)]
                faults+=[f+str(i) for f in ("scalar","scalar_kind","scalar_insert","miss","wrong")]
                if i<2:faults+=["reversed%d"%i,"bit%d"%i]
                else:faults+=["_CFNumberGetTypeID","failed","omitted","different","high","low"]
            for fault in faults:
                rc,_,msg=emulate(img,fault,editing=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,editing=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in EDITS:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,editing=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in EDITS:
            self.assertEqual(len(s.imports(img,199)),199)
            for i in range(199):
                self.assertEqual(emulate(img,editing=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,array_data=True,cycle=True)
        for count in range(17):
            overlap=[(name,6,1) for name in s.COPY_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.EDIT_MODES:
                image=s.slot_image(base,VERS,mode,array_data=True)
                self.assertEqual(len(s.imports(image,199)),199-count)
                self.assertEqual(emulate(image,editing=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.COPY_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class LaunchWalk(unittest.TestCase):
    def test_layout(self):
        for mode,img in ITERS:
            pos=28
            segments=[]
            for _ in range(struct.unpack_from(">I",img,16)[0]):
                cmd,size=struct.unpack_from(">II",img,pos)
                if cmd==1:
                    name,vm,n,off,length,mp,prot,nsect=struct.unpack_from(">16s7I",img,pos+8)
                    segments.append((name.rstrip(b"\0"),vm,n,off,length,prot))
                    self.assertEqual(mp,prot)
                    for k in range(nsect):
                        addr,width,loc=struct.unpack_from(">III",img,pos+56+68*k+32)
                        self.assertEqual(addr-vm,loc-off)
                        self.assertTrue(off<=loc<loc+width<=off+length)
                pos+=size
            self.assertEqual(segments[1:],[(b"__TEXT",4096,8192,0,8192,5),
                (b"__DATA",12288,4096,8192,4096,3),
                (b"__LINKEDIT",16384,len(img)-12288,12288,len(img)-12288,1)])
            self.assertEqual(img[9216:9216+len(s.COMBINED_XML)],s.COMBINED_XML)
    def test_order(self):
        from itertools import permutations
        for mode,img in ITERS:
            for order in permutations(range(5)):
                rc,calls,msg=emulate(img,iterating=True,order=order,visits=order[::-1])
                self.assertEqual((rc,msg),(41,(s.ITER_MESSAGES[mode]+"\n").encode()))
                seq=[n[13:] for n in calls if n.startswith("_launch_data_")]
                self.assertEqual(seq.count("dict_iterate"),1)
                self.assertEqual(seq.count("copy"),1)
                self.assertEqual(seq.count("free"),2)
                self.assertEqual(seq.count("dict_lookup"),15 if mode=="after" else 10)
                self.assertEqual(seq.count("get_string"),8)
                self.assertEqual(seq.count("get_bool"),4)
                self.assertEqual(seq.count("get_integer"),2)
                self.assertEqual(calls[-2:],["_launch_data_free","_CFRelease"])
                self.assertEqual(seq.index("free")<seq.index("dict_iterate"),mode=="after")
    def test_count_errors(self):
        for mode,img in ITERS:
            for visits in [(),(1,2,3,4),(0,1,2,3,4,2),tuple(range(5))*20]:
                rc,calls,msg=emulate(img,iterating=True,visits=visits)
                self.assertEqual((rc,msg),(43,b""))
                self.assertEqual(calls[-1],"_launch_data_dict_iterate")
    def test_keys_and_values(self):
        for mode,img in ITERS[1:]:
            for i,key in enumerate(s.COMBINED_KEYS):
                faults=[a+str(i) for a in ("nilvalue","nilkey","badpair","foreign")]
                faults+=["key%d.%d"%(i,j) for j in range(len(key)+1)]
                for fault in faults:
                    rc,calls,msg=emulate(img,fault,iterating=True)
                    self.assertEqual((rc,msg),(43,b""),(fault,mode))
                    self.assertEqual(calls[-1],"_launch_data_dict_iterate")
                for j in range(5):
                    if i==j:continue
                    visits=list(range(5))
                    visits[j]=i
                    rc,calls,msg=emulate(img,iterating=True,visits=visits)
                    self.assertEqual((rc,msg),(43,b""))
    def test_count_only(self):
        rc,_,msg=emulate(ITERS[0][1],iterating=True,visits=(4,)*5)
        self.assertEqual((rc,msg),(41,b"S207 five callbacks OK\n"))
    def test_copy_failures(self):
        root=["copy_count","kind_copy-1"]
        child=["copy_size","swap_copy","flip_copy2","flip_copy3","copy_high","copy_low"]
        child+=[stem+str(i) for i in range(8) for stem in ("alias","absent","kind_copy")]
        child+=[stem+str(i) for i in (0,5,6,7) for stem in ("ptr_copy","corrupt")]
        for mode,img in ITERS:
            cases=root+["no_copy","same_root"]
            cases+=child
            if mode=="after":cases+=["late_"+x for x in root+child]
            for fault in cases:
                rc,calls,msg=emulate(img,fault,iterating=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
                if fault.startswith("late_"):
                    self.assertEqual(calls.count("_launch_data_free"),1)
    def test_bad_data(self):
        for mode,img in ITERS:
            count=3
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate",
                    "alloc","kind","size0","count","arrayzero","valuetype1","swap","owner","ownertype",
                    "insertargs","missingargs","wrongargs","total1","borrowkind","borrowsize",
                    "valuetype0","false5","new3","insertlabel","missinglabel","wronglabel","total2",
                    "strkind3","ptr3","_CFBooleanGetTypeID"]
            faults+=[f+str(i) for i in range(16) for f in ("ldbyte3.","byte5.")]
            for i in range(3):
                faults+=["size%d"%(i+1),"false%d"%(6+i)]
                faults+=[f+str(i) for f in ("null","type","new","set","get","strkind","ptr","reorder")]
                faults+=["ldbyte%d.%d"%(i,j) for j in range(8)]
                faults+=["byte%d.%d"%(6+i,j) for j in range(8)]
            for i in range(count):
                faults+=["valuetype%d"%(i+2),"total%d"%(i+3)]
                faults+=[f+str(i) for f in ("scalar","scalar_kind","scalar_insert","miss","wrong")]
                if i<2:faults+=["reversed%d"%i,"bit%d"%i]
                else:faults+=["_CFNumberGetTypeID","failed","omitted","different","high","low"]
            for fault in faults:
                rc,_,msg=emulate(img,fault,iterating=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,iterating=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in ITERS:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,iterating=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in ITERS:
            self.assertEqual(len(s.imports(img,200)),200)
            for i in range(200):
                self.assertEqual(emulate(img,iterating=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,array_data=True,cycle=True)
        for count in range(18):
            overlap=[(name,6,1) for name in s.ITER_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.ITER_MODES:
                image=s.slot_image(base,VERS,mode,array_data=True)
                self.assertEqual(len(s.imports(image,200)),200-count)
                self.assertEqual(emulate(image,iterating=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.ITER_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class LaunchRemove(unittest.TestCase):
    def test_layout(self):
        for mode,img in REMOVALS:
            pos=28
            segments=[]
            for _ in range(struct.unpack_from(">I",img,16)[0]):
                cmd,size=struct.unpack_from(">II",img,pos)
                if cmd==1:
                    name,vm,n,off,length,mp,prot,nsect=struct.unpack_from(">16s7I",img,pos+8)
                    segments.append((name.rstrip(b"\0"),vm,n,off,length,prot))
                    self.assertEqual(mp,prot)
                    for k in range(nsect):
                        addr,width,loc=struct.unpack_from(">III",img,pos+56+68*k+32)
                        self.assertEqual(addr-vm,loc-off)
                        self.assertTrue(off<=loc<loc+width<=off+length)
                pos+=size
            self.assertEqual(segments[1:],[(b"__TEXT",4096,8192,0,8192,5),
                (b"__DATA",12288,4096,8192,4096,3),
                (b"__LINKEDIT",16384,len(img)-12288,12288,len(img)-12288,1)])
            self.assertEqual(img[9216:9216+len(s.COMBINED_XML)],s.COMBINED_XML)
    def test_order(self):
        from itertools import permutations
        for mode,img in REMOVALS:
            for order in permutations(range(5)):
                visits=tuple(i for i in order[::-1] if mode=="restore" or i!=2)
                rc,calls,msg=emulate(img,removing=True,order=order,visits=visits)
                self.assertEqual((rc,msg),(41,(s.REMOVE_MESSAGES[mode]+"\n").encode()))
                seq=[n[13:] for n in calls if n.startswith("_launch_data_")]
                self.assertEqual(seq.count("dict_iterate"),1)
                self.assertEqual(seq.count("copy"),1)
                self.assertEqual(seq.count("dict_remove"),1 if mode=="drop" else 2)
                self.assertEqual(seq.count("new_bool"),3 if mode=="restore" else 2)
                self.assertEqual(seq.count("free"),2)
                self.assertEqual(calls[-3:],["_launch_data_free","_launch_data_free","_CFRelease"])
    def test_removal_checks(self):
        for mode,img in REMOVALS:
            cases=["remove1","size_after1","found_after1","original_count","original_id","original_bit"]
            if mode!="drop":cases+=["remove2","size_after2","found_after2"]
            if mode=="restore":
                cases+=["restore_alloc","restore_insert"]
                cases+=["edited_"+x for x in ("copy_count","kind_copy2","flip_copy2","flip_copy3",
                        "copy_high","copy_low","corrupt0","corrupt6","copy_size","swap_copy")]
                cases+=["edited_absent%d"%i for i in range(8)]
            for fault in cases:
                rc,calls,msg=emulate(img,fault,removing=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
                self.assertNotIn("_launch_data_dict_iterate",calls)
    def test_count_errors(self):
        for mode,img in REMOVALS:
            good=(0,1,2,3,4) if mode=="restore" else (0,1,3,4)
            for visits in [(),good[:-1],good+(2,),tuple(range(5))*20]:
                rc,calls,msg=emulate(img,removing=True,visits=visits)
                self.assertEqual((rc,msg),(43,b""))
                self.assertEqual(calls[-1],"_launch_data_dict_iterate")
    def test_keys_and_values(self):
        for mode,img in REMOVALS[1:]:
            good=(0,1,2,3,4) if mode=="restore" else (0,1,3,4)
            for i in good:
                key=s.COMBINED_KEYS[i]
                faults=[a+str(i) for a in ("nilvalue","nilkey","badpair","foreign")]
                faults+=["key%d.%d"%(i,j) for j in range(len(key)+1)]
                for fault in faults:
                    rc,calls,msg=emulate(img,fault,removing=True)
                    self.assertEqual((rc,msg),(43,b""),(fault,mode))
                    self.assertEqual(calls[-1],"_launch_data_dict_iterate")
                for j in range(5):
                    if i==j:continue
                    visits=list(good)
                    visits[visits.index(i)]=j
                    rc,calls,msg=emulate(img,removing=True,visits=visits)
                    self.assertEqual((rc,msg),(43,b""))
    def test_copy_failures(self):
        root=["copy_count","kind_copy-1"]
        child=["copy_size","swap_copy","flip_copy2","flip_copy3","copy_high","copy_low"]
        child+=[stem+str(i) for i in range(8) for stem in ("alias","absent","kind_copy")]
        child+=[stem+str(i) for i in (0,5,6,7) for stem in ("ptr_copy","corrupt")]
        for mode,img in REMOVALS:
            cases=root+["no_copy","same_root"]
            cases+=child
            for fault in cases:
                rc,calls,msg=emulate(img,fault,removing=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
    def test_bad_data(self):
        for mode,img in REMOVALS:
            count=3
            faults=["url","decode","parsedtype","nullkey2","nullval1","mispair0","byte0.0","duplicate",
                    "alloc","kind","size0","count","arrayzero","valuetype1","swap","owner","ownertype",
                    "insertargs","missingargs","wrongargs","total1","borrowkind","borrowsize",
                    "valuetype0","false5","new3","insertlabel","missinglabel","wronglabel","total2",
                    "strkind3","ptr3","_CFBooleanGetTypeID"]
            faults+=[f+str(i) for i in range(16) for f in ("ldbyte3.","byte5.")]
            for i in range(3):
                faults+=["size%d"%(i+1),"false%d"%(6+i)]
                faults+=[f+str(i) for f in ("null","type","new","set","get","strkind","ptr","reorder")]
                faults+=["ldbyte%d.%d"%(i,j) for j in range(8)]
                faults+=["byte%d.%d"%(6+i,j) for j in range(8)]
            for i in range(count):
                faults+=["valuetype%d"%(i+2),"total%d"%(i+3)]
                faults+=[f+str(i) for f in ("scalar","scalar_kind","scalar_insert","miss","wrong")]
                if i<2:faults+=["reversed%d"%i,"bit%d"%i]
                else:faults+=["_CFNumberGetTypeID","failed","omitted","different","high","low"]
            for fault in faults:
                rc,_,msg=emulate(img,fault,removing=True)
                self.assertEqual((rc,msg),(43,b""),(fault,mode))
            for order in [(),(1,2),(0,0,2,3,4),tuple(range(5))+(2,)]:
                self.assertEqual(emulate(img,removing=True,order=order)[0],43)
    def test_job_bytes(self):
        for mode,img in REMOVALS:
            for i in range(len(s.COMBINED_XML)):
                raw=bytearray(s.COMBINED_XML)
                raw[i]^=1
                rc,calls,msg=emulate(img,removing=True,raw=raw)
                self.assertEqual((rc,msg),(43,b""))
                self.assertNotIn("_CFPropertyListCreateFromXMLData",calls)
    def test_imports(self):
        records=s.groups(fixture())[2]
        for mode,img in REMOVALS:
            self.assertEqual(len(s.imports(img,201)),201)
            for i in range(201):
                self.assertEqual(emulate(img,removing=True,empty=i),(42,[],b""))
            self.assertRaises(s.Stop,s.slot_image,records,VERS,mode,array_data=True,cycle=True)
        for count in range(19):
            overlap=[(name,6,1) for name in s.REMOVE_NAMES[:count]]
            base=sorted(records[:183-count]+overlap)
            for mode in s.REMOVE_MODES:
                image=s.slot_image(base,VERS,mode,array_data=True)
                self.assertEqual(len(s.imports(image,201)),201-count)
                self.assertEqual(emulate(image,removing=True)[0],41)
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+[(s.REMOVE_NAMES[0],2,1)])
        self.assertRaises(s.Stop,s.launch_entries,records[:-1]+records[:1])

class Console(unittest.TestCase):
    # Stand-in programs emit traces, without starting the real loader.
    def check(self,cmd="s208 c",mount=MOUNTS,pid=True,fail="",**env):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text().replace("DYLD_","FAKE_")
            if pid:
                src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/SaharaMount24/mount",tmp+"/mount").replace("/s79/libbsm.dylib",tmp+"/bsm").replace("/s193",tmp+"/s193").replace("/s181",tmp+"/s181").replace("/s185",tmp+"/s185").replace("/s189",tmp+"/s189").replace("/s208",tmp+"/s208")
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
            (root/"s208").mkdir()
            sample=root/"s208/job.plist"
            if fail!="args":sample.write_bytes(b"" if fail=="blank" else s.COMBINED_XML)
            if fail=="linked":
                sample.unlink()
                sample.symlink_to(plist)
            if fail!="new":(root/"s189"/s.ICU).touch()
            if fail!="ref":(root/"s208"/"build.txt").write_text(env.pop("REF","9Z123")+"\n")
            (root/"s181").mkdir()
            for name in s.NAMES:
                if fail!=name:(root/"s181"/name).touch()
            if fail=="symlink":
                f=root/"s181/IOKit"
                f.unlink()
                f.symlink_to(root/"bsm")
            for name in ["file","drop","remaining","restore"]:
                if fail==name:continue
                f=root/("s193" if name=="file" else "s208")/name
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
        if [ "$NOBUILD" != 1 ]; then printf 'S193 id %s\n' "${BUILD-9Z123}"; fi ;;
    drop) msg="S208 field removed OK";;
    remaining) msg="S208 four pairs OK";;
    restore) msg="S208 field restored OK";;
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
    def test_sequence(self):
        r=self.check()
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),5)
        self.assertEqual(r.stdout.count("S193 bytes and build OK"),2)
        self.assertIn("S208 END. All five probes matched.",r.stdout)
        for msg in s.REMOVE_MESSAGES.values():self.assertIn(msg,r.stdout)
        self.assertIn("S208 ProductBuildVersion=9Z123",r.stdout)
    def test_file_guards(self):
        for bad in ("plist","empty","alias","linkdir","args","blank","linked"):
            r=self.check(fail=bad)
            self.assertIn("S208 STOP.",r.stdout)
            self.assertNotIn("S208 A /",r.stdout)
    def test_build_field(self):
        for bad in ("","A B","9A$","x"*32,"9A\nS193 id 9B"):
            self.assertIn("STOP at A.",self.check(BUILD=bad).stdout)
        self.assertIn("STOP at A.",self.check(NOBUILD="1").stdout)
    def test_trace(self):
        for name in s.NAMES+('libSystem.B.dylib','libgcc_s.1.dylib','libmathCommon.A.dylib',
                            'libncurses.5.4.dylib','libauto.dylib','restore'):
            r=self.check(WHICH='restore',SKIP=name)
            self.assertIn("missing trace",r.stdout)
            self.assertIn("STOP at D.",r.stdout)
    def test_control(self):
        self.assertIn("STOP at A.",self.check(WHICH="file",SKIP="IOKit").stdout)
    def test_failures(self):
        for name,label in zip(["file","drop","remaining","restore","again"],["A","B","C","D","A2"]):
            for args in (dict(BAD=name,OUTPUT="dyld: Library not loaded: /lib",RC="133"),dict(ZERO=name),dict(NOMARK=name)):
                r=self.check(**args)
                self.assertIn("STOP at "+label+".",r.stdout)
                self.assertNotIn("S208 END.",r.stdout)
                if label!="A2":self.assertNotIn("S208 A2 ",r.stdout)
    def test_all_copies(self):
        for name in s.NAMES+("symlink",):
            self.assertIn('Missing or linked copy',self.check(fail=name).stdout)
    def test_check(self):
        self.assertEqual(self.check("s208 check").returncode,0)
    def test_commands(self):
        for c in ("s208","s208 install","s208 c extra","s208 arm","s208 bootstrap"):
            self.assertIn("Use s208 c",self.check(c).stdout)
    def test_mount(self):
        for m in ("",MOUNTS.replace("read-only","rw"),MOUNTS+"\nother on /b",MOUNTS+"\n"+MOUNTS,MOUNTS.splitlines()[0]):
            r=self.check(mount=m)
            self.assertIn("S208 STOP",r.stdout)
            self.assertNotIn("S208 A /",r.stdout)
    def test_mount_error(self):
        self.assertIn("Mount check failed",self.check(MRC="2").stdout)
    def test_wrong_identity(self):
        self.assertIn("Unexpected shell",self.check(pid=False).stdout)
    def test_environment(self):
        for name in ("FAKE_LIBRARY_PATH","FAKE_INSERT_LIBRARIES","FAKE_FRAMEWORK_PATH","FAKE_SHARED_REGION","FAKE_NO_FIX_PREBINDING","FAKE_IMAGE_SUFFIX","FAKE_FALLBACK_LIBRARY_PATH","FAKE_ROOT_PATH","FAKE_FALLBACK_FRAMEWORK_PATH"):
            self.assertIn("S208 STOP",self.check(**{name:"bad"}).stdout)
    def test_inputs(self):
        for dict in ("link","bsm","mount")+("file","drop","remaining","restore"):
            self.assertIn("S208 STOP",self.check(fail=dict).stdout)
    def test_restricted_commands(self):
        raw=(HERE/"c.sh").read_text()
        for bad in ("/bin/sh","/bin/launchctl","/sbin/launchd","/dev/console","/etc/profile"," -i ","exec "):
            self.assertNotIn(bad,raw)
    def test_wrong_icu(self):
        for key in ("WRONG","EXTRA"):
            for tag,prog in (("B","drop"),("C","remaining"),("D","restore")):
                r=self.check(**{key:prog})
                self.assertIn("unexpected ICU path",r.stdout)
                self.assertIn("STOP at "+tag,r.stdout)
    def test_missing_private(self):
        self.assertIn("Missing or linked test ICU",self.check(fail="new").stdout)


    def test_compare(self):
        self.assertIn("G4 XML matched.",self.check().stdout)
        self.assertIn("S208 STOP",self.check(REF="?").stdout)
        r=self.check(REF="9Z124")
        self.assertIn("build mismatch",r.stdout)
        self.assertIn("STOP at A.",r.stdout)
        self.assertNotIn("S208 A2 ",r.stdout)
    def test_bad_ref(self):
        self.assertIn("Missing or linked build reference",self.check(fail="ref").stdout)
        for bad in ("", "a"*32, "a b","$("):
            self.assertIn("S208 STOP",self.check(REF=bad).stdout)
    def test_trap(self):
        for tag,n in zip("BCD",("drop","remaining","restore")):
            r=self.check(BAD=n,RC="132",OUTPUT="Fault PC (SRR0): 0x009a3b5c")
            self.assertIn("STOP at "+tag+".",r.stdout)
            self.assertIn("TEXT libicucore.A.dylib 0x980000->0xadffff",r.stdout)
            self.assertIn("Fault PC",r.stdout)
            self.assertNotIn("S208 A2 ",r.stdout)

class Scalar(unittest.TestCase):
    def test_mismatch(self):
        self.assertRaises(s.Stop,s.scalar_copy,ORIG)
        for off,w in s.CONTEXT:
            wrong=ORIG[:off]+s.words(w^1)+ORIG[off+4:]
            with patch.object(s,"ICU_SHA",s.digest(wrong)):
                self.assertRaises(s.Stop,s.scalar_copy,wrong)
    def test_no_extra_edits(self):
        self.assertEqual(len(NEW),len(ORIG))
        diffs=[i for i in range(0,len(NEW),4) if NEW[i:i+4]!=ORIG[i:i+4]]
        self.assertEqual(diffs,[0x3b5c,0x3b6c,0x3b70,0x3bcc,0x3bdc,0x3ef8])
        self.assertRaises(s.Stop,s.scalar_copy,NEW)
    def test_unknown_vector(self):
        wrong=ORIG[:0x3c04]+s.words(0x7c0042a6)+ORIG[0x3c08:]
        with patch.object(s,"ICU_SHA",s.digest(wrong)):
            self.assertRaises(s.Stop,s.scalar_copy,wrong)

    def test_zero_stores(self):
        # Exercise the changed spans, both intervening calls represented by
        # clobbers of the outgoing argument area and volatile GPRs.
        import random,struct
        r=random.Random(189)
        def run(data,seed,reg,vr,calls):
            mem=bytearray(seed)
            reg=reg[:]
            vec=None
            for pc in list(range(0x3b5c,0x3b78,4))+list(range(0x3bc8,0x3bf0,4))+[0x3ef0,0x3ef8]:
                if pc==0x3bc8:
                    for n in range(calls):
                        mem[24:56]=bytes([n+1])*32
                        reg[0],reg[2]=0xa0000000+n,0xb0000000+n
                w=struct.unpack_from(">I",data,pc)[0]
                op=w>>26
                d,a=(w>>21)&31,(w>>16)&31
                imm=struct.unpack(">h",data[pc+2:pc+4])[0]
                if op==14 and a==0:reg[d]=imm
                elif op==25:reg[a]=reg[d]|((w&65535)<<16)
                elif op in (36,37):
                    dst=reg[a]+imm
                    struct.pack_into(">I",mem,dst,reg[d])
                    if op==37:reg[a]=dst
                elif op==32:reg[d]=struct.unpack_from(">I",mem,reg[a]+imm)[0]
                elif w==0x7c0042a6:reg[0]=vr
                elif w&0xfc1fffff==0x7c0043a6:vr=reg[d]
                elif w==0x100004c4:vec=bytes(16)
                elif w==0x7c0101ce:
                    dst=(reg[1]+reg[0])&~15
                    mem[dst:dst+16]=vec
                elif w!=0x60000000:self.fail(hex(w))
            return mem,reg,vr
        for i in range(256):
            seed=bytes(r.getrandbits(8) for j in range(192))
            reg=[r.getrandbits(32) for j in range(32)]
            reg[1]=160
            vr=r.getrandbits(32)
            x,a,v=run(ORIG,seed,reg,vr,i%3)
            y,b,u=run(NEW,seed,reg,vr,i%3)
            self.assertEqual((u,v),(vr,vr))
            self.assertEqual(y[60:100],bytes(40))
            self.assertEqual(y[:120]+y[124:],x[:120]+x[124:])
            self.assertEqual(a[:12]+a[13:],b[:12]+b[13:])
            self.assertEqual(b[12],0)

if __name__=="__main__":unittest.main()
