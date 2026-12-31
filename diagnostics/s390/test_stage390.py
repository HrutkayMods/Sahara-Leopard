"""Offline only. Uses temporary directories and synthetic Mach-O records."""
import re,struct,contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage390 as s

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
        (self.root/"s270/map.txt").write_bytes(b"8154 1 Y Y Y\nexecl sh login nil Y\n")
        (self.root/"s270/map.txt").chmod(0o644)
        (self.root/"s280/map.txt").write_bytes(b"8154 1 Y Y Y\nexecl sh login nil Y\n")
        (self.root/"s280/map.txt").chmod(0o644)
        (self.root/"s290/map.txt").write_bytes(b"8154 1 Y Y Y\nexecl sh login nil Y\n")
        (self.root/"s290/map.txt").chmod(0o644)
        (self.root/"s300/map.txt").write_bytes(b"8154 1 Y Y Y\nexecl sh login nil Y\nY\n")
        (self.root/"s300/map.txt").chmod(0o644)
        (self.root/"s310/map.txt").write_bytes(b"8154 1 Y Y Y\nexecl sh login nil Y\nY\n")
        (self.root/"s310/map.txt").chmod(0o644)
        (self.root/"s320/map.txt").write_bytes(b"8154 1 Y Y Y\nexecl sh login nil Y\nY\nNNY\n")
        (self.root/"s320/map.txt").chmod(0o644)
        (self.root/"s330/map.txt").write_bytes((self.root/"s320/map.txt").read_bytes())
        (self.root/"s330/map.txt").chmod(0o644)
        (self.root/"s330/pair.txt").write_bytes(s.pair_data(['S390 PAIR YY 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 380000003ec000013b8100407c7b1b78900100507c9f2378']))
        (self.root/"s330/pair.txt").chmod(0o644)
        for name in ("map.txt","pair.txt"):
            dest=self.root/"s340"/name
            dest.write_bytes((self.root/"s330"/name).read_bytes())
            dest.chmod(0o644)
        for name in ("map.txt","pair.txt"):
            dest=self.root/"s350"/name
            dest.write_bytes((self.root/"s340"/name).read_bytes())
            dest.chmod(0o644)
        dest=self.root/"s350/stack"
        dest.write_bytes(s.stack_image(VERS,True))
        dest.chmod(0o755)
        for name in ("map.txt","pair.txt"):
            dest=self.root/"s351"/name
            dest.write_bytes((self.root/"s350"/name).read_bytes())
            dest.chmod(0o644)
        dest=self.root/"s351/stack"
        dest.write_bytes(s.stack_image(VERS))
        dest.chmod(0o755)
        for name in ("map.txt","pair.txt"):
            dest=self.root/"s360"/name
            dest.write_bytes((self.root/"s351"/name).read_bytes())
            dest.chmod(0o644)
        dest=self.root/"s360/stack"
        dest.write_bytes(s.frame_image(VERS))
        dest.chmod(0o755)
        for name in ("map.txt","pair.txt"):
            dest=self.root/"s370"/name
            dest.write_bytes((self.root/"s360"/name).read_bytes())
            dest.chmod(0o644)
        dest=self.root/"s370/stack"
        dest.write_bytes(s.lane_image(VERS))
        dest.chmod(0o755)
        for name in ("map.txt","pair.txt"):
            dest=self.root/"s380"/name
            dest.write_bytes((self.root/"s370"/name).read_bytes())
            dest.chmod(0o644)
        dest=self.root/"s380/stack"
        dest.write_bytes(s.call_image(VERS))
        dest.chmod(0o755)
        dest=self.root/"s380/route.txt"
        dest.write_bytes(b"1 1 0 0 0\n")
        dest.chmod(0o644)
        libs=tuple((path,rel,sub,dict(pins)[rel]) for path,rel,sub,h in s.LIBS)
        guard=patch.multiple(s,ICU_SHA=TEST_HASH,PINS=tuple(pins),ROOT=str(self.root),
                             BUILD="9Z123",ICU209=s.digest(NEW),LIBS=libs,WRAPPER=dict(pins)["s208/c.sh"])
        original=patch.object(s,"inspect_original",return_value="simulated initializer")
        cmdmap=patch.object(s,"ctl_paths",return_value=["synthetic map"])
        helper=self.root/"s214"
        helper.mkdir()
        data=fixture()
        generic=data[:8]+s.words(0)+data[12:]
        (helper/"launchctl").write_bytes(generic)
        (helper/"launchctl").chmod(0o755)
        (helper/"c.sh").write_bytes(b"214")
        (helper/"c.sh").chmod(0o644)
        prev=patch.multiple(s,CTL214=s.digest(generic),SH214=s.digest(b"214"),route_report=lambda b:["test route"],session_report=lambda b,progress=None:["test session","S390 ROUTES 1 1 0 0 0","S390 MAP 8154 1 Y Y Y","S390 DETAIL execl sh login nil Y","S390 LEGACY execl sh login nil Y","S390 CHAIN Y","S390 PATHS NNY",'S390 PAIR YY 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 380000003ec000013b8100407c7b1b78900100507c9f2378'],usage390=lambda b:["test usage"])
        prev.start()
        self.addCleanup(prev.stop)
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
        for text in ("S390 subtype 0 model SHA256","S390 BASELINE","S390 CHECK COMPLETE","6 direct, 13 distinct",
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
    def test_214_guards(self):
        for rel in ["s214/launchctl","s214/c.sh"]:
            f=self.root/rel
            old=f.read_bytes()
            f.write_bytes(old+b"x")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(old)
            x=self.root/"alias"
            x.hardlink_to(f)
            self.assertRaises(s.Stop,self.run_stage)
            x.unlink()
        (self.root/"s214"/"extra").touch()
        self.assertRaises(s.Stop,self.run_stage)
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
        shell=(HERE/"stage390.sh").read_text()
        self.assertIn(s.digest((HERE/"stage390.py").read_bytes()),shell)
        self.assertIn("/usr/bin/sudo /usr/bin/python -E -S",shell)
        self.assertIn(s.digest((HERE/"c.sh").read_bytes()),(HERE/"stage390.py").read_text())
    def test_no_arm(self):
        with patch.object(s.sys,"argv",["stage390.py","arm"]),patch.object(s,"review") as review:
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
    base=4096+off
    ret=0x4e800020
    code=[]
    stub=base+4*(380+3496+2)
    def calls(n):
        for j in range(n):
            code.append(0x48000001|(stub-base-len(code)*4))
    def pad(end):
        code.extend([0x60000000]*(end-len(code)-2))
        code.extend([0x4e800421,ret])
    calls(29)
    pad(380)
    boot=base+4*len(code)
    code.extend([0x100004c4,0x7c0001ce])
    calls(354)
    pad(380+3496)
    helpaddr=base+4*len(code)
    if vl:code.append(0x7c0000ce)
    else:calls(1)
    code.append(ret)
    raw=words(*code)
    names=(b"remove\0bootstrap\0list\0Bootstrap launchd\0"+helpname+b"\0")
    names=names.ljust((len(names)+3)//4*4,b"\0")
    labels=stub+169*4
    rows=words(labels,base,labels+22,labels+7,boot,labels+22,labels+17,base+8,labels+22)
    rows+=words(labels+40,helpaddr,labels+22)*(1+int(second))
    body=raw+bytes(169*4)+names+rows
    length=off+len(body)
    head=words(0xfeedface,18,10,2,4,off-28,128)
    seg=struct.pack(">2I16s8I",1,56+68*4,b"__TEXT",4096,length,0,length,7,5,4,0)
    def sec(name,delta,sz,flags,r1=0,r2=0):
        return struct.pack(">16s16s9I",name,b"__TEXT",base+delta,sz,off+delta,2,0,0,flags,r1,r2)
    sc=(sec(b"__text",0,len(raw),0)+sec(b"__stubs",stub-base,169*4,8,first,stride)+
        sec(b"__cstring",labels-base,len(names),2)+sec(b"__const",labels-base+len(names),len(rows),0))
    thread=words(5,176,1,40,base).ljust(176,b"\0")
    string=b"\0_printf\0"
    sym=words(2,24,length+169*4,1,length+169*4+12,len(string))
    dyn=words(11,80,0,0,0,0,0,1,*([0]*6+[length,169]+[0]*4))
    return head+seg+sc+thread+sym+dyn+body+words(idx)*169+words(1,0x01000101,0)+string

class MapTests(unittest.TestCase):
    def test_paths(self):
        lines="\n".join(s.ctl_paths(dispatch_image()))
        self.assertIn("words=2 hits=0/0/0/0",lines)
        self.assertIn("stubs = _printf",lines)
        self.assertIn("words=3496 hits=1/0/1/0",lines)
        self.assertEqual(lines.count("word 0x"),2)
    def test_vector_review(self):
        lines="\n".join(s.ctl_paths(dispatch_image(vl=True)))
        self.assertIn("S390 REVIEW",lines)
    def test_command_table(self):
        for b in (dispatch_image(helpname=b"other"),dispatch_image(second=True),
                  dispatch_image().replace(b"Bootstrap launchd",b"Bootstrap launchX"),
                  dispatch_image().replace(b"remove",b"removx")):
            self.assertRaises(s.Stop,s.ctl_paths,b)
    def test_bad_stub(self):
        for kw in (dict(first=1),dict(stride=0),dict(idx=1)):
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

class BranchMap(unittest.TestCase):
    ret=0x4e800020
    xor=0x100004c4
    st=0x7c00e1ce
    def code(self,*words):
        return [("__text",4096,s.words(*words))]
    def test_link(self):
        reg=self.code(0x48000009,self.ret,self.xor,self.st,self.ret)
        out="\n".join(s.branch_info(reg,{},4096,4104,4108))
        self.assertIn("linked 0x1000 -> 0x1008",out)
        self.assertIn("without following calls=no",out)
        self.assertIn("with vxor blocked = no",out)
    def test_conditional(self):
        reg=self.code(0x41820008,self.xor,self.st,0x48000035,self.ret)
        out="\n".join(s.branch_info(reg,{4160:b"_execvp"},4096,4100,4104))
        self.assertIn("with vxor blocked = yes",out)
        self.assertIn("without following calls=yes",out)
        self.assertIn("_execvp site reachable with both sites blocked=no",out)
    def test_avoid(self):
        reg=self.code(0x4182000c,self.xor,self.st,0x48000035,self.ret)
        out="\n".join(s.branch_info(reg,{4160:b"_execl"},4096,4100,4104))
        self.assertIn("both sites blocked=yes",out)
    def test_back(self):
        reg=self.code(self.xor,self.st,self.ret,0x4bfffff5,self.ret)
        out="\n".join(s.branch_info(reg,{},4108,4096,4100))
        self.assertIn("linked 0x100c -> 0x1000",out)
    def test_loop(self):
        graph={}
        reg=self.code(0x41820008,0x4bfffffc,0x44000002,self.ret,self.ret)
        self.assertEqual(s.trace(reg,[4096],graph=graph),s.trace(reg,[4096]))
        path=s.route(s.paths_from(graph,4096),4112)
        self.assertEqual(path,[(4096,4104,"branch"),(4104,4112,"syscall")])
    def test_mismatch(self):
        self.assertRaises(s.Stop,s.branch_info,self.code(self.xor,self.st,self.ret),{},4096,4096,4104)
        self.assertRaises(s.Stop,s.branch_info,self.code(self.xor,0x7c0001ce,self.ret),{},4096,4096,4100)
        self.assertRaises(s.Stop,s.route_report,dispatch_image())
    def test_exact_model(self):
        # Model the actual anchors and the reported entry/handler counts.
        words=[0]*((0x8f5c-0x24d8)//4+3500)
        def put(addr,w):words[(addr-0x24d8)//4]=w
        for addr in range(0x3b5c,0x3b5c+52*4,4):
            put(addr,0x60000000)
        for i in range(4):
            put(0x3b5c+i*4,0x48000001+0x11000-0x3b5c-i*4)
        put(0x3b5c+51*4,self.ret)
        put(0x8f5c,0x48000001|((0x3eb8-0x8f5c)&0x3fffffc))
        put(0x8f60,self.ret)
        put(0x3eb8,self.xor)
        for addr in range(0x3ebc,0x3ed4,4):put(addr,0x60000000)
        put(0x3ed4,self.st)
        put(0x3ed8,self.ret)
        reg=[("__text",0x24d8,s.words(*words))]
        with patch.object(s,"sections",return_value=(reg,[])),patch.object(s,"program_map",return_value=(0x24d8,{},(0x3b5c,0x8f5c))):
            out="\n".join(s.route_report(None))
            self.assertIn("linked 0x8f5c -> 0x3eb8",out)
            self.assertIn("00003ed4 7c00e1ce",out)
SESSION_WORDS=[(36700, 2080899750), (36704, 3208773608), (36708, 1010827265), (36712, 1067450369), (36716, 2088639352), (36720, 2204288444), (36724, 2090804088), (36728, 998244352), (36732, 2415984648), (36736, 2485256048), (36740, 1002290944), (36744, 994050048), (36748, 1207959584), (36752, 797114451), (36756, 1100873748), (36760, 797114483), (36764, 1084096528), (36768, 994050049), (36772, 1207959560), (36776, 2207973376), (36780, 2143548280), (36784, 2145713016), (36788, 2141580152), (36792, 1207961273), (36796, 797179903), (36800, 1084162000), (36804, 1010827265), (36808, 1025507329), (36812, 798752768), (36816, 939524097), (36820, 2151859656), (36824, 2166998496), (36828, 2416050176), (36832, 2416508928), (36836, 1084096560), (36840, 1010827265), (36844, 2151859684), (36848, 2208432128), (36852, 1207961245), (36856, 1015021569), (36860, 2087000952), (36864, 948223748), (36868, 2141449080), (36872, 1207961033), (36876, 945815553), (36880, 1207959980), (36884, 1015021569), (36888, 2139349880), (36892, 948223792), (36896, 1207962273), (36900, 797114368), (36904, 1084096532), (36908, 2135151480), (36912, 1275064309), (36916, 945815552), (36920, 1207959940), (36924, 1025507329), (36928, 1029701633), (36932, 2474704960), (36936, 1069547521), (36940, 1010827265), (36944, 939524096), (36948, 959028320), (36952, 963362616)]
class Session(unittest.TestCase):
    def setUp(self):
        self.mem=bytearray(0x9400)
        for off,value in SESSION_WORDS:
            struct.pack_into(">I",self.mem,off,value)
        self.stubs={0x9670:b"_getopt$UNIX2003",0x9ac0:b"_strcasecmp"}
        self.strings=[(0xbf00,b"S:s\0"),(0xbf30,b"System\0")]
    def reg(self):
        return [("__text",0,bytes(self.mem))]
    def decode(self):
        return s.dispatch216(self.reg(),self.strings,self.stubs)
    def test_selected(self):
        self.assertEqual(self.decode()[0],0x8024)
        self.strings[1]=(0xbf30,b"sYsTeM\0")
        self.assertEqual(self.decode()[0],0x8024)
        self.strings[1]=(0xbf30,b"Aqua\0")
        self.assertEqual(self.decode()[0],0x903c)
    def test_arguments(self):
        for opts in [b"s:S:\0",b"fast\0",b"S::s\0"]:
            self.strings[0]=(0xbf00,opts)
            self.assertIsNone(self.decode()[0])
    def test_bad_constants(self):
        for raw in ([],[(4,b"no")],[(4,b"\0")],[(4,b"\x01\0")],[(4,b"x\0")]*2):
            self.assertRaises(s.Stop,s.literal_at,raw,4)
    def test_pin_change(self):
        for addr in (0x8f68,0x8f94,0x8fa0,0x8fb8,0x901c,0x9028,0x9030):
            self.mem[addr]^=1
            self.assertRaises(s.Stop,self.decode)
            self.mem[addr]^=1
        self.stubs.pop(0x9ac0)
        self.assertRaises(s.Stop,self.decode)
    def test_distinct_paths(self):
        def put(pc,w):struct.pack_into(">I",self.mem,pc,w)
        def call(pc,dest):put(pc,0x48000001|((dest-pc)&0x3fffffc))
        put(0x8024,0x48000000|(0x8e90-0x8024))
        put(0x8e90,0x4e800020)
        put(0x903c,0x48000000|(0x91b8-0x903c))
        call(0x91b8,0x3e98)
        put(0x3e98,0x48000020)
        put(0x3eb8,0x100004c4)
        put(0x3ebc,0x48000018)
        put(0x3ed4,0x7c00e1ce)
        put(0x3ed8,0x4e800020)
        a="\n".join(s.session_graph(self.reg(),{},0x8024))
        b="\n".join(s.session_graph(self.reg(),{},0x903c))
        self.assertIn("0x8e90 reached",a)
        self.assertIn("0x3eb8 absent",a)
        self.assertIn("0x3ed4 reached. Requires prior passage through a vector site=yes",b)
        self.assertIn("0x8e90 absent",b)
    def test_full_report(self):
        def put(pc,w):struct.pack_into(">I",self.mem,pc,w)
        put(0x8024,0x48000000|(0x8cc8-0x8024))
        put(0x903c,0x48000000|(0x91b8-0x903c))
        for pc in (0x8cc8,0x91b8):put(pc,0x48000001|((0x3e98-pc)&0x3fffffc))
        def mock(blob,regions,out):
            out.extend(self.strings)
            return 0x24d8,self.stubs,(0x3b5c,0x8f5c)
        with patch.object(s,"sections",return_value=(self.reg(),[])),patch.object(s,"program_map",side_effect=mock):
            out="\n".join(s.session_report(None))
            self.assertIn("System matches=yes",out)
            self.assertIn("0x91b8 reached",out)
            self.assertIn("0x8cc8 reached",out)
    def test_program_strings(self):
        data=dispatch_image()
        strings=[]
        s.program_map(data,s.sections(data,2)[0],strings)
        self.assertIn(b"bootstrap\0",strings[0][1])
    def test_context_ends(self):
        regs=[("__text",0x91b0,bytes(range(32)))]
        out="\n".join(s.context_rows(regs,0x91b0,0x91d8))
        self.assertIn("1c1d1e1f",out)
        self.assertIn("000091d0  -------- --------",out)
        self.assertIn("First omitted 0x91d0, words omitted 2",out)
    def test_hole(self):
        regs=[("__text",4,b"ABCD"),("__textcoal",12,b"WXYZ")]
        self.assertIn("41424344 -------- 5758595a",s.context_rows(regs,4,16)[0])
    def test_strict_required_address(self):
        regs=[("__text",0x91b0,b"ABCDxy")]
        for pc in (0x91b1,0x91b4,0x91b8):
            with self.assertRaisesRegex(s.Stop,hex(pc)):
                s.instruction(regs,pc)
    def test_short_text_end(self):
        def put(pc,w):struct.pack_into(">I",self.mem,pc,w)
        put(0x8024,0x48000000|(0x8cc8-0x8024))
        put(0x903c,0x48000000|(0x91b8-0x903c))
        for pc in (0x8cc8,0x91b8):put(pc,0x48000001|((0x3e98-pc)&0x3fffffc))
        def mock(blob,regions,out):
            out.extend(self.strings)
            return 0x24d8,self.stubs,(0x3b5c,0x8f5c)
        for end in (0x91bc,0x91c0,0x91d0,0x91d4,0x91d8):
            regs=[("__text",0,bytes(self.mem[:end]))]
            with patch.object(s,"sections",return_value=(regs,[])),patch.object(s,"program_map",side_effect=mock):
                preview=[]
                lines=s.session_report(None,preview.append)
                self.assertEqual(lines,s.session_report(None))
                self.assertIn("System matches=yes","\n".join(preview))
                self.assertIn("0x91b8 reached","\n".join(lines))
                self.assertEqual("First omitted" in "\n".join(lines),end<0x91d8)
        with patch.object(s,"sections",return_value=([(str("__text"),0,bytes(self.mem[:0x91b8]))],[])),patch.object(s,"program_map",side_effect=mock):
            preview=[]
            with self.assertRaisesRegex(s.Stop,"0x91b8"):
                s.session_report(None,preview.append)
            self.assertIn("System matches=yes","\n".join(preview))

class Console(unittest.TestCase):
    # Stand-in programs emit traces, without starting the real loader.
    def test_recovery_errors(self):
        for fault,stage in [("no_copy",387),("exec_copy",387),("link_copy",387),("marker",388),("trial",388),("diffparent",389),("misswait",389)]:
            r=self.check(cmd="s390 c",fail=fault)
            self.assertEqual(r.returncode,2,r.stdout)
            self.assertIn("STOP at S%d"%stage,r.stdout)
            self.assertNotIn("S390 END",r.stdout)
        self.assertNotEqual(self.check(cmd="s390 c",ROUTES="1 1 1 0 0\n").returncode,0)
    def test_recent(self):
        for cmd in ("s390 c","s390 check"):
            r=self.check(cmd=cmd,keys="")
            self.assertEqual(r.returncode,0,r.stdout)
            self.assertNotIn("PHOTO 1",r.stdout)
            self.assertIn("14/14 recent",r.stdout)
            self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),2)
            self.assertEqual(re.findall(r"^S(\d{3}) ",r.stdout,re.M).count("257"),0)
            self.assertEqual([x for x in re.findall(r"^S(\d{3}) ",r.stdout,re.M) if x!="390"],
                "357 358 359 367 368 369 377 378 379 387 388 389".split())
            self.assertNotIn("S390 B direct",r.stdout)
            self.assertNotIn("All 56",r.stdout)
        r=self.check(cmd="s390 c && s390 r",keys="")
        self.assertEqual(r.stdout.count("14/14 recent"),2,r.stdout)
        self.assertEqual(r.returncode,0)
    def test_call_status(self):
        for low in (0,4,8,12):
            r=self.check(cmd="s390 c",keys="",CALL_RC=str(80+low))
            self.assertEqual(r.returncode,0,r.stdout)
            self.assertIn("S377 call frame=2272 SP mod 16=%s shadow slot=2200 OK"%low,r.stdout)
        for fail in ("nocall","callnoise","noroute"):
            self.assertNotEqual(self.check(cmd="s390 c",fail=fail).returncode,0)
        for rc in (0,16,44,60,76,81,95,132):
            r=self.check(cmd="s390 c",CALL_RC=str(rc))
            self.assertIn("STOP. Call child status=%d"%rc,r.stdout)
            self.assertNotEqual(r.returncode,0)
            self.assertNotIn("14/14",r.stdout)
    def test_bad_route(self):
        for row in ("","1 0 2 0 0\n","1 1 0 0 0","1 1 0 0 0\nextra\n","0 0 0 0 -1\n","01 0 0 0 0\n","1 1 0 * 1\n"):
            r=self.check(cmd="s390 c",ROUTES=row)
            self.assertNotEqual(r.returncode,0,r.stdout)
            self.assertNotIn("S377 call",r.stdout)
    def test_lane_status(self):
        for low in (0,4,8,12):
            r=self.check(cmd="s390 c",keys="",LANE_RC=str(80+low))
            self.assertEqual(r.returncode,0,r.stdout)
            self.assertIn("S368 scalar +%s..%s and +80..83 OK. Gap=%s bytes"%(64-low,79-low,low),r.stdout)
        for fail in ("lanenoise","lanemissing"):
            self.assertNotEqual(self.check(cmd="s390 c",fail=fail).returncode,0)
        for rc in (0,16,44,60,76,81,95,132):
            r=self.check(cmd="s390 c",LANE_RC=str(rc))
            self.assertNotEqual(r.returncode,0)
            self.assertNotIn("14/14",r.stdout)
    def test_entry_offsets(self):
        for low in (0,4,8,12):
            r=self.check(cmd="s390 full",STACK_RC=str(80+low))
            self.assertEqual(r.returncode,0,r.stdout)
            self.assertIn("SP mod 16=%d. S350 alignment gate would %s."%(low,"stop" if low else "pass"),r.stdout)
            self.assertIn("All 56",r.stdout)
    def test_stack_exits(self):
        for rc,detail in [(17,"not word aligned"),(44,"original frame"),(52,"aligned frame"),(76,"rounded stores"),(81,"unexpected output"),(104,"second frame"),(139,"unexpected child")]:
            r=self.check(cmd="s390 full",STACK_RC=str(rc))
            self.assertNotEqual(r.returncode,0)
            self.assertIn(detail,r.stdout)
            self.assertNotIn("All 56",r.stdout)
    def test_pair_console(self):
        for low in (0,4,8,12):
            r=self.check(cmd="s390 c",PAIR_RC=str(80+low),STACK_RC="84",keys="")
            self.assertEqual(r.returncode,0,r.stdout)
            self.assertIn("S358 rounded +%d..%d and +80..83 OK. Gap=%d bytes"%(64-low,79-low,low),r.stdout)
            self.assertIn("14/14",r.stdout)
    def test_pair_reject(self):
        for rc in (17,44,60,76,81,139):
            r=self.check(cmd="s390 c",PAIR_RC=str(rc),keys="")
            self.assertNotEqual(r.returncode,0)
            self.assertIn("STOP. Pair status=%d"%rc,r.stdout)
            self.assertNotIn("14/14",r.stdout)
        for fail in ("pairnoise","pairmissing"):
            self.assertNotEqual(self.check(cmd="s390 c",fail=fail).returncode,0)
    def test_full_stops(self):
        for fault in ("noise","childstatus"):
            self.assertNotEqual(self.check(fail=fault).returncode,0)
    def test_recent_stops(self):
        for opts in [dict(fail="pairnoise"),dict(fail="nochild"),dict(fail="missingpair"),
                     dict(NOMARK="file"),dict(REF="9L31"),dict(mount=MOUNTS.replace("read-only","rw"))]:
            r=self.check(cmd="s390 c",**opts)
            self.assertNotEqual(r.returncode,0)
            self.assertNotIn("14/14",r.stdout)
    def test_stack_data(self):
        good='S390 PAIR YY 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 380000003ec000013b8100407c7b1b78900100507c9f2378'
        for bad in [good.replace("YY","XY"),good.replace("9421f720","9421f721"),
                    good.replace("90010050","90010054"),good.replace("3b810040","3b810048")]:
            self.assertRaises(s.Stop,s.stack_data,[bad])
            r=self.check(cmd="s390 c",PAIR=s.pair_data([bad]).decode())
            self.assertNotEqual(r.returncode,0)
            self.assertNotIn("14/14",r.stdout)
    def test_recent_rows(self):
        run=subprocess.run
        def inspect(args,**kw):
            args[-1]=args[-1].replace("    phase=SUMMARY", "    printf 'last=%s\\n' \"$((used+1))\"; phase=SUMMARY")
            return run(args,**kw)
        with patch.object(subprocess,"run",inspect):
            r=self.check(cmd="s390 c",keys="")
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertLessEqual(int(re.search(r'last=(\d+)',r.stdout).group(1)),46)
    def test_scalar_buffers(self):
        good=s.pair_data(['S390 PAIR YY 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 380000003ec000013b8100407c7b1b78900100507c9f2378']).decode()
        result=self.check(PAIR=good)
        self.assertEqual(result.returncode,0,result.stdout)
        for line in ["S327 model offsets 16-31","S328 model offsets 32-47",
                     "S329 model boundary 31/32","S390 G4 blr=1 mtVR=1 bypass=0"]:
            self.assertIn(line,result.stdout)
        for bad in ["",good[:-1],good+"extra",good.replace("YY","?Y"),
                    good.replace("7c08",";000",1),good.replace("0102","0103",1),
                    good.replace("2122","0000",1),good[:-3]+"01\n"]:
            r=self.check(PAIR=bad)
            self.assertNotEqual(r.returncode,0)
            self.assertIn("STOP. Check stack model",r.stdout)
            self.assertNotIn("All 38",r.stdout)
        self.assertNotEqual(self.check(fail="missingpair").returncode,0)
    def check(self,cmd="s390 full",mount=MOUNTS,pid=True,fail="",keys="\n"*10,**env):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text().replace("DYLD_","FAKE_")
            src=src.replace("[ -L /bin ]","[ -L "+tmp+"/bin ]")
            src=src.replace("HOME=/dev HISTFILE","HOME="+tmp+" HISTFILE")
            traces=["dyld: loaded: /bin/bash"]+["dyld: loaded: /SaharaCompat07/patched/"+n for n in ("libiconv.2.dylib","libncurses.5.4.dylib","libgcc_s.1.dylib","libSystem.B.dylib","libmathCommon.A.dylib")]
            if fail=="shelllib":traces.pop()
            src=src.replace("(exec -a","("+"".join("echo '"+x+"'; " for x in traces)+"exec -a")
            # Simulate the second dyld startup independently of the first.
            import shlex
            if fail!="image2":
                trace2="\n".join(traces)+"\n"
                src=src.replace('    _s390_child\n}', '    body+='+shlex.quote("printf '%s' "+shlex.quote(trace2)+"\n")+'\n    _s390_child\n}')
                if fail!="feed2":
                    cmd2="exec -a -sh /bin/bash --noprofile --norc"
                    src=src.replace("'"+cmd2+"'",shlex.quote("printf '%s' "+shlex.quote(trace2)+"\n"+cmd2))
            if fail=="diffparent":src=src.replace('parent=$gate_ppid','parent=1')
            if fail=="repeatkid":src=src.replace('first=$gate_pid','first=7').replace('= "$gate_ppid" ] &&', '= "$gate_ppid" ] &&').replace('    [ "$parent" = "$gate_ppid" ]','    gate_pid=7\n    [ "$parent" = "$gate_ppid" ]')
            if fail=="bogusdecision":src=src.replace("printf 'S390 DECISION resume","printf 'S390 DECISION limit")
            if fail=="extraattempt":src=src.replace("printf 'S390 SECOND","printf 'S390 SECOND\\nS390 SECOND")
            if fail=="misswait":src=src.replace("shared_rc=$rc", "shared_rc=0")
            if fail=="relaypid":src=src.replace("export S390_PARENT=$$","export S390_PARENT=0")
            if fail=="relayline":src=src.replace('fixed input" ] || exit 90','bad input" ] || exit 90')
            if fail=="relayfile":src=src.replace("297) ending='/s193/file", "297) ending='exit 41; /s193/file")
            if fail=="relayusage":src=src.replace("298) ending='/s214/launchctl bootstrap -s","298) ending='/s214/launchctl help")
            if fail=="relayresume":src=src.replace('exit 89\nprintf "\\nS390 RESUME pid=%s','exit 89\nprintf "\\nS390 RESUME pid=9%s')
            if fail=="relayhelp":src=src.replace("/s214/launchctl help </dev/null' ;;\n        287)", "exit 0' ;;\n        287)")
            if fail=="tag":src=src.replace('export S390_TAG=$$', 'export S390_TAG=0')
            if fail=="workdir":src=src.replace('cd /s193 ||', 'cd / ||')
            if fail=="mask":src=src.replace('umask 077 ||', 'umask 022 ||')
            if fail=="line288":src=src.replace('S288 fixed input','S288 wrong')
            if fail=="line289":src=src.replace('S289 fixed input','S289 wrong')
            if fail=="argv287":src=src.replace('[ "$#" = 0 ] && [ "$0" = -sh ] && echo argv','false')
            if fail=="feedpid":src=src.replace('feed="${body/S390 input/S390 before}', 'feed="${body/S390 input pid=/S390 before pid=7}')
            if fail=="feedusage":src=src.replace("268) ending='/s214/launchctl bootstrap -s","268) ending='/s214/launchctl help")
            if fail=="feedhelp":src=src.replace("269) ending='/s214/launchctl help","269) ending='exit 0; /s214/launchctl help")
            if fail=="feedfile":src=src.replace("267) ending='/s193/file","267) ending='exit 41; /s193/file")
            if fail=="samepid":src=src.replace('body=${body/S390 input/S390 before}',r'body=${body/S390 input pid=/S390 before pid=7}')
            if fail=="sameparent":src=src.replace('    _s390_child\n}',r'    body=${body/ppid=/ppid=7}'+'\n    _s390_child\n}')
            if fail=="swapusage":src=src.replace("258) payload='/s214/launchctl bootstrap -s", "258) payload='/s214/launchctl help")
            if fail=="swaphelp":src=src.replace("259) payload='/s214/launchctl help", "259) payload='exit 0; /s214/launchctl help")
            if fail=="gatepid":src=src.replace("gate_pid=$shell_pid","gate_pid=99")
            if fail=="gatewait":src=src.replace("gate_rc=$observed_wait","gate_rc=42")
            if fail=="gatecontrol":src=src.replace('if result=$(_s390_env || exit 2; "$target" </dev/null','if result=$(exit 41; "$target" </dev/null')
            if fail=="gateretry":src=src.replace('if [ "$1" = 308 ]; then code=269;', 'if false; then code=269;')
            if fail=="swaptrap":src=src.replace('S257 replaced\\n','S257 replaced\\nS390 EOF extra\\n')
            (root/"s390").mkdir()
            (root/"s351").mkdir()
            src=src.replace("/s351",tmp+"/s351")
            (root/"s360").mkdir()
            src=src.replace("/s360",tmp+"/s360")
            (root/"s370").mkdir()
            src=src.replace("/s370",tmp+"/s370")
            if fail!="noroute":
                (root/"s390/route.txt").write_text(env.pop("ROUTES","1 1 0 0 0\n"))
            (root/"s380").mkdir()
            src=src.replace("/s380",tmp+"/s380").replace("dir=/sbin","dir="+tmp+"/sbin").replace("/s400",tmp+"/s400")
            (root/"sbin").mkdir()
            for f in ("launchd","launchd.original"):
                path=root/"sbin"/f
                path.write_bytes(b"supervisor")
                path.chmod(0o755)
            backup=root/"s390/supervisor.bin"
            backup.write_bytes(b"supervisor")
            backup.chmod(0o644)
            if fail=="no_copy":backup.unlink()
            if fail=="exec_copy":backup.chmod(0o755)
            if fail=="link_copy":
                backup.unlink()
                backup.symlink_to(root/"sbin/launchd")
            if fail=="marker":(root/"sbin/launchd.s400").touch()
            if fail=="trial":(root/"s400").symlink_to("missing")
            child=root/"s380/stack"
            if fail!="nocall":
                child.write_text("#!/bin/bash\nprintf '%s' '"+s.CALL_TEXT.decode()+("extra" if fail=="callnoise" else "")+"'\nexit "+env.pop("CALL_RC","92")+"\n")
                child.chmod(0o755)
            child=root/"s370/stack"
            if fail!="lanemissing":
                child.write_text("#!/bin/bash\nprintf '%s' '"+s.LANE_TEXT.decode()+("extra" if fail=="lanenoise" else "")+"'\nexit "+env.pop("LANE_RC","92")+"\n")
                child.chmod(0o755)
            child=root/"s360/stack"
            if fail!="pairmissing":
                child.write_text("#!/bin/bash\nprintf '%s' '"+s.FRAME_TEXT.decode()+("extra" if fail=="pairnoise" else "")+"'\nexit "+env.pop("PAIR_RC","92")+"\n")
                child.chmod(0o755)
            child=root/"s351/stack"
            if fail!="nochild":
                child.write_text("#!/bin/bash\nprintf '%s' '"+s.STACK_TEXT.decode()+("extra" if fail=="noise" else "")+"'\nexit "+("48" if fail=="childstatus" else env.pop("STACK_RC","92"))+"\n")
                child.chmod(0o755)

            data=env.pop("MAP","8154 1 Y Y Y\nexecl sh login nil Y\nY\nNNY\n")
            if fail!="map":(root/"s390/map.txt").write_text(data)
            if fail!="missingpair":
                (root/"s390/pair.txt").write_text(env.pop("PAIR",s.pair_data(['S390 PAIR YY 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 380000003ec000013b8100407c7b1b78900100507c9f2378']).decode()))
            src=src.replace("/s390",tmp+"/s390")
            if fail=="childname":src=src.replace("exec -a -sh","exec -a sh")
            if fail=="eof":src=src.replace('S390 EOF pid=%s','BAD pid=%s')
            if fail=="eofpid":src=src.replace('S390 EOF pid=%s','S390 EOF pid=9%s')
            if fail=="eofrc":src=src.replace('S390 EOF pid=%s rc=%s','S390 EOF pid=%s rc=9%s')
            if fail=="eofdup":src=src.replace('S390 EOF pid=%s','S390 EOF extra\\nS390 EOF pid=%s')
            if fail=="midpid":src=src.replace("RESUME pid=%s","RESUME pid=9%s")
            if fail=="midrc":src=src.replace("RESUME pid=%s rc=%s","RESUME pid=%s rc=0%s")
            if fail=="nodiv":src=src.replace("RESUME pid=%s","RESUMED pid=%s")
            if fail=="doublemid":src=src.replace("RESUME pid=%s","RESUME duplicate\\nS390 RESUME pid=%s")
            if fail=="partpid":src=src.replace('PART %s pid=%s','PART %s pid=9%s')
            if fail=="partstatus":src=src.replace('PART %s pid=%s rc=%s','PART %s pid=%s rc=9%s')
            if fail=="partdup":src=src.replace('PART %s pid=',r'PART duplicate\nS390 PART %s pid=')
            if fail=="parttail":src=src.replace('done\n\'"$finish"', 'done\necho stray\n\'"$finish"')
            if fail=="last":src=src.replace("H) /s214/launchctl", 'H) if [ "$previous" = H ]; then export SKIP=libSystem.B.dylib WHICH=launchctl; fi; previous=H; /s214/launchctl')
            if fail=="partorder":src=src.replace('PART %s pid=%s rc=%s\\n" "$action"','PART %s pid=%s rc=%s\\n" "U"')
            if fail=="override":src=src.replace("finish='exit 0'","finish='exit 1'")
            if fail=="wronghelp":src=src.replace('H) /s214/launchctl help','H) /s214/launchctl bootstrap -s')
            if fail=="skipusage":src=src.replace('U) /s214/launchctl bootstrap -s', 'U) false')
            if fail=="badR1":src=src.replace("237) ending='/s214/launchctl help", "237) ending='/s214/launchctl bootstrap -s")
            if fail=="badR2":src=src.replace("if [ \"$1\" != 239 ]; then ending=", "if false; then ending=")
            if fail=="third":src=src.replace("    # Hard cap", '    if [ "$1" = 239 ]; then _s390_child; fi\n    # Hard cap')
            if fail=="skipped":src=src.replace("    label=R2", "    return 0\n    label=R2")
            if fail=="bridge17":src=src.replace("S247 code 17","S247 code 19")
            if fail=="bridge255":src=src.replace("exit 255'","exit 254'")
            if fail=="bridge41":src=src.replace("249) ending='/s193/file","249) ending='exit 41; /s193/file")
            if fail=="duplicatebridge":src=src.replace("printf 'S390 BRIDGE",r"printf 'S390 BRIDGE\nS390 BRIDGE")
            if fail=="duplicateretry":src=src.replace("printf 'S390 RETRY",r"printf 'S390 RETRY\nS390 RETRY")
            if fail=="bridgehelp":src=src.replace("\n    ending='/s214/launchctl help","\n    ending='/s214/launchctl bootstrap -s")
            if fail=="marker":src=src.replace('printf "S390 input','printf "missing')
            if fail=="wrongpid":src=src.replace('"$$" "$PPID"','"7$$" "$PPID"')
            if fail=="wrongpp":src=src.replace("D) ending='", "D) body=${body/\\$PPID/1}; ending='")
            if fail=="double":src=src.replace('printf "S390 input','printf "S390 input duplicate\\n"\nprintf "S390 input')
            if fail=="footer":src=src.replace("printf '\\nS390 WAIT","printf '\\nBAD WAIT")
            if fail=="childrc":src=src.replace("if wait \"$pid\"; then rc=0; else rc=$?; fi","wait \"$pid\"; rc=0")
            if fail=="helpchild":src=src.replace("if wait \"$pid\"; then rc=0; else rc=$?; fi","wait \"$pid\"; rc=1")
            if fail=="missinglib":src=src.replace("/s214/launchctl bootstrap -s", "export WHICH=launchctl SKIP=libSystem.B.dylib; /s214/launchctl bootstrap -s")
            if fail=="helpicu":src=src.replace("/s214/launchctl help", "export WRONG=launchctl; /s214/launchctl help")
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
if [ "$nm" = launchctl ] && [ -e "$HOME/second" ] && [ "$1" = "$DROP_FOR" ]; then
    WHICH=launchctl; SKIP=libSystem.B.dylib
fi
if [ "$nm" = launchctl ] && [ "$1" = "$DOUBLE_FOR" ]; then trace "$0"; fi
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
        if [ "$1" = bootstrap ]; then
            [ "$#" = 2 ] && [ "$2" = -s ] || exit 44
            if [ -e "$HOME/second" ]; then probe=D
            elif [ -e "$HOME/first" ]; then probe=C; touch "$HOME/second"
            else probe=B; touch "$HOME/first"; fi
            printf 'bootstrap_parent() 268435459\n' >&2
            if [ "$probe" = "$BREAK_AT" ]; then
                printf '%s\n' "$BAD_MESSAGE" >&2
                exit "${BAD_STATUS:-1}"
            fi
            printf 'usage: launchctl bootstrap [-s] -S <session-type>\n' >&2
            exit 1
        fi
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
                env=e,input=keys,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,timeout=5)
            self.assertIn("kept="+e["FAKE_LIBRARY_PATH"]+",parent,1",r.stdout,r.stdout)
            return r
    def test_ok(self):
        r=self.check()
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),2)
        self.assertEqual(r.stdout.count("help status=0 commands=yes paths=yes"),1)
        self.assertIn("S390 C bootstrap usage status=1 paths=yes",r.stdout)
        self.assertIn("S390 B bootstrap usage status=1 paths=yes",r.stdout)
        records=re.findall(r"S390 ([CD]) -sh pid=(\d+) ppid=(\d+) eof=(\d+) wait=\4 paths=yes",r.stdout)
        self.assertEqual([(a,d) for a,b,c,d in records],[("C","1"),("D","0")])
        self.assertNotEqual(records[0][1],records[1][1])
        self.assertEqual(records[0][2],records[1][2])
        self.assertLess(r.stdout.index("S390 C -sh"),r.stdout.index("S390 D -sh"))
        self.assertEqual(r.stdout.count("usage: launchctl bootstrap [-s] -S <session-type>"),3)
        self.assertIn("S390 D resumed pid="+records[1][1]+" status=1 paths=yes",r.stdout)
        self.assertIn("S390 END.",r.stdout)
    def test_control_stops(self):
        for prog in ("file","again"):
            r=self.check(NOMARK=prog)
            self.assertNotIn("S390 END.",r.stdout)
            self.assertNotEqual(r.returncode,0)
            if prog=="file":self.assertNotIn("S390 B /",r.stdout)
    def test_help_stops(self):
        for args in (dict(HELP_RC="1"),dict(NOMARK="launchctl"),dict(EXTRA="launchctl"),
                     dict(WRONG="launchctl"),dict(WHICH="launchctl",SKIP="Security"),
                     dict(BAD="launchctl",OUTPUT="dyld: incompatible cpu-subtype",RC="133")):
            r=self.check(**args)
            self.assertIn("STOP at "+("D" if "HELP_RC" in args or "NOMARK" in args else "B"),r.stdout)
            self.assertNotIn("S390 A2",r.stdout)
            self.assertNotEqual(r.returncode,0)
    def test_fail_closed(self):
        for kw in (dict(REF="9L31"),dict(fail="link"),dict(fail="launchctl"),dict(fail="symlink"),
                   dict(fail="empty"),dict(mount=MOUNTS.replace("read-only","rw")),dict(pid=False),
                   dict(FAKE_INSERT_LIBRARIES="yes"),dict(FAKE_IMAGE_SUFFIX="x"),dict(MRC="1"),
                   dict(cmd="s390 bootstrap"),dict(cmd="s390 c extra")):
            r=self.check(**kw)
            self.assertNotEqual(r.returncode,0,r.stdout)
            self.assertNotIn("S390 A /",r.stdout)
    def test_fault(self):
        r=self.check(BAD="launchctl",RC="132",OUTPUT="Fault PC (SRR0): 0x1000")
        for text in ("status=132","Fault PC","STOP at B","TEXT libicucore"):
            self.assertIn(text,r.stdout)

    def test_usage_stops(self):
        good="usage: launchctl bootstrap [-s] -S <session-type>"
        for label in ("B","C","D"):
            for msg,code in (("",1),("usage: launchctl <subcommand>",1),
                             ("bootstrap_parent() 268435459",1),("usage: launchctl bootstrap -S type",1),(good+"\n"+good,1),
                             (good,0),(good,132),(good,2)):
                r=self.check(BREAK_AT=label,BAD_MESSAGE=msg,BAD_STATUS=str(code))
                self.assertNotEqual(r.returncode,0,r.stdout)
                self.assertIn("STOP at "+label,r.stdout)
                self.assertNotIn("S390 A2",r.stdout)
                if label=="C":self.assertNotIn("S390 D ",r.stdout)
    def test_child_stops(self):
        for how in ("shelllib","childname","marker","eof","eofpid","eofrc","eofdup","double","wrongpid","wrongpp","footer","childrc","helpchild","missinglib","helpicu"):
            r=self.check(fail=how)
            self.assertNotEqual(r.returncode,0,r.stdout)
            letter="D" if how in ("helpchild","helpicu","wrongpp") else "C"
            self.assertIn("STOP at "+letter,r.stdout)
            self.assertNotIn("S390 A2",r.stdout)
            if letter=="C":self.assertNotIn("S390 D wait",r.stdout)
    def test_eof_contract(self):
        raw=(HERE/"c.sh").read_text()
        self.assertNotIn("exec /s214/launchctl",raw)
        self.assertIn(r'trap "s390_done \$?" 0',raw)
        self.assertIn("printf '%s\\n' \"$body$ending\" | (exec -a -sh",raw)
        self.assertEqual(raw.count(' --norc -c'),2)
    def test_midpoint(self):
        for fail in ("midpid","midrc","nodiv","doublemid"):
            r=self.check(fail=fail)
            self.assertIn("STOP at D",r.stdout,r.stdout)
            self.assertNotIn("S390 END.",r.stdout)
    def test_independent_traces(self):
        for cmd in ("bootstrap","help"):
            r=self.check(DROP_FOR=cmd)
            self.assertIn("STOP at D",r.stdout,r.stdout)
            self.assertNotIn("S390 END.",r.stdout)
    def test_duplicate_executable(self):
        for cmd,letter in (("bootstrap","B"),("help","D")):
            r=self.check(DOUBLE_FOR=cmd)
            self.assertIn("STOP at "+letter,r.stdout,r.stdout)
            self.assertIn("duplicate executable",r.stdout)
    def test_wait_contract(self):
        raw=(HERE/"c.sh").read_text()
        self.assertEqual(raw.count('if wait "$pid"'),1)
        self.assertIn('pid=$!',raw)
        self.assertNotIn('helper returned',raw)
        self.assertEqual(raw.count("ending='/s214/launchctl "),10)
    def test_wait_records(self):
        raw=(HERE/"c.sh").read_text()
        trace=''.join("dyld: loaded: "+p+"\n" for p in ['/bin/bash']+
            ['/SaharaCompat07/patched/'+x for x in ('libiconv.2.dylib','libncurses.5.4.dylib','libgcc_s.1.dylib','libSystem.B.dylib','libmathCommon.A.dylib')])
        for pid,pp,code,ok in [('15','10','0',True),('14','10','0',False),('15','11','0',False),('15','10','1',False),('15','15','0',False)]:
            data=trace+'S390 input pid='+pid+' ppid='+pp+'\nhelper\nS390 EOF pid='+pid+' rc=0\n\nS390 WAIT D pid='+pid+' rc='+code
            r=subprocess.run(['/bin/bash','--noprofile','--norc','-c',raw+
                '\nfirst_pid=14; pair_ppid=10; label=D; rc=0; result=$1; _s390_checkshell','test',data],
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=3)
            self.assertEqual(r.returncode==0,ok,r.stdout)
    def test_commands(self):
        raw=(HERE/"c.sh").read_text()
        for bad in ("/bin/sh","/bin/launchctl","/sbin/launchd","/dev/console","/etc/profile"," -i "," System "):
            self.assertNotIn(bad,raw)
        self.assertEqual(raw.count(" -S "),1)
        self.assertIn("'usage: launchctl bootstrap [-s] -S <session-type>')",raw)
        self.assertEqual(raw.count("exec -a -sh /bin/bash --noprofile --norc"),4)
        self.assertEqual([x.strip() for x in raw.splitlines() if x.strip().startswith('"$target" ')],
                         ['"$target" '+x+'</dev/null 2>&1' for x in ("bootstrap -s ","")])
        self.assertEqual([x.strip() for x in raw.splitlines() if "ending='/s214/" in x][:2],
                         ["C) ending='/s214/launchctl bootstrap -s </dev/null' ;;",
                          "D) ending='/s214/launchctl bootstrap -s </dev/null"])
        self.assertEqual(raw.count("/s214/launchctl help </dev/null"),8)
        self.assertIn('[ "$status" = 1 ] || exit 78',raw)

    def test_batch_photo(self):
        r=self.check()
        self.assertEqual(r.returncode,0,r.stdout)
        found=re.findall(r"^S(22[789]) ([UH ]+) pid=(\d+) exit=(\d) wait=\4 paths=yes$",r.stdout,re.M)
        self.assertEqual([(a,b,d) for a,b,c,d in found],
                         [('227','H U','1'),('228','U','0'),('229','U H U H','0')])
        self.assertEqual(3,len(set(c for a,b,c,d in found)))
        self.assertIn('S390 END. All 56 matched.',r.stdout)
        self.assertLess(r.stdout.index('S229 U H U H'),r.stdout.index('S390 A2 /'))
    def test_part_corruption(self):
        for fail in ('partpid','partstatus','partdup','parttail','partorder'):
            r=self.check(fail=fail)
            self.assertIn('STOP at S227',r.stdout,fail+r.stdout)
            self.assertNotEqual(r.returncode,0)
            self.assertNotIn('S390 END.',r.stdout)
    def test_earliest_fault(self):
        for fail,number in (('override',228),('last',229),('wronghelp',227),('skipusage',227)):
            r=self.check(fail=fail)
            self.assertIn('STOP at S'+str(number),r.stdout,fail+r.stdout)
            self.assertNotIn('S390 A2 /',r.stdout)
            self.assertNotIn('S390 END.',r.stdout)
    def test_fixed_calls(self):
        src=(HERE/'c.sh').read_text()
        self.assertEqual(src.count('/s214/launchctl bootstrap -s </dev/null'),8)
        self.assertNotIn('eval ',src)
        self.assertNotIn('-S System',src)
        self.assertNotIn('launchctl load',src)

    def test_four_screens(self):
        r=self.check(keys='\n'*3)
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(r.stdout.count("S390 PHOTO "),3)
        p,q=r.stdout.split("S390 PHOTO ",1)
        self.assertIn("D launchctl help status=0",p)
        for check in ("PAGE 2","S237 help=0 children=1","S238 usage=1 help=0 children=2",
                      "S239 usage=1 usage=1 children=2","All 56 matched."):
            self.assertIn(check,q)
        self.assertNotIn("S227 H U pid=",p)
    def test_cancel_keeps_shell(self):
        for keys in ('','q\n','anything\n'):
            r=self.check(keys=keys)
            self.assertEqual(r.returncode,2,r.stdout)
            self.assertIn('Photo pause ended',r.stdout)
            self.assertNotIn("S227 H U pid=",r.stdout)
            self.assertNotIn('S390 END.',r.stdout)
    def test_replay(self):
        r=self.check(cmd='s390 full && s390 r && s390 r',keys='\n'*12)
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(r.stdout.count("replay finished"),2)
        self.assertEqual(r.stdout.count("All 56 matched."),3)
        ids=re.findall(r"S390 D resumed pid=(\d+) status=1",r.stdout)
        self.assertEqual(len(ids),3)
        self.assertEqual(len(set(ids)),1)
    def test_replay_empty(self):
        r=self.check(cmd='s390 r')
        self.assertEqual(r.returncode,2)
        self.assertIn("no previous output",r.stdout)
    def test_trace_pages(self):
        out='\n'.join('Fault PC test line %03d'%i for i in range(112))
        r=self.check(BAD="launchctl",RC="132",OUTPUT=out)
        self.assertIn("STOP at B",r.stdout)
        self.assertEqual(re.findall(r'^Fault PC test line (\d+)',r.stdout,re.M),['%03d'%i for i in range(112)])
        self.assertGreaterEqual(r.stdout.count("S390 PHOTO "),2)
        self.assertNotIn('S390 END.',r.stdout)
    def test_retry_mismatches(self):
        for key,stage in (('badR1',237),('badR2',238),('third',239),('skipped',238)):
            r=self.check(fail=key)
            self.assertIn('STOP at S%d'%stage,r.stdout,r.stdout)
            self.assertNotIn('S390 A2 /',r.stdout)
            self.assertNotIn('S390 END.',r.stdout)

    def test_exit_codes(self):
        r=self.check(keys="\n"*3)
        self.assertEqual(r.returncode,0,r.stdout)
        checks=re.findall(r'^S(24[789]) exit=(\d+) wait=\2 next help=0 two children OK$',r.stdout,re.M)
        self.assertEqual(checks,[('247','17'),('248','255'),('249','41')])
        self.assertLess(r.stdout.index("S249 exit="),r.stdout.index("S390 A2 /"))
    def test_exit_mismatch(self):
        for key,stage in [('bridge17',247),('bridge255',248),('bridge41',249),
                          ('duplicateretry',238),('duplicatebridge',247),('bridgehelp',247)]:
            r=self.check(fail=key)
            self.assertIn("STOP at S%d"%stage,r.stdout,r.stdout)
            self.assertNotIn("S390 END.",r.stdout)
            self.assertEqual(r.returncode,2)
    def test_build_control_in_bridge(self):
        r=self.check(NOMARK="again")
        self.assertIn("STOP at S249",r.stdout,r.stdout)
        self.assertNotIn("S390 END.",r.stdout)

    def test_replacement(self):
        r=self.check(keys="\n"*3)
        self.assertEqual(r.returncode,0,r.stdout)
        p,q=r.stdout.split("S390 PHOTO ",1)
        self.assertIn("G4 model exec=8154 sites=1 scalar=Y zero=Y pair=Y",p)
        rows=re.findall(r'^S(25[789]) exec same pid=(\d+) ppid=(\d+) wait=(\d+) both shells OK$',p,re.M)
        self.assertEqual([(x[0],x[3]) for x in rows],[("257","17"),("258","1"),("259","0")])
        self.assertIn("All 56 matched.",q)
    def test_replacement_error(self):
        for key,stage in [('samepid',257),('sameparent',257),('image2',257),('swaptrap',257),
                          ('swapusage',258),('swaphelp',259)]:
            r=self.check(fail=key)
            self.assertIn("STOP at S%d"%stage,r.stdout,key+r.stdout)
            self.assertNotIn("S390 END.",r.stdout)
            self.assertEqual(r.returncode,2)
    def test_input_after_exec(self):
        r=self.check(keys="\n"*3,feed="exit 99")
        self.assertEqual(r.returncode,0,r.stdout)
        p,q=r.stdout.split("S390 PHOTO ",1)
        self.assertIn("G4 api=execl r3=sh r4=login r5=nil ret=Y",p)
        self.assertEqual(re.findall(r'^S(26[789]) exec same pid=\d+ ppid=\d+ wait=(\d+) both shells OK$',q,re.M),
                         [("267","41"),("268","1"),("269","0")])
    def test_inheritance(self):
        r=self.check(keys="\n"*3)
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(re.findall(r'^S(27[789]) exec same pid=\d+ ppid=\d+ wait=0 both shells OK$',r.stdout,re.M),['277','278','279'])
        self.assertEqual(re.findall(r'^S(28[789]) exec same pid=\d+ ppid=\d+ wait=0 both shells OK$',r.stdout,re.M),['287','288','289'])
    def test_wrong_inheritance(self):
        for mode,n in [('tag',277),('workdir',278),('mask',279),('argv287',287),('line288',288),('line289',289)]:
            r=self.check(fail=mode)
            self.assertIn("STOP at S%d"%n,r.stdout,r.stdout)
            self.assertNotIn("S390 END",r.stdout)
    def test_feed_errors(self):
        for mode,stage in [('feedpid',277),('feed2',277),('feedfile',267),('feedusage',268),('feedhelp',269)]:
            r=self.check(fail=mode)
            self.assertIn("STOP at S%d"%stage,r.stdout,r.stdout)
            self.assertNotIn("S390 END.",r.stdout)
    def test_detail_errors(self):
        for suffix in ("","X X X X X","bad sh login nil Y\n","execl sh bash $(id) Y\n","X X X X Y\njunk","X X X X X\n\n"):
            r=self.check(MAP="8154 1 Y Y Y\n"+suffix+"X\n")
            self.assertIn("STOP. Check G4 map.",r.stdout)
    def test_map_validation(self):
        for bad in ("", "0 0 X X X", "0 0 X X X\n\n", "0 0 X X X\njunk", "0 0 X X Q\n",
                    "$(false) 0 Y Y Y\n","0 f X X X\n","0000000000 0 X X X\n"):
            r=self.check(MAP=bad)
            self.assertIn("STOP. Check G4 map.",r.stdout)
            self.assertNotIn("S390 A /",r.stdout)
        self.assertEqual(self.check(fail="map").returncode,2)
        self.assertEqual(self.check(MAP="0 0 X X X\nX X X X X\nX\nXXX\n").returncode,0)
    def test_relay(self):
        r=self.check(keys="\n"*3,MAP="8e90 1 Y Y Y\nexecl sh login nil N\nY\nYYN\n")
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertIn("ret=N chain=Y",r.stdout)
        rows=re.findall(r'^S(29[789]) exec same pid=\d+ ppid=\d+ wait=(\d+) both shells OK$',r.stdout,re.M)
        self.assertEqual(rows,[('297','41'),('298','1'),('299','0')])
        self.assertLess(r.stdout.index("S299 exec"),r.stdout.index("S390 A2 /"))
    def test_relay_fails_closed(self):
        for fail,n in [('relaypid',297),('relayline',297),('relayfile',297),
                       ('relayusage',298),('relayresume',299),('relayhelp',299)]:
            r=self.check(fail=fail)
            self.assertIn('STOP at S%d'%n,r.stdout,fail+r.stdout)
            self.assertNotIn('S390 END.',r.stdout)
    def test_chain_field(self):
        for last in ("","Y","Z\n","Y\nY\n","Y\nextra"):
            r=self.check(MAP="8e90 1 Y Y Y\nexecl sh login nil N\n"+last)
            self.assertIn("STOP. Check G4 map.",r.stdout)
    def test_gates(self):
        r=self.check(keys="\n\n\n")
        self.assertEqual(r.returncode,0,r.stdout)
        p,q,last=r.stdout.split("S390 PHOTO ",2)
        self.assertNotIn("gate OK",p+q)
        self.assertEqual(last.count("gate OK"),3)
        for line in ("307 waits=0 shells=1 control=41","308 waits=1,0 shells=2 control=41",
                     "309 waits=1,1 shells=2 control=skip"):
            self.assertIn("S"+line+" gate OK",last)
        self.assertIn("S390 A2 status=41",last)
    def test_second_stop(self):
        for answer in ("\nq\n","\n"):
            r=self.check(keys=answer)
            self.assertEqual(r.returncode,2)
            self.assertIn("S390 PHOTO 2",r.stdout)
            self.assertNotIn("gate OK",r.stdout)
            self.assertNotIn("S390 END.",r.stdout)
    def test_gate_errors(self):
        for fail in ("gatepid","gatewait","gatecontrol","gateretry"):
            r=self.check(fail=fail)
            self.assertEqual(r.returncode,2,(fail,r.stdout))
            self.assertIn("STOP at S30",r.stdout)
            self.assertNotIn("S390 END.",r.stdout)
    def test_parent(self):
        r=self.check(keys="\n\n\n")
        self.assertEqual(r.returncode,0,r.stdout)
        out=r.stdout.split("S390 PHOTO 2")[1]
        rows=re.findall(r"^S(31[789]) ppid=(\d+) kids=(\d+),(\d+) waits=([\d,]+) (\w+) OK$",out,re.M)
        self.assertEqual([(x[0],x[4],x[5]) for x in rows],
                         [("317","1,0","resume"),("318","41,0","resume"),("319","1,41","limit")])
        for x in rows:self.assertEqual(len(set(x[1:4])),3)
        self.assertIn("S390 A2 status=41",out)
    def test_parent_damage(self):
        for mode in ("diffparent","repeatkid","bogusdecision","extraattempt","misswait"):
            r=self.check(fail=mode)
            self.assertIn("STOP at S317",r.stdout,mode+r.stdout)
            self.assertNotIn("S390 END.",r.stdout)
            self.assertEqual(r.returncode,2)
    def test_bad_path_field(self):
        for field in ("","YNX\n","YNY","XX\n","NNY\nY\n","XXX\njunk","$(id)\n"):
            r=self.check(MAP="8154 1 Y Y Y\nexecl sh login nil Y\nY\n"+field)
            self.assertIn("STOP. Check G4 map.",r.stdout,field)
    def test_photo_row_budget(self):
        run=subprocess.run
        def inspect(args,**kw):
            args[-1]=args[-1].replace("printf 'S390 PHOTO ", "printf 'rows=%s\\n' \"$used\"; printf 'S390 PHOTO ").replace("    _s390_show 'S390 END.", "    printf 'last=%s\\n' \"$((used+1))\"; _s390_show 'S390 END.")
            return run(args,**kw)
        with patch.object(subprocess,"run",inspect):
            r=self.check(keys="\n"*3)
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertRegex(r.stdout,r'rows=45\nS390 PHOTO 1')
        self.assertRegex(r.stdout,r'rows=39\nS390 PHOTO 2')
        self.assertRegex(r.stdout,r'last=11\nS390 END')

