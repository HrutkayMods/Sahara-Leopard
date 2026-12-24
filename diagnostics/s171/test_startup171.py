"""Python 3 host tests. All disk fixtures live in a temporary directory."""
import contextlib
import hashlib
import io
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import startup171 as s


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


class Inputs(unittest.TestCase):
    def test_subtypes(self):
        self.assertEqual([s.model(x) for x in (0,9,10,11)],
                         ["listed","listed","excluded","unclassified"])

    def test_thin_and_universal(self):
        for blob in (image(),fat(image())):
            self.assertEqual(s.inventory("bin/sh",blob),(10,[(12,s.SYSTEM.encode())],[]))

    def test_wrapper_disagreement(self):
        self.assertRaises(s.Stop,s.inventory,"bin/sh",fat(image(),9))

    def test_invalid_images(self):
        for data in (image()[:-1],image(kind=6),words(0xcafebabe,8),b"invalid"):
            self.assertRaises(s.Stop,s.inventory,"bin/sh",data)

    def test_missing_or_repeated_records(self):
        ld,lib=(14,s.LOADER),(12,s.SYSTEM)
        for deps in ([lib],[ld],[ld,ld,lib],[ld,lib,lib]):
            self.assertRaises(s.Stop,s.inventory,"bin/launchctl",image(deps=deps))

    def test_unknown_name(self):
        buf=io.StringIO()
        with patch.object(s,"probe",side_effect=AssertionError),contextlib.redirect_stdout(buf):
            s.describe_library(12,b"/private/strange\nname",0,{})
        self.assertNotIn("strange",buf.getvalue())
        self.assertIn("uninspected",buf.getvalue())

    def test_source_pin_and_no_switch(self):
        folder=Path(__file__).resolve().parent
        sh=(folder/"stage171.sh").read_text()
        self.assertIn(hashlib.sha256((folder/"startup171.py").read_bytes()).hexdigest(),sh)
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
        for name in s.PROGRAMS:
            self.put(name,fat(image()) if name!="bin/bash" else image(0))
        self.put(s.SYSTEM[1:],image(10,6))
        self.put("SaharaCompat07/patched/libSystem.B.dylib",image(0,6))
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
        self.assertIn("S171 CHECK COMPLETE.",result)
        self.assertIn("/bin/launchctl PPC32 subtype 10 excluded",result)
        self.assertIn("/bin/bash PPC32 subtype 0 listed",result)
        self.assertIn("disk=10 excluded | s79=missing | patched=0 listed",result)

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
        (self.root/"s79/libSystem.B.dylib").symlink_to(self.root/s.SYSTEM[1:])
        self.assertIn("s79=skipped link",self.run_scan())

    def test_malformed_library(self):
        self.put(s.SYSTEM[1:],b"not a library")
        self.assertIn("disk=no validated PPC32 dylib",self.run_scan())

    def test_library_changed(self):
        seen={}
        s.probe(s.SYSTEM[1:],self.dev,seen)
        self.put(s.SYSTEM[1:],b"changed")
        self.assertRaises(s.Stop,s.probe,s.SYSTEM[1:],self.dev,seen)

    def test_changed_disk(self):
        with patch.object(s,"target",side_effect=[self.key,self.key,("different",)+self.key[1:],("different",)+self.key[1:]]):
            self.assertRaises(s.Stop,self.run_scan)
