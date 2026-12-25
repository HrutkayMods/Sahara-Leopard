"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage180 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
VERS=tuple((2,0x110000+i,0x10000+i) for i in range(6))
def fixture(paths=s.CTL,sub=10):
    table=s.request(14,s.LOADER)+b"".join(s.request(12,p,v) for p,v in zip(paths,VERS))
    return s.words(0xfeedface,18,sub,2,len(paths)+1,len(table),0)+table

class Pair(unittest.TestCase):
    def test_script(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"c.sh"
            f.write_text("changed")
            self.assertRaises(s.Stop,s.payload,d,VERS)
            f.unlink()
            f.symlink_to(HERE/"c.sh")
            self.assertRaises(s.Stop,s.payload,d,VERS)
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
        self.folder=self.root/"s180"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"preflight",return_value=((self.key,42),VERS)),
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
        for reply in ("n\n","N\n","no\n","\n","","y extra\n","ADD s180 disk2s2\n","yesterday\n"):
            with patch("sys.stdin",io.StringIO(reply)), contextlib.redirect_stdout(io.StringIO()):
                self.assertRaises(s.Stop,s.stage,str(HERE),s.prompt)
            self.assertFalse(self.folder.exists())
    def test_existing_no_prompt(self):
        self.stage()
        with contextlib.redirect_stdout(io.StringIO()):
            s.stage(str(HERE),lambda word:self.fail("Prompt on verification"))
    def test_create(self):
        self.assertIn("G4 READY",self.stage())
        for n,b in s.payload(str(HERE),VERS):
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
        self.assertRaises(OSError,s.install,self.key,s.payload(str(HERE),VERS))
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
            f.write_bytes(data)
            f.chmod(0o755)
            pins.append((rel,s.digest(data)))
        for path,target in ((s.ZLIB,"libz.1.2.3.dylib"),(s.CXX,"libstdc++.6.0.4.dylib")):
            (self.root/path).symlink_to(target)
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
        self.assertIn("S180 G4 READY",self.run_stage())
        after={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        for name,blob in s.payload(str(HERE),VERS):
            self.assertEqual(after.pop(self.root/"s180"/name)[1],blob)
        self.assertEqual(before,after)
    def test_wrong_alias(self):
        (self.root/s.ZLIB).unlink()
        (self.root/s.ZLIB).symlink_to("libz.1.2.4.dylib")
        self.assertRaises(s.Stop,self.run_stage)
    def test_override(self):
        (self.root/"s79/IOKit").touch()
        self.assertRaises(s.Stop,self.run_stage)
    def test_not_executable(self):
        self.run_stage()
        (self.root/"s180/edit").chmod(0o644)
        self.assertRaises(s.Stop,self.run_stage)
    def test_all_pins(self):
        for rel,h in s.PINS:
            f=self.root/rel
            data=f.read_bytes()
            f.write_bytes(b"changed")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(data)
            self.assertFalse((self.root/"s180").exists())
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
        self.assertFalse((self.root/"s180").exists())
    def test_pin(self):
        wrapper=(HERE/"stage180.sh").read_text()
        self.assertIn(s.digest((HERE/"stage180.py").read_bytes()),wrapper)
        self.assertIn('"$pkg/stage180.py"',wrapper)
        self.assertIn(s.digest((HERE/"c.sh").read_bytes()),(HERE/"stage180.py").read_text())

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
        files=s.payload(str(HERE),VERS)
        self.assertEqual([k for k,b in files],['base','io','cf','edit','security','all','c.sh'])
        self.assertEqual(len(set(b for k,b in files)),7)
        self.assertEqual(len(set(b[s.ENTRY:] for k,b in files[:-1])),1)

class Console(unittest.TestCase):
    # The shell parser runs on host Bash. Stand-ins return scripted dyld output.
    def check(self,cmd="s180 c",mount=MOUNTS,pid=True,fail="",**env):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text().replace("DYLD_","FAKE_")
            if pid:
                src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            src=src.replace("/SaharaMount24/mount",tmp+"/mount").replace("/s79/libbsm.dylib",tmp+"/bsm").replace("/s180/",tmp+"/")
            if fail!="bsm": (root/"bsm").touch()
            if fail!="mount":
                m=root/"mount"
                m.write_text('#!/bin/bash\nprintf "%s\\n" "$MOUNTS"\nexit "$MRC"\n')
                m.chmod(0o755)
                if fail=="link":m.rename(root/"alt");m.symlink_to("alt")
            for name,indices in s.PROBES:
                if fail==name:continue
                f=root/name
                f.write_text(r"""#!/bin/bash
[ "$FAKE_LIBRARY_PATH" = /s79:/SaharaCompat07/patched ] || exit 42
[ "$FAKE_PRINT_LIBRARIES" = 1 ] || exit 43
[ -z "$FAKE_PRINT_SEGMENTS$FAKE_PRINT_INITIALIZERS" ] || exit 44
nm=${0##*/}
if [ "$nm" = base ] && [ -f "$HOME/ran" ]; then nm=again; fi
if [ "$nm" = base ]; then touch "$HOME/ran"; fi
if [ "$nm" = "$BAD" ]; then printf '%s\n' "${OUTPUT//@/$0}" >&2; exit "$RC"; fi
echo "dyld: loaded: $0" >&2
case "$nm" in
    base|again) dep='' ;;
    io|all) dep=/System/Library/Frameworks/IOKit.framework/Versions/A/IOKit ;;
    cf) dep=/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation ;;
    edit) dep=/usr/lib/libedit.2.dylib ;;
    security) dep=/System/Library/Frameworks/Security.framework/Versions/A/Security ;;
esac
if [ -n "$dep" ] && [ -z "$PASS" ]; then
    echo "dyld: Library not loaded: $dep"
    echo "  Referenced from: $0"
    echo "  Reason: no suitable image found.  Did find:"
    printf '\t%s: no matching architecture in universal wrapper\n' "$dep"
    exit 133
fi
echo "dyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib"
echo "dyld: loaded: /SaharaCompat07/patched/libgcc_s.1.dylib"
echo "S180 marker"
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
        self.assertEqual(r.stdout.count("status=133 arch="),5)
        self.assertEqual(r.stdout.count("status=41 marker=yes compat=yes"),2)
        for label,idx in zip("BCDEF",[0,1,2,3,0]):
            self.assertIn("S180 %s status=133 arch=%s"%(label,s.CTL[idx]),r.stdout)
        self.assertIn("S180 END. Controls matched.",r.stdout)
    def test_all_loaded(self):
        r=self.check(PASS="1")
        self.assertEqual(r.stdout.count('status=41 marker=yes'),7)
        self.assertEqual(r.returncode,0)
    def test_check(self):
        self.assertEqual(self.check("s180 check").returncode,0)
    def test_commands(self):
        for c in ("s180","s180 install","s180 c extra","s180 arm","s180 bootstrap"):
            self.assertIn("Use s180 c",self.check(c).stdout)
    def test_mount(self):
        for m in ("",MOUNTS.replace("read-only","rw"),MOUNTS+"\nother on /b",MOUNTS+"\n"+MOUNTS,MOUNTS.splitlines()[0]):
            r=self.check(mount=m)
            self.assertIn("S180 STOP",r.stdout)
            self.assertNotIn("S180 A /",r.stdout)
    def test_mount_error(self):
        self.assertIn("Mount check failed",self.check(MRC="2").stdout)
    def test_wrong_identity(self):
        self.assertIn("Unexpected shell",self.check(pid=False).stdout)
    def test_environment(self):
        for name in ("FAKE_LIBRARY_PATH","FAKE_INSERT_LIBRARIES","FAKE_FRAMEWORK_PATH","FAKE_SHARED_REGION","FAKE_NO_FIX_PREBINDING","FAKE_IMAGE_SUFFIX","FAKE_FALLBACK_LIBRARY_PATH","FAKE_ROOT_PATH","FAKE_FALLBACK_FRAMEWORK_PATH"):
            self.assertIn("S180 STOP",self.check(**{name:"bad"}).stdout)
    def test_inputs(self):
        for key in ("link","bsm","mount")+tuple(dict(s.PROBES)):
            self.assertIn("S180 STOP",self.check(fail=key).stdout)
    def test_each_stop(self):
        for key,label in zip(list(dict(s.PROBES))+["again"],["A","B","C","D","E","F","A2"]):
            r=self.check(BAD=key,OUTPUT="dyld: incompatible cpu-subtype",RC="133")
            self.assertIn("STOP at "+label+".",r.stdout)
            self.assertNotIn("S180 END.",r.stdout)
    def test_bad_diagnostic(self):
        refusal="dyld: loaded: @\ndyld: Library not loaded: /foo\n  /foo: no matching architecture in universal wrapper"
        for output in (refusal.replace("loaded: @","loaded: other"),refusal.replace("  /foo","  /bar/foo"),refusal+"\nS180 marker",refusal.replace("no matching architecture","bad")):
            r=self.check(BAD="cf",OUTPUT=output,RC="133")
            self.assertIn("STOP at C.",r.stdout)
        self.assertIn("STOP at A.",self.check(BAD="base",OUTPUT=refusal,RC="133").stdout)
        self.assertIn("STOP at D.",self.check(BAD="edit",OUTPUT=refusal,RC="41").stdout)
    def test_bad_success(self):
        ok="dyld: loaded: @\ndyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib\ndyld: loaded: /SaharaCompat07/patched/libgcc_s.1.dylib\nS180 marker"
        for word in ("marker","libgcc","libSystem","loaded: @"):
            self.assertIn("STOP at B.",self.check(BAD="io",OUTPUT=ok.replace(word,"bad"),RC="41").stdout)
        self.assertIn("STOP at B.",self.check(BAD="io",OUTPUT=ok,RC="0").stdout)
    def test_restricted_commands(self):
        raw=(HERE/"c.sh").read_text()
        for bad in ("/bin/sh","/bin/launchctl","/sbin/launchd","/dev/console","/etc/profile"," -i ","exec "):
            self.assertNotIn(bad,raw)
