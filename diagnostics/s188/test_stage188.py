"""Python 3 offline tests on generated images. No Apple binaries needed."""
import contextlib, io, tempfile, unittest, struct
from pathlib import Path
from unittest.mock import patch
import stage188 as s

def fixture():
    return s.words(0xfeedface,18,10,2,1,8,0,0,8)

def fat(data):
    return s.words(0xcafebabe,1,18,10,4096,len(data),12).ljust(4096,b"\0")+data

def image(sub=0):
    addr=0xeb0
    size=0x102094
    top=addr+size
    sect=s.field("__text")+s.field("__TEXT")+s.words(addr,size,addr,2,0,0,0x80000400,0,0)
    seg=s.words(1,124)+s.field("__TEXT")+s.words(0,top,0,top,7,5,1,0)+sect
    names=b"\0"+s.LOCALE.encode()+b"\0_after\0"
    table=seg+s.words(2,24,top,2,top+24,len(names))
    tail=struct.pack(">IBBHI",1,15,1,0,s.START)+struct.pack(">IBBHI",len(names)-7,15,1,0,0x3c20)+names
    b=bytearray((s.words(0xfeedface,18,sub,6,2,len(table),0)+table).ljust(top,b"\0")+tail)
    b[s.START:0x3c20]=s.words(*([0x60000000]*((0x3c20-s.START)//4)))
    for d,w in s.EXPECTED+((0x3b70,0x7c0043a6),(0x3be8,0x7c0043a6),(0x3bec,0x4e800020)):
        struct.pack_into(">I",b,d,w)
    extra=[0x100004c4]*7+[0x7c0000ce]+[0x7c0001ce]*17
    b[0x5000:0x5000+4*len(extra)]=s.words(*extra)
    return bytes(b)

def changed(b,p,w):
    return b[:p]+s.words(w)+b[p+4:]

class Mapping(unittest.TestCase):
    def test_report(self):
        data=image()
        with patch.object(s,"ICU_SHA",s.digest(data)):
            report="\n".join(s.inspect_icu(data))
        self.assertIn("S188 ICU VRSAVE reads=1 writes=2",report)
        self.assertIn("S188 local VRSAVE writes: +0x3b70 +0x3be8",report)
        self.assertIn("+0x3bdc stvx v0,r1,r0 in local model=yes",report)
        self.assertIn("0x3bec return",report)
    def test_register_variants(self):
        for r in range(32):
            for word,label in ((0x7c0042a6,"mfvrsave"),(0x7c0043a6,"mtvrsave")):
                w=word|(r<<21)
                self.assertEqual(s.describe(0,w),label+" r"+str(r))
                for bit in range(32):
                    if not 21<=bit<26:self.assertNotEqual(s.vector(w^(1<<bit)),label)
    def test_no_false_read(self):
        for w in (0x7c0802a6,0x7c400026,0x7c0903a6,0x7c0042a7):
            self.assertIsNone(s.vector(w))
    def test_masks(self):
        for w,label in [(0x60000000,None),(0x10000000,"other-op4"),(0x7c0000ce,"lvx"),
                        (0x7c0001ce,"stvx"),(0x100004c4,"vxor"),(0x7c0000cf,None)]:
            self.assertEqual(s.vector(w),label)
    def test_description(self):
        self.assertEqual(s.describe(0,0x9421ff60),"stwu r1,-160(r1)")
        self.assertEqual(s.describe(0,0x90010078),"stw r0,120(r1)")
        self.assertEqual(s.describe(0,0x100004c4),"vxor v0,v0,v0")
        self.assertEqual(s.describe(0,0x7c0041ce),"stvx v0,0,r8")
    def test_branches(self):
        self.assertEqual(s.target_delta(0x33f8,0x48000755),0x3b4c)
        self.assertEqual(s.target_delta(0x100,0x4bfffffc),0xfc)
        self.assertEqual(s.target_delta(0x100,0x4182fff8),0xf8)
        self.assertEqual(s.target_delta(0x100,0x48000002),-s.TEXT_BASE)
        self.assertIsNone(s.target_delta(0x100,0x4e800020))
    def test_both_paths_loop(self):
        code={0:0x41820008,4:0x4bfffffc,8:0x48000801,12:0x4e800020}
        self.assertEqual(s.follow(code.get,0,16),({0,4,8,12},[(12,"return")]))
    def test_bounded(self):
        self.assertEqual(s.follow(lambda p:0x48000100,0,4),({0},[(256,"out of range")]))
        self.assertEqual(s.follow(lambda p:0x4e800420,0,4),({0},[(0,"indirect")]))
        self.assertEqual(s.follow(lambda p:0x60000000,0,4),({0},[(4,"out of range")]))
    def test_unreachable(self):
        data=changed(image(),0x3b70,0x4800007c)
        with patch.object(s,"ICU_SHA",s.digest(data)):
            self.assertIn("S188 +0x3bdc stvx v0,r1,r0 in local model=no",s.inspect_icu(data))
    def test_hash(self):
        self.assertRaises(s.Stop,s.inspect_icu,image())
    def test_anchors(self):
        for p,w in s.EXPECTED:
            b=changed(image(),p,w^1)
            with patch.object(s,"ICU_SHA",s.digest(b)):
                self.assertRaises(s.Stop,s.inspect_icu,b)
    def test_missing_symbol_or_counts(self):
        for b in (image().replace(b"Locale",b"LocaXX"),changed(image(),0x5000,0x60000000)):
            with patch.object(s,"ICU_SHA",s.digest(b)):
                self.assertRaises(s.Stop,s.inspect_icu,b)
    def test_bad_bounds(self):
        for bad in [image()[:18],image()[:-1],image(sub=10),image().replace(b"__text",b"__data")]:
            self.assertRaises(s.Stop,s.layout,bad)
        for off in (28+48,28+56+40,28+124+8,28+124+16,28+56+36):
            self.assertRaises(s.Stop,s.layout,changed(image(),off,0xffffffff))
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
def lib(i):
    if i<len(s.NAMES) and s.NAMES[i]==s.ICU:return fat(image(sub=10))
    return s.words(0xfeedface,18,10,6,1,8,0,0,8)+bytes(range(256))+bytes([i])
OLD=tuple((name,s.candidate(lib(i))) for i,name in enumerate(s.NAMES))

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
            if rel in [row[1] for row in s.LIBS]:data=lib(42)
            for i,(leaf,source) in enumerate(s.PRIVATE):
                if rel==source:data=lib(i)
            f.write_bytes(data)
            f.chmod(0o755)
            pins.append((rel,s.digest(data)))
        for path,target in ((s.ZLIB,"libz.1.2.3.dylib"),(s.CXX,"libstdc++.6.0.4.dylib")):
            (self.root/path).symlink_to(target)
        for name,blob in OLD:
            f=self.root/"s181"/name
            f.write_bytes(blob)
            f.chmod(0o755)
        guard=patch.multiple(s,ICU_SHA=s.digest(image()),PINS=tuple(pins),ROOT=str(self.root))
        disk=patch.object(s,"target",return_value=self.key)
        disk.start()
        self.addCleanup(disk.stop)
        guard.start()
        self.addCleanup(guard.stop)

    def run_stage(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:s.stage()
        return out.getvalue()
    def snapshot(self):
        return {f:(f.lstat().st_mtime_ns,f.lstat().st_mode,f.read_bytes() if f.is_file() else None)
                for f in self.root.rglob("*")}
    def test_success_read_only(self):
        before=self.snapshot()
        log=self.run_stage()
        self.assertIn("S188 END.",log)
        self.assertIn("0x3b5c mfvrsave r0",log)
        self.assertEqual(before,self.snapshot())
    def test_changed_pins(self):
        for rel in ["usr/lib/"+s.ICU,"s181/"+s.ICU,"sbin/launchd","s186/c.sh","s181/IOKit"]:
            f=self.root/rel
            old=f.read_bytes()
            f.write_bytes(old+b"?")
            before=self.snapshot()
            self.assertRaises(s.Stop,self.run_stage)
            self.assertEqual(before,self.snapshot())
            f.write_bytes(old)
    def test_link(self):
        f=self.root/"s181"/s.ICU
        f.unlink()
        f.symlink_to(self.root/"usr/lib"/s.ICU)
        self.assertRaises(s.Stop,self.run_stage)
    def test_device_changed(self):
        with patch.object(s,"target",side_effect=[self.key,self.key,("disk3s1",)+self.key[1:],("disk3s1",)+self.key[1:]]):
            self.assertRaises(s.Stop,self.run_stage)
    def test_input_changed_during_run(self):
        def changed(data):
            (self.root/"s181"/s.ICU).write_bytes(data+b"?")
            return ["foo"]
        with patch.object(s,"inspect_icu",side_effect=changed):
            self.assertRaises(s.Stop,self.run_stage)

if __name__=="__main__":unittest.main()
