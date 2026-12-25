"""Python 3 host tests. All disk fixtures live in a temporary directory."""
import contextlib
import hashlib
import io
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import startup172 as s


def words(*v):
    return struct.pack(">%dI" % len(v), *v)


def image(sub=10, kind=2, deps=None):
    if deps is None:
        deps = [(14, s.LOADER), (12, s.SYSTEM)] if kind==2 else [(12,s.SYSTEM)]
    cmds = []
    for code, path in deps:
        block = path.encode("ascii")+b"\0"
        block += b"\0"*(-len(block)%4)
        cmds.append(words(code,24+len(block),24,0,0,0)+block)
    body = b"".join(cmds)
    return words(0xfeedface,18,sub,kind,len(cmds),len(body),0)+body


def fat(data, sub=10):
    return words(0xcafebabe,1,18,sub,28,len(data),2)+data


def program(deps=s.CTL,desc=(256,513,768,1025,1280,1537),flags=128,idx=1,typ=1):
    body=image(deps=[(14,s.LOADER)]+[(12,k) for k in deps])[28:]
    size=len(body)+104
    off=28+size
    count=len(desc)
    names=b"\0_execve\0"
    sym=words(2,24,off,count,off+count*12,len(names))
    dysym=words(11,80,0,0,0,0,0,count,*([0]*12))
    records=b"".join(struct.pack(">IBBHI",idx,typ,0,d,0) for d in desc)
    return words(0xfeedface,18,10,2,len(deps)+3,size,flags)+body+sym+dysym+records+names

def control():
    return program((s.BSM,s.GCC,s.SYSTEM),[257]*2+[513]*2+[768]*6+[769]*202)

class Inputs(unittest.TestCase):
    def test_ordinal_and_totals(self):
        for data in (program(),fat(program())):
            total,rows,marks=s.inventory(data,s.CTL)
            self.assertEqual(total,6)
            self.assertEqual([rows[k] for k in s.CTL],[[1,0,0,0],[0,1,0,0]]*3)
            self.assertEqual(marks,["_execve"])

    def test_weak_and_other(self):
        n,rows,marks=s.inventory(program(desc=(320,321,322)),s.CTL)
        self.assertEqual(rows[s.CTL[0]],[1,1,1,3])
        self.assertEqual(n,3)
        self.assertEqual(rows[s.CTL[-1]],[0,0,0,0])

    def test_special(self):
        n,rows,_=s.inventory(program(desc=(0,254<<8,255<<8)),s.CTL)
        self.assertEqual([rows[k] for k in s.SPECIAL],[[1,0,0,0]]*3)

    def test_unexpected_ordinal(self):
        self.assertRaises(s.Stop,s.inventory,program(desc=[7<<8]),s.CTL)

    def test_library_order(self):
        self.assertRaises(s.Stop,s.inventory,program(s.CTL[::-1]),s.CTL)

    def test_bad_headers(self):
        for data in (fat(program(),9),program(flags=0),program(flags=384),image(kind=6),b""):
            self.assertRaises(s.Stop,s.inventory,data,s.CTL)

    def test_bad_symbols(self):
        for data in (program(idx=100),program(typ=15),program()[:-1],program()[:-1]+b"x"):
            self.assertRaises(s.Stop,s.inventory,data,s.CTL)

    def test_missing_tables(self):
        data=image(deps=[(14,s.LOADER)]+[(12,k) for k in s.CTL])
        self.assertRaises(s.Stop,s.inventory,data,s.CTL)

    def test_no_raw_names(self):
        data=program().replace(b"_execve",b"private")
        self.assertEqual(s.inventory(data,s.CTL)[2],[])

    def test_source_pin_and_no_switch(self):
        folder=Path(__file__).resolve().parent
        sh=(folder/"stage172.sh").read_text()
        self.assertIn(hashlib.sha256((folder/"startup172.py").read_bytes()).hexdigest(),sh)
        self.assertNotIn("/usr/bin/sudo",sh)
        self.assertNotIn("arm|restore",sh)

    def test_wrong_mount(self):
        mounts="/dev/disk0s2 on / (hfs, local)\n/dev/disk0s4 on "+s.ROOT+" (hfs, local)"
        self.assertRaises(s.Stop,s.identify,mounts,[])
        self.assertRaises(s.Stop,s.external,"Protocol: FireWire\nInternal: Yes")