class BridgeMap(unittest.TestCase):
    def setUp(self):
        self.regions=[("__text",0x8128,struct.pack(">3I",0x41820008,0x4e800421,0x48000001)),
                      ("__text2",0x8194,struct.pack(">I",0x48000b34)),
                      ("__text3",0x8cc8,struct.pack(">I",0x48000001))]
        self.stubs={0x10000:b"_execve",0x10020:b"_exec_other"}
        self.g={0x8128:[(0x812c,"next")],0x812c:[(0x8130,"next")],0x8130:[(0x10000,"call")],
                0x8194:[(0x8cc8,"branch")],0x8cc8:[(0x3e98,"call")]}
    def report(self):
        return "\n".join(s.shell_bridge(self.regions,self.stubs,self.g))
    def detail(self,words,extra=()):
        graph={}
        for i in range(len(words)):
            pc=0x8128+i*4
            graph[pc]=[(pc+4,"next")]
        end=0x8128+4*len(words)
        graph[end]=[(0x10000,"call")]
        regions=[("__text",0x8128,b"".join(struct.pack(">I",w) for w in words+[0x48000001]))]
        for pc,w,edges in extra:
            regions.append(("__text",pc,struct.pack(">I",w)))
            graph[pc]=edges
        return s.shell_bridge(regions,{0x10000:b"_execl$UNIX2003"},graph,[(0x18000,b"/bin/sh\0-sh\0/bin/bash\0")])
    def stub_call(self,load=0x80dd0000,known=True):
        words=[0x3f800001,0x3b9cb7d4,load,0x48000101,0x3c800001,0x38a00000,
               0x7f83e378,0x3884bed8,0x48000201]
        regions=[("__text",0x1000,struct.pack(">9I",*words))]
        graph={}
        stubs={0x1220:b"_execl"}
        if known:stubs[0x110c]=b"_fwrite"
        s.trace(regions,[0x1000],graph=graph)
        child=s.paths_from(graph,0x1000,skip_calls=True)
        literals=[(0xb7d4,b"/bin/sh\0"),(0xbed8,b"-sh\0")]
        return [s.exec_detail(regions,stubs,graph,literals,child,0x1020,flag)[-2]
                for flag in (False,True)]
    def test_saved_register(self):
        old,new=self.stub_call()
        self.assertEqual(old,"S390 DETAIL execl X login nil X")
        self.assertEqual(new,"S390 DETAIL execl sh login nil X")
    def test_clobber_and_unresolved(self):
        for old,new in (self.stub_call(0x839d0000),self.stub_call(known=False),
                        self.stub_call(0x7c000050),self.stub_call(0x84dc0000)):
            self.assertEqual(new,"S390 DETAIL execl X login nil X")
    def test_legacy_separation(self):
        rows=["S390 MAP 8e90 1 Y Y Y","S390 DETAIL execl sh login nil N"]
        self.assertRaises(s.Stop,s.previous_summary,rows)
        rows.append("S390 LEGACY execl X login nil N")
        self.assertIn(b"execl X",s.previous_summary(rows))
        self.assertIn(b"execl sh",s.summary390(rows))
        self.assertRaises(s.Stop,s.previous_summary,rows+rows[-1:])
    def test_chain_map(self):
        rows=["S390 MAP 8e90 1 Y Y Y","S390 DETAIL execl sh login nil N"]
        self.assertRaises(s.Stop,s.chain_map,rows)
        self.assertTrue(s.chain_map(rows+["S390 CHAIN Y"]).endswith(b"\nY\n"))
        self.assertRaises(s.Stop,s.chain_map,rows+["S390 CHAIN Y"]*2)
        self.assertRaises(s.Stop,s.chain_map,rows+["S390 CHAIN Z"])
        rows[1]="S390 DETAIL execl X login nil N"
        self.assertRaises(s.Stop,s.chain_map,rows+["S390 CHAIN Y"])
        self.assertTrue(s.chain_map(rows+["S390 CHAIN X"]).endswith(b"\nX\n"))
    def test_chain_edges(self):
        words=[0x60000000]*47
        words[0]=0x3f800001
        words[6]=0x3b9cb7d4
        words[-5:-1]=[0x3c800001,0x38a00000,0x7f83e378,0x3884bed8]
        stubs={0x9a00:b"_setenv",0x9610:b"_fwrite",0x9580:b"_fflush",0x9520:b"_execl"}
        for i,dest in [(1,0x9a00),(41,0x9580),(46,0x9520)]+[(j,0x9610) for j in (9,15,21,27,33,39)]:
            words[i]=0x48000001+(dest-0x8dd8-4*i)
        regions=[("__text",0x8dd8,struct.pack(">47I",*words))]
        literals=[(0xb7d4,b"/bin/sh\0"),(0xbed8,b"-sh\0")]
        graph={}
        s.trace(regions,[0x8dd8],graph=graph)
        child=s.paths_from(graph,0x8dd8,skip_calls=True)
        def tag():
            return s.shell_chain(regions,stubs,graph,literals,child,0x8e90)[-1]
        self.assertEqual(tag(),"S390 CHAIN Y")
        graph[0x8dd8].append((0x8e88,"branch"))
        self.assertEqual(tag(),"S390 CHAIN X")
        graph[0x8dd8].pop()
        literals[0]=(0xb7d4,b"/bin/shX\0")
        self.assertEqual(tag(),"S390 CHAIN X")
        literals[0]=(0xb7d4,b"/bin/sh\0")
        del stubs[0x9a00]
        self.assertEqual(tag(),"S390 CHAIN X")
    def test_literals(self):
        lines=self.detail([0x3c600002,0x38638000,0x38830008,0x38a00000])
        self.assertIn("S390 DETAIL execl sh login nil X",lines)
        self.assertIn("S390 DETAIL execl bash bash X X",self.detail([0x3c600001,0x6063800c,0x7c641b78]))
    def test_invalidate(self):
        for op in (0x48000001,0x4e800421,0x80640000):
            self.assertIn("S390 DETAIL execl X X nil X",self.detail([0x38600000,op,0x38a00000]))
    def test_path_flags(self):
        entry,a,b,end=0x3e98,0x3eb8,0x3ed4,0x3ed8
        regs=[("code",pc,s.words(w)) for pc,w in
              [(entry,0x60000000),(a,0x100004c4),(b,0x7c0000ce),(end,0x4e800020)]]
        graph={entry:[(a,"branch"),(end,"call")],a:[(b,"branch")],b:[(end,"next")]}
        def flags():return s.return_sites(regs,graph)[-1]
        self.assertEqual(flags(),"S390 PATHS YYN")
        graph[a].append((end,"branch"))
        self.assertEqual(flags(),"S390 PATHS YNN")
        graph[entry].append((b,"branch"))
        self.assertEqual(flags(),"S390 PATHS NNN")
        graph[entry].append((end,"branch"))
        self.assertEqual(flags(),"S390 PATHS NNY")
        graph[entry]=[(entry,"branch"),(end,"call")]
        self.assertEqual(flags(),"S390 PATHS XXX")
    def test_pair_model(self):
        def sample(w=0x60000000,extra=False,first=0x100004c4,last=0x7c00e1ce):
            regs=[("text",0x3e98,s.words(*([0x60000000]*8+[first,w]+[0x60000000]*5+[last,0x4e800020])))]
            graph={}
            s.trace(regs,[0x3e98],graph=graph)
            if extra:graph[0x9998]=[(0x3ec0,"branch")]
            return s.pair_report(regs,graph)
        for data,flags in [(sample(),"YY"),(sample(0x48000019),"XX"),
                           (sample(extra=True),"XY"),(sample(0x7c0000ce),"YX"),
                           (sample(0x100004c4),"YX")]:
            self.assertEqual(s.pair_data(data).splitlines()[0].decode(),flags)
        ok=sample()
        for bad in [[],ok+ok,[ok[-1]+" "],[ok[-1].replace("YY","YX")],
                    sample(first=0),sample(last=0x7c0001ce)]:
            self.assertRaises(s.Stop,s.pair_data,bad)
        for line,(lo,hi) in zip(s.pair_data(ok).splitlines()[3:],[(16,32),(32,48),(16,48)]):
            buf=bytearray(range(1,65))
            buf[lo:hi]=bytes(hi-lo)
            self.assertEqual(bytes.fromhex(line.decode()),buf)
    def test_path_map(self):
        base=["S390 MAP 8e90 1 Y Y Y","S390 DETAIL execl sh login nil N","S390 CHAIN Y"]
        ok="S390 PATHS YYN"
        for extra in ([],[ok,ok],["S390 PATHS YXX"],["S390 PATHS NNNN"]):
            self.assertRaises(s.Stop,s.path_map,base+extra)
        self.assertEqual(s.path_map(base+[ok]),s.chain_map(base)+b"YYN\n")
    def test_return_routes(self):
        block=[(0x3e98,0x48000020,[(0x3eb8,"branch")]),(0x3eb8,0x4e800020,[])]
        self.assertIn("S390 DETAIL execl X X X N",self.detail([],block))
        self.assertIn("S390 DETAIL execl X X X Y",self.detail([],[(0x3e98,0x4e800020,[])]))
    def test_detail_map(self):
        lines=self.detail([])
        for bad in ("S390 DETAIL execl X X X N","S390 DETAIL execl sh nil nil Q"):
            self.assertRaises(s.Stop,s.summary390,lines+[bad])
        self.assertRaises(s.Stop,s.summary390,[x for x in lines if " DETAIL " not in x])
    def test_caller(self):
        out=self.report()
        self.assertIn("0x8130 calls 0x10000 _execve",out)
        self.assertIn("conditional branches=1, indirect calls=1",out)
        self.assertIn("zero exit 0x8194 to 0x8cc8",out)
        self.assertNotIn("REVIEW",out)
    def test_summary(self):
        self.assertEqual(s.summary390(self.report().splitlines()),b"8130 1 Y Y X\nexecve X X X X\n")
        for rows in ([],["S390 MAP 0 0 X X X"]*2,["S390 MAP 0 0 Z N N"]):
            self.assertRaises(s.Stop,s.summary390,rows)
    def test_vector_route(self):
        self.regions[0]=("__text",0x8128,struct.pack(">3I",0x41820008,0x100004c4,0x48000001))
        self.assertIn("S390 MAP 8130 1 N Y X",self.report())
        self.g[0x8128].append((0x8130,"branch"))
        self.assertIn("S390 MAP 8130 1 Y Y X",self.report())
    def test_pair_passage(self):
        self.regions.append(("__text4",0x3e98,b"\x60\0\0\0"*16))
        self.g[0x3e98]=[(0x3eb8,"branch")]
        self.g[0x3eb8]=[(0x3ed4,"branch")]
        self.assertIn("S390 MAP 8130 1 Y Y Y",self.report())
        self.g[0x3e98].append((0x3ed4,"branch"))
        self.assertIn("S390 MAP 8130 1 Y Y N",self.report())

    def test_no_callee_or_fork_crossover(self):
        for dest,kind in [(0x8130,"call"),(0x8094,"branch"),(0x8194,"branch")]:
            self.g[0x8128]=[(dest,kind)]
            if dest!=0x8130:self.g[dest]=[(0x8130,"next")]
            self.assertIn("No direct exec stub",self.report())
    def test_unresolved(self):
        self.g[0x8130]=[(0x10020,"call")]
        self.g[0x8194]=[(0x8128,"branch")]
        self.g[0x8128].append((0x8cc8,"branch"))
        self.assertEqual(self.report().count('REVIEW.'),2)
    def test_shortest(self):
        self.g[0x8128].append((0x8130,"branch"))
        self.assertIn("Shortest path 1 edges, conditional branches=1, indirect calls=0",self.report())

