"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage178 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
class Pair(unittest.TestCase):
    def test_script(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"c.sh"
            f.write_text("changed")
            self.assertRaises(s.Stop,s.payload,d)
            f.unlink()
            f.symlink_to(HERE/"c.sh")
            self.assertRaises(s.Stop,s.payload,d)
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
        self.folder=self.root/"s178"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"preflight",return_value=(self.key,42)),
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
        for reply in ("n\n","N\n","no\n","\n","","y extra\n","ADD s178 disk2s2\n","yesterday\n"):
            with patch("sys.stdin",io.StringIO(reply)), contextlib.redirect_stdout(io.StringIO()):
                self.assertRaises(s.Stop,s.stage,str(HERE),s.prompt)
            self.assertFalse(self.folder.exists())
    def test_existing_no_prompt(self):
        self.stage()
        with contextlib.redirect_stdout(io.StringIO()):
            s.stage(str(HERE),lambda word:self.fail("Prompt on verification"))
    def test_create(self):
        self.assertIn("G4 READY",self.stage())
        for n,b in s.payload(str(HERE)):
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
        self.assertRaises(OSError,s.install,self.key,s.payload(str(HERE)))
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
            f.write_bytes(data)
            f.chmod(0o755)
            pins.append((rel,s.digest(data)))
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
        self.assertIn("S178 G4 READY",self.run_stage())
        after={f:(f.stat().st_mtime_ns,f.read_bytes()) for f in self.root.rglob("*") if f.is_file()}
        path=self.root/"s178/c.sh"
        self.assertEqual(after.pop(path)[1],(HERE/"c.sh").read_bytes())
        self.assertEqual(before,after)
    def test_all_pins(self):
        for rel,h in s.PINS:
            f=self.root/rel
            data=f.read_bytes()
            f.write_bytes(b"changed")
            self.assertRaises(s.Stop,self.run_stage)
            f.write_bytes(data)
            self.assertFalse((self.root/"s178").exists())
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
        self.assertFalse((self.root/"s178").exists())
    def test_pin(self):
        wrapper=(HERE/"stage178.sh").read_text()
        self.assertIn(s.digest((HERE/"stage178.py").read_bytes()),wrapper)
        self.assertIn('"$pkg/stage178.py"',wrapper)
        self.assertIn(s.digest((HERE/"c.sh").read_bytes()),(HERE/"stage178.py").read_text())

