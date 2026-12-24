"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage144 as s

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
        self.folder=self.root/"s144"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"ROOT",str(self.root)),patch.object(s,"target",return_value=self.key),
                  patch.object(s,"guard",return_value=(self.key,42))):
            p.start()
            self.addCleanup(p.stop)
    def stage(self,answer=True):
        log=io.StringIO()
        with contextlib.redirect_stdout(log):
            s.stage(str(HERE),lambda word:answer and word=="ADD s144 disk2s2")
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

SUBTYPE="dyld: incompatible cpu-subtype"
LIBRARY=("dyld: loaded: /s142/p00\n"
         "dyld: Library not loaded: /usr/lib/libSystem.B.dylib\n"
         "  Referenced from: /s142/p00\n"
         "  Reason: no suitable image found.  Did find:\n"
         "    /usr/lib/libSystem.B.dylib: no matching architecture in universal wrapper")
CONTROL="dyld: loaded: /SaharaCompat07/patched/libSystem.B.dylib\nS141 marker"

class Console(unittest.TestCase):
    def probe(self,mount=MOUNTS,command="s144 check",identity=True,region="avoid",omit="",link=False,**changes):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text()
            src=src.replace("/s142/",tmp+"/").replace("/SaharaMount24/mount",tmp+"/mount")
            src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            m=root/"mount"
            m.write_text("#!/bin/bash\nprintf '%s\\n' '"+mount+"'\n")
            m.chmod(0o755)
            for name in ('p00','p10'):
                if name==omit: continue
                f=root/name
                if link and name=='p10':
                    f.symlink_to(root/'p00')
                    continue
                f.write_text("""#!/bin/bash
echo "${0##*/} ${MOCK_LIBRARY_PATH-unset} $MOCK_SHARED_REGION $MOCK_NO_FIX_PREBINDING $MOCK_PRINT_LIBRARIES ${MOCK_PRINT_SEGMENTS-unset} ${MOCK_PRINT_INITIALIZERS-unset}" >> "$TRACE"
if [ "${0##*/}" = p00 ]; then
    if [ -z "${MOCK_LIBRARY_PATH+x}" ]; then
        printf '%s\\n' "$B_OUT" >&2; exit "$B_RC"
    fi
    if [ -f "$TRACE.once" ]; then
        printf '%s\\n' "$A2_OUT"; exit "$A2_RC"
    fi
    : > "$TRACE.once"
    printf '%s\\n' "$A_OUT"; exit "$A_RC"
fi
if [ -z "${MOCK_LIBRARY_PATH+x}" ]; then
    printf '%s\\n' "$C_OUT" >&2; exit "$C_RC"
fi
printf '%s\\n' "$D_OUT" >&2; exit "$D_RC"
""")
                f.chmod(0o755)
            t=root/"trace"
            env={"PATH":"/usr/bin:/bin","MOCK_LIBRARY_PATH":"/SaharaCompat07/patched" if identity else "",
                 "MOCK_SHARED_REGION":region,"MOCK_NO_FIX_PREBINDING":"1","MOCK_PRINT_SEGMENTS":"1",
                 "MOCK_PRINT_INITIALIZERS":"1","TRACE":str(t),
                 "A_OUT":CONTROL,"A2_OUT":CONTROL,"A_RC":"41","A2_RC":"41",
                 "B_OUT":LIBRARY,"B_RC":"133","C_OUT":SUBTYPE,"C_RC":"133","D_OUT":SUBTYPE,"D_RC":"133"}
            env.update(changes)
            src=src.replace('DYLD_','MOCK_')
            command+="\ncode=$?; echo parent=$MOCK_LIBRARY_PATH,$MOCK_PRINT_SEGMENTS; exit $code"
            r=subprocess.run(["bash","-c",src+"\n"+command],env=env,stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT,text=True,timeout=6)
            self.trace=t.read_text().splitlines() if t.exists() else []
            return r
    def test_matrix(self):
        r=self.probe()
        self.assertEqual(r.returncode,0,r.stdout)
        row=" avoid 1 1 unset unset"
        self.assertEqual(self.trace,[x+row for x in ("p00 /SaharaCompat07/patched","p00 unset","p10 unset",
                         "p10 /SaharaCompat07/patched","p00 /SaharaCompat07/patched")])
        self.assertIn("parent=/SaharaCompat07/patched,1",r.stdout)
        self.assertEqual(r.stdout.count("status=41 marker=yes"),2)
        self.assertIn("S144 END",r.stdout)
    def test_different_errors(self):
        r=self.probe()
        self.assertIn(LIBRARY+"\nS144 B status=133 marker=no",r.stdout)
        for lab in "CD":
            self.assertIn(SUBTYPE+"\nS144 "+lab+" status=133 marker=no",r.stdout)
    def test_alternate(self):
        r=self.probe(C_OUT=LIBRARY)
        self.assertIn(LIBRARY+"\nS144 C status=133 marker=no",r.stdout)
    def test_marker(self):
        for out in ('no S141 marker','S141 marker missing',''):
            self.assertIn("S144 C status=41 marker=no",self.probe(C_RC='41',C_OUT=out).stdout)
    def test_success(self):
        r=self.probe(C_RC="41",C_OUT="S141 marker")
        self.assertIn("S144 C status=41 marker=yes",r.stdout)
        self.assertIn("S144 END",r.stdout)
    def test_unknown(self):
        r=self.probe(C_RC="132",C_OUT="other failure")
        self.assertIn("other failure\nS144 C status=132 marker=no",r.stdout)
        self.assertIn("S144 A2",r.stdout)
    def test_control(self):
        for kwargs in (dict(A_RC="133"),dict(A_OUT="S141 marker"),dict(A_OUT=CONTROL[:-1])):
            r=self.probe(**kwargs)
            self.assertNotIn("S144 B ",r.stdout)
            self.assertNotIn("S144 END",r.stdout)
            self.assertEqual(len(self.trace),1)
    def test_recovery(self):
        r=self.probe(A2_RC="2")
        self.assertNotIn("S144 END",r.stdout)
        self.assertIn("S144 STOP",r.stdout)
    def test_mounts(self):
        for value in ("",MOUNTS.replace("read-only","read-write"),MOUNTS+"\nother",MOUNTS+"\n"+MOUNTS):
            r=self.probe(mount=value)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_environment(self):
        for kwargs in (dict(identity=False),dict(region=""),dict(command="s144 acc"),dict(MOCK_NO_FIX_PREBINDING="0")):
            r=self.probe(**kwargs)
            self.assertFalse(self.trace)
            self.assertNotEqual(r.returncode,0)
    def test_inputs(self):
        for kwargs in (dict(omit='p00'),dict(omit='p10'),dict(link=True)):
            self.assertNotEqual(self.probe(**kwargs).returncode,0)
            self.assertFalse(self.trace)
if __name__=="__main__":
    unittest.main()