class Pages(unittest.TestCase):
    def drive(self,body,keys='\n'*10):
        src=(HERE/'c.sh').read_text()
        cmd=src+'\npg=1; used=0; halted=0; phase=TEST; paging=on\n'+body
        return subprocess.run(['/bin/bash','--noprofile','--norc','-c',cmd],input=keys,
                              capture_output=True,text=True,timeout=5)
    def test_exact_boundary(self):
        for n,count in ((1,0),(46,0),(47,1),(91,1),(92,2),(190,4)):
            r=self.drive('for ((i=1;i<=%s;i++)); do _s390_show "row-%%d\\n" "$i" || exit 2; done'%n)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(r.stdout.count("S390 PHOTO "),count,r.stdout)
            self.assertEqual(re.findall('row-([0-9]+)',r.stdout),list(map(str,range(1,n+1))))
            if count:self.assertIn("row-46\nS390 PHOTO 1",r.stdout)
    def test_wrap_and_blank(self):
        r=self.drive(r"""used=44; _s390_show '%s\n\n' '"""+'x'*77+"""'""")
        self.assertIn('x'*76+'\nx\nS390 PHOTO 1',r.stdout)
        self.assertEqual(r.returncode,0,r.stderr)
    def test_untrusted_text(self):
        r=self.drive(r"""_s390_show '%s\n' $'A\tB\r\033%s'""")
        self.assertIn("A B?%s",r.stdout)
    def test_tty_waits(self):
        import pty,select,time
        master,slave=pty.openpty()
        src=(HERE/'c.sh').read_text()
        cmd=src+'\npg=1; used=46; halted=0; phase=TEST; paging=on\n_s390_show "after-enter\\n"'
        with subprocess.Popen(['/bin/bash','--noprofile','--norc','-c',cmd],stdin=slave,stdout=slave,stderr=slave) as p:
            try:
                data=b''
                deadline=time.monotonic()+4
                while b'stops > ' not in data:
                    self.assertLess(time.monotonic(),deadline)
                    if select.select([master],[],[],.2)[0]:data+=os.read(master,4096)
                self.assertIsNone(p.poll())
                self.assertNotIn(b'after-enter',data)
                os.write(master,b'\r')
                self.assertEqual(p.wait(timeout=3),0)
                self.assertTrue(select.select([master],[],[],1)[0])
                self.assertIn(b'after-enter',os.read(master,4096))
            finally:
                if p.poll() is None:p.kill()
                os.close(master)
                os.close(slave)

