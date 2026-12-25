"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage189 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
VERS=tuple((2,0x110000+i,0x10000+i) for i in range(6))
def entries():
    names={(2,0,0):"_kCFBooleanTrue",(2,1,0):"_CFBooleanGetTypeID",
           (2,1,1):"_CFGetTypeID",(2,1,2):"_CFBooleanGetValue",
           (2,0,1):"__kCFSystemVersionBuildVersionKey",
           (2,1,3):"_CFStringGetTypeID",(2,1,4):"_CFStringGetCString",
           (2,1,5):"__CFCopySystemVersionDictionary",(2,1,6):"_CFDictionaryGetTypeID",
           (2,1,7):"_CFDictionaryGetValue",(2,1,8):"_CFRelease"}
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
OUTPUT=((s.ICU,NEW),)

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
class Staging(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"s189"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"old_trace",return_value=[]),patch.object(s,"old_value",return_value=[]),patch.object(s,"old_key",return_value=[]),patch.object(s,"old_boolean",return_value=[]),patch.object(s,"old_slots",return_value=[]),patch.object(s,"images",return_value=OUTPUT),patch.object(s,"old_copies",return_value=[]),patch.object(s,"prior",return_value=[]),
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
        for reply in ("n\n","N\n","no\n","\n","","y extra\n","ADD s189 disk2s2\n","yesterday\n"):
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
            self.assertEqual(bool(f.stat().st_mode&0o111),n!="c.sh")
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
    def test_only_addition(self):
        before={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        self.assertIn("S189 G4 READY",self.run_stage())
        after={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        for name,blob in s.payload(str(HERE),OUTPUT):
            self.assertEqual(after.pop(self.root/"s189"/name)[1],blob)
        self.assertEqual(before,after)
    def test_182_control_changes(self):
        for name,blob in CONTROLS:
            f=self.root/"s182"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s189").exists())
    def test_182_change_at_prompt(self):
        def answer(dev):
            (self.root/"s182/full").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s189").exists())
    def test_183_control_changes(self):
        for name,blob in OLDER:
            f=self.root/"s183"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s189").exists())
    def test_183_change_at_prompt(self):
        def answer(dev):
            (self.root/"s183/value").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s189").exists())
    def test_184_control_changes(self):
        for name,blob in KEYS:
            f=self.root/"s184"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s189").exists())
    def test_184_change_at_prompt(self):
        def answer(dev):
            (self.root/"s184/utf8").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s189").exists())
    def test_185_control_changes(self):
        for name,blob in VALUES:
            f=self.root/"s185"/name
            f.write_bytes(blob[:-1]+b"!")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s189").exists())
    def test_185_change_at_prompt(self):
        def answer(dev):
            (self.root/"s185/dict").unlink()
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),answer)
        self.assertFalse((self.root/"s189").exists())
    def test_trace_changed(self):
        for name,blob in IMAGES:
            f=self.root/"s186"/name
            f.write_bytes(blob+b"x")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(blob)
            self.assertFalse((self.root/"s189").exists())
    def test_private_digest(self):
        with patch.object(s,"ICU_SHA","bad"):
            self.assertRaises(s.Stop,self.run_stage)
            self.assertFalse((self.root/"s189").exists())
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
            self.assertFalse((self.root/"s189").exists())
    def test_old_probe_changed(self):
        def change(dev):
            (self.root/"s180/base").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),change)
        self.assertFalse((self.root/"s189").exists())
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
            self.assertFalse((self.root/"s189").exists())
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
        self.assertFalse((self.root/"s189").exists())
    def test_pin(self):
        wrapper=(HERE/"stage189.sh").read_text()
        self.assertIn(s.digest((HERE/"stage189.py").read_bytes()),wrapper)
        self.assertIn('"$pkg/stage189.py"',wrapper)
        self.assertIn(s.digest((HERE/"c.sh").read_bytes()),(HERE/"stage189.py").read_text())

