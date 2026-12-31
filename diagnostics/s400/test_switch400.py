"""Run on a development host only. All switch tests use temporary files."""
import contextlib, io, os, stat, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import startup400 as p

HERE=Path(__file__).resolve().parent

class Terminal(io.StringIO):
    def isatty(self):return True

class Trial(unittest.TestCase):
    def setUp(self):
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.stack=stack
        tmp=stack.enter_context(tempfile.TemporaryDirectory())
        root=Path(tmp)
        sb=root/"sbin"
        sb.mkdir()
        stack.callback(os.chdir,os.getcwd())
        os.chdir(sb)
        self.key=("disk2s10","FireWire",sb.stat().st_dev,sb.stat().st_ino)
        self.original=b"original"
        self.sup=b"a"*8192
        self.copy=b"c"*152656
        self.boot=p.image_check()
        self.write(p.ACTIVE,self.sup)
        self.write(p.ORIGINAL,self.original)
        self.inode=os.stat(p.ACTIVE).st_ino
        self.output=stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(patch.object(p,"target",lambda:self.key))
        self.mock=stack.enter_context(patch.multiple(p,ROOT=str(root),SUP=p.digest(self.sup),
                APPLE=p.digest(self.original),sync_disk=lambda:None,
                baseline400=lambda key:None,trial_launchd=lambda data:self.copy,
                verify_ld=lambda data:p.need(data==self.copy,"bad ld") or True,
                verify_ctl=lambda data:p.need(data==b"ctl","bad ctl") or True,
                final_inputs=lambda key:None,
                sources400=lambda key:(p.checked("sbin/"+p.ORIGINAL,key[2],p.APPLE) and self.copy,b"ctl")))
    def write(self,path,data):
        Path(path).write_bytes(data)
        os.chmod(path,0o755)
    def go(self,op,answer="y"):
        with patch("sys.stdin",Terminal(answer+"\n")):
            p.switch(op,self.key)
    def expect(self,name):
        self.assertEqual(p.state(self.key)[0],name)
    def restored(self):
        self.expect("BASELINE")
        self.assertFalse(os.path.lexists("../s400"))
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.sup)
        self.assertEqual(os.stat(p.ACTIVE).st_ino,self.inode)
        self.assertEqual(os.stat(p.ACTIVE).st_nlink,1)
        self.assertFalse(any(os.path.lexists(x) for x in (p.BACKUP,p.CANDIDATE,p.STAGE,p.MARKER)))
    def test_default(self):
        for a in ("check","status","restore"):
            self.go(a)
            self.restored()
        self.assertNotIn("Proceed?",self.output.getvalue())
    def test_roundtrip(self):
        self.go("arm")
        self.expect("ARMED")
        self.assertEqual(Path(p.CANDIDATE).read_bytes(),self.copy)
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.boot)
        self.assertEqual(os.stat(p.BACKUP).st_ino,self.inode)
        for a in ("arm","check"):
            self.assertRaises(p.Stop,self.go,a)
        self.go("status")
        self.expect("ARMED")
        self.go("restore")
        self.restored()
        self.assertEqual(Path(p.ORIGINAL).read_bytes(),self.original)
    def test_refuse(self):
        for ans in ("n","","no","okay","y extra","ADD","YEA"):
            self.assertRaises(p.Stop,self.go,"arm",ans)
            self.restored()
        self.go("arm","Y")
        self.assertRaises(p.Stop,self.go,"restore","n")
        self.expect("ARMED")
    def test_no_tty(self):
        with patch("sys.stdin",io.StringIO("y\n")):
            self.assertRaises(p.Stop,p.switch,"arm",self.key)
        self.restored()
    def test_wrong_action(self):
        self.assertRaises(p.Stop,self.go,"install")
        self.restored()
    def test_unexpected_links(self):
        for item in (p.BACKUP,p.CANDIDATE,p.STAGE,p.MARKER):
            Path(item).symlink_to(p.ORIGINAL)
            self.assertRaises(p.Stop,self.go,"arm")
            self.assertTrue(Path(item).is_symlink())
            os.unlink(item)
        os.link(p.ACTIVE,"other")
        self.assertRaises(p.Stop,self.go,"arm")
    def test_collisions(self):
        for item in (p.BACKUP,p.CANDIDATE,p.STAGE,p.MARKER):
            self.write(item,b"unrelated")
            for op in ("arm","restore"):
                self.assertRaises(p.Stop,self.go,op)
            self.assertEqual(Path(item).read_bytes(),b"unrelated")
            os.unlink(item)
            self.restored()
    def test_lock_out_other_trial(self):
        for name in (p.SAVE,p.TEMP,"launchd.s170","Sahara-170-saved-supervisor","Sahara-170-staging","../s212","../s210","launchd.s210","lctl.210","Sahara-210-staging","Sahara-210-saved-supervisor","Sahara-130-staging","Sahara-130-saved-supervisor","../s126"):
            self.write(name,b"x")
            self.assertRaises(p.Stop,self.go,"arm")
            os.unlink(name)
            self.restored()
    def test_restore_independent(self):
        self.go("arm")
        os.unlink(p.ORIGINAL)
        with patch.object(p,"guard",side_effect=AssertionError):
            self.go("restore")
        self.restored()
    def test_lost_companion(self):
        self.go("arm")
        os.unlink(p.CANDIDATE)
        self.expect("RESTORE_ONLY")
        self.go("restore")
        self.restored()
    def test_lost_marker(self):
        self.go("arm")
        self.assertEqual(Path(p.MARKER).read_bytes(),p.marker_check())
        os.unlink(p.MARKER)
        self.expect("RESTORE_ONLY")
        self.go("restore")
        self.restored()
    def test_unknown_marker(self):
        self.go("arm")
        self.write(p.MARKER,b"unexpected")
        self.expect("RESTORE_ONLY")
        self.assertRaises(p.Stop,self.go,"restore")
        self.assertEqual(Path(p.MARKER).read_bytes(),b"unexpected")
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.sup)
        self.expect("REVIEW")
    def test_bad_companion(self):
        self.go("arm")
        self.write(p.CANDIDATE,b"other")
        self.expect("RESTORE_ONLY")
        self.assertRaises(p.Stop,self.go,"restore")
        self.assertEqual(Path(p.CANDIDATE).read_bytes(),b"other")
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.sup)
        self.expect("REVIEW")
    def test_unexpected_backup(self):
        self.go("arm")
        self.write(p.BACKUP,b"foreign")
        self.assertRaises(p.Stop,self.go,"restore")
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.boot)
    def test_readonly_checks(self):
        for op in ("check","status"):
            with patch.object(p,"create",side_effect=AssertionError),patch.object(os,"link",side_effect=AssertionError),patch.object(os,"rename",side_effect=AssertionError),patch.object(os,"unlink",side_effect=AssertionError):
                self.go(op)
        self.restored()
    def test_changed_device(self):
        def change(action,identity):
            p.target=lambda:("disk3s10",)+identity[1:]
        with patch.object(p,"confirm",change),patch.object(p,"target",lambda:self.key):
            self.assertRaises(p.Stop,self.go,"arm")
        self.restored()
    def test_changed_original(self):
        with patch.object(p,"confirm",lambda a,b:self.write(p.ORIGINAL,b"other")):
            self.assertRaises(p.Stop,self.go,"arm")
        self.restored()
    def test_changed_after_arm(self):
        self.go("arm")
        with patch.object(p,"confirm",lambda a,b:self.write(p.ACTIVE,b"unknown")):
            self.assertRaises(p.Stop,self.go,"restore")
        self.assertEqual(Path(p.ACTIVE).read_bytes(),b"unknown")
        self.assertEqual(Path(p.BACKUP).read_bytes(),self.sup)
    def test_fail_during_arm(self):
        for n in range(6):
            with patch.object(p,"sync_disk",side_effect=[None]*n+[OSError()]):
                self.assertRaises(OSError,self.go,"arm")
            self.expect("INTERRUPTED" if n<5 else "ARMED")
            self.go("restore")
            self.restored()
    def test_fail_during_restore(self):
        for n in range(4):
            self.go("arm")
            with patch.object(p,"sync_disk",side_effect=[None]*n+[OSError()]):
                self.assertRaises(OSError,self.go,"restore")
            self.expect("INTERRUPTED" if n<3 else "BASELINE")
            self.go("restore")
            self.restored()
    def test_interrupted_cleanup(self):
        for n in range(4):
            with patch.object(p,"sync_disk",side_effect=[None]*3+[OSError()]):
                self.assertRaises(OSError,self.go,"arm")
            with patch.object(p,"sync_disk",side_effect=[None]*n+[OSError()]):
                self.assertRaises(OSError,self.go,"restore")
            self.go("restore")
            self.restored()
    def test_truncated_write(self):
        with patch.object(os,"write",return_value=0):
            self.assertRaises(p.Stop,self.go,"arm")
        self.expect("REVIEW")
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.sup)
        self.assertRaises(p.Stop,self.go,"restore")
    def test_short_writes(self):
        real=os.write
        with patch.object(os,"write",lambda fd,data:real(fd,data[:4095])):
            self.go("arm")
        self.expect("ARMED")
        self.go("restore")
        self.restored()
    def test_exclusive_creation(self):
        self.write(p.CANDIDATE,b"unrelated")
        self.assertRaises(OSError,p.create,p.CANDIDATE,self.copy)
        self.assertRaises(p.Stop,p.create,p.ACTIVE,self.copy)
        self.assertEqual(Path(p.CANDIDATE).read_bytes(),b"unrelated")
    def test_wrong_directory(self):
        os.chdir("..")
        self.assertRaises(p.Stop,self.go,"arm")
    def test_mount_selection(self):
        table="/dev/disk0s2 on / (hfs, local)\n/dev/disk2s10 on "+p.ROOT+" (hfs, local)"
        self.assertEqual(p.identify(table,[]),"disk2s10")
        for m in (table.replace("disk2","disk0"),table.replace("hfs","msdos"),table+"\n"+table):
            self.assertRaises(p.Stop,p.identify,m,[])
        self.assertRaises(p.Stop,p.identify,table,["SorbetG3-Test 1"])
        self.assertRaises(p.Stop,p.external,"Protocol: SATA")
        self.assertRaises(p.Stop,p.external,"Protocol: FireWire\nInternal: Yes")
        self.assertRaises(p.Stop,p.disk_guard,("disk2s10","USB")+self.key[2:])
    def test_external_backup(self):
        desktop=Path.cwd().parent
        # The fixture lives on a temporary filesystem. Model the internal disk.
        original_stat=os.stat
        self.stack.enter_context(patch.object(os,"stat",lambda path,*a,**k:
            original_stat(desktop if path=="/" else path,*a,**k)))
        folder=desktop/"Sahara-Recovery-390"
        folder.mkdir(mode=0o700)
        f=folder/"supervisor.bin"
        f.write_bytes(self.sup)
        f.chmod(0o600)
        p.desktop400(str(desktop))
        f.write_bytes(self.sup+b"x")
        self.assertRaises(p.Stop,p.desktop400,str(desktop))
        f.unlink()
        f.symlink_to(Path.cwd()/p.ACTIVE)
        self.assertRaises(p.Stop,p.desktop400,str(desktop))
    def test_collision400(self):
        Path("../s400").mkdir()
        self.assertRaises(p.Stop,self.go,"arm")
        self.assertTrue(Path("../s400").is_dir())
    def test_private_files(self):
        self.go("arm")
        self.assertEqual(Path("../s400/h").read_bytes(),p.build_console(2))
        Path("../s400/h").unlink()
        self.expect("RESTORE_ONLY")
        self.go("restore")
        self.restored()
    def test_foreign_files(self):
        self.go("arm")
        foreign=Path("../s400/foreign")
        foreign.write_bytes(b"keep")
        self.expect("RESTORE_ONLY")
        self.assertRaises(p.Stop,self.go,"restore")
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.sup)
        self.assertEqual(foreign.read_bytes(),b"keep")
    def test_aliased_helper(self):
        self.go("arm")
        h=Path("../s400/h")
        h.unlink()
        h.symlink_to(Path.cwd()/p.ORIGINAL)
        self.expect("RESTORE_ONLY")
        self.assertRaises(p.Stop,self.go,"restore")
        self.assertTrue(h.is_symlink())
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.sup)
    def test_bad_ctl(self):
        self.go("arm")
        self.write("../s400/launchctl",b"bad")
        self.expect("RESTORE_ONLY")
        self.assertRaises(p.Stop,self.go,"restore")
        self.assertEqual(Path(p.ACTIVE).read_bytes(),self.sup)
        self.assertEqual(Path("../s400/launchctl").read_bytes(),b"bad")
    def test_wrapper(self):
        data=(HERE/"startup400.py").read_bytes()
        self.assertLess(len(data),262145)
        wrapper=(HERE/"stage400.sh").read_text()
        self.assertIn(p.digest(data),wrapper)
        self.assertIn('action="${1:-check}"',wrapper)

if __name__=="__main__":unittest.main()