class Entry230(unittest.TestCase):
    def test_previous_script(self):
        self.assertEqual(dict(s.PINS)['s230/c.sh'],'3fccb5700e2612d4e5bd69985fcf746df987576cce7d09db3adc3275c3ea2779')
        lab=Install()
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        (lab.root/'s230/c.sh').write_bytes(b'altered')
        self.assertRaises(s.Stop,lab.run_install)
        self.assertFalse(lab.p.exists())


class SplitModel(unittest.TestCase):
    def setUp(self):
        v=UsageGuard()
        v.setUp()
        self.code={pc:s.instruction(v.regions,pc) for pc in range(0x8094,0x8128,4)}
    def test_fork(self):
        end,seen=s.fork_path(self.code,0,None,0)
        self.assertEqual((end,seen),(0x8128,list(range(0x8094,0x80a8,4))))
        end,seen=s.fork_path(self.code,-1,None,0)
        self.assertEqual(end,0x8094)
        self.assertIn(0x8110,seen)
        self.assertNotIn(0x80b0,seen)
    def test_parent(self):
        for status in range(256):
            end,seen=s.fork_path(self.code,17,17,status<<8)
            self.assertEqual(end,0x8094 if status else 0x8194)
            self.assertIn(0x80b0,seen)
            self.assertIn(0x80e4,seen)
            self.assertEqual(0x8124 in seen,bool(status))
            self.assertNotIn(0x80f4,seen)
    def test_wait_error(self):
        self.assertEqual(s.fork_path(self.code,55,-1,0)[0],"wait error")
        self.assertRaises(s.Stop,s.fork_path,self.code,55,98,0)
    def test_low_bits(self):
        for low in (1,4,9,15,127):
            end,seen=s.fork_path(self.code,17,17,low)
            self.assertIn(0x80f4,seen)
            self.assertNotIn(0x80e4,seen)
            self.assertEqual(end,0x8094)
    def test_retries(self):
        self.assertEqual(s.retry_model(self.code,[0,17]),[0x8194])
        self.assertEqual(s.retry_model(self.code,[1,17,0,5]),[0x8094,0x8094,0x8194])
        self.assertEqual(s.retry_model(self.code,[1]*8),[0x8094]*8)
        for seq in ([],[1]*9,[-1],[256]):
            self.assertRaises(s.Stop,s.retry_model,self.code,seq)
    def test_gate_model(self):
        self.assertIn("PPC model",s.gate_report(self.code)[1])
    def test_gate_refuses(self):
        a=(8,8,256)
        for rows in ([],[a],[a,a],[(9,9,0),a],[(9,8,0)],[(8,8,1)],[(8,8,512)],[a,a,a]):
            self.assertRaises(s.Stop,s.gate_route,self.code,rows)
    def test_instruction_dependence(self):
        for pc,w in ((0x80e4,0x419e00b4),(0x80a8,0x38810034),(0x809c,0x419e006c),
                     (0x80d4,0),(0x8124,0x48000000)):
            with patch.dict(self.code,{pc:w}):
                self.assertRaises(s.Stop,s.model_report,self.code)

