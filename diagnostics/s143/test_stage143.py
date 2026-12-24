"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage143 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
class Pair(unittest.TestCase):
    def test_payload(self):
        self.assertEqual(s.payload(str(HERE)),(("c.sh",(HERE/"c.sh").read_bytes()),))
    def test_reference_paths(self):
        self.assertEqual([name for name,h in s.PAIR142],["s142/p00","s142/p10","s142/c.sh"])
        self.assertTrue(all(len(h)==64 for name,h in s.PAIR142))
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

class Staging(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.folder=self.root/"s143"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"ROOT",str(self.root)),patch.object(s,"target",return_value=self.key),
                  patch.object(s,"guard",return_value=(self.key,42))):
            p.start()
            self.addCleanup(p.stop)
    def stage(self,answer=True):
        log=io.StringIO()
        with contextlib.redirect_stdout(log):
            s.stage(str(HERE),lambda word:answer and word=="ADD s143 disk2s2")
        return log.getvalue()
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
        with patch.object(s,"guard",side_effect=[(self.key,42),(self.key,43)]):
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

class Console(unittest.TestCase):
    def probe(self,rc=41,out="S141 marker",mount=MOUNTS,a=41,command="s143 check",identity=True,region="avoid",last=41):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text()
            src=src.replace("/s142/",tmp+"/").replace("/SaharaMount24/mount",tmp+"/mount")
            src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            m=root/"mount"
            m.write_text("#!/bin/bash\nprintf '%s\\n' '"+mount+"'\n")
            m.chmod(0o755)
            f=root/"p00"
            f.write_text("""#!/bin/bash
echo "${DYLD_LIBRARY_PATH-unset} $DYLD_SHARED_REGION $DYLD_NO_FIX_PREBINDING $DYLD_PRINT_LIBRARIES ${DYLD_PRINT_SEGMENTS-unset} ${DYLD_PRINT_INITIALIZERS-unset}" >> "$TRACE"
if [ -z "${DYLD_LIBRARY_PATH+x}" ]; then
    printf '%s\\n' "$OUTPUT" >&2
    exit "$B"
fi
echo 'dyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib' >&2
echo 'S141 marker'
if [ -f "$TRACE.once" ]; then exit "$LAST"; fi
: > "$TRACE.once"
exit "$A"
""")
            f.chmod(0o755)
            t=root/"trace"
            env={"PATH":"/usr/bin:/bin","DYLD_LIBRARY_PATH":"/SaharaCompat07/patched" if identity else "",
                 "DYLD_SHARED_REGION":region,"DYLD_NO_FIX_PREBINDING":"1","DYLD_PRINT_SEGMENTS":"1",
                 "DYLD_PRINT_INITIALIZERS":"1","A":str(a),"B":str(rc),"LAST":str(last),"OUTPUT":out,"TRACE":str(t)}
            # Use inert host variable names even if the test runs on a Mac.
            env={k.replace('DYLD_','MOCK_'):v for k,v in env.items()}
            src=src.replace('DYLD_','MOCK_')
            f.write_text(f.read_text().replace('DYLD_','MOCK_'))
            command+="\ncode=$?; echo parent=$MOCK_LIBRARY_PATH,$MOCK_PRINT_SEGMENTS; exit $code"
            result=subprocess.run(["bash","-c",src+"\n"+command],env=env,stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,text=True,timeout=6)
            self.trace=t.read_text().splitlines() if t.exists() else []
            return result
    def test_only_path(self):
        r=self.probe()
        self.assertEqual(r.returncode,0,r.stdout)
        row=" avoid 1 1 unset unset"
        self.assertEqual(self.trace,[x+row for x in ("/SaharaCompat07/patched","unset","/SaharaCompat07/patched")])
        self.assertIn("parent=/SaharaCompat07/patched,1",r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes"),3)
    def test_loader_error(self):
        r=self.probe(133,"dyld: incompatible cpu-subtype")
        self.assertIn("S143 B status=133 marker=no",r.stdout)
        self.assertIn("S143 A2 status=41 marker=yes",r.stdout)
        self.assertIn("S143 END",r.stdout)
    def test_loaded(self):
        r=self.probe(41,"dyld: loaded: /usr/lib/libSystem.B.dylib\nS141 marker")
        self.assertIn("S143 B status=41 marker=yes",r.stdout)
    def test_unknown(self):
        r=self.probe(132,"other failure")
        self.assertIn("other failure",r.stdout)
        self.assertIn("S143 B status=132 marker=no",r.stdout)
        self.assertIn("S143 A2",r.stdout)
    def test_marker(self):
        for out in ('no S141 marker','S141 marker missing',''):
            self.assertIn("S143 B status=41 marker=no",self.probe(41,out).stdout)
    def test_control(self):
        r=self.probe(a=133)
        self.assertNotIn("S143 B ",r.stdout)
        self.assertNotIn("S143 END",r.stdout)
        self.assertEqual(len(self.trace),1)
    def test_recovery(self):
        r=self.probe(last=2)
        self.assertNotIn("S143 END",r.stdout)
        self.assertIn("S143 STOP",r.stdout)
    def test_mounts(self):
        for value in ("",MOUNTS.replace("read-only","read-write"),MOUNTS+"\nother",MOUNTS+"\n"+MOUNTS):
            r=self.probe(mount=value)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_environment(self):
        for kwargs in (dict(identity=False),dict(region=""),dict(command="s143 acc")):
            r=self.probe(**kwargs)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
if __name__=="__main__":
    unittest.main()
