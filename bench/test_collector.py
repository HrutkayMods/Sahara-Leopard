import unittest, os, stat, struct, tempfile, zipfile, pathlib,io,contextlib
from unittest.mock import patch
from pathlib import Path
import collect as c
from verify_capture import verify_capture
MOUNT='/dev/disk1s3 on /Volumes/SorbetG3-Test (hfs, local, nodev, nosuid, journaled, noowners)'
def mach(kind):
    return struct.pack('>7I',0xfeedface,18,0,kind,1,8,0)+struct.pack('>II',1,8)+os.urandom(800)
def universal(kind,order='>'):
    payload=mach(kind)
    return struct.pack(order+'12I',0xcafebabe,2,7,3,64,32,2,18,0,4096,len(payload),12).ljust(4096,b'\0')+payload
class Case(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'test volume'
        self.d=Path(self.tmp.name)/'Mac Desktop'
        self.d.mkdir()
        self.out=self.d/c.OUTPUT
        self.dev=self.d.stat().st_dev
        self.known={}
        for name in c.FILES:
            target=self.root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            if name in c.KNOWN:
                raw=('SYNTHETIC '+name).encode('ascii')
                self.known[name]=c.sha(raw)
            else:
                raw=universal(c.SYSTEM[name])
            target.write_bytes(raw)
        (self.root/'s36/unrelated').write_text("private")
        (self.root/'Users').mkdir()
        (self.root/'Users/do-not-copy').write_text("no")
        patches=patch.dict(c.KNOWN,self.known)
        patches.start()
        self.addCleanup(patches.stop)
    def run_collect(self):
        with contextlib.redirect_stdout(io.StringIO()):
            c.collect(str(self.root),str(self.d),self.dev,"test=simulated\n")
    def refused(self):
        with self.assertRaises((c.Stop, OSError)):
            self.run_collect()
        self.assertEqual(list(self.d.iterdir()),[])
    def snap(self):
        return {k:(k.stat().st_mode,k.stat().st_mtime_ns,k.read_bytes() if k.is_file() else None)
                for k in self.root.rglob('*')}
    def test_success(self):
        pre=self.snap()
        self.run_collect()
        self.assertEqual(pre,self.snap())
        self.assertEqual(len(verify_capture(self.out)),41)
        self.assertEqual(stat.S_IMODE(self.out.stat().st_mode),0o600)
        with zipfile.ZipFile(self.out) as z:
            self.assertEqual(len(z.namelist()),42)
            self.assertIsNone(z.testzip())
            for k in c.FILES:self.assertEqual(z.read('volume/'+k),(self.root/k).read_bytes())
            self.assertNotIn('volume/s36/unrelated',z.namelist())
            self.assertNotIn('volume/Users/do-not-copy',z.namelist())
        before=self.out.read_bytes()
        with self.assertRaises(c.Stop):self.run_collect()
        self.assertEqual(self.out.read_bytes(),before)
    def test_volume(self):
        for m in (MOUNT,MOUNT.replace('local','read-only, local')):
            self.assertIn('hfs',c.mount_flags(m))
        for m in ('',MOUNT.replace('hfs','apfs'),MOUNT+'\n'+MOUNT,MOUNT.replace('-Test','-Test 1'),MOUNT.replace('/dev/disk1s3','server')):
            with self.assertRaises(c.Stop):c.mount_flags(m)
        with self.assertRaises(c.Stop):c.qualify(str(self.root),str(self.d),self.dev)
    def test_missing(self):
        (self.root/'s32/cross-process').unlink()
        self.refused()
    def test_alias(self):
        p=self.root/'s36/c.sh'
        p.unlink()
        p.symlink_to(self.root/'s35/c.sh')
        self.refused()
    def test_diralias(self):
        p=self.root/'s36'
        p.rename(self.root/'old')
        p.symlink_to(self.root/'old')
        self.refused()
    def test_fifo(self):
        p=self.root/'s36/c.sh'
        p.unlink()
        os.mkfifo(p)
        self.refused()
    def test_changed(self):
        (self.root/'s36/launchd-checkpoint').write_bytes(b'changed')
        self.refused()
    def test_short(self):
        (self.root/'mach_kernel').write_bytes(b'bad')
        self.refused()
    def test_headers(self):
        for kind in (2,7):
            for data in (universal(kind),universal(kind,'<'),mach(kind)):
                c.check_ppc(data,kind,'demo')
            for data in (universal(kind)[:80],mach(4),mach(kind)[:6]+b'\0\x07'+mach(kind)[8:]):
                with self.assertRaises(c.Stop): c.check_ppc(data,kind,'demo')
    def test_low_space(self):
        with patch.object(c,'filesystem',return_value=(512,3,0)):self.refused()
    def test_verify_failure(self):
        with patch.object(c,'verify',side_effect=c.Stop('bad readback')):self.refused()
    def test_oversize(self):
        with (self.root/'mach_kernel').open('wb') as f:f.truncate(c.LIMIT+1)
        self.refused()
    def test_late_mutation(self):
        original=c.verify
        def change(path,h):
            original(path,h)
            (self.root/'s35/c.sh').write_bytes(b'replaced')
        with patch.object(c,'verify',side_effect=change):self.refused()
    def test_collision(self):
        self.out.symlink_to(self.root/'s36/c.sh')
        before=self.snap()
        with self.assertRaises(c.Stop):self.run_collect()
        self.assertEqual(before,self.snap())
    def test_reader(self):
        self.run_collect()
        with zipfile.ZipFile(self.out,'a') as z:z.writestr('../escape','extra')
        with self.assertRaises(c.Stop):verify_capture(self.out)
    def test_legacy_df(self):
        with patch.object(c.os,'statvfs',side_effect=AttributeError()),patch.object(c,'command',return_value='Filesystem\n/dev/disk0s1 4096 1024 3072 25% /'):
            self.assertEqual(c.filesystem('/'),(1024,4096,3072))
    def test_full_simulation(self):
        def cmd(args):
            return MOUNT if args[0]=='/sbin/mount' else 'PowerBook6,3' if args[-1]=='hw.model' else '800000000'
        with patch.object(c,'command',side_effect=cmd),patch.object(c,'ROOT',str(self.root)),patch.object(c,'qualify',return_value=self.dev),patch.object(c,'mount_flags',return_value=['hfs','journaled']),patch.object(c.sys,'platform','darwin'),patch.object(c.sys,'argv',['./collect.py']),patch.object(c.os.path,'expanduser',return_value=str(self.d)),contextlib.redirect_stdout(io.StringIO()):
            c.main()
        verify_capture(self.out)
        with zipfile.ZipFile(self.out) as z:
            self.assertIn(b'PowerBook6,3',z.read('bench/host-volume.txt'))
            self.assertIn(b'PowerBook4,3',z.read('bench/target-g3.txt'))
            self.assertNotIn(str(self.tmp.name).encode(),z.read('bench/host-volume.txt'))
if __name__=='__main__':unittest.main()