class BatchDisk(unittest.TestCase):
    def setUp(self):
        self.lab=Install()
        self.lab.setUp()
        self.addCleanup(self.lab.doCleanups)
        self.folder=self.lab.root/'s222'
    def test_baseline(self):
        self.assertTrue((self.lab.root/'s221/c.sh').exists())
        self.assertFalse(self.folder.exists())
        self.assertIn("2.22 absent.",self.lab.run_install())
        self.assertFalse(self.folder.exists())
    def test_damaged_221(self):
        (self.lab.root/'s221/c.sh').write_bytes(b'damaged')
        self.assertRaises(s.Stop,self.lab.run_install)
        self.assertFalse(self.lab.p.exists())
    def test_optional_corrupt(self):
        self.folder.mkdir()
        (self.folder/'c.sh').write_bytes(b'damaged')
        self.assertRaises(s.Stop,self.lab.run_install)
        self.assertFalse(self.lab.p.exists())
    def test_optional_alias(self):
        self.folder.symlink_to(self.lab.root/'s221')
        self.assertRaises(s.Stop,self.lab.run_install)
        self.assertFalse(self.lab.p.exists())
    def test_optional_change(self):
        def change(p):
            self.folder.mkdir()
            return True
        self.assertRaises(s.Stop,self.lab.run_install,change)
        self.assertFalse(self.lab.p.exists())