class Fixture(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.dev=self.root.stat().st_dev
        for name,h in s.PINS:
            self.put(name,b"sample")
        self.put("sbin/launchd.original",fat(control()))
        self.put("bin/launchctl",fat(program()))
        for dep in s.CTL[:4]:
            self.put(dep[1:],image(kind=6))
        pins=tuple((name,s.digest((self.root/name).read_bytes())) for name,h in s.PINS)
        self.key=("disk2s3","FireWire",self.dev,1)
        guard=patch.multiple(s,ROOT=str(self.root),PINS=pins)
        disk=patch.object(s,"target",return_value=self.key)
        disk.start()
        self.addCleanup(disk.stop)
        guard.start()
        self.addCleanup(guard.stop)

    def put(self,name,body):
        f=self.root/name
        f.parent.mkdir(exist_ok=True,parents=True)
        f.write_bytes(body)
        f.chmod(0o755)
        return f

    def snapshot(self):
        return {str(p): (p.stat().st_mtime_ns,p.read_bytes()) for p in self.root.rglob("*") if p.is_file()}

    def run_scan(self):
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            s.scan()
        return buf.getvalue()

    def test_read_only(self):
        before=self.snapshot()
        result=self.run_scan()
        self.assertEqual(self.snapshot(),before)
        self.assertIn("S172 CHECK COMPLETE.",result)
        self.assertIn("four 1.71 gaps: 4 of 6",result)
        self.assertIn("across the four: 1",result)
        self.assertIn("undefined records 212",result)
    def test_leftovers(self):
        for rel in s.ABSENT:
            p=self.put(rel,b"extra")
            self.assertRaises(s.Stop,self.run_scan)
            p.unlink()

    def test_altered_inputs(self):
        for name,h in s.PINS:
            path=self.root/name
            blob=path.read_bytes()
            path.write_bytes(b"altered")
            self.assertRaises(s.Stop,self.run_scan)
            path.write_bytes(blob)

    def test_hard_link(self):
        (self.root/"extra").hardlink_to(self.root/"sbin/launchd")
        self.assertRaises(s.Stop,self.run_scan)

    def test_missing_program(self):
        (self.root/"bin/sh").unlink()
        self.assertRaises(s.Stop,self.run_scan)

    def test_linked_program(self):
        path=self.root/"bin/launchctl"
        path.unlink()
        path.symlink_to("bash")
        self.assertRaises(s.Stop,self.run_scan)

    def test_linked_library(self):
        f=self.root/s.CTL[0][1:]
        f.unlink()
        f.symlink_to(self.root/s.CTL[1][1:])
        self.assertRaises(s.Stop,self.run_scan)

    def test_malformed_library(self):
        self.put(s.CTL[0][1:],b"bad")
        self.assertRaises(s.Stop,self.run_scan)

    def test_library_changed(self):
        def change(rel,dev):
            data,sig=real(rel,dev)
            if rel==s.CTL[1][1:]:
                self.put(s.CTL[0][1:],b"changed")
            return data,sig
        real=s.read_local
        with patch.object(s,"read_local",side_effect=change):
            self.assertRaises(s.Stop,self.run_scan)

    def test_bad_control(self):
        with patch.object(s,"inventory",return_value=(0,dict((k,[0]*4) for k in (s.BSM,s.GCC,s.SYSTEM)+s.SPECIAL),[])):
            self.assertRaises(s.Stop,self.run_scan)

    def test_changed_disk(self):
        with patch.object(s,"target",side_effect=[self.key,self.key,("different",)+self.key[1:],("different",)+self.key[1:]]):
            self.assertRaises(s.Stop,self.run_scan)
