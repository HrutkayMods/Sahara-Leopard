"""Offline tests only. Use Python 3 with synthetic inputs."""
import os, struct, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
import startup131 as s

def image(sub, kind=2, deps=None):
    if deps is None:
        deps=[s.LOADER,s.BSM,s.GCC,s.SYSTEM]
    cmds=[]
    for dep in deps:
        tag,off=(14,12) if dep==s.LOADER else (12,24)
        size=(off+len(dep)+4)&~3
        cmds.append(struct.pack(">3I",tag,size,off).ljust(off,b"\0")+dep.encode().ljust(size-off,b"\0"))
    if not cmds:
        cmds=[struct.pack(">II",99,8)]
    raw=b"".join(cmds)
    return struct.pack(">7I",0xfeedface,18,sub,kind,len(cmds),len(raw),0)+raw

def universal(data,sub=10):
    return struct.pack(">7I",0xcafebabe,1,18,sub,32,len(data),2)+b"\0"*4+data

class Subtype(unittest.TestCase):
    def setUp(self):
        self.loader=image(10,7,[])+b"\0@(#)PROGRAM:dyld  PROJECT:dyld-97.1\n\0incompatible cpu-subtype\0"
        self.orig=universal(image(10)+b"A")
        self.check=image(0)+b"B"

    def test_row(self):
        for n in (0,9):
            self.assertEqual(s.model(n),"listed")
        for n in (10,11,100,0x80000009):
            self.assertEqual(s.model(n),"excluded")

    def test_pair(self):
        self.assertEqual(s.compare_images(self.orig,self.check,self.loader),(10,0,1))

    def test_header_only(self):
        self.assertRaises(s.Stop,s.compare_images,self.orig,image(0)+b"A",self.loader)

    def test_dependencies(self):
        self.assertRaises(s.Stop,s.compare_images,self.orig,self.check.replace(b"libbsm",b"libxyz"),self.loader)

    def test_loader(self):
        for value in (self.loader[:-5],self.loader.replace(b"97.1",b"97.2"),image(10)):
            self.assertRaises(s.Stop,s.compare_images,self.orig,self.check,value)

    def test_architecture(self):
        for value in [universal(image(9)),image(0)[:20],universal(image(10))[:-1]]:
            self.assertRaises(s.Stop,s.header,value,2)

    def test_armed_or_interrupted(self):
        with tempfile.TemporaryDirectory() as root, patch.object(s,"ROOT",root):
            d=Path(root)/"sbin"
            d.mkdir()
            for name in ("Sahara-130-saved-supervisor","Sahara-130-staging"):
                f=d/name
                f.touch()
                with patch.object(s,"baseline") as check:
                    self.assertRaises(s.Stop,s.restored,d.stat().st_dev)
                    check.assert_not_called()
                f.unlink()

    def test_link(self):
        with tempfile.TemporaryDirectory() as root, patch.object(s,"ROOT",root):
            f=Path(root)/"data"
            f.write_bytes(b"a")
            (Path(root)/"link").symlink_to(f)
            self.assertRaises(s.Stop,s.open_input,"link",f.stat().st_dev,100)

if __name__=="__main__":
    unittest.main()