class BeforeFork(unittest.TestCase):
    def test_no_caller_route(self):
        self.assertIn("REVIEW",s.before_fork([],{}, {0x8024:[(0x8094,"call")]})[0])
    def test_callees(self):
        code=s.words(0x48000001,0x48000001,0x41820068)
        regions=[("__text",0x8024,code),("__text",0x7000,s.words(0x48000005,0x4e800020))]
        graph={0x8024:[(0x7000,"call"),(0x8028,"next")],
               0x8028:[(0x9000,"call"),(0x802c,"next")],
               0x802c:[(0x8094,"branch")],0x8094:[(0x95c0,"call")]}
        result="\n".join(s.before_fork(regions,{0x9000:b"_stub",0x95c0:b"_fork"},graph))
        for token in ("calls 0x7000","0x9000 _stub","branch 0x802c","vector sites none"):
            self.assertIn(token,result)
        self.assertNotIn("_fork",result)
    def test_unresolved(self):
        out=s.before_fork([("__text",0x8024,s.words(0x48000001))],{},
            {0x8024:[(0x1234,"call"),(0x8094,"next")]})
        self.assertIn("0x1234 unresolved",out[-1])

class UsageGuard(unittest.TestCase):
    def setUp(self):
        code=bytes.fromhex("7c0802a6bf41ffe83c4000013fa000017c7e1b788362c5bc7c9f23783b800000900100089421ff703bbdbf003b400000480000202f830053419e00142f830073409e00103b40000148000008839b00007fc3f3787fe4fb787fa5eb78480006b92f83ffff409effd03c4000013d2000012f9c0000380000018042c5c88129c5e09002000090090000409e00303c4000018042c5e483a200004800069d3c8000017c651b783884bf047fa3eb78480005c938600001480001ac3821009080010008bb41ffe87c0803a64e800020")
        self.regions=[("__text",0x8f5c,code[:-20]),("__text",0x91bc,code[-20:])]
        self.stubs={0x9670:b"_getopt$UNIX2003",0x9690:b"_getprogname",0x95d0:b"_fprintf$LDBL128"}
        self.strings=[(0xbf00,b"sS:\0usage: %s bootstrap [-s] -S session\n\0")]
        self.regions.append(("__text",0x8094,bytes.fromhex("4800152d2f83ffff419e00742f830000419e00843881003838a0000048001ba12f83ffff40be00187f23cb787f64db7838a005477f46d3784bffe3c580a1003870a3007f4082001c54a5c63e2f850000419e00b0807800007f84e3784800001883b8000048001a797fc4f3787c651b787fa3eb78480014c948000010386000037fe4fb7848001aa938600001480019414bffff70")))
        self.stubs.update({0x95c0:b"_fork",0x9c50:b"_waitpid$UNIX2003"})
    def test_wait_guard(self):
        self.assertIn("fork",s.wait390(self.regions,self.stubs)[0])
        for pc in (0x95c0,0x9c50):
            with patch.dict(self.stubs,{pc:b"_other"}):self.assertRaises(s.Stop,s.wait390,self.regions,self.stubs)
        for i in (0,0x80b0-0x8094,0x80e4-0x8094,0x8124-0x8094):
            code=bytearray(self.regions[-1][2])
            code[i]^=1
            self.assertRaises(s.Stop,s.wait390,[("__text",0x8094,bytes(code))],self.stubs)
    def run_guard(self):
        return s.guard_usage(self.regions,self.stubs,self.strings)+s.wait390(self.regions,self.stubs)
    def test_match(self):
        self.assertIn("return 1",self.run_guard()[0])
        self.assertIn("PPC model confirms"," ".join(self.run_guard()))
        self.assertIn("Verified PPC branch pairs"," ".join(self.run_guard()))
        def model(blob,regions,strings):
            strings.extend(self.strings)
            return 0x24d8,self.stubs,(0x3b5c,0x8f5c)
        with patch.object(s,"sections",return_value=(self.regions,None)),patch.object(s,"program_map",model):
            self.assertEqual(s.usage390(b""),self.run_guard())
    def test_code(self):
        for i in (0,1):
            orig=self.regions[i]
            self.regions[i]=(orig[0],orig[1],orig[2][:-1]+b"!")
            self.assertRaises(s.Stop,self.run_guard)
            self.regions[i]=orig
    def test_stubs(self):
        for pc in self.stubs:
            with patch.dict(self.stubs,{pc:b"_wrong"}):self.assertRaises(s.Stop,self.run_guard)
    def test_usage_format(self):
        for bad in (b"sS:\0bad\0",b"sS:\0bootstrap -S",b"S:s\0bootstrap -S\0"):
            self.strings=[(0xbf00,bad)]
            self.assertRaises(s.Stop,self.run_guard)