LOADED="dyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib"
CONTROL=LOADED+"\nS178-BASH"
FAIL="dyld: incompatible cpu-subtype"
class Console(unittest.TestCase):
    def run_shell(self,command="s178 c",mount=MOUNTS,pid=True,skip="",link=False,**changes):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text()
            src=src.replace("DYLD_","MOCK_").replace("/bin/",tmp+"/").replace("/SaharaMount24/mount",tmp+"/mount")
            src=src.replace("/s79/libbsm.dylib",tmp+"/bsm")
            if pid:
                src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            for name in ("mount","bsm","bash","sh","launchctl"):
                if name==skip:continue
                f=root/name
                if link and name=="launchctl":
                    f.symlink_to("sh")
                    continue
                f.write_text("""#!/bin/bash
p=${0##*/}
if [ "$p" = mount ]; then printf '%s\\n' "$MOUNTS"; exit "$M_RC"; fi
echo "$p $*" >> "$LOG"
[ "$MOCK_LIBRARY_PATH" = /s79:/SaharaCompat07/patched ] && [ -z "$MOCK_PRINT_SEGMENTS" ] && [ "$MOCK_PRINT_INITIALIZERS" = 1 ] && [ "$MOCK_PRINT_LIBRARIES" = 1 ] || exit 3
case "$p" in
 bash)
    if [ -f "$LOG.once" ]; then printf '%s\\n' "$A2"; exit "$A2_RC"; fi
    : > "$LOG.once"
    printf '%s\\n' "$A"; exit "$A_RC" ;;
 sh) printf '%s\\n' "$B" >&2; exit "$B_RC" ;;
 launchctl) printf '%s\\n' "$C" >&2; exit "$C_RC" ;;
esac
""")
                f.chmod(0o755)
            log=root/"log"
            env=dict(PATH="/bin:/usr/bin",LOG=str(log),MOCK_LIBRARY_PATH="/SaharaCompat07/patched",
                     MOCK_SHARED_REGION="avoid",MOCK_NO_FIX_PREBINDING="1",MOCK_PRINT_SEGMENTS="1",MOUNTS=mount,M_RC="0",
                     A=CONTROL,A2=CONTROL,A_RC="0",A2_RC="0",B=FAIL,B_RC="133",C=FAIL,C_RC="133")
            env.update(changes)
            r=subprocess.run(["bash","-c",src+"\n"+command+'\nrc=$?; echo kept=$MOCK_LIBRARY_PATH,$MOCK_PRINT_SEGMENTS; exit "$rc"'],
                env=env,timeout=4,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            self.calls=log.read_text().splitlines() if log.exists() else []
            self.assertIn("kept="+env["MOCK_LIBRARY_PATH"]+",1",r.stdout)
            return r
    def test_sequence(self):
        r=self.run_shell()
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertIn("S178 END.",r.stdout)
        self.assertEqual(r.stdout.count("subtype-only=yes"),2)
        self.assertIn("S178 status/subtype-only A=0/no B=133/yes C=133/yes A2=0/no",r.stdout)
        a="bash --noprofile --norc -c echo S178-BASH"
        self.assertEqual(self.calls,[a,"sh -c echo S178-SH","launchctl help",a])
    def test_check_alias(self):
        self.assertEqual(self.run_shell("s178 check").returncode,0)
    def test_command(self):
        for c in ("s178","s178 arm","s178 c more","s178 bootstrap","s178 s"):
            self.assertEqual(self.run_shell(c).returncode,2)
            self.assertFalse(self.calls)
    def test_mounts(self):
        for m in ("",MOUNTS.replace("read-only","rw"),MOUNTS+"\nother on /a",MOUNTS+"\n"+MOUNTS,MOUNTS.splitlines()[0]):
            self.assertEqual(self.run_shell(mount=m).returncode,2)
            self.assertFalse(self.calls)
    def test_mount_error(self):
        self.assertEqual(self.run_shell(M_RC="1").returncode,2)
        self.assertFalse(self.calls)
    def test_pid(self):
        self.assertEqual(self.run_shell(pid=False).returncode,2)
        self.assertFalse(self.calls)
    def test_environment(self):
        for key in ("MOCK_SHARED_REGION","MOCK_NO_FIX_PREBINDING","MOCK_LIBRARY_PATH","MOCK_INSERT_LIBRARIES","MOCK_FRAMEWORK_PATH"):
            self.assertEqual(self.run_shell(**{key:"other"}).returncode,2)
            self.assertFalse(self.calls)
    def test_missing(self):
        for f in ("bsm","bash","launchctl","sh","mount"):
            self.assertEqual(self.run_shell(skip=f).returncode,2)
            self.assertFalse(self.calls)
    def test_link(self):
        self.assertEqual(self.run_shell(link=True).returncode,2)
        self.assertFalse(self.calls)
    def test_control(self):
        for options in (dict(A="S178-BASH"),dict(A=LOADED),dict(A_RC="133")):
            self.assertIn("STOP at A.",self.run_shell(**options).stdout)
            self.assertEqual(len(self.calls),1)
    def test_wrong_failure(self):
        for opts in (dict(B_RC="1"),dict(B="other"),dict(B=LOADED+"\n"+FAIL),dict(B="dyld: Library not loaded")):
            self.assertIn("STOP at B.",self.run_shell(**opts).stdout)
            self.assertEqual(len(self.calls),2)
    def test_help_failure(self):
        self.assertIn("STOP at C.",self.run_shell(C="dyld: Library not loaded").stdout)
        self.assertEqual(len(self.calls),3)
    def test_final(self):
        self.assertIn("STOP at A2.",self.run_shell(A2_RC="1").stdout)
    def test_both_run(self):
        r=self.run_shell(B=LOADED+"\nS178-SH",B_RC="0",C=LOADED+"\nhelp",C_RC="0")
        self.assertEqual(r.returncode,0)
        self.assertNotIn("subtype-only=yes",r.stdout)
    def test_help_no_library(self):
        self.assertIn("STOP at C.",self.run_shell(C="help",C_RC="0").stdout)
