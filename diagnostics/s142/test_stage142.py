"""Offline only. Uses temporary directories and stand-in Bash programs."""
import contextlib,io,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import stage142 as s

HERE=Path(__file__).resolve().parent
MOUNTS="root_device on / (hfs, local, read-only, journaled)\ndevfs on /dev (devfs, local)"
class Pair(unittest.TestCase):
    def test_markers(self):
        files=s.payload(str(HERE))
        self.assertEqual([k for k,v in files],["p00","p10","c.sh"])
        a,b=files[0][1],files[1][1]
        self.assertEqual([i for i in range(len(a)) if a[i]!=b[i]],[11])
        self.assertEqual(s.header(a,2),(0,[s.LOADER,s.SYSTEM]))
        self.assertEqual(s.header(b,2),(10,[s.LOADER,s.SYSTEM]))
        self.assertEqual((s.digest(a),s.digest(b)),s.PAIR)
    def test_verify_fails(self):
        a,b=s.build(0),s.build(10)
        for bad in (a,b[:-1],b[:400]+b"x"+b[401:]):
            self.assertRaises(s.Stop,s.verify,a,bad)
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
        self.folder=self.root/"s142"
        self.key=("disk2s2","FireWire",self.root.stat().st_dev,123)
        for p in (patch.object(s,"ROOT",str(self.root)),patch.object(s,"target",return_value=self.key),
                  patch.object(s,"guard",return_value=(self.key,42))):
            p.start()
            self.addCleanup(p.stop)
    def stage(self,answer=True):
        log=io.StringIO()
        with contextlib.redirect_stdout(log):
            s.stage(str(HERE),lambda word:answer and word=="ADD s142 disk2s2")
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
        f=self.folder/"p10"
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
    def probe(self,rc=41,out="S141 marker",mount=MOUNTS,a=41,command="s142 check",identity=True):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=(HERE/"c.sh").read_text()
            src=src.replace("/s142/",tmp+"/").replace("/SaharaMount24/mount",tmp+"/mount")
            src=src.replace('"$$" != 2','"2" != 2').replace('"$PPID" != 1','"1" != 1')
            for name,val,status in [("mount",mount,0),("p00","S141 marker",a),("p10",out,rc)]:
                f=root/name
                f.write_text("#!/bin/bash\nprintf '%s\\n' '"+val+"'\nexit "+str(status)+"\n")
                f.chmod(0o755)
            env={"PATH":"/usr/bin:/bin","DYLD_LIBRARY_PATH":"/SaharaCompat07/patched" if identity else ""}
            return subprocess.run(["bash","-c",src+"\n"+command],env=env,stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,text=True,timeout=6)
    def test_both(self):
        r=self.probe()
        self.assertEqual(r.returncode,0,r.stdout)
        self.assertEqual(r.stdout.count("status=41"),3)
        self.assertIn("S142 END",r.stdout)
    def test_loader(self):
        r=self.probe(133,"dyld: incompatible cpu-subtype")
        self.assertIn("S142 B status=133",r.stdout)
        self.assertIn("S142 A2 status=41",r.stdout)
        self.assertIn("S142 END",r.stdout)
    def test_wrong_status(self):
        for rc,out in ((133,""),(0,"S141 marker"),(41,""),(5,"dyld: incompatible cpu-subtype")):
            r=self.probe(rc,out)
            self.assertNotEqual(r.returncode,0)
            self.assertNotIn("S142 END",r.stdout)
    def test_control(self):
        r=self.probe(a=133)
        self.assertNotIn("S142 B ",r.stdout)
        self.assertNotIn("S142 END",r.stdout)
    def test_mounts(self):
        for value in ("",MOUNTS.replace("read-only","read-write"),MOUNTS+"\nother",MOUNTS+"\n"+MOUNTS):
            r=self.probe(mount=value)
            self.assertNotIn("S142 A ",r.stdout)
            self.assertNotEqual(r.returncode,0)
    def test_environment(self):
        for r in (self.probe(identity=False),self.probe(command="s142 acc")):
            self.assertNotIn("S142 A ",r.stdout)
            self.assertNotEqual(r.returncode,0)

if __name__=="__main__":
    unittest.main()