class Install(unittest.TestCase):
    def setUp(self):
        v=Volume("test_full_readback")
        v.setUp()
        self.addCleanup(v.doCleanups)
        self.v=v
        self.root=v.root
        self.p=self.root/"s390"
    def run_install(self,confirm=lambda p:True):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.stage(str(HERE),confirm)
        return out.getvalue()
    def test_add_and_recheck(self):
        old=self.v.tree()
        self.assertIn("S390 SSD VERIFIED",self.run_install())
        new=self.v.tree()
        self.assertEqual(set(new)-set(old),{self.p,self.p/"c.sh",self.p/"map.txt",self.p/"pair.txt",self.p/"route.txt",self.p/"supervisor.bin"})
        self.assertTrue(all(old[k]==new[k] for k in old))
        self.assertEqual((self.p/"c.sh").read_bytes(),(HERE/"c.sh").read_bytes())
        self.assertIn("Verify only",self.run_install(lambda p:self.fail("Unexpected prompt")))
        self.assertEqual(new,self.v.tree())
    def test_check_only(self):
        old=self.v.tree()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.stage(str(HERE),lambda p:self.fail("prompt in check"),True)
        self.assertIn("S390 CLONE CHECK OK.",out.getvalue())
        self.assertNotIn("S390 SSD VERIFIED",out.getvalue())
        self.assertEqual(old,self.v.tree())
    def test_clone_map_mismatch(self):
        path=self.root/"s270/map.txt"
        path.write_bytes(b"8e90 1 Y Y Y\nexecl X login nil N\n")
        for mode in (True,False):
            self.assertRaises(s.Stop,s.stage,str(HERE),lambda p:self.fail("prompt"),mode)
            self.assertFalse(self.p.exists())
    def test_clone_map_alias(self):
        path=self.root/"s270/map.txt"
        os.link(path,self.root/"alias-map")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_clone_during_confirmation(self):
        def change(dev):
            (self.root/"s270/map.txt").write_bytes(b"changed")
            return True
        self.assertRaises(s.Stop,self.run_install,change)
        self.assertFalse(self.p.exists())
    def test_tampered_310(self):
        (self.root/"s310/map.txt").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_tampered_300(self):
        (self.root/"s300/map.txt").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_tampered_290(self):
        (self.root/"s290/map.txt").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_tampered_330(self):
        (self.root/"s330/pair.txt").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_tampered_320(self):
        (self.root/"s320/map.txt").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_tampered_pair(self):
        self.run_install()
        (self.p/"pair.txt").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_install)
    def test_tampered_280(self):
        (self.root/"s280/map.txt").write_bytes(b"changed")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_clone_map_live_format(self):
        summary=s.summary390(["S390 MAP 8e90 1 Y Y Y","S390 DETAIL execl X login nil N"])
        path=self.root/"s270/map.txt"
        path.write_bytes(summary)
        (self.root/"s280/map.txt").write_bytes(summary)
        self.assertTrue(s.prior_map(self.v.key,summary,b"8154 1 Y Y Y\nexecl sh login nil Y\n",b"8154 1 Y Y Y\nexecl sh login nil Y\nY\n",b"8154 1 Y Y Y\nexecl sh login nil Y\nY\nNNY\n",s.pair_data(['S390 PAIR YY 7c0802a6bde1ffbc900100089421f7207c0042a690010898640080007c0043a6 380000003ec000013b8100407c7b1b78900100507c9f2378'])))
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
        for name in ("SCRIPT_SHA",):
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
        (self.p/"c.sh").write_bytes(b"keep")
        self.assertRaises(s.Stop,self.run_install)
        self.assertEqual((self.p/"c.sh").read_bytes(),b"keep")
    def test_map_readback(self):
        self.run_install()
        entry=self.p/"map.txt"
        self.assertEqual(entry.read_bytes(),b"8154 1 Y Y Y\nexecl sh login nil Y\nY\nNNY\n")
        entry.write_bytes(b"0 0 X X X\n")
        self.assertRaises(s.Stop,self.run_install)
        self.assertEqual(entry.read_bytes(),b"0 0 X X X\n")
    def test_exclusive(self):
        with patch.object(s.os,"write",return_value=0):
            self.assertRaises(s.Stop,self.run_install)
        self.assertEqual((self.p/"c.sh").stat().st_size,0)
        self.assertRaises(s.Stop,self.run_install)
        self.assertRaises(s.Stop,s.create390,"../c.sh",b"no")


    def test_route_readback(self):
        self.run_install()
        path=self.p/"route.txt"
        self.assertEqual(path.read_bytes(),b"1 1 0 0 0\n")
        path.write_bytes(b"1 1 1 0 0\n")
        self.assertRaises(s.Stop,self.run_install)
    def test_prior_lane_file(self):
        (self.root/"s370/stack").write_bytes(b"bad")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_recovery(self):
        self.run_install()
        before=self.v.tree()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            here=Path(tmp).resolve()
            def run():s.backup390(str(here),self.v.key[2],dict(s.PINS)["sbin/launchd"])
            run()
            dest=here/"Sahara-Recovery-390"/"supervisor.bin"
            self.assertEqual(dest.stat().st_mode&0o777,0o600)
            self.assertEqual(dest.parent.stat().st_mode&0o777,0o700)
            self.assertEqual(dest.read_bytes(),(self.root/"sbin/launchd").read_bytes())
            ino=dest.stat().st_ino
            run()
            self.assertEqual(dest.stat().st_ino,ino)
            self.assertEqual(list(dest.parent.iterdir()),[dest])
            leftover=dest.parent/"rehearsal.tmp"
            leftover.write_bytes(b"keep")
            self.assertRaises(OSError,run)
            self.assertEqual(leftover.read_bytes(),b"keep")
            leftover.unlink()
            dest.write_bytes(b"!"*dest.stat().st_size)
            self.assertRaises(s.Stop,run)
            self.assertTrue(dest.read_bytes().startswith(b"!"))
            dest.unlink()
            dest.symlink_to(self.root/"sbin/launchd")
            self.assertRaises(s.Stop,run)
            dest.unlink()
            dest.parent.rmdir()
            dest.parent.symlink_to(self.root)
            self.assertRaises(s.Stop,run)
            self.assertEqual(before,self.v.tree())
    def test_preexisting_trial(self):
        (self.root/"s400").symlink_to("missing")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_changed_route(self):
        (self.root/"s380/route.txt").write_bytes(b"1 1 1 0 0\n")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_native_readback(self):
        self.run_install()
        f=self.p/"supervisor.bin"
        self.assertEqual(f.read_bytes(),(self.root/"sbin/launchd").read_bytes())
        f.chmod(0o755)
        self.assertRaises(s.Stop,self.run_install)
        f.chmod(0o644)
        f.write_bytes(f.read_bytes()[:-1])
        self.assertRaises(s.Stop,self.run_install)

    def test_prior_entry_file(self):
        (self.root/"s351/stack").write_bytes(b"bad")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_previous_program(self):
        (self.root/"s350/stack").write_bytes(b"bad")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())
    def test_previous_stack_records(self):
        (self.root/"s340/pair.txt").write_bytes(b"bad")
        self.assertRaises(s.Stop,self.run_install)
        self.assertFalse(self.p.exists())


