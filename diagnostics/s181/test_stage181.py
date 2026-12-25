"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage181 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
VERS=tuple((2,0x110000+i,0x10000+i) for i in range(6))
def fixture(paths=s.CTL,sub=10):
    table=s.request(14,s.LOADER)+b"".join(s.request(12,p,v) for p,v in zip(paths,VERS))
    return s.words(0xfeedface,18,sub,2,len(paths)+1,len(table),0)+table

def lib(i):
    return s.words(0xfeedface,18,10,6,1,8,0,0,8)+bytes(range(256))+bytes([i])
IMAGES=tuple((name,s.candidate(lib(i))) for i,name in enumerate(s.NAMES))

class Pair(unittest.TestCase):
    def test_script(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"c.sh"
            f.write_text("changed")
            self.assertRaises(s.Stop,s.payload,d,IMAGES)
            f.unlink()
            f.symlink_to(HERE/"c.sh")
            self.assertRaises(s.Stop,s.payload,d,IMAGES)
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
        self.folder=self.root/"s181"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"copies",return_value=IMAGES),patch.object(s,"prior",return_value=[]),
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
        for reply in ("n\n","N\n","no\n","\n","","y extra\n","ADD s181 disk2s2\n","yesterday\n"):
            with patch("sys.stdin",io.StringIO(reply)), contextlib.redirect_stdout(io.StringIO()):
                self.assertRaises(s.Stop,s.stage,str(HERE),s.prompt)
            self.assertFalse(self.folder.exists())
    def test_existing_no_prompt(self):
        self.stage()
        with contextlib.redirect_stdout(io.StringIO()):
            s.stage(str(HERE),lambda word:self.fail("Prompt on verification"))
    def test_create(self):
        self.assertIn("G4 READY",self.stage())
        for n,b in s.payload(str(HERE),IMAGES):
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
        self.assertRaises(OSError,s.install,self.key,s.payload(str(HERE),IMAGES))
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
        guard=patch.multiple(s,PINS=tuple(pins),ROOT=str(self.root))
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
        self.assertIn("S181 G4 READY",self.run_stage())
        after={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        for name,blob in s.payload(str(HERE),IMAGES):
            self.assertEqual(after.pop(self.root/"s181"/name)[1],blob)
        self.assertEqual(before,after)
    def test_old_programs(self):
        for name,indices in s.PROBES:
            f=self.root/"s180"/name
            data=f.read_bytes()
            f.write_bytes(data[:-1]+b"x")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(data)
            self.assertFalse((self.root/"s181").exists())
    def test_old_probe_changed(self):
        def change(dev):
            (self.root/"s180/base").write_bytes(b"changed")
            return True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertRaises(s.Stop,s.stage,str(HERE),change)
        self.assertFalse((self.root/"s181").exists())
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
            self.assertFalse((self.root/"s181").exists())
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
        self.assertFalse((self.root/"s181").exists())
    def test_pin(self):
        wrapper=(HERE/"stage181.sh").read_text()
        self.assertIn(s.digest((HERE/"stage181.py").read_bytes()),wrapper)
        self.assertIn('"$pkg/stage181.py"',wrapper)
        self.assertIn(s.digest((HERE/"c.sh").read_bytes()),(HERE/"stage181.py").read_text())

class Builder(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(s.metadata(fixture()),VERS)
    def test_order(self):
        self.assertRaises(s.Stop,s.metadata,fixture(s.CTL[::-1]))
    def test_missing(self):
        self.assertRaises(s.Stop,s.metadata,fixture(s.CTL[:-1]))
    def test_wrong_cpu(self):
        self.assertRaises(s.Stop,s.metadata,fixture(sub=0))
    def test_fat(self):
        t=fixture()
        fat=s.words(0xcafebabe,1,18,10,4096,len(t),12).ljust(4096,s.ZERO)+t
        self.assertEqual(s.metadata(fat),VERS)
        self.assertRaises(s.Stop,s.metadata,fat[:-1])
    def test_versions(self):
        for key,indices in s.PROBES:
            a=s.build(indices,VERS)
            self.assertEqual(len(a),12288)
            self.assertEqual(s.header(a,2)[0],0)
            pos=28
            got=[]
            for i in range(s.struct.unpack_from(">I",a,16)[0]):
                cmd,n=s.struct.unpack_from(">II",a,pos)
                if cmd==12:got.append(s.struct.unpack_from(">III",a,pos+12))
                if cmd==5:self.assertEqual(s.struct.unpack_from(">I",a,pos+16)[0],4096+s.ENTRY)
                pos+=n
            self.assertLessEqual(pos,s.ENTRY)
            self.assertEqual(got,[VERS[i] for i in indices+(4,5)])
            self.assertEqual(a[s.MESSAGE:s.MESSAGE+len(s.MARK)],b"S180 marker\n")
            self.assertEqual(a[s.ENTRY:s.ENTRY+40],s.marker())
    def test_fixed_cases(self):
        self.assertRaises(s.Stop,s.build,(3,1),VERS)
        self.assertRaises(s.Stop,s.build,(),VERS[:1])
    def test_output(self):
        files=s.payload(str(HERE),IMAGES)
        self.assertEqual([k for k,b in files],list(s.NAMES)+["c.sh"])
        self.assertEqual(len(set(b for k,b in files)),9)
        self.assertRaises(s.Stop,s.payload,str(HERE),IMAGES[:-1])
    def test_private_set(self):
        self.assertEqual(tuple(name for name,rel in s.PRIVATE),s.NAMES)
        self.assertEqual(len(set(s.NAMES)),8)
        self.assertTrue(all(rel in dict(s.PINS) for name,rel in s.PRIVATE))
        self.assertEqual(dict(s.PRIVATE)['libz.1.dylib'],'usr/lib/libz.1.2.3.dylib')
        self.assertEqual(dict(s.PRIVATE)['libstdc++.6.dylib'],'usr/lib/libstdc++.6.0.4.dylib')
    def test_thin(self):
        for i in range(8):
            data=lib(i)
            image=s.candidate(data)
            self.assertEqual([j for j in range(len(data)) if data[j]!=image[j]],[11])
            self.assertEqual(s.header(image,6)[0],0)
            self.assertEqual(len(data),len(image))
    def test_fat_library(self):
        for i in range(8):
            data=lib(i)
            fat=s.words(0xcafebabe,2,7,3,256,64,8,18,10,4096,len(data),12).ljust(4096,s.ZERO)+data
            self.assertEqual(s.candidate(fat),s.candidate(data))
            for broken in (fat[:4096],fat[:32]+s.words(9)+fat[36:],fat[:36]+s.words(256)+fat[40:]):
                self.assertRaises(s.Stop,s.candidate,broken)
    def test_reject_other_images(self):
        raw=lib(0)
        for data in (raw[:24],fixture(),s.candidate(raw),raw[:4]+s.words(7)+raw[8:],raw[:8]+s.words(9)+raw[12:]):
            self.assertRaises(s.Stop,s.candidate,data)

class Console(unittest.TestCase):
    # Stand-in programs emit traces, without starting the real loader.
    def check(self,cmd="s181 c",mount=MOUNTS,pid=True,fail="",**env):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text().replace("DYLD_","FAKE_")
            if pid:
                src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/SaharaMount24/mount",tmp+"/mount").replace("/s79/libbsm.dylib",tmp+"/bsm").replace("/s180",tmp+"/s180").replace("/s181",tmp+"/s181")
            if fail!="bsm": (root/"bsm").touch()
            if fail!="mount":
                m=root/"mount"
                m.write_text('#!/bin/bash\nprintf "%s\\n" "$MOUNTS"\nexit "$MRC"\n')
                m.chmod(0o755)
                if fail=="link":m.rename(root/"alt");m.symlink_to("alt")
            (root/"s180").mkdir()
            (root/"s181").mkdir()
            for name in s.NAMES:
                if fail!=name:(root/"s181"/name).touch()
            if fail=="symlink":
                f=root/"s181/IOKit"
                f.unlink()
                f.symlink_to(root/"bsm")
            for name,indices in s.PROBES:
                if fail==name:continue
                f=root/"s180"/name
                f.write_text(r"""#!/bin/bash
nm=${0##*/}
if [ "$nm" = base ] && [ -f "$HOME/ran" ]; then nm=again; fi
if [ "$nm" = base ]; then touch "$HOME/ran"; fi
path=/s79:/SaharaCompat07/patched
case "$nm" in base|again) ;; *) path="$HOME/s181:$path";; esac
[ "$FAKE_LIBRARY_PATH" = "$path" ] || exit 42
[ "$FAKE_PRINT_LIBRARIES" = 1 ] && [ "$FAKE_PRINT_INITIALIZERS" = 1 ] && [ -z "$FAKE_PRINT_SEGMENTS" ] || exit 43
if [ "$nm" = "$BAD" ]; then printf '%s\n' "$OUTPUT" >&2; exit "$RC"; fi
trace() {
    if [ "$nm" != "$WHICH" ] || [ "${1##*/}" != "$SKIP" ]; then echo "dyld: loaded: $1"; fi
}
trace "$0"
for f in libSystem.B.dylib libgcc_s.1.dylib libmathCommon.A.dylib; do trace "/SaharaCompat07/patched/$f"; done
case "$nm" in
    base|again) if [ -n "$LEAK" ]; then trace "$HOME/s181/IOKit"; fi ;;
    all|edit) trace /SaharaCompat07/patched/libncurses.5.4.dylib; trace "$HOME/s181/libedit.2.dylib" ;;
esac
case "$nm" in
    io|cf|all|security)
        trace /usr/lib/libauto.dylib
        for f in CoreFoundation libobjc.A.dylib libstdc++.6.dylib libicucore.A.dylib; do trace "$HOME/s181/$f"; done ;;
esac
case "$nm" in io|all) trace "$HOME/s181/IOKit"; trace "$HOME/s181/libz.1.dylib" ;; esac
case "$nm" in security|all) trace "$HOME/s181/Security" ;; esac
if [ "$nm" != "$NOMARK" ]; then echo "S180 marker"; fi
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
        self.assertEqual(r.stdout.count("status=41 marker=yes paths=yes"),7)
        self.assertEqual(r.stdout.count("S180 marker"),1)
        self.assertIn("S181 END. All seven matched.",r.stdout)
        for name in s.NAMES:self.assertIn('/s181/'+name,r.stdout)
    def test_trace(self):
        for name in s.NAMES+('libSystem.B.dylib','libgcc_s.1.dylib','libmathCommon.A.dylib',
                            'libncurses.5.4.dylib','libauto.dylib','all'):
            r=self.check(WHICH='all',SKIP=name)
            self.assertIn("missing trace",r.stdout)
            self.assertIn("STOP at F.",r.stdout)
    def test_control(self):
        self.assertIn("STOP at A.",self.check(LEAK="yes").stdout)
    def test_failures(self):
        for name,label in zip(["base","edit","cf","io","security","all","again"],["A","B","C","D","E","F","A2"]):
            for args in (dict(BAD=name,OUTPUT="dyld: Library not loaded: /lib",RC="133"),dict(ZERO=name),dict(NOMARK=name)):
                r=self.check(**args)
                self.assertIn("STOP at "+label+".",r.stdout)
                self.assertNotIn("S181 END.",r.stdout)
                if label!="A2":self.assertNotIn("S181 A2 ",r.stdout)
    def test_all_copies(self):
        for name in s.NAMES+("symlink",):
            self.assertIn('Missing or linked copy',self.check(fail=name).stdout)
    def test_check(self):
        self.assertEqual(self.check("s181 check").returncode,0)
    def test_commands(self):
        for c in ("s181","s181 install","s181 c extra","s181 arm","s181 bootstrap"):
            self.assertIn("Use s181 c",self.check(c).stdout)
    def test_mount(self):
        for m in ("",MOUNTS.replace("read-only","rw"),MOUNTS+"\nother on /b",MOUNTS+"\n"+MOUNTS,MOUNTS.splitlines()[0]):
            r=self.check(mount=m)
            self.assertIn("S181 STOP",r.stdout)
            self.assertNotIn("S181 A /",r.stdout)
    def test_mount_error(self):
        self.assertIn("Mount check failed",self.check(MRC="2").stdout)
    def test_wrong_identity(self):
        self.assertIn("Unexpected shell",self.check(pid=False).stdout)
    def test_environment(self):
        for name in ("FAKE_LIBRARY_PATH","FAKE_INSERT_LIBRARIES","FAKE_FRAMEWORK_PATH","FAKE_SHARED_REGION","FAKE_NO_FIX_PREBINDING","FAKE_IMAGE_SUFFIX","FAKE_FALLBACK_LIBRARY_PATH","FAKE_ROOT_PATH","FAKE_FALLBACK_FRAMEWORK_PATH"):
            self.assertIn("S181 STOP",self.check(**{name:"bad"}).stdout)
    def test_inputs(self):
        for key in ("link","bsm","mount")+tuple(dict(s.PROBES)):
            self.assertIn("S181 STOP",self.check(fail=key).stdout)
    def test_restricted_commands(self):
        raw=(HERE/"c.sh").read_text()
        for bad in ("/bin/sh","/bin/launchctl","/sbin/launchd","/dev/console","/etc/profile"," -i ","exec "):
            self.assertNotIn(bad,raw)