class Console(unittest.TestCase):
    # Stand-in programs emit traces, without starting the real loader.
    def check(self,cmd="s189 c",mount=MOUNTS,pid=True,fail="",**env):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text().replace("DYLD_","FAKE_")
            if pid:
                src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/SaharaMount24/mount",tmp+"/mount").replace("/s79/libbsm.dylib",tmp+"/bsm").replace("/s184",tmp+"/s184").replace("/s181",tmp+"/s181").replace("/s189",tmp+"/s189").replace("/s186",tmp+"/s186")
            if fail!="bsm": (root/"bsm").touch()
            if fail!="mount":
                m=root/"mount"
                m.write_text('#!/bin/bash\nprintf "%s\\n" "$MOUNTS"\nexit "$MRC"\n')
                m.chmod(0o755)
                if fail=="link":m.rename(root/"alt");m.symlink_to("alt")
            (root/"s184").mkdir()
            (root/"s189").mkdir()
            (root/"s186").mkdir()
            if fail!="new":(root/"s189"/s.ICU).touch()
            (root/"s181").mkdir()
            for name in s.NAMES:
                if fail!=name:(root/"s181"/name).touch()
            if fail=="symlink":
                f=root/"s181/IOKit"
                f.unlink()
                f.symlink_to(root/"bsm")
            for name in ["utf8","type","steps"]:
                if fail==name:continue
                f=root/("s184" if name=="utf8" else "s186")/name
                f.write_text(r"""#!/bin/bash
nm=${0##*/}
if [ "$nm" = utf8 ] && [ -f "$HOME/ran" ]; then nm=again; fi
if [ "$nm" = utf8 ]; then touch "$HOME/ran"; fi
path=/s79:/SaharaCompat07/patched
path="$HOME/s181:$path"
icu=s181
if [ "$nm" = type ] || [ "$nm" = steps ]; then path="$HOME/s189:$path"; icu=s189; fi
if [ "$nm" = "$WRONG" ]; then icu=s181; fi
[ "$FAKE_LIBRARY_PATH" = "$path" ] || exit 42
[ "$FAKE_PRINT_LIBRARIES" = 1 ] && [ "$FAKE_PRINT_INITIALIZERS" = 1 ] || exit 43
if [ "$nm" = steps ]; then
    [ "$FAKE_PRINT_SEGMENTS" = 1 ] || exit 43
    printf 'dyld: Mapping /s181/CoreFoundation\n    __TEXT at 0x200000->0x305fff with permissions r.x\n'
    printf 'dyld: Mapping /s181/libicucore.A.dylib\n    __TEXT at 0x980000->0xadffff with permissions r.x\n'
    for phase in copy type object release; do
        [ "$phase" = "$OMIT" ] || echo "S186 > $phase"
        if [ "$phase" = "$TRAP" ]; then exit 132; fi
    done
else
    [ -z "$FAKE_PRINT_SEGMENTS" ] || exit 43
fi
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
    utf8|again) msg="S184 UTF8 ProductBuildVersion OK";;
    type) msg="S186 dictionary type stable";;
    steps) msg="S186 dictionary released";;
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
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),4)
        self.assertEqual(r.stdout.count("S184 UTF8 ProductBuildVersion OK"),2)
        self.assertIn("S189 END. All four matched.",r.stdout)
        for msg in s.MESSAGES.values():self.assertIn(msg,r.stdout)
        self.assertIn("TEXT CoreFoundation 0x200000->0x305fff",r.stdout)
        self.assertIn("TEXT libicucore.A.dylib 0x980000->0xadffff",r.stdout)
    def test_traps(self):
        for i,phase in enumerate(("copy","type","object","release"),1):
            r=self.check(TRAP=phase)
            self.assertIn("S189 C status=132 marker=no",r.stdout)
            self.assertIn("S189 STOP at C.",r.stdout)
            self.assertNotIn("S189 A2 ",r.stdout)
            self.assertEqual(r.stdout.count("S186 > "),i)
            self.assertNotIn("dyld: Mapping",r.stdout)
    def test_order(self):
        for phase in ("copy","type","object","release"):
            self.assertIn("incomplete or unexpected",self.check(OMIT=phase).stdout)
    def test_trace(self):
        for name in s.NAMES+('libSystem.B.dylib','libgcc_s.1.dylib','libmathCommon.A.dylib',
                            'libncurses.5.4.dylib','libauto.dylib','steps'):
            r=self.check(WHICH='steps',SKIP=name)
            self.assertIn("missing trace",r.stdout)
            self.assertIn("STOP at C.",r.stdout)
    def test_control(self):
        self.assertIn("STOP at A.",self.check(WHICH="utf8",SKIP="IOKit").stdout)
    def test_failures(self):
        for name,label in zip(["utf8","type","steps","again"],["A","B","C","A2"]):
            for args in (dict(BAD=name,OUTPUT="dyld: Library not loaded: /lib",RC="133"),dict(ZERO=name),dict(NOMARK=name)):
                r=self.check(**args)
                self.assertIn("STOP at "+label+".",r.stdout)
                self.assertNotIn("S189 END.",r.stdout)
                if label!="A2":self.assertNotIn("S189 A2 ",r.stdout)
    def test_all_copies(self):
        for name in s.NAMES+("symlink",):
            self.assertIn('Missing or linked copy',self.check(fail=name).stdout)
    def test_check(self):
        self.assertEqual(self.check("s189 check").returncode,0)
    def test_commands(self):
        for c in ("s189","s189 install","s189 c extra","s189 arm","s189 bootstrap"):
            self.assertIn("Use s189 c",self.check(c).stdout)
    def test_mount(self):
        for m in ("",MOUNTS.replace("read-only","rw"),MOUNTS+"\nother on /b",MOUNTS+"\n"+MOUNTS,MOUNTS.splitlines()[0]):
            r=self.check(mount=m)
            self.assertIn("S189 STOP",r.stdout)
            self.assertNotIn("S189 A /",r.stdout)
    def test_mount_error(self):
        self.assertIn("Mount check failed",self.check(MRC="2").stdout)
    def test_wrong_identity(self):
        self.assertIn("Unexpected shell",self.check(pid=False).stdout)
    def test_environment(self):
        for name in ("FAKE_LIBRARY_PATH","FAKE_INSERT_LIBRARIES","FAKE_FRAMEWORK_PATH","FAKE_SHARED_REGION","FAKE_NO_FIX_PREBINDING","FAKE_IMAGE_SUFFIX","FAKE_FALLBACK_LIBRARY_PATH","FAKE_ROOT_PATH","FAKE_FALLBACK_FRAMEWORK_PATH"):
            self.assertIn("S189 STOP",self.check(**{name:"bad"}).stdout)
    def test_inputs(self):
        for dict in ("link","bsm","mount")+("utf8","type","steps"):
            self.assertIn("S189 STOP",self.check(fail=dict).stdout)
    def test_restricted_commands(self):
        raw=(HERE/"c.sh").read_text()
        for bad in ("/bin/sh","/bin/launchctl","/sbin/launchd","/dev/console","/etc/profile"," -i ","exec "):
            self.assertNotIn(bad,raw)

    def test_wrong_icu(self):
        for key in ("WRONG","EXTRA"):
            for tag,prog in (("B","type"),("C","steps")):
                r=self.check(**{key:prog})
                self.assertIn("unexpected ICU path",r.stdout)
                self.assertIn("STOP at "+tag,r.stdout)
    def test_missing_private(self):
        self.assertIn("Missing or linked test ICU",self.check(fail="new").stdout)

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