class RecoveryCheckTest(unittest.TestCase):
    def test_returns(self):
        for ins,expected in [
                ([0x7c0043a6,0x4e800020],"1 1 0 0 0"),
                ([0x7fe043a6,0x4e800020],"1 1 0 0 0"),
                ([0x40820008,0x7c0043a6,0x4e800020],"1 1 1 0 0"),
                ([0x100004c4,0x4e800421,0x4e800020],"1 0 1 1 1"),
                ([0x4e800420],"0 0 0 0 1"),
                ([0x48000009,0x4e800020,0x7c0043a6,0x4e800020],"1 0 1 0 0")]:
            reg=[("text",0x3ed4,s.words(0x7c00e1ce,*ins))]
            graph={}
            s.trace(reg,[0x3ed4],graph=graph)
            self.assertEqual(s.route_data(s.return_audit(reg,graph)),(expected+"\n").encode())
        for bad in ([],["S390 ROUTES 0 0 1 0 0"],["S390 ROUTES x"],["S390 ROUTES 0 0 0 0 0"]*2):
            self.assertRaises(s.Stop,s.route_data,bad)
    def run_child(self,low,mutate=None):
        image=s.call_image(VERS)
        self.assertEqual(s.header(image,2)[:2],(0,[s.LOADER]+list(s.CTL[4:])))
        r=[0]*32
        entry=0x70001000+low
        caller=entry-128
        base=caller-2272
        r[1]=entry
        mem={}
        out=b""
        pc=s.ENTRY
        lr=None
        eq=None
        for _ in range(500):
            self.assertTrue(s.ENTRY<=pc<s.FRAME_TABLE and pc%4==0)
            w=struct.unpack_from(">I",image,pc)[0]
            if mutate:w=mutate(w)
            pc+=4
            op=w>>26
            rd=w>>21&31
            ra=w>>16&31
            imm=(w&65535)-((w&32768)<<1)
            if op in (14,15):
                r[rd]=((r[ra] if ra else 0)+(imm<<(16 if op==15 else 0)))&0xffffffff
            elif op==7:r[rd]=r[ra]*imm
            elif op==28:
                r[ra]=r[rd]&(w&65535)
                eq=r[ra]==0
            elif op in (24,25):r[ra]=r[rd]|((w&65535)<<(16 if op==25 else 0))
            elif op==11:eq=r[ra]==(imm&0xffffffff)
            elif op==31 and w&0xffe007ff==0x7c000000:eq=r[ra]==r[w>>11&31]
            elif w in (0x7c7b1b78,0x7c9f2378):r[ra]=r[rd]
            elif w==0x579c0036:r[28]&=0xfffffff0
            elif w in (0x7c0802a6,0x7d8802a6):r[rd]=lr
            elif w==0x7c0803a6:lr=r[0]
            elif w==0x4e800020:
                self.assertEqual(r[1],caller)
                pc=lr-s.PAGE
            elif op==18:
                self.assertEqual(w&3,1)
                lr=pc+s.PAGE
                pc+=(w&0x03fffffc)-4
            elif op==16:
                self.assertEqual(w&0xffff0003,0x40820000)
                self.assertIsNotNone(eq)
                if not eq:pc+=imm-4
            elif op in (46,47):
                self.assertEqual((r[ra],rd,imm),(caller,15,-68))
                for i in range(rd,32):
                    addr=caller+imm+4*(i-rd)
                    if op==47:mem[addr]=r[i]
                    else:r[i]=mem[addr]
            elif op in (32,36,37):
                addr=r[ra]+imm
                self.assertEqual(addr%4,0)
                if ra==10 and op==32:
                    self.assertIn(addr-s.PAGE,range(s.FRAME_TABLE,s.FRAME_END,4))
                    r[rd]=struct.unpack_from(">I",image,addr-s.PAGE)[0]
                else:
                    self.assertTrue(addr in (caller,base,caller+8,base+2200) or 44<=addr-base<92)
                    if op==32:r[rd]=mem[addr]
                    else:mem[addr]=r[rd]
                    if op==37:r[ra]=addr
            elif w==0x44000002:
                if r[0]==1:return r[3],out
                self.assertEqual((r[0],r[3],r[1]),(4,1,entry))
                self.assertEqual(r[15:],list(range(271,288)))
                self.assertEqual(r[8],0x5678)
                self.assertEqual(mem[base+2200],0x5678)
                for n in range(44,92,4):
                    self.assertEqual(mem[base+n],0 if (n+low)//16==4 or n==80 else 0xffffffff)
                out+=image[r[4]-s.PAGE:r[4]-s.PAGE+r[5]]
                r[3]=r[5]
            else:self.fail(hex(w))
        self.fail("child did not exit")
    def test_all_entries(self):
        for low in range(16):
            expect=(16+low,b"") if low%4 else (80+low,s.CALL_TEXT)
            self.assertEqual(self.run_child(low),expect)
    def test_call_mutations(self):
        for opcode,phase in [(0x65088000,2),(0x90010050,3),(0x579c0036,3),
                             (0x81010898,4),(0xb9e1ffbc,4),(0x7c0803a6,4),
                             (0x80010008,4)]+[(0x901c0000+n,3) for n in (0,4,8,12)]:
            self.assertIn(opcode,s.call_words())
            self.assertEqual(self.run_child(12,lambda w:0x60000000 if opcode==w else w),(phase*16+12,b""))

class ScalarFixture(unittest.TestCase):
    def simulate(self,low=0,change=None,legacy=False,pair=False,mutate=None,lane=False):
        # Interpret only this fixture. Model write and exit at the sc boundary.
        image=s.lane_image(VERS) if lane else s.frame_image(VERS) if pair else s.stack_image(VERS,legacy)
        pair=pair or lane
        self.assertEqual(s.header(image,2)[:2],(0,[s.LOADER]+list(s.CTL[4:])))
        r=[0]*32
        entry=0x70001000+low
        r[1]=entry
        frame=entry-2272
        mem={}
        output=b""
        offsets=[]
        pc=s.ENTRY
        eq=None
        for _ in range(2000):
            self.assertTrue(s.ENTRY<=pc<s.STACK_MSG and pc%4==0)
            w=struct.unpack_from(">I",image,pc)[0]
            if change and change[0]==w:w=change[1]
            if mutate is not None:w=mutate((pc-s.ENTRY)//4,w)
            op=w>>26
            rd=(w>>21)&31
            ra=(w>>16)&31
            imm=(w&65535)-((w&32768)<<1)
            pc+=4
            if op==14:
                r[rd]=((r[ra] if ra else 0)+imm)&0xffffffff
            elif op==15:r[rd]=(imm<<16)&0xffffffff
            elif w in (0x7d800026,0x7d600026):r[rd]=int(eq)
            elif w in (0x7c7b1b78,0x7c9f2378):r[ra]=r[rd]
            elif w==0x579c0036:
                offsets.append(r[28]-frame)
                r[28]&=0xfffffff0
            elif op==7:r[rd]=(r[ra]*imm)&0xffffffff
            elif op==31 and w&0xfc0007ff==0x7c000000:
                self.assertEqual(rd,0)
                eq=r[ra]==r[(w>>11)&31]
            elif op==8:
                r[rd]=(imm-r[ra])&0xffffffff
            elif w==0x7c21416e:
                addr=(r[1]+r[8])&0xffffffff
                self.assertEqual(r[1],entry)
                self.assertTrue(entry-2287<=addr<=entry-2272)
                self.assertEqual(addr%4,0)
                mem[addr]=r[1]
                r[1]=frame=addr
            elif w==0x80210000:
                self.assertEqual(r[1],frame)
                r[1]=mem[frame]
                self.assertEqual(r[1],entry)
            elif op==28:
                r[ra]=r[rd]&(w&65535)
                eq=r[ra]==0
            elif op==11:
                self.assertEqual(rd,0)
                eq=r[ra]==(imm&0xffffffff)
            elif op==16:
                self.assertEqual(w&0xffff0003,0x40820000)
                self.assertIsNotNone(eq)
                if not eq:pc+=imm-4
            elif op in (32,36,37):
                addr=r[ra]+imm
                self.assertEqual(addr%4,0)
                if op==37:
                    self.assertEqual((rd,ra,addr),(1,1,frame))
                    mem[addr]=r[rd]
                    r[ra]=addr
                else:
                    if pair and ra==10 and op==32:
                        self.assertIn(addr-s.PAGE,range(s.FRAME_TABLE,s.FRAME_END,4))
                        r[rd]=struct.unpack_from(">I",image,addr-s.PAGE)[0]
                        continue
                    if pair and op==32 and addr==frame:
                        r[rd]=mem[frame]
                        continue
                    self.assertIn(addr-frame,range(44 if pair else 56,92,4))
                    if op==32:r[rd]=mem[addr]
                    else:mem[addr]=r[rd]
            elif w==0x7ce14214:r[7]=r[1]+r[8]
            elif w==0x54e70036:
                offsets.append(r[7]-frame)
                r[7]&=0xfffffff0
            elif w==0x44000002:
                if r[0]==1:return r[3],output,offsets
                if pair:self.assertEqual(r[1],entry)
                self.assertEqual((r[0],r[3]),(4,1))
                index=r[4]-s.PAGE
                output+=image[index:index+r[5]]
                r[3]=r[5]
            else:self.assertEqual(w,0x60000000)
        self.fail("did not exit")
    def test_lane_native(self):
        for low in range(16):
            if low%4:self.assertEqual(self.simulate(low,lane=True),(16+low,b"",[]))
            else:self.assertEqual(self.simulate(low,lane=True),(80+low,s.LANE_TEXT,[64]))
    def test_lane_changes(self):
        for word,base in [(0x38000000,32),(0x3ec00001,32),(0x90010050,32),
                          (0x7c7b1b78,64),(0x7c9f2378,64),(0x579c0036,48),
                          (0x901c0000,48),(0x901c0004,48),(0x901c0008,48),(0x901c000c,48)]:
            self.assertIn(word,s.lane_words())
            self.assertEqual(self.simulate(12,(word,0x60000000),lane=True)[:2],(base+12,b""))
    def test_lane_restore(self):
        pos=max(i for i,w in enumerate(s.lane_words()) if w==0x3b810040)
        for replacement in (0x60000000,0x3b810044,0x2c042345,0x38601235,0x38802346):
            self.assertEqual(self.simulate(12,lane=True,mutate=lambda i,w:replacement if i==pos else w)[:2],(76,b""))
        self.assertEqual(self.simulate(0,(0x3ba10000,0x3ba10004),lane=True)[:2],(64,b""))
    def test_pair_native(self):
        for low in range(16):
            if low%4:self.assertEqual(self.simulate(low,pair=True),(16+low,b"",[]))
            else:self.assertEqual(self.simulate(low,pair=True),(80+low,s.FRAME_TEXT,[64,64]))
    def test_reference_bytes(self):
        for low in (0,4,8,12):
            row=s.frame_table()[12*low:12*low+48]
            for i in range(44,92):
                self.assertEqual(row[i-44],0 if ((i+low)//16==4 or 80<=i<84) else 255)
    def test_pair_missing_writes(self):
        programs=s.frame_words()
        for word in (0x90010050,0x90070000,0x90070004,0x90070008,0x9007000c):
            indices=[i for i,w in enumerate(programs) if w==word]
            self.assertEqual(len(indices),3)
            for phase,idx in enumerate(indices,2):
                result=self.simulate(12,pair=True,mutate=lambda i,w:0x60000000 if i==idx else w)
                self.assertEqual(result[:2],(phase*16+12,b""))
    def test_pair_bad_mask(self):
        self.assertEqual(self.simulate(12,(0x54e70036,0x60000000),pair=True)[:2],(60,b""))
    def test_pair_backchain(self):
        self.assertEqual(self.simulate(4,(0x3be10000,0x3be10004),pair=True)[:2],(68,b""))
    def test_emitted_code(self):
        for low in (0,4,8,12):
            self.assertEqual(self.simulate(low),(80+low,s.STACK_TEXT,list(range(64,80))))
    def test_legacy_guard(self):
        self.assertEqual(self.simulate(0,legacy=True),(41,s.OLD_STACK_TEXT,list(range(64,80))))
        for low in range(1,16):
            self.assertEqual(self.simulate(low,legacy=True),(47,b"",[]))
        self.assertEqual(self.simulate(0,(0x90010050,0x60000000),True),(47,b"",[]))
    def test_bad_alignment(self):
        for low in range(16):
            if low%4:self.assertEqual(self.simulate(low),(16+low,b"",[]))
    def test_bad_second_frame(self):
        self.assertEqual(self.simulate(12,(0x211ef720,0x211ef724)),(108,b"",[]))
    def test_missing_stores(self):
        for low in (0,4,8,12):
            for status,insn in [(32,0x90010050),(48,0x90010044),(64,0x90070008)]:
                self.assertEqual(self.simulate(low,(insn,0x60000000))[:2],(status+low,b""))
    def test_guard_clobber(self):
        self.assertEqual(self.simulate(change=(0x9001004c,0x90010054))[:2],(48,b""))

if __name__=="__main__":unittest.main()
